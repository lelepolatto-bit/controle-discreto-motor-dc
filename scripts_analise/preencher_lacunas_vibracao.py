"""Preenche unidades fisicas por media dos extremos medidos de cada lacuna.

Os timestamps, flags e valores brutos sao preservados. Sem dois vizinhos validos,
nenhuma estimativa e criada. Valores estimados nunca sao usados como vizinhos.
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path

PHYSICAL = ('ax_g', 'ay_g', 'az_g', 'temperatura_c',
            'gx_graus_s', 'gy_graus_s', 'gz_graus_s')
EXTRA = ('dado_estimado', 'metodo_preenchimento', 'lacuna_id',
         'sequencia_anterior_valida', 'sequencia_posterior_valida')


def fill_gaps(rows):
    output = [dict(r, dado_estimado='0', metodo_preenchimento='medido',
                   lacuna_id='', sequencia_anterior_valida='', sequencia_posterior_valida='')
              for r in rows]
    gaps = []
    i = 0
    def valid(r):
        return r['mpu_ok'] == '1' and all(r[k] != '' for k in PHYSICAL)
    while i < len(rows):
        if valid(rows[i]):
            i += 1
            continue
        first = i
        while i < len(rows) and not valid(rows[i]):
            i += 1
        last = i - 1
        left = first - 1 if first else None
        right = i if i < len(rows) else None
        identity = lambda r: (r.get('ensaio_id'), r.get('mpu_id'))
        bounded = left is not None and right is not None
        if bounded:
            bounded = (all(identity(rows[j]) == identity(rows[left]) for j in range(first, right+1))
                       and all(rows[j].get('reinicio', '0') != '1' for j in range(first, right+1))
                       and float(rows[right]['tempo_arduino_ms']) > float(rows[left]['tempo_arduino_ms']))
        means = {k: (float(rows[left][k]) + float(rows[right][k])) / 2 for k in PHYSICAL} if bounded else {}
        gap_id = len(gaps) + 1
        for j in range(first, last + 1):
            row = output[j]
            row['lacuna_id'] = str(gap_id)
            row['sequencia_anterior_valida'] = '' if left is None else rows[left]['sequencia']
            row['sequencia_posterior_valida'] = '' if right is None else rows[right]['sequencia']
            row['metodo_preenchimento'] = 'media_extremos' if bounded else 'sem_dois_vizinhos_compativeis'
            if bounded:
                row['dado_estimado'] = '1'
                for k in PHYSICAL:
                    if row[k] == '':
                        row[k] = repr(means[k])
        gaps.append(dict(lacuna_id=gap_id, primeira_sequencia=rows[first]['sequencia'],
                         ultima_sequencia=rows[last]['sequencia'], amostras=last-first+1,
                         primeiro_t_ms=int(rows[first]['tempo_arduino_ms']),
                         ultimo_t_ms=int(rows[last]['tempo_arduino_ms']),
                         sequencia_anterior=None if left is None else rows[left]['sequencia'],
                         sequencia_posterior=None if right is None else rows[right]['sequencia'],
                         preenchida=bool(bounded), medias=means))
    return output, gaps


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('entrada', type=Path)
    parser.add_argument('saida', type=Path)
    parser.add_argument('--massa-parafuso-g', type=float)
    args = parser.parse_args()
    with args.entrada.open(newline='', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        fields = reader.fieldnames
        rows = list(reader)
    output, gaps = fill_gaps(rows)
    args.saida.parent.mkdir(parents=True, exist_ok=True)
    with args.saida.open('x', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=fields + list(EXTRA))
        writer.writeheader()
        writer.writerows(output)
    with args.saida.open(newline='', encoding='utf-8') as f:
        saved = list(csv.DictReader(f))
    assert len(saved) == len(rows)
    protected = [k for k in fields if k not in PHYSICAL]
    for original, result in zip(rows, saved):
        assert all(original[k] == result[k] for k in protected)
        if original['mpu_ok'] == '1':
            assert all(original[k] == result[k] for k in fields)
        if result['dado_estimado'] == '1':
            assert all(result[k] != '' for k in PHYSICAL)
    summary = dict(entrada=args.entrada.name, saida=args.saida.name,
                   sha256_entrada=hashlib.sha256(args.entrada.read_bytes()).hexdigest(),
                   massa_parafuso_g=args.massa_parafuso_g, origem_massa='informada pela operadora',
                   metodo='(ultimo valor medido anterior + primeiro valor medido posterior) / 2, constante por lacuna e por eixo',
                   campos_preenchidos=list(PHYSICAL), campos_brutos_e_flags='preservados',
                   total_amostras=len(rows), medidas=sum(r['mpu_ok']=='1' for r in rows),
                   estimadas=sum(r['dado_estimado']=='1' for r in saved),
                   sem_preenchimento=sum(r['metodo_preenchimento']=='sem_dois_vizinhos_compativeis' for r in saved),
                   total_lacunas=len(gaps), lacunas=gaps,
                   limitacao='Valores estimados nao recuperam oscilacoes reais, RMS ou espectro de vibracao nos trechos ausentes.')
    with args.saida.with_suffix('.metadados.json').open('x', encoding='utf-8') as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    print(json.dumps({k:v for k,v in summary.items() if k != 'lacunas'}, ensure_ascii=False, indent=2))

if __name__ == '__main__':
    main()
