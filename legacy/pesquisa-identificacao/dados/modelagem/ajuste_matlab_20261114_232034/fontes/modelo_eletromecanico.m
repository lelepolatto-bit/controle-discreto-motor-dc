function m = modelo_eletromecanico(p, tipo)
% Entrada fisica: Va [V]. Saidas: ia [A], omega_o [rad/s], theta_o [rad].
% Nao aceita automaticamente preliminares nem substitui La desconhecido por 0.
if nargin < 2, tipo = 'completo'; end
assert(p.permitir_parametros_condicionais, ...
    'Preencha parametros rastreaveis e aceite explicitamente as hipoteses.');
v = [p.Ra,p.Ke,p.Kt,p.Jeq,p.beq,p.N];
assert(all(isfinite(v)) && all(v>0),'Parametros fisicos incompletos.');
N=p.N; R=p.Ra; J=p.Jeq; b=p.beq; Ke=p.Ke; Kt=p.Kt;
if strcmp(tipo,'completo')
    assert(isfinite(p.La) && p.La>0,'La nao identificado: modelo completo indisponivel.');
    L=p.La;
    m.Gomega = tf(N*Kt,[L*J,L*b+R*J,R*b+N^2*Ke*Kt]);
    A=[-R/L,-N*Ke/L,0; N*Kt/J,-b/J,0; 0,1,0];
    B=[1/L,0;0,-1/J;0,0];
    m.estados=ss(A,B,eye(3),zeros(3,2));
    m.estados.InputName={'Va','tau_L'};
    m.estados.OutputName={'ia','omega_o','theta_o'};
elseif strcmp(tipo,'reduzido')
    % Eliminacao quase-estatica da corrente: ia=(Va-N*Ke*omega)/R.
    alpha=(b+N^2*Ke*Kt/R)/J;
    beta=N*Kt/(R*J);
    m.Gomega=tf(beta,[1,alpha]);
    m.estados=ss([-alpha,0;1,0],[beta,-1/J;0,0],eye(2),zeros(2,2));
    m.estados.InputName={'Va','tau_L'};
    m.estados.OutputName={'omega_o','theta_o'};
else
    error('Tipo deve ser completo ou reduzido.');
end
m.discreto_ZOH=c2d(m.estados,p.Ts,'zoh');
m.observacao='Modelo condicional informado; validacao requer Va medido, nao PWM convertido por 12/255.';
end
