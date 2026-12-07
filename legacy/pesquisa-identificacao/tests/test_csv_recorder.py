import csv
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'dashboard'))
from csv_recorder import CsvRecorder
from protocol import decode_line


def sample(timestamp, adc=512):
    return decode_line(f'MOTOR,1,{timestamp},50,360,72,{adc},64,1440'.encode())


class CsvRecorderTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.path = Path(self.directory.name) / 'motor.csv'

    def tearDown(self):
        self.directory.cleanup()

    def read_rows(self):
        with self.path.open(newline='', encoding='utf-8') as file:
            return list(csv.DictReader(file))

    def test_100ms_sampling_and_physical_values(self):
        recorder = CsvRecorder(self.path, (5.0, 2.5, 0.1), 5.0, interval_ms=100)
        try:
            for timestamp in range(50, 601, 50):
                recorder.record(sample(timestamp), 80)
        finally:
            recorder.close()
        rows = self.read_rows()
        self.assertEqual([row['tempo_s'] for row in rows],
                         ['0.000', '0.100', '0.200', '0.300', '0.400', '0.500'])
        self.assertEqual(rows[0]['pwm_enviado'], '80')
        self.assertEqual(rows[0]['pwm_aplicado'], '64')
        self.assertEqual(rows[0]['encoder_contagens'], '360')
        self.assertEqual(float(rows[0]['angulo_graus']), 90)
        self.assertEqual(float(rows[0]['velocidade_rpm']), 60)
        self.assertAlmostEqual(float(rows[0]['corrente_a']), .024438)

    def test_missing_calibration_preserves_adc(self):
        recorder = CsvRecorder(self.path)
        try:
            recorder.record(sample(50), 0)
        finally:
            recorder.close()
        row = self.read_rows()[0]
        self.assertEqual(row['corrente_adc'], '512')
        self.assertEqual(row['corrente_a'], '')
        self.assertEqual(row['tensao_sensor_v'], '')

    def test_gaps_do_not_create_fake_samples(self):
        recorder = CsvRecorder(self.path, interval_ms=100)
        try:
            for timestamp in (50, 100, 350, 350, 400, 450):
                recorder.record(sample(timestamp), 0)
        finally:
            recorder.close()
        self.assertEqual([row['tempo_s'] for row in self.read_rows()],
                         ['0.000', '0.300', '0.400'])

    def test_clock_wrap_and_reset(self):
        recorder = CsvRecorder(self.path)
        try:
            recorder.record(sample(0xffffffff - 49), 0)
            recorder.record(sample(50), 0)
            self.assertEqual(recorder.rows_written, 2)
            with self.assertRaises(ValueError):
                recorder.record(sample(0), 0)
        finally:
            recorder.close()
        self.assertEqual(self.read_rows()[1]['tempo_s'], '0.100')


    def test_default_keeps_all_10ms_samples(self):
        recorder = CsvRecorder(self.path)
        try:
            for timestamp in range(100, 211, 10):
                measurement = decode_line(f'MOTOR,1,{timestamp},10,360,1,512,64,1440'.encode())
                recorder.record(measurement, 64)
            self.assertFalse(recorder.record(measurement, 64))
        finally:
            recorder.close()
        rows = self.read_rows()
        self.assertEqual(len(rows), 12)
        self.assertEqual([row['tempo_s'] for row in rows], [f'{i*.01:.3f}' for i in range(12)])
        self.assertTrue(all(row['intervalo_amostra_ms'] == '10' for row in rows))
        self.assertTrue(all(row['encoder_delta'] == '1' for row in rows))

    def test_full_rate_preserves_time_gaps_without_filling(self):
        recorder = CsvRecorder(self.path)
        try:
            for timestamp in (100, 110, 140, 150):
                recorder.record(sample(timestamp), 0)
        finally:
            recorder.close()
        self.assertEqual([row['tempo_s'] for row in self.read_rows()],
                         ['0.000', '0.010', '0.040', '0.050'])
