# Medicoes possiveis com a bancada atual — 14/11/2026
Foram executados tres ensaios reais pelo `Dashboard` de `app.py`, coordenados
por `dashboard/bench_measure.py`, com firmware normal, PWM 0..255 e telemetria
de 10 ms. O motor nao foi bloqueado, a direcao nao foi invertida e o firmware
nao foi alterado. Os tres arquivos terminam com PWM aplicado zero e RPM zero.

O objetivo foi medir a curva PWM/RPM/corrente, a repetibilidade e a dinamica
mecanica observavel. Nao houve nova medicao manual da tensao da armadura nesta
sessao. Os 10,3 V do ensaio anterior nao foram extrapolados a outros PWM.

## Arquivos brutos e procedencia

- [01_patamares.csv](../../../dados/modelagem/bancada_20261114/01_patamares.csv): 6518 amostras em 65.17 s; [metadados](../../../dados/modelagem/bancada_20261114/01_patamares.json).
- [02_ajuste.csv](../../../dados/modelagem/bancada_20261114/02_ajuste.csv): 4511 amostras em 45.10 s; [metadados](../../../dados/modelagem/bancada_20261114/02_ajuste.json).
- [03_validacao.csv](../../../dados/modelagem/bancada_20261114/03_validacao.csv): 4008 amostras em 40.07 s; [metadados](../../../dados/modelagem/bancada_20261114/03_validacao.json).

Total: **15037 amostras** em **150.34 s**,
com intervalos de 10 ms e sem lacunas nos tres CSVs. Hashes SHA-256 foram
recalculados e comparados aos JSONs. Os metadados guardam zero de corrente,
perfil, etapas, parametros do firmware, revisao-base Git e hashes dos fontes.

O fonte exato do sequenciador usado na aquisicao foi preservado em
[bench_measure_executado.py](../../../dados/modelagem/bancada_20261114/bench_measure_executado.py).
Depois dos ensaios, o sequenciador recebeu apenas um ajuste para tolerar
fechamento repetido da janela. Esse snapshot preserva os hashes originais.

A corrente usa Vref=5 V e sensibilidade=0,100 V/A nominais. O zero foi obtido
novamente antes de cada ensaio, com o eixo parado e PWM0. Isso nao verifica
o ganho do sensor com um amperimetro de referencia.

## Curva em regime

Cada patamar foi mantido por aproximadamente 5 s; a primeira janela de 1 s foi
excluida das medias. RPM corresponde ao eixo de saida; multiplique por 6 para
obter RPM do motor. A corrente e media amostral do sinal convertido, nao uma
medida certificada de corrente RMS.

| Ordem | PWM | RPM media de saida | Corrente media (A) |
|---|---:|---:|---:|
| 1 | 48 | 58.34 | 0.387 |
| 2 | 64 | 99.43 | 0.510 |
| 3 | 96 | 154.47 | 0.735 |
| 4 | 128 | 192.54 | 0.927 |
| 5 | 160 | 223.52 | 1.075 |
| 6 | 192 | 261.49 | 1.136 |
| 7 | 224 | 279.59 | 1.259 |
| 8 | 255 | 285.92 | 1.487 |
| 9 | 192 | 247.59 | 1.169 |
| 10 | 128 | 194.50 | 0.904 |
| 11 | 64 | 99.09 | 0.507 |

O mesmo PWM192 resultou em aproximadamente 261,49 RPM na subida e 247,59 RPM
na descida. A diferenca de 13,90 RPM exige considerar repetibilidade e possiveis
mudancas de fonte, temperatura, driver, carga e medida; ela nao prova uma causa
especifica. PWM64 repetiu aproximadamente 99 RPM nos dois sentidos da sequencia.

A curva nao e linear em toda a faixa. Por exemplo, subir de PWM224 para 255
produziu acrescimo pequeno de velocidade nessa montagem. Nao extrapole um ganho
local como se valesse de zero a 255.

![Curvas estaticas e dispersao medida](curva_estatica.png)

![CSV completo: PWM/RPM sobrepostos e corrente](patamares_tempo.png)

## Modelo empirico local PWM para RPM

O ajuste usa apenas giro continuo, PWM96..160, no segundo arquivo. A validacao
usa o terceiro arquivo, em outra ordem, com os parametros congelados.
O ajuste considera que a RPM do encoder e a media de velocidade na janela de
amostragem, conforme `identify_motor.py`.

```text
0.036134 * dy/dt + y = 1.074404 * u(t-0.020) + 51.107915
```

`u` e PWM e `y` e RPM da saida. Para pequenas variacoes no ponto de operacao:

```text
Delta_y(s)/Delta_u(s) = 1.074404 * exp(-0.020*s) / (0.036134*s + 1)
```

- Ganho local: **1.0744 RPM_saida/PWM**.
- Tau ajustado: **36.1 ms**.
- Atraso efetivo selecionado: **20 ms**.
- RMSE no ajuste: **7.04 RPM**.
- RMSE na validacao independente: **7.46 RPM**.
- NRMSE de validacao: **72.99%**,
  definido como `100*(1-norma(erro)/norma(y-media(y)))`, nao probabilidade de acerto.

Tau ocupa apenas cerca de 3,6 amostras; atraso, filtragem e tau nao estao
separados com alta precisao. Esses valores sao uma aproximacao de baixa ordem
para a faixa ensaiada, e nao constantes intrinsecas universais. O tau anterior
de 60,7 ms veio de outra faixa/ensaio; nao foi apagado nem substituido por uma
suposta constante unica. O atraso efetivo de 20 ms nao e necessariamente
um atraso puro fisico do motor.

![Validacao com RPM medida/modelo e PWM sobrepostos](validacao_modelo_pwm.png)

![Zoom de um degrau real](transitorio.png)

O arquivo [tempos_degraus.csv](tempos_degraus.csv) tambem registra o primeiro
cruzamento bruto de 63,2% de cada mudanca. Esse tempo inclui atraso, ruido e
quantizacao; nao e automaticamente tau sem atraso e nao usa interpolacao.

## Tentativa de inercia e atrito equivalentes

Foi usado o modelo referido a saida:

```text
N*Kt*i = J_eq*domega_o/dt + b_eq*omega_o + T_constante
```

Com N=6, Kt preliminar do ensaio anterior e hipotese de transmissao ideal,
foi feita regressao integral para evitar diferenciar RPM diretamente.
Janelas de 0,1, 0,2 e 0,3 s produziram respectivamente:

| Janela | J equivalente (kg.m²) | b equivalente (N.m.s/rad) | RMSE validacao RPM |
|---|---:|---:|---:|
| 0.1 s | 0.0002214 | 0.012580 | 14.10 |
| 0.2 s | 0.0004119 | 0.012623 | 10.99 |
| 0.3 s | 0.0005570 | 0.012623 | 9.96 |

A inercia variou por um fator **2.52**.
Em duas janelas, o ajuste sem restricao produziu torque constante negativo,
e o ajuste positivo encostou esse termo em zero. Portanto **o modelo mecanico
com atrito seco e viscoso nao passou o criterio exploratorio de robustez**.
Nao tratar esses coeficientes como constantes fisicas confirmadas.

Uma segunda aproximacao, impondo explicitamente **somente atrito viscoso**,
Kt preliminar e transmissao ideal, foi ajustada por erro de previsao da trajetoria:

```text
J_eq_condicional = 0.00154213 kg.m²
b_eq_condicional = 0.01261849 N.m.s/rad
```

Ela obteve RMSE de validacao de **8.44 RPM**
e NRMSE de **69.47%**. A previsao usa
corrente medida como entrada; nao e uma nova validacao PWM/velocidade.
O tau dessa relacao corrente/velocidade e aproximadamente
122.2 ms e nao deve ser confundido
com o tau PWM/velocidade, que inclui a realimentacao eletromecanica.

Esses numeros podem servir a um estudo de sensibilidade sob a hipotese indicada,
mas divergem dos ajustes integrais. **J e b permanecem sem identificacao fisica
robusta**, e o torque constante em um unico sentido nao separa atrito seco,
carga e erro de zero do sensor. Nao foi identificada a inercia isolada do rotor,
do redutor ou do disco, cuja massa/geometria nao foram medidas.

![Modelo viscoso condicional, sem qualificacao como constante fisica confirmada](viscoso_condicional.png)

## O que segue faltando

- La e seu transitorio eletrico rapido.
- Confirmacao de Ra=1,35 ohm com pontas, contatos e posicoes do rotor registrados.
- Tensao terminal e corrente de referencia em varios pontos para validar Ke/Kt.
- Massa e geometria do disco; ensaio com/sem carga para separar contribuicoes.
- Separacao confiavel de inercia, atrito, perdas da reducao e torque externo.

Ke/Kt preliminares do [ensaio de 20 s anterior](../ENSAIO_KE_KT_APP.md) continuam
registrados com suas hipoteses. Nao foram recalculados a partir de `12*PWM/255`.

As equacoes de torque e forca contraeletromotriz se apoiam no
[modelo de motor DC da MathWorks](https://www.mathworks.com/help/simscape-electrical/ref/dcmotor.html).
A [Maxon](https://support.maxongroup.com/hc/en-us/articles/360013761160-Motor-data-and-simulation)
explica a dependencia dos parametros com condicoes e perdas. As estimativas
numericas deste relatorio foram calculadas dos CSVs da bancada, nao dessas fontes.

## Reproduzir sem misturar ensaios

Na raiz do projeto e no ambiente Python com as dependencias de pesquisa:

```bash
python -m pip install -r dashboard/requirements-research.txt
python dashboard/bench_measure.py --perfil patamares --saida dados/novo_ensaio/01_patamares
python dashboard/bench_measure.py --perfil ajuste --saida dados/novo_ensaio/02_ajuste
python dashboard/bench_measure.py --perfil validacao --saida dados/novo_ensaio/03_validacao
python dashboard/analyze_bench.py dados/novo_ensaio --saida docs/modelagem/nova_analise
```

Os tres primeiros comandos **acionam o motor** em sequencias de patamares de 5 s.
O ultimo so analisa arquivos. PARAR ou mudanca manual de referencia interrompem
a sequencia. O sequenciador confere firmware normal e zero, e para diante de
perda de comunicacao ou ausencia de movimento por 2 s. Nao instala limites
novos no firmware nem transforma a escala de 20 A em protecao do circuito.
Use nomes novos: os dados brutos existentes nao sao sobrescritos pelo coletor.

## Verificacoes de software

Os 41 testes Python passaram. Foram acrescentados testes do sequenciador com
serial simulada, parada manual, resumo de patamares e recuperacao de parametros
mecanicos em sinais sinteticos conhecidos. Os dados sinteticos ficam apenas nos
testes e nao foram misturados aos arquivos reais. A analise dos arquivos reais
conferiu hashes, intervalos, numero de amostras e PWM/RPM finais. As figuras
foram exportadas, e a validacao RPM/PWM foi inspecionada visualmente.
