function p = parametros()
% Parametros rastreaveis. Desconhecidos NAO sao preenchidos para montar uma FT.
raiz = fileparts(fileparts(mfilename('fullpath')));
p.raiz = raiz;
p.campanha = fullfile(raiz,'dados','identificacao','campanha_20261114_auditoria');
p.resultados = jsondecode(fileread(fullfile(p.campanha,'processados','repeticoes5','resultados.json')));
p.empirico = p.resultados.modelo_conjunto;
p.N = 6;                       % Informado; ainda nao verificado mecanicamente.
p.CPR = 1440;                  % Configurado; teste manual conhecido pendente.
p.Ts = 0.01;
p.Ra = NaN; p.La = NaN; p.Ke = NaN; p.Kt = NaN;
p.Jeq = NaN; p.beq = NaN; p.tau_c = NaN;
p.preliminares.Ra_multimetro_ohm = 1.35;
p.preliminares.R_pontas_ohm = 0.10;
p.preliminares.Ra_corrigida_condicional_ohm = 1.25;
p.preliminares.Ke_historico_condicional = 0.046061770647127395;
p.preliminares.Kt_derivado_ideal = p.preliminares.Ke_historico_condicional;
p.preliminares.Jd_solido_z_origem = 1.241620060335164e-4;
p.permitir_parametros_condicionais = false;
p.observacao = 'NaN indica parametro fisico nao confirmado; valor preliminar nao e medicao nova.';
end
