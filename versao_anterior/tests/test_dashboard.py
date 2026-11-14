import json
import os
from pathlib import Path
import sys
import time
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'dashboard'))
from app import Dashboard
from test_protocol import DATA, HELLO
import serial

@unittest.skipUnless(os.environ.get('DISPLAY'), 'Interface requer DISPLAY / Xvfb')
class DashboardTests(unittest.TestCase):
    def setUp(self):
        self.port_patch = patch('app.list_ports.comports', return_value=[
            SimpleNamespace(device='/dev/testNano', vid=0x1A86, pid=0x7523, description='USB')])
        self.port_patch.start()
        self.serial = MagicMock()
        self.serial.read.return_value = b''
        self.serial.write.side_effect = lambda payload: len(payload)
        self.serial_patch = patch('app.serial.Serial', return_value=self.serial)
        self.serial_patch.start()
        self.app = Dashboard()
        self.app.withdraw()
        self.app.discover(time.monotonic())

    def tearDown(self):
        self.app.close()
        self.serial_patch.stop()
        self.port_patch.stop()

    def test_slider_arms_then_sets_and_stops(self):
        self.serial.read.return_value = json.dumps(HELLO).encode() + b'\n'
        self.app.poll()
        self.assertTrue(self.serial.write.call_args.args[0].startswith(b'STOP '))
        def reply(data):
            self.serial.read.return_value = json.dumps(data).encode() + b'\n'
            self.app.poll()
        reply(dict(type='ack', id=self.app.motor.identifier, ok=1))
        reply(dict(DATA, on=0, pwm=0))
        self.app.rotation_percent.set(75)
        self.app.start_motor()
        self.assertTrue(self.serial.write.call_args.args[0].startswith(b'ARM '))
        reply(dict(type='ack', id=self.app.motor.identifier, ok=1))
        self.assertTrue(self.serial.write.call_args.args[0].endswith(b' 75\n'))
        reply(dict(type='ack', id=self.app.motor.identifier, ok=1))
        self.app.stop_motor()
        self.assertTrue(self.serial.write.call_args.args[0].startswith(b'STOP '))
        self.assertEqual(self.app.rotation_percent.get(), 0)
        self.assertFalse(self.app.motor.running)

    def test_command_write_failure_does_not_stop_telemetry(self):
        self.serial.write.side_effect = serial.SerialTimeoutException('TX timeout')
        self.serial.read.return_value = (json.dumps(HELLO) + '\n' + json.dumps(DATA) + '\n').encode()
        self.app.poll()
        self.assertTrue(self.app.control_failed)
        self.assertIsNotNone(self.app.connection)
        self.assertEqual(self.app.stream.received, 1)
        self.assertIn('100.00 RPM', self.app.values['speed'].get())
        self.serial.read.return_value = (json.dumps(dict(DATA, seq=11, adc=533)) + '\n').encode()
        self.app.poll()
        self.assertEqual(self.app.stream.received, 2)
        self.assertTrue(self.app.values['adc'].get().startswith('533'))

    def test_slider_uses_firmware_pwm_max(self):
        self.serial.read.return_value = (json.dumps(HELLO) + '\n').encode()
        self.app.poll()
        self.app.change_rotation('100')
        self.assertEqual(self.app.motor.pwm_max, 255)
        self.assertIn('255/255', self.app.rotation_label.get())

    def test_legacy_telemetry_no_commands_or_files(self):
        self.serial.read.return_value = b'100,512.1,2.503,1,0\r\n200,512,2.502,5,0\r\n'
        self.app.poll()
        self.assertIn('40.0 contagens/s', self.app.values['speed'].get())
        self.assertIn('2.502 V', self.app.values['voltage'].get())
        self.assertFalse(hasattr(self.app, 'recorder'))
        self.serial.write.assert_not_called()

    def test_json_data_before_hello_and_stale_port_stays_open(self):
        self.serial.read.return_value = json.dumps(DATA).encode() + b'\n'
        self.app.poll()
        self.assertIn('100.00 RPM', self.app.values['speed'].get())
        self.serial.read.return_value = b'bad message\n'
        self.app.last_data_at = self.app.opened_at = time.monotonic() - 10
        self.app.poll()
        self.assertIsNotNone(self.app.connection)
        self.assertIn('sem telemetria', self.app.status.get())
        self.serial.write.assert_not_called()

    def test_reconnect_and_manual_disconnect(self):
        self.serial.read.side_effect = serial.SerialException('USB removed')
        self.app.poll()
        self.assertIsNone(self.app.connection)
        self.serial.read.side_effect = None
        self.app.retry_after.clear()
        self.app.discover(time.monotonic())
        self.assertIsNotNone(self.app.connection)
        self.app.toggle_connection()
        self.assertFalse(self.app.auto_connect.get())
        self.serial.write.assert_not_called()

@unittest.skipUnless(os.name == 'posix', 'PTY requer POSIX')
class SerialTransportTests(unittest.TestCase):
    def test_real_pyserial_fragmented_json_and_legacy(self):
        import pty
        from protocol import TelemetryStream
        master, slave = pty.openpty()
        try:
            with serial.Serial(os.ttyname(slave), 115200, timeout=.2) as port:
                stream = TelemetryStream()
                data = json.dumps(DATA).encode() + b'\r\n'
                for chunk in (data[:40], data[40:], b'100,0.1,0.000,1,0\r\n'):
                    os.write(master, chunk)
                    received = bytearray()
                    deadline = time.monotonic() + 1
                    while len(received) < len(chunk) and time.monotonic() < deadline:
                        received.extend(port.read(len(chunk) - len(received)))
                    stream.feed(received)
                self.assertEqual(stream.received, 2)
                self.assertEqual(stream.invalid, 0)
                self.assertEqual(stream.latest['format'], 'legacy')
        finally:
            os.close(master)
            os.close(slave)

if __name__ == '__main__':
    unittest.main()
