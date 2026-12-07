% Código recuperado de MOTOR-CC-DOCUMENTO-COMPLETO.pdf. Consulte README.md.
clear; clc; close all;
if ~exist('sistema_motor.slx','file'), cria_sistema_simulink; end
load_system('sistema_motor');

print('-ssistema_motor', '-dpng', '-r110', 'fig_sistema.png');
figure('Theme','light'); imshow(imread('fig_sistema.png'));
title('sistema\_motor');

print('-ssistema_motor/Motor', '-dpng', '-r110', 'fig_motor.png');
figure('Theme','light'); imshow(imread('fig_motor.png')); title('Motor');

print('-ssistema_motor/Encoder', '-dpng', '-r110', 'fig_encoder.png');
figure('Theme','light'); imshow(imread('fig_encoder.png')); title('Encoder');

casos = {'identificado','informado'};  tab = zeros(7,2);
for c = 1:2
    R_caso = casos{c}; parametros_motor;
    tab(:,c) = [P.R; P.ke; P.b; P.Tc; P.J; P.K; 1000*P.tau];
end
disp(table({'R (ohm)';'ke = kt';'b';'Tc (N.m)';'J (kg.m^2)';'K (rad/s/PWM)';'tau (ms)'}, ...
    tab(:,1), tab(:,2), 'VariableNames', {'Parametro','R_identificado','R_1p2_ohm'}))

R_caso = 'identificado'; parametros_motor;
cores = lines(5);  res = zeros(5,4);
figure('Theme','light','Position',[100 100 900 450]); hold on; grid on;
for c = 1:5
    ctrl_sel = c; out = sim('sistema_motor');
    t = out.w_sim.Time; y = out.w_sim.Data;
    r = interp1(out.r_sim.Time, out.r_sim.Data, t, 'previous');
    plot(t, y, 'Color', cores(c,:));
    j = t>=0.5 & t<0.6;
    res(c,:) = [mean(r(j)-y(j)), 30-min(y(t>=0.6)), max(0, (max(y(t>=0.35&t<0.6))-30)/10*100), ...
                sum(abs(diff(out.u_sim.Data)))];
end
plot(t, r, 'k--'); xlabel('tempo (s)'); ylabel('\omega (rad/s)');
legend([nomes_ctrl 'referência'], 'Location','southeast'); title('Simulink: velocidade');
disp(table(nomes_ctrl', res(:,1), res(:,2), res(:,3), res(:,4), 'VariableNames', ...
    {'Controlador','Erro_regime','Queda_carga','Mp_pct','Variacao_PWM'}))

R_caso = 'informado'; parametros_motor;
figure('Theme','light','Position',[100 100 900 380]); hold on; grid on;
for c = [2 5]
    ctrl_sel = c; out = sim('sistema_motor');
    plot(out.w_sim.Time, out.w_sim.Data);
end
plot(out.r_sim.Time, out.r_sim.Data, 'k--');
legend('PI (R = 1,2)','LQI (R = 1,2)','referência','Location','southeast');
xlabel('tempo (s)'); ylabel('\omega (rad/s)'); title('Planta com R = 1,2 \Omega');
