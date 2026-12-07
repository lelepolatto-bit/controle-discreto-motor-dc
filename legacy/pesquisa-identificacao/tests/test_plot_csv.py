import csv
import math
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'dashboard'))
from plot_csv import (read_csv, break_at_missing_samples, REQUIRED_COLUMNS,
                      ExperimentData, zoom_step, observed_sample_interval, crop_data)


class PlotCsvTests(unittest.TestCase):
    def write_csv(self, path, rows):
        with path.open('w', newline='', encoding='utf-8-sig') as file:
            writer = csv.writer(file)
            writer.writerow(REQUIRED_COLUMNS)
            writer.writerows(rows)

    def test_missing_current_and_negative_speed(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'test.csv'
            self.write_csv(path, [(0, 80, 64, -120, ''), (.1, 80, 80, -150, -.5)])
            data = read_csv(path)
            self.assertEqual(data.speed_rpm, [-120, -150])
            self.assertTrue(math.isnan(data.current_a[0]))
            self.assertEqual(data.current_a[1], -.5)

    def test_invalid_rows(self):
        for row in ((-.1, 0, 0, 0, 0), (.1, 256, 0, 0, 0), (.1, 0, 0, 'nan', 0)):
            with self.subTest(row=row), tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / 'test.csv'
                self.write_csv(path, [row])
                with self.assertRaises(ValueError):
                    read_csv(path)

    def test_clock_must_increase_and_required_columns(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'test.csv'
            self.write_csv(path, [(0, 0, 0, 0, 0), (0, 0, 0, 0, 0)])
            with self.assertRaises(ValueError): read_csv(path)
            path.write_text('tempo_s\n0.0\n')
            with self.assertRaises(ValueError): read_csv(path)

    def test_gap_is_not_interpolated(self):
        times, values = break_at_missing_samples([0, .1, .5], [10, 20, 30])
        self.assertEqual(times, [0, .1, .2, .5])
        self.assertTrue(math.isnan(values[2]))


    def test_10ms_gaps_are_visible(self):
        times, values = break_at_missing_samples([0, .01, .02, .05, .06], [1, 2, 3, 4, 5])
        self.assertAlmostEqual(observed_sample_interval([0, .01, .02, .05, .06]), .01)
        self.assertTrue(math.isnan(values[3]))
        self.assertAlmostEqual(times[3], .03)

    def test_zoom_keeps_real_samples_and_centers_the_step(self):
        data = ExperimentData([0, .01, .02, .03, .04], [0, 0, 64, 64, 64],
                              [0, 0, 64, 64, 64], [0, 0, 10, 20, 30], [0, 0, .2, .3, .4])
        zoom, step_time = zoom_step(data, 1, before=.01, after=.02)
        self.assertEqual(step_time, .02)
        self.assertEqual(len(zoom.time_s), 4)
        self.assertAlmostEqual(zoom.time_s[0], -.01)
        self.assertAlmostEqual(zoom.time_s[-1], .02)
        self.assertEqual(zoom.speed_rpm, [0, 10, 20, 30])
        with self.assertRaises(ValueError): zoom_step(data, 2)
        self.assertEqual(crop_data(data, .01, .03).speed_rpm, [0, 10, 20])
