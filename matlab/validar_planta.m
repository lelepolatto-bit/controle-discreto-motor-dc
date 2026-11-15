function r = validar_planta(m, d, destino)
% Simulacao livre com observacao media na janela do encoder, igual ao Python.
% Mantem apenas o primeiro trecho contiguo em movimento e exclui 1 s inicial.
first=find(d.u>0,1); assert(~isempty(first),'Sem movimento comandado.');
stop=find(d.u(first:end)==0,1);
if isempty(stop), last=numel(d.u); else, last=first+stop-2; end
idx=(first:last)'; idx=idx(d.t(idx)>=d.t(first)+1);
t=d.t(idx); u=d.u(idx); y=d.omega(idx);
assert(all(u>=m.faixa(1) & u<=m.faixa(2)),'Validacao fora da faixa identificada.');
dt=median(diff(t)); assert(max(abs(diff(t)-dt))<1e-6,'Tempo nao uniforme.');
assert(abs(dt-m.Ts)<1e-6,'Periodo incompativel com o modelo.');
delay=m.delay_samples;
if delay>0, ud=[repmat(u(1),delay,1);u(1:end-delay)]; else, ud=u; end
state=mean(y(1:min(numel(y),round(.3/dt))));
a=exp(-dt/m.tau);
pred=zeros(size(y));
for k=1:numel(y)
    target=m.K*ud(k)+m.bias;
    pred(k)=target+(state-target)*(m.tau/dt)*(1-a);
    state=a*state+(1-a)*target;
end
e=y-pred;
r.RMSE_rad_s=sqrt(mean(e.^2)); r.RMSE_rpm=r.RMSE_rad_s*60/(2*pi);
r.FIT=100*(1-norm(e)/norm(y-mean(y)));
r.erro_medio_rpm=mean(e)*60/(2*pi);
r.residuos=e; r.tempo=t; r.medido=y; r.previsto=pred; r.PWM=u;
r.acf=zeros(51,1); r.acf(1)=1;
for lag=1:50
    q=corrcoef(e(1:end-lag),e(1+lag:end));
    r.acf(lag+1)=q(1,2);
end
r.aviso='Erros de simulacao livre, nao inovacoes Kalman; ACF nao e teste formal com IC iid.';
if nargin>=3 && ~isempty(destino)
    assert(~isfile(destino),'Escolha um destino novo para a figura.');
    fig=figure('Visible','off');
    tiledlayout(2,1);
    nexttile; yyaxis left; plot(t,y,t,pred); ylabel('omega_o (rad/s)');
    yyaxis right; stairs(t,u); ylabel('PWM');
    legend('Medido','Modelo','PWM'); grid on;
    nexttile; plot(t,e); ylabel('Erro (rad/s)'); xlabel('Tempo (s)'); grid on;
    exportgraphics(fig,destino,'Resolution',200);
    close(fig);
end
end
