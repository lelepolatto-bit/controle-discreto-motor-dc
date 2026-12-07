"""Painel do motor: conexao serial, comandos e encaminhamento das amostras.

Leia nesta ordem:
1. __init__: prepara as variaveis e monta a tela de dashboard_ui.py.
2. toggle_connection, start e stop: respondem aos botoes.
3. poll: a cada 20 ms, recebe dados e atualiza o painel.
4. process_telemetry_line: entrega cada amostra ao CSV e ao grafico.

Tudo roda no loop do Tkinter, sem threads nem asyncio.
"""
import math
import time
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox

import serial
from serial.tools import list_ports
from protocol import decode_line, current_amperes, decode_firmware_status
from csv_recorder import CsvRecorder
from live_plot import LiveSamples, LivePlot
from dashboard_ui import build_interface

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

        # Estado da conexao e do comando enviado ao Arduino.
        self.connection = None
        self.firmware_info = None
        self.running = False
        self.last_sent_pwm = 0
        self.last_telemetry_at = 0
        self.last_command_at = 0
        self.receive_buffer = bytearray()
        self.discarding_line = False
        self.latest_measurement = None

        # Recursos opcionais: gravacao CSV e grafico ao vivo.
        self.recorder = None
        self.live_samples = LiveSamples()
        self.live_plot = None

        # StringVar e IntVar ligam os valores aos campos da tela.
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
        """Monta a tela; os botoes chamam os metodos desta classe."""
        build_interface(self)

    def resize_status_text(self, event):
        self.status_label.configure(wraplength=max(200, event.width - 32))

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
        except ValueError:
            return None, vref

        return (vref, zero, sensitivity), vref

    def has_recent_telemetry(self):
        """Confere se chegou uma amostra valida no ultimo segundo."""
        if self.last_telemetry_at == 0:
            return False
        elapsed = time.monotonic() - self.last_telemetry_at
        return elapsed < TELEMETRY_TIMEOUT_SECONDS

    def toggle_recording(self):
        if self.recorder is not None:
            self.stop_recording()
            return
        if (not self.connection or self.latest_measurement is None
                or not self.has_recent_telemetry()):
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
        if self.firmware_info:
            sample_ms = self.firmware_info['sample_ms']
        else:
            sample_ms = self.latest_measurement['dt']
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
        elif not self.has_recent_telemetry():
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
        """Libera o envio de PWM depois de conferir a comunicacao e a placa."""
        if not self.connection or not self.has_recent_telemetry():
            return
        if self.firmware_info is None:
            return
        if self.firmware_info['current_trip']:
            return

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
        self.status.set('Motor parado; PWM desejado zerado.')

    def disconnect(self, message='Desconectado'):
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
        calibration, vref = self.read_current_calibration()
        if vref is not None:
            sensor_voltage = data['adc'] * vref / 1023
            self.values['adc'].set(f'ADC {data["adc"]}  ·  {sensor_voltage:.3f} V')

        if calibration is None:
            self.values['current'].set('—')
            self.current_note.set('Preencha zero e sensibilidade válidos')
            return

        amps = current_amperes(data['adc'], *calibration)
        self.values['current'].set(f'{amps:.3f}')
        self.current_note.set('Calculada com a calibração informada')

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
        self.save_measurement(measurement)

    def save_measurement(self, measurement):
        """A mesma amostra alimenta o CSV e o grafico ao vivo."""
        if self.recorder is not None:
            try:
                self.recorder.record(measurement, self.last_sent_pwm)
            except (OSError, ValueError) as error:
                self.stop_recording(f'Gravação interrompida: {error}')
        if self.recorder is not None:
            calibration = self.recorder.calibration
        else:
            calibration, _ = self.read_current_calibration()
        amps = math.nan  # Sem calibracao, o grafico deixa uma lacuna em corrente.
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

    def update_controls(self, telemetry_is_recent):
        """Atualiza o botao Iniciar e a mensagem de acordo com o estado atual."""
        can_start = telemetry_is_recent and not self.running
        if self.firmware_info is None:
            can_start = False
        elif self.firmware_info['current_trip']:
            can_start = False

        if can_start:
            self.start_button.configure(state='normal')
        else:
            self.start_button.configure(state='disabled')

        if not telemetry_is_recent:
            return
        if self.firmware_info is None:
            self.status.set('Telemetria recebida; aguardando limites do firmware atualizado.')
        elif self.firmware_info['current_trip']:
            self.status.set('Corte por corrente do firmware. Desconecte e reconecte para reiniciar a placa.')
        elif self.running:
            self.status.set('PWM manual ativo')
        else:
            self.status.set('Conectado. Ajuste o PWM e pressione Iniciar.')

    def poll(self):
        """Ciclo principal: receber -> verificar -> comandar -> mostrar."""
        try:
            if self.connection:
                self.receive_telemetry()

                telemetry_is_recent = self.has_recent_telemetry()
                if not telemetry_is_recent and self.recorder is not None:
                    self.stop_recording('CSV encerrado: telemetria interrompida.')
                self.update_motor_command(time.monotonic(), telemetry_is_recent)

                self.update_controls(telemetry_is_recent)
                if self.latest_measurement:
                    self.measurements(self.latest_measurement)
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
