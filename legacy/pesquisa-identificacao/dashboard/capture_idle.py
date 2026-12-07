"""Captura de pesquisa em repouso: envia apenas STOP e DISCONNECT, nunca PWM.

Registra CSV a 100 ms e uma copia a 50 ms, com metadados e zero estimado em repouso.
Vref e sensibilidade sao nominais por padrao; o script nao substitui calibracao
com instrumentos de referencia. Feche o painel antes de usar.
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
from protocol import decode_line


def capture(port, prefix, duration, vref, sensitivity):
    prefix = Path(prefix)
    paths = {
        'csv_100ms': prefix.with_suffix('.csv'),
        'csv_50ms': prefix.with_name(prefix.name + '_bruto').with_suffix('.csv'),
        'metadata': prefix.with_suffix('.json'),
    }
    if any(path.exists() for path in paths.values()):
        raise ValueError('Destino ja existe; escolha outro prefixo para preservar o ensaio.')
    prefix.parent.mkdir(parents=True, exist_ok=True)
    started_at = datetime.now(timezone.utc).isoformat()
    try:
        revision = subprocess.check_output(
            ['git', 'rev-parse', 'HEAD'], cwd=Path(__file__).resolve().parents[1], text=True
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        revision = None
    metadata = {
        'tipo': 'repouso_sem_excitacao', 'inicio_utc': started_at, 'git_commit': revision,
        'porta': port, 'baud': 115200, 'comandos_permitidos': ['STOP', 'DISCONNECT'],
        'tensao_fonte_motor_v_informada': 12, 'reducao_informada': 6,
        'encoder_posicao_informada': 'saida_do_redutor',
        'carga_informada': 'disco de PLA; massa e raio nao medidos',
        'resistencia_armadura_ohm': None, 'limite_corrente_fonte_a': None,
        'vref_v': vref, 'vref_verificada_por_instrumento': False,
        'sensibilidade_v_por_a': sensitivity, 'sensibilidade_calibrada_por_referencia': False,
        'zero_metodo': 'media ADC com PWM zero e RPM zero; nao verificacao independente de corrente',
        'status': 'iniciado',
    }
    samples = []
    calibration_samples = []
    recorders = []
    next_stop_at = 0
    warmup_started = None
    try:
        with serial.Serial(port, 115200, timeout=.1, write_timeout=.2, exclusive=True) as connection:
            def receive_sample(deadline):
                nonlocal next_stop_at
                while time.monotonic() < deadline:
                    now = time.monotonic()
                    if now >= next_stop_at:
                        connection.write(b'STOP\n')
                        next_stop_at = now + .2
                    try:
                        sample = decode_line(connection.readline())
                    except (ValueError, UnicodeError):
                        continue
                    if sample['pwm'] != 0:
                        raise RuntimeError('Firmware informou PWM diferente de zero; ensaio interrompido.')
                    return sample
                raise RuntimeError('Sem telemetria recente; ensaio interrompido.')

            try:
                # Abertura reinicia o Nano. Aguardar boot e duas janelas de repouso.
                warmup_deadline = time.monotonic() + 8
                while True:
                    sample = receive_sample(warmup_deadline)
                    now = time.monotonic()
                    if warmup_started is None:
                        warmup_started = now
                    if now - warmup_started >= 1:
                        calibration_samples.append(sample)
                    if now - warmup_started >= 3:
                        break
                if any(sample['rpm'] != 0 for sample in calibration_samples):
                    raise RuntimeError('Eixo em movimento no periodo de zero; nao calibrar como repouso.')
                adc = [sample['adc'] for sample in calibration_samples]
                adc_zero = statistics.mean(adc)
                zero_voltage = adc_zero * vref / 1023
                metadata.update({
                    'encoder_cpr': sample['cpr'], 'zero_adc_media': adc_zero,
                    'zero_tensao_v': zero_voltage,
                    'zero_adc_desvio_padrao': statistics.stdev(adc),
                    'zero_amostras': len(adc),
                })
                calibration = (vref, zero_voltage, sensitivity)
                recorders.append(CsvRecorder(paths['csv_100ms'], calibration, vref, interval_ms=100))
                recorders.append(CsvRecorder(paths['csv_50ms'], calibration, vref, interval_ms=50))
                deadline = time.monotonic() + duration
                while time.monotonic() < deadline:
                    sample = receive_sample(time.monotonic() + 1)
                    samples.append(sample)
                    for recorder in recorders:
                        recorder.record(sample, 0)
                metadata['status'] = 'concluido'
            finally:
                connection.write(b'DISCONNECT\n')
                connection.flush()
    except BaseException as error:
        metadata['status'] = 'interrompido'
        metadata['erro'] = str(error)
        raise
    finally:
        for recorder in recorders:
            recorder.close()
        metadata['fim_utc'] = datetime.now(timezone.utc).isoformat()
        metadata['amostras_telemetria'] = len(samples)
        metadata['linhas_csv_100ms'] = recorders[0].rows_written if recorders else 0
        metadata['linhas_csv_50ms'] = recorders[1].rows_written if len(recorders) > 1 else 0
        metadata['arquivos'] = {
            name: {'caminho': str(path), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}
            for name, path in paths.items() if name != 'metadata' and path.exists()
        }
        paths['metadata'].write_text(json.dumps(metadata, ensure_ascii=False, indent=2)+'\n')
    return paths


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', default='/dev/ttyUSB0')
    parser.add_argument('--prefixo', type=Path, required=True)
    parser.add_argument('--segundos', type=float, default=8)
    parser.add_argument('--vref', type=float, default=5)
    parser.add_argument('--sensibilidade', type=float, default=.100)
    args = parser.parse_args()
    if not all(math.isfinite(value) and value > 0 for value in
               (args.segundos, args.vref, args.sensibilidade)) or args.segundos > 300:
        parser.error('Valores devem ser positivos e finitos; duracao maxima de 300 s.')
    try:
        paths = capture(args.port, args.prefixo, args.segundos, args.vref, args.sensibilidade)
        for name, path in paths.items():
            print(name, path.resolve())
    except (OSError, ValueError, RuntimeError, serial.SerialException) as error:
        parser.exit(1, f'Erro: {error}\n')


if __name__ == '__main__':
    main()
