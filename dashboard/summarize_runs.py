"""Resume os ensaios preservando hashes, cortes e patamares reais."""
import argparse
import csv
import hashlib
import json
import statistics
from pathlib import Path

from plot_csv import read_csv, create_figure


def summarize(data_directory, output_directory):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    output_directory=Path(output_directory)
    output_directory.mkdir(parents=True, exist_ok=True)
    summary=[]
    plateaus=[]
    for path in sorted(Path(data_directory).glob('*.csv')):
        metadata=json.loads(path.with_suffix('.json').read_text())
        raw=path.read_bytes()
        if hashlib.sha256(raw).hexdigest()!=metadata['csv_sha256']:
            raise ValueError(f'Hash divergente: {path}')
        data=read_csv(path)
        rows=list(csv.DictReader(path.open(newline='',encoding='utf-8')))
        intervals=[b-a for a,b in zip(data.time_s,data.time_s[1:])]
        item={
            'ensaio':path.stem,'status':metadata['status'],'erro':metadata.get('erro'),
            'csv':str(path),'sha256':metadata['csv_sha256'],'amostras':len(rows),
            'duracao_arduino_s':data.time_s[-1]-data.time_s[0],
            'dt_min_s':min(intervals),'dt_max_s':max(intervals),
            'pico_corrente_nominal_abs_a':max(abs(value) for value in data.current_a),
            'rpm_saida_abs_max':max(abs(value) for value in data.speed_rpm),
            'deslocamento_liquido_contagens':int(rows[-1]['encoder_contagens'])-int(rows[0]['encoder_contagens']),
            'firmware_env':metadata['firmware_env'],
            'limite_corrente_nominal_a':metadata['corte_corrente_nominal_a'],
        }
        summary.append(item)
        starts=[0]+[i for i in range(1,len(rows)) if rows[i]['pwm_enviado']!=rows[i-1]['pwm_enviado']]+[len(rows)]
        for first,last in zip(starts,starts[1:]):
            part=rows[first:last]
            start=float(part[0]['tempo_s'])
            stable=[row for row in part if float(row['tempo_s'])>=start+1]
            if not stable: stable=part
            speeds=[float(row['velocidade_rpm']) for row in stable]
            currents=[float(row['corrente_a']) for row in stable]
            plateaus.append({
                'ensaio':path.stem,'firmware_env':metadata['firmware_env'],
                'inicio_s':start,'fim_s':float(part[-1]['tempo_s']),
                'pwm_enviado':int(part[0]['pwm_enviado']),
                'amostras_regime':len(stable), 'rpm_media':statistics.mean(speeds),
                'rpm_desvio':statistics.stdev(speeds) if len(speeds)>1 else 0,
                'corrente_media_a':statistics.mean(currents),
                'corrente_desvio_a':statistics.stdev(currents) if len(currents)>1 else 0,
                'encoder_inicio':int(part[0]['encoder_contagens']),
                'encoder_fim':int(part[-1]['encoder_contagens']),
            })
        figure=create_figure(data,f'Ensaio real — {path.stem}')
        figure.savefig(output_directory/(path.stem+'.png'),dpi=160)
        plt.close(figure)
    (output_directory/'resumo_ensaios.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False)+'\n')
    with (output_directory/'estatisticas_patamares.csv').open('w',newline='',encoding='utf-8') as file:
        writer=csv.DictWriter(file,fieldnames=list(plateaus[0]))
        writer.writeheader()
        writer.writerows(plateaus)
    print(json.dumps(summary,indent=2,ensure_ascii=False))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dados',type=Path,required=True)
    parser.add_argument('--saida',type=Path,required=True)
    args=parser.parse_args()
    summarize(args.dados,args.saida)
