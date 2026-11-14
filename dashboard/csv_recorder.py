"""Gravacao a 10 Hz, usando o relogio das amostras do Arduino."""
import csv

from protocol import current_amperes

SAMPLE_INTERVAL_MS = 100
CSV_COLUMNS = (
    'tempo_s', 'tempo_arduino_ms', 'pwm_enviado', 'pwm_aplicado',
    'corrente_adc', 'tensao_sensor_v', 'corrente_a',
    'encoder_contagens', 'angulo_graus', 'velocidade_rpm',
)


class CsvRecorder:
    def __init__(self, path, calibration=None, vref=None, interval_ms=SAMPLE_INTERVAL_MS):
        if not isinstance(interval_ms, int) or interval_ms <= 0:
            raise ValueError("O intervalo deve ser um inteiro positivo em ms.")
        self.interval_ms = interval_ms
        # A calibracao e fixada no inicio para manter a mesma escala no arquivo.
        self.calibration = calibration
        self.vref = vref
        self.rows_written = 0
        self.previous_time_ms = None
        self.elapsed_ms = 0
        self.next_sample_ms = 0
        self.file = open(path, 'w', newline='', encoding='utf-8')
        try:
            self.writer = csv.writer(self.file)
            self.writer.writerow(CSV_COLUMNS)
            self.file.flush()
        except Exception:
            self.file.close()
            raise

    def record(self, measurement, sent_pwm):
        now_ms = measurement['t']
        if self.previous_time_ms is not None:
            elapsed = (now_ms - self.previous_time_ms) & 0xffffffff
            if elapsed >= 0x80000000:
                raise ValueError('Relogio do Arduino reiniciou; inicie outro arquivo.')
            self.elapsed_ms += elapsed
        self.previous_time_ms = now_ms

        if self.elapsed_ms < self.next_sample_ms:
            return False

        # Em uma falha de comunicacao, manter o tempo real e nao inventar linhas.
        self.next_sample_ms = (self.elapsed_ms // self.interval_ms + 1) * self.interval_ms
        voltage = ''
        amps = ''
        if self.vref is not None:
            voltage = f'{measurement["adc"] * self.vref / 1023:.6f}'
        if self.calibration is not None:
            amps = f'{current_amperes(measurement["adc"], *self.calibration):.6f}'
        self.writer.writerow((
            f'{self.elapsed_ms / 1000:.3f}', now_ms, sent_pwm, measurement['pwm'],
            measurement['adc'], voltage, amps, measurement['enc'],
            f'{measurement["angle"]:.6f}', f'{measurement["rpm"]:.6f}',
        ))
        self.file.flush()
        self.rows_written += 1
        return True

    def close(self):
        self.file.close()
