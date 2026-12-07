"""Patamares de 5 s pela mesma classe Dashboard do painel, firmware normal.

Exemplo: python dashboard/bench_measure.py --perfil patamares --saida dados/ensaio
PARAR, alteracao manual do PWM ou perda de comunicacao interrompem a sequencia.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from statistics import mean, pstdev
import subprocess
import time

from app import Dashboard
from csv_recorder import CsvRecorder

PROFILES = {
    'patamares': [0, 48, 64, 96, 128, 160, 192, 224, 255, 192, 128, 64, 0],
    'ajuste': [0, 96, 128, 160, 112, 144, 96, 160, 0],
    'validacao': [0, 96, 144, 112, 160, 128, 96, 0],
}


class BenchRun(Dashboard):
    def __init__(self, port, profile, output):
        self.automating = False
        self.internal_stop = False
        super().__init__()
        self.title(f'Motor DC — ensaio {profile}; PARAR cancela a sequência')
        self.prefix = Path(output)
        self.prefix.parent.mkdir(parents=True, exist_ok=True)
        self.csv_path = self.prefix.with_suffix('.csv')
        self.json_path = self.prefix.with_suffix('.json')
        if self.csv_path.exists() or self.json_path.exists():
            self.destroy()
            raise ValueError('Escolha um nome novo; nao substituir ensaio existente.')
        self.profile = profile
        self.targets = PROFILES[profile]
        self.phase = 'conexao'
        self.zero_samples = []
        self.failure = None
        self.stage = None
        self.stage_start_ms = None
        self.last_t = None
        self.opened_at = time.monotonic()
        self.metadata = {
            'inicio_utc': datetime.now(timezone.utc).isoformat(),
            'perfil': profile, 'sequencia_pwm': self.targets, 'patamar_nominal_s': 5,
            'fonte_v_informada': 12, 'va_medida_neste_ensaio': None,
            'reducao_informada': 6, 'encoder_posicao': 'saida', 'encoder_cpr': 1440,
            'carga': 'disco PLA; massa/geometria nao medidas',
            'vref_nominal_v': 5, 'sensibilidade_nominal_v_a': .1,
            'calibracao_ganho_verificada': False, 'eventos': [],
            'git_base': subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip(),
            'sha256_fontes': {},
        }
        root = Path(__file__).resolve().parents[1]
        for name in ('dashboard/bench_measure.py', 'dashboard/app.py', 'dashboard/csv_recorder.py',
                     'firmware/include/config.h', 'firmware/src/main.c'):
            self.metadata['sha256_fontes'][name] = hashlib.sha256((root/name).read_bytes()).hexdigest()
        self.port.set(port)
        self.toggle_connection()
        self.automating = True
        self.advance_id = self.after(50, self.advance)

    def stop(self):
        if getattr(self, 'automating', False) and not self.internal_stop:
            self.failure = 'PARAR ou interrupcao do painel durante a sequencia.'
        super().stop()

    def process_telemetry_line(self):
        previous = self.latest_measurement
        super().process_telemetry_line()
        sample = self.latest_measurement
        if sample is None or (previous and previous['t'] == sample['t']):
            return
        if self.phase == 'zero':
            self.zero_samples.append(dict(sample))
        if self.phase == 'sequencia':
            if self.last_t is not None and (sample['t']-self.last_t) & 0xffffffff >= 0x80000000:
                self.failure = 'Relogio da placa reiniciou.'
            self.last_t = sample['t']
            if sample['delta'] != 0:
                self.last_movement_at = time.monotonic()

    def set_stage(self, index):
        self.stage = index
        target = self.targets[index]
        self.stage_start_ms = self.latest_measurement['t']
        self.last_movement_at = time.monotonic()
        if target == 0:
            self.internal_stop = True
            self.stop()
            self.internal_stop = False
        else:
            self.pwm.set(target)
            self.start()
            if not self.running:
                raise RuntimeError('Painel recusou o inicio do acionamento.')
            self.send(f'PWM,{target}')
            self.last_command_at = time.monotonic()
        self.metadata['eventos'].append({
            'etapa': index, 'pwm': target, 'ultimo_t_arduino_ms': self.stage_start_ms,
            'utc': datetime.now(timezone.utc).isoformat(),
        })
        print(f'{self.profile}: etapa {index+1}/{len(self.targets)}, PWM={target}, 5 s', flush=True)

    def advance(self):
        try:
            if self.failure:
                raise RuntimeError(self.failure)
            if not self.connection:
                raise RuntimeError(self.status.get())
            if time.monotonic()-self.opened_at > 12+len(self.targets)*6:
                raise RuntimeError('Prazo total excedido.')
            if self.phase == 'conexao':
                if self.firmware_info and self.latest_measurement:
                    info = self.firmware_info
                    if (info['research'] or info['current_trip'] or info['pwm_max'] != 255
                            or info['sample_ms'] != 10 or info['encoder_sign'] != -1
                            or info['motor_direction'] != 1):
                        raise RuntimeError(f'Firmware diferente do perfil normal validado: {info}')
                    self.metadata['firmware_status'] = info
                    self.phase = 'zero'
                elif time.monotonic()-self.opened_at > 8:
                    raise RuntimeError('STATUS/telemetria ausentes.')
            elif self.phase == 'zero' and len(self.zero_samples) >= 200:
                samples = self.zero_samples[-150:]
                adc = [row['adc'] for row in samples]
                if any(row['pwm'] or abs(row['delta']) > 1 for row in samples):
                    raise RuntimeError('Movimento/acionamento durante calibracao de zero.')
                if not 480 < mean(adc) < 540 or max(adc)-min(adc) > 12:
                    raise RuntimeError('Zero ADC inesperado ou instavel.')
                zero_v = mean(adc)*5/1023
                self.metadata.update(zero_adc=mean(adc), zero_adc_desvio=pstdev(adc),
                                     zero_v=zero_v, amostras_zero=len(adc))
                self.calibration['vref'].set('5')
                self.calibration['zero'].set(str(zero_v))
                self.calibration['sensitivity'].set('.100')
                self.recorder = CsvRecorder(self.csv_path, (5, zero_v, .1), 5)
                for entry in self.calibration_entries:
                    entry.configure(state='disabled')
                self.phase = 'sequencia'
                self.last_movement_at = time.monotonic()
                print(f'Zero ADC={mean(adc):.4f}; iniciando aquisicao 100 Hz.', flush=True)
                self.set_stage(0)
            elif self.phase == 'sequencia':
                target = self.targets[self.stage]
                if self.recorder is None:
                    raise RuntimeError('Arquivo de aquisicao encerrado antes do fim.')
                if self.pwm.get() != target or bool(self.running) != bool(target):
                    raise RuntimeError('Comando manual/estado alterado; sequencia interrompida.')
                if target and time.monotonic()-self.last_movement_at > 2:
                    raise RuntimeError('Ausencia de movimento por 2 s; ensaio interrompido.')
                elapsed = (self.latest_measurement['t']-self.stage_start_ms) & 0xffffffff
                if elapsed >= 5000:
                    if self.stage+1 == len(self.targets):
                        self.finish_run()
                        return
                    self.set_stage(self.stage+1)
            self.advance_id = self.after(25, self.advance)
        except Exception as error:
            self.finish_run(str(error))

    def finish_run(self, error=None):
        if self.phase == 'fim':
            return
        self.phase = 'fim'
        self.failure = error
        self.automating = False
        self.stop()
        self.stop_recording()
        self.metadata['status'] = 'interrompido' if error else 'concluido'
        self.metadata['motivo'] = error
        self.metadata['fim_utc'] = datetime.now(timezone.utc).isoformat()
        if self.csv_path.exists():
            self.metadata['sha256_csv'] = hashlib.sha256(self.csv_path.read_bytes()).hexdigest()
        self.metadata['limites'] = ('Firmware normal mantido. Sem medicao automatica de Va; '
                                   'nenhuma nova constante eletrica atribuida por PWM.')
        self.json_path.write_text(json.dumps(self.metadata, ensure_ascii=False, indent=2)+'\n')
        print(f"Ensaio {self.metadata['status']}: {self.csv_path}; {error or 'STOP enviado.'}", flush=True)
        self.after(500, self.quit)

    def close(self):
        if getattr(self, '_closed', False):
            return
        self._closed = True
        self.after_cancel(self.advance_id)
        if self.phase != 'fim':
            self.finish_run('Janela fechada durante ensaio.')
        super().close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--porta', default='/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0')
    parser.add_argument('--perfil', choices=PROFILES, required=True)
    parser.add_argument('--saida', type=Path, required=True)
    args = parser.parse_args()
    app = BenchRun(args.porta, args.perfil, args.saida)
    try:
        app.mainloop()
    finally:
        app.close()
    if app.failure:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
