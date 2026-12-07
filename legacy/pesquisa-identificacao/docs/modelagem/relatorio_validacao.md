# Validacao independente e controle de qualidade — cinco repeticoes

## Selecao e preservacao

A aquisicao terminou em todos os arquivos, mas duas sequencias tiveram PWM zero
inesperado dentro de um patamar nao nulo. Elas nao satisfazem o perfil planejado
e foram colocadas em quarentena sem modificar o CSV. O sequenciador recebeu uma
checagem de PWM aplicado versus alvo apos uma tolerancia de 150 ms. Os limites
96 / 1,25 A / 1500 RPM / 30 ms nao foram elevados para terminar.
A causa das interrupcoes nao foi comprovada; timeout, recepcao e agendamento do
host precisam de diagnostico adicional, nao de atribuicao por palpite.

Quarentena:
- `E06_E08_E10_rep05.csv`; dados e metadados originais preservados.
- `E09_rep02.csv`; dados e metadados originais preservados.

Selecionadas, pela ordem temporal de aprovacao do perfil, sem escolher pelo erro do modelo:
- E06_E08_E10: E06_E08_E10_rep01.csv, E06_E08_E10_rep02.csv, E06_E08_E10_rep03.csv, E06_E08_E10_rep04.csv, E06_E08_E10_rep06.csv.
- E09: E09_rep01.csv, E09_rep03.csv, E09_rep04.csv, E09_rep05.csv, E09_rep06.csv.
- E07: E07_rep01.csv, E07_rep02.csv, E07_rep03.csv, E07_rep04.csv, E07_rep05.csv.

A analise anterior a esse controle permanece em `processados/analise_pre_controle_qualidade`,
identificada como superada. Os resultados publicaveis desta revisao ficam em
`processados/repeticoes5`. Nao misturar as duas versoes.

## Modelo empirico conjunto

Foram usados somente os primeiros trechos contiguos em movimento dos cinco
mapas, com 1 s de exclusao inicial. Cada experimento tem condicao inicial
estimada dos primeiros 0,3 s da propria janela. O ajuste considera a media de
velocidade na janela de 10 ms. Os cinco E09 nao foram usados na otimizacao.

```text
0.06143157 * dy/dt + y = 1.68987300 * PWM -6.34485513
```

Para pequenas variacoes: G(s)=1.68987300/(0.06143157*s+1),
y em RPM da saida e entrada em unidades PWM, faixa **64..96**. Nao e Omega/Va.

O atraso selecionado foi zero na grade pesquisada. Entretanto, atrasos de 10,
20 e 30 ms produziram tau diferente e RMSE quase igual. Nao interpretar essa
selecao como atraso fisico exatamente nulo. A media dos cinco tau individuais
foi 57.18 ms, IC95 parcial
[26.1339, 88.2284] ms. Esse intervalo de repetibilidade
nao inclui toda a ambiguidade entre atraso, filtragem e tau.

## Resultados por experimento reservado

| Arquivo | RMSE RPM | FIT % | Erro medio RPM | ACF residuo lag1 | RMSE / span local % |
|---|---:|---:|---:|---:|---:|
| E09_rep01.csv | 6.5619 | 68.225 | -2.6658 | 0.7405 | 12.135 |
| E09_rep03.csv | 8.3518 | 60.546 | -5.4423 | 0.7590 | 15.445 |
| E09_rep04.csv | 11.2593 | 43.499 | -9.1002 | 0.7830 | 20.821 |
| E09_rep05.csv | 9.6286 | 53.551 | -7.3737 | 0.7653 | 17.806 |
| E09_rep06.csv | 6.7574 | 68.115 | -3.1182 | 0.7352 | 12.496 |

RMSE medio entre cinco validacoes: 8.512 RPM, IC95 parcial [6.0517, 10.9719].
A normalizacao foi explicitada como span estatico K*(96-64) do modelo congelado;
essa e uma avaliacao retrospectiva, nao uma especificacao fisica certificada.
A meta de erro normalizado abaixo de 5% **nao foi atingida**. Residuos continuam
correlacionados e erros de patamar variam entre sessoes; o modelo simples nao
pode ser declarado adequado a toda a faixa ou a todas as condicoes.

Nao houve reajuste com os E09 para melhorar esses numeros. Houve auditoria de
perfil e reposicao de registros invalidos, nao descarte por RMSE ruim. Como a
campanha foi examinada iterativamente, uma validacao final estritamente cega
futura deve reservar uma nova bateria apos congelar o modelo escolhido.

![Validacao independente selecionada 1](../../dados/identificacao/campanha_20261114_auditoria/processados/repeticoes5/validacao_rep01.png)

## Mecanica e STOP

Ajustes integrais e de trajetoria continuam divergentes. Os primeiros estimam
J em intervalos muito menores que o modelo exclusivamente viscoso. Mesmo com
cinco sessoes, nao atribuir o J de menor erro como propriedade medida do rotor.
Os coeficientes condicionais e as tres janelas estao nos resultados completos.

Cada mapa tem STOP apos 64,80,96. Os decaimentos contêm poucos pontos de 10 ms;
suas constantes ajustadas descrevem o estado STOP observado. A corrente nos
primeiros 100 ms e registrada, mas isso nao comprova ausencia de toda frenagem
eletrica rapida. Por isso b/J puro, J e b nao foram apresentados como separados
por uma desaceleracao livre comprovada. Nao chamar STOP de curto ativo nem
presumir equivalencia exata a motor fisicamente desconectado.

## MATLAB e discretizacao

O projeto `matlab/` importa estes CSVs e os parametros ajustados no Python,
converte para SI, constroi G_PWM e discretiza por ZOH. A verificacao executada
em MATLAB R2026a compara as cinco previsoes com Python, com tolerancia de 1e-7
nas metricas. O modelo fisico completo ou reduzido exige parametros explicitos;
NaN e aceite de hipoteses bloqueiam sua construcao automatica indevida.
A verificacao algebrica TF/estados usa parametros **sinteticos**, nunca
registrados como valores do motor. Veja `verificacao_matlab.txt` e
`validacao_matlab.csv` na pasta processada.

Para repetir a verificacao de modelos, no MATLAB, a partir da raiz:

```matlab
addpath('matlab');
p = parametros();
m = identificar_planta(p);
nomes = string(p.resultados.controle_qualidade.selecionadas.E09);
d = importar_dados(fullfile(p.campanha,'brutos',nomes(1)), p.CPR);
r = validar_planta(m,d);
disp([r.RMSE_rpm,r.FIT]);
comparar_modelos();
```

Parametros fisicos pendentes nao foram preenchidos para forcar uma FT numerica.
Nenhum controlador foi implementado. As covariancias de Kalman permanecem
questao de identificacao; nao foram confundidas com os pesos de LQR.


## Verificacoes finais da execucao

- 50 testes Python passaram, incluindo controle de qualidade, limites,
  preservacao, inercia geometrica analitica e intervalos entre repeticoes.
- Uma reanalise em pasta temporaria reproduziu exatamente o JSON final,
  incluindo coeficientes, selecao, intervalos e metricas.
- MATLAB R2026a Update5 executou os seis modulos. As cinco metricas de
  validacao coincidiram com Python ate1e-7; foi exportada figura cientifica.
- A equivalencia entre FT fisica e estados, bem como ZOH, foi conferida apenas
  com parametros sinteticos de teste. A FT fisica do motor continua bloqueada
  porque seus coeficientes nao estao todos identificados.
- Os 115 arquivos anteriores protegidos por hash permaneceram inalterados.
  O CSV modificado pelo usuario e os ZIPs nao foram sobrescritos.

![Figura exportada pelo MATLAB](../../dados/identificacao/campanha_20261114_auditoria/graficos/validacao_matlab.png)
