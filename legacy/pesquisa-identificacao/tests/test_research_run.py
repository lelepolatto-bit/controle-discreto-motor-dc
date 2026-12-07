import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'dashboard'))
from research_run import parse_sequence, check_sample, validate_research_firmware

class ResearchRunTests(unittest.TestCase):
    def test_sequence_limits(self):
        self.assertEqual(parse_sequence('0:1,64:2,0:1'), [(0,1),(64,2),(0,1)])
        for sequence in ('0:1,255:1,0:1','64:1,0:1','0:1,64:1','0:nan,0:1'):
            with self.assertRaises(ValueError): parse_sequence(sequence)

    def test_sample_cuts(self):
        sample={'adc':513,'rpm':0,'dt':10}
        self.assertAlmostEqual(check_sample(sample,513*5/1023),0)
        for changes in ({'adc':540},{'rpm':300},{'dt':40}):
            with self.assertRaises(RuntimeError): check_sample(dict(sample,**changes),513*5/1023)


class ResearchModeTests(unittest.TestCase):
    def test_normal_mode_is_refused_for_automatic_research(self):
        with self.assertRaises(RuntimeError):
            validate_research_firmware({'research':0,'pwm_max':255,'sample_ms':10,'timeout_ms':1000})
        validate_research_firmware({'research':1,'pwm_max':110,'sample_ms':10,'timeout_ms':300})
