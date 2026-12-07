% Código recuperado de MOTOR-CC-DOCUMENTO-COMPLETO.pdf. Consulte README.md.
%% Parâmetros do sistema (motor + acionamento + sensor + controladores)
% Fonte única dos números usados no modelo Simulink |sistema_motor.slx|.
% Valores identificados em |modelo_motor.m| (eixo de saída do redutor).

% --- Motor ---
% Dois conjuntos coerentes com os mesmos dados (K e tau praticamente iguais):
%  'identificado': R ajustado pelos dados (0,87 +- 0,14 ohm)
%  'informado'   : R = 1,2 ohm (valor informado), ke/b/Tc/J reajustados
if ~exist('R_caso','var'), R_caso = 'identificado'; end
switch R_caso
    case 'informado'
        P.R = 1.2;     P.ke = 0.0816; P.b = 0.0073;   P.Tc = 0.0225;   P.J = 1.281e-4;
    otherwise
        P.R = 0.86948; P.ke = 0.11472; P.b = 0.010199; P.Tc = 0.031577; P.J = 2.5334e-4;
end
P.L   = 0.024e-3;     % H, catálogo RE40 12 V
P.kt  = P.ke;         % N.m/A (SI)
P.wTc = 0.3;          % rad/s, suavização do atrito seco (tanh)

% --- Acionamento e sensor ---
P.kV   = 0.030405;    % V por unidade de PWM (fonte efetiva ~7,75 V)
P.CPR  = 1440;        % contagens por volta (eixo de saída)
P.T    = 0.005;       % s, período de amostragem
P.umax = 255;         % PWM máximo

% --- Ensaio ---
P.r1 = 20; P.t1 = 0.05;   % degrau de referência 1 (rad/s, s)
P.r2 = 10; P.t2 = 0.35;   % acréscimo no degrau 2
P.TL = 0.05; P.tL = 0.6;  % degrau de carga (N.m, s)
P.tf = 0.9;

% --- Modelo reduzido para projeto ---
den   = P.R*P.b + P.kt*P.ke;
P.K   = P.kV*P.kt/den;        % rad/s por PWM
P.tau = P.J*P.R/den;          % s

% --- Controladores (mesmo projeto de controladores_motor.m) ---
Gd = c2d(tf(P.K, [P.tau 1]), P.T, 'zoh');
op = pidtuneOptions('PhaseMargin', 65);  wc = 120;
Cpd = pidtune(Gd,'PD',wc,op); Cpi = pidtune(Gd,'PI',wc,op); Cpid = pidtune(Gd,'PID',wc,op);
a = exp(-P.T/P.tau);  bd = P.K*(1-a);  zalvo = exp(-wc*P.T);
Rl = fzero(@(Rw) (a - bd*dlqr(a,bd,1,Rw)) - zalvo, [1e-9 1e3]);
Kl = dlqr(a,bd,1,Rl);
Aa = [a 0; -P.T 1];  Ba = [bd; 0];
qI = fzero(@(q) max(abs(eig(Aa - Ba*dlqr(Aa,Ba,diag([1 10^q]),1e-2)))) - zalvo, [-2 12]);
Ki = dlqr(Aa,Ba,diag([1 10^qI]),1e-2);

% Linhas: PD, PI, PID, LQR, LQI | colunas: [Kp Ki Kd Klqr Nbar k1 k2]
P.G = [Cpd.Kp 0 Cpd.Kd 0 0 0 0;
       Cpi.Kp Cpi.Ki 0 0 0 0 0;
       Cpid.Kp Cpid.Ki Cpid.Kd 0 0 0 0;
       0 0 0 Kl (1-a+bd*Kl)/bd 0 0;
       0 0 0 0 0 Ki(1) Ki(2)];
nomes_ctrl = {'PD','PI','PID','LQR','LQI'};
if ~exist('ctrl_sel','var'), ctrl_sel = 5; end   % 1=PD 2=PI 3=PID 4=LQR 5=LQI
clear Gd op wc Cpd Cpi Cpid a bd zalvo Rl Kl Aa Ba qI Ki den
