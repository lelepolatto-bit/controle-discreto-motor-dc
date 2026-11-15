import json
import math
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'dashboard'))
from motor_constants import RegimeCapture
from protocol import decode_line


def sample(t, pwm=255):
    return decode_line(f'MOTOR,1,{t},10,240,24,1,{pwm},1440'.encode())


class CaptureTests(unittest.TestCase):
    def test_recovers_known_constant_and_preserves_manual_origin(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'trial.csv'
            voltage = 2 + .1*(6*100*2*math.pi/60)
            capture = RegimeCapture(path, 2, voltage, 6, 1, (1023, 0, 1), 255)
            for t in range(100, 1101, 10):
                finished = capture.add(sample(t), 255)
                if t == 600:
                    capture.register_voltage(voltage)
            self.assertTrue(finished)
            result = capture.finish()
            self.assertAlmostEqual(result['ke_v_s_por_rad'], .1)
            self.assertAlmostEqual(result['kt_estimado_nm_por_a'], .1)
            self.assertEqual(result['amostras'], 101)
            self.assertEqual(result['leituras_multimetro_durante_coleta'][0]['tempo_s'], .5)
            self.assertEqual(json.loads(path.with_suffix('.json').read_text())['status'], 'concluido')

    def test_changed_pwm_and_incomplete_data_do_not_become_constants(self):
        with tempfile.TemporaryDirectory() as directory:
            capture = RegimeCapture(Path(directory)/'partial.csv', 1.35, 10.3, 6, 20, (5, 2.5, .1), 255)
            capture.add(sample(100), 255)
            with self.assertRaises(ValueError):
                capture.add(sample(110, 80), 80)
            result = capture.finish('Mudanca de PWM')
            self.assertEqual(result['status'], 'interrompido')
            self.assertNotIn('ke_v_s_por_rad', result)

    def test_stationary_or_uncalibrated_data_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'trial.csv'
            with self.assertRaises(ValueError):
                RegimeCapture(path, 1.35, 10.3, 6, 20, None, 255)
            capture = RegimeCapture(path, 1.35, 10.3, 6, 1, (1023, 0, 1), 255)
            for t in (100, 1100):
                measurement = sample(t)
                measurement['rpm'] = 0
                capture.add(measurement, 255)
            result = capture.finish()
            self.assertEqual(result['status'], 'sem_estimativa')
            self.assertNotIn('ke_v_s_por_rad', result)
