"""Leitura de telemetria do firmware C v2 e do firmware antigo da placa."""
import json
import math

DEVICE_ID = 'motor_controle'
PROTOCOL_VERSION = 2
LEGACY_HEADER = 'tempo_ms,acs_adc,acs_volts,encoder_contagem,pwm'
DATA_FIELDS = ('seq', 't', 'dt', 'enc', 'de', 'adc', 'lo', 'hi', 'n',
               'pwm', 'ref', 'on', 'fault', 'ee', 'drop', 'late')


def decode_line(line):
    text = line.decode('utf-8').strip() if isinstance(line, (bytes, bytearray)) else line.strip()
    if not text:
        return None
    if text == LEGACY_HEADER or text.startswith('g = rampa '):
        return {'type': 'info', 'format': 'legacy', 'text': text}
    if not text.startswith('{'):
        # Este e o formato realmente observado no Nano conectado.
        fields = text.split(',')
        if len(fields) != 5:
            raise ValueError('Esperava JSON v2 ou cinco campos de telemetria')
        t, adc, volts, encoder, pwm = fields
        data = dict(type='data', format='legacy', t=int(t), adc=float(adc),
                    volts=float(volts), enc=int(encoder), pwm=int(pwm))
        if not (0 <= data['t'] <= 0xffffffff and -0x80000000 <= data['enc'] <= 0x7fffffff
                and math.isfinite(data['adc']) and 0 <= data['adc'] <= 1023
                and math.isfinite(data['volts']) and 0 <= data['volts'] <= 5.5
                and 0 <= data['pwm'] <= 255):
            raise ValueError('Valores fora da faixa na telemetria antiga')
        return data
    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError('Objeto JSON esperado')
    kind = data.get('type')
    if kind == 'hello':
        if data.get('device') != DEVICE_ID or data.get('protocol') != PROTOCOL_VERSION:
            raise ValueError('Identificação ou versão de firmware não suportada')
        # Parametros sao informativos; nao rejeitar firmware por mudar a amostragem.
        for key in ('sample_ms', 'pwm_max', 'ramp_ms'):
            if type(data.get(key)) is not int or data[key] <= 0:
                raise ValueError(f'Configuração inválida: {key}')
        if 'encoder_cpr' in data and (type(data['encoder_cpr']) is not int or data['encoder_cpr'] <= 0):
            raise ValueError('Resolução do encoder inválida')
        for key in ('enc_a', 'enc_b'):
            if key in data and (type(data[key]) is not int or data[key] not in (0, 1)):
                raise ValueError('Nível lógico inválido')
        for key in ('edges_a', 'edges_b'):
            if key in data and (type(data[key]) is not int or not 0 <= data[key] <= 0xffffffff):
                raise ValueError('Contador de bordas inválido')
        if data['pwm_max'] > 255:
            raise ValueError('PWM máximo excede 8 bits')
    elif kind == 'data':
        for key in DATA_FIELDS:
            if type(data.get(key)) is not int:
                raise ValueError(f'Campo inválido: {key}')
        for key in ('seq', 't', 'ee', 'drop', 'late'):
            if not 0 <= data[key] <= 0xffffffff:
                raise ValueError(f'Contador inválido: {key}')
        if not 1 <= data['dt'] <= 0xffffffff:
            raise ValueError('Intervalo inválido')
        if not all(-0x80000000 <= data[k] <= 0x7fffffff for k in ('enc', 'de')):
            raise ValueError('Contagem inválida')
        if not 0 <= data['lo'] <= data['adc'] <= data['hi'] <= 1023:
            raise ValueError('ADC inválido')
        if not 0 <= data['n'] <= 65535 or not 0 <= data['pwm'] <= 255:
            raise ValueError('Amostras/PWM inválidos')
        if not 0 <= data['ref'] <= 100 or data['on'] not in (0, 1) or data['fault'] not in (0, 1, 2):
            raise ValueError('Estado inválido')
    elif kind == 'ack':
        if type(data.get('id')) is not int or not 0 <= data['id'] <= 65535:
            raise ValueError('ID de confirmação inválido')
        if type(data.get('ok')) is not int or data['ok'] not in (0, 1):
            raise ValueError('Confirmação inválida')
    else:
        raise ValueError('Tipo de mensagem desconhecido')
    data['format'] = 'v2'
    return data


class TelemetryStream:
    """Acumula fragmentos USB e recupera a leitura apos uma linha corrompida."""
    def __init__(self):
        self.events = []
        self.buffer = bytearray()
        self.discard = False
        self.previous = None
        self.received = self.invalid = self.missing = 0
        self.latest = None
        self.format = None
        self.raw = ''
        self.error = ''

    def feed(self, chunk):
        self.events = []
        changed = False
        for byte in chunk:
            if byte != 10:
                if not self.discard:
                    self.buffer.append(byte)
                    if len(self.buffer) > 4096:
                        self.buffer.clear()
                        self.discard = True
                        self.invalid += 1
                        self.error = 'Linha excedeu 4096 bytes; aguardando próxima linha'
                continue
            if self.discard:
                self.discard = False
                continue
            line = bytes(self.buffer)
            self.buffer.clear()
            self.raw = line.decode('utf-8', errors='replace').strip()
            try:
                data = decode_line(line)
            except (ValueError, UnicodeError) as exc:
                self.invalid += 1
                self.error = str(exc)
                continue
            if data is None:
                continue
            self.events.append(data)
            self.format = data['format']
            if data['type'] != 'data':
                continue
            previous = self.previous
            if data['format'] == 'legacy':
                data['dt'] = data['de'] = None
                if previous and previous['format'] == 'legacy':
                    dt = (data['t'] - previous['t']) & 0xffffffff
                    if 0 < dt < 0x80000000:
                        data['dt'] = dt
                        data['de'] = ((data['enc'] - previous['enc'] + 0x80000000) & 0xffffffff) - 0x80000000
            elif previous and previous['format'] == 'v2':
                gap = (data['seq'] - previous['seq'] - 1) & 0xffffffff
                if gap < 0x80000000:
                    self.missing += gap
                else:
                    self.missing = 0  # Reset/sequencia regressiva, nao uma perda gigante.
            self.latest = self.previous = data
            self.received += 1
            self.error = ''
            changed = True
        return changed
