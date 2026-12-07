"""Resumo das capturas em repouso e figura do ADC no tempo do Arduino."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path
from statistics import mean, stdev

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv', nargs='+', type=Path)
    parser.add_argument('--figura', type=Path, required=True)
    args = parser.parse_args()
    fig, axes = plt.subplots(len(args.csv), 1, squeeze=False, sharey=True,
                             figsize=(9, 2.6 * len(args.csv)), constrained_layout=True)
    for index, path in enumerate(args.csv):
        with path.open(newline='') as stream:
            rows = list(csv.DictReader(stream))
        adc = [int(row['corrente_adc']) for row in rows]
        times = [float(row['tempo_s']) for row in rows]
        events_path = path.parent.parent / 'metadados' / path.with_suffix('.eventos.jsonl').name
        events = [json.loads(line) for line in events_path.read_text().splitlines()]
        print(path.name, rows[0]['ensaio_id'], 'N', len(rows), 'duracao_s', times[-1],
              'ADC media DP min max', mean(adc), stdev(adc), min(adc), max(adc))
        for field in ('pwm_aplicado', 'encoder_contagens', 'encoder_delta_contagens',
                      'velocidade_rpm', 'intervalo_arduino_ms', 'segmento'):
            print(field, dict(Counter(r[field] for r in rows)))
        print('eventos', dict(Counter(e['tipo'] for e in events)), 'fim', events[-1]['tipo'])
        print('invalidas_antes_da_primeira_amostra', sum(
            e['tipo'] == 'linha_invalida' and e['amostras_gravadas'] == 0 for e in events))
        ax = axes[index, 0]
        ax.scatter(times, adc, s=6, alpha=.5, color='#195781')
        ax.set_title(f'Captura {index + 1} · {path.stem}', loc='left', fontsize=10)
        ax.set_ylabel('ADC de A0 (contagens)')
        ax.set_xlabel('Tempo do Arduino desde a primeira amostra (s)')
    fig.suptitle('Sinal do sensor com comando de PWM zero')
    args.figura.parent.mkdir(exist_ok=True, parents=True)
    with args.figura.open('xb') as dest:
        fig.savefig(dest, format='png', dpi=160)
    plt.close(fig)


if __name__ == '__main__':
    main()
