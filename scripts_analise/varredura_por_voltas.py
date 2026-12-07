"""Executa no Dashboard a varredura física por voltas ou por tempo."""
import argparse
from datetime import datetime
from pathlib import Path
from statistics import median
import sys
from time import monotonic
from unittest.mock import patch

import serial

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'dashboard'))
from app import Dashboard, RAW_DIR, SERIAL_BAUD, filedialog

CPR = 1432
TURN_TARGET = 20
COUNT_TARGET = CPR * TURN_TARGET
LEVELS = (*range(50, 251, 10), 255)
RPM_LIMIT = 850
ADC_LIMIT = 32
SILENCE_SECONDS = 0.12
STALL_MS = 150
STATIONARY_MS = 500
MASK32 = 0xFFFFFFFF


class TurnSweep(Dashboard):
    def __init__(self, port, step_ms=None, adc_limit=ADC_LIMIT, *, condition=None, screw_mass_g=None):
        self.condition = condition
        self.screw_mass_g = screw_mass_g
        self.step_ms = step_ms
        self.adc_limit = adc_limit
        self.phase = 'conectar'
        self.connected_at = monotonic()
        self.port_name = port
        self.idle_samples = []
        self.idle_start_ms = None
        self.reference_adc = None
        self.firmware_cpr = None
        self.level_index = 0
        self.requested_at = None
        self.previous_pwm = 0
        self.step_start = None
        self.last_motion_ms = None
        self.direction = None
        self.stop_at = None
        self.stop_sample_ms = None
        self.stop_reason = None
        self.last_stop_attempt = None
        self.zero_since_ms = None
        self.error_count = 0
        self.confirmed_stop = False
        super().__init__()
        mode = 'por tempo' if self.step_ms else 'por voltas'
        self.title(f'Motor DC — varredura {mode}')
        self.slider.configure(state='disabled')
        self.port.set(port)
        for value in self.calibration.values():
            value.set('')
        self.toggle_connection()
        self.connect_button.configure(state='disabled')
        self.record_button.configure(state='disabled')

    def start_capture(self, measurement):
        mode = 'tempo' if self.step_ms else 'voltas'
        path = RAW_DIR / datetime.now().strftime(f'varredura_{mode}_%Y%m%d_%H%M%S_%f.csv')
        with patch.object(filedialog, 'asksaveasfilename', return_value=str(path)):
            self.toggle_recording()
        if self.recorder is None:
            raise OSError(self.recording_status.get())
        self.firmware_cpr = measurement['cpr']
        self.recorder.event(
            'protocolo_varredura', origem='bancada_fisica', pwms=LEVELS,
            condicao_carga=self.condition, massa_parafuso_g=self.screw_mass_g,
            massa_parafuso_status='pendente' if self.screw_mass_g is None else 'informada',
            vibracao_csv=self.vibration_recorder.path.name,
            vibracao_hz_nominal=500, mpu_id=measurement.get('mpu_id'),
            politica_sensor_ausente='continuar_com_campos_vazios_e_mpu_ok_zero',
            modo=mode, duracao_patamar_ms=self.step_ms,
            voltas_por_patamar=None if self.step_ms else TURN_TARGET,
            contagens_por_patamar=None if self.step_ms else COUNT_TARGET,
            cpr_medido_saida=CPR, cpr_firmware=self.firmware_cpr,
            repouso_ms=3000, intervalo_nominal_ms=50, limite_rpm=RPM_LIMIT,
            desvio_adc_limite=self.adc_limit, sem_giro_ms=STALL_MS,
            silencio_telemetria_ms=int(SILENCE_SECONDS * 1000),
            desaceleracao_minima_ms=5000, confirmacao_eixo_parado_ms=STATIONARY_MS,
        )
        self.recorder.record(measurement, self.last_sent_pwm)
        self.phase = 'estabilizar'
        print(path, flush=True)

    def decode_measurement(self):
        sample = super().decode_measurement()
        sample['rpm'] = sample['delta'] * 60000 / (sample['dt'] * CPR)
        sample['angle'] = (sample['enc'] % CPR) * 360 / CPR
        return sample

    @staticmethod
    def continuous(previous, sample):
        if previous is None:
            return False
        elapsed = (sample['t'] - previous['t']) & MASK32
        displacement = (sample['enc'] - previous['enc']) & MASK32
        return (elapsed == sample['dt'] and 50 <= elapsed <= 75
                and displacement == (sample['delta'] & MASK32)
                and previous['cpr'] == sample['cpr'])

    def request_level(self, sample):
        level = LEVELS[self.level_index]
        self.previous_pwm = sample['pwm']
        self.step_start = None
        self.send(f'PWM,{level}')
        self.requested_at = self.last_command_at = monotonic()
        self.pwm.set(level)
        self.recorder.event('comando_patamar', pwm=level, tempo_arduino_ms=sample['t'],
                            encoder_contagens=sample['enc'])

    def idle(self, sample):
        if sample['pwm'] != 0 or sample['delta'] != 0:
            self.begin_stop('repouso_instavel', sample)
            return
        self.idle_samples.append(sample['adc'])
        if ((sample['t'] - self.idle_start_ms) & MASK32) < 3000:
            return
        self.reference_adc = median(self.idle_samples)
        self.recorder.event('repouso_confirmado', adc_referencia=self.reference_adc,
                            adc_min=min(self.idle_samples), adc_max=max(self.idle_samples),
                            amostras=len(self.idle_samples), tempo_arduino_ms=sample['t'])
        print(f'Repouso confirmado · referência ADC {self.reference_adc:g}', flush=True)
        self.phase = 'subida'
        self.running = True
        self.last_motion_ms = sample['t']
        self.request_level(sample)

    def stabilize(self, sample, continuous):
        if sample['pwm']:
            self.begin_stop('pwm_inicial_diferente_de_zero', sample)
        elif not continuous or sample['delta']:
            self.zero_since_ms = None
        elif self.zero_since_ms is None:
            self.zero_since_ms = sample['t']
        elif ((sample['t'] - self.zero_since_ms) & MASK32) >= STATIONARY_MS:
            self.idle_start_ms = sample['t']
            self.zero_since_ms = None
            self.recorder.event('inicio_janela_repouso', tempo_arduino_ms=sample['t'],
                                encoder_contagens=sample['enc'])
            self.phase = 'repouso'
            self.idle(sample)

    def progress(self, sample):
        if self.step_start is None or self.direction is None:
            return 0
        delta = (sample['enc'] - self.step_start['enc'] + 2**31) & MASK32
        return self.direction * (delta - 2**31)

    def step_details(self, sample):
        counts = self.progress(sample)
        elapsed = self.step_elapsed_ms(sample)
        return dict(pwm=LEVELS[self.level_index], pwm_aplicado=sample['pwm'],
                    tempo_arduino_ms=sample['t'], encoder_contagens=sample['enc'],
                    contagens_liquidas=counts, voltas=counts / CPR,
                    duracao_patamar_ms=elapsed, rpm=sample['rpm'], adc=sample['adc'])

    def step_elapsed_ms(self, sample):
        if self.step_start is None:
            return None
        return (sample['t'] - self.step_start['t']) & MASK32

    def step_complete(self, sample):
        if self.step_ms is None:
            return self.progress(sample) >= COUNT_TARGET
        elapsed = self.step_elapsed_ms(sample)
        return elapsed is not None and elapsed >= self.step_ms

    def ascend(self, sample):
        requested = LEVELS[self.level_index]
        applied = sample['pwm']
        if applied == requested and self.step_start is None:
            self.step_start = sample
            self.recorder.event('patamar_confirmado', **self.step_details(sample))
            print(f'PWM {applied} confirmado', flush=True)
        if sample['delta']:
            self.last_motion_ms = sample['t']
            if self.direction is None and applied == requested:
                self.direction = 1 if sample['delta'] > 0 else -1
                self.recorder.event('sentido_do_giro', sinal_contagens=self.direction,
                                    tempo_arduino_ms=sample['t'])

        if abs(sample['rpm']) >= RPM_LIMIT:
            self.begin_stop('limite_850_rpm', sample)
        elif self.adc_limit is not None and abs(sample['adc'] - self.reference_adc) >= self.adc_limit:
            self.begin_stop('desvio_adc_32_contagens', sample)
        elif ((sample['t'] - self.last_motion_ms) & MASK32) >= STALL_MS:
            self.begin_stop('sem_giro', sample)
        elif applied != requested and (
            self.step_start is not None or applied != self.previous_pwm
            or monotonic() - self.requested_at > SILENCE_SECONDS
        ):
            self.begin_stop('pwm_divergente', sample)
        elif self.step_complete(sample):
            self.recorder.event('patamar_concluido', **self.step_details(sample))
            if requested == LEVELS[-1]:
                self.begin_stop('perfil_concluido', sample)
            else:
                self.level_index += 1
                self.request_level(sample)

    def process_telemetry_line(self):
        previous = self.latest_measurement
        super().process_telemetry_line()
        sample = self.latest_measurement
        if sample is previous:
            return
        if self.phase == 'conectar':
            self.start_capture(sample)
            self.stabilize(sample, False)
            return
        continuous = self.continuous(previous, sample)
        if self.phase == 'desacelerar':
            if not continuous or sample['pwm'] or sample['delta']:
                self.zero_since_ms = None
            elif self.zero_since_ms is None:
                self.zero_since_ms = sample['t']
        elif self.phase == 'estabilizar':
            self.stabilize(sample, continuous)
        elif not continuous:
            self.begin_stop('telemetria_descontinua', sample)
        elif self.phase == 'repouso':
            self.idle(sample)
        elif self.phase == 'subida':
            self.ascend(sample)

    def send_stop(self):
        self.last_stop_attempt = monotonic()
        if not self.connection:
            return False
        try:
            self.send('STOP')
        except OSError:
            return False
        return True

    def begin_stop(self, reason, sample=None):
        if self.phase in ('desacelerar', 'fim'):
            return
        active = self.phase == 'subida'
        requested_pwm = self.last_sent_pwm
        self.phase = 'desacelerar'
        self.stop_at = monotonic()
        self.stop_sample_ms = sample['t'] if sample is not None else None
        self.stop_reason = reason
        self.zero_since_ms = None
        self.running = False
        sent = self.send_stop()
        self.pwm.set(0)
        details = {}
        if sample is not None:
            details = dict(tempo_arduino_ms=sample['t'], pwm_aplicado=sample['pwm'],
                           encoder_contagens=sample['enc'], rpm=sample['rpm'], adc=sample['adc'])
            if active:
                details.update(self.step_details(sample))
        if self.recorder:
            self.recorder.event('parada_varredura', motivo=reason, stop_enviado=sent,
                                pwm_solicitado=requested_pwm, adc_referencia=self.reference_adc,
                                **details)
        print(f'STOP · {reason}', flush=True)

    def stop(self):
        self.begin_stop('parada_pelo_painel', self.latest_measurement)

    def close(self):
        self.stop()

    def abort_recording(self, message, reason):
        self.zero_since_ms = None
        self.begin_stop(reason, self.latest_measurement)
        if reason == 'erro_gravacao':
            self.stop_recording(message, reason=reason)

    def finish(self, confirmed):
        self.confirmed_stop = confirmed
        self.phase = 'fim'
        state = 'parada_confirmada' if confirmed else 'parada_sem_confirmacao'
        if self.recorder:
            sample = self.latest_measurement
            self.recorder.event(
                state, motivo_parada=self.stop_reason,
                duracao_desde_stop_s=round(monotonic() - self.stop_at, 3),
                tempo_arduino_ms=sample['t'] if sample else None,
                pwm_aplicado=sample['pwm'] if sample else None,
                encoder_contagens=sample['enc'] if sample else None,
            )
        print(state, flush=True)
        self.stop_recording(reason=state)
        super().close()

    def poll_coast(self, now):
        recent = now - self.last_telemetry_at <= SILENCE_SECONDS
        if recent and self.latest_measurement['pwm'] == 0:
            sample_ms = self.latest_measurement['t']
            still = self.zero_since_ms is not None and (
                ((sample_ms - self.zero_since_ms) & MASK32) >= STATIONARY_MS
            )
            captured_five_seconds = self.stop_sample_ms is None or (
                ((sample_ms - self.stop_sample_ms) & MASK32) >= 5000
            )
            if now - self.stop_at >= 5 and captured_five_seconds and still:
                self.finish(True)
        elif now - self.last_stop_attempt >= .2:
            if self.connection is None:
                try:
                    self.connection = serial.Serial(self.port_name, SERIAL_BAUD, timeout=0,
                                                    write_timeout=.1, exclusive=True)
                except OSError:
                    pass
            self.send_stop()
        if self.phase == 'desacelerar' and now - max(self.stop_at, self.last_telemetry_at) >= 5:
            self.finish(False)

    def poll(self):
        try:
            now = monotonic()
            if self.phase in ('estabilizar', 'repouso', 'subida') and now - self.last_telemetry_at > SILENCE_SECONDS:
                self.begin_stop('perda_telemetria', self.latest_measurement)
            if self.connection:
                self.receive_telemetry()
            now = monotonic()
            if self.phase == 'conectar' and (not self.connection or now - self.connected_at >= 6):
                self.begin_stop('sem_telemetria_inicial')
            if self.phase == 'estabilizar' and now - self.connected_at >= 10:
                self.begin_stop('repouso_inicial_nao_confirmado', self.latest_measurement)
            if self.phase == 'desacelerar':
                self.poll_coast(now)
            elif self.phase != 'conectar':
                self.update_motor_command(now, now - self.last_telemetry_at <= SILENCE_SECONDS)
            if self.phase != 'fim':
                if self.latest_measurement is not None:
                    self.measurements(self.latest_measurement)
                    self.current_note.set('Leitura bruta do sensor em contagens ADC')
                self.show_progress()
        except serial.SerialException as error:
            self.begin_stop('erro_serial', self.latest_measurement)
            if self.connection:
                self.connection.close()
                self.connection = None
            self.receive_buffer.clear()
            self.zero_since_ms = None
            if self.recorder and not self.error_count:
                self.recorder.event('erro_serial', detalhe=str(error))
            self.error_count += 1
        except (OSError, ValueError) as error:
            self.abort_recording(str(error), 'erro_gravacao')
        finally:
            if self.phase != 'fim':
                self.update_connection_state()
                self.poll_id = self.after(10, self.poll)

    def show_progress(self):
        if self.phase == 'estabilizar':
            self.status.set('Aguardando o encoder estabilizar com PWM 0')
        elif self.phase == 'repouso':
            self.status.set('Registrando 3 s de repouso com PWM 0')
        elif self.phase == 'subida':
            if self.step_ms:
                seconds = (self.step_elapsed_ms(self.latest_measurement) or 0) / 1000
                progress = f'{seconds:.2f} de {self.step_ms / 1000:g} s'
            else:
                turns = self.progress(self.latest_measurement) / CPR
                progress = f'{turns:.2f} de {TURN_TARGET} voltas'
            self.status.set(f'PWM {LEVELS[self.level_index]} · {progress}')
        elif self.phase == 'desacelerar':
            self.status.set(f'Gravando a desaceleração · {self.stop_reason}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--porta', default='/dev/ttyUSB0')
    parser.add_argument('--condicao', help='Descrição da condição mecânica do ensaio')
    parser.add_argument('--massa-parafuso-g', type=float)
    parser.add_argument('--segundos-por-patamar', type=int)
    parser.add_argument('--sem-corte-adc', action='store_true',
                        help='Registra o ADC sem usar o desvio como critério de parada.')
    args = parser.parse_args()
    if args.segundos_por_patamar is not None and args.segundos_por_patamar <= 0:
        parser.error('Informe uma duração positiva por patamar.')
    if args.massa_parafuso_g is not None and not 0 < args.massa_parafuso_g < float('inf'):
        parser.error('A massa do parafuso deve ser positiva e finita.')
    step_ms = args.segundos_por_patamar * 1000 if args.segundos_por_patamar else None
    panel = TurnSweep(args.porta, step_ms, adc_limit=None if args.sem_corte_adc else ADC_LIMIT,
                      condition=args.condicao, screw_mass_g=args.massa_parafuso_g)
    panel.mainloop()
    sys.exit(0 if panel.confirmed_stop else 1)
