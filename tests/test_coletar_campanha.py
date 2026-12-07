"""Verifica o repouso inicial e a gravação de posição e corrente."""
import csv
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import sys
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts_analise'))
from coletar_campanha import Campaign, Interrupcao, Recorder, decode_line, monotonic


class PreflightTests(unittest.TestCase):
    def setUp(self):
        self.recorder = Mock()
        self.campaign = Campaign(SimpleNamespace(repouso_inicial_s=2), [], self.recorder, Mock())
        self.campaign.send = Mock()

    def prepare_samples(self, initial_pwm=0, next_delta=0):
        first = dict(t=50, dt=50, pwm=initial_pwm, delta=-1, adc=513)
        rest = [dict(t=t, dt=50, pwm=0, delta=next_delta if t == 100 else 0, adc=513)
                for t in range(100, 2150, 50)]
        self.campaign.receive = Mock(side_effect=[(sample, None) for sample in [first, *rest]])

    def test_first_boot_window_is_preserved_but_outside_idle_interval(self):
        self.prepare_samples()

        self.campaign.begin(monotonic() + 5, boot=True)

        self.campaign.send.assert_called_once_with(0)
        self.assertEqual(self.campaign.receive.call_count, 42)
        self.recorder.mark_sample.assert_any_call('janela_inicial_firmware')
        self.recorder.mark_sample.assert_called_with('repouso_confirmado', adc_mediana=513)

    def test_pwm_before_start_aborts_even_in_the_first_boot_window(self):
        self.prepare_samples(initial_pwm=50)

        with self.assertRaisesRegex(Interrupcao, 'repouso_inicial_nao_confirmado'):
            self.campaign.begin(monotonic() + 5, boot=True)

        self.campaign.send.assert_called_once_with(0)
        self.assertEqual(self.campaign.receive.call_count, 1)

    def test_motion_after_first_boot_window_aborts(self):
        self.prepare_samples(next_delta=1)

        with self.assertRaisesRegex(Interrupcao, 'repouso_inicial_nao_confirmado'):
            self.campaign.begin(monotonic() + 5, boot=True)

        self.campaign.send.assert_called_once_with(0)
        self.assertEqual(self.campaign.receive.call_count, 2)


class MeasurementTests(unittest.TestCase):
    def capture(self, frames, **options):
        args = SimpleNamespace(
            cpr_saida=options.get('cpr_saida'), vref=options.get('vref'),
            zero=options.get('zero'), sensibilidade=options.get('sensibilidade'),
        )
        with TemporaryDirectory() as temporary:
            folder = Path(temporary)
            recorder = Recorder(folder, {})
            campaign = Campaign(args, [], recorder, Mock())
            campaign.read = Mock(side_effect=[(decode_line(frame), frame) for frame in frames])
            try:
                for _ in frames:
                    campaign.receive(monotonic() + 1, coasting=True)
            finally:
                recorder.close()
            with (folder / 'amostras.csv').open(newline='', encoding='utf-8') as stream:
                return list(csv.DictReader(stream))

    def test_angle_remains_continuous_at_signed_encoder_wrap(self):
        rows = self.capture([
            b'MOTOR,1,500,50,2147483600,0,513,0,1440',
            b'MOTOR,1,550,50,-2147483338,358,610,50,1440',
            b'MOTOR,1,600,50,2147483600,-358,610,50,1440',
            b'MOTOR,1,650,50,2147483242,-358,610,50,1440',
        ], cpr_saida=1432)

        self.assertEqual([float(row['angulo_relativo_graus']) for row in rows], [0, 90, 0, 270])
        self.assertIn('referencia_angular_ensaio', rows[0]['evento'])
        self.assertEqual(rows[1]['corrente_adc'], '610')
        self.assertEqual(rows[1]['corrente_a'], '')

    def test_derived_values_require_scale_and_current_calibration(self):
        frames = [b'MOTOR,1,500,50,100,0,409,0,1440']
        raw = self.capture(frames)[0]
        calibrated = self.capture(frames, cpr_saida=1432, vref=5, zero=2.5, sensibilidade=.1)[0]

        self.assertEqual(raw['angulo_relativo_graus'], '')
        self.assertEqual(raw['corrente_adc'], calibrated['corrente_adc'])
        self.assertEqual(calibrated['angulo_relativo_graus'], '0.0')
        self.assertAlmostEqual(float(calibrated['corrente_a']), (409 * 5 / 1023 - 2.5) / .1)

    def test_clock_reset_invalidates_angular_reference(self):
        rows = self.capture([
            b'MOTOR,1,500,50,200,0,513,0,1440',
            b'MOTOR,1,50,50,0,0,513,0,1440',
            b'MOTOR,1,100,50,0,0,513,0,1440',
        ], cpr_saida=1432)

        self.assertEqual([row['angulo_relativo_graus'] for row in rows], ['0.0', '', ''])
        self.assertIn('reinicio_relogio', rows[1]['evento'])
