% Código recuperado de MOTOR-CC-DOCUMENTO-COMPLETO.pdf. Consulte README.md.
clear; clc; close all;
set(groot,'defaultAxesFontSize',11,'defaultLineLineWidth',1.6);

pwm = [25 50 75 100 125 150 175 200 225 255]';
V   = [0.464 1.630 2.389 3.160 3.922 4.667 5.345 6.055 6.790 7.694]';
I   = [0.452 0.870 1.276 1.658 2.036 2.352 2.671 2.959 3.240 3.307]';
c0_pwm = [(50:10:240)'; 250; 255];
c0_rpm = [76.606 90.520 103.806 117.737 131.582 143.610 155.616 169.553 ...
          182.856 198.149 213.373 227.828 243.907 272.137 275.646 288.949 ...
          304.609 319.396 337.832 353.265 415.049 422.119]';
w_c0 = c0_rpm*2*pi/60;
w    = interp1(c0_pwm, w_c0, pwm);
use  = ~isnan(w) & pwm <= 225;          % PWM 25 sem velocidade; 255 fora do padrão

R  = 1.2;                                % resistência informada (fixa)
ke = w(use)\(V(use) - R*I(use));  kt = ke;
r  = V(use) - R*I(use) - ke*w(use);
se = [0; sqrt((r'*r)/(nnz(use)-1)/(w(use)'*w(use)))];
fprintf('Resíduo RMS do ajuste: %.3f V\n', sqrt(mean(r.^2)));
pI = polyfit(w(use), I(use), 1);
b  = kt*pI(1);  Tc = kt*pI(2);
kV = polyfit(pwm, V, 1);                 % V = kV(1)*PWM + kV(2)
fprintf('R = %.3f +- %.3f ohm | ke = kt = %.4f +- %.4f\n', R, se(1), ke, se(2));
fprintf('b = %.4f N.m.s/rad | Tc = %.4f N.m | V = %.4f*PWM\n', b, Tc, kV(1));

den   = R*b + kt*ke;
tauE  = [0.005 0.010 0.015];
J_tau = tauE*den/R;
J_cat = 139e-7*36;
tau_cat = J_cat*R/den;
T1 = table({'tau = 5 ms';'tau = 10 ms (nominal)';'tau = 15 ms';'catálogo (rotor x 36)'}, ...
    [J_tau'; J_cat], 1000*[tauE'; tau_cat], 'VariableNames', {'Origem','J_kgm2','tau_ms'});
disp(T1)

J = J_tau(2);

L    = 0.024e-3;
tauL = L/R;
fprintf('tau elétrica = %.3f ms | tau mecânica = %.1f ms | razão = %.0f\n', ...
    1000*tauL, 1000*J*R/den, (J*R/den)/tauL);

A3 = [-R/L  -ke/L  0;
       kt/J -b/J   0;
       0     1     0];
B3 = [1/L; 0; 0];
p3 = eig(A3);
disp(table(p3, abs(1000./real(p3)), 'VariableNames', {'Polo','Constante_ms'}))

K   = kV(1)*kt/den;                % rad/s por unidade de PWM
tau = J*R/den;                     % s
w_off = R*Tc/den;                  % perda de velocidade pelo atrito seco
A = [0 1; 0 -1/tau];  B = [0; K/tau];  C = [1 0];
fprintf('K = %.4f rad/s/PWM | tau = %.1f ms | perda por atrito seco = %.2f rad/s\n', ...
    K, 1000*tau, w_off);
disp('A ='); disp(A); disp('B ='); disp(B);

pw   = (0:5:255)';
Vm   = polyval(kV, pw);
w_m  = max((kt*Vm - R*Tc)/den, 0);
i_m  = (b*w_m + Tc)/kt;  i_m(w_m==0) = Vm(w_m==0)/R;

figure('Theme','light','Name','Validacao');
subplot(1,2,1); plot(c0_pwm, w_c0, 'o', pw, w_m, '-'); grid on;
xlabel('PWM'); ylabel('\omega saída (rad/s)'); title('Velocidade: dados x modelo');
legend('C0 medido','modelo','Location','northwest');
subplot(1,2,2); plot(pwm, I, 's', pw, i_m, '-'); grid on;
xlabel('PWM'); ylabel('Corrente (A)'); title('Corrente: dados x modelo');
legend('multímetro','modelo','Location','northwest'); drawnow;

e_w = interp1(pw, w_m, c0_pwm(c0_pwm<=240)) - w_c0(c0_pwm<=240);
e_i = interp1(pw, i_m, pwm(use)) - I(use);

fprintf('Erro RMS velocidade: %.2f rad/s (%.1f %% do máximo)\n', ...
    sqrt(mean(e_w.^2)), 100*sqrt(mean(e_w.^2))/max(w_c0));
fprintf('Erro RMS corrente: %.3f A\n', sqrt(mean(e_i.^2)));

u   = 100;  Vu = polyval(kV, u);
f   = @(t,x,Jx) [ (Vu - R*x(1) - ke*x(2))/L;
                  (kt*x(1) - b*x(2) - Tc*tanh(x(2)/0.05))/Jx;
                  x(2) ];
opt = odeset('RelTol',1e-6,'AbsTol',1e-8);
[t1,x1] = ode45(@(t,x) f(t,x,J),     [0 0.1], [0;0;0], opt);
[t2,x2] = ode45(@(t,x) f(t,x,J_cat), [0 0.1], [0;0;0], opt);
tt = linspace(0,0.1,400);
wr = (K*u - w_off)*(1 - exp(-tt/tau));

figure('Theme','light','Name','Degrau');
subplot(2,1,1);

plot(1000*t1, x1(:,2), 1000*t2, x2(:,2), '--', 1000*tt, wr, ':k'); grid on;
ylabel('\omega (rad/s)'); title('Degrau PWM 0 \rightarrow 100');
legend('completo, J nominal','completo, J catálogo','reduzido 1ª ordem','Location','southeast');
subplot(2,1,2);
plot(1000*t1, x1(:,1), 1000*t2, x2(:,1), '--'); grid on;
xlabel('tempo (ms)'); ylabel('corrente (A)'); title('Corrente na partida');
drawnow;
fprintf('Pico de corrente na partida: %.1f A (regime %.2f A)\n', max(x1(:,1)), x1(end,1));

Tlist = [0.001 0.002 0.005 0.010];
for k = 1:numel(Tlist)
    M = expm([A B; zeros(1,3)]*Tlist(k));
    Ad = M(1:2,1:2);  Bd = M(1:2,3);
    fprintf('\nT = %g ms:  Ad = [%.6f %.6f; %.6f %.6f]   Bd = [%.4e; %.6f]\n', ...
        1000*Tlist(k), Ad(1,1), Ad(1,2), Ad(2,1), Ad(2,2), Bd(1), Bd(2));
    fprintf('   polos discretos: %s | controlável: %d | observável: %d\n', ...
        mat2str(eig(Ad)',4), rank([Bd Ad*Bd])==2, rank([C; C*Ad])==2);
end

Par = {'R (ohm, informado)';'L (mH, catálogo)';'ke = kt (V.s/rad = N.m/A, saída)'; ...
       'b (N.m.s/rad)';'Tc atrito seco (N.m)';'J nominal (kg.m^2)';'J catálogo (kg.m^2)'; ...
       'Ganho V/PWM (V)';'K (rad/s por PWM)';'tau nominal (ms)';'tau com J catálogo (ms)'};
Val = [R; 1000*L; ke; b; Tc; J; J_cat; kV(1); K; 1000*tau; 1000*tau_cat];
Fonte = {'informado';'catálogo';'medido';'medido';'medido';'ondulação';'catálogo'; ...
         'medido';'calculado';'ondulação';'calculado'};
disp(table(Par, Val, Fonte, 'VariableNames', {'Parametro','Valor','Origem'}))
