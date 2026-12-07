addpath('/home/diogohantke/Documentos/PlatformIO/Projects/motor_controle/controle_discreto/matlab');
p=parametros();m=identificar_planta(p);
R=zeros(5,4);
for rep=1:5
    nomes=string(p.resultados.controle_qualidade.selecionadas.E09);
    d=importar_dados(fullfile(p.campanha,'brutos',nomes(rep)),p.CPR);
    if rep==1
        r=validar_planta(m,d,fullfile(p.campanha,'graficos','validacao_matlab.png'));
    else
        r=validar_planta(m,d);
    end
    ref=p.resultados.validacao(rep);
    assert(abs(r.RMSE_rpm-ref.rmse_rpm_saida)<1e-7,'MATLAB/Python divergem.');
    assert(abs(r.FIT-ref.fit_nrmse_percent)<1e-7,'FIT diverge.');
    R(rep,:)=[rep,r.RMSE_rpm,r.FIT,r.erro_medio_rpm];
end
out=fullfile(p.campanha,'processados','repeticoes5');
T=array2table(R,'VariableNames',{'Repeticao','RMSE_RPM','FIT_percent','ErroMedio_RPM'});
writetable(T,fullfile(out,'validacao_matlab.csv'));
disp(T);
blocked=false;
try
    modelo_eletromecanico(p);
catch err
    blocked=contains(err.message,'Preencha parametros');
end
assert(blocked,'Modelo fisico sem parametros deveria ser bloqueado.');
% Verificacao algebrica SOMENTE com parametros sinteticos, nao do motor.
sintetico=p;sintetico.permitir_parametros_condicionais=true;
sintetico.Ra=1;sintetico.La=.1;sintetico.Ke=.02;sintetico.Kt=.02;
sintetico.Jeq=.01;sintetico.beq=.1;
f=modelo_eletromecanico(sintetico);
w=logspace(-2,2,30);
assert(max(abs(squeeze(freqresp(f.Gomega,w))-squeeze(freqresp(f.estados(2,1),w))))<1e-10);
assert(all(abs(eig(f.discreto_ZOH.A))<=1+1e-10));
Cmp=comparar_modelos();
writetable(Cmp,fullfile(out,'comparacao_candidatos_matlab.csv'));
fid=fopen(fullfile(out,'verificacao_matlab.txt'),'w');
fprintf(fid,'MATLAB %s\nCinco validacoes conferem com Python ate 1e-7.\n',version);
fprintf(fid,'Modelo fisico desconhecido bloqueado. Algebra e ZOH testados com parametros SINTETICOS.\n');
fclose(fid);
disp('VERIFICACAO MATLAB CONCLUIDA.');
