function y = prever_motor_ajustado(m, u, y0, Ts)
% RPM media na janela do encoder; entrada PWM. Nenhuma conversao para Va.
% q=0 corresponde a PWM80. Estados iniciais em equilibrio y0.
u=u(:);
assert(all(isfinite(u)) && all(u>=64 & u<=96),'PWM fora da faixa 64..96.');
assert(Ts>0 && m.tau1_s>0,'Periodo e constante de tempo devem ser positivos.');
q=(u-80)/16;
branch=ones(size(u));
for k=2:numel(u)
    if u(k)==u(k-1), branch(k)=branch(k-1);
    else, branch(k)=sign(u(k)-u(k-1)); end
end
target=m.rpm80+m.ganho_por_16pwm*q+m.curvatura_rpm*q.^2+m.histerese_rpm*branch;
d=m.atraso_amostras;
if d>0, target=[repmat(target(1),d,1);target(1:end-d)]; end
y=media_primeira_ordem(target,y0,m.tau1_s,Ts);
if m.tau2_s>0
    assert(m.tau2_s<m.tau1_s,'Polos devem ser distintos e ordenados.');
    fast=media_primeira_ordem(target,y0,m.tau2_s,Ts);
    y=(m.tau1_s*y-m.tau2_s*fast)/(m.tau1_s-m.tau2_s);
end
end

function y=media_primeira_ordem(target,y0,tau,Ts)
a=exp(-Ts/tau);
% Estado ANTES do intervalo: primeiro resultado igual a y0.
state=filter([0,1-a],[1,-a],target,y0);
y=target+(state-target)*(tau/Ts)*(1-a);
end
