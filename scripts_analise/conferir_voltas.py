"""Extrai seis voltas marcadas de um CSV integral, em PWM zero.

Gire três vezes em um sentido e três no oposto, uma volta completa por vez.
Pare na marca por pelo menos dois segundos antes, entre e depois das voltas.
"""
import argparse
import csv
import sys
from pathlib import Path

PAUSA_MS = 1500


def turns(rows):
    if not rows:
        raise ValueError('CSV vazio.')
    start = None
    previous = rows[0]
    trial = previous['ensaio_id']
    cpr = int(previous['encoder_cpr'])
    count = int(previous['encoder_contagens'])
    if int(previous['encoder_delta_contagens']):
        raise ValueError('Capture a primeira amostra com o eixo parado.')
    elapsed = 0
    last_move = 0
    out = []
    for index, row in enumerate(rows):
        if (row['ensaio_id'] != trial or row['segmento'] != '0' or int(row['encoder_cpr']) != cpr
                or int(row['pwm_aplicado']) or int(row['pwm_enviado'])):
            raise ValueError('A captura requer um ensaio contínuo em PWM zero e CPR fixo.')
        dt = int(row['intervalo_arduino_ms'])
        delta = int(row['encoder_delta_contagens'])
        new_count = int(row['encoder_contagens'])
        if index:
            elapsed_ms = (int(row['tempo_arduino_ms']) - int(previous['tempo_arduino_ms'])) % 2**32
            if elapsed_ms != dt or (new_count-count-delta) % 2**32:
                raise ValueError(f'Falha de continuidade na amostra {index+1}.')
            elapsed += dt
        if delta:
            if start is None:
                if elapsed - last_move < PAUSA_MS:
                    raise ValueError('Repouso inicial insuficiente.')
                start = (count, previous['tempo_arduino_ms'])
                displacement = 0
            displacement += delta
            last_move = elapsed
            end_t = row['tempo_arduino_ms']
        elif start is not None and elapsed-last_move >= PAUSA_MS:
            out.append((trial,len(out)+1,start[1],end_t,start[0],new_count,displacement,cpr,abs(displacement)-cpr))
            start = None
        count = new_count
        previous = row
    if start is not None or len(out) != 6:
        raise ValueError(f'{len(out)} movimentos completos com pausa. São esperados seis.')
    signs = [item[6] for item in out]
    if not (all(x*signs[0]>0 for x in signs[:3]) and all(x*signs[0]<0 for x in signs[3:])):
        raise ValueError('Esperadas três voltas num sentido e três no sentido contrário.')
    return out


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv', type=Path)
    args = parser.parse_args()
    try:
        with args.csv.open(newline='', encoding='utf-8-sig') as f:
            result = turns(list(csv.DictReader(f)))
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.exit(1, f'Coleta inconclusiva: {error}\n')
    writer = csv.writer(sys.stdout)
    writer.writerow(('ensaio_id','volta','inicio_arduino_ms','fim_arduino_ms',
                     'contagem_inicial','contagem_final','delta','cpr_configurado','desvio_em_contagens'))
    writer.writerows(result)
