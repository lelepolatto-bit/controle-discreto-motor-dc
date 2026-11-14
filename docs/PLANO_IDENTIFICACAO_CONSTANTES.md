# Identificar Ra, Ke, Kt, La, inercia e atrito

Plano para a bancada Nano + L298N + encoder de 360 PPR apos reducao 6:1 +
ACS712-20A. Este documento define os proximos ensaios; nao registra sua execucao.
Nao altera firmware, protecoes, PWM ou arquivos de dados anteriores.

## Estado das informacoes

| Grandeza | Estado atual |
|---|---|
| Relacao de reducao N | 6, informada pelo usuario |
| Posicao do encoder | Eixo de saida, apos a reducao |
| Ra = 1,35 ohm | Leitura do usuario com multimetro e motor desligado; pontas/ligacao ainda a conferir |
| Tensao da fonte | 12 V informados; nao equivale automaticamente a Va |
| Medicao de Va | Usuario informou 10,3 V em PWM255; nao ha canal de tensao diferencial no firmware e a simultaneidade com o CSV nao foi confirmada |
| Ia e velocidade | CSV de 100 Hz disponivel, sujeito a calibracao e quantizacao |
| Massa e geometria do disco | Ainda nao registradas |
| Motor Maxon | Usuario confirmou que nao ha etiqueta; codigo nao identificado |
| Instrumentos disponiveis | Sensores da bancada e multimetro sem medicao de H/mH/uH; nao foi informado osciloscopio ou fonte ajustavel limitada |

Os CSVs existentes permitem estudar a resposta PWM/velocidade do conjunto.
Nao determinam, sozinhos, todas as constantes fisicas separadamente.

## Modelo e unidades

Use o indice m para o eixo do motor e o indice o para o eixo de saida:

```text
omega_o = RPM_saida * 2*pi/60       [rad/s]
omega_m = N * omega_o              [rad/s], N=6
Va = Ra*ia + La*dia/dt + Ke*omega_m
T_eletromagnetico = Kt*ia
```

Ra em ohm; La em H; Ke em V.s/rad; Kt em N.m/A; J em kg.m^2;
b em N.m.s/rad. No modelo ideal de motor CC de ima permanente, Ke e Kt sao
numericamente iguais **nessas unidades SI**. Valores em rpm/V, V/krpm ou mN.m/A
exigem conversao. Nao confundir Kt do motor com uma constante de torque da saida.

Referencias primarias do modelo:
[maxon, constantes do motor](https://support.maxongroup.com/hc/en-us/articles/360005873794-Motor-constants)
e [MathWorks, modelo de motor DC](https://www.mathworks.com/help/simscape-electrical/ref/dcmotor.html).

## Ordem pratica

1. Identificar o modelo Maxon e conferir calibracao de corrente.
2. Confirmar Ra por medicao de baixa energia com rotor imovel.
3. Obter Va, Ia e RPM em pontos estacionarios para Ke; converter para Kt em SI.
4. Medir o transitorio eletrico com instrumentacao apropriada para La.
5. Medir o disco e registrar aceleracoes com/sem ele para J e b.
6. Validar o modelo em ensaio diferente daquele usado no ajuste.

La e importante para um modelo eletrico completo, mas sua ausencia nao impede
iniciar uma aproximacao mecanica de baixa frequencia se sua dinamica for muito
mais rapida e essa simplificacao for explicitada.

## Primeiro passo com os instrumentos que voce possui

O usuario confirmou que os 1,35 ohm foram medidos com o multimetro e motor
**desligado**. Tambem informou ter os sensores da bancada e um multimetro.
Assim, comece pela verificacao passiva abaixo, antes de planejar injecao de
corrente. Nao foi confirmada fonte de baixa tensao ajustavel com limite de corrente.

1. Desligue a alimentacao do motor e isole seus dois terminais da ponte. Nao
   use a funcao ohmimetro em um circuito energizado. O motor deve estar parado.
2. Na mesma escala, encoste as pontas entre si e anote R_pontas. Repita para
   conferir estabilidade dos contatos; use REL/zero se o instrumento oferecer.
3. Meca o motor novamente, diretamente nos terminais, e registre varias
   posicoes do rotor, reposicionando somente sem alimentacao.
4. A correcao aproximada e `R_efetiva = R_medida - R_pontas`. Ela nao elimina
   a variacao de contato das escovas nem transforma a leitura em medida precisa
   da resistencia exclusiva do cobre. Anote o metodo e a dispersao.

Esse procedimento permite refinar um valor provisório com o material disponivel.
O ensaio energizado da secao 1 depende de fonte e montagem adequadas; nao
substitua uma fonte limitada por pulsos PWM de 12 V com o rotor bloqueado.

Para Ke, o proximo dado util e Va nos terminais do motor em **regime de giro**.
Com PWM255 nao ha chaveamento intencional de ENA no patamar de 100%, mas ha queda
na ponte. Uma leitura DC do multimetro diretamente entre os dois terminais,
associada a media de corrente e RPM no mesmo patamar, permite um primeiro ponto.
Verifique o comportamento real da fonte e do circuito e repita para avaliar
estabilidade. Para varios pontos de velocidade, a adequacao da medicao media
sob PWM ainda precisa ser conferida: nao presuma que qualquer multimetro le
corretamente qualquer forma de onda chaveada. Nunca use o modo resistencia
ou ligue o multimetro em modo corrente em paralelo ao motor.

Com apenas os instrumentos informados, La permanece sem identificacao confiavel
pelo metodo de transitorio eletrico. J e b podem avancar apos Ke/Kt e a medicao
da geometria/massa da carga, com as hipoteses e limitacoes das secoes 4 e 5.

## 1. Ra: rotor imovel, baixa tensao e corrente limitada

A identificacao de Ra nao deve repetir o ensaio de 20 s a 12 V/PWM255 com
rotor bloqueado. Se Ra fosse 1,35 ohm, 12/Ra daria aproximadamente 8,9 A antes
de considerar quedas e limitacoes do circuito. A corrente de giro de 1,5 A
nao informa a corrente que ocorreria com o rotor bloqueado.

Defina a corrente e duracao do ensaio a partir do motor identificado, fonte e
montagem de bloqueio. Nao use a mao para segurar o eixo/disco energizado.
Para esse ensaio, prefira alimentar o motor isolado da ponte com uma fonte
ajustavel, com limite de corrente previamente configurado e saida inicialmente
zerada. Nunca conecte a fonte externa ao motor enquanto a ponte ainda o alimenta.

Procedimento:

1. Calibre o zero da corrente. Use uma referencia de corrente para conferir o
   ganho; o ACS712-20A tem pouca resolucao para correntes pequenas nesta montagem.
2. Mantenha o rotor imovel com dispositivo apropriado. Garanta Va=0 antes de
   posicionar ou reposicionar o rotor.
3. Aplique um nivel baixo de tensao, com limite de corrente, e registre Va
   diretamente nos terminais do motor e Ia apos o transitorio eletrico.
4. Desenergize entre leituras para reduzir aquecimento. Nao e necessario manter
   o motor parado e energizado por 20 s para obter essa leitura.
5. Repita em varios niveis e em algumas posicoes do rotor, anotando temperatura
   ou pelo menos estado frio/quente e dispersao entre leituras.

Com omega=0 e dia/dt aproximadamente zero, no modelo simples:

```text
Ra = Va/Ia
```

A medida de tensao deve usar contatos junto aos terminais do motor, separados
quando possivel do caminho de corrente. Assim a queda dos fios de alimentacao
nao entra em Va. Uma medida de resistencia a dois fios pode incluir pontas e
contatos. Para motor escovado, escovas/comutador tambem contribuem e podem variar
com posicao e corrente; nao atribua toda diferenca apenas as pontas.

Ajuste varios pontos como `Va = Ra*Ia + V_escovas` quando os dados sustentarem
esse modelo. A inclinacao fornece uma resistencia efetiva naquela faixa; o
intercepto ajuda a representar uma queda de escovas aproximadamente constante.
Nao use esse intercepto automaticamente em outra faixa sem verificar.

No ADC atual, a escala nominal e aproximadamente:

```text
5/1023/0.100 = 0,0489 A por contagem ADC
```

A media de oito leituras reduz ruido, mas o resultado transmitido continua
inteiro. Para uma medida de Ra com corrente muito pequena, use um instrumento
com resolucao apropriada em vez de confiar apenas nesse sensor.

Registro sugerido:

```csv
posicao_rotor,nivel,va_v,ia_a,temperatura_c,observacoes
```

**Resultado esperado:** Ra estimado, dispersao, condicoes de temperatura e
metodo de medicao. Os 1,35 ohm sao uma leitura inicial, ainda sem correcao das
pontas, verificacao de isolamento da ponte ou caracterizacao das escovas.

## 2. Ke e Kt: varios regimes permanentes

A bancada precisa de Va medido entre os **dois terminais do motor**, alem de
Ia e RPM. O L298 apresenta quedas dependentes de corrente: mesmo a PWM255,
Va nao e igual aos 12 V da fonte. Sob PWM, a medida deve representar a tensao
media diferencial e a corrente media; a leitura de um multimetro em forma de
onda chaveada precisa ter adequacao verificada.

Referencia: [datasheet ST L298](https://www.st.com/resource/en/datasheet/l298.pdf).

Um caminho pratico e medir o motor em regime com fonte de tensao ajustavel
ligada diretamente a ele, sem a ponte conectada, mantendo encoder e corrente
instrumentados. Nesse arranjo, o campo PWM do Nano deixa de representar o
estímulo fisico: registre **Va externo** e identifique explicitamente essa montagem.
Outro caminho e medir Va diferencial na bancada com ponte, com instrumentacao
adequada a forma de onda. Nao ligue a garra de terra de um osciloscopio de
bancada a uma saida comutada da ponte; essa conexao pode colocar a saida em
curto ao terra. Use medicao diferencial apropriada ao circuito.

Procedimento:

1. Use o Ra confirmado na temperatura relevante e calibre Ia.
2. Colete varios patamares estaveis, registrando Va, Ia e RPM no mesmo intervalo.
3. Preserve as series brutas e anote a janela usada para cada media.
4. Calcule omega_m = 6 * RPM_saida * 2*pi/60.
5. Calcule E = media(Va) - Ra*media(Ia); se incluir queda de escovas no modelo,
   subtraia-a tambem, com sinal coerente.
6. Estime Ke de varios pontos, ajustando E em funcao de omega_m. Examine
   intercepto, repetibilidade e residuos, em vez de confiar em uma unica divisao.

No modelo simples:

```text
Ke = (Va - Ra*Ia)/(6*omega_o)
Kt = Ke  (numericamente, em SI, sob as hipoteses do modelo)
```

Evite pontos com velocidade quase zero para essa divisao. A corrente deve ser
medida no ramo de armadura; corrente da fonte antes da ponte pode ser diferente.
A media de oito conversoes atual nao e uma media sincronizada de cada periodo
PWM; confira a influencia de ripple/aliasing na media usada no ajuste.

Registro sugerido:

```csv
ensaio,pwm_aplicado,va_media_v,ia_media_a,rpm_saida_media,ra_ohm,janela_inicio_s,janela_fim_s,observacoes
```

**Resultado esperado:** Ke em V.s/rad, Kt em N.m/A, faixa utilizada, dispersao e
hipoteses sobre escovas/perdas. E possivel estimar Kt via Ke; uma validacao
independente de torque exigiria medicao mecanica adicional.

## 3. La: identificar o transitorio eletrico

Com rotor imovel, a equacao simplificada de um degrau de tensao e:

```text
i(t) = I_final + (I_inicial-I_final)*exp(-t/tau_e)
tau_e = La/R_total
La = tau_e*R_total
```

A expressao `La=Ra*tau_e` so vale quando a resistencia relevante no circuito
identificado e Ra. Se a tensao de degrau e definida antes de resistor serie,
shunt, fios e impedancia da fonte, esses elementos entram em R_total.
A L298, a limitacao ativa da fonte e o filtro do sensor podem introduzir outras
dinamicas; nao interprete automaticamente o tau observado como La/Ra.

A fonte deve manter o degrau de tensao durante o trecho usado no ajuste. Se
entrar em regulacao de corrente, voce podera estar medindo a resposta do controle
da fonte. O teto de corrente e uma restricao do ensaio, nao a excitacao ideal
para aplicar diretamente a formula RL de degrau de tensao.

O firmware atual exporta 100 Hz, com media ADC de oito conversoes. Isso pode
ser insuficiente. Exemplo apenas didatico: La=100 microH e Ra=1,35 ohm dariam
tau_e de aproximadamente 74 microssegundos; uma amostra de 10 ms nao resolveria
esse transitorio. Esse valor de La nao foi medido no seu motor.

Use osciloscopio com medicao de corrente apropriada, ou instrumento LCR adequado,
para uma primeira caracterizacao. Ao usar um degrau, adquira Va e corrente com
banda suficiente para o tau esperado e confira a resposta do proprio sensor.
O pino FILTER e os componentes do modulo ACS712 influenciam sua resposta:
[datasheet Allegro ACS712](https://www.allegromicro.com/-/media/files/datasheets/acs712-datasheet.pdf).

So depois escolha uma nova taxa do ADC/firmware. Aumentar a atualizacao do
Tkinter ou interpolar um CSV de 100 Hz nao cria informacao eletrica rapida.
O L medido em LCR tambem deve ser registrado com frequencia e condicao do teste.

Registro de degrau sugerido:

```csv
tempo_s,va_v,ia_a,rotor_imovel,observacoes
```

**Resultado esperado:** La, R_total considerado, banda/taxa de aquisicao,
resposta do sensor e condicoes de bloqueio/energia do ensaio.

## 4. J equivalente: disco e aceleracoes

Referindo todas as inercias ao eixo de saida de uma reducao rigida ideal:

```text
J_eq_o = N^2*J_m + J_g_o + J_d + J_outros_o
```

O N^2 aparece porque o rotor gira N vezes mais rapido que a saida, e a energia
cinetica e proporcional ao quadrado da velocidade. Nessa convencao, o torque
eletromagnetico referido idealmente a saida e N*Kt*i.

Para disco homogeneo macico com raio r, girando sobre seu eixo central:

```text
J_d = (1/2)*massa*r^2
```

Para anel/disco homogeneo com furo central de raios externo r_o e interno r_i:

```text
J_d = (1/2)*massa*(r_o^2+r_i^2)
```

Use massa em kg e raios em m. Disco de PLA impresso pode ter preenchimento
nao uniforme, cubo, parafusos e eixo adicionais. Pese o conjunto pertinente e
use geometria/CAD/distribuicao real quando o modelo de disco uniforme nao valer.
Massa e diametro externo sozinhos nao determinam qualquer distribuicao de inercia.

Registre varios degraus entre velocidades, com e sem o disco, mantendo a montagem,
faixa de velocidades e temperatura comparaveis. Evite diferenciar RPM ponto a
ponto sem tratamento: a quantizacao do encoder amplifica o ruido da derivada.
Use ajuste de trajetoria ou a forma integral da equacao mecanica.

Sem uma referencia de torque conhecida, os dados determinam principalmente
razoes entre torque, inercia e atrito; nao atribua uma inercia absoluta so pela
constante de tempo PWM/RPM. Mesmo apos obter J_eq, separar J_m de J_g e outros
componentes exige informacoes/ensaios adicionais.

## 5. b equivalente e atrito seco

Uma aproximacao referida a saida, incluindo atrito seco, e:

```text
N*Kt*i = J_eq_o*domega_o/dt + b_eq_o*omega_o
         + T_c*sign(omega_o) + T_carga_o
```

Essa expressao assume transmissao ideal para referir o torque; as perdas reais
do redutor precisam ser modeladas ou declaradas parte do ajuste efetivo.
Em um modelo que use eficiencia de transmissao conhecida, o torque de saida
pode ser aproximado por eta*N*Kt*i em um quadrante especificado. Nao introduza
eta arbitraria nem presuma que ela seja constante em todas as condicoes.

Para varios pontos estacionarios, sem torque externo desconhecido:

```text
N*Kt*I_estavel = b_eq_o*omega_o + T_c*sign(omega_o)
```

A inclinacao ajuda a estimar b e o intercepto representa um atrito aproximadamente
constante naquela direcao. Em apenas um sentido, esse intercepto tambem pode
conter torque constante de carga ou erro de zero de corrente; nao ha separacao
automatica. Perto de velocidade zero, atrito estatico exige tratamento proprio.

Uma forma integral para ajustar os trechos dinamicos sem derivar RPM diretamente e:

```text
N*Kt * integral(i dt) = J_eq_o*(omega_f-omega_i)
                      + b_eq_o*integral(omega dt)
                      + T_c*integral(sign(omega) dt)
```

Ela omite carga externa desconhecida e depende de Kt e hipoteses de transmissao.
Use muitas janelas de um conjunto de ensaios para ajuste e outros ensaios para
validacao. O ensaio com disco deve produzir acrescimo de inercia coerente com
J_d, dentro da dispersao; se tambem mudar o atrito, essa diferenca nao e somente J.

A desaceleracao com ENA desligado nao deve ser automaticamente chamada de
circuito aberto do motor. Diodos, recirculacao, capacitancias e a ponte podem
permitir corrente ou frenagem em parte do transitorio. Registre Ia e a ligacao
para distinguir atrito mecanico de torque eletrico na parada.

## Entregaveis e proximos dados necessarios

Para cada constante, guardar valor, unidade, incerteza/dispersao, condicoes,
CSV bruto, parametros de calibracao e metodo de ajuste. Nao preencher valores
ausentes com estimativas apresentadas como medicoes.

Antes de especificar correntes, duracoes e conexoes concretas de bancada:

- Codigo do motor e limites de operacao conhecidos.
- Leitura das pontas em curto, escala e verificacao da leitura de 1,35 ohm com motor isolado da ponte.
- Disponibilidade de multimetro, fonte ajustavel com limite de corrente,
  osciloscopio/sonda diferencial ou instrumento LCR.
- Massa e geometria reais do disco/conjunto.

O Nano voltou a aparecer na lista de dispositivos nesta revisao, mas nao foi
aberta a porta, aplicado PWM ou feito ensaio de rotor bloqueado. A identificacao
fisica depende das medicoes descritas; este plano nao declara constantes novas.


## Estimativa preliminar com Va de 10,3 V em PWM255

O usuario informou tensao de **10,3 V em PWM255**, interpretada como leitura
nos terminais do motor conforme o procedimento solicitado. Para uma primeira
estimativa, essa leitura foi combinada com o trecho estacionario de 6 a 22 s de
`dados/pesquisa/20261114_app_observado_01.csv`, contendo 161 amostras:

- Corrente media: 1.474143 A.
- Velocidade media em modulo na saida: 291.863354 RPM.
- Velocidade do motor, com N=6: 183.383154 rad/s.
- Ra utilizado: 1,35 ohm, ainda sem a verificacao das pontas/escovas.

```text
E = Va - Ra*I = 10,3 - 1,35*1.474143 = 8.309907 V
Ke = E/omega_m = 0.045314 V.s/rad
Kt estimado ideal = 0.045314 N.m/A = 45.314 mN.m/A
```

Esses valores sao **preliminares**, nao uma identificacao validada: Va foi
informado posteriormente, sem confirmacao de simultaneidade com corrente/RPM,
e Ra e a calibracao de corrente ainda precisam ser conferidos. O sinal negativo
do CSV historico foi tratado em modulo, mantendo a convencao positiva consistente
com tensao e corrente para este ponto de operacao. A queda de escovas nao foi
separada do modelo resistivo. Repita a medida de Va, Ia e RPM no mesmo patamar
e em outros pontos para verificar Ke e sua dispersao.

A razao Va/I seria 6.987 ohm nesse ponto, mas continua nao sendo Ra,
pois contem o efeito da forca contraeletromotriz. Nenhum novo acionamento foi
realizado para esse calculo.


## Atualizacao: primeiro ensaio real de 20 s pelo app

Foi executada uma coleta dedicada pelo `app.py`, depois de 5 s de estabilizacao,
com PWM255 e calibracao de zero em repouso. As 2001 amostras cobrem 20,00 s,
sem lacunas entre os instantes de 10 ms. A leitura manual de 10,3 V foi
registrada na janela em t=18,61 s.

- Corrente media: 1.474384 A.
- RPM media na saida: 287.116858.
- Ra informado no calculo: 1,35 ohm, ainda sujeito a verificacao.
- Ke preliminar: 0.04606177 V.s/rad.
- Kt ideal estimado: 0.04606177 N.m/A.

Veja [relatorio, CSV e JSON](modelagem/ENSAIO_KE_KT_APP.md). Esse ensaio substitui
a combinacao de Va atual com RPM/corrente de uma coleta antiga para este novo
ponto, mas nao elimina as limitacoes de calibracao, Ra, tensao manual constante
e modelo ideal. La, J e b permanecem sem identificacao fisica.


## Preparacao da identificacao de La: limite dos dados existentes

Na revisao seguinte ao ensaio Ke/Kt, o firmware continua com periodo de 10 ms,
media ADC de oito conversoes, relogio de milissegundos e telemetria ASCII.
O CSV `ensaio_app_20261114_202140.csv` foi conferido: 2001 amostras, todos os
intervalos em 10 ms, todos os PWM em 255 e nenhuma mudanca de PWM no arquivo.
A coleta comecou apos cinco segundos de estabilizacao; portanto nao registra
a subida eletrica de corrente da partida. A oscilacao de corrente em regime
nao deve ser ajustada como se fosse uma resposta RL a degrau conhecido.

O tau empirico anterior de 60,7 ms pertence a resposta mecanica PWM/RPM.
Multiplica-lo por 1,35 ohm daria aproximadamente 0,082 H, mas esse numero
**nao e uma medicao de La e nao deve ser usado como indutancia identificada**.

Para definir o proximo ensaio, foi solicitado o codigo exato do motor e se o
multimetro oferece medicao de indutancia. Se houver essa funcao, a leitura deve
ser feita com o motor desenergizado e isolado da ponte, registrando condicoes
ou frequencia do instrumento, quando disponiveis. Sem essa funcao, o codigo
Maxon pode permitir consultar um valor de catalogo, explicitamente separado
de uma medicao da bancada.

Se o objetivo for identificar La experimentalmente por degrau, sera necessario
resolver a aquisicao rapida, a tensao aplicada, a resposta do sensor e a excitacao
de baixa energia antes de executar o teste. Apenas reduzir o intervalo de
atualizacao da tela nao resolve essas limitacoes. O ACS712 permite filtragem
externa no pino FILTER, de modo que a resposta do modulo montado precisa ser
considerada alem da especificacao isolada do chip:
[datasheet Allegro](https://www.allegromicro.com/-/media/files/datasheets/acs712-datasheet.pdf).
A Maxon tambem ressalta as condicoes de medicao da indutancia em sua
[documentacao de dados e simulacao](https://support.maxongroup.com/hc/en-us/articles/360013761160-Motor-data-and-simulation).

Nesta preparacao nao foram enviados comandos pela serial, aplicado PWM,
bloqueado o rotor, alterado o firmware ou atribuido um valor a La.


### Atualizacao da disponibilidade de instrumentos

O usuario confirmou que o multimetro nao mede H, mH ou uH, e que o motor nao
possui etiqueta. Assim, nao foi possivel obter La por leitura direta do
instrumento ou consultar um valor de catalogo identificado.

O proximo requisito e acesso a uma destas formas de medicao:

- Medidor LCR adequado para a faixa do motor, com o motor parado,
  desenergizado e desconectado da ponte; registrar frequencia e condicoes.
- Medicao temporal de Va e corrente com banda suficiente, excitacao de baixa
  energia e corrente limitada, rotor imovel em montagem apropriada. A taxa e
  a resposta do sensor devem ser verificadas antes de ajustar a resposta RL.

Uma aquisicao em rajada pelo Nano, armazenando ADC bruto em RAM antes de enviar
pela serial, pode ser investigada como alternativa tecnica. Ela exigiria outro
modo de firmware, temporizacao mais fina, excitacao controlada e verificacao
da banda do modulo; nao ha garantia de que resolveria o tau deste motor. Nao
foi implementada ou executada uma rajada energizada nesta etapa.

**La permanece nao identificado.** Para um modelo de velocidade em baixa
frequencia, a equacao eletrica pode ser aproximada sem o termo La*di/dt
quando a separacao de escalas justificar isso. Trata-se de uma simplificacao
de modelo e nao de uma medicao de La=0; nao usar essa aproximacao para afirmar
que os picos de corrente ou a dinamica eletrica foram identificados.


## Medicoes adicionais ja executadas

Foram obtidos tres arquivos novos de patamares/dinamica, totalizando 15037
amostras em aproximadamente 150 s, com aquisicao de 10 ms e motor parado ao
fim. Veja [relatorio completo](modelagem/bancada_20261114/RELATORIO_MEDICOES.md).
A curva de regime e o modelo PWM/RPM local foram medidos/ajustados e validados
em ensaios distintos. O ajuste local em PWM96..160 obteve ganho de 1,0744
RPM_saida/PWM, tau de aproximadamente 36 ms e atraso efetivo de 20 ms; a
validacao teve RMSE de 7,46 RPM. Tau/atraso ainda tem precisao limitada por 10 ms.

A tentativa integral de J/b/torque constante nao foi robusta entre janelas.
Uma aproximacao impondo apenas atrito viscoso produziu parametros condicionais,
mas a divergencia entre metodos foi preservada no relatorio. Nao declarar
J/b intrinsecos confirmados. Nenhum Va novo foi medido automaticamente;
Ra confirmado, La, Ke multiponto e a separacao da carga continuam pendentes.
