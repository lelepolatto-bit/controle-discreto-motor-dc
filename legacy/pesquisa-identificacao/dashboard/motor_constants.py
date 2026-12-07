"""Ensaio em regime: CSV bruto e estimativa de Ke/Kt com tensao manual."""
import hashlib
import json
import math
from pathlib import Path
from statistics import mean, pstdev
import time
import tkinter as tk
from tkinter import ttk, filedialog

from csv_recorder import CsvRecorder
from protocol import current_amperes


def positive_number(text):
    value = float(str(text).replace(',', '.'))
    if not math.isfinite(value) or value <= 0:
        raise ValueError('Use numeros positivos e finitos.')
    return value


class RegimeCapture:
    """Mantem dados medidos separados dos parametros informados pelo operador."""
    def __init__(self, path, resistance, voltage, ratio, duration, calibration, pwm):
        self.resistance = positive_number(resistance)
        self.voltage = positive_number(voltage)
        self.ratio = positive_number(ratio)
        self.duration = positive_number(duration)
        if calibration is None:
            raise ValueError('Calibre o sensor de corrente antes do ensaio.')
        current_amperes(0, *calibration)
        self.path = Path(path)
        self.pwm = pwm
        self.samples = []
        self.voltage_readings = []
        self.closed = False
        self.recorder = CsvRecorder(self.path, calibration, calibration[0])

    def add(self, measurement, sent_pwm):
        if measurement['pwm'] != self.pwm or sent_pwm != self.pwm:
            raise ValueError('PWM mudou durante a coleta; repita com patamar constante.')
        if self.recorder.record(measurement, sent_pwm):
            amps = current_amperes(measurement['adc'], *self.recorder.calibration)
            self.samples.append((self.recorder.elapsed_ms/1000, amps, measurement['rpm']))
        return bool(self.samples) and self.samples[-1][0] >= self.duration

    def register_voltage(self, voltage):
        if not self.samples or self.closed:
            raise ValueError('Registre a leitura durante uma coleta ativa.')
        self.voltage = positive_number(voltage)
        self.voltage_readings.append({'tempo_s': self.samples[-1][0], 'va_v': self.voltage})

    def finish(self, interruption=None):
        if self.closed:
            raise ValueError('Coleta ja encerrada.')
        self.closed = True
        self.recorder.close()
        result = {
            'status': 'interrompido' if interruption else 'concluido',
            'motivo': interruption,
            'csv': self.path.name,
            'sha256': hashlib.sha256(self.path.read_bytes()).hexdigest(),
            'pwm': self.pwm, 'amostras': len(self.samples),
            'ra_ohm_informado': self.resistance, 'reducao_informada': self.ratio,
            'calibracao': dict(zip(('vref_v', 'zero_v', 'sensibilidade_v_por_a'), self.recorder.calibration)),
            'va_v_manual': self.voltage,
            'leituras_multimetro_durante_coleta': self.voltage_readings,
            'hipoteses': ['Va manual considerado constante no intervalo.',
                         'Ra informado pelo operador, sem verificacao automatica.',
                         'Modelo ideal de ima permanente; queda de escovas nao separada.',
                         'Encoder no eixo de saida; Kt estimado por igualdade SI com Ke.'],
        }
        if self.samples:
            times, currents, speeds = zip(*self.samples)
            result.update(duracao_real_s=times[-1], corrente_media_a=mean(currents),
                          corrente_desvio_a=pstdev(currents), rpm_saida_media=mean(speeds),
                          rpm_saida_desvio=pstdev(speeds))
            gaps = [b-a for a,b in zip(times, times[1:])]
            result['maior_intervalo_s'] = max(gaps, default=0)
        if not interruption:
            try:
                if len(self.samples) < 2 or self.samples[-1][0] < self.duration:
                    raise ValueError('Coleta incompleta.')
                rpm = result['rpm_saida_media']
                amps = result['corrente_media_a']
                if rpm <= 0 or amps <= 0:
                    raise ValueError('Verifique sentido do encoder e polaridade/calibracao de corrente.')
                omega = self.ratio * rpm * 2*math.pi/60
                emf = self.voltage - self.resistance*amps
                if emf <= 0:
                    raise ValueError('Va-Ra*I deve ser positivo; confira os parametros e a calibracao.')
                ke = emf/omega
                result.update(omega_motor_rad_s=omega, fem_estimada_v=emf,
                              ke_v_s_por_rad=ke, kt_estimado_nm_por_a=ke)
                quarter = max(1, len(speeds)//4)
                result['variacao_rpm_entre_quartos'] = mean(speeds[-quarter:])-mean(speeds[:quarter])
                result['aviso'] = ('Estimativa preliminar. Confira estabilidade, Ra e calibracao; '
                                   'a tensao e manual e nao uma amostra sincronizada do Arduino.')
                if not self.voltage_readings:
                    result['aviso'] += ' A tensao nao foi confirmada durante esta coleta.'
            except ValueError as error:
                result['status'] = 'sem_estimativa'
                result['motivo'] = str(error)
        metadata = self.path.with_suffix('.json')
        with metadata.open('w', encoding='utf-8') as file:
            json.dump(result, file, ensure_ascii=False, indent=2, allow_nan=False)
            file.write('\n')
        return result


class MotorConstantsWindow(tk.Toplevel):
    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.capture = None
        self.title('Motor DC — estimar Ke e Kt')
        self.geometry('640x500')
        self.minsize(600, 490)
        self.fields = {}
        self.fixed_entries = []
        page = ttk.Frame(self, padding=16)
        page.pack(fill='both', expand=True)
        ttk.Label(page, text='1. Calibre a corrente no painel. Inicie o motor e aguarde estabilizar.\n'
                  '2. Capture 20 s e registre a tensão do multímetro durante a coleta.',
                  wraplength=600).pack(anchor='w', pady=(0, 12))
        for key, label, default in (
            ('ra', 'Ra informado (Ω)', '1.35'), ('va', 'Tensão nos terminais do motor (V)', '10.3'),
            ('ratio', 'Redução motor/saída', '6'), ('duration', 'Duração da coleta (s)', '20'),
        ):
            row = ttk.Frame(page)
            row.pack(fill='x', pady=4)
            ttk.Label(row, text=label).pack(side='left')
            value = tk.StringVar(value=default)
            entry = ttk.Entry(row, textvariable=value, width=12)
            entry.pack(side='right')
            self.fields[key] = value
            if key != 'va':
                self.fixed_entries.append(entry)
        actions = ttk.Frame(page)
        actions.pack(fill='x', pady=12)
        self.start_button = ttk.Button(actions, text='Iniciar coleta', command=self.start_capture)
        self.start_button.pack(side='left')
        self.voltage_button = ttk.Button(actions, text='Registrar Va agora', command=self.register_voltage, state='disabled')
        self.voltage_button.pack(side='left', padx=8)
        ttk.Button(actions, text='Cancelar / PARAR', command=app.stop).pack(side='left')
        self.message = tk.StringVar(value='O ensaio usa o PWM já aplicado. Ao completar a coleta, o motor será parado.')
        ttk.Label(page, textvariable=self.message, wraplength=590, justify='left').pack(anchor='w', pady=8)
        ttk.Label(page, text='Va vem do multímetro; o Arduino mede somente corrente e encoder.\n'
                  'Kt é uma estimativa ideal em SI. Este ensaio não mede Ra nem La.',
                  wraplength=590).pack(anchor='w', side='bottom', pady=8)
        self.protocol('WM_DELETE_WINDOW', self.close)

    def start_capture(self):
        if self.capture:
            return
        try:
            app = self.app
            if (not app.connection or not app.running or app.latest_measurement is None
                    or time.monotonic()-app.last_telemetry_at >= 1):
                raise ValueError('Conecte, inicie o motor no painel e aguarde estabilizar.')
            if app.recorder is not None:
                raise ValueError('Finalize o CSV comum antes deste ensaio, que grava seu próprio CSV.')
            pwm = app.latest_measurement['pwm']
            if pwm <= 0 or pwm != app.last_sent_pwm or pwm != app.pwm.get():
                raise ValueError('Aguarde o PWM aplicado coincidir com o escolhido.')
            values = [positive_number(self.fields[key].get()) for key in ('ra', 'va', 'ratio', 'duration')]
            calibration, _ = app.read_current_calibration()
            if calibration is None:
                raise ValueError('Preencha a calibração da corrente no painel.')
            path = filedialog.asksaveasfilename(parent=self, title='Salvar ensaio Ke/Kt',
                defaultextension='.csv', filetypes=[('CSV', '*.csv')],
                initialfile=time.strftime('constantes_%Y%m%d_%H%M%S.csv'))
            if not path:
                return
            # O resumo usa o mesmo nome com extensao .json; nao substituir arquivo existente.
            if Path(path).exists() or Path(path).with_suffix('.json').exists():
                raise ValueError('Escolha um nome novo para CSV e JSON.')
            self.capture = RegimeCapture(path, *values, calibration, pwm)
            for entry in app.calibration_entries + self.fixed_entries:
                entry.configure(state='disabled')
            self.start_button.configure(state='disabled')
            self.voltage_button.configure(state='normal')
            self.message.set('Coletando. Leia o multímetro, preencha Va e clique em Registrar Va agora.')
        except (ValueError, OSError) as error:
            self.message.set(str(error))

    def register_voltage(self):
        if not self.capture:
            return
        try:
            self.capture.register_voltage(self.fields['va'].get())
            self.message.set('Tensão manual registrada durante a coleta; aguarde o término.')
        except ValueError as error:
            self.message.set(str(error))

    def on_measurement(self, measurement, sent_pwm):
        if not self.capture:
            return
        try:
            complete = self.capture.add(measurement, sent_pwm)
            if complete:
                self.finish_capture()
                self.app.stop()
        except (OSError, ValueError) as error:
            self.abort(str(error))
            self.app.stop()

    def finish_capture(self, interruption=None):
        capture = self.capture
        if capture is None:
            return
        self.capture = None
        for entry in self.app.calibration_entries + self.fixed_entries:
            entry.configure(state='normal')
        self.start_button.configure(state='normal')
        self.voltage_button.configure(state='disabled')
        try:
            result = capture.finish(interruption)
            if result['status'] == 'concluido':
                self.message.set(f"Concluído: {result['amostras']} amostras em {result['duracao_real_s']:.2f} s.\n"
                    f"I = {result['corrente_media_a']:.3f} A; saída = {result['rpm_saida_media']:.2f} RPM\n"
                    f"Ke = {result['ke_v_s_por_rad']:.6f} V·s/rad\n"
                    f"Kt estimado = {result['kt_estimado_nm_por_a']:.6f} N·m/A\n"
                    f"{result['aviso']}\nCSV e resumo JSON: {capture.path.name}")
            else:
                self.message.set(f"Sem resultado válido: {result['motivo']}\nDados parciais: {capture.path}")
        except (OSError, ValueError) as error:
            self.message.set(f'Erro ao finalizar: {error}. Confira o CSV em {capture.path}.')

    def abort(self, reason):
        self.finish_capture(reason)

    def close(self):
        if self.capture:
            self.app.stop()
        self.destroy()
