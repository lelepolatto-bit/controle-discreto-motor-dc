"""Processa repeticoes reais; IC de repetibilidade nao substitui calibracao."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares
from scipy.stats import t as student_t

from analyze_bench import segments,mechanical_fit,fit_viscous,predict_viscous,plot_comparison
from identify_motor import fit_model,simulate,metrics,model_prediction
from plot_csv import read_csv,subset_data


def ci_mean(values):
    values=np.asarray(values,dtype=float)
    n=len(values)
    avg=float(np.mean(values))
    sd=float(np.std(values,ddof=1)) if n>1 else None
    half=float(student_t.ppf(.975,n-1)*sd/np.sqrt(n)) if n>1 else None
    return {'n':n,'media':avg,'desvio_entre_repeticoes':sd,'ic95_parcial_media':None if half is None else [avg-half,avg+half],
            'escopo':'Repetibilidade estatistica; assume medias comparaveis e independentes. Nao inclui erro de calibracao ou incerteza total.'}


def load_rows(path):
    with Path(path).open(newline='',encoding='utf-8-sig') as f:return list(csv.DictReader(f))


def idle_stats(path):
    rows=load_rows(path)
    adc=np.array([float(r['corrente_adc']) for r in rows]);times=np.array([float(r['tempo_s']) for r in rows])
    enc=np.array([int(r['encoder_contagens']) for r in rows]);rpm=np.array([float(r['velocidade_rpm']) for r in rows])
    acf={}
    for lag in (1,2,5,10,50,100):
        acf[str(lag)]=float(np.corrcoef(adc[:-lag],adc[lag:])[0,1]) if np.std(adc)>0 else None
    return {'arquivo':str(path),'amostras':len(rows),'duracao_s':float(times[-1]-times[0]),
            'adc_media':float(np.mean(adc)),'adc_mediana':float(np.median(adc)),'adc_desvio':float(np.std(adc,ddof=1)),
            'adc_amplitude':float(np.ptp(adc)),'adc_tendencia_contagens_s':float(np.polyfit(times,adc,1)[0]),
            'adc_autocorrelacao':acf,'encoder_amplitude_contagens':int(np.ptp(enc)),
            'rpm_media':float(np.mean(rpm)),'rpm_variancia':float(np.var(rpm,ddof=1)),
            'variancia_corrente_indicada_a2':float(np.var(adc*5/1023/.1,ddof=1)),
            'calibracao_ganho':'nominal, sem referencia independente; variancia nao representa todo ruido com PWM'}


def first_motion(data):
    moving=[pair for pair in segments(data) if data.applied_pwm[pair[0]]>0]
    first=moving[0][0]
    end=moving[0][1]
    for a,b in moving[1:]:
        if a!=end:break
        end=b
    start=next(i for i in range(first,end) if data.time_s[i]>=data.time_s[first]+1)
    indices=list(range(start,end))
    selected=subset_data(data,indices)
    times=np.asarray(selected.time_s);pwm=np.asarray(selected.applied_pwm);speed=np.asarray(selected.speed_rpm);current=np.asarray(selected.current_a)
    dt=float(np.median(np.diff(times)))
    if np.max(np.abs(np.diff(times)-dt))>1e-6:raise ValueError('Janela dinamica nao uniforme; nao preencher lacunas.')
    if np.any(speed<=0):raise ValueError('Giro nao continuo na janela dinamica.')
    return times,pwm,speed,current,dt


def plateau_stats(data):
    result=[]
    for start,end in segments(data):
        if data.applied_pwm[start]<=0:continue
        indices=[i for i in range(start,end) if data.time_s[i]>=data.time_s[start]+1]
        if len(indices)<100:continue
        result.append({'pwm':data.applied_pwm[start],'inicio_s':data.time_s[start],
                       'rpm':float(np.mean([data.speed_rpm[i] for i in indices])),
                       'current':float(np.mean([data.current_a[i] for i in indices]))})
    return result


def joint_fit(values):
    candidates=[]
    for delay in range(4):
        def residual(parameters):
            return np.concatenate([simulate(pwm,*parameters,dt,float(np.mean(speed[:30])),delay)-speed
                                   for _,pwm,speed,current,dt in values])
        fitted=least_squares(residual,[2,-10,.05],bounds=([.01,-300,.002],[10,300,2]),loss='soft_l1',f_scale=5,max_nfev=200)
        candidates.append((float(np.mean(residual(fitted.x)**2)),delay,fitted.x))
    mse,delay,pars=min(candidates,key=lambda item:item[0])
    return {'gain_rpm_saida_por_pwm':float(pars[0]),'bias_rpm_saida':float(pars[1]),'tau_s':float(pars[2]),
            'atraso_efetivo_amostras':delay,'atraso_efetivo_s':delay*values[0][4],
            'dt_s':values[0][4],'rmse_conjunto_ajuste':float(np.sqrt(mse)),
            'faixa_pwm':[64,96],'metodo':'Ajuste conjunto de 5 ensaios, condicao inicial independente por ensaio. Validacao nao usada no ajuste.',
            'candidatos_so_ajuste':[{'gain_rpm_saida_por_pwm':float(p[0]),'bias_rpm_saida':float(p[1]),
                'tau_s':float(p[2]),'atraso_efetivo_amostras':d,'atraso_efetivo_s':d*values[0][4],
                'rmse_ajuste_rpm':float(np.sqrt(m))} for m,d,p in candidates]}


def coast_stats(data):
    result=[]
    parts=segments(data)
    for pos,(start,end) in enumerate(parts):
        if pos==0 or data.applied_pwm[start]!=0:continue
        a,b=parts[pos-1]
        baseline=np.mean(data.speed_rpm[max(a,b-100):b])
        chosen=[i for i in range(start,end) if data.speed_rpm[i]>max(10,.1*baseline)]
        record={'pwm_previo':data.applied_pwm[a],'tempo_stop_s':data.time_s[start],
                'rpm_inicial_media':float(baseline),'amostras_decaimento':len(chosen),
                'corrente_abs_max_100ms_a':float(max(abs(v) for v in data.current_a[start:min(end,start+10)])),
                'status':'Decaimento no estado STOP; ausencia de frenagem eletrica nao comprovada. Nao separar J/b.'}
        if len(chosen)>=5:
            times=np.array([data.time_s[i]-data.time_s[start] for i in chosen]);speed=np.array([data.speed_rpm[i] for i in chosen])
            slope,intercept=np.polyfit(times,np.log(speed),1)
            record['taxa_decaimento_indicativa_s_inv']=float(-slope)
            record['tau_stop_indicativo_s']=float(-1/slope) if slope<0 else None
        result.append(record)
    return result


def threshold_stats(data,rows):
    events=segments(data);pulses=[];maintenance=[]
    for pos,(start,end) in enumerate(events):
        pwm=data.applied_pwm[start]
        if pwm<=0:continue
        prev=data.applied_pwm[events[pos-1][0]] if pos else 0
        counts=sum(int(rows[i]['encoder_delta']) for i in range(start,end))
        tail=[i for i in range(start,end) if data.time_s[i]>=data.time_s[end-1]-.2]
        tail_rpm=float(np.mean([data.speed_rpm[i] for i in tail]))
        record={'pwm':pwm,'contagens':counts,'rpm_media_final_200ms':tail_rpm,
                'movimento_observavel':abs(counts)>=4,'movimento_sustentado':tail_rpm>=10}
        if prev==0 and pwm<=60:pulses.append(record)
        if prev>pwm and pwm>0:maintenance.append(record)
    first=next((r['pwm'] for r in pulses if r['movimento_observavel']),None)
    sustained=next((r['pwm'] for r in pulses if r['movimento_sustentado']),None)
    keeping=[r['pwm'] for r in maintenance if r['movimento_sustentado']]
    return {'primeiro_pwm_movimento':first,'primeiro_pwm_sustentado':sustained,
            'menor_pwm_manutencao':min(keeping) if keeping else None,'pulsos':pulses,'manutencao':maintenance,
            'criterio':'Movimento observavel >=4 contagens no pulso; sustentado >=10 RPM na janela final de 200ms. Limiar depende da duracao e resolucao.'}


def valid_files(raw,prefix):
    accepted=[];rejected=[]
    for path in sorted(raw.glob(prefix+'_rep*.csv')):
        meta=json.loads(path.with_suffix('.json').read_text())
        data=read_csv(path)
        applied=[int(data.applied_pwm[a]) for a,b in segments(data)]
        valid=(meta['status']=='concluido' and meta.get('pwm_zero_final_verificado')
               and applied==meta['sequencia_pwm'])
        entry={'arquivo':path.name,'sequencia_observada':applied,'sequencia_planejada':meta['sequencia_pwm']}
        if valid:accepted.append(path)
        else:rejected.append(entry)
    if len(accepted)<5:raise ValueError(f'{prefix}: apenas {len(accepted)} repeticoes validas. Nao preencher dados faltantes.')
    return accepted[:5],rejected


def analyze(base,output=None):
    base=Path(base);raw=base/'brutos';out=Path(output) if output is not None else base/'processados/repeticoes5'
    out.mkdir(parents=True,exist_ok=False)
    output={'incerteza_tipo_B':'Nao quantificada: multimetro, ganho ACS712, AVcc e torque de referencia indisponiveis.',
            'arquivos':{},'E01':[],'patamares_por_repeticao':[],'E10':[],'E07':[],
            'modelos_por_repeticao':[],'tentativas_mecanicas':[]}
    chosen={};rejected=[]
    for prefix in ('E06_E08_E10','E09','E07'):
        chosen[prefix],excluded=valid_files(raw,prefix);rejected.extend(excluded)
    output['controle_qualidade']={'criterio':'Primeiras cinco repeticoes com sequencia aplicada igual a planejada e parada verificada; selecao sem usar erro do modelo.',
        'selecionadas':{k:[p.name for p in v] for k,v in chosen.items()},'quarentena':rejected}
    maps=[];validation=[]
    for repeat in range(1,6):
        idle=raw/f'E01_rep{repeat:02d}.csv'
        idle_meta=json.loads(idle.with_suffix('.json').read_text())
        if idle_meta['status']!='concluido' or not idle_meta.get('pwm_zero_final_verificado'):
            raise ValueError('E01 incompleto: '+str(idle))
        if hashlib.sha256(idle.read_bytes()).hexdigest()!=idle_meta['sha256_arquivos']['csv']:
            raise ValueError('Hash E01 divergente.')
        output['E01'].append(idle_stats(idle))
        for prefix in ('E06_E08_E10','E09','E07'):
            path=chosen[prefix][repeat-1]
            meta=json.loads(path.with_suffix('.json').read_text())
            if meta['status']!='concluido' or not meta.get('pwm_zero_final_verificado'):
                raise ValueError('Ensaio incompleto ou sem verificacao de parada: '+str(path))
            digest=hashlib.sha256(path.read_bytes()).hexdigest()
            if digest!=meta['sha256_csv']:raise ValueError('Hash divergente: '+str(path))
            data=read_csv(path)
            output['arquivos'][path.name]={'sha256':digest,'amostras':len(data.time_s),'duracao_s':data.time_s[-1],
                'maior_intervalo_s':float(max(np.diff(data.time_s))),'pwm_final':data.applied_pwm[-1],
                'rpm_final':data.speed_rpm[-1],'zero_final_verificado':True}
            if prefix=='E06_E08_E10':
                maps.append(first_motion(data))
                output['patamares_por_repeticao'].append(plateau_stats(data))
                output['E10'].append(coast_stats(data))
            elif prefix=='E09':validation.append(first_motion(data))
            else:output['E07'].append(threshold_stats(data,load_rows(path)))
    for values in maps:
        output['modelos_por_repeticao'].append(fit_model(values[1],values[2],values[4]))
        output['tentativas_mecanicas'].append({
            'integral':[mechanical_fit(values[2],values[3],values[4],.046061770647127395,6,w) for w in (.1,.2,.3)],
            'viscoso_condicional':fit_viscous(values,.046061770647127395,6),
            'status':'Coeficientes condicionais ao Kt historico, ganho de corrente nominal e hipoteses de perdas; nao constantes fisicas confirmadas.'})
    model=joint_fit(maps)
    output['modelo_conjunto']=model
    output['validacao']=[]
    for index,values in enumerate(validation,1):
        predicted=model_prediction(values[1],values[2],model)
        result=metrics(values[2],predicted)
        error=values[2]-predicted
        result['residuo_acf_lag1']=float(np.corrcoef(error[:-1],error[1:])[0,1])
        result['rmse_percent_span_fixo_modelo']=result['rmse_rpm_saida']/(model['gain_rpm_saida_por_pwm']*32)*100
        output['validacao'].append(result)
        plot_comparison(values[0],values[1],values[2],predicted,f'Validação independente, repetição {index}',out/f'validacao_rep{index:02d}.png')
    output['repetibilidade_modelo']={key:ci_mean([m[key] for m in output['modelos_por_repeticao']])
        for key in ('gain_rpm_saida_por_pwm','tau_s','atraso_efetivo_s')}
    delays=[m['atraso_efetivo_s'] for m in output['modelos_por_repeticao']]
    output['repetibilidade_modelo']['atraso_efetivo_s']={
        'n':len(delays),'valores_observados_s':delays,'faixa_observada_s':[min(delays),max(delays)],
        'ic95_parcial_media':None,'nota':'Atraso selecionado em grade discreta e correlacionado com tau; nao aplicar IC t simetrico nao fisico.'}
    output['validacao_rmse_resumo']=ci_mean([v['rmse_rpm_saida'] for v in output['validacao']])
    output['patamares_resumo']={}
    for pwm in (64,80,96):
        per_repeat=[]
        for rows in output['patamares_por_repeticao']:
            selected=[r for r in rows if r['pwm']==pwm]
            per_repeat.append({'rpm':float(np.mean([r['rpm'] for r in selected])),
                               'current':float(np.mean([r['current'] for r in selected]))})
        output['patamares_resumo'][str(pwm)]={key:ci_mean([r[key] for r in per_repeat]) for key in ('rpm','current')}
    output['ganhos_locais']={}
    for low,high in ((64,80),(80,96)):
        gains_rpm=[];gains_i=[]
        for rows in output['patamares_por_repeticao']:
            a=next(r for r in rows if r['pwm']==low)
            b=next(r for r in rows if r['pwm']==high)
            gains_rpm.append((b['rpm']-a['rpm'])/(high-low))
            gains_i.append((b['current']-a['current'])/(high-low))
        output['ganhos_locais'][f'{low}_{high}']={'rpm_por_pwm':ci_mean(gains_rpm),'a_por_pwm':ci_mean(gains_i)}
    output['histerese_aparente']={}
    for pwm in (64,80):
        differences=[]
        for rows in output['patamares_por_repeticao']:
            chosen=[r for r in rows if r['pwm']==pwm]
            differences.append(chosen[0]['rpm']-chosen[1]['rpm'])
        output['histerese_aparente'][str(pwm)]=ci_mean(differences)
    output['E01_offset_resumo']=ci_mean([r['adc_media'] for r in output['E01']])
    output['La']='Nao identificado experimentalmente.'
    with (out/'resultados.json').open('x') as f:json.dump(output,f,ensure_ascii=False,indent=2,allow_nan=False)
    print('Resultados:',out/'resultados.json')
    print('Modelo:',model)
    print('Patamares:',output['patamares_resumo'])
    print('Limiares:',[{k:r[k] for k in ('primeiro_pwm_movimento','primeiro_pwm_sustentado','menor_pwm_manutencao')} for r in output['E07']])
    return output


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('campanha',type=Path)
    parser.add_argument('--saida',type=Path,help='Pasta nova para reanalise, sem sobrescrever resultados anteriores')
    args=parser.parse_args()
    analyze(args.campanha,args.saida)
