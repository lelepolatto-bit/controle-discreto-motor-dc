# Tabela de parametros e medicoes — campanha com cinco repeticoes

**Nao e possivel garantir exatidao fisica apenas repetindo cinco vezes.**
As repeticoes permitem avaliar dispersao e repetibilidade; ganho do sensor,
multimetro, Ra, temperatura, N e CPR ainda possuem limitacoes nao quantificadas.
Valores desconhecidos nao foram inventados.

## Tabela solicitada

| Parametro | Valor | Unidade | Metodo | Incerteza | Status |
|---|---|---|---|---|---|
| Ra | 1.35 | ohm | Multimetro, leitura anterior | Nao quantificada; instrumento/temperatura desconhecidos | Medido antes; provisorio, sem cinco leituras novas |
| Ra_corr_condicional | 1.25 | ohm | 1,35 menos aproximadamente 0,10 das pontas | Nao elimina escovas/contatos nem erros do instrumento | Correcao hipotetica; nao novo Ra confirmado |
| La | Nao identificado | H | Transitorio eletrico nao resolvido | Indisponivel | Nao preencher para construir a FT |
| Ke | 0.04606177 | V.s/rad | Calculo historico com Va manual, Ra preliminar e corrente nominal | Nao quantificada; nao houve Va multiponto novo | Estimativa historica condicional, nao cinco medicoes novas |
| Kt | 0.04606177 | N.m/A | Igualdade numerica SI com Ke no modelo ideal | Herda as limitacoes de Ke | Derivado; torque nao medido independentemente |
| Jd_geometrico_z_origem | 0.000124162006 | kg.m2 | STL, mm assumidos, densidade hipotetica 1240 kg/m3 | Massa real, preenchimento e eixo de montagem desconhecidos | Geometrico solido; nao Jeq nem inercia real pesada |
| Jeq | Nao confirmado | kg.m2 | 15 ajustes integrais e cinco ajustes de trajetoria | Divergencia entre metodos; escala depende de Kt/corrente | Nao identificado fisicamente com robustez |
| beq | Nao confirmado | N.m.s/rad | Ajustes condicionais ao modelo de perdas | Nao separa perdas de carga, ganho e Kt | Nao confirmado como constante fisica |
| tau_c | Nao separado | N.m | Torque constante, carga e offset confundidos | Indisponivel | Nao individualmente identificado |
| N | 6 | adimensional | Informado pelo operador | Nao quantificada | Informado, sem verificacao independente |
| CPR | 1440 | contagens/volta | Configuracao 360 PPR x4 | Giro conhecido manual pendente | Configurado, nao recalibrado por girar com o proprio encoder |
| K_PWM_media_fits | 1.6876164 | RPM_saida/PWM | Cinco ajustes separados, faixa64..96 | [1.68293, 1.69231] | Empirico; IC95 parcial de repetibilidade |
| tau_PWM_media_fits | 57.18111 | ms | Cinco ajustes separados; atraso correlacionado | [26.1339, 88.2284] | Empirico; nao tau eletrico; IC95 parcial |
| atraso_PWM | Nao resolvido | ms | Grade de10ms; modelo conjunto selecionou0 | Candidatos 0..30ms quase equivalentes | Nao interpretar selecao0 como atraso fisico nulo |
| offset_ADC | 505.15801 | contagens_ADC | Cinco registros de30s a PWM0 | [505.12, 505.196] | Offset do canal; sem referencia de corrente independente |
| partida_sustentada | 44..60 | PWM | Cinco sequencias, >=10RPM nos200ms finais | Faixa observada; depende da duracao e condicao | Limiar de ensaio, nao constante universal |
| manutencao_movimento | 40..44 | PWM | Cinco descidas, >=10RPM nos200ms finais | Faixa observada | Movimento medido pelo encoder, condicional a sua escala |

CSV da tabela: [tabela_parametros.csv](../../dados/identificacao/campanha_20261114_auditoria/processados/repeticoes5/tabela_parametros.csv).
Todos os IC95 acima sao **parciais, estatisticos, da media entre cinco repeticoes**.
Nao sao incertezas expandidas metrologicas dos parametros fisicos.

## RPM/corrente em cinco repeticoes validas

Medias de patamares apos excluir o primeiro segundo. A media de cada repeticao
recebe o mesmo peso. Corrente usa sensibilidade nominal; nao foi calibrada
com amperimetro de referencia. RPM corresponde ao eixo de saida.

| PWM | RPM media | IC95 parcial RPM | Corrente indicada media A | IC95 parcial A |
|---|---:|---|---:|---|
| 64 | 100.048 | [98.2301, 101.865] | 0.51444 | [0.511467, 0.517406] |
| 80 | 130.154 | [128.295, 132.012] | 0.62919 | [0.626196, 0.632177] |
| 96 | 153.222 | [151.14, 155.303] | 0.73556 | [0.732902, 0.738211] |

## Estimativas mecanicas condicionais: nao confundir com identificacao fisica

O ajuste de trajetoria assume exclusivamente perdas viscosas, torque constante
zero e Kt historico. Ele pode produzir numeros repetiveis dentro dessa hipotese
sem confirmar sua validade fisica. Resultados das cinco trajetorias:

| Repeticao selecionada | J_condicional kg.m2 | b_condicional N.m.s/rad |
|---|---:|---:|
| E06_E08_E10_rep01.csv | 0.0019035405 | 0.012552639 |
| E06_E08_E10_rep02.csv | 0.0026542194 | 0.012887547 |
| E06_E08_E10_rep03.csv | 0.0021556368 | 0.012850995 |
| E06_E08_E10_rep04.csv | 0.0022354277 | 0.013154428 |
| E06_E08_E10_rep06.csv | 0.0021229721 | 0.012972616 |

Media condicional J=0.0022143593, IC95 parcial [0.001873, 0.00255572]; b=0.012883645,
IC95 parcial [0.0126117, 0.0131556]. Os ajustes integrais produziram J entre
7.6880392e-05 e 0.00046565387 kg.m2. Essa discrepancia nao desapareceu com
as cinco repeticoes. Nao escolher simplesmente a hipotese com menor RMSE.
Por isso a tabela principal conserva J/b como **nao confirmados**.

Jd e apenas a referencia geometrica do disco solido hipotetico. Nenhum ensaio
sem disco foi realizado. O equivalente de saida inclui N^2*Jm, engrenagens,
disco e demais partes; nenhuma dessas contribuicoes foi separada.

## Escopo realmente executado

Foram selecionados **20 registros validos**, com **83005 amostras**, em quatro
grupos de cinco: E01; mapas E06/E08/E10; E09; E07. E06/E08/E10 compartilham os
mesmos cinco arquivos, pois seus objetivos sao atendidos por trechos distintos;
nao foram declarados quinze ensaios independentes. Dois registros adicionais
com interrupcoes inesperadas foram preservados e excluidos; houve substituicoes.

Os testes que exigem giro manual conhecido, calibracao por referencia,
medicao nova de Va/Ra, torque independente ou retirada do disco nao foram
simulados. E02, ganho E03, E04, E05, E11 e E14 continuam pendentes nessas partes.
E12 e uma derivacao ideal, nao uma medicao de torque repetida cinco vezes.

Veja [validacao](relatorio_validacao.md), [calibracao](relatorio_calibracao.md),
[auditoria](auditoria_instrumentacao.md), [protocolo](protocolo_experimental.md)
e [identificabilidade](limitacoes_identificabilidade.md).


A corrente de aproximadamente 1,5 A informada no historico e uma corrente
observada em operacao, sem confirmacao de que seja a corrente nominal de
catalogo do motor sem etiqueta. Ela nao foi usada para inventar um limite
independente ou uma especificacao de fabricante.

## Atualização pelo ajuste MATLAB

Os parâmetros físicos acima continuam com os mesmos status. Os coeficientes
novos descrevem o modelo empírico reduzido, na faixa PWM 64–96.

| Coeficiente | Valor | Unidade | Método | Incerteza | Status |
|---|---:|---|---|---|---|
| Equilíbrio em PWM 80 | 130,81458 | RPM | MATLAB, cinco mapas | Faixa entre folds: 130,22382–131,44990; não é IC95 | Ajustado |
| Ganho local em PWM 80 | 1,65868 | RPM/PWM | Derivada da curva estática | Faixa entre folds: 1,65721–1,65981; não é IC95 | Linearização |
| Curvatura de q², q = (PWM − 80)/16 | −3,66633 | RPM | Ajuste quadrático estático | Faixa entre folds: −3,75289 a −3,61305; não é IC95 | Não representa ordem dinâmica |
| Constante de tempo | 41,59 | ms | Primeira ordem com atraso | Faixa entre folds: 37,15–45,87 com atraso fixo; não é IC95 | Modelo reduzido |
| Atraso efetivo selecionado | 20 | ms | Grade de 10 ms | Correlacionado com a constante de tempo | Não confirmado como atraso físico exato |
| RMSE médio E09 | 8,34040 | RPM | Cinco ensaios fora do ajuste de coeficientes | Desvio entre ensaios: 1,98599 RPM | Dados já examinados historicamente |

Esses coeficientes pertencem ao ajuste MATLAB posterior; não substituem a
média e os intervalos dos cinco ajustes Python históricos na primeira tabela.
O candidato de segunda ordem também foi preservado. Seu polo rápido corresponde
a uma constante de tempo de aproximadamente 1,20 ms, abaixo da janela de
aquisição de 10 ms, sem confirmação como dinâmica elétrica real.

Veja [todas as tabelas atualizadas](tabelas_dados.md) e a
[explicação da ordem do sistema](ajuste_matlab.md#ordem-do-modelo-físico-e-do-modelo-ajustado).
