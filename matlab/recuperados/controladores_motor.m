% Código recuperado de MOTOR-CC-DOCUMENTO-COMPLETO.pdf. Consulte README.md.
clear; clc; close all;
set(groot,'defaultAxesFontSize',10,'defaultLineLineWidth',1.3);

K     = 0.1583;      % rad/s por PWM
tau   = 0.010;       % s (nominal)
w_off = 1.25;        % rad/s perdidos pelo atrito seco
den   = 0.02203;     % R*b + kt*ke  (N.m.s/rad)

Rarm  = 0.8695;      % ohm
T     = 0.005;       % período de amostragem (s)
CPR   = 1440;        % contagens por volta no eixo de saída
wc    = 120;         % banda alvo (rad/s): planta já tem 100 rad/s

G  = tf(K, [tau 1]);
Gd = c2d(G, T, 'zoh');
a  = exp(-T/tau);  bd = K*(1-a);           % omega[k+1] = a*omega[k] + bd*u[k]
fprintf('Planta discreta: omega[k+1] = %.4f*omega[k] + %.5f*u[k]\n', a, bd);

opts = pidtuneOptions('PhaseMargin', 65);
Cpd  = pidtune(Gd, 'PD',  wc, opts);
Cpi  = pidtune(Gd, 'PI',  wc, opts);
Cpid = pidtune(Gd, 'PID', wc, opts);

zalvo = exp(-wc*T);
fK    = @(Rw) (a - bd*dlqr(a, bd, 1, Rw)) - zalvo;
Rlqr  = fzero(fK, [1e-9 1e3]);
Klqr  = dlqr(a, bd, 1, Rlqr);
Nbar  = (1 - a + bd*Klqr)/bd;              % ganho de referência (DC unitário)

Aa = [a 0; -T 1];  Ba = [bd; 0];
fI = @(q) max(abs(eig(Aa - Ba*dlqr(Aa, Ba, diag([1 10^q]), 1e-2)))) - zalvo;
qI = fzero(fI, [-2 12]);
Klqi = dlqr(Aa, Ba, diag([1 10^qI]), 1e-2);

ganhos = table({'PD';'PI';'PID';'LQR';'LQI'}, ...
    [Cpd.Kp; Cpi.Kp; Cpid.Kp; Klqr; Klqi(1)], ...
    [0; Cpi.Ki; Cpid.Ki; 0; -Klqi(2)], ...
    [Cpd.Kd; 0; Cpid.Kd; 0; 0], [NaN; NaN; NaN; Nbar; NaN], ...
    'VariableNames', {'Controlador','Kp_ou_k1','Ki_ou_k2','Kd','Nbar'});
disp(ganhos)

nomes = {'PD','PI','PID','LQR','LQI'};
cen.tf = 0.9;  cen.TL = 0.05;  cen.tL = 0.6;
cen.r  = @(t) 20*(t>=0.05) + 10*(t>=0.35);
ctrl = {Cpd, Cpi, Cpid, struct('K',Klqr,'N',Nbar), Klqi};
par_nom = struct('K',K,'tau',tau);

R = cell(1,5);
for c = 1:5
    R{c} = simula(nomes{c}, ctrl{c}, par_nom, cen, T, CPR, w_off, Rarm, den);
end

cores = lines(5);
figure('Theme','light','Name','Respostas','Position',[100 100 900 700]);
subplot(2,1,1); hold on; grid on;
plot(R{1}.t, R{1}.r, 'k--');
for c = 1:5, plot(R{c}.t, R{c}.w, 'Color', cores(c,:)); end
ylabel('\omega (rad/s)'); title('Velocidade real (eixo de saída)');
legend(['referência' nomes], 'Location','southeast');
xline(cen.tL, ':', 'carga', 'HandleVisibility', 'off');
subplot(2,1,2); hold on; grid on;
for c = 1:5, stairs(R{c}.tk, R{c}.u, 'Color', cores(c,:)); end
xlabel('tempo (s)'); ylabel('PWM'); title('Sinal de controle'); ylim([0 260]);
drawnow;

M = metricas(R, cen);
disp(M(:, {'Controlador','Mp_pct','ts_ms','ess','queda'}))
disp(M(:, {'Controlador','ess_carga','IAE','TV'}))

par_rob = struct('K',0.85*K,'tau',0.020);
Rr = cell(1,5);
for c = 1:5
    Rr{c} = simula(nomes{c}, ctrl{c}, par_rob, cen, T, CPR, w_off, Rarm, den);
end
Mr = metricas(Rr, cen);
disp(Mr(:, {'Controlador','Mp_pct','ts_ms','ess','IAE'}))

figure('Theme','light','Name','Robustez','Position',[100 100 900 380]);
hold on; grid on; plot(Rr{1}.t, Rr{1}.r, 'k--');
for c = 1:5, plot(Rr{c}.t, Rr{c}.w, 'Color', cores(c,:)); end
xlabel('tempo (s)'); ylabel('\omega (rad/s)');
title('Planta perturbada: \tau = 20 ms e K - 15 %');
legend(['referência' nomes], 'Location','southeast'); drawnow;

figure('Theme','light','Name','Barras','Position',[100 100 900 600]);
cols = {'IAE','TV','ess','queda'};
tit  = {'IAE (menor = melhor)','Variação do PWM (menor = suave)', ...
        'Erro em regime (rad/s)','Queda com a carga (rad/s)'};
for k = 1:4
    subplot(2,2,k); bar(categorical(nomes, nomes), M.(cols{k})); grid on;
title(tit{k});
end
drawnow;

crit = table(nomes', M.ess, M.ess_carga, M.queda, M.TV, Mr.Mp_pct, ...
    'VariableNames', {'Controlador','Erro_regime','Erro_com_carga', ...
    'Queda_carga','Variacao_PWM','Mp_robusto_pct'});
disp(crit)

function S = simula(nome, C, par, cen, T, CPR, w_off, Rarm, den)
% Simula planta contínua (Euler, 0,1 ms) com controle discreto a cada T.
dt = 1e-4;  n = round(cen.tf/dt);  m = round(T/dt);
w = 0; th = 0; u = 0; I = 0; z = 0; ePrev = 0; cntPrev = 0;
dL = cen.TL*Rarm/den;                       % carga em rad/s equivalentes
S.t = zeros(n,1); S.w = S.t; S.r = S.t; S.tk = []; S.u = [];
for k = 0:n-1
    t = k*dt;
    if mod(k, m) == 0                         % instante de amostragem
        cnt = floor(th*CPR/(2*pi));
        wm  = (cnt - cntPrev)*2*pi/CPR/T;  cntPrev = cnt;
        r   = cen.r(t);  e = r - wm;
        switch nome
            case 'PD',  v = C.Kp*e + C.Kd*(e - ePrev)/T;
            case 'PI',  Inew = I + C.Ki*T*e;  v = C.Kp*e + Inew;
            case 'PID', Inew = I + C.Ki*T*e;  v = C.Kp*e + Inew + C.Kd*(e - ePrev)/T;
            case 'LQR', v = C.N*r - C.K*wm;
            case 'LQI', znew = z + T*e;  v = -C(1)*wm - C(2)*znew;
        end
        us = min(max(v, 0), 255);
        livre = (v == us) || (sign(e) ~= sign(v - us));   % anti-windup
        if any(strcmp(nome, {'PI','PID'})) && livre, I = Inew; end
        if strcmp(nome, 'LQI') && livre, z = znew; end
        u = round(us);  ePrev = e;
        S.tk(end+1,1) = t;  S.u(end+1,1) = u;
    end
    d = dL*(t >= cen.tL);
    w = w + dt*(par.K*u - w - w_off*tanh(w/0.3) - d)/par.tau;

    th = th + w*dt;
    S.t(k+1) = t;  S.w(k+1) = w;  S.r(k+1) = cen.r(t);
end
end

function M = metricas(R, cen)
nomes = {'PD','PI','PID','LQR','LQI'};
Mp = zeros(5,1); ts = Mp; ess = Mp; queda = Mp; essL = Mp; IAE = Mp; TV = Mp;
for c = 1:5
    t = R{c}.t; w = R{c}.w; r = R{c}.r;
    j  = t >= 0.35 & t < 0.6;
    Mp(c) = max(0, (max(w(j)) - 30)/10*100);
    fora  = j & abs(w - 30) > 0.05*30;
    if abs(mean(w(t>=0.55 & t<0.6)) - 30) > 0.05*30, ts(c) = NaN;
    else, ts(c) = 1000*(max(t(fora)) - 0.35); end
    ess(c)   = mean(r(t>=0.5 & t<0.6) - w(t>=0.5 & t<0.6));
    queda(c) = 30 - min(w(t >= cen.tL));
    essL(c)  = mean(r(t>=0.8) - w(t>=0.8));
    IAE(c)   = trapz(t, abs(r - w));
    TV(c)    = sum(abs(diff(R{c}.u)));
end
M = table(nomes', Mp, ts, ess, queda, essL, IAE, TV, 'VariableNames', ...
    {'Controlador','Mp_pct','ts_ms','ess','queda','ess_carga','IAE','TV'});
end
