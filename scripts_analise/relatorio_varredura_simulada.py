"""Confere todos os patamares e resume os sinais exclusivamente da simulação."""
import argparse
import csv
from itertools import groupby
import json
from pathlib import Path
from statistics import mean

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def main(folder):
    scenario = json.loads((folder/'cenario.json').read_text())
    path, = folder.glob('varredura_*.csv')
    with path.open(newline='') as stream:
        rows = list(csv.DictReader(stream))
    groups = [(int(key),list(items)) for key,items in groupby(rows,key=lambda r:r['pwm_aplicado'])]
    expected = [0,*scenario['pwms']]
    if [pwm for pwm,_ in groups] != expected:
        raise ValueError('Sequência aplicada incompleta')
    if any(int(b['tempo_arduino_ms'])-int(a['tempo_arduino_ms'])!=50 for a,b in zip(rows,rows[1:])):
        raise ValueError('Descontinuidade na base de tempo')
    summary = []
    for i,(pwm,part) in enumerate(groups[1:-1],1):
        start = int(part[0]['tempo_arduino_ms'])
        end = int(groups[i+1][1][0]['tempo_arduino_ms'])
        if abs((end-start)-1700)>50:
            raise ValueError(f'Duração divergente no PWM {pwm}')
        summary.append(dict(pwm=pwm,amostras=len(part),inicio_virtual_ms=start,duracao_ms=end-start,
                            rpm_medio_simulado=round(mean(float(r['velocidade_rpm']) for r in part),3),
                            rpm_final_simulado=part[-1]['velocidade_rpm'],adc_medio_simulado=mean(int(r['corrente_adc']) for r in part)))
    with (folder/'patamares_simulados.csv').open('w',newline='') as out:
        writer=csv.DictWriter(out,fieldnames=list(summary[0]))
        writer.writeheader()
        writer.writerows(summary)
    t=[float(r['tempo_s']) for r in rows]
    fig,axes=plt.subplots(3,1,sharex=True,figsize=(8.27,9))
    fig.subplots_adjust(left=.155,right=.94,top=.805,bottom=.18,hspace=.18)
    fig.text(.10,.95,'Varredura de PWM em serial virtual',size=21,weight='bold',color='#203747')
    fig.text(.10,.914,'SIMULAÇÃO   /   22 patamares de 1,7 s   /   telemetria a 20 Hz',size=10,color='#006c63')
    n=sum(s['amostras'] for s in summary)
    fig.text(.10,.86,f'{len(rows)} amostras no total, incluindo {n} com PWM aplicado.\nSequência concluída até 255, seguida de parada e desaceleração.',size=10)
    for ax,k,label,col in zip(axes,['pwm_aplicado','velocidade_rpm','corrente_adc'],['PWM aplicado','RPM simulados','A0 virtual (contagens)'],['#097569','#285780','#965a27']):
        ax.step(t,[float(r[k]) for r in rows],where='post',color=col,lw=1.3)
        ax.set_ylabel(label,fontsize=9)
        ax.grid(axis='y',alpha=.2)
        ax.spines[['top','right']].set_visible(False)
    axes[-1].set_xlabel('Tempo no relógio do dispositivo virtual (s)')
    fig.text(.10,.105,'Modelo ilustrativo de primeira ordem com constante de tempo de 0,18 s e equilíbrio de\n−510 RPM em PWM 255. O encoder virtual tem 1440 contagens por volta. A0 é gerado por\n513 + arredondamento(24 × PWM / 255). Os parâmetros foram escolhidos para testar o\nfluxo de aquisição. Os arquivos desta execução contêm exclusivamente dados simulados.',size=9,va='top')
    fig.savefig(folder/'relatorio_simulacao.pdf')
    plt.close(fig)
    print(len(rows),n,len(summary),groups[0][0],len(groups[0][1]),len(groups[-1][1]),t[-1],sorted(set(s['amostras'] for s in summary)))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pasta',type=Path)
    main(parser.parse_args().pasta)
