import json
from pathlib import Path
import sys
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'dashboard'))
from protocol import decode_line, TelemetryStream, LEGACY_HEADER

HELLO = dict(type='hello', device='motor_controle', protocol=2, pwm_max=255, ramp_ms=5000, sample_ms=20)
DATA = dict(type='data', seq=10, t=200, dt=20, enc=480, de=48, adc=532,
            lo=530, hi=534, n=192, pwm=60, ref=50, on=1, fault=0, ee=0, drop=0, late=0)

class ProtocolTests(unittest.TestCase):
    def test_v2_and_parameter_changes(self):
        self.assertEqual(decode_line(json.dumps(HELLO)), dict(HELLO, format='v2'))
        self.assertEqual(decode_line(json.dumps(DATA)), dict(DATA, format='v2'))
        self.assertEqual(decode_line(json.dumps(dict(HELLO, sample_ms=50)))['sample_ms'], 50)
        for wrong in (dict(HELLO, protocol=1), dict(DATA, adc=True), dict(DATA, dt=0),
                      dict(DATA, lo=600), dict(DATA, fault=4)):
            with self.assertRaises(ValueError):
                decode_line(json.dumps(wrong))

    def test_actual_legacy_lines(self):
        stream = TelemetryStream()
        stream.feed(b'g = rampa 0-120 em 5 s | p = parar\r\n')
        stream.feed(LEGACY_HEADER.encode() + b'\r\n')
        self.assertTrue(stream.feed(b'100,0.1,0.000,1,0\r\n200,0.0,0.000,5,0\r\n'))
        self.assertEqual(stream.received, 2)
        self.assertEqual(stream.invalid, 0)
        self.assertEqual(stream.latest['de'], 4)
        self.assertEqual(stream.latest['dt'], 100)

    def test_fragments_and_data_before_hello(self):
        stream = TelemetryStream()
        payload = json.dumps(DATA).encode() + b'\n'
        self.assertFalse(stream.feed(payload[:30]))
        self.assertTrue(stream.feed(payload[30:]))
        self.assertEqual(stream.latest['enc'], 480)
        stream.feed(json.dumps(HELLO).encode() + b'\n')
        self.assertEqual(stream.received, 1)

    def test_corrupt_and_oversized_lines_recover(self):
        stream = TelemetryStream()
        stream.feed(b'\xff\n' + b'x' * 5000 + b'\n')
        self.assertEqual(stream.invalid, 2)
        self.assertTrue(stream.feed(b'100,512.1,2.503,1,0\n'))
        self.assertEqual(stream.latest['adc'], 512.1)
        for line in ('100,nan,2.5,1,0', '100,500,inf,1,0', '100,500,2.5,1,256'):
            with self.assertRaises(ValueError):
                decode_line(line)

    def test_wrap_reset_and_missing_samples(self):
        stream = TelemetryStream()
        stream.feed(b'4294967290,512,2.5,2147483647,0\n10,512,2.5,-2147483648,0\n')
        self.assertEqual(stream.latest['dt'], 16)
        self.assertEqual(stream.latest['de'], 1)
        stream.feed(b'1,512,2.5,0,0\n')
        self.assertIsNone(stream.latest['dt'])
        for seq in (10, 13, 0):
            stream.feed(json.dumps(dict(DATA, seq=seq)).encode() + b'\n')
            self.assertEqual(stream.missing, 2 if seq == 13 else 0)

if __name__ == '__main__':
    unittest.main()
