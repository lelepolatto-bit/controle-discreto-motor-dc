"""Painel de PWM manual.

Fluxo: abrir a serial -> receber telemetria -> liberar Iniciar -> repetir PWM.
O Tkinter chama poll() periodicamente, sem uma thread adicional.
"""
import time
import math
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

import serial
from serial.tools import list_ports
from protocol import decode_line, current_amperes, decode_firmware_status
from csv_recorder import CsvRecorder
from live_plot import LiveSamples, LivePlot
from motor_constants import MotorConstantsWindow

SERIAL_BAUD = 115200
POLL_INTERVAL_MS = 20
COMMAND_INTERVAL_SECONDS = 0.1
TELEMETRY_TIMEOUT_SECONDS = 1.0
MAX_SERIAL_READ_BYTES = 2048
MAX_TELEMETRY_LINE_BYTES = 160


class Dashboard(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('Motor DC — PWM manual')
        self.geometry('680x770')
        self.minsize(620, 760)
        self.connection = None
        self.firmware_info = None
        self.running = False
        self.last_sent_pwm = 0
        self.recorder = None
        self.live_samples = LiveSamples()
        self.live_plot = None
        self.constants_window = None
        self.last_telemetry_at = 0
        self.last_command_at = 0
        self.receive_buffer = bytearray()
        self.discarding_line = False
        self.latest_measurement = None
        self.status = tk.StringVar(value='Selecione a porta e conecte.')
        self.pwm = tk.IntVar(value=0)
        measurement_names = ('current', 'angle', 'rpm', 'adc', 'applied')
        self.values = {
            name: tk.StringVar(value='—') for name in measurement_names
        }
        self.control_description = tk.StringVar(value='PWM desejado (aguardando placa)')
        self.pwm_description = tk.StringVar(value='0 / 255  ·  0%')
        self.link_description = tk.StringVar(value='115200 baud · 8N1')
        self.connection_state = tk.StringVar(value='DESCONECTADO')
        self.recording_status = tk.StringVar(value='Gravação parada · todas as amostras')
        self.current_note = tk.StringVar(value='Preencha a calibração abaixo')
        self.build_ui()
        self.pwm.trace_add('write', self.update_pwm_description)
        self.refresh_ports()
        self.protocol('WM_DELETE_WINDOW', self.close)
        self.poll_id = self.after(POLL_INTERVAL_MS, self.poll)

    def build_ui(self):
        """Interface compacta com controles padrao e secoes bem delimitadas."""
        page = ttk.Frame(self, padding=16)
        page.pack(fill='both', expand=True)
        page.columnconfigure(0, weight=1)
        page.rowconfigure(5, weight=1)

        self.build_connection_section(page)
        self.build_measurement_section(page)
        self.build_control_section(page)
        self.build_calibration_section(page)
        self.build_recording_section(page)

        ttk.Separator(page).grid(row=6, column=0, sticky='ew', pady=(12, 8))
        self.status_label = ttk.Label(page, textvariable=self.status, wraplength=600)
        self.status_label.grid(row=7, column=0, sticky='w')
        page.bind('<Configure>', self.resize_status_text)

    def resize_status_text(self, event):
        self.status_label.configure(wraplength=max(200, event.width - 32))

    def build_connection_section(self, page):
        section = ttk.LabelFrame(page, text='Conexão', padding=10)
        section.grid(row=0, column=0, sticky='ew', pady=(0, 10))
        section.columnconfigure(1, weight=1)
        ttk.Label(section, text='Porta').grid(row=0, column=0, padx=(0, 8))
        self.port = ttk.Combobox(section, width=22)
        self.port.grid(row=0, column=1, sticky='ew', padx=(0, 8))
        ttk.Button(section, text='Atualizar', command=self.refresh_ports).grid(
            row=0, column=2, padx=(0, 8)
        )
        self.connect_button = ttk.Button(
            section, text='Conectar', command=self.toggle_connection
        )
        self.connect_button.grid(row=0, column=3)
        ttk.Label(section, textvariable=self.link_description).grid(
            row=1, column=0, sticky='w', pady=(8, 0)
        )
        ttk.Button(section, text='Ensaio Ke / Kt', command=self.open_constants).grid(
            row=1, column=1, sticky='w', pady=(8, 0)
        )
        ttk.Label(section, textvariable=self.connection_state).grid(
            row=1, column=2, columnspan=2, sticky='e', pady=(8, 0)
        )

    def build_measurement_section(self, page):
        section = ttk.LabelFrame(page, text='Medições', padding=10)
        section.grid(row=1, column=0, sticky='ew', pady=(0, 10))
        section.columnconfigure(1, weight=1)
        measurements = (
            ('current', 'Corrente', 'A'),
            ('angle', 'Ângulo', '°'),
            ('rpm', 'Velocidade', 'RPM'),
            ('applied', 'PWM aplicado', ''),
            ('adc', 'Entrada do sensor', ''),
        )
        for row, (key, label, unit) in enumerate(measurements):
            ttk.Label(section, text=label, width=20).grid(
                row=row, column=0, sticky='w', pady=4
            )
            ttk.Label(section, textvariable=self.values[key], anchor='e').grid(
                row=row, column=1, sticky='ew', padx=(12, 10), pady=4
            )
            ttk.Label(section, text=unit, width=4).grid(
                row=row, column=2, sticky='w', pady=4
            )

    def build_control_section(self, page):
        section = ttk.LabelFrame(page, text='Controle manual de PWM', padding=10)
        section.grid(row=2, column=0, sticky='ew', pady=(0, 10))
        section.columnconfigure(0, weight=1)
        ttk.Label(section, textvariable=self.control_description).grid(row=0, column=0, sticky='w')
        ttk.Label(section, textvariable=self.pwm_description).grid(
            row=0, column=1, sticky='e'
        )
        self.slider = tk.Scale(
            section, from_=0, to=255, orient='horizontal', variable=self.pwm,
            showvalue=False, resolution=1, tickinterval=51,
            highlightthickness=0, state='disabled',
        )
        self.slider.grid(row=1, column=0, columnspan=2, sticky='ew', pady=(4, 8))
        actions = ttk.Frame(section)
        actions.grid(row=2, column=0, columnspan=2, sticky='e')
        self.start_button = ttk.Button(
            actions, text='Iniciar', command=self.start, state='disabled'
        )
        self.start_button.pack(side='left', padx=(0, 8))
        ttk.Button(actions, text='PARAR', command=self.stop).pack(side='left')

    def build_calibration_section(self, page):
        section = ttk.LabelFrame(page, text='Calibração da corrente', padding=10)
        section.grid(row=3, column=0, sticky='ew')
        self.calibration = {}
        self.calibration_entries = []
        fields = (
            ('vref', 'Referência ADC (V)', '5.0'),
            ('zero', 'Zero (V)', ''),
            ('sensitivity', 'Sensibilidade (V/A)', ''),
        )
        for column, (key, label, default) in enumerate(fields):
            section.columnconfigure(column, weight=1, uniform='calibration')
            field = ttk.Frame(section)
            field.grid(row=0, column=column, sticky='ew',
                       padx=(0 if column == 0 else 6, 0 if column == 2 else 6))
            ttk.Label(field, text=label).pack(anchor='w')
            field_value = tk.StringVar(value=default)
            entry = ttk.Entry(field, textvariable=field_value, width=12)
            entry.pack(fill='x', pady=(5, 0))
            self.calibration_entries.append(entry)
            self.calibration[key] = field_value
        ttk.Label(section, textvariable=self.current_note, wraplength=560).grid(
            row=1, column=0, columnspan=3, sticky='w', pady=(8, 0)
        )

    def build_recording_section(self, page):
        section = ttk.Frame(page)
        section.grid(row=4, column=0, sticky='ew', pady=(12, 0))
        section.columnconfigure(1, weight=1)
        self.record_button = ttk.Button(
            section, text='Gravar CSV', command=self.toggle_recording
        )
        self.record_button.grid(row=0, column=0, sticky='w', padx=(0, 12))
        ttk.Label(section, textvariable=self.recording_status, wraplength=410).grid(
            row=0, column=1, sticky='w'
        )
        ttk.Button(section, text='Gráfico em tempo real', command=self.open_live_plot).grid(
            row=1, column=0, columnspan=2, sticky='w', pady=(8, 0)
        )

    def open_constants(self):
        if self.constants_window is not None and self.constants_window.winfo_exists():
            self.constants_window.deiconify()
            self.constants_window.lift()
        else:
            self.constants_window = MotorConstantsWindow(self)

    def constants_capture_active(self):
        return (self.constants_window is not None and self.constants_window.winfo_exists()
                and self.constants_window.capture is not None)

    def open_live_plot(self):
        if self.live_plot is not None and self.live_plot.winfo_exists():
            self.live_plot.deiconify()
            self.live_plot.lift()
            return
        try:
            self.live_plot = LivePlot(self, self.live_samples)
        except ImportError:
            messagebox.showerror(
                'Gráfico em tempo real',
                'Instale as dependências no ambiente do painel:\n'
                'python3 -m pip install -r dashboard/requirements.txt', parent=self,
            )

    def read_current_calibration(self):
        """Mesma calibracao para o CSV e as curvas ao vivo."""
        calibration = None
        vref = None
        try:
            vref = float(self.calibration['vref'].get().replace(',', '.'))
            if not math.isfinite(vref) or vref <= 0:
                vref = None
            zero = float(self.calibration['zero'].get().replace(',', '.'))
            sensitivity = float(self.calibration['sensitivity'].get().replace(',', '.'))
            current_amperes(0, vref if vref is not None else 0, zero, sensitivity)
            calibration = (vref, zero, sensitivity)
        except ValueError:
            pass  # ADC continua sendo gravado mesmo sem conversao para amperes.

        return calibration, vref

    def toggle_recording(self):
        if self.constants_capture_active():
            self.recording_status.set('O ensaio Ke/Kt já grava um CSV; aguarde ou cancele o ensaio.')
            return
        if self.recorder is not None:
            self.stop_recording()
            return
        if (not self.connection or self.latest_measurement is None
                or time.monotonic() - self.last_telemetry_at >= TELEMETRY_TIMEOUT_SECONDS):
            self.recording_status.set('Conecte e aguarde a telemetria antes de gravar.')
            return

        path = filedialog.asksaveasfilename(
            parent=self, title='Salvar dados dos sensores',
            defaultextension='.csv', filetypes=[('Arquivo CSV', '*.csv')],
            initialfile=time.strftime('motor_%Y%m%d_%H%M%S.csv'),
        )
        if not path:
            return

        calibration, vref = self.read_current_calibration()

        try:
            self.recorder = CsvRecorder(path, calibration, vref)
        except OSError as error:
            self.recording_status.set(f'Erro ao abrir CSV: {error}')
            return
        for entry in self.calibration_entries:
            entry.configure(state='disabled')
        self.live_samples.clear()  # Primeira linha do grafico e do CSV terao tempo zero.
        self.record_button.configure(text='Parar gravação')
        note = ' · sem calibração em A' if calibration is None else ''
        sample_ms = (self.firmware_info['sample_ms'] if self.firmware_info
                     else self.latest_measurement['dt'])
        self.recording_status.set(f'Gravando: {Path(path).name} · {sample_ms} ms · todas{note}')

    def stop_recording(self, message=None):
        if self.recorder is None:
            return
        recorder = self.recorder
        self.recorder = None
        try:
            recorder.close()
        except OSError as error:
            message = f'Erro ao fechar CSV: {error}'
        for entry in self.calibration_entries:
            entry.configure(state='normal')
        self.record_button.configure(text='Gravar CSV')
        self.recording_status.set(
            message or f'CSV salvo · {recorder.rows_written} linhas gravadas'
        )

    def update_pwm_description(self, *_):
        requested_pwm = self.pwm.get()
        percent = requested_pwm * 100 / 255
        self.pwm_description.set(f'{requested_pwm} / 255  ·  {percent:.0f}%')

    def update_connection_state(self):
        if not self.connection:
            label = 'Desconectado'
        elif time.monotonic() - self.last_telemetry_at >= TELEMETRY_TIMEOUT_SECONDS:
            label = 'Aguardando dados'
        elif self.running:
            label = 'Controle ativo'
        else:
            label = 'Conectado'
        self.connection_state.set(label)

    def refresh_ports(self):
        # As portas USB aparecem primeiro; as portas internas continuam na lista.
        devices = sorted(
            list_ports.comports(),
            key=lambda port: (port.vid is None, port.device),
        )
        ports = [port.device for port in devices]
        self.port['values'] = ports
        if not self.port.get() and ports:
            self.port.set(ports[0])

    def send(self, command):
        """Envia um comando ASCII completo, incluindo a quebra de linha."""
        payload = (command + '\n').encode('ascii')
        if self.connection.write(payload) != len(payload):
            raise OSError('Envio serial incompleto')
        # Registrar o comando enviado de fato, em vez da posicao da barra.
        if command.startswith('PWM,'):
            self.last_sent_pwm = int(command.split(',')[1])
        elif command in ('STOP', 'DISCONNECT'):
            self.last_sent_pwm = 0

    def toggle_connection(self):
        if self.connection:
            self.disconnect()
            return
        try:
            self.connection = serial.Serial(
                self.port.get().strip(),
                baudrate=SERIAL_BAUD,
                timeout=0,  # Ler apenas os bytes ja disponiveis.
                write_timeout=0.1,
                exclusive=True,  # Exclusao cooperativa da porta no Linux.
            )
            self.send('STOP')
            self.send('STATUS')
        except (OSError, serial.SerialException, ValueError) as exc:
            self.disconnect(f'Falha ao conectar: {exc}')
            return
        self.receive_buffer.clear()
        self.discarding_line = False
        self.live_samples.clear()
        self.last_telemetry_at = 0
        self.last_command_at = 0
        self.latest_measurement = None
        self.firmware_info = None
        self.slider.configure(state='disabled')
        self.link_description.set('115200 baud · aguardando configuração')
        self.connect_button.configure(text='Desconectar')
        self.status.set('Aguardando firmware simples. O Nano pode reiniciar ao abrir a porta.')

    def start(self):
        telemetry_is_recent = (
            self.last_telemetry_at > 0
            and time.monotonic() - self.last_telemetry_at < TELEMETRY_TIMEOUT_SECONDS
        )
        if (self.connection and telemetry_is_recent and self.firmware_info
                and not self.firmware_info['current_trip']):
            self.running = True
            self.last_command_at = 0
            self.start_button.configure(state='disabled')

    def stop(self):
        if self.constants_capture_active():
            self.constants_window.abort('Parada solicitada durante a coleta.')
        self.running = False
        self.pwm.set(0)
        if self.connection:
            try:
                self.send('STOP')
            except (OSError, serial.SerialException) as exc:
                self.disconnect(f'Falha serial: {exc}')
        self.status.set('Motor parado; PWM desejado zerado.')

    def disconnect(self, message='Desconectado'):
        if self.constants_capture_active():
            self.constants_window.abort('Desconexão durante a coleta.')
        self.stop_recording()
        self.running = False
        self.pwm.set(0)
        if self.connection:
            try:
                self.send('DISCONNECT')
            except (OSError, serial.SerialException):
                pass
            self.connection.close()
        self.connection = None
        self.firmware_info = None
        self.slider.configure(state='disabled')
        self.link_description.set('115200 baud · 8N1')
        self.control_description.set('PWM desejado (aguardando placa)')
        self.last_telemetry_at = 0
        self.latest_measurement = None
        self.start_button.configure(state='disabled')
        self.connect_button.configure(text='Conectar')
        for var in self.values.values():
            var.set('—')
        self.current_note.set('Preencha a calibração abaixo')
        self.status.set(message)

    def measurements(self, data):
        """Atualiza os indicadores; corrente depende da calibracao preenchida."""
        self.values['angle'].set(f'{data["angle"]:.2f}')
        self.values['rpm'].set(f'{data["rpm"]:.2f}')
        self.values['applied'].set(
            f'{data["pwm"]} / 255  ·  {data["pwm"] * 100 / 255:.0f}%'
        )
        self.values['adc'].set(f'ADC {data["adc"]}')
        try:
            vref = float(self.calibration['vref'].get().replace(',', '.'))
            sensor_voltage = data['adc'] * vref / 1023
            self.values['adc'].set(f'ADC {data["adc"]}  ·  {sensor_voltage:.3f} V')
            zero = float(self.calibration['zero'].get().replace(',', '.'))
            sensitivity = float(self.calibration['sensitivity'].get().replace(',', '.'))
            amps = current_amperes(data['adc'], vref, zero, sensitivity)
            self.values['current'].set(f'{amps:.3f}')
            self.current_note.set('Calculada com a calibração informada')
        except ValueError:
            self.values['current'].set('—')
            self.current_note.set('Preencha zero e sensibilidade válidos')

    def receive_telemetry(self):
        """Acumula fragmentos USB ate receber uma quebra de linha."""
        received_bytes = self.connection.read(MAX_SERIAL_READ_BYTES)
        for received_byte in received_bytes:
            if received_byte == ord('\n'):
                self.process_telemetry_line()
                self.receive_buffer.clear()
                self.discarding_line = False
                continue

            if self.discarding_line:
                continue

            self.receive_buffer.append(received_byte)
            if len(self.receive_buffer) > MAX_TELEMETRY_LINE_BYTES:
                self.receive_buffer.clear()
                self.discarding_line = True

    def apply_firmware_status(self, info):
        """Sincroniza a barra e mostra cortes do firmware sem esconder a causa."""
        self.firmware_info = info
        mode = 'Pesquisa' if info['research'] else 'Manual'
        self.link_description.set(f'115200 baud · {mode} · PWM 0–{info["pwm_max"]}')
        self.control_description.set(f'PWM desejado (0 a {info["pwm_max"]})')
        previous_reference = self.pwm.get()
        self.slider.configure(to=info['pwm_max'], tickinterval=max(1, info['pwm_max']//5))
        if previous_reference > info['pwm_max']:
            self.stop()  # Nao transformar uma referencia antiga em movimento inesperado.
        if info['current_trip']:
            self.start_button.configure(state='disabled')
            if self.running:
                self.stop()
            self.pwm.set(0)
            self.slider.configure(state='disabled')
        else:
            self.slider.configure(state='normal')

    def process_telemetry_line(self):
        """Uma linha invalida e ignorada; a proxima pode ser lida normalmente."""
        if self.discarding_line:
            return

        if self.receive_buffer.startswith(b'STATUS,'):
            try:
                info = decode_firmware_status(bytes(self.receive_buffer))
            except (ValueError, UnicodeError):
                return
            self.apply_firmware_status(info)
            return

        try:
            measurement = decode_line(bytes(self.receive_buffer))
        except (ValueError, UnicodeError):
            return

        self.latest_measurement = measurement
        self.last_telemetry_at = time.monotonic()
        if self.recorder is not None:
            try:
                self.recorder.record(measurement, self.last_sent_pwm)
            except (OSError, ValueError) as error:
                self.stop_recording(f'Gravação interrompida: {error}')
        if self.recorder is not None:
            calibration = self.recorder.calibration
        else:
            calibration, _ = self.read_current_calibration()
        amps = current_amperes(measurement['adc'], *calibration) if calibration else math.nan
        self.live_samples.append(measurement, self.last_sent_pwm, amps)
        if self.constants_capture_active():
            self.constants_window.on_measurement(measurement, self.last_sent_pwm)

    def update_motor_command(self, now, telemetry_is_recent):
        """Repete PWM em movimento ou PING para manter o LED de conexao aceso."""
        if self.running and not telemetry_is_recent:
            self.stop()
            self.status.set(
                'Telemetria perdida. Motor parado; pressione Iniciar para retomar.'
            )

        elapsed_since_send = now - self.last_command_at
        if telemetry_is_recent and elapsed_since_send >= COMMAND_INTERVAL_SECONDS:
            if self.running:
                self.send(f'PWM,{self.pwm.get()}')
            else:
                self.send('PING')
            self.last_command_at = now

    def poll(self):
        """Executa um ciclo curto e agenda o proximo, sem bloquear a interface."""
        try:
            if self.connection:
                self.receive_telemetry()

                now = time.monotonic()
                telemetry_is_recent = (
                    self.last_telemetry_at > 0
                    and now - self.last_telemetry_at < TELEMETRY_TIMEOUT_SECONDS
                )
                if not telemetry_is_recent and self.recorder is not None:
                    self.stop_recording('CSV encerrado: telemetria interrompida.')
                self.update_motor_command(now, telemetry_is_recent)

                can_start = (telemetry_is_recent and self.firmware_info is not None
                             and not self.firmware_info['current_trip'] and not self.running)
                self.start_button.configure(
                    state='normal' if can_start else 'disabled'
                )
                if self.latest_measurement:
                    self.measurements(self.latest_measurement)

                if telemetry_is_recent:
                    if self.firmware_info and self.firmware_info['current_trip']:
                        self.status.set('Corte por corrente do firmware. Desconecte e reconecte para reiniciar a placa.')
                    elif self.firmware_info is None:
                        self.status.set('Telemetria recebida; aguardando limites do firmware atualizado.')
                    elif self.running:
                        self.status.set('PWM manual ativo')
                    else:
                        self.status.set(
                            'Conectado. Ajuste o PWM e pressione Iniciar.'
                        )
        except (OSError, serial.SerialException) as error:
            self.disconnect(f'Conexão perdida: {error}')
        finally:
            self.update_connection_state()
            # Mesmo sem conexao, o Tkinter precisa continuar atendendo a tela.
            self.poll_id = self.after(POLL_INTERVAL_MS, self.poll)

    def close(self):
        self.after_cancel(self.poll_id)
        self.disconnect()
        if self.live_plot is not None and self.live_plot.winfo_exists():
            self.live_plot.close()
        self.destroy()


if __name__ == '__main__':
    Dashboard().mainloop()
