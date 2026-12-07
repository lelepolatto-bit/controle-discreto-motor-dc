"""Tempos reais e lacunas da visualizacao ao vivo."""
import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'dashboard'))
from live_plot import LiveSamples


def sample(timestamp):
    return {'t': timestamp, 'dt': 10, 'pwm': 64, 'rpm': 100}


class LiveSamplesTests(unittest.TestCase):
    def test_window_preserves_full_rate_and_values(self):
        samples = LiveSamples()
        for timestamp in range(100, 211, 10):
            samples.append(sample(timestamp), 65, .4)
        rows = samples.window(.051)
        self.assertEqual(len(rows), 6)
        self.assertAlmostEqual(rows[0][0], .06)
        self.assertAlmostEqual(rows[-1][0], .11)
        self.assertEqual(rows[-1][1:5], (65, 64, 100, .4))
        samples.append(sample(210), 65, .4)
        self.assertEqual(len(samples.rows), 12)

    def test_missing_samples_break_curve_without_filling(self):
        samples = LiveSamples()
        for timestamp in (100, 110, 150):
            samples.append(sample(timestamp), 0, math.nan)
        rows = samples.window(1)
        self.assertEqual(len(samples.rows), 3)
        self.assertEqual(len(rows), 4)
        self.assertTrue(math.isnan(rows[2][3]))
        self.assertAlmostEqual(rows[-1][0], .05)

    def test_rollover_and_reset(self):
        samples = LiveSamples()
        samples.append(sample(0xfffffff6), 0, 0)
        samples.append(sample(0), 0, 0)
        self.assertAlmostEqual(samples.rows[-1][0], .01)
        samples.append(sample(100), 0, 0)
        samples.append(sample(0), 0, 0)
        self.assertEqual(len(samples.rows), 1)
        self.assertEqual(samples.rows[0][0], 0)
        samples.clear()
        samples.append(sample(400), 0, 0)
        self.assertEqual(samples.rows[0][0], 0)
