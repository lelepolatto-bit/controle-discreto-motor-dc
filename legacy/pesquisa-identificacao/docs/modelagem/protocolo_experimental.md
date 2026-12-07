# Protocolo e plano dos ensaios

## Modos e rastreabilidade

Analise: audit_campaign.py e campaign_results.py leem arquivos, sem serial.
Diagnostico: campaign_idle.py envia somente STOP/STATUS/DIAG/DISCONNECT.
Experimento: campaign_motion.py exige flag --autorizar-acionamento e autorizacao
especifica registrada. Nao modifica firmware e limita envios a PWM96.

Estado inicial: fontes, arquivos e ZIPs foram inventariados e protegidos por
hash. A Flash foi lida e comparada sem upload. Cada ensaio novo usa nome novo,
calibracao fixa, data, alvo, PWM reportado, eventos, perfil e verificacao de
PWM zero. Campos desconhecidos de instrumento ou protecao ficam desconhecidos,
nao preenchidos com declaracoes falsas.

## Plano autorizado de cinco repeticoes

| Experimento | Execucao com a bancada atual | Repeticoes / criterio |
|---|---|---|
| E01 | Repouso por 30 s, ADC e encoder, 100 Hz | Cinco arquivos; caracterizacao do canal, nao calibracao independente |
| E02 | Giro manual conhecido com acionamento desabilitado | Intervencao pendente; nao comandar uma volta contando o proprio encoder como validacao circular |
| E03 | Offset por sessao e ruido; S=0,100 V/A nominal | Cinco zeros; ganho pendente de referencia apropriada |
| E04 | Motor isolado, pontas e resistencia em posicoes diferentes | Manual pendente; nao repetir leituras inventadas de 1,35/0,1 |
| E05 | Tensao diferencial anotada com instrumento identificado e adequacao PWM | Manual pendente; 10,3 V historicos nao extrapolados |
| E06 | Patamares 64/80/96, subida, descida e repeticoes | Cinco ensaios; medias apos 1 s inicial excluido |
| E07 | Pulsos de partida 32..60 com pausas; manutencao descendente 64..32 | Cinco sequencias; partida sem movimento limitada a 700 ms por tentativa |
| E08 | Degraus entre 64/80/96 na primeira parte dos mapas | Cinco ensaios de ajuste; sao os mesmos arquivos E06, nao contados como dez experimentos independentes |
| E09 | Sequencia independente 64/88/72/96/80/64 | Cinco arquivos reservados; nao reestimar com eles |
| E10 | STOP apos 64/80/96 nos mapas | Cinco repeticoes por velocidade; eletrica da parada ainda condiciona b/J |
| E11 | Regressao de Va-Ra*I sobre N*omega em pontos manuais correspondentes | Nao disponivel sem Va novo e Ra conferido |
| E12 | Kt=Ke em SI no modelo ideal | Derivado, nao medido cinco vezes independentemente |
| E13 | Integral e trajetoria, por repeticao e janela | Avaliar estabilidade e condicionamento; nao escolher J so pelo menor erro |
| E14 | Mesma bancada com e sem disco | Operador deve desmontar desenergizado; ainda nao executado |
| La | Transitorio eletrico rapido | Indisponivel; sem bloqueio ou curto-circuito |

Nos mapas, cada etapa dura aproximadamente 5 s. As primeiras cinco etapas
em movimento formam o ajuste 64->80->96->80->64; os outros trechos permitem
repetibilidade e desaceleracao. As partidas para velocidades maiores passam
antes por 64, sem saltar de zero diretamente a PWM96. O limiar usa pulsos curtos,
pausas e uma rampa descendente, nao os 5 s padrao do sequenciador base.
As duracoes efetivas constam dos eventos e do relogio do Arduino.

Limites do coletor: corrente indicada absoluta 1,25 A, velocidade do motor
1500 RPM, dt maximo 30 ms, sem movimento por 2 s dentro de um patamar; tentativas curtas terminam antes.
Nenhum limite sera elevado para concluir. Sensor nao calibrado nao equivale
a protecao eletrica independente. O operador informou ausencia dessa protecao;
a execucao reduzida ocorre sob sua autorizacao expressa, sem apresentar a
condicao como protecao existente ou certificacao de seguranca.

## Analise e incerteza

Reservar ensaios inteiros, nao amostras aleatorias consecutivas. Ajustar o
modelo conjunto so nos cinco mapas; comparar candidatos sem/ com atraso a
partir do ajuste. Avaliar os cinco E09 com parametros congelados. Se a
validacao for usada para escolher um novo modelo, reservar um terceiro conjunto
novo antes de declarar validacao final cega.

Relatar RMSE, FIT e erro normalizado com escala explicita. A meta futura de
5% deve usar amplitude de velocidades estacionarias previamente definida;
na auditoria historica, a escala retrospectiva foi K*(160-96)=68,76 RPM, e o
RMSE normalizado foi 10,85%, nao menor que 5%. Nao mudar a escala para aprovar.

Com cinco medias por condicao, IC95 parcial da media = media +/-
t_(0,975;4)*sd_entre_repeticoes/sqrt(5). E uma avaliacao de repetibilidade,
condicional a comparabilidade/independencia; nao inclui ganho do sensor,
multimetro, Ra, N, CPR, temperatura ou erro estrutural. Nao tratar todos os
pontos correlacionados como repeticoes independentes para estreitar o IC.

Para Ke, propagar `u_c^2=g*Sigma*g'` de [Va,Ra,I,N,omega], incluindo correlacoes.
Sem especificacoes e calibracao nao ha incerteza total numerica defensavel.
Fazer sensibilidade de J/b a Kt, offset/ganho de corrente e janelas antes de
chamar os parametros de identificados.

## Reproduzir

```bash
python -m pip install -r dashboard/requirements-research.txt
python dashboard/audit_campaign.py --saida dados/nova_auditoria --stl /caminho/disco.stl
python dashboard/campaign_idle.py --saida dados/nova_campanha/brutos
```

O modo de movimento precisa da verificacao previa de firmware no diretorio
metadados/identidade_firmware.json e dos requisitos da campanha, alem da flag
explicita. Os perfis existentes nao sao uma autorizacao permanente para outras
montagens. A etapa manual deve impedir mudanca de ligacoes energizadas.

Nenhum controle PI/PID, LQR ou LQG foi implementado nesta campanha.

## Referencias primarias consultadas

- [ST L298](https://www.st.com/resource/en/datasheet/l298.pdf): tabela de Enable baixo e quedas na ponte.
- [Allegro ACS712](https://www.allegromicro.com/-/media/files/datasheets/acs712-datasheet.pdf): sensibilidade e filtro; a placa montada nao foi caracterizada por esse datasheet.
- [Microchip ATmega328P](https://ww1.microchip.com/downloads/en/DeviceDoc/Atmel-7810-Automotive-Microcontrollers-ATmega328P_Datasheet.pdf): ADC, interrupcoes, timers e watchdog.
- [MathWorks DC Motor](https://www.mathworks.com/help/simscape-electrical/ref/dcmotor.html): modelo eletromecanico e hipotese ideal Ke/Kt.
- [Michigan CTMS Motor Speed](https://ctms.engin.umich.edu/CTMS/?example=MotorSpeed&section=SystemModeling): convencoes do modelo de velocidade; nenhum valor do exemplo foi usado como medicao.
- [MathWorks resid](https://www.mathworks.com/help/ident/ref/resid.html): analise de residuos; erros de simulacao livre aqui nao sao automaticamente inovacoes de um preditor.
- [NIST TN1297](https://www.nist.gov/pml/nist-technical-note-1297): incertezas de tipo A/B, combinacao e relato.


## Controle de qualidade adicional durante esta execucao

Duas sequencias adquiridas apresentaram PWM zero nao previsto em meio ao
patamar. Foram preservadas em quarentena e substituidas por rep06, sem alterar
os limites de corrente/velocidade/PWM. A versao posterior do coletor interrompe
se o PWM aplicado divergir do alvo apos 150 ms; isso detecta uma condicao que
o sequenciador anterior nao rejeitava. A causa das interrupcoes nao foi provada.
A selecao final exige igualdade entre toda a sequencia observada e a planejada,
parada final verificada e status de aquisicao completo, antes de calcular o ajuste.

Os cinco primeiros registros aprovados de cada perfil foram selecionados sem
consultar sua qualidade de ajuste. A validacao numerica nao foi usada para
escolher quais repeticoes conservar. Os dados invalidados permanecem acessiveis.
