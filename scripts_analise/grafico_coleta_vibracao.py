"""Grafico da coleta de 03/12/2026, distinguindo medicoes e preenchimentos."""
import csv
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

ROOT = Path(__file__).resolve().parents[1]
STEM = 'varredura_tempo_20261203_140045_650419'
with (ROOT / 'dados_brutos' / (STEM+'.csv')).open() as f:
    motor = list(csv.DictReader(f))
with (ROOT / 'dados_processados' / (STEM+'_vibracao_media_extremos.csv')).open() as f:
    vibration = list(csv.DictReader(f))
metadata = json.loads((ROOT / 'metadados' / (STEM+'.resumo.json')).read_text())
origin = int(motor[0]['tempo_arduino_ms'])
t = (np.array([int(r['tempo_arduino_ms']) for r in motor])-origin)/1000
tv = (np.array([int(r['tempo_arduino_ms']) for r in vibration])-origin)/1000
measured = np.array([r['mpu_ok']=='1' for r in vibration])
estimated = np.array([r['dado_estimado']=='1' for r in vibration])
assert len(motor) == 2394 and len(vibration) == 58591
assert np.all(np.diff(t)>0) and np.all(np.diff(tv)>0)
assert measured.sum() == 14066 and estimated.sum() == 44500

def values(rows, key):
    return np.array([float(r[key]) if r[key] else np.nan for r in rows])

plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,
                     'axes.spines.top':False,'axes.spines.right':False,
                     'axes.labelcolor':'#334155','text.color':'#172b42',
                     'xtick.color':'#475569','ytick.color':'#475569',
                     'axes.edgecolor':'#cbd5e1','axes.titleweight':'bold'})
fig, axes=plt.subplots(6,1,figsize=(14,12.5),sharex=True,
                       gridspec_kw={'height_ratios':[1,1.2,1,1.3,1.3,1.3]})
fig.subplots_adjust(left=.10,right=.97,top=.87,bottom=.10,hspace=.35)
fig.suptitle('Coleta com parafuso de 119,31 g',x=.10,ha='left',y=.975,
             fontsize=21,fontweight='bold')
fig.text(.10,.94,'03/12/2026  |  PWM 50 a 255  |  5 s por patamar  |  repouso e desaceleração incluídos',fontsize=11)
fig.text(.10,.915,'Vibração: 24,0% medida e 76,0% estimada pela média dos extremos de cada lacuna.',
         fontsize=11,color='#a65416')
blue='#264b73'; green='#087f8c'; orange='#d87926'
axes[0].step(t,values(motor,'pwm_aplicado'),where='post',lw=1.5,color=blue)
axes[0].set_ylabel('PWM\n(0–255)'); axes[0].set_ylim(-8,270)
axes[0].set_yticks([0,50,100,150,200,255])
axes[1].plot(t,values(motor,'velocidade_rpm'),color=blue,lw=1)
axes[1].set_ylabel('Rotação\n(RPM)')
axes[2].plot(t,values(motor,'corrente_adc'),color=blue,lw=.85)
axes[2].set_ylabel('Sensor de corrente\n(contagens ADC)')
axes[2].text(.995,.89,'Sem conversão para ampères: calibração não informada',
             ha='right',va='top',transform=axes[2].transAxes,fontsize=9,color='#64748b',
             bbox={'facecolor':'white','edgecolor':'none','alpha':.85})
for ax,key,label in zip(axes[3:],('ax_g','ay_g','az_g'),('X','Y','Z')):
    data=values(vibration,key)
    ax.plot(tv,np.where(estimated,data,np.nan),color=orange,lw=.85,alpha=.9,
            rasterized=True)
    ax.plot(tv,np.where(measured,data,np.nan),color=green,lw=.65,rasterized=True)
    ax.set_ylabel(f'Aceleração {label}\n(g)')
    ax.axhline(0,color='#94a3b8',lw=.5,zorder=0)
axes[3].legend(handles=[Line2D([0],[0],color=green,lw=2,label='Medido'),
                        Line2D([0],[0],color=orange,lw=2,label='Estimado')],
               loc='upper right',ncol=2,frameon=True,framealpha=.95,fontsize=9)
for ax in axes:
    ax.grid(axis='y',color='#e2e8f0',lw=.6)
    ax.set_axisbelow(True)
    ax.set_xlim(0,float(t[-1]))
    ax.margins(y=.12)
axes[-1].set_xlabel('Tempo desde o início da coleta (s)')
axes[-1].set_xticks(np.arange(0,121,10))
fig.text(.10,.047,'A aceleração inclui gravidade e offset. Os trechos estimados não recuperam a vibração real.',
         fontsize=10,color='#475569')
fig.text(.10,.027,'Dados originais preservados. 25 amostras iniciais seguem vazias por falta de valor anterior. Motor parado ao final.',
         fontsize=9,color='#64748b')
folder=ROOT/'figuras';folder.mkdir(exist_ok=True)
output=folder/(STEM+'_coleta_com_vibracao.png')
fig.savefig(output,dpi=160,facecolor='white')
plt.close(fig)
print(output)
print('Duração:',t[-1],'s; acelerações min/max:',
      {k:(float(np.nanmin(values(vibration,k))),float(np.nanmax(values(vibration,k)))) for k in ('ax_g','ay_g','az_g')})
