import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'dashboard'))
from csv_recorder import CLOCK_RESET, CsvRecorder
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

    def read_events(self):
        with self.path.with_suffix('.eventos.jsonl').open(encoding='utf-8') as file:
            return [json.loads(line) for line in file]

    def test_full_rate_and_physical_values(self):
        recorder = CsvRecorder(self.path, (5.0, 2.5, 0.1), 5.0)
        try:
            for timestamp in range(50, 601, 50):
                recorder.record(sample(timestamp), 80)
        finally:
            recorder.close()
        rows = self.read_rows()
        self.assertEqual([row['tempo_s'] for row in rows],
                         [f'{ms / 1000:.3f}' for ms in range(0, 600, 50)])
        self.assertEqual(rows[0]['pwm_enviado'], '80')
        self.assertEqual(rows[0]['pwm_aplicado'], '64')
        self.assertEqual(rows[0]['encoder_contagens'], '360')
        self.assertEqual(float(rows[0]['angulo_graus']), 90)
        self.assertEqual(float(rows[0]['velocidade_rpm']), 60)
        self.assertAlmostEqual(float(rows[0]['corrente_a']), .024438)
        self.assertEqual(rows[0]['encoder_delta_contagens'], '72')
        self.assertEqual(rows[0]['intervalo_arduino_ms'], '50')
        self.assertEqual(rows[0]['intervalo_entre_recebidas_ms'], '')
        self.assertEqual(rows[1]['intervalo_entre_recebidas_ms'], '50')
        self.assertEqual(rows[0]['ensaio_id'], self.read_events()[0]['ensaio_id'])

    def test_signed_current_is_preserved_separately(self):
        recorder = CsvRecorder(self.path, (5.0, 2.510, 0.1))
        recorder.record(sample(50, adc=265), 0)
        recorder.close()
        row = self.read_rows()[0]
        self.assertEqual(row['corrente_adc'], '265')
        self.assertAlmostEqual(float(row['tensao_sensor_v']), 265 * 5 / 1023, places=6)
        self.assertAlmostEqual(float(row['corrente_sem_limite_a']), (265 * 5 / 1023 - 2.510) / .1, places=6)
        self.assertEqual(float(row['corrente_a']), 0)

    def test_missing_calibration_preserves_adc(self):
        recorder = CsvRecorder(self.path)
        try:
            recorder.record(sample(50), 0)
        finally:
            recorder.close()
        row = self.read_rows()[0]
        self.assertEqual(row['corrente_adc'], '512')
        self.assertEqual(row['corrente_a'], '')
        self.assertEqual(row['corrente_sem_limite_a'], '')
        self.assertEqual(row['tensao_sensor_v'], '')

    def test_gaps_do_not_create_fake_samples(self):
        recorder = CsvRecorder(self.path)
        try:
            for timestamp in (50, 100, 350, 350, 400, 450):
                recorder.record(sample(timestamp), 0)
        finally:
            recorder.close()
        self.assertEqual([row['tempo_s'] for row in self.read_rows()],
                         ['0.000', '0.050', '0.300', '0.300', '0.350', '0.400'])
        self.assertEqual(self.read_rows()[2]['lacuna_ms'], '200')
        events = self.read_events()
        self.assertEqual([event['tipo'] for event in events],
                         ['inicio', 'lacuna_telemetria', 'tempo_repetido', 'fim'])
        self.assertEqual(events[-1]['amostras_gravadas'], 6)

    def test_long_firmware_interval_is_distinct_from_missing_telemetry(self):
        recorder = CsvRecorder(self.path)
        recorder.record(sample(50), 0)
        delayed = decode_line(b'MOTOR,1,180,130,360,72,512,64,1440')
        recorder.record(delayed, 0)
        recorder.close('perda_telemetria')
        self.assertEqual(self.read_rows()[1]['intervalo_arduino_ms'], '130')
        self.assertEqual(self.read_rows()[1]['lacuna_ms'], '')
        events = self.read_events()
        self.assertEqual([event['tipo'] for event in events], ['inicio', 'fim'])
        self.assertEqual(events[-1]['motivo'], 'perda_telemetria')

    def test_clock_wrap_and_reset(self):
        recorder = CsvRecorder(self.path)
        try:
            recorder.record(sample(0xffffffff - 49), 0)
            recorder.record(sample(50), 0)
            self.assertEqual(recorder.rows_written, 2)
            self.assertEqual(recorder.record(sample(0), 0), CLOCK_RESET)
        finally:
            recorder.close()
        rows = self.read_rows()
        self.assertEqual(rows[1]['tempo_s'], '0.100')
        self.assertEqual(rows[2]['tempo_s'], '0.000')
        self.assertEqual(rows[2]['segmento'], '1')
        self.assertEqual(rows[2]['tempo_arduino_ms'], '0')

    def test_existing_files_are_never_overwritten(self):
        path = self.path
        path.write_text('dados anteriores', encoding='utf-8')
        with self.assertRaises(FileExistsError):
            CsvRecorder(path)
        self.assertEqual(path.read_text(encoding='utf-8'), 'dados anteriores')
        path.unlink()
        sidecar = path.with_suffix('.eventos.jsonl')
        sidecar.write_text('diário anterior', encoding='utf-8')
        with self.assertRaises(FileExistsError):
            CsvRecorder(path)
        self.assertFalse(path.exists())
        self.assertEqual(sidecar.read_text(encoding='utf-8'), 'diário anterior')
