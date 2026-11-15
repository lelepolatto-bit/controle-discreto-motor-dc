import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'dashboard'))
from app import Dashboard
from protocol import decode_firmware_status
import tkinter as tk


class SimulatedSerial:
    def __init__(self): self.sent = []
    def write(self, payload):
        self.sent.append(payload)
        return len(payload)
    def read(self, size): return b''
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
