"""Modelo local de primeira ordem PWM -> RPM, em um unico sentido e em movimento.

Nao identifica R, L, Ke, Kt, J ou atrito intrinseco. Recorta apenas a regiao
com giro continuo, preserva dados originais e valida em outro ensaio.
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares
from scipy.signal import lfilter

from plot_csv import read_csv


def simulate(pwm, gain, bias, tau, dt, initial_speed, delay_samples=0):
    pwm = np.asarray(pwm, dtype=float)
    if delay_samples:
        pwm = np.r_[np.repeat(pwm[0], delay_samples), pwm[:-delay_samples]]
    target = gain*pwm+bias
    decay = np.exp(-dt/tau)
    end_speed, _ = lfilter([1-decay], [1, -decay], target, zi=[decay*initial_speed])
    previous_speed = np.r_[initial_speed, end_speed[:-1]]
    # O encoder mede media da velocidade na janela, e nao velocidade instantanea.
    return target + (previous_speed-target)*(tau/dt)*(1-decay)


def fit_model(pwm, speed, dt):
    pwm, speed = np.asarray(pwm), np.asarray(speed)
    if np.ptp(pwm) < 8 or np.ptp(speed) < 10:
        raise ValueError('Variacao de entrada/saida insuficiente para ajustar o modelo.')
    initial_speed = float(np.mean(speed[:max(1,round(.3/dt))]))
    candidates = []
    for delay in range(4):
        def residual(parameters):
            return simulate(pwm, *parameters, dt, initial_speed, delay)-speed
        fitted = least_squares(residual, [2, -10, .05],
                               bounds=([.01, -300, .002], [10, 300, 2]),
                               loss='soft_l1', f_scale=5, max_nfev=200)
        error = residual(fitted.x)
        candidates.append((float(np.mean(error**2)), delay, fitted.x, fitted.success))
    mse, delay, parameters, success = min(candidates, key=lambda item: item[0])
    if not success:
        raise ValueError('Otimizacao nao convergiu.')
    gain, bias, tau = map(float, parameters)
    return {'gain_rpm_saida_por_pwm': gain, 'bias_rpm_saida': bias,
            'tau_s': tau, 'atraso_efetivo_amostras': delay,
            'atraso_efetivo_s': delay*dt, 'dt_s': dt,
            'rmse_ajuste_rpm': float(np.sqrt(mse))}


def select_window(path, start, end):
    data = read_csv(path)
    indices = [i for i,t in enumerate(data.time_s) if start <= t <= end]
    if len(indices) < 100:
        raise ValueError('Janela curta demais.')
    times = np.array([data.time_s[i] for i in indices])
    pwm = np.array([data.applied_pwm[i] for i in indices])
    raw_speed = np.array([data.speed_rpm[i] for i in indices])
    dt = float(np.median(np.diff(times)))
    if np.max(np.abs(np.diff(times)-dt)) > 1e-6:
        raise ValueError('Ajuste exige amostragem uniforme; nao preencher falhas automaticamente.')
    if np.min(pwm) < 60:
        raise ValueError('Janela deve estar na faixa de movimento continuo, PWM >=60.')
    direction = 1 if np.mean(raw_speed) >= 0 else -1
    return times, pwm, direction*raw_speed, direction, dt


def model_prediction(pwm, speed, model):
    initial = float(np.mean(speed[:max(1,round(.3/model['dt_s']))]))
    return simulate(pwm, model['gain_rpm_saida_por_pwm'], model['bias_rpm_saida'],
                    model['tau_s'], model['dt_s'], initial,
                    model['atraso_efetivo_amostras'])


def metrics(speed, predicted):
    error = speed-predicted
    norm = np.linalg.norm(speed-speed.mean())
    return {'rmse_rpm_saida': float(np.sqrt(np.mean(error**2))),
            'mae_rpm_saida': float(np.mean(np.abs(error))),
            'erro_medio_rpm_saida': float(np.mean(error)),
            'fit_nrmse_percent': float(100*(1-np.linalg.norm(error)/norm)) if norm else None}


def plot_result(times, pwm, speed, predicted, title, output):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(3, 1, sharex=True, figsize=(10,8), constrained_layout=True)
    fig.suptitle(title)
    axes[0].step(times, pwm, where='post', color='#176c9c')
    axes[0].set_ylabel('PWM')
    axes[1].plot(times, speed, color='#29704c', lw=.9, label='Medido (orientado positivo)')
    axes[1].plot(times, predicted, color='#c16817', lw=1.4, label='Modelo local')
    axes[1].set_ylabel('RPM da saída')
    axes[1].legend(frameon=False)
    axes[2].plot(times, speed-predicted, color='#9a3030', lw=.8)
    axes[2].axhline(0, color='black', lw=.5)
    axes[2].set_ylabel('Resíduo (RPM)')
    axes[2].set_xlabel('Tempo do ensaio (s)')
    for ax in axes: ax.grid(True, alpha=.25)
    fig.savefig(output,dpi=180)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ajuste', type=Path)
    parser.add_argument('--validacao', type=Path)
    parser.add_argument('--modelo', type=Path, required=True)
    parser.add_argument('--saida', type=Path, required=True)
    parser.add_argument('--inicio', type=float, default=9)
    parser.add_argument('--fim', type=float, default=34)
    args = parser.parse_args()
    if (args.ajuste is None) == (args.validacao is None):
        parser.error('Informe somente --ajuste ou --validacao; o modelo e congelado antes da validacao.')
    args.saida.mkdir(parents=True,exist_ok=True)
    path = args.ajuste or args.validacao
    times, pwm, speed, direction, dt = select_window(path,args.inicio,args.fim)
    if args.ajuste:
        if args.modelo.exists():
            parser.error('O modelo ja existe; use outro nome para preservar o ajuste.')
        model = fit_model(pwm,speed,dt)
        model.update({'dados_ajuste': str(path),'sha256_dados_ajuste': hashlib.sha256(path.read_bytes()).hexdigest(),
                      'janela_s': [args.inicio,args.fim], 'orientacao_aplicada_ao_rpm_csv': direction,
                      'faixa_pwm': [float(np.min(pwm)),float(np.max(pwm))],
                      'reducao': 6, 'escopo': 'motor+L298+redutor+disco, local e em movimento continuo',
                      'equacao': 'tau * dy/dt + y = K * PWM + b; y em RPM de saida orientado positivo',
                      'ganho_motor_rad_s_por_pwm': model['gain_rpm_saida_por_pwm']*6*2*np.pi/60,
                      'aviso_temporal': 'Tau menor que 5 amostras e apenas estimativa indicativa.'})
        args.modelo.write_text(json.dumps(model,indent=2,ensure_ascii=False)+'\n')
        title='Ajuste local — dados de identificação'
        name='ajuste'
    else:
        model=json.loads(args.modelo.read_text())
        if abs(dt-model['dt_s'])>1e-6 or direction != model['orientacao_aplicada_ao_rpm_csv']:
            raise ValueError('Tempo de amostragem ou sentido incompativel com o modelo.')
        if np.min(pwm)<model['faixa_pwm'][0] or np.max(pwm)>model['faixa_pwm'][1]:
            raise ValueError('Validacao fora da faixa ajustada.')
        title='Validação independente — parâmetros congelados'
        name='validacao'
    predicted=model_prediction(pwm,speed,model)
    result=metrics(speed,predicted)
    result.update({'arquivo':str(path),'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
                   'janela_s':[args.inicio,args.fim], 'parametros_reajustados':bool(args.ajuste)})
    (args.saida/(name+'_metricas.json')).write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n')
    plot_result(times,pwm,speed,predicted,title,args.saida/(name+'.png'))
    print(json.dumps(model if args.ajuste else result,indent=2,ensure_ascii=False))


if __name__=='__main__':
    main()
