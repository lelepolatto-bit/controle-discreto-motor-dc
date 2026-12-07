"""Audita um CSV de bancada sem acessar a serial ou ajustar parametros fisicos.

Exemplo: python dashboard/audit_csv.py ensaio.csv --salvar docs/auditoria.json
"""
import argparse
import csv
import hashlib
import json
import math
import statistics
from pathlib import Path


REQUIRED_COLUMNS = (
    'tempo_s', 'pwm_enviado', 'pwm_aplicado', 'corrente_adc',
    'corrente_a', 'encoder_contagens', 'velocidade_rpm',
)


def numeric(row, key, line, optional=False):
    text = row.get(key)
    if optional and text is not None and not text.strip():
        return None
    try:
        value = float(text)
    except (TypeError, ValueError):
        raise ValueError(f'Linha {line}: {key} invalido.') from None
    if not math.isfinite(value):
        raise ValueError(f'Linha {line}: {key} nao finito.')
    return value


def audit_csv(path):
    path = Path(path)
    rows = []
    with path.open(newline='', encoding='utf-8-sig') as file:
        reader = csv.DictReader(file)
        missing = set(REQUIRED_COLUMNS) - set(reader.fieldnames or [])
        if missing:
            raise ValueError('Colunas ausentes: ' + ', '.join(sorted(missing)))
        for row in reader:
            rows.append({key: numeric(row, key, reader.line_num, key == 'corrente_a')
                         for key in REQUIRED_COLUMNS})
    if len(rows) < 2:
        raise ValueError('Necessarias pelo menos duas amostras.')
    intervals = [b['tempo_s'] - a['tempo_s'] for a, b in zip(rows, rows[1:])]
    if min(intervals) <= 0:
        raise ValueError('O tempo deve ser estritamente crescente.')
    for row in rows:
        if not (0 <= row['corrente_adc'] <= 1023
                and all(0 <= row[key] <= 255 for key in ('pwm_enviado', 'pwm_aplicado'))):
            raise ValueError('ADC ou PWM fora da faixa.')
    median_dt = statistics.median(intervals)
    transitions = []
    for index in range(1, len(rows)):
        previous, current = rows[index-1], rows[index]
        if current['pwm_aplicado'] != previous['pwm_aplicado']:
            transitions.append({'tempo_s': current['tempo_s'],
                                'de': previous['pwm_aplicado'], 'para': current['pwm_aplicado']})
    idle_rows = [row for row in rows
                 if row['pwm_aplicado'] == 0 and row['velocidade_rpm'] == 0]
    idle_adc = [row['corrente_adc'] for row in idle_rows]
    currents = [row['corrente_a'] for row in rows if row['corrente_a'] is not None]
    cautions = []
    if len(currents) != len(rows):
        cautions.append('Corrente em amperes ausente em parte ou em todo o arquivo.')
    if len(transitions) < 2:
        cautions.append('Excitacao limitada: nao ha sequencia de multiplos degraus e retorno.')
    if not transitions:
        cautions.append('Sem variacao de entrada: este arquivo nao identifica a dinamica PWM -> RPM.')
    if max(intervals) > median_dt * 1.5:
        cautions.append('Existem lacunas de amostragem.')
    cautions.extend([
        'Faltam tensao terminal do motor e metadados de carga, alimentacao e calibracao no CSV.',
        'Posicao do encoder em relacao ao redutor precisa ser conhecida antes de converter RPM.',
        'RPM exportada e media da janela do firmware, nao necessariamente de todo o intervalo do CSV.',
        'Separar dados de identificacao e dados de validacao em ensaios independentes.',
    ])
    result = {
        'arquivo': str(path.resolve()),
        'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
        'amostras': len(rows),
        'duracao_s': rows[-1]['tempo_s'] - rows[0]['tempo_s'],
        'intervalo_s': {'min': min(intervals), 'mediana': median_dt, 'max': max(intervals)},
        'frequencia_nominal_observada_hz': 1 / median_dt,
        'lacunas': sum(dt > median_dt * 1.5 for dt in intervals),
        'niveis_pwm_aplicado': sorted({row['pwm_aplicado'] for row in rows}),
        'transicoes_pwm': transitions,
        'rpm_min_max': [min(row['velocidade_rpm'] for row in rows), max(row['velocidade_rpm'] for row in rows)],
        'adc_min_max': [min(row['corrente_adc'] for row in rows), max(row['corrente_adc'] for row in rows)],
        'adc_no_limite': sum(row['corrente_adc'] in (0, 1023) for row in rows),
        'amostras_com_corrente_a': len(currents),
        'corrente_a_min_max': [min(currents), max(currents)] if currents else None,
        'pwm_enviado_diferente_aplicado': sum(row['pwm_enviado'] != row['pwm_aplicado'] for row in rows),
        'baseline_adc_pwm_zero_rpm_zero': {
            'amostras': len(idle_adc),
            'media': statistics.mean(idle_adc) if idle_adc else None,
            'desvio_padrao': statistics.stdev(idle_adc) if len(idle_adc) > 1 else None,
        },
        'limitacoes': cautions,
    }
    # Ganho de um unico patamar: apenas um indicador, sem afirmar modelo validado.
    if len(transitions) == 1 and transitions[0]['de'] == 0:
        tail = rows[-max(5, len(rows)//5):]
        u = transitions[0]['para']
        if u and all(row['pwm_aplicado'] == u for row in tail):
            mean_speed = statistics.mean(row['velocidade_rpm'] for row in tail)
            result['patamar_final_indicativo'] = {
                'rpm_media': mean_speed,
                'rpm_desvio_padrao': statistics.stdev(row['velocidade_rpm'] for row in tail),
                'ganho_rpm_por_unidade_pwm': mean_speed/u,
                'observacao': 'Supoe baseline de velocidade zero e patamar final estacionario; nao e identificacao validada.',
            }
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arquivo', type=Path)
    parser.add_argument('--salvar', type=Path)
    args = parser.parse_args()
    try:
        result = audit_csv(args.arquivo)
        text = json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False)
        if args.salvar:
            if args.salvar.resolve() == args.arquivo.resolve():
                raise ValueError('A auditoria nao pode substituir o CSV.')
            args.salvar.write_text(text+'\n', encoding='utf-8')
        print(text)
    except (OSError, ValueError) as error:
        parser.exit(1, f'Erro: {error}\n')


if __name__ == '__main__':
    main()
