function T = comparar_modelos()
% Valida candidatos congelados em cinco experimentos novos, sem reajuste.
p=parametros(); linhas=[];
for c=1:numel(p.empirico.candidatos_so_ajuste)
    m=identificar_planta(p,c);
    for rep=1:5
        nomes=string(p.resultados.controle_qualidade.selecionadas.E09);
        arquivo=fullfile(p.campanha,'brutos',nomes(rep));
        d=importar_dados(arquivo,p.CPR); r=validar_planta(m,d);
        linhas=[linhas; c,rep,m.delay,r.RMSE_rpm,r.FIT]; %#ok<AGROW>
    end
end
T=array2table(linhas,'VariableNames',{'Candidato','Repeticao','Atraso_s','RMSE_RPM','FIT_percent'});
disp(T);
% Os dados de validacao avaliam os candidatos. Se usados para escolher/reajustar
% um modelo, reservar uma nova terceira bateria para validacao final cega.
end
