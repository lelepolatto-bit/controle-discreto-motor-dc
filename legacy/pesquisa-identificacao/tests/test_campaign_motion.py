import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'dashboard'))
from campaign_motion import allowed_pwm,MAP,VALIDATION,THRESHOLD,MAX_PWM

class CampaignLimitsTests(unittest.TestCase):
    def test_pwm_limit_cannot_be_exceeded_by_send(self):
        self.assertTrue(allowed_pwm('PWM,96'))
        self.assertTrue(allowed_pwm('STOP'))
        for command in ('PWM,97','PWM,255','PWM,-1','PWM,x'):
            self.assertFalse(allowed_pwm(command))
    def test_profiles_start_and_finish_disabled(self):
        for values in (MAP,VALIDATION,THRESHOLD):
            self.assertEqual(values[0],0)
            self.assertEqual(values[-1],0)
            self.assertLessEqual(max(values),MAX_PWM)
