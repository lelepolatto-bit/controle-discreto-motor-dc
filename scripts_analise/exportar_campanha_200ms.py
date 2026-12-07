"""Salva, durante ou após a campanha, as amostras na malha de 200 ms."""
import argparse
import csv
import json
from collections import Counter
from pathlib import Path
from time import monotonic, sleep

PERIOD_MS = 200
ARDUINO_CLOCK_MODULUS = 2**32


def complete_lines(source, analysis_path, deadline):
    """Aguarda linhas completas até o coletor fechar o CSV bruto."""
    while monotonic() < deadline:
        cursor = source.tell()
        line = source.readline()
        if line.endswith('\n'):
            yield line
            continue
        source.seek(cursor)
        if analysis_path.exists():
            return
        sleep(.035)
    raise TimeoutError('O fechamento do CSV bruto não foi confirmado. O CSV parcial foi preservado.')


def export_campaign(folder, destination, wait_seconds):
    raw_path = folder / 'amostras.csv'
    analysis_path = folder / 'analise.json'
    manifest = folder / 'exportacao_200ms.json'
    if manifest.exists():
        raise FileExistsError(manifest)
    deadline = monotonic() + wait_seconds
    raw_count = saved_count = 0
    elapsed = next_due = 0
    last_t = last_saved = last_trial = None
    pending_events = []
    intervals = Counter()
    with raw_path.open(newline='', encoding='utf-8') as raw, destination.open(
        'x', newline='', encoding='utf-8'
    ) as out:
        rows = csv.reader(complete_lines(raw, analysis_path, deadline))
        header = next(rows)
        writer = csv.DictWriter(out, fieldnames=[*header, 'tempo_relativo_ms', 'intervalo_saida_ms'])
        writer.writeheader()
        out.flush()
        print(destination.resolve(), flush=True)
        for cells in rows:
            if len(cells) != len(header):
                raise ValueError(f'Largura inválida na amostra bruta {raw_count + 1}.')
            row = dict(zip(header, cells))
            raw_count += 1
            timestamp = int(row['tempo_arduino_ms'])
            trial = row['ensaio_id']
            interval = None
            if last_t is not None and last_trial == trial:
                interval = (timestamp - last_t) % ARDUINO_CLOCK_MODULUS
            if interval is None or interval >= ARDUINO_CLOCK_MODULUS // 2:
                elapsed = next_due = 0
                last_saved = None
            else:
                elapsed += interval
            last_t, last_trial = timestamp, trial
            if row['evento']:
                pending_events.append(row['evento'])
            if elapsed < next_due:
                continue

            spacing = elapsed - last_saved if last_saved is not None else None
            if spacing is not None:
                intervals[spacing] += 1
            row.update(tempo_relativo_ms=elapsed, intervalo_saida_ms=spacing,
                       evento=' | '.join(pending_events))
            writer.writerow(row)
            out.flush()
            saved_count += 1
            pending_events.clear()
            last_saved = elapsed
            next_due = (elapsed // PERIOD_MS + 1) * PERIOD_MS

    with (folder / 'eventos.jsonl').open(encoding='utf-8') as events:
        metadata = json.loads(events.readline())
    with manifest.open('x', encoding='utf-8') as details:
        json.dump(dict(
            csv=str(destination.resolve()), fonte=raw_path.name, periodo_alvo_ms=PERIOD_MS,
            metodo='Primeira amostra bruta disponível em cada instante da malha de 200 ms.',
            janela_rpm_ms='A janela original de cada leitura está em intervalo_arduino_ms.',
            massa_adicionada_g=metadata.get('massa_adicionada_g'),
            raio_mm=metadata.get('raio_mm'),
            amostras_exportadas=saved_count, amostras_brutas=raw_count,
            intervalos_reais_ms=intervals, eventos_apos_ultima_amostra=pending_events,
        ), details, ensure_ascii=False, indent=2)
    print(f'{saved_count} amostras exportadas de {raw_count} linhas brutas. Intervalos: {dict(intervals)}.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('campanha', type=Path)
    parser.add_argument('destino', type=Path)
    parser.add_argument('--espera-maxima-s', type=int, default=300)
    args = parser.parse_args()
    export_campaign(args.campanha, args.destino, args.espera_maxima_s)
