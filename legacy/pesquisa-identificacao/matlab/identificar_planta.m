function m = identificar_planta(p, candidato)
% Importa identificacao conjunta feita SOMENTE nos cinco arquivos de ajuste.
% Nao reestima parametros com os arquivos reservados para validacao.
if nargin < 2
    c=p.empirico;
else
    c=p.empirico.candidatos_so_ajuste(candidato);
    c.dt_s=p.empirico.dt_s;
end
m.K=c.gain_rpm_saida_por_pwm*2*pi/60; % rad/s de saida por unidade PWM.
m.bias=c.bias_rpm_saida*2*pi/60;
m.tau=c.tau_s;
m.delay=c.atraso_efetivo_s;
m.delay_samples=c.atraso_efetivo_amostras;
m.Ts=p.empirico.dt_s;
m.faixa=[64,96];
m.G=tf(m.K,[m.tau,1],'InputDelay',m.delay);
m.G.InputName='Delta_PWM'; m.G.OutputName='Delta_omega_o';
m.Gz=c2d(m.G,m.Ts,'zoh');
m.escopo='Modelo empirico local do conjunto, nao FT eletromecanica fisica.';
end
