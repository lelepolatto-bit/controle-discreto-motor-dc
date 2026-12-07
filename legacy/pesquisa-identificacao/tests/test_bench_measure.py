from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
import tkinter as tk

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'dashboard'))
from bench_measure import BenchRun
from protocol import decode_firmware_status


class FakeSerial:
    def read(self, size): return b''
    def write(self, data): return len(data)
    def close(self): pass


class BenchTests(unittest.TestCase):
    def prepare(self, output):
        try:
            with patch('app.serial.Serial', return_value=FakeSerial()):
                app = BenchRun('simulada', 'ajuste', output)
        except tk.TclError as error:
            self.skipTest(str(error))
        app.withdraw()
        app.after_cancel(app.poll_id)
        app.after_cancel(app.advance_id)
        app.apply_firmware_status(decode_firmware_status(b'STATUS,1,255,0,0,-1,1,10,1000'))
        app.receive_buffer = bytearray(b'MOTOR,1,100,10,0,0,512,0,1440')
        app.process_telemetry_line()
        app.advance()
        for t in range(110, 2110, 10):
            app.receive_buffer = bytearray(f'MOTOR,1,{t},10,0,0,512,0,1440'.encode())
            app.process_telemetry_line()
        app.advance()
        return app

    def test_sequence_finishes_with_stop(self):
        with tempfile.TemporaryDirectory() as directory:
            app = self.prepare(Path(directory)/'simulated')
            try:
                t = app.latest_measurement['t']
                for target in app.targets:
                    t += 5000
                    app.receive_buffer = bytearray(f'MOTOR,1,{t},5000,1,1,520,{target},1440'.encode())
                    app.process_telemetry_line()
                    app.advance()
                self.assertEqual(app.phase, 'fim')
                self.assertIsNone(app.failure)
                self.assertEqual(app.last_sent_pwm, 0)
                self.assertFalse(app.running)
                self.assertTrue(app.json_path.exists())
            finally:
                app.close()
                app.close()

    def test_manual_stop_cancels_sequence(self):
        with tempfile.TemporaryDirectory() as directory:
            app = self.prepare(Path(directory)/'simulated')
            try:
                app.stop()
                app.advance()
                self.assertEqual(app.phase, 'fim')
                self.assertIsNotNone(app.failure)
                self.assertEqual(app.last_sent_pwm, 0)
            finally:
                app.close()
                app.close()
