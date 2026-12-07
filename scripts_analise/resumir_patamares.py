"""Resume patamares de PWM aplicado usando o tempo e as leituras reais do CSV."""
import argparse
import csv
from itertools import groupby
from pathlib import Path
from statistics import mean, stdev


def summarize(path):
    with path.open(newline='', encoding='utf-8-sig') as stream:
        data = csv.DictReader(stream)
        for (segment, pwm), group in groupby(data, key=lambda r: (r.get('segmento', '0'), int(r['pwm_aplicado']))):
            rows = list(group)
            start, end = (int(r['tempo_arduino_ms']) for r in (rows[0], rows[-1]))
            times = [(int(r['tempo_arduino_ms']) - start) % 2**32 for r in rows]
            duration = times[-1]
            result = dict(arquivo=path.name, segmento=segment, pwm_aplicado=pwm,
                          inicio_arduino_ms=start, fim_arduino_ms=end, amostras=len(rows),
                          duracao_entre_amostras_ms=duration, estado='janela_insuficiente',
                          rpm_medio='', rpm_dp='', adc_medio='')
            if duration >= 2000:
                window = [(t, r) for t, r in zip(times,rows) if duration-t <= 1000]
                rates = [float(r['velocidade_rpm']) for _, r in window]
                avg = mean(rates)
                # A cadência de 100 ms se aplica ao formato legado deste projeto.
                expected = 50 if 'intervalo_arduino_ms' in rows[0] else 100
                complete = (window[-1][0]-window[0][0] >= 1000-expected and
                            all(0 < t2-t1 <= 1.5*expected and not r2.get('lacuna_ms')
                                for (t1, _), (t2, r2) in zip(window,window[1:])))
                if not complete:
                    result['estado'] = 'janela_com_descontinuidade'
                elif max(rates)-min(rates) > max(5, .05*abs(avg)):
                    result['estado'] = 'variacao_excessiva'
                else:
                    result.update(estado='estavel',rpm_medio=round(avg,3),rpm_dp=round(stdev(rates),3),
                                  adc_medio=round(mean(int(r['corrente_adc']) for _, r in window),3))
            yield result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arquivos', type=Path, nargs='+')
    parser.add_argument('--saida', type=Path, required=True)
    args = parser.parse_args()
    rows = [row for path in args.arquivos for row in summarize(path)]
    if not rows:
        parser.error('Arquivos sem amostras.')
    args.saida.parent.mkdir(parents=True,exist_ok=True)
    with args.saida.open('x',newline='',encoding='utf-8') as stream:
        writer = csv.DictWriter(stream,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
