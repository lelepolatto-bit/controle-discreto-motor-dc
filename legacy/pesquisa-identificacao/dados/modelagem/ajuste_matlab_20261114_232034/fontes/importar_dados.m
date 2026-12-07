function d = importar_dados(arquivo, CPR)
% Importa um CSV real. Corrente vazia permanece NaN; nao e substituida por zero.
if nargin < 2, CPR = 1440; end
T = readtable(arquivo,'VariableNamingRule','preserve');
necessarios = {'tempo_s','pwm_aplicado','velocidade_rpm','encoder_contagens'};
assert(all(ismember(necessarios,T.Properties.VariableNames)),'Colunas ausentes.');
d.t = T.tempo_s;
assert(all(isfinite(d.t)) && all(diff(d.t)>0),'Tempo deve ser crescente.');
d.u = T.pwm_aplicado;
d.rpm = T.velocidade_rpm;
d.omega = d.rpm*2*pi/60;
n = T.encoder_contagens;
dn = mod(diff(n)+2^31,2^32)-2^31;
nContinuo = [n(1);n(1)+cumsum(dn)];
d.theta = nContinuo*2*pi/CPR;
if ismember('corrente_a',T.Properties.VariableNames)
    d.i = T.corrente_a;
else
    d.i = nan(size(d.t));
end
d.CSV = arquivo;
d.tabela = T;
end
