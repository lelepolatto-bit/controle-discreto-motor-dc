"""Resume ensaios reais e verifica modelos locais sem inventar tensao terminal."""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
from statistics import mean, pstdev

import numpy as np
from scipy.optimize import lsq_linear, least_squares
from scipy.signal import lfilter

from identify_motor import fit_model, metrics, model_prediction
from plot_csv import read_csv


def segments(data):
    boundaries = [0]+[i for i in range(1,len(data.time_s))
                      if data.applied_pwm[i] != data.applied_pwm[i-1]]+[len(data.time_s)]
    return list(zip(boundaries, boundaries[1:]))


def summarize(data):
    result = []
    for start, end in segments(data):
        selected = [i for i in range(start,end) if data.time_s[i] >= data.time_s[start]+1]
        if len(selected) < 10:
            continue
        rpm = [data.speed_rpm[i] for i in selected]
        amps = [data.current_a[i] for i in selected]
        result.append({'pwm': data.applied_pwm[start], 'inicio_s':data.time_s[start],
                       'fim_s':data.time_s[end-1], 'amostras_regime':len(selected),
                       'rpm_saida_media':mean(rpm), 'rpm_saida_desvio':pstdev(rpm),
                       'corrente_media_a':mean(amps), 'corrente_desvio_a':pstdev(amps)})
    return result


def step_times(data):
    result = []
    parts = segments(data)
    for index in range(1,len(parts)):
        start,end = parts[index]
        prev_start,prev_end = parts[index-1]
        before = [data.speed_rpm[i] for i in range(prev_start,prev_end)
                  if data.time_s[i] >= data.time_s[start]-1]
        after = [data.speed_rpm[i] for i in range(start,end)
                 if data.time_s[i] >= data.time_s[end-1]-1]
        if not before or not after:
            continue
        initial, final = mean(before),mean(after)
        change = final-initial
        if abs(change)<10:
            continue
        threshold = initial+.632*change
        crossing = next((i for i in range(start,end)
                         if (data.speed_rpm[i]-threshold)*change >= 0),None)
        result.append({'pwm_inicial':data.applied_pwm[prev_start],
                       'pwm_final':data.applied_pwm[start], 'inicio_degrau_s':data.time_s[start],
                       'rpm_inicial_media':initial, 'rpm_final_media':final,
                       'nivel_63_rpm':threshold,
                       't63_desde_degrau_s':None if crossing is None else data.time_s[crossing]-data.time_s[start],
                       'metodo':'Primeiro cruzamento de amostra bruta; inclui atraso e ruido, sem interpolacao.'})
    return result


def motion_window(data):
    moving = [i for i,u in enumerate(data.applied_pwm) if u>0]
    start = next(i for i in moving if data.time_s[i] >= data.time_s[moving[0]]+1)
    end = moving[-1]+1
    times = np.asarray(data.time_s[start:end])
    pwm = np.asarray(data.applied_pwm[start:end])
    speed = np.asarray(data.speed_rpm[start:end])
    amps = np.asarray(data.current_a[start:end])
    dt = float(np.median(np.diff(times)))
    if np.max(np.abs(np.diff(times)-dt)) > 1e-6:
        raise ValueError('Ajuste exige janela uniforme; nao preencher lacunas.')
    if not np.all(np.isfinite(amps)) or np.any(speed <= 0):
        raise ValueError('Corrente ausente ou giro nao continuo na janela.')
    return times, pwm, speed, amps, dt


def mechanical_fit(speed, amps, dt, kt, ratio, window_s):
    """Regressao integral; coeficientes referidos a saida, transmissao ideal."""
    omega = np.asarray(speed)*2*np.pi/60
    torque = ratio*kt*np.asarray(amps)
    width = max(3, round(window_s/dt))
    rows, targets = [], []
    for i in range(0, len(omega)-width, max(1,width//4)):
        section = slice(i,i+width+1)
        # Trapezios explicitos para compatibilidade com NumPy 1.x e 2.x.
        integral_w = dt*np.sum((omega[section][1:]+omega[section][:-1])/2)
        integral_t = dt*np.sum((torque[section][1:]+torque[section][:-1])/2)
        rows.append([omega[i+width]-omega[i], integral_w, width*dt])
        targets.append(integral_t)
    x, y = np.asarray(rows), np.asarray(targets)
    scale = np.linalg.norm(x,axis=0)
    if np.any(scale == 0):
        raise ValueError('Excitacao insuficiente para regressao mecanica.')
    normalized = x/scale
    unconstrained = np.linalg.lstsq(normalized,y,rcond=None)[0]/scale
    positive = lsq_linear(normalized,y,bounds=(0,np.inf)).x/scale
    residual = y-x@positive
    return {'janela_integracao_s':width*dt, 'j_eq_kg_m2':float(positive[0]),
            'b_eq_nm_s_rad':float(positive[1]), 'torque_constante_nm':float(positive[2]),
            'sem_restricoes':unconstrained.tolist(),
            'condicao_matriz_normalizada':float(np.linalg.cond(normalized)),
            'rmse_integral_nm_s':float(np.sqrt(np.mean(residual**2))), 'janelas':len(y)}


def simulate_mechanical(speed, amps, dt, model, kt, ratio):
    j,b,c = (model[k] for k in ('j_eq_kg_m2','b_eq_nm_s_rad','torque_constante_nm'))
    if j < 1e-8:
        raise ValueError('Inercia no limite numerico: modelo dinamico nao identificado.')
    omega = np.empty(len(speed))
    omega[0] = float(np.mean(speed[:max(1,round(.3/dt))]))*2*np.pi/60
    decay = math.exp(-b*dt/j)
    for k in range(1,len(speed)):
        torque = ratio*kt*(amps[k]+amps[k-1])/2-c
        omega[k] = decay*omega[k-1]+(1-decay)*torque/b if b>1e-12 else omega[k-1]+dt*torque/j
    return omega*60/(2*np.pi)


def predict_viscous(values, inertia, damping, kt, ratio):
    _, _, speed, amps, dt = values
    initial = float(np.mean(speed[:max(1,round(.3/dt))]))*2*np.pi/60
    mean_current = np.r_[amps[0], (amps[1:]+amps[:-1])/2]
    decay = np.exp(-damping*dt/inertia)
    omega, _ = lfilter([1-decay], [1,-decay], ratio*kt*mean_current/damping,
                       zi=[decay*initial])
    return omega*60/(2*np.pi)


def fit_viscous(values, kt, ratio):
    # Hipotese adicional: carga/atrito representados somente por b*omega.
    fitted = least_squares(
        lambda logs: predict_viscous(values,*np.exp(logs),kt,ratio)-values[2],
        np.log([.0005,.0126]), bounds=(np.log([1e-6,1e-5]),np.log([1,1])))
    inertia, damping = np.exp(fitted.x)
    return {'j_eq_kg_m2':float(inertia), 'b_eq_nm_s_rad':float(damping),
            'tau_corrente_para_velocidade_s':float(inertia/damping),
            'hipotese':'Somente atrito viscoso, torque constante zero, Kt preliminar e transmissao ideal.',
            'status':'Aproximacao condicional; divergencia entre metodos impede confirmar parametros fisicos.'}


def plot_comparison(times, pwm, speed, predicted, title, output):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    figure, (response, residual) = plt.subplots(2,1,sharex=True,figsize=(10,7),layout='constrained')
    figure.suptitle(title)
    command = response.twinx()
    measured, = response.plot(times,speed,color='#26734d',lw=.7,label='RPM medida')
    modeled, = response.plot(times,predicted,color='#8b3faf',lw=1.4,label='RPM do modelo')
    applied, = command.step(times,pwm,where='post',color='#d97706',lw=1,label='PWM aplicado')
    response.set_ylabel('RPM da saída')
    command.set_ylabel('PWM (0–255)')
    command.set_ylim(-8,263)
    response.legend(handles=[measured,modeled,applied],loc='upper left',fontsize=9,ncol=3)
    residual.plot(times,speed-predicted,color='#9a3030',lw=.7)
    residual.axhline(0,color='black',lw=.5)
    residual.set_ylabel('Erro de previsão (RPM)')
    residual.set_xlabel('Tempo do CSV (s)')
    for axis in (response,residual):
        axis.grid(True,alpha=.25)
    figure.savefig(output,dpi=180)
    plt.close(figure)


def analyze(folder, output, kt=.046061770647127395, ratio=6):
    output.mkdir(parents=True,exist_ok=True)
    names = ['01_patamares','02_ajuste','03_validacao']
    data = {name:read_csv(folder/(name+'.csv')) for name in names}
    result = {'fontes':{}, 'patamares':summarize(data[names[0]]),
              'degraus':step_times(data[names[0]]),
              'kt_preliminar_usado_nm_a':kt, 'reducao_informada':ratio,
              'tensao_automatica_disponivel':False,
              'hipoteses_mecanicas':'Kt preliminar; transmissao ideal; torque de carga constante nao separado do atrito seco.'}
    for name in names:
        path = folder/(name+'.csv')
        time_s = data[name].time_s
        intervals = np.diff(time_s)
        result['fontes'][name] = {'csv':str(path),'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
            'amostras':len(time_s),'duracao_s':time_s[-1]-time_s[0],
            'intervalo_min_s':float(min(intervals)), 'intervalo_max_s':float(max(intervals))}
    with (output/'patamares.csv').open('w',newline='') as file:
        writer = csv.DictWriter(file, fieldnames=list(result['patamares'][0]))
        writer.writeheader()
        writer.writerows(result['patamares'])
    train = motion_window(data['02_ajuste'])
    validation = motion_window(data['03_validacao'])
    model = fit_model(train[1],train[2],train[4])
    model['dt_s'] = train[4]
    model['faixa_pwm'] = [float(min(train[1])),float(max(train[1]))]
    model['janela_ajuste_s'] = [float(train[0][0]),float(train[0][-1])]
    model['janela_validacao_s'] = [float(validation[0][0]),float(validation[0][-1])]
    result['modelo_pwm_rpm'] = model
    for name,values in (('ajuste',train),('validacao',validation)):
        times,pwm,speed,amps,dt = values
        predicted = model_prediction(pwm,speed,model)
        result['modelo_pwm_rpm'][name] = metrics(speed,predicted)
        plot_comparison(times,pwm,speed,predicted,'Modelo PWM → RPM: '+name,output/(name+'_modelo_pwm.png'))
    candidates = []
    for window_s in (.1,.2,.3):
        fitted = mechanical_fit(train[2],train[3],train[4],kt,ratio,window_s)
        try:
            predicted = simulate_mechanical(validation[2],validation[3],validation[4],fitted,kt,ratio)
            fitted['validacao'] = metrics(validation[2],predicted)
        except ValueError as error:
            fitted['erro_validacao'] = str(error)
        candidates.append(fitted)
    result['tentativas_mecanicas'] = candidates
    # Criterio exploratorio declarado antes de aceitar parametros como uteis.
    accepted = [m for m in candidates if m.get('validacao',{}).get('fit_nrmse_percent',-100) >= 50
                and all(v>0 for v in m['sem_restricoes']) and m['j_eq_kg_m2']>1e-8]
    spread = max(m['j_eq_kg_m2'] for m in candidates)/max(1e-15,min(m['j_eq_kg_m2'] for m in candidates))
    result['razao_maior_menor_j_entre_janelas'] = spread
    result['mecanica_aceita_exploratoriamente'] = len(accepted)==3 and spread <= 1.5
    result['criterio_mecanica'] = ('Todas as tres janelas: ajuste irrestrito positivo, '
        'validacao NRMSE>=50%, J>1e-8 e razao max/min de J<=1.5. Criterio exploratorio, nao certificacao.')
    if result['mecanica_aceita_exploratoriamente']:
        result['mecanica_preliminar'] = candidates[1]
    viscous = fit_viscous(train,kt,ratio)
    for name, values in (('ajuste',train),('validacao',validation)):
        predicted = predict_viscous(values,viscous['j_eq_kg_m2'],viscous['b_eq_nm_s_rad'],kt,ratio)
        viscous[name] = metrics(values[2],predicted)
        if name == 'validacao':
            plot_comparison(values[0],values[1],values[2],predicted,
                            'Aproximação viscosa condicional: validação',output/'viscoso_condicional.png')
    result['aproximacao_viscosa_condicional'] = viscous
    result['nao_identificados'] = ['La','Ra confirmado','Ke multiponto','inercia isolada do rotor',
                                  'inercia isolada do disco/redutor','atrito intrinseco separado da carga']
    result['sha256_analisador'] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    (output/'resultados.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dados',type=Path)
    parser.add_argument('--saida',type=Path,required=True)
    args=parser.parse_args()
    print(json.dumps(analyze(args.dados,args.saida),ensure_ascii=False,indent=2))
