import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'dashboard'))
from protocol import decode_line, current_amperes, decode_firmware_status


class ProtocolTests(unittest.TestCase):
    def test_physical_units(self):
        d = decode_line(b'MOTOR,1,100,50,360,72,512,127,1440\n')
        self.assertEqual(d['angle'], 90)
        self.assertEqual(d['rpm'], 60)
        self.assertAlmostEqual(current_amperes(512, 5, 2.5, .1), .0244379, places=5)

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


class FirmwareStatusTests(unittest.TestCase):
    def test_research_status_and_positive_convention(self):
        info = decode_firmware_status(b'STATUS,1,110,1,0,-1,1,10,300\n')
        self.assertEqual(info['pwm_max'], 110)
        self.assertEqual(info['encoder_sign'], -1)
        self.assertEqual(info['motor_direction'], 1)
        self.assertEqual(info['current_trip'], 0)

    def test_invalid_status_is_rejected(self):
        for line in (b'STATUS,1,256,1,0,-1,1,10,300',
                     b'STATUS,1,110,1,0,0,1,10,300',
                     b'STATUS,1,110,1,2,-1,1,10,300', b'STATUS,1'):
            with self.assertRaises(ValueError): decode_firmware_status(line)
