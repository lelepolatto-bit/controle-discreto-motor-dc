"""Captura de bancada com a saída comandada em zero. Use com a serial livre."""
import argparse
from datetime import datetime
import hashlib
from pathlib import Path
import sys
import time

import serial

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'dashboard'))
from csv_recorder import CLOCK_RESET, CsvRecorder
from protocol import decode_line, decode_vibration


def capture(port, seconds):
    raw = ROOT / 'dados_brutos'
    meta = ROOT / 'metadados'
    for directory in (raw, meta):
        directory.mkdir(exist_ok=True)
    name = datetime.now().astimezone().strftime('observacao_%Y%m%d_%H%M%S_%f')
    path = raw / (name + '.csv')
    sources = [Path(__file__), ROOT / 'dashboard' / 'csv_recorder.py', ROOT / 'dashboard' / 'protocol.py']
    context = dict(modo='observacao_PWM_zero', porta=port, baud=500000, protocolo='MOTOR,4',
                   arquivos_sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sources},
                   corrente_nula_confirmada=False)
    with serial.Serial(port=None, baudrate=500000, timeout=.2, write_timeout=.2, exclusive=True) as link:
        link.dtr = False
        link.rts = False
        link.port = port
        link.open()
        recorder = CsvRecorder(path, events_path=meta / (name + '.eventos.jsonl'), metadata=context)
        reason = 'interrupcao'
        try:
            if link.write(b'STOP\n') != 5:
                raise OSError('Comando STOP incompleto')
            print(path, flush=True)
            pending = bytearray()
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline:
                data = link.read_until(b'\n', size=256)
                pending.extend(data)
                if len(pending) > 4096:
                    raise ValueError('Fluxo sem delimitador de linha')
                if not pending.endswith(b'\n'):
                    continue
                try:
                    if pending.startswith(b'VIB,'):
                        decode_vibration(bytes(pending))
                        pending.clear()
                        continue
                    sample = decode_line(bytes(pending))
                except ValueError:
                    recorder.event('linha_invalida', dados_hex=pending.hex())
                    pending.clear()
                    continue
                pending.clear()
                deadline = time.monotonic() + 1
                event = recorder.record(sample, 0)
                if event == CLOCK_RESET or sample['pwm'] != 0:
                    raise ValueError('Reinício ou PWM aplicado diferente de zero')
                if recorder.elapsed_ms >= seconds * 1000:
                    reason = 'duracao_atingida'
                    break
            else:
                raise TimeoutError('Telemetria ausente')
        except Exception as error:
            reason = str(error)
            raise
        finally:
            recorder.close(reason)
    return path


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('porta')
    parser.add_argument('--segundos', type=int, default=35)
    args = parser.parse_args()
    if args.segundos <= 0:
        parser.error('A duração deve ser positiva.')
    capture(args.porta, args.segundos)
