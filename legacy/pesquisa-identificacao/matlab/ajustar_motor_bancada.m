function resultado = ajustar_motor_bancada(destino)
% Ajuste OFFLINE, finito, reproduzivel. Nao abre serial nem aciona o motor.
% 4 mapas para ajuste; quinto mapa para selecao; cinco E09 para comparacao.
% E09 ja foi examinado na campanha anterior: nao e nova validacao cega.
p=parametros();
if nargin<1
    destino=fullfile(p.raiz,'dados','modelagem',['ajuste_matlab_',char(datetime('now','Format','yyyyMMdd_HHmmss'))]);
end
assert(~isfolder(destino),'Destino existente: nao sobrescrever resultados.');
mkdir(destino); diary(fullfile(destino,'execucao.txt')); cleanup=onCleanup(@() diary('off')); %#ok<NASGU>
rng(328,'twister');
fprintf('Ajuste offline MATLAB. Faixa PWM64..96; sem medidas novas.\n');
nomes=string(p.resultados.controle_qualidade.selecionadas.E06_E08_E10);
vnomes=string(p.resultados.controle_qualidade.selecionadas.E09);
mapas=cell(5,1); validacao=cell(5,1);
for k=1:5
    mapas{k}=recortar(importar_dados(fullfile(p.campanha,'brutos',nomes(k)),p.CPR));
    validacao{k}=recortar(importar_dados(fullfile(p.campanha,'brutos',vnomes(k)),p.CPR));
end
familias={'linear_1ordem','quadratico_1ordem','quadratico_2ordem','quadratico_histerese'};
historico=repmat(struct('familia','','atraso_ms',0,'parametros_livres',0, ...
    'rmse_ajuste_rpm',0,'rmse_selecao_rpm',0,'avaliacoes',0,'partidas_convergidas',0),16,1);
modelos=cell(16,1); pos=0;
% Limites explicitos: 16 configuracoes x3 partidas x600 avaliacoes no maximo.
opts=optimset('Display','off','MaxIter',350,'MaxFunEvals',600,'TolX',1e-5,'TolFun',1e-6);
for f=1:numel(familias)
    for atraso=0:3
        pos=pos+1;
        [m,info]=otimizar(mapas(1:4),familias{f},atraso,3,opts,[]);
        modelos{pos}=m;
        tr=avaliar_conjunto(m,mapas(1:4)); sel=avaliar_conjunto(m,mapas(5));
        historico(pos)=struct('familia',familias{f},'atraso_ms',10*atraso, ...
            'parametros_livres',info.nparam,'rmse_ajuste_rpm',tr.rmse_medio, ...
            'rmse_selecao_rpm',sel.rmse_medio,'avaliacoes',info.avaliacoes, ...
            'partidas_convergidas',info.convergidas); %#ok<AGROW>
        fprintf('%2d/16 %-24s atraso=%2dms ajuste=%.4f selecao=%.4f RPM\n', ...
            pos,familias{f},10*atraso,tr.rmse_medio,sel.rmse_medio);
    end
end
% Dentro de cada familia, atraso escolhido SOMENTE pelo mapa de selecao.
best=zeros(4,1);
for f=1:4
    ix=(f-1)*4+(1:4); [~,j]=min([historico(ix).rmse_selecao_rpm]); best(f)=ix(j);
end
% Validacao cruzada por ARQUIVO, nao por amostras embaralhadas.
cv=zeros(4,5); cvmodelos=cell(4,5);
for f=1:4
    base=modelos{best(f)};
    for hold=1:5
        train=mapas(setdiff(1:5,hold));
        [m,~]=otimizar(train,base.familia,base.atraso_amostras,1,opts,base);
        cvmodelos{f,hold}=m;
        r=avaliar_conjunto(m,mapas(hold)); cv(f,hold)=r.rmse_medio;
    end
    fprintf('CV %-24s RMSE=%.4f +/- %.4f RPM\n',base.familia,mean(cv(f,:)),std(cv(f,:)));
end
% Regra de uma SE: se diferenca for pequena, conservar menos parametros.
% A selecao de atraso precedente viu os mapas: CV e diagnostico interno,
% nao estimativa externa livre de todo vies de selecao.
means=mean(cv,2); [~,mincv]=min(means);
limiar=means(mincv)+std(cv(mincv,:))/sqrt(5);
elegiveis=find(means<=limiar);
complexidade=arrayfun(@(f) historico(best(f)).parametros_livres,elegiveis);
[~,ordem]=sortrows([complexidade(:),means(elegiveis)],[1,2]);
escolha=elegiveis(ordem(1)); escolhido=modelos{best(escolha)};
[final,info_final]=otimizar(mapas,escolhido.familia,escolhido.atraso_amostras,3,opts,escolhido);
treino=avaliar_conjunto(final,mapas); avaliacao=avaliar_conjunto(final,validacao);
% Referencia anterior congelada e mesmos recortes, sem reajustar E09.
old=p.empirico;
referencia=struct('familia','referencia_anterior','rpm80',80*old.gain_rpm_saida_por_pwm+old.bias_rpm_saida, ...
    'ganho_por_16pwm',16*old.gain_rpm_saida_por_pwm,'curvatura_rpm',0,'histerese_rpm',0, ...
    'tau1_s',old.tau_s,'tau2_s',0,'atraso_amostras',old.atraso_efetivo_amostras);
ref=avaliar_conjunto(referencia,validacao);
% Comparacao E09 de TODOS os candidatos, congelados no ajuste inicial.
comparacoes=repmat(struct('familia','','atraso_ms',0,'RMSE_E09_rpm',0,'FIT_E09_percent',0),16,1);
for j=1:16
    z=avaliar_conjunto(modelos{j},validacao);
    comparacoes(j)=struct('familia',modelos{j}.familia,'atraso_ms',10*modelos{j}.atraso_amostras, ...
        'RMSE_E09_rpm',z.rmse_medio,'FIT_E09_percent',mean(z.tabela.FIT_percent)); %#ok<AGROW>
end
% Linearizacao no PWM80, SI. Nao e a FT fisica Va->omega.
K=final.ganho_por_16pwm/16*2*pi/60;
den=[final.tau1_s,1];
if final.tau2_s>0, den=conv(den,[final.tau2_s,1]); end
G=tf(K,den,'InputDelay',final.atraso_amostras*.01); Gz=c2d(G,.01,'zoh');
G.InputName='Delta_PWM'; G.OutputName='Delta_omega_o';
resultado=struct('data_utc',char(datetime('now','TimeZone','UTC')), ...
    'versao_matlab',version,'metodo','fminsearch multistart limitado; selecao por arquivo; regra de uma SE', ...
    'faixa_pwm',[64,96],'Ts_s',.01,'normalizacao_rpm',54.07593591959658, ...
    'modelo',final,'otimizacao_final',info_final,'historico',historico,'candidatos',{modelos}, ...
    'cv_RMSE_rpm',cv,'cv_modelos',{cvmodelos},'limiar_uma_SE',limiar, ...
    'ajuste',treino,'avaliacao_E09',avaliacao,'referencia_E09',ref, ...
    'comparacao_candidatos_E09',comparacoes,'arquivos_ajuste',nomes, ...
    'arquivos_avaliacao',vnomes,'diretorio',destino);
resultado.aviso=['Parametros fenomenologicos PWM->RPM. Sem Va sincronizado e corrente calibrada, ' ...
    'nao identificam Ra,La,Ke,Kt,J,b individualmente. E09 reutilizado: nova validacao cega pendente.'];
save(fullfile(destino,'modelo_ajustado.mat'),'resultado','G','Gz');
fid=fopen(fullfile(destino,'resultados.json'),'w');
assert(fid>=0); fwrite(fid,jsonencode(resultado,PrettyPrint=true),'char'); fclose(fid);
writetable(struct2table(historico),fullfile(destino,'busca_modelos.csv'));
writetable(struct2table(vertcat(modelos{:})),fullfile(destino,'parametros_todos_candidatos.csv'));
writetable(avaliacao.tabela,fullfile(destino,'avaliacao_E09.csv'));
writetable(struct2table(comparacoes),fullfile(destino,'comparacao_candidatos_E09.csv'));
writetable(array2table(cv,'VariableNames',cellstr("rep"+(1:5)),'RowNames',familias), ...
    fullfile(destino,'validacao_cruzada.csv'),'WriteRowNames',true);
graficos(final,validacao,destino);
relatorio(resultado,G,Gz,destino);
fprintf('\nMODELO SELECIONADO: %s\n',final.familia); disp(final);
fprintf('E09: novo RMSE %.6f; anterior %.6f RPM\n',avaliacao.rmse_medio,ref.rmse_medio);
fprintf('Saida: %s\n',destino);
end

function d=recortar(d)
first=find(d.u>0,1); assert(~isempty(first),'Sem trecho acionado.');
stop=find(d.u(first:end)==0,1); assert(~isempty(stop),'Trecho sem STOP.');
last=first+stop-2; ix=(first:last)'; ix=ix(d.t(ix)>=d.t(first)+1);
d.t=d.t(ix); d.u=d.u(ix); d.y=d.rpm(ix);
assert(all(d.u>=64 & d.u<=96) && all(d.y>0),'Fora da regiao de giro continuo.');
assert(max(abs(diff(d.t)-.01))<1e-6,'Nao interpolar lacunas.');
d.y0=mean(d.y(1:30));
end

function [best,info]=otimizar(dados,familia,atraso,nstarts,opts,initial)
nparam=3+~strcmp(familia,'linear_1ordem')+strcmp(familia,'quadratico_2ordem')+strcmp(familia,'quadratico_histerese');
x0=[130,27,log(.06)];
if nparam>=4, x0(4)=atanh(-3.5/(.45*27)); end
if nparam>=5, x0(5)=0; end
if ~isempty(initial)
    x0(1:3)=[initial.rpm80,initial.ganho_por_16pwm,log(initial.tau1_s)];
    if nparam>=4, x0(4)=atanh(max(-.99,min(.99,initial.curvatura_rpm/(.45*initial.ganho_por_16pwm)))); end
    if strcmp(familia,'quadratico_2ordem'), r=initial.tau2_s/initial.tau1_s; x0(5)=log((r-.02)/(.95-r)); end
    if strcmp(familia,'quadratico_histerese'), x0(5)=atanh(max(-.99,min(.99,initial.histerese_rpm/15))); end
end
bestcost=Inf; total=0; converged=0;
runs=repmat(struct('custo_mse',0,'exitflag',0,'avaliacoes',0),nstarts,1);
for s=1:nstarts
    x=x0;
    if s>1
        x(1)=x(1)+4*randn; x(2)=x(2)+3*randn; x(3)=log(.015+.13*rand);
        if nparam>=4, x(4)=randn*.6; end
        if nparam>=5, x(5)=randn; end
    end
    [z,cost,flag,out]=fminsearch(@loss,x,opts);
    total=total+out.funcCount; converged=converged+(flag>0);
    runs(s)=struct('custo_mse',cost,'exitflag',flag,'avaliacoes',out.funcCount); %#ok<AGROW>
    if cost<bestcost, bestcost=cost; best=decodificar(z,familia,atraso); end
end
info=struct('nparam',nparam,'avaliacoes',total,'convergidas',converged,'partidas',runs,'custo_mse',bestcost);
    function cost=loss(x)
        if any(~isfinite(x)) || x(1)<60 || x(1)>220 || x(2)<5 || x(2)>80 || x(3)<log(.002) || x(3)>log(.5)
            cost=1e12+sum(min(abs(x),1e6).^2); return;
        end
        m=decodificar(x,familia,atraso); err=zeros(numel(dados),1);
        for i=1:numel(dados)
            d=dados{i}; pred=prever_motor_ajustado(m,d.u,d.y0,.01); err(i)=mean((d.y-pred).^2);
        end
        cost=mean(err);
    end
end

function m=decodificar(x,familia,atraso)
m=struct('familia',familia,'rpm80',x(1),'ganho_por_16pwm',x(2), ...
    'tau1_s',exp(x(3)),'curvatura_rpm',0,'tau2_s',0,'histerese_rpm',0,'atraso_amostras',atraso);
if ~strcmp(familia,'linear_1ordem'), m.curvatura_rpm=.45*x(2)*tanh(x(4)); end
if strcmp(familia,'quadratico_2ordem'), m.tau2_s=m.tau1_s*(.02+.93/(1+exp(-x(5)))); end
if strcmp(familia,'quadratico_histerese'), m.histerese_rpm=15*tanh(x(5)); end
end

function a=avaliar_conjunto(m,dados)
rows=zeros(numel(dados),8);
for k=1:numel(dados)
    d=dados{k}; y=prever_motor_ajustado(m,d.u,d.y0,.01); e=d.y-y;
    changes=[1;find(diff(d.u)~=0)+1]; age=zeros(size(d.u));
    for j=1:numel(changes)
        last=numel(d.u); if j<numel(changes), last=changes(j+1)-1; end
        age(changes(j):last)=d.t(changes(j):last)-d.t(changes(j));
    end
    transient=age<.3; steady=age>=1;
    cc=corrcoef(e(1:end-1),e(2:end));
    rows(k,:)=[k,sqrt(mean(e.^2)),100*(1-norm(e)/norm(d.y-mean(d.y))),mean(e), ...
        sqrt(mean(e(transient).^2)),sqrt(mean(e(steady).^2)),cc(1,2),100*sqrt(mean(e.^2))/54.07593591959658];
end
a.tabela=array2table(rows,'VariableNames',{'Repeticao','RMSE_RPM','FIT_percent','Erro_medio_RPM', ...
    'RMSE_transitorio_RPM','RMSE_estacionario_RPM','ACF_erro_lag1','RMSE_percent_span_fixo'});
a.rmse_medio=mean(rows(:,2)); a.rmse_desvio=std(rows(:,2));
end

function graficos(m,dados,destino)
fig=figure('Visible','off','Color','w');
if isprop(fig,'Theme'), fig.Theme='light'; end
tiledlayout(5,1,'TileSpacing','compact');
for k=1:5
    d=dados{k}; pred=prever_motor_ajustado(m,d.u,d.y0,.01);
    nexttile; yyaxis left; plot(d.t,d.y,'Color',[.55,.55,.55]); hold on; plot(d.t,pred,'Color',[.0,.25,.75],'LineWidth',1.2);
    ylabel('RPM saida'); yyaxis right; stairs(d.t,d.u,'Color',[.8,.3,.1]); ylabel('PWM'); grid on;
    title(sprintf('E09 %d — %s',k,m.familia),'Interpreter','none');
    if k==1, legend('Medido','Modelo','PWM','Location','eastoutside'); end
end
xlabel('Tempo (s)'); fig.Position=[50,50,1200,1500];
exportgraphics(fig,fullfile(destino,'comparacao_cinco_ensaios.png'),'Resolution',170); close(fig);
fig=figure('Visible','off','Color','w');
if isprop(fig,'Theme'), fig.Theme='light'; end
tiledlayout(2,1); d=dados{1}; pred=prever_motor_ajustado(m,d.u,d.y0,.01);
change=find(diff(d.u)~=0,1)+1; ix=d.t>=d.t(change)-.15 & d.t<=d.t(change)+.5;
nexttile; yyaxis left; plot(d.t(ix),d.y(ix),'o-','Color',[0,.3,.7]); hold on;
plot(d.t(ix),pred(ix),'-','Color',[.7,.05,.15],'LineWidth',1.6); ylabel('RPM saida');
yyaxis right; stairs(d.t(ix),d.u(ix),'Color',[.85,.35,0]); ylabel('PWM'); grid on;
legend('Medido','Modelo','PWM','Location','best'); title('Transitorio: amostras reais de 10ms');
nexttile; plot(d.t,d.y-pred); xlabel('Tempo (s)'); ylabel('Erro RPM'); grid on;
exportgraphics(fig,fullfile(destino,'transitorio_e_residuos.png'),'Resolution',170); close(fig);
end

function relatorio(r,G,Gz,destino)
f=fopen(fullfile(destino,'RELATORIO_AJUSTE.md'),'w'); assert(f>=0); c=onCleanup(@() fclose(f)); %#ok<NASGU>
m=r.modelo;
fprintf(f,'# Ajuste MATLAB aos dados da bancada\n\n');
fprintf(f,'Analise offline, sem acionamento. Dez arquivos reais selecionados pela campanha; dados brutos preservados.\n\n');
fprintf(f,'Quatro familias, quatro atrasos (0/10/20/30ms), tres partidas por configuracao, maximo600 avaliacoes por partida. Depois20 ajustes de validacao cruzada e tres partidas finais. Semente328. Parada por convergencia ou limite de iteracoes; nenhum ciclo ilimitado.\n\n');
fprintf(f,'Os quatro primeiros mapas ajustam; o quinto seleciona o atraso. CV por arquivo compara familias; regra de uma SE prefere a mais simples. A selecao precedente usa os mesmos mapas: CV e diagnostico interno. E09 nao e usado na otimizacao nem na escolha; ja foi visto historicamente e nao constitui nova validacao cega.\n\n');
fprintf(f,'Modelo escolhido: **%s**, PWM64..96, giro positivo continuo. Exclui partida/parada e primeiro segundo. Saida RPM no eixo apos reducao.\n\n',m.familia);
fprintf(f,'q=(PWM-80)/16; equilibrio=rpm80+ganho*q+curvatura*q^2+histerese*sentido_do_ultimo_degrau. A media temporal do encoder e incluida exatamente na simulacao.\n\n');
fprintf(f,'| Coeficiente | Valor | Unidade |\n|---|---:|---|\n');
fprintf(f,'| rpm80 | %.10g | RPM |\n| ganho por16PWM | %.10g | RPM |\n| curvatura | %.10g | RPM |\n| histerese | %.10g | RPM |\n| tau1 | %.10g | s |\n| tau2 | %.10g | s |\n| atraso selecionado | %.10g | s |\n\n',m.rpm80,m.ganho_por_16pwm,m.curvatura_rpm,m.histerese_rpm,m.tau1_s,m.tau2_s,m.atraso_amostras*.01);
fprintf(f,'| Avaliacao E09 | Modelo anterior | Modelo novo |\n|---|---:|---:|\n| RMSE medio RPM | %.5f | %.5f |\n| FIT medio %% | %.5f | %.5f |\n\n',r.referencia_E09.rmse_medio,r.avaliacao_E09.rmse_medio,mean(r.referencia_E09.tabela.FIT_percent),mean(r.avaliacao_E09.tabela.FIT_percent));
fprintf(f,'Normalizacao fixa=54,07594RPM (span do modelo anterior entre64e96), comum a todos candidatos. Novo erro normalizado medio=%.4f%%. Meta5%% atingida: %s.\n\n',100*r.avaliacao_E09.rmse_medio/r.normalizacao_rpm,string(100*r.avaliacao_E09.rmse_medio/r.normalizacao_rpm<5));
fprintf(f,'Linearizacao local no PWM80: entrada Delta_PWM, saida Delta_omega_o [rad/s]. Nao e Va->omega e nao fornece constantes fisicas independentes. G e Gz salvos no MAT descrevem velocidade instantanea latente; a previsao comparada com encoder inclui adicionalmente a media em cada janela de10ms.\n\n');
fprintf(f,'```matlab\nK_SI = %.12g;\ntau1 = %.12g;\ntau2 = %.12g;\natraso = %.12g;\nG = tf(K_SI,[tau1,1],InputDelay=atraso);\nif tau2>0, G = G*tf(1,[tau2,1]); end\nGz = c2d(G,0.01,''zoh'');\n```\n\n',m.ganho_por_16pwm/16*2*pi/60,m.tau1_s,m.tau2_s,m.atraso_amostras*.01);
fprintf(f,'Atraso e constante de tempo sao correlacionados. A grade de10ms nao permite tratar20ms ou tau com muitas casas decimais como precisao fisica. As casas adicionais no JSON permitem reproduzir calculos.\n\n');
cv=r.cv_modelos(strcmp({'linear_1ordem','quadratico_1ordem','quadratico_2ordem','quadratico_histerese'},m.familia),:);
fprintf(f,'| Coeficiente da familia escolhida | Minimo entre folds | Maximo entre folds |\n|---|---:|---:|\n');
for key={'rpm80','ganho_por_16pwm','tau1_s','curvatura_rpm'}
    values=cellfun(@(x) x.(key{1}),cv);
    fprintf(f,'| %s | %.8g | %.8g |\n',key{1},min(values),max(values));
end
fprintf(f,'\n');
fprintf(f,'Dispersao dos parametros entre folds: os valores completos estao em resultados.json/cv_modelos. Nao interpretar essa dispersao como incerteza metrologica nem como IC95: folds compartilham dados. Ra/La/Ke/Kt/J/b nao foram preenchidos artificialmente.\n\n');
fprintf(f,'O melhor RMSE de E09 entre candidatos e apenas comparacao exploratoria. Escolhe-lo por E09 exigiria uma nova bateria independente para avaliar a escolha. O modelo principal conserva a regra estabelecida usando mapas.\n\n');
[valor,idx]=min([r.comparacao_candidatos_E09.RMSE_E09_rpm]);
fprintf(f,'Menor RMSE exploratorio entre16 candidatos: %.6fRPM (%s, atraso%dms, ajustado nos primeiros quatro mapas). Parametros completos preservados em parametros_todos_candidatos.csv, resultados.json/candidatos e MAT. Diferenca pequena para o principal nao comprova superioridade fora destes dados.\n\n',valor,r.candidatos{idx}.familia,10*r.candidatos{idx}.atraso_amostras);
fprintf(f,'Reproducao: addpath(''matlab''); testar_ajuste_motor; r=ajustar_motor_bancada;\n\n');
fprintf(f,'Referencias: [MathWorks: validacao de modelos](https://www.mathworks.com/help/ident/ug/validating-models-after-estimation.html) e [fminsearch](https://www.mathworks.com/help/matlab/ref/fminsearch.html).\n\n');
fprintf(f,'![Cinco ensaios](comparacao_cinco_ensaios.png)\n\n![Transitorio e residuos](transitorio_e_residuos.png)\n');
end
