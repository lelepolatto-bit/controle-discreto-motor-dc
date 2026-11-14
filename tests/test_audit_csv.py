import csv
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'dashboard'))
from audit_csv import audit_csv, REQUIRED_COLUMNS
from csv_recorder import CsvRecorder
from protocol import decode_line


class AuditTests(unittest.TestCase):
    def test_idle_is_not_identification_and_current_missing_is_reported(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'idle.csv'
            with path.open('w', newline='') as file:
                writer = csv.writer(file)
                writer.writerow(REQUIRED_COLUMNS)
                writer.writerows([(0, 0, 0, 512, '', 0, 0), (.1, 0, 0, 513, '', 0, 0)])
            result = audit_csv(path)
            self.assertEqual(result['amostras_com_corrente_a'], 0)
            self.assertEqual(result['transicoes_pwm'], [])
            self.assertTrue(any('Sem variacao' in issue for issue in result['limitacoes']))
            self.assertEqual(result['baseline_adc_pwm_zero_rpm_zero']['media'], 512.5)
            self.assertEqual(len(result['sha256']), 64)

    def test_sampling_can_preserve_50ms_without_changing_app_default(self):
        with tempfile.TemporaryDirectory() as directory:
            raw = CsvRecorder(Path(directory)/'raw.csv', interval_ms=50)
            normal = CsvRecorder(Path(directory)/'normal.csv')
            try:
                for t in (50, 100, 150, 200):
                    sample = decode_line(f'MOTOR,1,{t},50,0,0,512,0,1440'.encode())
                    raw.record(sample, 0)
                    normal.record(sample, 0)
                self.assertEqual(raw.rows_written, 4)
                self.assertEqual(normal.rows_written, 2)
            finally:
                raw.close()
                normal.close()

    def test_invalid_interval_rejected_before_file_creation(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'bad.csv'
            with self.assertRaises(ValueError):
                CsvRecorder(path, interval_ms=0)
            self.assertFalse(path.exists())
