"""Campanha nominal de degraus PWM em malha aberta, com início e STOP locais."""
import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import signal
from statistics import mean, median
import sys
from time import monotonic
from uuid import uuid4
from zoneinfo import ZoneInfo

import serial

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'dashboard'))
from protocol import ADC_MAX, UINT32_MAX, decode_line, decode_vibration, signed_current_amperes

PROFILE = ROOT / 'protocolos/perfil_pwm_10_a_cada_1p7s.csv'
BAUD = 500000
IDLE_MS = 2000
STEP_MS = 1700
SAMPLE_MS = 50
STALE_S = .15
KEEPALIVE_S = .2
COAST_MIN_S = 5
COAST_MAX_S = 10
STALL_MS = 150  # Mesmo critério de ausência de giro das varreduras anteriores.
CSV_FIELDS = (
    'ensaio_id', 'condicao', 'repeticao', 'etapa', 'sentido_varredura',
    'tempo_arduino_ms', 'intervalo_arduino_ms', 'pwm_solicitado', 'pwm_aplicado',
    'encoder_contagem', 'encoder_delta', 'encoder_cpr', 'rpm_medido', 'corrente_adc',
    'tensao_v', 'corrente_a', 'evento', 'lacuna_ms', 'campanha_id', 'amostra',
    'intervalo_entre_recebidas_ms', 'recebido_utc', 'serial_bruta', 'angulo_relativo_graus',
    'massa_adicionada_g', 'raio_mm',
)


class Interrupcao(Exception):
    pass


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec='milliseconds')


def read_profile(path, ceiling):
    with path.open(newline='', encoding='utf-8-sig') as stream:
        profile = [(int(row['tempo_planejado_desde_primeiro_degrau_ms']),
                    int(row['pwm_solicitado']), row['fase'])
                   for row in csv.DictReader(stream)]
    levels = [*range(50, 251, 10), 255]
    expected = [(i * STEP_MS, level, 'patamar') for i, level in enumerate(levels)]
    if profile != [*expected, (len(levels) * STEP_MS, 0, 'parada')]:
        raise ValueError('Perfil incompatível com os degraus previstos.')
    return [level for level in levels if level <= ceiling]


def summarize(samples, duration_ms, complete, calibrated):
    result = dict(amostras=len(samples), minimo_ms=duration_ms,
                  completou_patamar=complete, estado='janela_insuficiente')
    if len(samples) < 2:
        return result
    start, end = samples[0]['t'], samples[-1]['t']
    data = [((sample['t'] - start) & UINT32_MAX, sample) for sample in samples]
    result['duracao_entre_amostras_ms'] = (end - start) & UINT32_MAX
    if not complete or result['duracao_entre_amostras_ms'] < duration_ms - SAMPLE_MS:
        return result
    if not calibrated:
        result['estado'] = 'rpm_sem_escala_validada'
        return result

    # Exclui a primeira janela, que pode conter parte do patamar anterior.
    # Mede a cobertura efetiva de um segundo, sem interpolar pontos ausentes.
    flags = []
    for end_index, (elapsed, _) in enumerate(data):
        if elapsed < 1000:
            continue
        window = [s for t, s in data[1:end_index + 1] if elapsed - t < 1000]
        if sum(s['dt'] for s in window) < 1000:
            continue
        rpm = [s['rpm'] for s in window]
        average, span = mean(rpm), max(rpm) - min(rpm)
        flags.append((elapsed, span <= max(5, .05 * abs(average)), average, span))
    if not flags or flags[-1][0] != data[-1][0]:
        return result
    last = flags[-1]
    result.update(estado='estavel' if last[1] else 'instavel',
                  rpm_media_1s=last[2], rpm_pico_a_pico_1s=last[3])
    if last[1]:
        last_unstable = max((t for t, stable, *_ in flags if not stable), default=-1)
        result['acomodacao_observavel_ms'] = next(t for t, *_ in flags if t > last_unstable)
    return result


def map_dwell(exploration):
    observed = [row.get('acomodacao_observavel_ms') for row in exploration]
    if not observed or any(value is None for value in observed):
        return 5000, 'janela exploratória inconclusiva em algum patamar; reserva de 5 s'
    return max(2000, max(observed) + 500), 'maior janela estável observada + 500 ms'


class Recorder:
    def __init__(self, folder, metadata):
        self.folder = folder
        self.condition = metadata.get('condicao', 'nominal')
        self.mass_g = metadata.get('massa_adicionada_g')
        self.radius_mm = metadata.get('raio_mm')
        self.file = self.events = None
        self.pending = None
        self.index = 0
        self.annotations = []
        self.trial = self.repetition = None
        self.last_t = None
        try:
            self.file = (folder / 'amostras.csv').open('x', encoding='utf-8', newline='')
            self.events = (folder / 'eventos.jsonl').open('x', encoding='utf-8')
            self.writer = csv.DictWriter(self.file, fieldnames=CSV_FIELDS)
            self.writer.writeheader()
            self.log('inicio_campanha', **metadata)
        except BaseException:
            self.close()
            raise

    def log(self, kind, **details):
        instant = utc_now()
        event = dict(tipo=kind, hora_utc=instant, campanha_id=self.folder.name,
                     ensaio_id=self.trial, repeticao=self.repetition,
                     amostra_referencia=self.index or None,
                     tempo_arduino_referencia_ms=self.last_t, **details)
        self.events.write(json.dumps(event, ensure_ascii=False, allow_nan=False) + '\n')
        self.events.flush()
        self.annotations.append(f'{kind}@{instant}')

    def flush(self):
        if self.pending is not None:
            self.writer.writerow(self.pending)
            self.file.flush()
            self.pending = None

    def sample(self, m, phase, direction, requested, received_interval, gap, raw):
        self.flush()
        self.index += 1
        self.last_t = m['t']
        self.pending = dict(
            ensaio_id=self.trial, condicao=self.condition, repeticao=self.repetition,
            etapa=phase, sentido_varredura=direction, tempo_arduino_ms=m['t'],
            intervalo_arduino_ms=m['dt'], pwm_solicitado=requested, pwm_aplicado=m['pwm'],
            encoder_contagem=m['enc'], encoder_delta=m['delta'], encoder_cpr=m['cpr'],
            rpm_medido=m['rpm'], corrente_adc=m['adc'], tensao_v=m['voltage'],
            corrente_a=m['amps'], evento=' | '.join(self.annotations), lacuna_ms=gap,
            campanha_id=self.folder.name, amostra=self.index,
            intervalo_entre_recebidas_ms=received_interval, recebido_utc=utc_now(),
            serial_bruta=raw.decode('ascii').rstrip('\r\n'),
            angulo_relativo_graus=m['relative_angle'],
            massa_adicionada_g=self.mass_g, raio_mm=self.radius_mm,
        )
        self.annotations.clear()

    def mark_sample(self, kind, **details):
        self.log(kind, **details)
        self.pending['evento'] = ' | '.join(filter(None, [
            self.pending['evento'], *self.annotations]))
        self.annotations.clear()

    def close(self):
        try:
            if self.pending is not None:
                self.pending['evento'] = ' | '.join(filter(None, [
                    self.pending['evento'], *self.annotations]))
                self.flush()
        finally:
            if self.file is not None:
                self.file.close()
            if self.events is not None:
                self.events.close()


class Campaign:
    def __init__(self, args, levels, recorder, panel):
        self.args, self.levels, self.rec, self.panel = args, levels, recorder, panel
        self.link = None
        self.buffer = b''
        self.invalid_frames = 0
        self.requested = 0
        self.phase, self.direction = 'repouso', ''
        self.applied_direction = ''
        self.last = self.encoder_cpr = None
        self.angle_counts = None
        self.angle_reference_valid = True
        self.last_rx = self.last_tx = None
        self.results = []
        self.trials = []
        self.gaps = []
        self.window = []
        self.planned = None
        self.stop_confirmed = False

    def send(self, level):
        payload = (f'PWM,{level}\n' if level else 'STOP\n').encode('ascii')
        if self.link.write(payload) != len(payload):
            raise OSError('Escrita serial incompleta')
        self.requested = level
        self.last_tx = monotonic()

    def read(self, deadline, *, coasting=False, boot=False):
        while monotonic() < deadline:
            self.panel.pump()
            if self.panel.cancel and not coasting:
                raise Interrupcao('parada_operadora')
            if not coasting and not boot and monotonic() - self.last_rx >= STALE_S:
                raise Interrupcao('perda_telemetria')
            if b'\n' in self.buffer:
                raw, self.buffer = self.buffer.split(b'\n', 1)
                try:
                    if raw.startswith(b'VIB,'):
                        decode_vibration(raw)
                        continue
                    return decode_line(raw), raw
                except ValueError:
                    self.invalid_frames += 1
                    self.rec.log('telemetria_invalida', dados_hex=raw.hex())
                    if not (boot or coasting):
                        raise Interrupcao('telemetria_invalida')
            elif len(self.buffer) > 256:
                self.invalid_frames += 1
                self.rec.log('quadro_sem_delimitador', dados_hex=self.buffer.hex())
                self.buffer = b''
                if not (boot or coasting):
                    raise Interrupcao('telemetria_invalida')
            else:
                self.buffer += self.link.read(min(self.link.in_waiting, 512) or 1)
        return None

    def receive(self, deadline, *, coasting=False, boot=False):
        packet = self.read(deadline, coasting=coasting, boot=boot)
        if packet is None:
            return None, None
        m, raw = packet
        prior = self.last
        self.last_rx = monotonic()
        interval = (m['t'] - prior['t']) & UINT32_MAX if prior else None
        gap = None
        fault = None
        if self.encoder_cpr is None:
            self.encoder_cpr = m['cpr']
            self.rec.log('configuracao_encoder_firmware', encoder_cpr=m['cpr'])
        if m['cpr'] != self.encoder_cpr:
            fault = 'cpr_firmware_alterado'
        elif interval is not None and interval >= 2**31:
            fault = 'reinicio_relogio'
            interval = None
        elif interval is not None and interval > m['dt']:
            fault, gap = 'lacuna_telemetria', interval - m['dt']
            self.gaps.append(dict(ensaio_id=self.rec.trial, tempo_arduino_ms=m['t'], lacuna_ms=gap))
        elif interval is not None and (
            interval != m['dt'] or not SAMPLE_MS <= m['dt'] < STALE_S * 1000
            or ((m['enc'] - prior['enc']) & UINT32_MAX) != (m['delta'] & UINT32_MAX)
        ):
            fault = 'telemetria_inconsistente'
        scale = self.args.cpr_saida
        m['rpm'] = m['delta'] * 60000 / (m['dt'] * scale) if scale else None
        if fault and fault != 'lacuna_telemetria':
            self.angle_reference_valid = False
        angle_origin = False
        m['relative_angle'] = None
        if scale and self.angle_reference_valid:
            if self.angle_counts is None:
                self.angle_counts = 0
                angle_origin = True
            else:
                # O contador de posição pode atravessar o limite de int32.
                displacement = ((m['enc'] - prior['enc'] + 2**31) & UINT32_MAX) - 2**31
                self.angle_counts += displacement
            m['relative_angle'] = (self.angle_counts % scale) * 360 / scale
        vref = self.args.vref
        m['voltage'] = m['adc'] * vref / ADC_MAX if vref is not None else None
        m['amps'] = (signed_current_amperes(m['adc'], vref, self.args.zero, self.args.sensibilidade)
                     if self.args.sensibilidade is not None else None)
        if m['pwm'] == self.requested:
            self.applied_direction = self.direction
        sample_direction = self.applied_direction if self.phase in ('exploratoria', 'mapa') else ''
        self.rec.sample(m, self.phase, sample_direction, self.requested, interval, gap, raw)
        self.last = m
        if angle_origin:
            self.rec.mark_sample('referencia_angular_ensaio', encoder_contagem=m['enc'])
        if fault:
            self.rec.mark_sample(fault, tempo_arduino_ms=m['t'], lacuna_ms=gap)
        elif prior and m['t'] < prior['t']:
            self.rec.mark_sample('retorno_contador_32_bits')
        if prior is None or m['pwm'] != prior['pwm']:
            self.rec.mark_sample('pwm_aplicado_observado', pwm_aplicado=m['pwm'])
        self.panel.sensor(m, self.phase, self.direction)
        if fault and not coasting:
            raise Interrupcao(fault)
        return m, fault

    def begin(self, lead_deadline, boot):
        self.phase, self.direction = 'repouso', ''
        self.rec.log('inicio_ensaio')
        self.send(0)
        self.rec.log('stop_inicial_enviado')
        first = None
        resting = []
        while monotonic() < lead_deadline:
            sample, _ = self.receive(lead_deadline, boot=boot)
            if sample is None:
                break
            # A primeira janela do firmware usa zero como referência de contagem.
            # Preserva a amostra inicial, mas mede repouso após essa janela.
            first_after_reset = boot and sample['t'] == sample['dt']
            boot = False
            if sample['pwm']:
                raise Interrupcao('repouso_inicial_nao_confirmado')
            if first_after_reset:
                self.rec.mark_sample('janela_inicial_firmware')
                continue
            if sample['delta']:
                raise Interrupcao('repouso_inicial_nao_confirmado')
            if first is None:
                first = sample['t']
            resting.append(sample['adc'])
            if ((sample['t'] - first) & UINT32_MAX) >= self.args.repouso_inicial_s * 1000:
                self.rec.mark_sample('repouso_confirmado', adc_mediana=median(resting))
                return
        raise Interrupcao('repouso_inicial_nao_confirmado')

    def plateau(self, level, duration_ms, deadline):
        self.window = []
        started = monotonic()
        done_at = started + duration_ms / 1000
        previous_pwm = self.last['pwm']
        last_motion = self.last['t']
        self.send(level)
        self.rec.log('comando_patamar', pwm=level, duracao_planejada_ms=duration_ms)
        while True:
            receive_until = min(deadline, done_at) if self.phase == 'exploratoria' else deadline
            sample, _ = self.receive(receive_until)
            if sample is None:
                if monotonic() >= deadline:
                    raise Interrupcao('tempo_maximo_ensaio')
                if len(self.window) < 2:
                    raise Interrupcao('pwm_aplicado_sem_confirmacao')
                result = summarize(self.window, duration_ms, True, bool(self.args.cpr_saida))
                if result['duracao_entre_amostras_ms'] < duration_ms - 2 * SAMPLE_MS:
                    raise Interrupcao('dados_insuficientes_no_patamar')
                return result

            if sample['pwm'] != level and (
                self.window or sample['pwm'] != previous_pwm or monotonic() - started > STALE_S
            ):
                raise Interrupcao('pwm_aplicado_divergente')
            if sample['pwm'] == level:
                self.window.append(sample)
            if self.args.limite_rpm is not None and sample['rpm'] is not None:
                if abs(sample['rpm']) >= self.args.limite_rpm:
                    raise Interrupcao('limite_velocidade')
            if sample['delta']:
                last_motion = sample['t']
            elif ((sample['t'] - last_motion) & UINT32_MAX) >= STALL_MS:
                raise Interrupcao('ausencia_de_giro')
            if self.phase == 'mapa' and self.window:
                duration_confirmed = (sample['t'] - self.window[0]['t']) & UINT32_MAX
                if duration_confirmed >= duration_ms:
                    return summarize(self.window, duration_ms, True, bool(self.args.cpr_saida))
            if monotonic() >= self.last_tx + KEEPALIVE_S:
                self.send(level)

    def coast(self, reason):
        self.phase, self.direction = 'desaceleracao', ''
        start = monotonic()
        cutoff = start + COAST_MAX_S
        retry_at = start
        stopped_since = None
        failed = False
        silence_logged = False
        invalid_before_stop = self.invalid_frames
        self.requested = 0  # Deixa de renovar PWM mesmo se o envio de STOP falhar.
        self.panel.status(f'STOP · {reason}. Registrando desaceleração.')
        self.stop_confirmed = False
        while monotonic() < cutoff:
            now = monotonic()
            if now >= retry_at:
                try:
                    self.send(0)
                except (OSError, serial.SerialException) as error:
                    if not failed:
                        self.panel.status('STOP sem confirmação. Acione o corte físico.')
                        self.rec.log('falha_envio_stop', detalhe=str(error))
                    failed = True
                else:
                    if retry_at == start:
                        self.rec.log('stop_enviado', motivo=reason)
                retry_at = now + KEEPALIVE_S
            try:
                sample, fault = self.receive(min(retry_at, cutoff), coasting=True)
            except (OSError, serial.SerialException) as error:
                self.panel.status('Serial desconectada. Acione o corte físico.')
                self.rec.log('serial_indisponivel_na_desaceleracao', detalhe=str(error))
                break
            if sample is None:
                if monotonic() - (self.last_rx or start) >= STALE_S:
                    stopped_since = None
                    if not silence_logged:
                        self.panel.status('STOP sem telemetria. Acione o corte físico.')
                        self.rec.log('perda_telemetria_na_desaceleracao')
                        silence_logged = True
                continue
            if sample['pwm'] and monotonic() - start >= STALE_S and not failed:
                failed = True
                self.rec.mark_sample('falha_confirmacao_stop', pwm_aplicado=sample['pwm'])
                self.panel.status('PWM não zerou após STOP. Acione o corte físico.')
            if fault:
                failed = True
            if fault or sample['pwm'] or sample['delta']:
                stopped_since = None
            elif stopped_since is None:
                stopped_since = sample['t']
            elif monotonic() - start >= COAST_MIN_S and ((sample['t'] - stopped_since) & UINT32_MAX) >= 500:
                self.stop_confirmed = True
                self.rec.mark_sample('parada_confirmada')
                return not (failed or silence_logged or self.invalid_frames != invalid_before_stop)
        self.panel.status('Parada sem confirmação. Acione o corte físico.')
        self.rec.log('parada_sem_confirmacao')
        return False

    def trial(self, repetition, steps, duration_ms):
        self.rec.trial = f'{self.rec.folder.name}-E{repetition:02d}'
        self.rec.repetition = repetition
        self.angle_counts = None
        self.angle_reference_valid = True
        start = monotonic()
        drive_deadline = start + self.args.tempo_maximo_ensaio_s - COAST_MAX_S
        reason = 'perfil_concluido'
        self.window = []
        self.planned = None
        try:
            self.begin(min(start + self.args.repouso_inicial_s + 6, drive_deadline), boot=repetition == 0)
            self.phase = 'exploratoria' if repetition == 0 else 'mapa'
            for direction, level in steps:
                if self.panel.cancel:
                    raise Interrupcao('parada_operadora')
                if monotonic() + duration_ms / 1000 > drive_deadline:
                    raise Interrupcao('tempo_maximo_ensaio')
                self.direction = direction
                self.planned = (direction, level)
                result = self.plateau(level, duration_ms, drive_deadline)
                self.add_result(result)
                self.planned = None
        except (Interrupcao, OSError, KeyboardInterrupt) as error:
            reason = str(error) or 'parada_operadora'
        finally:
            safe = self.coast(reason)
        if self.planned is not None:
            self.add_result(summarize(self.window, duration_ms, False, bool(self.args.cpr_saida)))
        self.trials.append(dict(ensaio_id=self.rec.trial, repeticao=repetition, motivo=reason,
                                parada_confirmada=self.stop_confirmed, perfil_concluido=reason == 'perfil_concluido'))
        self.rec.log('fim_ensaio', motivo=reason, parada_confirmada=self.stop_confirmed)
        return safe and reason == 'perfil_concluido' and not self.panel.cancel

    def add_result(self, result):
        direction, level = self.planned
        result.update(ensaio_id=self.rec.trial, repeticao=self.rec.repetition,
                      sentido_varredura=direction, pwm=level)
        self.results.append(result)
        self.rec.log('patamar_concluido' if result['completou_patamar'] else 'patamar_interrompido',
                     sentido_varredura=direction, pwm=level, estado=result['estado'])

    def run(self):
        with serial.Serial(baudrate=BAUD, timeout=.012, write_timeout=.075, exclusive=True) as link:
            self.link = link
            link.dtr = link.rts = False
            link.port = self.args.porta
            link.open()
            try:
                ascending = [('subida', level) for level in self.levels]
                if not self.trial(0, ascending, self.args.segundos_por_degrau * 1000
                                  if self.args.segundos_por_degrau is not None else STEP_MS):
                    return False
                if self.args.somente_subida:
                    return True
                dwell, basis = map_dwell(self.results)
                self.rec.log('duracao_mapa_definida', duracao_patamar_ms=dwell, criterio=basis)
                # O pico comum à subida e à descida é coletado uma vez por ciclo.
                cycle = ascending + [('descida', level) for level in reversed(self.levels[:-1])]
                for repetition in range(1, 4):
                    if not self.trial(repetition, cycle, dwell):
                        return False
                return True
            finally:
                try:
                    self.send(0)
                except OSError:
                    self.panel.status('Serial indisponível no encerramento. Confira o corte físico.')


def metadata(args, levels):
    sources = [Path(__file__), PROFILE, ROOT / 'dashboard/app.py', ROOT / 'dashboard/protocol.py',
               ROOT / 'firmware/platformio.ini', *sorted((ROOT / 'firmware/src').glob('*.c')),
               *sorted((ROOT / 'firmware/include').glob('*.h'))]
    return dict(
        modalidade='malha_aberta', condicao=args.condicao, porta=args.porta, baud=BAUD,
        massa_adicionada_g=args.massa_adicionada_g, raio_mm=args.raio_mm,
        protocolo_firmware='MOTOR,4', firmware_binario_instalado='não identificado pela telemetria',
        painel_usado=Path(__file__).name,
        sha256={str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
                for path in sources}, perfil=str(PROFILE.relative_to(ROOT)),
        niveis_aprovados=levels, pwm_maximo=args.pwm_maximo, limite_rpm=args.limite_rpm,
        escala_saida_cpr=args.cpr_saida, fonte_encoder=args.fonte_encoder,
        referencia_angular='primeira_amostra_por_ensaio' if args.cpr_saida else None,
        monitor_independente=args.monitor_independente,
        vref_v=args.vref, zero_v=args.zero, sensibilidade_v_a=args.sensibilidade,
        fonte_corrente=args.fonte_corrente, tempo_maximo_ensaio_s=args.tempo_maximo_ensaio_s,
        intervalo_nominal_ms=SAMPLE_MS, corte_sem_giro_ms=STALL_MS,
        repouso_ms=args.repouso_inicial_s * 1000, somente_subida=args.somente_subida,
        tempo_patamar_exploratorio_ms=(args.segundos_por_degrau * 1000
                                       if args.segundos_por_degrau is not None else STEP_MS),
        silencio_telemetria_ms=int(STALE_S * 1000), bancada=args.bancada,
        inicio_local=datetime.now(ZoneInfo('America/Sao_Paulo')).isoformat(),
    )


class Panel:
    def __init__(self, args, levels):
        import tkinter as tk
        from tkinter import ttk

        self.args, self.levels = args, levels
        self.cancel = False
        self.finished = False
        self.started = False
        self.root = root = tk.Tk()
        root.title('Motor CC | Coleta em malha aberta')
        root.minsize(530, 235)
        root.protocol('WM_DELETE_WINDOW', self.close)
        root.bind('<Escape>', lambda _: self.close())
        frame = ttk.Frame(root, padding=20)
        frame.pack(fill='both', expand=True)
        self.message = tk.StringVar(value='Aguardando início na bancada.')
        self.values = tk.StringVar(value='PWM —  |  Encoder —  |  ADC —')
        scale = f'{args.cpr_saida} contagens/volta' if args.cpr_saida else 'encoder bruto'
        ttk.Label(frame, text=f'PWM {levels[0]}–{levels[-1]}  ·  {scale}').pack(anchor='w')
        rpm_label = f'Corte a {args.limite_rpm:g} RPM' if args.limite_rpm else 'Velocidade por monitor externo'
        condition_label = args.condicao.replace('_', ' ')
        if args.raio_mm is not None:
            condition_label += f' a {args.raio_mm:g} mm'
        ttk.Label(frame, text=f'{rpm_label}  ·  {condition_label}').pack(anchor='w')
        ttk.Label(frame, textvariable=self.message, wraplength=490).pack(anchor='w', pady=(14, 7))
        ttk.Label(frame, textvariable=self.values).pack(anchor='w')
        buttons = ttk.Frame(frame)
        buttons.pack(anchor='w', pady=(15, 0))
        self.start_button = ttk.Button(buttons, text='Iniciar coleta', command=self.start)
        self.start_button.pack(side='left')
        self.stop_button = ttk.Button(buttons, text='PARAR (Esc)', command=self.close, state='disabled')
        self.stop_button.pack(side='left', padx=12)
        self.root.lift()
        self.root.attributes('-topmost', True)
        signal.signal(signal.SIGTERM, lambda *_: self.close())
        signal.signal(signal.SIGINT, lambda *_: self.close())

    def run(self):
        self.root.mainloop()

    def close(self):
        if self.started and not self.finished:
            self.cancel = True
        else:
            self.root.destroy()

    def pump(self):
        self.root.update()

    def status(self, message):
        self.message.set(message)
        print(message, flush=True)

    def sensor(self, m, phase, direction):
        rpm = f'  |  {m["rpm"]:.1f} RPM' if m['rpm'] is not None else ''
        self.values.set(f'{phase} {direction}  ·  PWM {m["pwm"]}  |  Encoder {m["enc"]}  |  ADC {m["adc"]}{rpm}')

    def start(self):
        self.started = True
        self.start_button.configure(state='disabled')
        self.stop_button.configure(state='normal')
        self.root.after(0, self.acquire)

    def acquire(self):
        now = datetime.now(ZoneInfo('America/Sao_Paulo'))
        folder = ROOT / 'dados_brutos' / f'campanha_{now:%Y%m%d_%H%M%S}_{uuid4().hex[:8]}'
        recorder = None
        success = False
        error = None
        try:
            folder.mkdir()
            recorder = Recorder(folder, metadata(self.args, self.levels))
            campaign = Campaign(self.args, self.levels, recorder, self)
            print(f'DADOS {folder}', flush=True)
            try:
                success = campaign.run()
            except Exception as exc:
                error = repr(exc)
            recorder.log('fim_campanha', completou=success, erro=error,
                         parada_confirmada=campaign.stop_confirmed)
            recorder.close()
            with (folder / 'analise.json').open('x', encoding='utf-8') as stream:
                json.dump(dict(completou=success, erro=error, ensaios=campaign.trials,
                               lacunas=campaign.gaps, patamares=campaign.results),
                          stream, ensure_ascii=False, allow_nan=False, indent=2)
            if recorder.index:
                plot(folder)
        except Exception as exc:
            error = repr(exc)
        finally:
            if recorder is not None and not recorder.file.closed:
                recorder.close()
            self.finished = True
            self.stop_button.configure(text='Fechar', state='normal')
            self.status(f'{"Campanha concluída" if success else "Campanha interrompida"} · {folder}')
            if error:
                print(f'ERRO {error}', flush=True)
            print('FIM_DA_COLETA', flush=True)


def plot(folder):
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure

    groups = {}
    with (folder / 'amostras.csv').open(newline='', encoding='utf-8') as stream:
        for row in csv.DictReader(stream):
            groups.setdefault(row['ensaio_id'], []).append(row)
    for name, rows in groups.items():
        calibrated = any(row['rpm_medido'] for row in rows)
        fig = Figure(figsize=(10, 7), layout='constrained')
        FigureCanvasAgg(fig)
        axes = fig.subplots(3, 1, sharex=True)
        xs, pwm, rpm, adc = [], [], [], []
        prev = None
        elapsed = 0
        for row in rows:
            timestamp = int(row['tempo_arduino_ms'])
            if prev is not None:
                dt = (timestamp - prev) & UINT32_MAX
                if row['lacuna_ms'] or dt >= 2**31:
                    xs.append(float('nan'))
                    for column in (pwm, rpm, adc):
                        column.append(float('nan'))
                elapsed += dt if dt < 2**31 else int(row['intervalo_arduino_ms'])
            prev = timestamp
            xs.append(elapsed / 1000)
            pwm.append(int(row['pwm_aplicado']))
            speed = (float(row['rpm_medido']) if calibrated else
                     int(row['encoder_delta']) * 1000 / int(row['intervalo_arduino_ms']))
            rpm.append(speed)
            adc.append(int(row['corrente_adc']))
        axes[0].step(xs, pwm, where='post')
        axes[1].plot(xs, rpm, color='#126b68')
        axes[2].plot(xs, adc, color='#8a5127')
        for axis, label in zip(axes, ('PWM aplicado', 'RPM de saída' if calibrated else
                                     'Contagens/s', 'Corrente (ADC)')):
            axis.set_ylabel(label)
            axis.grid(alpha=.22)
        axes[2].set_xlabel('Tempo desde a primeira amostra (s)')
        fig.savefig(folder / f'{name}.png', dpi=160)


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--porta', default='/dev/ttyUSB0')
    parser.add_argument('--pwm-maximo', type=int, required=True)
    parser.add_argument('--tempo-maximo-ensaio-s', type=int, default=240)
    parser.add_argument('--segundos-por-degrau', type=int)
    parser.add_argument('--repouso-inicial-s', type=int, default=IDLE_MS // 1000)
    parser.add_argument('--somente-subida', action='store_true')
    parser.add_argument('--condicao', default='nominal')
    parser.add_argument('--raio-mm', type=float)
    parser.add_argument('--massa-adicionada-g', type=float)
    parser.add_argument('--cpr-saida', type=int)
    parser.add_argument('--fonte-encoder')
    parser.add_argument('--limite-rpm', type=float)
    parser.add_argument('--monitor-independente')
    parser.add_argument('--vref', type=float)
    parser.add_argument('--zero', type=float)
    parser.add_argument('--sensibilidade', type=float)
    parser.add_argument('--fonte-corrente')
    parser.add_argument('--bancada', required=True, help='Condições de pré-voo confirmadas pela operadora.')
    args = parser.parse_args()
    for value, label in ((args.massa_adicionada_g, 'massa'), (args.raio_mm, 'raio')):
        if value is not None and not 0 <= value < float('inf'):
            parser.error(f'A medida de {label} deve ser finita e não negativa.')
    if not 50 <= args.pwm_maximo <= 255:
        parser.error('O teto aprovado deve ficar entre 50 e 255 para este perfil.')
    if args.segundos_por_degrau is not None and args.segundos_por_degrau <= 0:
        parser.error('A duração do degrau deve ser positiva.')
    if args.repouso_inicial_s < IDLE_MS // 1000:
        parser.error('O repouso inicial deve durar pelo menos dois segundos.')
    if args.tempo_maximo_ensaio_s <= COAST_MAX_S + args.repouso_inicial_s + 6:
        parser.error('O tempo máximo deve comportar o repouso e a desaceleração.')
    if args.cpr_saida is not None:
        if args.cpr_saida <= 0 or not args.fonte_encoder or not (0 < (args.limite_rpm or 0) < float('inf')):
            parser.error('Informe a escala positiva, sua fonte e o limite de RPM aprovado.')
    elif not args.monitor_independente:
        parser.error('Sem escala validada, informe o monitor independente para a saída.')
    if args.vref is not None and not 0 < args.vref < float('inf'):
        parser.error('Vref deve ser positiva e finita.')
    if args.sensibilidade is not None or args.zero is not None:
        if None in (args.vref, args.zero, args.sensibilidade) or not args.fonte_corrente:
            parser.error('Para registrar ampères, informe Vref, zero, sensibilidade e a fonte.')
        try:
            signed_current_amperes(ADC_MAX, args.vref, args.zero, args.sensibilidade)
        except ValueError as error:
            parser.error(str(error))
    return args


if __name__ == '__main__':
    args = parse_args()
    Panel(args, read_profile(PROFILE, args.pwm_maximo)).run()
