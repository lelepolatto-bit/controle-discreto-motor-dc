"""Estatísticas em repouso com o ADC bruto de um CSV novo do painel."""
import argparse
import csv
import math
from pathlib import Path
from statistics import mean, stdev


def read_trial(path):
    with path.open(newline='', encoding='utf-8-sig') as stream:
        rows = list(csv.DictReader(stream))
    if len(rows) < 2:
        raise ValueError('São necessárias pelo menos duas amostras.')
    trial = rows[0]['ensaio_id']
    start_ms = int(rows[0]['tempo_arduino_ms'])
    previous_ms = start_ms
    readings = []
    for index, row in enumerate(rows, 1):
        if row['ensaio_id'] != trial or int(row['segmento']) != 0:
            raise ValueError('O CSV deve conter um único ensaio sem reinício.')
        if int(row['pwm_aplicado']) or int(row['pwm_enviado']):
            raise ValueError(f'PWM diferente de zero na amostra {index}.')
        if int(row['encoder_delta_contagens']):
            raise ValueError(f'Variação na contagem do encoder na amostra {index}.')
        adc = int(row['corrente_adc'])
        if not 0 <= adc <= 1023:
            raise ValueError(f'ADC fora da faixa na amostra {index}.')
        timestamp_ms = int(row['tempo_arduino_ms'])
        if index > 1:
            elapsed = (timestamp_ms - previous_ms) & 0xFFFFFFFF
            if not 0 < elapsed == int(row['intervalo_arduino_ms']):
                raise ValueError(f'Intervalo inconsistente ou amostra ausente antes da amostra {index}.')
        previous_ms = timestamp_ms
        readings.append(adc)
    duration_ms = (previous_ms - start_ms) & 0xFFFFFFFF
    if duration_ms < 30_000:
        raise ValueError(f'O CSV cobre {duration_ms / 1000:.3f} s. Grave por pelo menos 30 s.')
    return trial, duration_ms, readings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv', type=Path)
    parser.add_argument('--vref', type=float, required=True, help='Referência medida do ADC em volts')
    args = parser.parse_args()
    if not math.isfinite(args.vref) or args.vref <= 0:
        parser.error('--vref deve ser um valor positivo e finito em volts.')
    try:
        trial, duration_ms, readings = read_trial(args.csv)
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.exit(1, f'Erro ao analisar o CSV: {error}\n')
    adc_mean = mean(readings)
    adc_stdev = stdev(readings)
    volts_per_count = args.vref / 1023
    print(f'Ensaio {trial} | {len(readings)} amostras | {duration_ms / 1000:.3f} s')
    print(f'ADC médio {adc_mean:.3f} contagens | desvio-padrão amostral {adc_stdev:.3f} contagens')
    print(f'ADC mínimo {min(readings)} | máximo {max(readings)} contagens')
    print(f'Zero calculado {adc_mean * volts_per_count:.6f} V com Vref {args.vref:g} V')
    print(f'Desvio-padrão da tensão calculada {adc_stdev * volts_per_count:.6f} V')


if __name__ == '__main__':
    main()
