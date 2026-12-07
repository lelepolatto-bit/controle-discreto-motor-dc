from pathlib import Path
import sys
import unittest
import math
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'dashboard'))
from analyze_bench import mechanical_fit, summarize, fit_viscous
from plot_csv import ExperimentData


class BenchAnalysisTests(unittest.TestCase):
    def test_integral_fit_recovers_known_equivalent_mechanics(self):
        dt=.005
        times=np.arange(0,10,dt)
        currents=.6+.2*np.sin(2*np.pi*.7*times)+.1*np.sin(2*np.pi*2.1*times)
        j,b,c,kt,ratio=.002,.008,.02,.05,6
        omega=np.empty(len(times))
        omega[0]=(ratio*kt*currents[0]-c)/b
        decay=math.exp(-b*dt/j)
        for k in range(1,len(times)):
            torque=ratio*kt*(currents[k]+currents[k-1])/2-c
            omega[k]=decay*omega[k-1]+(1-decay)*torque/b
        result=mechanical_fit(omega*60/(2*np.pi),currents,dt,kt,ratio,.2)
        self.assertAlmostEqual(result['j_eq_kg_m2']/j,1,delta=.01)
        self.assertAlmostEqual(result['b_eq_nm_s_rad']/b,1,delta=.01)
        self.assertAlmostEqual(result['torque_constante_nm']/c,1,delta=.01)

    def test_plateau_summary_excludes_first_second(self):
        data=ExperimentData([i*.1 for i in range(30)], [64]*30, [64]*30,
                            [0]*10+[100]*20, [2]*10+[.5]*20)
        result=summarize(data)[0]
        self.assertEqual(result['rpm_saida_media'],100)
        self.assertEqual(result['corrente_media_a'],.5)
        self.assertEqual(result['amostras_regime'],20)


    def test_output_fit_recovers_viscous_model_under_its_assumptions(self):
        from scipy.signal import lfilter
        dt=.005
        times=np.arange(0,10,dt)
        current=np.full(len(times),.6)
        selected=times>=1
        current[selected]+=.2*np.sin(2*np.pi*.7*(times[selected]-1))
        j,b,kt,ratio=.002,.008,.05,6
        decay=np.exp(-b*dt/j)
        averaged=np.r_[current[0],(current[1:]+current[:-1])/2]
        initial=ratio*kt*current[0]/b
        omega,_=lfilter([1-decay],[1,-decay],ratio*kt*averaged/b,zi=[decay*initial])
        values=(times,np.full(len(times),128),omega*60/(2*np.pi),current,dt)
        result=fit_viscous(values,kt,ratio)
        self.assertAlmostEqual(result['j_eq_kg_m2']/j,1,delta=.01)
        self.assertAlmostEqual(result['b_eq_nm_s_rad']/b,1,delta=.01)
