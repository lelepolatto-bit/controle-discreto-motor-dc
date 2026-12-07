import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'dashboard'))
from motor_control import MotorControl

class MotorControlTests(unittest.TestCase):
    def setUp(self):
        self.now = 10.
        self.sent = []
        def write(payload):
            self.sent.append(payload.decode().strip())
            return len(payload)
        self.motor = MotorControl(write, lambda: self.now)

    def ack(self, ok=1):
        self.motor.handle(dict(type='ack', id=self.motor.identifier, ok=ok))

    def ready(self):
        self.motor.handle(dict(type='hello'))
        self.assertTrue(self.sent[-1].startswith('STOP '))
        self.ack()
        self.motor.handle(dict(type='data', format='v2', fault=0, on=0))

    def test_arm_ack_slider_heartbeat_stop(self):
        self.ready()
        self.motor.set_percent(50)
        self.motor.start()
        self.assertTrue(self.sent[-1].startswith('ARM '))
        self.assertFalse(any(s.startswith('SET ') for s in self.sent))
        self.ack()
        self.assertTrue(self.sent[-1].endswith(' 50'))
        self.ack()
        self.now += .21
        self.motor.handle(dict(type='data', format='v2', fault=0, on=1))
        self.motor.tick()
        self.assertTrue(self.sent[-1].startswith('PING '))
        self.ack()
        self.motor.set_percent(100)
        self.motor.tick()
        self.assertTrue(self.sent[-1].endswith(' 100'))
        self.ack()
        self.motor.stop()
        self.assertFalse(self.motor.running)
        self.assertTrue(self.sent[-1].startswith('STOP '))
        self.ack()
        self.assertTrue(self.motor.ready)

    def test_no_legacy_commands_or_auto_start(self):
        self.motor.handle(dict(type='data', format='legacy'))
        self.motor.set_percent(80)
        self.motor.start()
        self.motor.tick()
        self.assertEqual(self.sent, [])
        self.ready()
        self.assertEqual(self.sent, ['STOP 1'])
        self.assertEqual(self.motor.percent, 0)

    def test_ack_timeout_does_not_close_telemetry_or_rearm(self):
        self.ready()
        self.motor.start()
        self.now += .9
        self.motor.tick()
        self.assertTrue(self.sent[-1].startswith('STOP '))
        self.assertFalse(self.motor.running)
        self.now += .9
        self.motor.tick()
        self.assertFalse(self.motor.ready)
        count = len(self.sent)
        self.motor.tick()
        self.assertEqual(len(self.sent), count)

    def test_lost_telemetry_stops_even_with_ack(self):
        self.ready()
        self.motor.start()
        self.ack()
        self.ack()
        self.now += .6
        self.motor.tick()
        self.assertTrue(self.sent[-1].startswith('STOP '))
        self.assertFalse(self.motor.running)

if __name__ == '__main__':
    unittest.main()
