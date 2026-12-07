"""Ensaios limitados com o firmware nano_pesquisa (100 Hz).

Somente na bancada de 12 V descrita no relatorio. Limites por software usam
ACS712-20A nominal; nao substituem protecao eletrica independente.
"""
import argparse
import hashlib
import json
import math
import statistics
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

import serial

from csv_recorder import CsvRecorder
from protocol import decode_line, current_amperes, decode_firmware_status


MAX_PWM = 110
CURRENT_LIMIT_A = 1.25
MOTOR_SPEED_LIMIT_RPM = 1500


def validate_research_firmware(info):
    if (info is None or info['research'] != 1 or info['pwm_max'] != MAX_PWM
            or info['sample_ms'] != 10 or info['timeout_ms'] != 300):
        raise RuntimeError('Pesquisa exige nano_pesquisa com os limites ativos; a placa esta em outro modo.')


def parse_sequence(text):
    stages = []
    for item in text.split(','):
        pwm_text, duration_text = item.split(':')
        pwm, duration = int(pwm_text), float(duration_text)
        if not 0 <= pwm <= MAX_PWM or not math.isfinite(duration) or not .1 <= duration <= 5:
            raise ValueError('Cada estagio exige PWM 0..110 e duracao 0,1..5 segundos.')
        stages.append((pwm, duration))
    if not stages or stages[0][0] != 0 or stages[-1][0] != 0 or sum(d for _, d in stages) > 45:
        raise ValueError('Inicie/termine em zero; duracao total maxima de 45 s.')
    return stages


def check_sample(sample, zero_voltage):
    amps = current_amperes(sample['adc'], 5.0, zero_voltage, .100)
    if abs(amps) > CURRENT_LIMIT_A:
        raise RuntimeError(f'Corte: corrente nominal {amps:.3f} A acima de {CURRENT_LIMIT_A} A.')
    if abs(sample['rpm'] * 6) > MOTOR_SPEED_LIMIT_RPM:
        raise RuntimeError('Corte: limite de velocidade do ensaio excedido.')
    if sample['dt'] > 30:
        raise RuntimeError('Corte: intervalo de telemetria acima de 30 ms.')
    return amps


def run(port, prefix, stages, motion_timeout=.7, firmware_env="nano_pesquisa"):
    if firmware_env not in ("nano_pesquisa", "nano_pesquisa_oposto"):
        raise ValueError("Ambiente de pesquisa desconhecido.")
    if not math.isfinite(motion_timeout) or not .1 <= motion_timeout <= 6:
        raise ValueError("Prazo sem movimento deve estar entre 0,1 e 6 s.")
    prefix = Path(prefix)
    paths = {name: prefix.with_suffix(extension)
             for name, extension in (('csv', '.csv'), ('metadata', '.json'), ('log', '.log'))}
    if any(path.exists() for path in paths.values()):
        raise ValueError('O ensaio ja existe; use outro prefixo.')
    prefix.parent.mkdir(parents=True, exist_ok=True)
    root = Path(__file__).resolve().parents[1]
    revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root, text=True).strip()
    firmware = root/'firmware/.pio/build'/firmware_env/'firmware.hex'
    metadata = {
        'inicio_utc': datetime.now(timezone.utc).isoformat(),
        'git_commit': revision, 'firmware_sha256': hashlib.sha256(firmware.read_bytes()).hexdigest(),
        'firmware_env': firmware_env, 'porta': port, 'baud': 115200,
        'fonte_motor_v_informada': 12, 'fonte_limite_corrente_a': None,
        'encoder_posicao': 'saida', 'encoder_cpr': 1440, 'reducao': 6,
        'carga': 'disco PLA; massa/raio nao medidos',
        'resistencia_armadura_ohm': None,
        'vref_nominal_v': 5.0, 'sensibilidade_nominal_v_a': .100,
        'calibracao_verificada_com_referencia': False,
        'max_pwm': MAX_PWM, 'corte_corrente_nominal_a': CURRENT_LIMIT_A,
        'corte_rpm_motor': MOTOR_SPEED_LIMIT_RPM, 'prazo_sem_movimento_s': motion_timeout,
        'sequencia': stages, 'eventos': [], 'status': 'iniciado',
    }
    recorder = None
    readings = []
    log = paths['log'].open('x', encoding='utf-8')
    experiment_start = None
    last_sample = None
    firmware_info = None
    target = 0
    last_send = 0
    last_movement = None
    last_count = None
    nonzero_since = None
    last_target_change = None

    def note(message):
        text = f'{datetime.now(timezone.utc).isoformat()} {message}'
        log.write(text+'\n')
        log.flush()
        print(message, flush=True)

    try:
        with serial.Serial(port, 115200, timeout=.03, write_timeout=.1, exclusive=True) as connection:
            def send(command, event=False):
                nonlocal last_send
                payload = (command+'\n').encode()
                if connection.write(payload) != len(payload):
                    raise RuntimeError('Envio incompleto.')
                last_send = time.monotonic()
                if event:
                    metadata['eventos'].append({
                        'comando': command,
                        'pc_s': last_send - experiment_start if experiment_start else None,
                        'ultimo_t_arduino_ms': last_sample['t'] if last_sample else None,
                    })
                    note(command)

            def receive(deadline, scheduled_pwm):
                nonlocal last_sample, firmware_info
                while time.monotonic() < deadline:
                    if time.monotonic() - last_send >= .05:
                        send('STOP' if scheduled_pwm == 0 else f'PWM,{scheduled_pwm}')
                    raw_line = connection.readline()
                    if raw_line.startswith(b'STATUS,'):
                        try:
                            firmware_info = decode_firmware_status(raw_line)
                        except (ValueError, UnicodeError):
                            continue
                        continue
                    try:
                        sample = decode_line(raw_line)
                    except (ValueError, UnicodeError):
                        continue
                    last_sample = sample
                    return sample
                raise RuntimeError('Corte: telemetria ausente.')

            try:
                note('Porta aberta; aguardando boot com STOP.')
                send('STOP', event=True)
                boot_deadline = time.monotonic() + 8
                idle = []
                first_idle = None
                while True:
                    sample = receive(boot_deadline, 0)
                    if sample['dt'] != 10 or sample['cpr'] != 1440 or sample['pwm'] != 0:
                        raise RuntimeError('Firmware/estado inesperado: exige nano_pesquisa, 10 ms e PWM zero.')
                    now = time.monotonic()
                    if first_idle is None:
                        first_idle = now
                    if now-first_idle > 1:
                        idle.append(sample)
                    if now-first_idle >= 3:
                        break
                validate_research_firmware(firmware_info)
                metadata['firmware_info_recebida'] = firmware_info
                if any(row['rpm'] != 0 for row in idle):
                    raise RuntimeError('Movimento durante a calibracao do zero.')
                zero_adc = statistics.mean(row['adc'] for row in idle)
                sigma_adc = statistics.stdev(row['adc'] for row in idle)
                if not 504 <= zero_adc <= 520 or sigma_adc > 2:
                    raise RuntimeError('Zero do sensor fora da faixa/instavel.')
                zero_voltage = zero_adc*5/1023
                metadata.update(zero_adc=zero_adc, zero_tensao_v=zero_voltage,
                                zero_adc_desvio_padrao=sigma_adc, zero_amostras=len(idle))
                note(f'Zero ADC={zero_adc:.4f}; sigma={sigma_adc:.4f}; Vref/sensibilidade nominais.')
                recorder = CsvRecorder(paths['csv'], (5, zero_voltage, .1), 5, interval_ms=1)
                experiment_start = time.monotonic()
                for index, (target, duration) in enumerate(stages):
                    now = time.monotonic()
                    last_target_change = now
                    if target > 0 and nonzero_since is None:
                        nonzero_since = now
                        last_movement = now
                    elif target == 0:
                        nonzero_since = None
                    send('STOP' if target == 0 else f'PWM,{target}', event=True)
                    stage_end = now + duration
                    while time.monotonic() < stage_end:
                        sample = receive(time.monotonic()+.1, target)
                        readings.append(sample)
                        recorder.record(sample, target)
                        check_sample(sample, zero_voltage)
                        now = time.monotonic()
                        if last_count is None or sample['enc'] != last_count:
                            last_movement = now
                        last_count = sample['enc']
                        if target > 0 and now-last_target_change > .12 and sample['pwm'] != target:
                            raise RuntimeError('Corte: PWM informado difere do alvo; possivel trava do firmware.')
                        if target >= 32 and nonzero_since and now-max(last_movement, last_target_change) > motion_timeout:
                            raise RuntimeError(f'Corte: sem movimento detectado por {motion_timeout:g} s.')
                    note(f'Estagio {index}: PWM {target}, {duration:.2f} s concluido; RPM saida={sample["rpm"]:.2f}.')
                metadata['status'] = 'concluido'
            finally:
                send('DISCONNECT', event=True)
                connection.flush()
                note('Saida desabilitada; porta liberada.')
    except BaseException as error:
        metadata['status'] = 'interrompido'
        metadata['erro'] = str(error)
        note(str(error))
        raise
    finally:
        if recorder:
            recorder.close()
        metadata['fim_utc'] = datetime.now(timezone.utc).isoformat()
        metadata['amostras'] = len(readings)
        if readings:
            metadata['dt_ms_min_max'] = [min(s['dt'] for s in readings), max(s['dt'] for s in readings)]
            metadata['corrente_nominal_a_min_max'] = [
                min(current_amperes(s['adc'], 5, metadata['zero_tensao_v'], .1) for s in readings),
                max(current_amperes(s['adc'], 5, metadata['zero_tensao_v'], .1) for s in readings)]
        if paths['csv'].exists():
            metadata['csv_sha256'] = hashlib.sha256(paths['csv'].read_bytes()).hexdigest()
        paths['metadata'].write_text(json.dumps(metadata, indent=2, ensure_ascii=False)+'\n')
        log.close()
    return paths


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', default='/dev/ttyUSB0')
    parser.add_argument('--prefixo', type=Path, required=True)
    parser.add_argument('--sequencia', required=True, help='PWM:segundos separados por virgulas; iniciar/terminar em zero')
    parser.add_argument('--prazo-sem-movimento', type=float, default=.7,
                        help='Prazo limitado a 6 s para investigar a zona de partida com rampa')
    parser.add_argument("--firmware-env", choices=("nano_pesquisa", "nano_pesquisa_oposto"), default="nano_pesquisa")
    args = parser.parse_args()
    try:
        paths = run(args.port, args.prefixo, parse_sequence(args.sequencia), args.prazo_sem_movimento, args.firmware_env)
        print('Arquivos:', paths)
    except (ValueError, RuntimeError, OSError, serial.SerialException) as error:
        parser.exit(1, f'Ensaio interrompido: {error}\n')


if __name__ == '__main__':
    main()
