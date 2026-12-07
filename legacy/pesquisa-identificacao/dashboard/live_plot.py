"""Grafico ao vivo: guarda as amostras e redesenha em ritmo separado da serial."""
from collections import deque
import math
import tkinter as tk
from tkinter import ttk


class LiveSamples:
    """Historico limitado em memoria, com o relogio real do Arduino."""
    def __init__(self):
        self.rows = deque(maxlen=5000)
        self.previous_ms = None
        self.elapsed_ms = 0

    def clear(self):
        self.rows.clear()
        self.previous_ms = None
        self.elapsed_ms = 0

    def append(self, measurement, sent_pwm, current):
        timestamp = measurement['t']
        if self.previous_ms is not None:
            interval = (timestamp - self.previous_ms) & 0xffffffff
            if interval == 0:
                return
            if interval >= 0x80000000:
                self.clear()  # A placa reiniciou: comecar outra linha do tempo.
            else:
                self.elapsed_ms += interval
        self.previous_ms = timestamp
        self.rows.append((self.elapsed_ms / 1000, sent_pwm, measurement['pwm'],
                          measurement['rpm'], current, measurement['dt'] / 1000))

    def window(self, seconds):
        """Retorna pontos reais, interrompendo linhas onde faltam amostras."""
        if not self.rows:
            return []
        start = self.rows[-1][0] - seconds
        result = []
        previous = None
        for row in self.rows:
            if row[0] < start:
                continue
            if previous is not None and row[0] - previous[0] > 1.5 * row[5] + 1e-9:
                result.append((previous[0] + previous[5],) + (math.nan,) * 5)
            result.append(row)
            previous = row
        return result


class LivePlot(tk.Toplevel):
    """Janela independente: fechar ou pausar o desenho nao altera a aquisicao."""
    def __init__(self, parent, samples):
        # Importacao tardia: o controle do motor funciona sem Matplotlib.
        from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
        from matplotlib.figure import Figure

        super().__init__(parent)
        self.title('Motor DC — gráfico em tempo real')
        self.geometry('920x740')
        self.minsize(680, 540)
        self.samples = samples
        self.paused = False
        self.dirty = True
        self.after_id = None
        self.seconds = tk.StringVar(value='5')

        actions = ttk.Frame(self, padding=10)
        actions.pack(fill='x')
        ttk.Label(actions, text='Janela (s)').pack(side='left')
        selector = ttk.Combobox(actions, textvariable=self.seconds,
                                values=('1', '2', '5', '10'), width=5, state='readonly')
        selector.pack(side='left', padx=8)
        selector.bind('<<ComboboxSelected>>', lambda event: self.request_draw())
        self.pause_button = ttk.Button(actions, text='Pausar visualização', command=self.toggle_pause)
        self.pause_button.pack(side='left')
        ttk.Label(actions, text='Pausar o gráfico mantém a gravação CSV.').pack(side='right')

        figure = Figure(figsize=(9, 6), dpi=100, layout='constrained')
        rpm_axis, current_axis = figure.subplots(2, 1, sharex=True)
        pwm_axis = rpm_axis.twinx()
        # PWM e RPM compartilham o tempo, mas mantem suas unidades e escalas.
        self.axes = (pwm_axis, rpm_axis, current_axis)
        for axis, label in ((rpm_axis, 'Rotação (RPM)'), (current_axis, 'Corrente (A)')):
            axis.set_ylabel(label)
            axis.grid(True, color='#dddddd', linewidth=.6)
            axis.spines[['top', 'right']].set_visible(False)
        rpm_axis.set_title('Rotação e comando aplicado', loc='left', fontsize=10)
        rpm_axis.yaxis.label.set_color('#26734d')
        rpm_axis.tick_params(axis='y', colors='#26734d')
        pwm_axis.set_ylabel('PWM (0–255)', color='#1f77b4')
        pwm_axis.tick_params(axis='y', colors='#1f77b4')
        pwm_axis.spines['top'].set_visible(False)
        self.lines = [
            pwm_axis.step([], [], where='post', label='PWM enviado', color='#1f77b4')[0],
            pwm_axis.step([], [], where='post', label='PWM aplicado', color='#d97706', linestyle='--')[0],
            rpm_axis.plot([], [], label='Rotação', color='#26734d', marker='.', markersize=3, linewidth=1)[0],
            current_axis.plot([], [], color='#b63636', marker='.', markersize=3, linewidth=1)[0],
        ]
        rpm_axis.legend(handles=self.lines[:3], loc='upper left', frameon=True, facecolor='white',
                        edgecolor='none', framealpha=.95, ncol=3, fontsize=9)
        pwm_axis.set_ylim(-8, 263)
        current_axis.set_xlabel('Tempo do ensaio (s)')
        self.current_note = current_axis.text(.5, .5, 'Preencha a calibração para visualizar amperes.',
                                             ha='center', transform=current_axis.transAxes)
        self.canvas = FigureCanvasTkAgg(figure, master=self)
        toolbar = NavigationToolbar2Tk(self.canvas, self, pack_toolbar=False)
        toolbar.pack(side='bottom', fill='x')
        self.canvas.get_tk_widget().pack(fill='both', expand=True)
        ttk.Label(self, text='Todas as amostras recebidas · desenho até 10 vezes/s · ao iniciar CSV, tempo volta a zero',
                  padding=(10, 4)).pack(side='bottom', fill='x')
        self.protocol('WM_DELETE_WINDOW', self.close)
        self.refresh()

    def request_draw(self):
        self.dirty = True

    def toggle_pause(self):
        self.paused = not self.paused
        self.pause_button.configure(text='Retomar visualização' if self.paused else 'Pausar visualização')
        self.dirty = True

    def refresh(self):
        if not self.paused:
            rows = self.samples.window(float(self.seconds.get()))
            # Sem dados novos, conservar tambem o zoom manual da barra de ferramentas.
            if rows and (self.dirty or rows[-1] != getattr(self, 'last_row', None)):
                times = [row[0] for row in rows]
                for column, line in enumerate(self.lines, start=1):
                    line.set_data(times, [row[column] for row in rows])
                end = rows[-1][0]
                self.axes[0].set_xlim(max(0, end-float(self.seconds.get())), max(end, .01))
                for axis in self.axes[1:]:
                    axis.relim()
                    axis.autoscale_view(scalex=False)
                self.current_note.set_visible(not any(math.isfinite(row[4]) for row in rows))
                self.last_row = rows[-1]
                self.dirty = False
                self.canvas.draw_idle()
        self.after_id = self.after(100, self.refresh)

    def close(self):
        if self.after_id is not None:
            self.after_cancel(self.after_id)
        self.destroy()
