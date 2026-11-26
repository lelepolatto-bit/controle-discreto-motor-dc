import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'dashboard'))
from protocol import decode_line, current_amperes


class ProtocolTests(unittest.TestCase):
    def test_physical_units(self):
        d = decode_line(b'MOTOR,1,100,50,360,72,512,127,1440\n')
        self.assertEqual(d['angle'], 90)
        self.assertEqual(d['rpm'], 60)
        self.assertAlmostEqual(current_amperes(512, 5, 2.5, .1), .0244379, places=5)

    def test_negative_current_is_clamped_to_zero(self):
        self.assertEqual(current_amperes(513, 5.0, 2.510, .100), 0.0)
        self.assertGreater(current_amperes(514, 5.0, 2.510, .100), 0.0)

    def test_reverse(self):
        d = decode_line(b'MOTOR,1,100,50,-360,-72,0,0,1440')
        self.assertEqual(d['angle'], 270)
        self.assertEqual(d['rpm'], -60)

    def test_bad_frames(self):
        for row in (b'', b'MOTOR,2,1,50,0,0,1,0,1440',
                    b'MOTOR,1,1,0,0,0,1,0,1440', b'MOTOR,1,1,50,0,0,1024,0,1440'):
            with self.assertRaises(ValueError): decode_line(row)
        for sensitivity in (0, -1, float('nan')):
            with self.assertRaises(ValueError): current_amperes(512, 5, 0, sensitivity)
