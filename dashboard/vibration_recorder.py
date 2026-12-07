"""CSV de vibracao separado, com relogio, sequencia e deteccao de perdas."""
import csv
from pathlib import Path

KEYS = ('ax', 'ay', 'az', 'temp', 'gx', 'gy', 'gz')
COLUMNS = ('tempo_s', 'tempo_arduino_ms', 'sequencia', 'mpu_ok', 'perdidas',
           'intervalo_ms', 'reinicio', 'saturado', 'ensaio_id', 'mpu_id') + tuple(k + '_raw' for k in KEYS) + (
           'ax_g', 'ay_g', 'az_g', 'temperatura_c', 'gx_graus_s', 'gy_graus_s', 'gz_graus_s')

class VibrationRecorder:
    def __init__(self, path, trial_id):
        self.path = Path(path)
        self.file = self.path.open('x', newline='', encoding='utf-8')
        self.writer = csv.writer(self.file)
        self.writer.writerow(COLUMNS)
        self.file.flush()
        self.trial_id = trial_id
        self.previous = None
        self.elapsed = 0
        self.rows_written = 0

    def record(self, m):
        lost, dt, reset = 0, '', 0
        if self.previous is not None:
            seq_delta = (m['seq'] - self.previous['seq']) & 0xffffffff
            dt = (m['t'] - self.previous['t']) & 0xffffffff
            if seq_delta == 0 or seq_delta >= 0x80000000 or dt >= 0x80000000:
                reset = 1
                self.elapsed = 0
            else:
                lost = max(0, seq_delta - 1)
                self.elapsed += dt
        self.writer.writerow((self.elapsed / 1000, m['t'], m['seq'], m['mpu_ok'], lost,
                              dt, reset, m.get('saturado', ''), self.trial_id, m.get('mpu_id', ''),
                              *(m.get(k + '_raw', '') for k in KEYS),
                              *(m.get(k, '') for k in KEYS)))
        self.previous = m
        self.rows_written += 1
        if self.rows_written % 100 == 0:
            self.file.flush()
        return bool(reset)

    def close(self):
        self.file.close()
