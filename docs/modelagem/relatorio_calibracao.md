# Caracterizacao de sensores: cinco registros em repouso

Cada E01 tem 30,00 s e 3001 amostras. O firmware fornece ADC medio de oito
conversoes, arredondado a inteiro; nao foram capturadas as oito conversoes
separadamente. A coluna corrente_a permanece vazia nos arquivos E01, evitando
transformar um zero ajustado no proprio registro em uma falsa medicao independente.

| Repeticao | ADC medio | Mediana | Desvio ADC | Amplitude ADC | Tendencia ADC/s | Amplitude encoder contagens |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 505.193602 | 505.0 | 0.395187 | 1 | -0.0006495 | 1 |
| 2 | 505.182939 | 505.0 | 0.386681 | 1 | -0.0022831 | 0 |
| 3 | 505.124292 | 505.0 | 0.331983 | 2 | 0.0001471 | 0 |
| 4 | 505.132622 | 505.0 | 0.339223 | 1 | 0.0009585 | 0 |
| 5 | 505.156614 | 505.0 | 0.365327 | 2 | 0.0004147 | 0 |

Media entre sessoes: 505.158014 contagens, IC95 parcial
[505.12, 505.196]. Isso caracteriza o offset do canal nas condicoes
atuais, nao comprova ganho nem corrente primaria exatamente zero.

Em uma repeticao houve variacao de uma contagem com PWM zero. A origem pode
ser movimento residual/manual ou sinal espurio; nao foi observada fisicamente.
Nas demais a contagem permaneceu constante. Nao apagar essa ocorrencia nem
afirmar que o encoder possui ruido zero em funcionamento.

O diagnostico inicial curto mostrou ADC medio de 506,145; o zero historico de
509,727 nao pode ser reutilizado como calibracao atual. Cada ensaio de movimento
obteve novo offset em repouso e fixou-o por arquivo. Os arquivos guardam valores
brutos do ADC exportado, calibracao nominal, zero e hash.

Resolucao nominal: 5/1023/0,100 = 0,04888 A por contagem exportada. A media de
muitas leituras pode ter desvio menor que esse passo, sem garantir maior
exatidao. Vref real, variante/filtro do modulo e ganho independente nao foram
medidos. O sensor continua tratado como ACS712-20A conforme informacao anterior.
O modelo/adequacao do multimetro e a posicao fisica do sensor nao foram
reconfirmados por observacao instrumental nesta campanha.

Variancias de corrente indicadas em repouso foram calculadas com a escala
nominal, em A^2. ACF, mediana, amplitude e tendencia por repeticao estao em
[resultados.json](../../dados/identificacao/campanha_20261114_auditoria/processados/repeticoes5/resultados.json). Nao usar essas
variancias como ruido completo durante PWM nem como Q de processo.
Theta e omega vem do mesmo encoder; seus erros podem ser correlacionados.
A variancia zero de RPM em quatro repousos nao autoriza R de Kalman zero.

A calibracao de ganho exige referencia de corrente apropriada e procedimento
manual; nao houve ligacao nova do multimetro em serie. A sensibilidade 0,100 V/A
permaneceu nominal, nao foi rotulada como calibrada.
