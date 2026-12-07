"""Comandos manuais do protocolo v2; nao depende da interface grafica."""
import time


class MotorControl:
    def __init__(self, write, clock=time.monotonic):
        self.write = write
        self.clock = clock
        self.supported = self.ready = self.running = self.arming = False
        self.pwm_max = 255
        self.ramp_ms = 5000
        self.percent = 0
        self.dirty = False
        self.next_ping = self.next_set = 0.0
        self.last_data = 0.0
        self.identifier = 0
        self.pending = {}
        self.status = 'Aguardando identificação do firmware para controlar o motor'

    def send(self, command, argument=None):
        self.identifier = self.identifier % 65535 + 1
        payload = f'{command} {self.identifier}'
        if argument is not None:
            payload += f' {argument}'
        payload = (payload + '\n').encode('ascii')
        if self.write(payload) != len(payload):
            raise OSError('Envio serial incompleto')
        self.pending[self.identifier] = (command, self.clock())

    def set_percent(self, value):
        self.percent = max(0, min(100, int(value)))
        self.dirty = True

    def start(self):
        if not self.ready or self.running or self.arming:
            return
        if self.clock() - self.last_data > .5:
            self.status = 'Aguarde telemetria recente antes de habilitar'
            return
        self.ready = False
        self.arming = True
        self.send('ARM')
        self.next_ping = self.clock() + .2
        self.status = 'Aguardando confirmação de habilitação…'

    def stop(self):
        self.running = self.arming = self.ready = False
        self.percent = 0
        self.dirty = False
        self.pending.clear()
        if self.supported:
            self.send('STOP')
            self.status = 'Parada solicitada; aguardando confirmação'

    def handle(self, message):
        kind = message['type']
        if kind == 'hello':
            self.pwm_max = message.get('pwm_max', 255)
            self.ramp_ms = message.get('ramp_ms', 5000)
            if self.supported:
                return
            self.supported = True
            self.stop()  # Conectar nunca inicia o motor.
        elif kind == 'data':
            self.last_data = self.clock()
            if message['format'] == 'legacy':
                self.status = 'Firmware antigo: atualize para v2 para usar a barra'
            elif self.running and (message['fault'] or not message['on']):
                self.stop()
                self.status = 'Motor desabilitado pelo firmware; nova habilitação necessária'
        elif kind == 'ack':
            entry = self.pending.pop(message['id'], None)
            if entry is None:
                return
            command = entry[0]
            if not message['ok']:
                if command == 'STOP':
                    self.ready = self.running = self.arming = False
                    self.status = 'Firmware recusou a parada; reconecte'
                else:
                    self.stop()
                    self.status = 'Comando recusado pelo firmware; parada solicitada'
            elif command == 'STOP':
                self.ready = True
                self.status = 'Motor parado • escolha o percentual e clique em Habilitar'
            elif command == 'ARM' and self.arming:
                self.arming = False
                self.running = True
                self.send('SET', self.percent)
                self.dirty = False
                self.next_set = self.clock() + .1
                self.status = 'Motor habilitado • aguardando referência'
            elif command == 'SET':
                self.status = 'Referência confirmada pelo firmware'

    def tick(self):
        now = self.clock()
        expired = [command for command, sent in self.pending.values() if now - sent > .8]
        if expired:
            if 'STOP' in expired:
                self.pending.clear()
                self.ready = self.running = self.arming = False
                self.status = 'Parada sem confirmação; reconecte. Timeout do Nano permanece ativo.'
            else:
                self.stop()
                self.status = 'Comando sem confirmação; parada solicitada'
            return
        if self.running or self.arming:
            if now - self.last_data > .5:
                self.stop()
                self.status = 'Telemetria interrompida; parada solicitada'
                return
            if now >= self.next_ping:
                self.next_ping = now + .2
                self.send('PING')
            if self.running and self.dirty and now >= self.next_set:
                self.next_set = now + .1
                self.send('SET', self.percent)
                self.dirty = False
