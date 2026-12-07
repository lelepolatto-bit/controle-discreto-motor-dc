import csv
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'dashboard'))
from protocol import decode_line
from csv_recorder import CsvRecorder

class MpuTests(unittest.TestCase):
    def line(self, status=1):
        return f'MOTOR,2,100,50,0,0,512,0,1440,{status},16384,-16384,0,340,131,-131,0'.encode()

    def test_units(self):
        m = decode_line(self.line())
        self.assertEqual((m['ax'], m['ay'], m['gx'], m['gy']), (1, -1, 1, -1))
        self.assertAlmostEqual(m['temp'], 37.53)

    def test_csv_failure_does_not_reuse_values(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'test.csv'
            recorder = CsvRecorder(path)
            recorder.record(decode_line(self.line()), 0)
            failed = decode_line(self.line(0))
            failed['t'] = 150
            recorder.record(failed, 0)
            recorder.close()
            with path.open() as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(rows[0]['aceleracao_x_g'], '1.0')
            self.assertEqual(rows[0]['mpu_ax_raw'], '16384')
            self.assertEqual(rows[1]['mpu_ok'], '0')
            self.assertEqual(rows[1]['aceleracao_x_g'], '')

    def test_invalid_raw_rejected(self):
        with self.assertRaises(ValueError):
            decode_line(self.line().replace(b'16384,', b'32768,', 1))
