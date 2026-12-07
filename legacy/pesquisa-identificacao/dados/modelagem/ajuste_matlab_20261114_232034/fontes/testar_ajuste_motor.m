function testar_ajuste_motor()
% Testes numericos sinteticos. Nao representam novas medicoes da bancada.
m=struct('rpm80',130,'ganho_por_16pwm',27,'curvatura_rpm',0, ...
    'histerese_rpm',0,'tau1_s',.06,'tau2_s',0,'atraso_amostras',0);
u=[64*ones(50,1);96*ones(100,1)]; Ts=.01; y0=103;
y=prever_motor_ajustado(m,u,y0,Ts);
state=y0; expected=zeros(size(u)); a=exp(-Ts/m.tau1_s);
for k=1:numel(u)
    target=130+27*(u(k)-80)/16;
    expected(k)=target+(state-target)*(m.tau1_s/Ts)*(1-a);
    state=a*state+(1-a)*target;
end
assert(max(abs(y-expected))<1e-10,'Filtro nao coincide com recorrencia.');
% Segunda ordem: comparacao independente pela exponencial de matriz aumentada
% incluindo integral da saida em cada janela de10ms.
m.tau2_s=.015;
y=prever_motor_ajustado(m,u,y0,Ts);
A=[-1/m.tau1_s,0;1/m.tau2_s,-1/m.tau2_s]; B=[1/m.tau1_s;0]; C=[0,1];
F=expm([A,B,zeros(2,1);zeros(1,4);C,0,0]*Ts);
state=[y0;y0]; expected=zeros(size(u));
for k=1:numel(u)
    z=F*[state;130+27*(u(k)-80)/16;0];
    expected(k)=z(4)/Ts; state=z(1:2);
end
assert(max(abs(y-expected))<1e-9,'Segunda ordem diverge da integracao exata.');
failed=false;
try, prever_motor_ajustado(m,[64;255],y0,Ts); catch, failed=true; end
assert(failed,'Deve recusar extrapolacao.');
fprintf('TESTES SINTETICOS DE PREDICAO: OK.\n');
end
