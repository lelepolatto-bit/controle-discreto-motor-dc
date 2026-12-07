import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'dashboard'))
try:
    import numpy as np
    from identify_motor import simulate, fit_model
except ImportError:
    np=None

@unittest.skipIf(np is None,'Dependencias de pesquisa opcionais ausentes')
class IdentificationTests(unittest.TestCase):
    def test_recovers_first_order_on_synthetic_reference(self):
        pwm=np.repeat([64,80,96,72,88,64],100)
        y=simulate(pwm,2,-12,.06,.01,116,1)
        result=fit_model(pwm,y,.01)
        self.assertAlmostEqual(result['gain_rpm_saida_por_pwm'],2,places=3)
        self.assertAlmostEqual(result['bias_rpm_saida'],-12,places=2)
        self.assertAlmostEqual(result['tau_s'],.06,places=3)
        self.assertEqual(result['atraso_efetivo_amostras'],1)

    def test_no_excitation_is_rejected(self):
        with self.assertRaises(ValueError): fit_model(np.ones(200)*64,np.ones(200)*110,.01)
