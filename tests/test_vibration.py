import csv
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'dashboard'))
from protocol import decode_line, decode_vibration
from vibration_recorder import VibrationRecorder

class VibrationTests(unittest.TestCase):
    def message(self, t=10, seq=5, ok=1):
        return decode_vibration(f'VIB,1,{t},{seq},{ok},4096,-4096,32767,340,131,-131,0'.encode())

    def test_scales_and_saturation(self):
        m = self.message()
        self.assertEqual((m['ax'], m['ay'], m['gx'], m['gy']), (1, -1, 1, -1))
        self.assertEqual(m['saturado'], 1)
        self.assertAlmostEqual(m['temp'], 37.53)
        slow = decode_line(b'MOTOR,3,10,50,0,0,512,0,1440,1,4096,0,0,340,131,0,0')
        self.assertEqual(slow['ax'], m['ax'])

    def test_invalid_packets(self):
        for line in (b'VIB,1', b'VIB,1,1,1,2,0,0,0,0,0,0,0',
                     b'VIB,1,1,1,1,32768,0,0,0,0,0,0',
                     b'VIB,1,-1,1,1,0,0,0,0,0,0,0'):
            with self.assertRaises(ValueError):
                decode_vibration(line)

    def test_loss_failure_reset_and_wrap(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'vib.csv'
            recorder = VibrationRecorder(path, 'test-id')
            recorder.record(self.message(t=0xfffffffe, seq=0xfffffffe))
            self.assertFalse(recorder.record(self.message(t=2, seq=0)))
            recorder.record(self.message(t=4, seq=1, ok=0))
            self.assertTrue(recorder.record(self.message(t=0, seq=0)))
            recorder.close()
            with path.open() as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(rows[1]['perdidas'], '1')
            self.assertEqual(rows[1]['intervalo_ms'], '4')
            self.assertEqual(rows[2]['ax_g'], '')
            self.assertEqual(rows[3]['reinicio'], '1')
            self.assertEqual(rows[3]['tempo_s'], '0.0')
            self.assertEqual(rows[0]['ensaio_id'], 'test-id')

    def test_detected_mpu6500_temperature_and_identity(self):
        m = decode_vibration(b'VIB,2,10,5,1,4096,0,0,1404,131,0,0,112')
        self.assertEqual(m['mpu_id'], 0x70)
        self.assertAlmostEqual(m['temp'], 25.20523, places=4)
        self.assertEqual(m['ax'], 1)
        slow = decode_line(b'MOTOR,4,10,50,0,0,512,0,1440,1,4096,0,0,1404,131,0,0,112')
        self.assertEqual(slow['temp'], m['temp'])
        with self.assertRaises(ValueError):
            decode_vibration(b'VIB,2,10,5,1,4096,0,0,1404,131,0,0,113')
