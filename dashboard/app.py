"""Painel de PWM manual.

Fluxo: abrir a serial -> receber telemetria -> liberar Iniciar -> repetir PWM.
O Tkinter chama poll() periodicamente, sem uma thread adicional.
"""
from datetime import datetime
import hashlib
import math
from pathlib import Path
import time
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

import serial
from serial.tools import list_ports
from protocol import decode_line, decode_vibration, current_amperes
from vibration_recorder import VibrationRecorder
from csv_recorder import CLOCK_RESET, CsvRecorder
from live_plot import LiveSamples, LivePlot

SERIAL_BAUD = 500000
POLL_INTERVAL_MS = 20
COMMAND_INTERVAL_SECONDS = 0.2
TELEMETRY_TIMEOUT_SECONDS = 1.0
MAX_SERIAL_READ_BYTES = 8192
MAX_TELEMETRY_LINE_BYTES = 160
PROJECT_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_DIR / 'dados_brutos'
METADATA_DIR = PROJECT_DIR / 'metadados'


def dashboard_fingerprint():
    digest = hashlib.sha256()
    for name in ('app.py', 'protocol.py', 'csv_recorder.py', 'live_plot.py', 'vibration_recorder.py'):
        digest.update(name.encode('ascii') + b'\0')
        digest.update((PROJECT_DIR / 'dashboard' / name).read_bytes())
    return digest.hexdigest()


class Dashboard(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('Motor DC — PWM manual')
        self.geometry('760x890')
        self.minsize(620, 760)
        self.connection = None
        self.running = False
        self.last_sent_pwm = 0
        self.recorder = None
        self.vibration_recorder = None
        self.dashboard_version = dashboard_fingerprint()
        self.live_samples = LiveSamples()
        self.live_plot = None
        self.last_telemetry_at = 0
        self.last_command_at = 0
        self.receive_buffer = bytearray()
        self.discarding_line = False
        self.latest_measurement = None
        self.status = tk.StringVar(value='Selecione a porta e conecte.')
        self.pwm = tk.IntVar(value=0)
        measurement_names = ('current', 'angle', 'rpm', 'encoder', 'adc', 'applied', 'accel', 'gyro', 'mpu_temp')
        self.values = {
            name: tk.StringVar(value='—') for name in measurement_names
        }
        self.pwm_description = tk.StringVar(value='0 / 255  ·  0%')
        self.connection_state = tk.StringVar(value='DESCONECTADO')
        self.recording_status = tk.StringVar(value='Gravação parada · todas as amostras')
        self.current_note = tk.StringVar(value='Calibração inicial provisória · confira na bancada')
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
        ttk.Label(section, text='500000 baud · 8N1').grid(
            row=1, column=0, columnspan=2, sticky='w', pady=(8, 0)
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
            ('rpm', 'Velocidade (RPM)', 'RPM'),
            ('encoder', 'Contagem do encoder', ''),
            ('applied', 'PWM aplicado', ''),
            ('adc', 'Entrada do sensor', ''),
            ('accel', 'Aceleração X/Y/Z', 'g'),
            ('gyro', 'Giro X/Y/Z', '°/s'),
            ('mpu_temp', 'Temperatura MPU', '°C'),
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
        ttk.Label(section, text='Valor desejado').grid(row=0, column=0, sticky='w')
        ttk.Label(section, textvariable=self.pwm_description).grid(
            row=0, column=1, sticky='e'
        )
        self.slider = tk.Scale(
            section, from_=0, to=255, orient='horizontal', variable=self.pwm,
            showvalue=False, resolution=1, tickinterval=51,
            highlightthickness=0,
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
            ('zero', 'Zero (V)', '2.510'),
            ('sensitivity', 'Sensibilidade (V/A)', '0.100'),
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
        """Devolve ((vref, zero, sensibilidade), vref).

        Sem ganho/zero validos, devolve (None, vref): ainda podemos mostrar
        a tensao do ADC. Sem Vref valida, devolve (None, None).
        """
        try:
            vref = float(self.calibration['vref'].get().replace(',', '.'))
            if not math.isfinite(vref) or vref <= 0:
                return None, None
        except ValueError:
            return None, None

        try:
            zero = float(self.calibration['zero'].get().replace(',', '.'))
            sensitivity = float(self.calibration['sensitivity'].get().replace(',', '.'))
            # A funcao tambem verifica se zero e sensibilidade sao validos.
            current_amperes(0, vref, zero, sensitivity)
            current_amperes(1023, vref, zero, sensitivity)
        except ValueError:
            return None, vref

        return (vref, zero, sensitivity), vref


    def toggle_recording(self):
        if self.recorder is not None:
            self.stop_recording()
            return
        if not self.connection or self.last_telemetry_at <= 0 or (
            time.monotonic() - self.last_telemetry_at >= TELEMETRY_TIMEOUT_SECONDS
        ):
            self.recording_status.set('Conecte e aguarde a telemetria antes de gravar.')
            return

        try:
            RAW_DIR.mkdir(exist_ok=True)
        except OSError as error:
            self.recording_status.set(f'Erro ao preparar pasta de dados: {error}')
            return
        name = datetime.now().strftime('motor_%Y%m%d_%H%M%S_%f.csv')
        selected = filedialog.asksaveasfilename(
            parent=self, title='Salvar dados dos sensores',
            defaultextension='.csv', filetypes=[('Arquivo CSV', '*.csv')],
            initialdir=str(RAW_DIR), initialfile=name,
        )
        if not selected:
            return
        if not self.connection or self.latest_measurement is None or (
            time.monotonic() - self.last_telemetry_at >= TELEMETRY_TIMEOUT_SECONDS
        ):
            self.recording_status.set('Conexão interrompida antes de iniciar o CSV.')
            return
        path = Path(selected).resolve()
        calibration, vref = self.read_current_calibration()
        try:
            events_path = None
            if path.parent == RAW_DIR:
                METADATA_DIR.mkdir(exist_ok=True)
                events_path = METADATA_DIR / path.with_suffix('.eventos.jsonl').name
            self.recorder = CsvRecorder(
                path, calibration, vref, events_path=events_path,
                metadata={
                    'modo': 'pwm_manual',
                    'painel_sha256': self.dashboard_version,
                    'protocolo_firmware': 'MOTOR,4 + VIB,2',
                    'vibracao_hz_nominal': 500, 'acelerometro_faixa_g': 8,
                    'acelerometro_filtro_hz': 92 if self.latest_measurement.get('mpu_id') == 0x70 else 94,
                    'mpu_id': self.latest_measurement.get('mpu_id'),
                    'porta_serial': self.connection.port,
                    'baud': SERIAL_BAUD,
                    'intervalo_arduino_anterior_ms': self.latest_measurement['dt'],
                    'pwm_aplicado_anterior': self.latest_measurement['pwm'],
                },
            )
            self.vibration_recorder = VibrationRecorder(
                path.with_name(path.stem + '_vibracao.csv'), self.recorder.trial_id)
            self.recorder.event('vibracao_configurada', arquivo=self.vibration_recorder.path.name,
                                taxa_nominal_hz=500, filtro_hz=92 if self.latest_measurement.get('mpu_id') == 0x70 else 94, faixa_g=8)
        except FileExistsError:
            if self.recorder is not None:
                self.stop_recording(reason='erro_abrir_vibracao')
            self.recording_status.set('Já existe um CSV ou diário com esse nome. Escolha outro.')
            return
        except OSError as error:
            if self.recorder is not None:
                self.stop_recording(reason='erro_abrir_vibracao')
            self.recording_status.set(f'Erro ao abrir CSV: {error}')
            return
        for entry in self.calibration_entries:
            entry.configure(state='disabled')
        self.live_samples.clear()
        self.record_button.configure(text='Parar gravação')
        note = ' · sem calibração em A' if calibration is None else ''
        self.recording_status.set(f'Gravando motor + vibração (500 Hz nominal){note}')

    def stop_recording(self, message=None, *, reason='parada_gravacao'):
        if self.recorder is None:
            return
        recorder = self.recorder
        self.recorder = None
        try:
            try:
                recorder.close(reason)
            finally:
                if self.vibration_recorder is not None:
                    self.vibration_recorder.close()
                    self.vibration_recorder = None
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
            )
            self.send('STOP')
        except (OSError, serial.SerialException, ValueError) as exc:
            self.disconnect(f'Falha ao conectar: {exc}')
            return
        self.receive_buffer.clear()
        self.discarding_line = False
        self.live_samples.clear()
        self.last_telemetry_at = 0
        self.last_command_at = 0
        self.latest_measurement = None
        self.connect_button.configure(text='Desconectar')
        self.status.set('Aguardando firmware simples. O Nano pode reiniciar ao abrir a porta.')

    def start(self):
        telemetry_is_recent = (
            self.last_telemetry_at > 0
            and time.monotonic() - self.last_telemetry_at < TELEMETRY_TIMEOUT_SECONDS
        )
        if self.connection and telemetry_is_recent:
            self.running = True
            self.last_command_at = 0
            self.start_button.configure(state='disabled')

    def stop(self):
        self.running = False
        self.pwm.set(0)
        if self.connection:
            try:
                self.send('STOP')
            except (OSError, serial.SerialException) as exc:
                self.disconnect(f'Falha serial: {exc}')
                return
        self.status.set('Comando de parada enviado. Confira o PWM aplicado.')

    def disconnect(self, message='Desconectado', *, reason='desconexao'):
        self.running = False
        self.pwm.set(0)
        if self.connection:
            try:
                self.send('DISCONNECT')
            except (OSError, serial.SerialException):
                pass
            try:
                self.connection.close()
            except (OSError, serial.SerialException):
                pass
        self.connection = None
        self.stop_recording(reason=reason)
        self.last_telemetry_at = 0
        self.latest_measurement = None
        self.start_button.configure(state='disabled')
        self.connect_button.configure(text='Conectar')
        for var in self.values.values():
            var.set('—')
        self.current_note.set('Calibração preservada nos campos acima')
        self.status.set(message)

    def measurements(self, data):
        """Atualiza os indicadores; corrente depende da calibracao preenchida."""
        self.values['encoder'].set(str(data['enc']))
        for label, keys in (('accel', ('ax', 'ay', 'az')), ('gyro', ('gx', 'gy', 'gz')), ('mpu_temp', ('temp',))):
            self.values[label].set(' / '.join(f'{data[k]:.3f}' for k in keys)
                                   if data.get('mpu_ok') else 'Sem leitura')
        self.values['angle'].set(f'{data["angle"]:.2f}')
        self.values['rpm'].set(f'{data["rpm"]:.2f}')
        self.values['applied'].set(
            f'{data["pwm"]} / 255  ·  {data["pwm"] * 100 / 255:.0f}%'
        )
        self.values['adc'].set(f'ADC {data["adc"]}')
        calibration, vref = self.read_current_calibration()
        if vref is not None:
            sensor_voltage = data['adc'] * vref / 1023
            self.values['adc'].set(f'ADC {data["adc"]}  ·  {sensor_voltage:.3f} V')
        if calibration is not None:
            amps = current_amperes(data['adc'], *calibration)
            self.values['current'].set(f'{amps:.3f}')
            self.current_note.set('Calculada com os parâmetros informados')
        else:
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
                if self.connection is None:
                    break
                continue

            if self.discarding_line:
                continue

            self.receive_buffer.append(received_byte)
            if len(self.receive_buffer) > MAX_TELEMETRY_LINE_BYTES:
                self.receive_buffer.clear()
                self.discarding_line = True

    def invalid_telemetry(self, reason):
        if self.recorder is None:
            return
        try:
            self.recorder.event('linha_invalida', motivo=reason, dados_hex=self.receive_buffer.hex())
        except OSError as error:
            self.abort_recording(f'Erro de gravação: {error}', 'erro_gravacao')
            return
        if self.running:
            self.abort_recording('CSV interrompido por telemetria inválida.', 'linha_invalida')

    def abort_recording(self, message, reason):
        if self.running:
            self.stop()
        self.stop_recording(message, reason=reason)

    def decode_measurement(self):
        return decode_line(bytes(self.receive_buffer))

    def process_telemetry_line(self):
        if self.discarding_line:
            self.invalid_telemetry('linha_longa')
            return
        if self.receive_buffer.startswith(b'VIB,'):
            try:
                vibration = decode_vibration(bytes(self.receive_buffer))
                if self.vibration_recorder is not None:
                    if self.vibration_recorder.record(vibration):
                        self.abort_recording('CSV encerrado: reinício na vibração.', 'reinicio_vibracao')
            except (ValueError, UnicodeError):
                self.invalid_telemetry('vibracao_invalida')
            except OSError as error:
                self.abort_recording(f'Erro ao gravar vibração: {error}', 'erro_gravacao')
            return
        try:
            measurement = self.decode_measurement()
        except (ValueError, UnicodeError):
            self.invalid_telemetry('formato_ou_valor')
            return

        self.latest_measurement = measurement
        self.last_telemetry_at = time.monotonic()
        if self.recorder is not None:
            try:
                timing_event = self.recorder.record(measurement, self.last_sent_pwm)
            except (OSError, ValueError) as error:
                self.abort_recording(f'Erro de gravação: {error}', 'erro_gravacao')
            else:
                if timing_event == CLOCK_RESET:
                    self.abort_recording('CSV encerrado após reinício do Nano.', CLOCK_RESET)
        if self.recorder is not None:
            calibration = self.recorder.calibration
        else:
            calibration, _ = self.read_current_calibration()
        amps = math.nan
        if calibration is not None:
            amps = current_amperes(measurement['adc'], *calibration)
        self.live_samples.append(measurement, self.last_sent_pwm, amps)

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
                if self.connection is None:
                    return

                now = time.monotonic()
                telemetry_is_recent = (
                    self.last_telemetry_at > 0
                    and now - self.last_telemetry_at < TELEMETRY_TIMEOUT_SECONDS
                )
                if not telemetry_is_recent and self.recorder is not None:
                    self.abort_recording('CSV encerrado: telemetria interrompida.', 'perda_telemetria')
                self.update_motor_command(now, telemetry_is_recent)

                can_start = telemetry_is_recent and not self.running
                self.start_button.configure(
                    state='normal' if can_start else 'disabled'
                )
                if self.latest_measurement:
                    self.measurements(self.latest_measurement)

                if telemetry_is_recent:
                    if self.running:
                        self.status.set('PWM manual ativo')
                    else:
                        self.status.set(
                            'Conectado. Ajuste o PWM e pressione Iniciar.'
                        )
        except (OSError, serial.SerialException) as error:
            self.disconnect(f'Conexão perdida: {error}', reason='erro_serial')
        finally:
            self.update_connection_state()
            # Mesmo sem conexao, o Tkinter precisa continuar atendendo a tela.
            self.poll_id = self.after(POLL_INTERVAL_MS, self.poll)

    def close(self):
        self.after_cancel(self.poll_id)
        self.disconnect(reason='painel_fechado')
        if self.live_plot is not None and self.live_plot.winfo_exists():
            self.live_plot.close()
        self.destroy()


if __name__ == '__main__':
    Dashboard().mainloop()
