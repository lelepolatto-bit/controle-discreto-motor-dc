"""Varredura de 1,7 s por patamar. Só executar após preparar a bancada e liberar o eixo."""
import argparse
import csv
from datetime import datetime
from pathlib import Path
from statistics import median
import sys
from time import monotonic
from unittest.mock import patch

from conferir_voltas import turns

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'dashboard'))
from app import Dashboard, RAW_DIR, filedialog


STEP_MS = 1700


def read_encoder(encoder_path):
    with encoder_path.open(newline='', encoding='utf-8-sig') as stream:
        revolutions = turns(list(csv.DictReader(stream)))
    if any(abs(row[-1]) > 0.01 * row[-2] for row in revolutions):
        raise ValueError('Desvio por volta acima de 1% do CPR configurado.')
    return revolutions[0][-2], revolutions[0][0]


def read_profile():
    profile = ROOT / 'protocolos' / 'perfil_pwm_10_a_cada_1p7s.csv'
    with profile.open(newline='', encoding='utf8') as stream:
        steps = [(int(r['tempo_planejado_desde_primeiro_degrau_ms']), int(r['pwm_solicitado'])) for r in csv.DictReader(stream)]
    levels = [*range(50, 251, 10), 255, 0]
    if steps != [(STEP_MS*i, pwm) for i, pwm in enumerate(levels)]:
        raise ValueError('Perfil inesperado.')
    return levels


class Sweep(Dashboard):
    def __init__(self, cpr, source, levels, port):
        super().__init__()
        self.measured_cpr = cpr
        self.cpr_source = source
        self.firmware_cpr = None
        self.slider.configure(state='disabled')
        self.levels = levels
        self.phase = 'conectar'
        self.index = 0
        self.phase_start = monotonic()
        self.samples_idle = []
        self.last_sample_ms = None
        self.last_motion = 0
        self.port.set(port)
        for field in self.calibration.values():
            field.set('')
        self.toggle_connection()
        self.after(10,self.tick)

    def stop(self):
        # PARAR cancela também a partida agendada enquanto se mede o repouso.
        if self.phase in ('conectar', 'repouso', 'varrer'):
            self.phase = 'desacelerar'
            self.phase_start = monotonic()
            super().stop()
            if self.recorder:
                self.recorder.event('parada_varredura', motivo='parada_painel')
            return
        super().stop()

    def stop_sweep(self, reason):
        self.phase = 'desacelerar'
        self.phase_start = monotonic()
        self.stop()
        if self.recorder:
            self.recorder.event('parada_varredura', motivo=reason)
        print('STOP',reason,flush=True)

    def process_telemetry_line(self):
        previous = self.latest_measurement
        super().process_telemetry_line()
        m = self.latest_measurement
        if m is None or m is previous:
            return
        now = monotonic()
        previous_ms, self.last_sample_ms = self.last_sample_ms, m['t']
        if self.phase == 'repouso':
            if m['pwm'] or m['delta']:
                self.stop_sweep('repouso_instavel')
            else:
                self.samples_idle.append(m['adc'])
        if self.phase != 'varrer':
            return
        if m['delta']:
            self.last_motion = now
        reason = None
        if (m['t']-previous_ms) % 2**32 != m['dt'] or m['dt'] > 75:
            reason = 'tempo_descontinuo'
        elif m['cpr'] != self.firmware_cpr:
            reason = 'escala_alterada'
        elif abs(m['delta'])*60000 >= 850*self.measured_cpr*m['dt']:
            reason = 'margem_velocidade_850rpm'
        elif abs(m['adc']-self.offset) >= 32:
            reason = 'desvio_adc_32_contagens'
        elif now-self.last_motion >= .15:
            reason = 'sem_giro'
        elif now-self.sent_at > .12 and m['pwm'] != self.levels[self.index]:
            reason = 'pwm_divergente'
        if reason:
            self.stop_sweep(reason)

    def measurements(self, measurement):
        display = measurement.copy()
        display['rpm'] = measurement['delta']*60000 / (measurement['dt']*self.measured_cpr)
        display['angle'] = (measurement['enc'] % self.measured_cpr)*360 / self.measured_cpr
        super().measurements(display)

    def apply_step(self, now):
        level = self.levels[self.index]
        self.pwm.set(level)
        self.send(f'PWM,{level}')
        self.sent_at = self.last_command_at = now
        self.recorder.event('comando_patamar', pwm=level, instante_pc_desde_inicio_s=now-self.phase_start,
                            ultimo_t_arduino_ms=self.last_sample_ms)

    def tick(self):
        now = monotonic()
        try:
            if self.phase == 'conectar':
                if self.latest_measurement:
                    self.firmware_cpr = self.latest_measurement['cpr']
                    if self.latest_measurement['pwm']:
                        raise ValueError('Estado inicial ou CPR incompatível')
                    path = RAW_DIR / datetime.now().strftime('varredura_%Y%m%d_%H%M%S_%f.csv')
                    with patch.object(filedialog, 'asksaveasfilename', return_value=str(path)):
                        self.toggle_recording()
                    if not self.recorder:
                        raise RuntimeError('Falha ao abrir gravação')
                    self.recorder.event('condicoes', fonte_cpr=self.cpr_source, cpr_medido_saida=self.measured_cpr,
                                        cpr_firmware=self.firmware_cpr, limite_motor_a_informado=1.8,
                                        limite_saida_rpm=1000, margem_parada_rpm=850, corte_delta_adc=32,
                                        pwms=self.levels, intervalo_ms=STEP_MS)
                    print(path,flush=True)
                    self.phase, self.phase_start = 'repouso',now
                elif now-self.phase_start > 6:
                    raise TimeoutError('Sem telemetria')
            elif not self.recorder or now-self.last_telemetry_at > .12:
                raise RuntimeError('Falha de aquisição')
            elif self.phase == 'repouso' and now-self.phase_start >= 3:
                if len(self.samples_idle)<50 or max(self.samples_idle)-min(self.samples_idle)>10:
                    raise ValueError('ADC instável no repouso')
                self.offset=median(self.samples_idle)
                self.start()
                if not self.running:
                    raise RuntimeError('Falha ao iniciar')
                self.phase, self.phase_start, self.last_motion='varrer',now,now
                self.apply_step(now)
            elif self.phase == 'varrer':
                if not self.running or self.pwm.get()!=self.levels[self.index]:
                    self.stop_sweep('intervencao_painel')
                elif (now-self.phase_start)*1000 >= STEP_MS*(self.index+1):
                    self.index += 1
                    if self.levels[self.index] == 0:
                        self.stop_sweep('perfil_concluido')
                    elif (now-self.phase_start)*1000-STEP_MS*self.index > 80:
                        self.stop_sweep('atraso_no_patamar')
                    else:
                        self.apply_step(now)
            elif self.phase == 'desacelerar':
                if self.latest_measurement['pwm']:
                    self.stop()
                if now-self.phase_start >= 5 and not self.latest_measurement['pwm'] and not self.latest_measurement['delta']:
                    self.stop_recording(reason='fim_varredura')
                    self.close()
                    return
                if now-self.phase_start > 10:
                    raise RuntimeError('Parada sem confirmação')
            self.after(10,self.tick)
        except Exception as exc:
            self.stop()
            self.stop_recording(reason=str(exc))
            print('Interrompido',exc,flush=True)
            self.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    scale = parser.add_mutually_exclusive_group(required=True)
    scale.add_argument('--ensaio-encoder',type=Path)
    scale.add_argument('--cpr-medido-saida',type=int,help='Contagens medidas por volta completa da saída')
    parser.add_argument('--porta',default='/dev/ttyUSB0')
    args = parser.parse_args()
    if args.ensaio_encoder:
        cpr, source = read_encoder(args.ensaio_encoder)
    else:
        cpr, source = args.cpr_medido_saida, 'medição anterior de uma volta na saída informada pela operadora'
    if cpr <= 0:
        parser.error('CPR deve ser positivo.')
    Sweep(cpr, source, read_profile(), args.porta).mainloop()
