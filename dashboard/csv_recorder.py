"""Aquisicao integral com o relogio do Arduino e um diario em JSON Lines."""
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
from uuid import uuid4

from protocol import ADC_MAX, UINT32_MAX, signed_current_amperes

CSV_COLUMNS = (
    'tempo_s', 'tempo_arduino_ms', 'pwm_enviado', 'pwm_aplicado',
    'corrente_adc', 'tensao_sensor_v', 'corrente_a',
    'encoder_contagens', 'angulo_graus', 'velocidade_rpm',
    'ensaio_id', 'amostra', 'segmento', 'intervalo_arduino_ms',
    'intervalo_entre_recebidas_ms', 'lacuna_ms', 'encoder_delta_contagens',
    'encoder_cpr', 'corrente_sem_limite_a',
)

MPU_KEYS = ('ax', 'ay', 'az', 'temp', 'gx', 'gy', 'gz')
CSV_COLUMNS += ('mpu_ok', 'mpu_id') + tuple('mpu_' + k + '_raw' for k in MPU_KEYS) + (
    'aceleracao_x_g', 'aceleracao_y_g', 'aceleracao_z_g', 'temperatura_mpu_c',
    'giro_x_graus_s', 'giro_y_graus_s', 'giro_z_graus_s',
)

CLOCK_RESET = 'reinicio_relogio'


class CsvRecorder:
    def __init__(self, path, calibration=None, vref=None, *, events_path=None, metadata=None):
        self.path = Path(path)
        self.events_path = (
            Path(events_path) if events_path is not None else self.path.with_suffix('.eventos.jsonl')
        )
        self.calibration = calibration
        self.vref = calibration[0] if calibration is not None else vref
        self.trial_id = uuid4().hex
        self.rows_written = 0
        self.segment = 0
        self.previous_time_ms = None
        self.elapsed_ms = 0
        self.file = self.path.open('x', newline='', encoding='utf-8')
        try:
            self.events = self.events_path.open('x', encoding='utf-8')
        except OSError:
            self.file.close()
            self.path.unlink()
            raise
        try:
            self.writer = csv.writer(self.file)
            self.writer.writerow(CSV_COLUMNS)
            self.file.flush()
            self.event(
                'inicio', csv=self.path.name, contexto=metadata or {},
                calibracao={
                    'vref_v': self.vref,
                    'zero_v': None if calibration is None else calibration[1],
                    'sensibilidade_v_a': None if calibration is None else calibration[2],
                },
            )
        except (OSError, ValueError, TypeError):
            try:
                self.file.close()
                self.events.close()
            finally:
                self.path.unlink()
                self.events_path.unlink()
            raise

    def event(self, kind, **details):
        item = {
            'tipo': kind, 'ensaio_id': self.trial_id,
            'hora_utc': datetime.now(timezone.utc).isoformat(timespec='milliseconds'),
            'amostras_gravadas': self.rows_written, **details,
        }
        self.events.write(json.dumps(item, ensure_ascii=False, allow_nan=False) + '\n')
        self.events.flush()

    def record(self, measurement, sent_pwm):
        now_ms = measurement['t']
        sample_interval = measurement['dt']
        received_interval = None
        missing_ms = None
        timing_event = None
        if self.previous_time_ms is not None:
            received_interval = (now_ms - self.previous_time_ms) & UINT32_MAX
            if received_interval == 0:
                timing_event = 'tempo_repetido'
            elif received_interval >= 0x80000000:
                timing_event = CLOCK_RESET
                received_interval = None
                self.segment += 1
                self.elapsed_ms = 0
            else:
                self.elapsed_ms += received_interval
                if received_interval > sample_interval:
                    missing_ms = received_interval - sample_interval
                    timing_event = 'lacuna_telemetria'
                elif received_interval < sample_interval:
                    timing_event = 'intervalo_inconsistente'
                elif now_ms < self.previous_time_ms:
                    timing_event = 'retorno_contador_32_bits'

        voltage = ''
        amps = ''
        signed_amps = ''
        if self.vref is not None:
            voltage = f'{measurement["adc"] * self.vref / ADC_MAX:.6f}'
        if self.calibration is not None:
            current = signed_current_amperes(measurement['adc'], *self.calibration)
            signed_amps = f'{current:.6f}'
            amps = f'{max(0.0, current):.6f}'
        self.writer.writerow((
            f'{self.elapsed_ms / 1000:.3f}', now_ms, sent_pwm, measurement['pwm'],
            measurement['adc'], voltage, amps, measurement['enc'],
            f'{measurement["angle"]:.6f}', f'{measurement["rpm"]:.6f}',
            self.trial_id, self.rows_written + 1, self.segment, sample_interval,
            received_interval, missing_ms, measurement['delta'], measurement['cpr'],
            signed_amps, measurement.get('mpu_ok'), measurement.get('mpu_id'),
            *(measurement.get(k + '_raw', '') for k in MPU_KEYS),
            *(measurement.get(k, '') for k in MPU_KEYS),
        ))
        self.file.flush()
        self.rows_written += 1
        previous_time_ms = self.previous_time_ms
        self.previous_time_ms = now_ms
        if timing_event:
            self.event(
                timing_event, segmento=self.segment, tempo_arduino_ms=now_ms,
                tempo_arduino_anterior_ms=previous_time_ms, intervalo_arduino_ms=sample_interval,
                intervalo_entre_recebidas_ms=received_interval, lacuna_ms=missing_ms,
            )
        return timing_event

    def close(self, reason='parada_gravacao'):
        if self.file.closed:
            return
        try:
            self.event('fim', motivo=reason)
        finally:
            try:
                self.file.close()
            finally:
                self.events.close()
