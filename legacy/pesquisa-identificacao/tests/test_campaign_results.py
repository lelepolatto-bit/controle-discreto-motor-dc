import sys
from pathlib import Path
import unittest
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'dashboard'))
from campaign_results import ci_mean,first_motion
from plot_csv import ExperimentData

class RepetitionResultsTests(unittest.TestCase):
    def test_uncertainty_is_between_repetitions_and_partial(self):
        result=ci_mean([1,2,3,4,5])
        self.assertEqual(result['media'],3)
        self.assertEqual(result['n'],5)
        self.assertAlmostEqual(result['ic95_parcial_media'][0],1.0367568385,places=7)
        self.assertIn('Nao inclui',result['escopo'])
    def test_single_repetition_does_not_invent_confidence_interval(self):
        self.assertIsNone(ci_mean([1])['ic95_parcial_media'])
    def test_dynamic_window_stops_before_first_zero(self):
        time=np.arange(0,8,.01).tolist()
        pwm=[0]*100+[64]*200+[80]*200+[0]*100+[96]*200
        speed=[0]*100+[100]*200+[130]*200+[0]*100+[150]*200
        data=ExperimentData(time,pwm,pwm,speed,[.5]*800)
        values=first_motion(data)
        self.assertAlmostEqual(values[0][0],2)
        self.assertLess(values[0][-1],5)
        self.assertEqual(set(values[1]),{64,80})

    def test_quality_control_replaces_invalid_sequence_without_overwriting(self):
        import tempfile,csv,json
        from campaign_results import valid_files
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            for rep in range(1,7):
                target=root/f'TEST_rep{rep:02d}.csv'
                sequence=[0,64,0,64,0] if rep==5 else [0,64,0]
                with target.open('w',newline='') as file:
                    writer=csv.writer(file)
                    writer.writerow(['tempo_s','pwm_enviado','pwm_aplicado','velocidade_rpm','corrente_a'])
                    for index,pwm in enumerate(sequence):writer.writerow([index*.01,pwm,pwm,100,.5])
                target.with_suffix('.json').write_text(json.dumps({'status':'concluido','pwm_zero_final_verificado':True,'sequencia_pwm':[0,64,0]}))
            selected,rejected=valid_files(root,'TEST')
            self.assertEqual([p.stem for p in selected],['TEST_rep01','TEST_rep02','TEST_rep03','TEST_rep04','TEST_rep06'])
            self.assertEqual(len(rejected),1)
            self.assertTrue((root/'TEST_rep05.csv').exists())
