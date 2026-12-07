% Código recuperado de MOTOR-CC-DOCUMENTO-COMPLETO.pdf. Consulte README.md.
%% Cria o modelo Simulink do sistema completo: sistema_motor.slx
% Motor CC (modelo físico com L, R, ke, kt, b, atrito seco e J), ponte
% PWM, encoder de 1440 contagens/volta, controlador discreto selecionável
% (1=PD 2=PI 3=PID 4=LQR 5=LQI) e degrau de carga.
parametros_motor;
mdl = 'sistema_motor';
if bdIsLoaded(mdl), close_system(mdl, 0); end
new_system(mdl); open_system(mdl);
set_param(mdl, 'Solver','ode23t', 'MaxStep','1e-4', 'StopTime','P.tf', ...
    'PreLoadFcn','parametros_motor', 'InitFcn','parametros_motor');
ab = @(lib, nome, pos, varargin) add_block(lib, [mdl '/' nome], 'Position', pos, varargin{:});
ln = @(sys, a, b) add_line(sys, a, b, 'autorouting', 'smart');

%% Subsistema Motor: entradas PWM e TL; saídas theta, omega, i
m = [mdl '/Motor'];
add_block('simulink/Ports & Subsystems/Subsystem', m, 'Position', [520 170 640 290]);
delete_line(m, 'In1/1', 'Out1/1'); delete_block([m '/In1']); delete_block([m '/Out1']);
mb = @(lib, nome, pos, varargin) add_block(lib, [m '/' nome], 'Position', pos, varargin{:});
mb('simulink/Sources/In1',  'PWM',   [20 50 50 64]);
mb('simulink/Sources/In1',  'TL',    [20 260 50 274], 'Port','2');
mb('simulink/Math Operations/Gain', 'kV', [90 45 130 69], 'Gain','P.kV');
mb('simulink/Math Operations/Sum',  'SomaV', [170 40 190 80], 'Inputs','+--');
mb('simulink/Math Operations/Gain', 'inv_L', [220 45 260 69], 'Gain','1/P.L');
mb('simulink/Continuous/Integrator', 'Int_i', [290 40 320 74]);
mb('simulink/Math Operations/Gain', 'R', [220 110 260 134], 'Gain','P.R', 'Orientation','left');
mb('simulink/Math Operations/Gain', 'kt', [360 45 400 69], 'Gain','P.kt');
mb('simulink/Math Operations/Sum',  'SomaT', [440 40 460 100], 'Inputs','+---');
mb('simulink/Math Operations/Gain', 'inv_J', [490 55 530 79], 'Gain','1/P.J');
mb('simulink/Continuous/Integrator', 'Int_w', [570 50 600 84]);
mb('simulink/Continuous/Integrator', 'Int_th', [680 50 710 84]);
mb('simulink/Math Operations/Gain', 'b', [470 150 510 174], 'Gain','P.b', 'Orientation','left');
mb('simulink/Math Operations/Gain', 'ke', [220 180 260 204], 'Gain','P.ke', 'Orientation','left');
mb('simulink/Math Operations/Gain', 'inv_wTc', [560 210 600 234], 'Gain','1/P.wTc', 'Orientation','left');
mb('simulink/Math Operations/Trigonometric Function', 'tanh', [500 210 530 234], ...
    'Operator','tanh', 'Orientation','left');
mb('simulink/Math Operations/Gain', 'Tc', [430 210 470 234], 'Gain','P.Tc', 'Orientation','left');
mb('simulink/Sinks/Out1', 'theta', [760 60 790 74]);
mb('simulink/Sinks/Out1', 'omega', [760 120 790 134], 'Port','2');
mb('simulink/Sinks/Out1', 'i',     [760 10 790 24],   'Port','3');
L = {'PWM/1','kV/1'; 'kV/1','SomaV/1'; 'SomaV/1','inv_L/1'; 'inv_L/1','Int_i/1';
     'Int_i/1','kt/1'; 'Int_i/1','R/1'; 'R/1','SomaV/2'; 'kt/1','SomaT/1';
     'SomaT/1','inv_J/1'; 'inv_J/1','Int_w/1'; 'Int_w/1','Int_th/1'; 'Int_th/1','theta/1';
     'Int_w/1','omega/1'; 'Int_i/1','i/1'; 'Int_w/1','b/1'; 'b/1','SomaT/2';
     'Int_w/1','ke/1'; 'ke/1','SomaV/3'; 'Int_w/1','inv_wTc/1'; 'inv_wTc/1','tanh/1';
     'tanh/1','Tc/1'; 'Tc/1','SomaT/3'; 'TL/1','SomaT/4'};
for k = 1:size(L,1), ln(m, L{k,1}, L{k,2}); end

%% Subsistema Encoder: theta -> contagens -> velocidade medida (a cada T)
e = [mdl '/Encoder'];
add_block('simulink/Ports & Subsystems/Subsystem', e, 'Position', [700 330 800 380], ...
    'Orientation','left');
delete_line(e, 'In1/1', 'Out1/1'); delete_block([e '/In1']); delete_block([e '/Out1']);
eb = @(lib, nome, pos, varargin) add_block(lib, [e '/' nome], 'Position', pos, varargin{:});
eb('simulink/Sources/In1', 'theta', [20 40 50 54]);
eb('simulink/Math Operations/Gain', 'cont_por_rad', [80 35 130 59], 'Gain','P.CPR/(2*pi)');
eb('simulink/Math Operations/Rounding Function', 'floor', [160 35 190 59], 'Operator','floor');
eb('simulink/Discrete/Zero-Order Hold', 'Amostra', [220 35 250 59], 'SampleTime','P.T');
eb('simulink/Discrete/Difference', 'Delta', [280 35 320 59]);
eb('simulink/Math Operations/Gain', 'rad_s', [350 35 400 59], 'Gain','2*pi/(P.CPR*P.T)');
eb('simulink/Sinks/Out1', 'omega_med', [430 40 460 54]);
E = {'theta/1','cont_por_rad/1'; 'cont_por_rad/1','floor/1'; 'floor/1','Amostra/1';
     'Amostra/1','Delta/1'; 'Delta/1','rad_s/1'; 'rad_s/1','omega_med/1'};
for k = 1:size(E,1), ln(e, E{k,1}, E{k,2}); end

%% Referência, carga e controlador
ab('simulink/Sources/Step', 'Ref1', [40 100 70 130], 'Time','P.t1', 'After','P.r1');
ab('simulink/Sources/Step', 'Ref2', [40 160 70 190], 'Time','P.t2', 'After','P.r2');
ab('simulink/Math Operations/Sum', 'Referencia', [110 130 130 170], 'Inputs','++');
ab('simulink/Discrete/Zero-Order Hold', 'ZOH_r', [170 135 200 165], 'SampleTime','P.T');
ab('simulink/Sources/Step', 'Carga_TL', [400 270 430 300], 'Time','P.tL', 'After','P.TL');
ab('simulink/User-Defined Functions/MATLAB Function', 'Controlador', [270 150 400 230]);
ch = find(sfroot, '-isa','Stateflow.EMChart', 'Path', [mdl '/Controlador']);
ch.Script = strjoin({
 'function u = Controlador(r, wm, ctrl_sel, P)'
 '% Controladores discretos (T = P.T): 1=PD 2=PI 3=PID 4=LQR 5=LQI'
 'persistent I z ePrev'
 'if isempty(I), I = 0; z = 0; ePrev = 0; end'
 'g = P.G(ctrl_sel,:); T = P.T; e = r - wm; Inew = I; znew = z;'
 'switch ctrl_sel'
 '  case 1, v = g(1)*e + g(3)*(e - ePrev)/T;'
 '  case 2, Inew = I + g(2)*T*e; v = g(1)*e + Inew;'
 '  case 3, Inew = I + g(2)*T*e; v = g(1)*e + Inew + g(3)*(e - ePrev)/T;'
 '  case 4, v = g(5)*r - g(4)*wm;'
 '  otherwise, znew = z + T*e; v = -g(6)*wm - g(7)*znew;'
 'end'
 'us = min(max(v, 0), P.umax);           % saturação do PWM'
 'if v == us || sign(e) ~= sign(v - us)  % anti-windup'
 '  I = Inew; z = znew;'
 'end'
 'u = round(us); ePrev = e;'}, newline);
for nm = {'ctrl_sel','P'}
    d = ch.find('-isa','Stateflow.Data','Name',nm{1}); d.Scope = 'Parameter';
end

%% Saídas e ligações
ab('simulink/Sinks/Scope', 'Velocidade', [880 150 910 230], 'NumInputPorts','2');
ab('simulink/Sinks/To Workspace', 'w_out',  [880 250 940 270], 'VariableName','w_sim', 'SaveFormat','Timeseries');
ab('simulink/Sinks/To Workspace', 'u_out',  [440 100 500 120], 'VariableName','u_sim', 'SaveFormat','Timeseries');
ab('simulink/Sinks/To Workspace', 'r_out',  [240 60 300 80],   'VariableName','r_sim', 'SaveFormat','Timeseries');
ab('simulink/Sinks/To Workspace', 'i_out',  [880 300 940 320], 'VariableName','i_sim', 'SaveFormat','Timeseries');
T0 = {'Ref1/1','Referencia/1'; 'Ref2/1','Referencia/2'; 'Referencia/1','ZOH_r/1';
      'ZOH_r/1','Controlador/1'; 'Controlador/1','Motor/1'; 'Carga_TL/1','Motor/2';
      'Motor/1','Encoder/1'; 'Encoder/1','Controlador/2'; 'Motor/2','Velocidade/1';
      'Referencia/1','Velocidade/2'; 'Motor/2','w_out/1'; 'Controlador/1','u_out/1';
      'Referencia/1','r_out/1'; 'Motor/3','i_out/1'};
for k = 1:size(T0,1), ln(mdl, T0{k,1}, T0{k,2}); end
Simulink.BlockDiagram.arrangeSystem(m); Simulink.BlockDiagram.arrangeSystem(e);
Simulink.BlockDiagram.arrangeSystem(mdl);
save_system(mdl); fprintf('Modelo %s.slx criado.\n', mdl);
