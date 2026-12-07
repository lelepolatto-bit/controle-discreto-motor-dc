import sys
import time
import unittest
import csv
import tempfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'dashboard'))
from app import Dashboard
from protocol import decode_firmware_status
import tkinter as tk


class SimulatedSerial:
    def __init__(self):
        self.sent = []
        self.incoming = bytearray()
    def write(self, payload):
        self.sent.append(payload)
        return len(payload)
    def read(self, size):
        data = bytes(self.incoming[:size])
        del self.incoming[:size]
        return data
    def close(self): pass


class AppStatusTests(unittest.TestCase):
    def setUp(self):
        try:
            self.app = Dashboard()
        except tk.TclError as error:
            self.skipTest(f'Tkinter sem sessao grafica: {error}')
        self.app.withdraw()
        self.serial = SimulatedSerial()
        self.app.connection = self.serial
        self.app.last_telemetry_at = time.monotonic()

    def tearDown(self):
        if hasattr(self, 'app'): self.app.close()

    def test_start_requires_firmware_limits(self):
        self.app.pwm.set(64)
        self.app.start()
        self.assertFalse(self.app.running)

    def test_previous_255_is_stopped_not_clamped_into_motion(self):
        self.app.pwm.set(255)
        self.app.apply_firmware_status(decode_firmware_status(b'STATUS,1,110,1,0,-1,1,10,300'))
        self.assertEqual(float(self.app.slider['to']), 110)
        self.assertEqual(self.app.pwm.get(), 0)
        self.assertFalse(self.app.running)
        self.assertIn(b'STOP\n', self.serial.sent)
        self.assertIn('110', self.app.link_description.get())

    def test_current_trip_disables_motion(self):
        self.app.apply_firmware_status(decode_firmware_status(b'STATUS,1,110,1,0,-1,1,10,300'))
        self.app.pwm.set(64)
        self.app.start()
        self.assertTrue(self.app.running)
        self.app.apply_firmware_status(decode_firmware_status(b'STATUS,1,110,1,1,-1,1,10,300'))
        self.assertFalse(self.app.running)
        self.assertEqual(self.app.pwm.get(), 0)
        self.assertEqual(str(self.app.start_button['state']), 'disabled')
        self.app.start()
        self.assertFalse(self.app.running)

    def test_normal_firmware_reports_full_range(self):
        self.app.apply_firmware_status(decode_firmware_status(b'STATUS,1,255,0,0,-1,1,50,1000'))
        self.assertEqual(float(self.app.slider['to']), 255)
        self.assertIn('Manual', self.app.link_description.get())
        self.assertIn('255', self.app.control_description.get())
        self.app.pwm.set(255)
        self.app.start()
        self.app.update_motor_command(time.monotonic(), True)
        self.assertTrue(self.app.running)
        self.assertEqual(self.serial.sent[-1], b'PWM,255\n')

    def test_connection_requests_exclusive_serial_access(self):
        from unittest.mock import patch
        self.app.disconnect()
        self.app.port.set('simulada')
        with patch('app.serial.Serial',return_value=self.serial) as factory:
            self.app.toggle_connection()
        self.assertTrue(factory.call_args.kwargs['exclusive'])

    def test_fragmented_frames_reach_csv_and_live_plot_at_full_rate(self):
        self.app.calibration['zero'].set('2,5')
        self.app.calibration['sensitivity'].set('0,1')
        self.serial.incoming.extend(b'STATUS,1,255,0,0,-1,1,10,1000\nMOTOR,1,100,10,0,0,512,0,1440\n')
        self.app.receive_telemetry()
        self.app.pwm.set(64)
        self.app.start()
        self.app.update_motor_command(time.monotonic(), True)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'dados.csv'
            with patch('app.filedialog.asksaveasfilename', return_value=str(path)):
                self.app.toggle_recording()
            self.serial.incoming.extend(b'MOTOR,1,110,10,24,24,540,64,')
            self.app.receive_telemetry()
            self.assertEqual(self.app.recorder.rows_written, 0)
            self.serial.incoming.extend(b'1440\n' + b'x'*170 + b'\nMOTOR,1,120,10,48,24,540,64,1440\n')
            self.app.receive_telemetry()
            self.app.measurements(self.app.latest_measurement)
            self.app.stop_recording()
            with path.open(newline='') as file:
                rows = list(csv.DictReader(file))
            self.assertEqual(len(rows), 2)
            self.assertEqual([float(row['tempo_s']) for row in rows], [0, .01])
            self.assertEqual([int(row['pwm_enviado']) for row in rows], [64, 64])
            self.assertAlmostEqual(float(rows[0]['corrente_a']), (540*5/1023-2.5)/.1, places=5)
            self.assertEqual(len(self.app.live_samples.rows), 2)
            self.assertEqual(self.app.values['rpm'].get(), '100.00')

    def test_lost_telemetry_stops_motor_and_finishes_recording(self):
        self.serial.incoming.extend(b'STATUS,1,255,0,0,-1,1,10,1000\nMOTOR,1,100,10,0,0,512,0,1440\n')
        self.app.receive_telemetry()
        with tempfile.TemporaryDirectory() as directory:
            with patch('app.filedialog.asksaveasfilename', return_value=str(Path(directory)/'dados.csv')):
                self.app.toggle_recording()
            self.app.pwm.set(64)
            self.app.start()
            self.app.last_telemetry_at = time.monotonic()-2
            self.app.after_cancel(self.app.poll_id)
            self.app.poll()
            self.assertFalse(self.app.running)
            self.assertEqual(self.app.pwm.get(), 0)
            self.assertIsNone(self.app.recorder)
            self.assertIn(b'STOP\n', self.serial.sent)
            self.assertEqual(str(self.app.start_button['state']), 'disabled')
