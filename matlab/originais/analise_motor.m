%% Análise do motor CC da bancada (Maxon RE40, 12 V, redutor ~6:1)
% *Objetivo:* obter um modelo do motor só com os dados medidos na bancada,
% sem depender da etiqueta (o número exato do motor não está disponível).
%
% *Dados usados*
%
% # Tabela nova (multímetro): tensão nos terminais do motor e corrente,
%   para PWM 25 a 255.
% # Coleta C0 (motor sem carga, encoder na saída do redutor): velocidade e
%   leitura do sensor de corrente ACS712 para PWM 50 a 255.
% # Constante de tempo estimada antes pela ondulação do parafuso:
%   tau = 10 ms (faixa 5 a 15 ms).
%
% *Funções MATLAB usadas:* |interp1|, |polyfit|, |polyval|, operador |\|
% (mínimos quadrados), |expm| (discretização ZOH), |plot|, |table|.
% Nenhuma toolbox é necessária.
%
% *Como ler:* cada seção tem o que foi feito, o resultado e a observação.

clear; clc; close all;
set(groot,'defaultAxesFontSize',11,'defaultLineLineWidth',1.6);
try, set(groot,'defaultFigureTheme','light'); catch, end   % figuras claras

%% 1. Dados medidos
% Tabela do multímetro (tensão nos terminais do motor e corrente em série).
pwm   = [25 50 75 100 125 150 175 200 225 255]';
V     = [0.464 1.630 2.389 3.160 3.922 4.667 5.345 6.055 6.790 7.694]';
I     = [0.452 0.870 1.276 1.658 2.036 2.352 2.671 2.959 3.240 3.307]';

% Coleta C0 (sem carga): PWM, velocidade na saída (rpm) e ADC do ACS712.
c0_pwm = [(50:10:240)'; 250; 255];
c0_rpm = [76.606 90.520 103.806 117.737 131.582 143.610 155.616 169.553 ...
          182.856 198.149 213.373 227.828 243.907 272.137 275.646 288.949 ...
          304.609 319.396 337.832 353.265 415.049 422.119]';
c0_adc = [20.198 24.344 28.781 32.115 36.740 40.365 44.858 47.240 52.052 ...
          55.990 57.177 61.490 63.448 65.115 69.719 73.156 75.365 77.802 ...
          79.115 81.594 67.969 70.490]';

Vs   = 12;                 % tensão nominal da fonte (V)
duty = pwm/255;            % razão cíclica
w_c0 = c0_rpm*2*pi/60;     % rad/s no eixo de saída

T1 = table(pwm, duty, V, I, V.*I, 'VariableNames', ...
    {'PWM','Duty','Tensao_V','Corrente_A','Potencia_W'});
disp(T1)

%% 2. Tensão no motor x PWM: quanto da fonte chega ao motor
% Ideal: V = duty * 12 V. A diferença é a queda na fonte, na ponte BTS7960,
% nos fios e no sensor.
V_ideal = duty*Vs;
eficV   = V./V_ideal;
pV = polyfit(pwm, V, 1);   % reta V = a*PWM + b

figure('Theme','light','Name','Tensao');
plot(pwm, V, 'o-', pwm, V_ideal, '--k', pwm, polyval(pV,pwm), ':');
grid on; xlabel('PWM (0-255)'); ylabel('Tensão no motor (V)');
legend('medida','ideal (duty x 12 V)','reta ajustada','Location','northwest');
title('Tensão nos terminais do motor'); drawnow;

fprintf('Reta: V = %.4f*PWM %+.3f  (V)\n', pV(1), pV(2));
fprintf('Em PWM 255 chegam %.2f V de 12 V (%.0f %%).\n', V(end), 100*eficV(end));
%%
% *Observação:* a tensão cresce quase em linha reta com o PWM, mas em
% PWM 255 só chegam cerca de 7,7 V ao motor. Faltam cerca de 4,3 V. A
% razão V/(duty x 12 V) fica quase constante (~0,65): a fonte não está
% entregando 12 V ao motor (ver seção 3). O "12 V" não vale na prática.

%% 3. Tensão efetiva da fonte
% Se o motor recebe V = duty*Vf, então Vf = V/duty é a tensão que a fonte
% realmente entrega (já descontadas as quedas na ponte e nos fios).
Vf = V./duty;
T1b = table(pwm, I, Vf, 'VariableNames', {'PWM','Corrente_A','Fonte_efetiva_V'});
disp(T1b)
fprintf('Fonte efetiva (PWM >= 50): média %.2f V, faixa %.2f a %.2f V\n', ...
    mean(Vf(2:end)), min(Vf(2:end)), max(Vf(2:end)));
%%
% *Observação:* de PWM 50 a 255 a fonte entrega entre 7,7 e 8,3 V, quase
% constante, e não 12 V. Como a queda quase não muda com a corrente, ela
% não parece ser só resistência de fios. SUPOSIÇÃO: a fonte (ou o
% limitador ligado a ela) está fornecendo cerca de 8 V. Vale medir a fonte
% com o motor girando em PWM 255. Em PWM 25 o valor é menor (perdas fixas
% pesam mais quando a tensão é baixa).

%% 4. Corrente x PWM: há limitador de 1,8 A?
figure('Theme','light','Name','Corrente');
plot(pwm, I, 's-'); grid on; yline(1.8,'--r','1,8 A (limitador informado)');
yline(3,'--k','3 A (fonte)');
xlabel('PWM (0-255)'); ylabel('Corrente (A)'); title('Corrente no motor');
%%
% *Observação:* a corrente chega a 3,3 A, acima do limitador de 1,8 A
% informado antes. Então o limitador não está atuando em 1,8 A. A curva
% achata entre PWM 225 e 255 (3,24 A para 3,31 A): é a fonte de 3 A
% chegando ao limite.

%% 5. Calibração do sensor de corrente ACS712
% A placa converte com 100 mV/A e ADC de 10 bits em 5 V: 48,8 mA por
% contagem. Comparo com o multímetro nos mesmos PWM (interpolação).
k_nom  = 5/1023/0.100;                  % A por contagem (nominal)
I_acs  = interp1(c0_pwm, c0_adc, pwm)*k_nom;
ok     = ~isnan(I_acs) & pwm <= 240;    % 250/255 do C0 têm leitura anômala
razao  = I_acs(ok)./I(ok);
sel    = c0_pwm <= 240;
pC     = polyfit(c0_adc(sel), interp1(pwm, I, c0_pwm(sel)), 1);

T2 = table(pwm(ok), I(ok), I_acs(ok), razao, 'VariableNames', ...
    {'PWM','Multimetro_A','ACS712_A','Razao_ACS_sobre_mult'});
disp(T2)
fprintf('O ACS712 lê em média %.2fx o multímetro.\n', mean(razao));
fprintf('Calibração: I [A] = %.4f*ADC %+.3f\n', pC(1), pC(2));

figure('Theme','light','Name','ACS712');
plot(I(ok), I_acs(ok), 'o', [0 3.5], [0 3.5], '--k'); grid on; axis equal;
xlabel('Multímetro (A)'); ylabel('ACS712 (A)'); title('Sensor de corrente x multímetro');
legend('medidas','igualdade','Location','northwest');
%%
% *Observação:* o sensor não lê "3 vezes alto", como se suspeitava. Ele
% lê cerca de 20 % alto. A equação de calibração acima corrige isso.
% SUPOSIÇÃO: a coleta C0 e a medição do multímetro foram feitas no mesmo
% estado do motor.

%% 6. Velocidade x tensão no motor
% A velocidade vem da coleta C0 (encoder na saída), interpolada nos mesmos
% PWM da tabela do multímetro. PWM 25 não tem velocidade medida.
w   = interp1(c0_pwm, w_c0, pwm);      % rad/s (NaN em PWM 25)
m   = ~isnan(w) & pwm <= 225;      % 255 fica de fora (fonte saturada; C0 tem salto)
pK  = polyfit(pwm(m), w(m), 1);        % ganho PWM -> velocidade
pKv = polyfit(V(m), w(m), 1);          % ganho tensão -> velocidade

figure('Theme','light','Name','Velocidade');
subplot(1,2,1); plot(pwm(m), w(m), 'o', pwm(m), polyval(pK,pwm(m)), '-'); grid on;
xlabel('PWM'); ylabel('\omega saída (rad/s)'); title('Velocidade x PWM');
subplot(1,2,2); plot(V(m), w(m), 'o', V(m), polyval(pKv,V(m)), '-'); grid on;
xlabel('Tensão no motor (V)'); ylabel('\omega saída (rad/s)'); title('Velocidade x tensão');
fprintf('omega = %.4f*PWM %+.2f rad/s\n', pK(1), pK(2));
fprintf('omega = %.3f*V %+.2f rad/s  (por volt no terminal)\n', pKv(1), pKv(2));
%%
% *Observação:* a velocidade é proporcional ao PWM e à tensão. O ganho por
% PWM fica perto do modelo anterior (0,1495 rad/s por PWM, todas as
% coletas); aqui só a C0 é usada, por isso o valor muda um pouco.

%% 7. Modelo elétrico: V = R*I + ke*omega
% Em regime (velocidade constante) a indutância não age. Ajusto R e ke por
% mínimos quadrados e calculo o erro padrão de cada um.
use = m;
X   = [I(use), w(use)];  y = V(use);
th  = X\y;  R = th(1); ke = th(2);
res = y - X*th;  n = numel(y);  p = 2;
s2  = (res'*res)/(n-p);  se = sqrt(diag(s2*inv(X'*X)));
R_parado = V(1)/I(1);                  % PWM 25: SUPOSIÇÃO de motor parado

T3 = table({'R (ohm)';'ke (V.s/rad, saída)'}, th, se, 'VariableNames', ...
    {'Parametro','Valor','Erro_padrao'});
disp(T3)
fprintf('RMS do resíduo: %.3f V\n', sqrt(mean(res.^2)));
fprintf('Se o motor estava parado em PWM 25: R = V/I = %.2f ohm\n', R_parado);
fprintf('kn do motor (N = 6): %.0f rpm/V\n', 60/(2*pi)/(ke/6));

figure('Theme','light','Name','Modelo eletrico');
plot(pwm(use), y, 'o', pwm(use), X*th, 'x-'); grid on;
xlabel('PWM'); ylabel('Tensão (V)'); legend('medida','R*I + ke*\omega');
title('Ajuste do modelo elétrico'); drawnow;
%%
% *Observação:* tensão, corrente e velocidade crescem juntas com o PWM, então
% R e ke ficam correlacionados (veja o erro padrão). O valor de R inclui
% escovas e contatos; o do PWM 25 só vale se o motor estava parado.
% ke é a constante na saída do redutor (já inclui a redução).
% Com redução 6:1, ke dá cerca de 500 rpm/V no motor, perto dos 581 rpm/V
% do RE40 de 12 V do catálogo: confirma motor de 12 V. R de ~0,87 ohm é o
% circuito todo (enrolamento ~0,12 ohm + escovas + ponte + fios + sensor).

%% 8. Torque, atrito e potência
% No SI, kt = ke (desprezando perdas do redutor). Em regime:
% kt*I = b*omega + Tc  (atrito viscoso b + atrito seco Tc).
kt = ke;
pI = polyfit(w(use), I(use), 1);
b  = kt*pI(1);  Tc = kt*pI(2);
P_el  = V.*I;  P_cu = R*I.^2;  P_mec = ke*w.*I;

T4 = table(pwm(m), P_el(m), P_cu(m), P_mec(m), 100*P_mec(m)./P_el(m), ...
    'VariableNames', {'PWM','P_eletrica_W','P_cobre_W','P_mecanica_W','Rendimento_pct'});
disp(T4)
fprintf('b = %.4f N.m.s/rad; Tc = %.3f N.m (eixo de saída)\n', b, Tc);

figure('Theme','light','Name','Potencia');
plot(pwm(m), P_el(m), 'o-', pwm(m), P_mec(m), 's-', pwm(m), P_cu(m), '^-'); grid on;
xlabel('PWM'); ylabel('Potência (W)'); legend('elétrica','mecânica','perda no cobre','Location','northwest');
title('Balanço de potência'); drawnow;
%%
% *Observação:* o atrito seco Tc é alto para um motor sem carga. Isso
% confirma o relato de motor "meio travado": boa parte da corrente vira
% torque para vencer atrito, não velocidade.

%% 9. Modelo dinâmico contínuo
% omega(s)/V(s) = Km/(tau*s + 1), com Km = kt/(R*b + kt*ke) e
% tau = J*R/(R*b + kt*ke). J não foi medido: uso a faixa estimada
% antes (2e-4 a 6e-4 kg.m2) e verifico se tau cai em 5-15 ms.
den = R*b + kt*ke;  Km = kt/den;
J   = [2e-4 3.9e-4 6e-4];
tau_J = J*R/den;
T5 = table(J', 1000*tau_J', 'VariableNames', {'J_kgm2','tau_ms'});
disp(T5)
fprintf('Km = %.3f rad/(s.V) no terminal; medido: %.3f\n', Km, pKv(1));
%%
% *Observação:* se tau calculado pela física cair na faixa de 5 a 15 ms
% estimada pela ondulação, os dois métodos concordam.

%% 10. Modelo discreto para o controle (ZOH)
% Estado x = [theta; omega], entrada u = PWM. Discretização exata com expm.
K = pK(1);  tau = 0.010;
Ac = [0 1; 0 -1/tau];  Bc = [0; K/tau];
Ts = [0.001 0.005 0.010 0.050];
lin = zeros(numel(Ts), 5);
for k = 1:numel(Ts)
    M  = expm([Ac Bc; zeros(1,3)]*Ts(k));
    Ph = M(1:2,1:2);  Ga = M(1:2,3);
    lin(k,:) = [1000*Ts(k) Ph(2,2) Ph(1,2) Ga(1) Ga(2)];
end
T6 = array2table(lin, 'VariableNames', {'T_ms','a','Phi12','Gamma1','Gamma2'});
disp(T6)

t  = 0:1e-4:0.08;  u = 100;
figure('Theme','light','Name','Degrau');
plot(1000*t, K*u*(1-exp(-t/tau)), 'k'); hold on; grid on;
for Tsk = [0.005 0.010]
    a = exp(-Tsk/tau); n = 0:floor(0.08/Tsk); wd = K*u*(1-a.^n);
    stairs(1000*n*Tsk, wd);
end
xlabel('tempo (ms)'); ylabel('\omega (rad/s)'); title('Degrau PWM 0 \rightarrow 100');
legend('contínuo','discreto T = 5 ms','discreto T = 10 ms','Location','southeast');
%%
% *Observação:* com T = 50 ms (taxa atual do Arduino) a velocidade já
% estabiliza dentro de uma amostra (a próximo de 0). Para o LQR ter
% dinâmica para controlar, use T de 5 ms ou menos.

%% 11. Resumo
Par = {'Ganho PWM->omega K (rad/s/PWM)'; 'Ganho tensão->omega (rad/s/V)'; ...
       'R (ohm)'; 'ke = kt (saída)'; 'b (N.m.s/rad)'; 'Tc (N.m)'; ...
       'Fonte efetiva média (V)'; 'ACS712: ganho de calibração (A/contagem)'; ...
       'tau adotado (ms)'};
Val = [K; pKv(1); R; ke; b; Tc; mean(Vf(2:end)); pC(1); 1000*tau];
disp(table(Par, Val, 'VariableNames', {'Parametro','Valor'}))
%%
% *Conclusões*
%
% # O motor recebe no máximo ~7,7 V: a fonte entrega ~8 V, não 12 V.
% # O limitador não está em 1,8 A (corrente medida chega a 3,3 A).
% # O ACS712 lê ~20 % alto; agora há equação de calibração.
% # O atrito seco é alto: confirma o motor "meio travado".
% # Modelo para o controle: omega/PWM = K/(tau*s+1), tau ~ 10 ms,
%   discretizado com T <= 5 ms.
% # Limitações: J não foi medido; R e ke são correlacionados; a
%   velocidade vem de outra coleta (C0), não do mesmo ensaio.
