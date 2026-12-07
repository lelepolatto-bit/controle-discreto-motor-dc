"""Telemetria e controle manual do Nano, sem CSV ou PID."""
import os
import time
import traceback
import tkinter as tk
from tkinter import ttk

import serial
from serial.tools import list_ports
from protocol import TelemetryStream
from motor_control import MotorControl

USB_SERIAL_IDS = {(0x1A86, 0x7523), (0x1A86, 0x5523), (0x0403, 0x6001)}
FAULTS = {0: 'nenhuma', 1: 'timeout serial', 2: 'erro de recepção serial'}


class Dashboard(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('Telemetria — Arduino Nano')
        self.geometry('760x780')
        self.minsize(740, 760)
        self.connection = None
        self.stream = TelemetryStream()
        self.motor = MotorControl(self.write_serial)
        self.control_failed = False
        self.encoder_cpr = 1440
        self.opened_at = self.last_data_at = self.next_scan = 0.0
        self.retry_after = {}
        self.auto_connect = tk.BooleanVar(value=True)
        self.status = tk.StringVar(value='Procurando Arduino Nano…')
        self.diagnostic = tk.StringVar(value='115200 baud • controle manual')
        self.rotation_percent = tk.IntVar(value=0)
        self.rotation_label = tk.StringVar(value='0% → alvo PWM 0/255')
        self.control_status = tk.StringVar(value=self.motor.status)
        self.raw = tk.StringVar(value='—')
        self.values = {key: tk.StringVar(value='—') for key in
                       ('format', 'time', 'encoder', 'encoder_pins', 'speed', 'adc', 'voltage', 'pwm', 'state', 'quality')}
        self.build_ui()
        self.refresh_ports()
        self.protocol('WM_DELETE_WINDOW', self.close)
        self.poll_id = self.after(20, self.poll)

    def report_callback_exception(self, exc_type, exc, tb):
        traceback.print_exception(exc_type, exc, tb)
        self.status.set(f'Erro na interface: {exc_type.__name__}: {exc}')

    def build_ui(self):
        frame = ttk.Frame(self, padding=16)
        frame.pack(fill='both', expand=True)
        frame.columnconfigure(0, weight=1)
        self.port = ttk.Combobox(frame, state='normal', width=32)
        self.port.grid(row=0, column=0, sticky='ew')
        ttk.Button(frame, text='Atualizar portas', command=self.refresh_ports).grid(row=0, column=1, padx=8)
        self.connect_button = ttk.Button(frame, text='Conectar', command=self.toggle_connection)
        self.connect_button.grid(row=0, column=2)
        ttk.Checkbutton(frame, text='Conexão automática', variable=self.auto_connect).grid(row=1, column=0, sticky='w', pady=8)
        ttk.Label(frame, text='115200 baud • 8N1').grid(row=1, column=1, columnspan=2)
        controls = ttk.LabelFrame(frame, text='Controle manual • PWM de 0 a 255 • rampa 5 s', padding=8)
        controls.grid(row=2, column=0, columnspan=3, sticky='ew', pady=(0, 8))
        controls.columnconfigure(0, weight=1)
        ttk.Label(controls, textvariable=self.rotation_label).grid(row=0, column=0, sticky='w')
        self.rotation_slider = tk.Scale(controls, from_=0, to=100, resolution=1,
            orient='horizontal', variable=self.rotation_percent, command=self.change_rotation,
            showvalue=False, tickinterval=25, highlightthickness=0, state='disabled')
        self.rotation_slider.grid(row=1, column=0, sticky='ew')
        self.start_button = ttk.Button(controls, text='Habilitar', command=self.start_motor, state='disabled')
        self.start_button.grid(row=0, column=1, padx=8)
        self.stop_button = tk.Button(controls, text='PARAR', bg='#a92222', fg='white', command=self.stop_motor, state='disabled')
        self.stop_button.grid(row=1, column=1, padx=8)
        ttk.Label(controls, textvariable=self.control_status, wraplength=680).grid(row=2, column=0, columnspan=2, sticky='w')
        box = ttk.LabelFrame(frame, text='Dados recebidos do Nano', padding=12)
        box.grid(row=3, column=0, columnspan=3, sticky='ew')
        labels = dict(format='Formato', time='Tempo / intervalo', encoder='Encoder', encoder_pins='Entradas D2 / D3', speed='Velocidade',
                      adc='Sensor de corrente (ADC)', voltage='Tensão do sensor', pwm='PWM aplicado',
                      state='Estado do motor', quality='Recepção')
        for row, (key, label) in enumerate(labels.items()):
            ttk.Label(box, text=label, width=27).grid(row=row, column=0, sticky='w', pady=5)
            ttk.Label(box, textvariable=self.values[key], wraplength=450).grid(row=row, column=1, sticky='w')
        ttk.Label(frame, textvariable=self.status, wraplength=700).grid(row=4, column=0, columnspan=3, sticky='w', pady=(12, 4))
        ttk.Label(frame, textvariable=self.diagnostic, wraplength=700).grid(row=5, column=0, columnspan=3, sticky='w')
        ttk.Label(frame, text='Última linha serial:').grid(row=6, column=0, sticky='w', pady=(10, 0))
        ttk.Label(frame, textvariable=self.raw, wraplength=700).grid(row=7, column=0, columnspan=3, sticky='w')

    def write_serial(self, payload):
        if self.connection is None:
            raise OSError('Porta desconectada')
        return self.connection.write(payload)

    def change_rotation(self, value):
        percent = round(float(value))
        self.rotation_label.set(f'{percent}% → alvo PWM {(percent * self.motor.pwm_max + 50) // 100}/255')
        self.motor.set_percent(percent)

    def start_motor(self):
        try:
            self.motor.set_percent(self.rotation_percent.get())
            self.motor.start()
        except (OSError, serial.SerialException) as exc:
            self.control_failure(exc)
        self.update_controls()

    def stop_motor(self):
        try:
            self.motor.stop()
        except (OSError, serial.SerialException) as exc:
            self.control_failure(exc)
        self.rotation_percent.set(0)
        self.rotation_label.set('0% → alvo PWM 0/255')
        self.update_controls()

    def control_failure(self, exc):
        # O Nano corta PWM por timeout sem heartbeat; a recepcao permanece aberta.
        self.control_failed = True
        self.motor.ready = self.motor.running = self.motor.arming = False
        self.motor.pending.clear()
        self.motor.status = f'Falha no envio: {exc}. Controle desabilitado; reconecte para retomar.'
        self.update_controls()

    def update_controls(self):
        self.control_status.set(self.motor.status)
        percent = self.rotation_percent.get()
        self.rotation_label.set(f'{percent}% → alvo PWM {(percent * self.motor.pwm_max + 50) // 100}/255')
        self.rotation_slider.configure(state='normal' if not self.control_failed and (self.motor.ready or self.motor.running) else 'disabled')
        self.start_button.configure(state='normal' if not self.control_failed and self.motor.ready else 'disabled')
        self.stop_button.configure(state='normal' if self.motor.supported and self.connection else 'disabled')
        if not self.motor.running and not self.motor.arming and not self.motor.ready:
            self.rotation_percent.set(0)
            self.rotation_label.set('0% → alvo PWM 0/255')

    def refresh_ports(self):
        devices = list(list_ports.comports())
        # USB primeiro; portas internas sem identificacao ficam disponiveis manualmente.
        devices.sort(key=lambda p: (p.vid is None, p.device))
        self.port['values'] = [p.device for p in devices]
        if not self.port.get() and devices:
            self.port.set(devices[0].device)
        return devices

    def discover(self, now):
        if self.connection is not None or not self.auto_connect.get():
            return
        for port in self.refresh_ports():
            candidate = (port.vid, port.pid) in USB_SERIAL_IDS or 'arduino' in (port.description or '').lower()
            if candidate and now >= self.retry_after.get(port.device, 0):
                self.open_port(port.device)
                return

    def open_port(self, port):
        if self.connection is not None:
            self.disconnect()
        self.retry_after[port] = time.monotonic() + 5
        try:
            options = dict(baudrate=115200, timeout=0, write_timeout=.1)
            if os.name == 'posix':
                options['exclusive'] = True
            self.connection = serial.Serial(port, **options)
        except (serial.SerialException, OSError) as exc:
            self.status.set(f'Não foi possível abrir {port}: {exc}')
            self.diagnostic.set('Feche outros monitores seriais e confira a permissão da porta.')
            return
        self.port.set(port)
        self.motor = MotorControl(self.write_serial)
        self.control_failed = False
        self.encoder_cpr = 1440
        self.update_controls()
        self.stream = TelemetryStream()
        self.opened_at = time.monotonic()
        self.last_data_at = 0
        self.connect_button.configure(text='Desconectar')
        self.status.set(f'Porta {port} aberta; aguardando telemetria…')
        self.diagnostic.set('O Nano pode reiniciar ao abrir a porta. Aguardando até 8 s pelo bootloader.')

    def disconnect(self):
        if self.connection is not None and self.motor.supported:
            try:
                self.motor.stop()
            except (OSError, serial.SerialException):
                pass
        if self.connection is not None:
            try:
                self.connection.close()
            except (OSError, serial.SerialException):
                pass
        self.connection = None
        self.motor = MotorControl(self.write_serial)
        self.control_failed = False
        self.encoder_cpr = 1440
        self.update_controls()
        self.connect_button.configure(text='Conectar')
        for value in self.values.values():
            value.set('—')
        self.raw.set('—')

    def toggle_connection(self):
        if self.connection is not None:
            self.auto_connect.set(False)
            self.disconnect()
            self.status.set('Desconectado')
            self.diagnostic.set('Conexão automática pausada.')
        elif self.port.get().strip():
            self.open_port(self.port.get().strip())
        else:
            self.status.set('Selecione ou digite a porta serial.')

    def show_encoder_diagnostic(self, message):
        if message.get('type') != 'hello':
            return
        if 'encoder_cpr' in message:
            self.encoder_cpr = message['encoder_cpr']
        if all(key in message for key in ('enc_a', 'enc_b', 'edges_a', 'edges_b')):
            self.values['encoder_pins'].set(
                f'A={message["enc_a"]} • B={message["enc_b"]} • '
                f'bordas A={message["edges_a"]}, B={message["edges_b"]} desde boot'
            )

    def show_measurements(self):
        data = self.stream.latest
        if data is None:
            return
        legacy = data['format'] == 'legacy'
        self.values['format'].set('Firmware antigo • 5 campos separados por vírgula' if legacy else 'Firmware C • JSON v2')
        dt = data['dt']
        self.values['time'].set(f'{data["t"]} ms • intervalo {dt if dt is not None else "—"} ms')
        delta = data['de']
        self.values['encoder'].set(f'{data["enc"]} contagens • Δ {delta if delta is not None else "—"}')
        if dt and delta is not None:
            counts_s = delta * 1000 / dt
            rpm = 'RPM: resolução do firmware antigo não confirmada' if legacy else f'{counts_s * 60 / self.encoder_cpr:.2f} RPM ({self.encoder_cpr} cont./volta)'
            self.values['speed'].set(f'{counts_s:.1f} contagens/s • {rpm}')
        else:
            self.values['speed'].set('Aguardando segunda amostra')
        adc = f'{data["adc"]:g}'
        if not legacy:
            adc += f' • mín {data["lo"]} • máx {data["hi"]} • n={data["n"]}'
        self.values['adc'].set(adc)
        if legacy:
            volts = f'{data["volts"]:.3f} V (informado pelo firmware)'
        else:
            volts = f'{data["adc"] * 5 / 1023:.3f} V (AVcc nominal: 5 V)' if data['n'] else 'Sem amostras ADC'
        self.values['voltage'].set(volts)
        self.values['pwm'].set(f'{data["pwm"]}/255 • {data["pwm"] * 100 / 255:.1f}%')
        self.values['state'].set('Não informado pelo firmware antigo' if legacy else
                                f'{"habilitado" if data["on"] else "desabilitado"} • falha: {FAULTS[data["fault"]]}')
        quality = f'{self.stream.received} amostras • {self.stream.invalid} linhas inválidas'
        if not legacy:
            quality += f' • perdas {self.stream.missing} • TX {data["drop"]} • encoder {data["ee"]}'
        self.values['quality'].set(quality)

    def poll(self):
        try:
            self.poll_once()
        finally:
            # Mesmo um erro de callback nao interrompe definitivamente a leitura.
            self.poll_id = self.after(20, self.poll)

    def poll_once(self):
        now = time.monotonic()
        if self.connection is not None:
            try:
                # Leitura nao bloqueante; preserva linhas divididas entre pacotes USB.
                chunk = self.connection.read(8192)
                if chunk:
                    changed = self.stream.feed(chunk)
                    for message in self.stream.events:
                        self.show_encoder_diagnostic(message)
                    if not self.control_failed:
                        try:
                            for message in self.stream.events:
                                self.motor.handle(message)
                        except (OSError, serial.SerialException) as exc:
                            self.control_failure(exc)
                    self.raw.set(self.stream.raw[:400] or '—')
                    if changed:
                        self.last_data_at = now
                        self.show_measurements()
                if self.last_data_at and now - self.last_data_at < 2:
                    self.status.set(f'Recebendo telemetria em {self.port.get()}')
                    self.diagnostic.set(self.stream.error or 'Telemetria ativa • controle manual no firmware v2 • sem CSV')
                elif now - self.opened_at > 8:
                    self.status.set('Porta aberta, mas sem telemetria recente.')
                    self.diagnostic.set(self.stream.error or 'Confira o firmware gravado, a porta e o baud rate. A leitura continua ativa.')
                if not self.control_failed:
                    try:
                        self.motor.tick()
                    except (OSError, serial.SerialException) as exc:
                        self.control_failure(exc)
                self.update_controls()
                # Telemetria continua aberta; timeout desabilita somente o motor.
            except (serial.SerialException, OSError) as exc:
                self.disconnect()
                self.status.set(f'Conexão perdida: {exc}')
                self.diagnostic.set('Aguardando reconexão USB.' if self.auto_connect.get() else 'Conecte novamente.')
        if now >= self.next_scan:
            self.next_scan = now + 1
            self.discover(now)

    def close(self):
        self.after_cancel(self.poll_id)
        self.disconnect()
        self.destroy()


if __name__ == '__main__':
    Dashboard().mainloop()
