"""Diagnostico do encoder via serial, mantendo o PWM em zero.

Feche o painel antes de executar. Gire o eixo manualmente e observe as bordas.
Exemplo: python diagnose_encoder.py --port /dev/ttyUSB0 --seconds 15
"""
import argparse
import time

import serial

from protocol import decode_line


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', default='/dev/ttyUSB0')
    parser.add_argument('--seconds', type=float, default=15)
    arguments = parser.parse_args()
    if not 0 < arguments.seconds <= 300:
        parser.error('--seconds deve estar entre 0 e 300')

    latest_measurement = None
    options = dict(baudrate=500000, timeout=0.1, write_timeout=0.2)
    print('PWM mantido em zero. Abertura da porta pode reiniciar o Nano.')
    print('A/B: niveis; bordas: interrupcoes por canal; invalidas: mudancas simultaneas.')
    with serial.Serial(arguments.port, **options) as connection:
        try:
            deadline = time.monotonic() + arguments.seconds
            next_request_at = 0
            while time.monotonic() < deadline:
                now = time.monotonic()
                if now >= next_request_at:
                    connection.write(b'STOP\nDIAG\n')
                    next_request_at = now + 0.5

                raw_line = connection.readline()
                if raw_line.startswith(b'ENCODER,'):
                    try:
                        fields = raw_line.decode('ascii').strip().split(',')
                        if len(fields) != 8:
                            continue
                        a, b, edges_a, edges_b, invalid, pull_a, pull_b = map(int, fields[1:])
                    except (ValueError, UnicodeError):
                        continue
                    print(
                        f'A={a} B={b} | bordas A={edges_a} B={edges_b} | '
                        f'invalidas={invalid} | pull-ups A={pull_a} B={pull_b}',
                        flush=True,
                    )
                    if latest_measurement:
                        print(
                            f'  contagem={latest_measurement["enc"]} '
                            f'RPM={latest_measurement["rpm"]:.2f} '
                            f'PWM={latest_measurement["pwm"]}',
                            flush=True,
                        )
                else:
                    try:
                        latest_measurement = decode_line(raw_line)
                    except (ValueError, UnicodeError):
                        continue
        finally:
            connection.write(b'DISCONNECT\n')
            connection.flush()
    if latest_measurement is None:
        raise SystemExit('Nenhuma telemetria valida. Confira porta, firmware e baud rate.')


if __name__ == '__main__':
    main()
