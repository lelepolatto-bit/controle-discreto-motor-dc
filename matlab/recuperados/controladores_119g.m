% Código recuperado de MOTOR-CC-DOCUMENTO-COMPLETO.pdf. Consulte README.md.
clear; clc;
aqui = fileparts(mfilename('fullpath'));
if ~isfolder(fullfile(aqui,'dados_tex')), mkdir(fullfile(aqui,'dados_tex')); end

K = 0.1583; tau = 0.010; w_off = 1.25; den = 0.02203; Rarm = 0.8695;
T = 0.005; CPR = 1440; wc = 120;
Gd = c2d(tf(K, [tau 1]), T, 'zoh');
op = pidtuneOptions('PhaseMargin', 65);
Cpd = pidtune(Gd,'PD',wc,op); Cpi = pidtune(Gd,'PI',wc,op); Cpid = pidtune(Gd,'PID',wc,op);
a = exp(-T/tau); bd = K*(1-a); zalvo = exp(-wc*T);
Rl = fzero(@(Rw) (a - bd*dlqr(a,bd,1,Rw)) - zalvo, [1e-9 1e3]);
Kl = dlqr(a,bd,1,Rl); Nbar = (1 - a + bd*Kl)/bd;
Aa = [a 0; -T 1]; Ba = [bd; 0];
qI = fzero(@(q) max(abs(eig(Aa - Ba*dlqr(Aa,Ba,diag([1 10^q]),1e-2)))) - zalvo, [-2 12]);
Klqi = dlqr(Aa,Ba,diag([1 10^qI]),1e-2);
nomes = {'MA','PD','PI','PID','LQR','LQI'};
ctrl  = {[], Cpd, Cpi, Cpid, struct('K',Kl,'N',Nbar), Klqi};

pr.K = 0.163; pr.tau = 0.016;
Tp = 0.11931*9.81*0.050;              % N.m
pr.dA = Tp*Rarm/den;                  % amplitude em rad/s equivalentes (~2,3 rad/s)
cen.tf = 1.5; cen.r = @(t) 20*(t>=0.05) + 10*(t>=0.35);
cen.uMA = @(t) round((cen.r(t) + w_off)/pr.K);   % malha aberta: PWM fixo que daria r

S = cell(1,6);
for c = 1:6, S{c} = simula(nomes{c}, ctrl{c}, pr, cen, T, CPR, w_off); end

fprintf('%-4s %8s %8s %8s %8s %8s\n','','ond_pp','A1','ess','IAE','TV');
L = strings(6,1); M = zeros(6,5);
for c = 1:6
    t = S{c}.t; w = S{c}.w; r = S{c}.r; j = t >= 0.9;
    th = S{c}.th(j); X = [ones(nnz(j),1) sin(th) cos(th)]; cf = X \ w(j);
    M(c,:) = [max(w(j)) - min(w(j)), hypot(cf(2),cf(3)), mean(r(j) - w(j)), ...
              trapz(t, abs(r - w)), sum(abs(diff(S{c}.u)))];
    L(c) = nomes{c};
    fprintf('%-4s %8.2f %8.2f %8.2f %8.2f %8.0f\n', nomes{c}, M(c,:));
end
tab = table(L, M(:,1), M(:,2), M(:,3), M(:,4), M(:,5), 'VariableNames', ...
    {'ctrl','ondulacao_pp','A1','ess','IAE','TV'});
writetable(tab, fullfile(aqui, 'dados_tex', 'ctrl_metricas.csv'));

k = 1:20:numel(S{1}.t);
R = [S{1}.t(k) S{1}.r(k)];
for c = 1:6, R = [R S{c}.w(k)]; end %#ok<AGROW>
f = fopen(fullfile(aqui,'dados_tex','ctrl_resp.dat'),'w');
fprintf(f, 't r MA PD PI PID LQR LQI\n'); fprintf(f, '%.4f %.3f %.3f %.3f %.3f %.3f %.3f %.3f\n', R'); fclose(f);
U = [S{1}.tk S{1}.u S{3}.u S{4}.u S{6}.u S{5}.u];
f = fopen(fullfile(aqui,'dados_tex','ctrl_u.dat'),'w');
fprintf(f, 't MA PI PID LQI LQR\n'); fprintf(f, '%.3f %d %d %d %d %d\n', U'); fclose(f);

kx = 2.416e-4;
fprintf('\n%-4s %8s %8s %8s %8s\n','','ax_rms','ax_pp','ax_1x','ax_resto');
V = zeros(6,4);
for c = 1:6
    S{c}.ax = kx*(S{c}.w.^2.*sin(S{c}.th) + S{c}.wd.*cos(S{c}.th));
    t = S{c}.t; j = t >= 0.9; ax = S{c}.ax(j); th = S{c}.th(j);
    X = [ones(nnz(j),1) sin(th) cos(th)]; cf = X \ ax; resto = ax - X*cf;
    V(c,:) = [rms(ax), max(ax) - min(ax), hypot(cf(2),cf(3)), rms(resto)];
    fprintf('%-4s %8.3f %8.3f %8.3f %8.3f\n', nomes{c}, V(c,:));
end
tabv = table(L, V(:,1), V(:,2), V(:,3), V(:,4), 'VariableNames', ...
    {'ctrl','ax_rms_g','ax_pp_g','ax_1x_g','ax_resto_rms_g'});
writetable(tabv, fullfile(aqui, 'dados_tex', 'ctrl_vib_metricas.csv'));
k = find(S{1}.t >= 0.9 & S{1}.t <= 1.5); k = k(1:5:end);   % 0,5 ms
A = S{1}.t(k);
for c = 1:6, A = [A S{c}.ax(k)]; end %#ok<AGROW>
f = fopen(fullfile(aqui,'dados_tex','ctrl_vib.dat'),'w');
fprintf(f, 't MA PD PI PID LQR LQI\n'); fprintf(f, '%.4f %.4f %.4f %.4f %.4f %.4f %.4f\n', A'); fclose(f);

function S = simula(nome, C, p, cen, T, CPR, w_off)
dt = 1e-4; n = round(cen.tf/dt); m = round(T/dt);
w = 0; th = 0; u = 0; I = 0; z = 0; ePrev = 0; cntPrev = 0;
S.t = zeros(n,1); S.w = S.t; S.r = S.t; S.th = S.t; S.tk = []; S.u = [];
for k = 0:n-1
    t = k*dt;
    if mod(k, m) == 0
        cnt = floor(th*CPR/(2*pi)); wm = (cnt - cntPrev)*2*pi/CPR/T; cntPrev = cnt;
        r = cen.r(t); e = r - wm;
        switch nome
            case 'MA',  v = cen.uMA(t);
            case 'PD',  v = C.Kp*e + C.Kd*(e - ePrev)/T;
            case 'PI',  Inew = I + C.Ki*T*e; v = C.Kp*e + Inew;
            case 'PID', Inew = I + C.Ki*T*e; v = C.Kp*e + Inew + C.Kd*(e - ePrev)/T;
            case 'LQR', v = C.N*r - C.K*wm;
            case 'LQI', znew = z + T*e; v = -C(1)*wm - C(2)*znew;
        end
        us = min(max(v, 0), 255);
        livre = (v == us) || (sign(e) ~= sign(v - us));
        if any(strcmp(nome, {'PI','PID'})) && livre, I = Inew; end

        if strcmp(nome, 'LQI') && livre, z = znew; end
        u = round(us); ePrev = e;
        S.tk(end+1,1) = t; S.u(end+1,1) = u;
    end
    d = p.dA*sin(th);                     % torque do parafuso (rad/s equivalentes)
    wd = (p.K*u - w - w_off*tanh(w/0.3) - d)/p.tau;   % aceleração angular
    w = w + dt*wd;
    th = th + w*dt;
    S.t(k+1) = t; S.w(k+1) = w; S.r(k+1) = cen.r(t); S.th(k+1) = th; S.wd(k+1,1) = wd;
end
end
