# Avaliação da bancada para identificação do motor

Data: 14/11/2026. Branch de trabalho: `pesquisa/identificacao-motor`.

## Resultado desta etapa

A bancada produz dados utilizáveis para exploração da relação **PWM → velocidade de saída do conjunto driver + motor + redutor + disco**. A aquisição em repouso, o arquivo já existente e uma nova gravação do painel em movimento foram verificados. Ainda não há evidência suficiente para declarar identificados, separadamente, indutância, constante de força contraeletromotriz, constante de torque, inércia do rotor ou atrito do motor.

Nesta etapa foi feito um **novo ensaio em repouso**, mantendo PWM zero. Não foi comandado um novo ensaio de aceleração pela ferramenta. Durante a avaliação, o usuário gravou outro ensaio pelo painel; suas linhas completas foram copiadas e analisadas separadamente, conforme a seção 2.1. A resistência não estava anotada e o limite de corrente da fonte não foi confirmado. O ensaio em repouso verifica aquisição e ruído; não excita a dinâmica do motor e, portanto, não permite ajustar sua função de transferência.

## Versão inicial preservada

- Repositório Git local criado na raiz de `controle_discreto`.
- Commit inicial: `57d9fcc`.
- Tag: `v0.1.0-app-inicial`.
- Branch inicial: `main`.
- Branch para esta fase: `pesquisa/identificacao-motor`.
- Não foi configurado nem publicado repositório remoto.
- A identidade Git já tinha nome, mas o e-mail global era um texto de exemplo. Foi usado `diogohantke@localhost` somente na configuração local deste repositório; o e-mail global não foi alterado.

Para consultar a versão inicial sem trocar os arquivos de trabalho:

```bash
git show v0.1.0-app-inicial:dashboard/app.py
git log --oneline --decorate --all
```

## Informações da montagem

| Item | Informação disponível |
|---|---|
| Fonte do motor | 12 V informados pelo usuário; não medidos por este ensaio |
| Ponte | L298N |
| Redução | 6:1, informada pelo usuário |
| Encoder | Instalado depois da redução |
| Resolução configurada | 360 PPR por canal × 4 = 1440 contagens por volta da saída |
| Carga | Disco de PLA; massa, raio e inércia não medidos |
| Sensor | ACS712, variante de 20 A informada |
| Resistência de armadura | Usuário havia medido, mas não anotou o valor |
| Modelo exato do Maxon | Não confirmado nesta etapa |
| Limite de corrente da fonte | Não informado |
| Tensão instantânea nos terminais do motor | Não instrumentada |

O disco pode ter pequeno torque resistente e ainda acrescentar inércia. Não foi desconsiderado automaticamente na modelagem dinâmica.

## Arquivos produzidos e preservação dos dados

| Arquivo | Conteúdo |
|---|---|
| [CSV de repouso a 100 ms](../../dados/pesquisa/20261114_repouso_01.csv) | 80 linhas no formato do painel |
| [CSV bruto a 50 ms](../../dados/pesquisa/20261114_repouso_01_bruto.csv) | 160 amostras, preservando a taxa recebida |
| [Metadados do ensaio](../../dados/pesquisa/20261114_repouso_01.json) | Commit de aquisição, parâmetros nominais, zero estimado, condições e SHA-256 dos CSVs |
| [Auditoria do repouso](auditoria_repouso.json) | Intervalos, níveis, corrente, ADC e limitações automáticas |
| [Gráfico do repouso](repouso.png) | PWM, RPM e corrente nominal no tempo |
| [Cópia imutável do CSV já existente](ensaio_previo_original.csv) | Arquivo original do usuário, preservado |
| [Auditoria do CSV existente](auditoria_csv_existente.json) | Avaliação quantitativa do arquivo original |
| [Gráfico do arquivo existente](ensaio_existente.png) | Resposta real registrada, com corrente em A ausente |
| [Nova gravação observada do painel](../../dados/pesquisa/20261114_app_observado_01.csv) | Cópia das 304 linhas completas, com movimento e corrente |
| [Proveniência da cópia observada](../../dados/pesquisa/20261114_app_observado_01.json) | Origem, hash e distinção entre comandos do usuário e observação da ferramenta |
| [Auditoria da gravação observada](auditoria_app_observado.json) | Seis transições, intervalos e pico de corrente nominal |
| [Gráfico da gravação observada](app_observado.png) | Entrada PWM, velocidade e corrente do novo registro |

A ferramenta não sobrescreveu o arquivo original. Durante o trabalho, o painel
aberto pelo usuário começou a regravar esse caminho; por isso os bytes da versão
auditada foram recuperados da tag inicial e preservados em
`docs/pesquisa/ensaio_previo_original.csv`, com o mesmo SHA-256 da análise.
O arquivo em uso pelo painel não foi alterado pela ferramenta. O novo ensaio armazena o zero como estimativa de repouso e declara que Vref e sensibilidade são nominais. Não transforma uma calibração sem referência em comprovação de exatidão.

## 1. Resultado do novo ensaio em repouso

Comandos enviados: somente `STOP` e `DISCONNECT`. Nenhum comando PWM diferente de zero foi enviado pelo script.

Procedimento executado:

1. Abrir a serial e aguardar o firmware.
2. Enviar STOP periodicamente.
3. Aguardar 1 s após a primeira telemetria.
4. Observar aproximadamente 2 s para estimar o zero, exigindo RPM zero.
5. Gravar aproximadamente 8 s de dados.
6. Enviar DISCONNECT, fechar os arquivos e liberar a porta.

Resultados:

| Verificação | Resultado |
|---|---:|
| Telemetria preservada | 160 amostras a 50 ms |
| CSV solicitado | 80 linhas a 100 ms |
| Duração entre primeira e última linha do CSV | 7,9 s |
| Lacunas no CSV | 0 |
| PWM informado | Sempre 0 |
| Velocidade informada | Sempre 0 RPM |
| ADC no CSV | 512 a 514 |
| ADC no limite 0/1023 | Nenhuma amostra |
| Zero estimado no período anterior à gravação | 512,9512 contagens ADC |
| Zero expresso com Vref nominal de 5 V | 2,507093 V |
| Corrente média no bruto, após zeragem nominal | Aproximadamente 0,00055 A |
| Desvio padrão da corrente nominal no bruto | Aproximadamente 0,01081 A |
| Variação pico a pico no bruto | Aproximadamente 0,09775 A |

Esses números caracterizam a aquisição nesse período, não a precisão absoluta do instrumento. PWM zero e RPM zero foram usados como condição de repouso; não houve amperímetro independente para confirmar corrente exatamente nula.

Com Vref = 5 V e sensibilidade = 0,100 V/A, um incremento ADC corresponde nominalmente a:

```text
(5 / 1023) / 0,100 = 0,04888 A por contagem ADC
```

A média de oito leituras é arredondada para inteiro no firmware. Por isso, a corrente possui esse degrau nominal, mesmo quando a dispersão estatística observada fica abaixo dele. Os seis decimais do CSV são formatação; não representam resolução metrológica de microampères.

A sensibilidade nominal e a saída de zero em metade da alimentação estão documentadas no [datasheet do ACS712](https://www.allegromicro.com/-/media/files/datasheets/acs712-datasheet.pdf). A bancada ainda precisa de verificação com corrente de referência para avaliar ganho, offset e incerteza reais.

## 2. Resultado do CSV que já existia

Origem: `motor_20261114_150226.csv` na tag inicial. Cópia preservada:
`docs/pesquisa/ensaio_previo_original.csv`.

- 132 amostras em 13,1 s.
- Intervalo de 0,1 s, sem lacunas.
- Um único degrau de PWM: 0 → 102, observado em 3,4 s.
- Não há degrau de retorno a zero dentro do arquivo.
- Todas as 132 células de `corrente_a` estão vazias.
- ADC entre 513 e 533.
- Velocidade de saída entre 0 e −184,17 RPM.
- O sinal negativo é compatível com a convenção de direção do encoder; não foi eliminado.

No quinto final do arquivo:

```text
Velocidade média de saída ≈ −164,33 RPM
Desvio padrão ≈ 6,39 RPM
Indicador de ganho estático ≈ −164,33 / 102 = −1,611 RPM/unidade PWM
```

Este indicador depende de considerar o patamar final estacionário e não substitui um modelo validado. Entre 4–6 s, a média foi aproximadamente −172,86 RPM; entre 11–13,1 s, foi aproximadamente −164,28 RPM. Essa diferença merece investigação de alimentação, carga, aquecimento e repetibilidade antes de assumir um ganho constante.

A partida ficou concentrada em poucos pontos:

| Tempo (s) | PWM aplicado | RPM de saída |
|---:|---:|---:|
| 3,3 | 0 | 0 |
| 3,4 | 102 | −35,00 |
| 3,5 | 102 | −140,83 |
| 3,6 | 102 | −165,00 |
| 3,7 | 102 | −178,33 |

Com apenas esse registro a 10 Hz, o início real do degrau, o atraso, a filtragem da medida e a constante de tempo não estão suficientemente separados. Não foi atribuído um valor de indutância ou inércia a partir desses poucos pontos.

## 2.1. Nova gravação feita pelo usuário no painel durante a avaliação

O arquivo original começou a ser regravado enquanto o painel estava aberto.
Foram copiadas **304 linhas completas**, correspondentes a **30,3 s**, sem alterar
nem interromper a gravação em uso. A ferramenta não abriu a serial nem enviou
PWM durante essa gravação; observou uma cópia do arquivo escrito pelo painel.

A cópia tem corrente em todas as linhas, com intervalo de 0,1 s e sem lacunas.
O instante do corte da cópia não é necessariamente o instante final do arquivo
que permanece no painel.

| Tempo (s) | Transição de PWM observada |
|---:|---|
| 4,0 | 0 → 255 |
| 23,2 | 255 → 253 |
| 23,4 | 253 → 252 |
| 23,8 | 252 → 92 |
| 24,2 | 92 → 102 |
| 29,2 | 102 → 0 |

| Janela analisada | PWM | RPM de saída, média ± desvio | Corrente no CSV, média ± desvio |
|---|---:|---:|---:|
| 6–22 s | 255 | −291,86 ± 6,17 | 1,474 ± 0,135 A |
| 25,5–28,8 s | 102 | −169,26 ± 4,15 | 0,747 ± 0,142 A |

As janelas foram escolhidas após as transições para uma comparação preliminar,
sem afirmar estacionariedade perfeita. Com a redução informada, as médias de
velocidade do motor correspondem aproximadamente a −1751 e −1016 RPM.

Os quocientes velocidade/PWM dessas duas janelas são aproximadamente −1,145 e
−1,659 RPM por unidade de PWM. Portanto, um ganho linear único passando pela
origem não descreve os dois patamares com a mesma proporção. Essa observação
não separa não linearidades do driver, carga, alimentação ou aquecimento; exige
mais níveis e repetições para distinguir esses efeitos.

### Corrente e limite do driver

Na partida, em 4,0 s, o arquivo indicou **2,691486 A**. Foi a única linha dessa
cópia acima de 2 A. Em 4,1 s a corrente registrada já era 1,420714 A. A aquisição
a 10 Hz não permite determinar a duração ou o pico real desse transitório.

A tabela de limites absolutos da L298 especifica **2 A em operação DC por canal**;
pulsos maiores possuem condições próprias. Esse valor não é autorização para
operar qualquer módulo a 2 A sem avaliação térmica. Ver
[datasheet da ST](https://www.st.com/resource/en/datasheet/l298.pdf).

Antes de repetir o patamar 255, verificar corrente com referência, capacidade da
ponte, dissipação e limitação da fonte. A conversão em ampères do arquivo não
veio acompanhada dos parâmetros de calibração em um sidecar do painel; não foi
tratada como comprovação independente de exatidão.

### Resolução insuficiente da partida para um ajuste físico

Em 4,0 s a velocidade registrada era 0 RPM; em 4,1 s já era −288,33 RPM, próxima
do patamar de regime. A dinâmica rápida ficou praticamente entre duas linhas.
No desligamento, em 29,2 s a janela de velocidade ainda mostrava −161,67 RPM;
em 29,3 s passou a −29,17 RPM, e em 29,4 s a zero.

É possível estudar regimes, ganho aparente e respostas grossas com esse arquivo.
Não há base para afirmar uma constante de tempo elétrica ou mecânica precisa.
Os poucos pontos e as janelas de medição também impedem distinguir bem atraso
de comunicação e atraso físico.

Os sinais de rotação e corrente seguem convenções de orientação diferentes:
rotação negativa e corrente positiva não devem ser usados diretamente em um
modelo de potência/torque sem definir polaridades coerentes. Não aplique valor
absoluto indiscriminadamente, pois isso perderia a informação de sentido.

## 3. Como aplicar a redução 6:1

Como o encoder está no eixo de saída:

```text
RPM_motor = 6 × RPM_saida
omega_motor_rad_s = RPM_motor × 2π / 60
```

Logo, −164,33 RPM na saída correspondem aproximadamente a −986 RPM no motor, assumindo a relação 6:1 informada. A rotação do CSV permanece a do encoder; não foi multiplicada dentro do arquivo original.

Não altere `ENCODER_CPR` para aplicar a redução. O valor 1440 descreve uma volta do próprio encoder. A conversão entre eixos é uma etapa separada.

A inércia de uma carga ideal refletida ao eixo rápido é dividida pelo quadrado da relação:

```text
J_carga_refletida = J_carga_saida / 6²
```

Para um disco uniforme e maciço, uma estimativa geométrica seria `J = m*r²/2`. Para uma peça impressa, preenchimento, eixo e distribuição de massa podem invalidar essa aproximação. Não há massa nem raio medidos neste ensaio.

Mesmo com essa reflexão, o ensaio mede os efeitos combinados de rotor, engrenagens, carga e atrito. Ainda não foi separado o J do rotor.

## 4. O que pode ser identificado com esta bancada

| Resultado pretendido | Situação |
|---|---|
| Velocidade e posição do eixo de saída | Disponíveis pelo encoder; validar uma volta e relação mecânica |
| Velocidade do motor | Inferida multiplicando por 6 |
| Ruído/offset de corrente em repouso | Avaliados de forma nominal neste ensaio |
| Zona morta e ganho PWM → RPM do conjunto | Viáveis com patamares em vários níveis e repetições |
| Modelo empírico discreto PWM → RPM | Viável em princípio, sujeito a amostragem e validação independentes |
| Constante de tempo mecânica equivalente | Candidata a estimação com aquisição mais rápida e vários degraus |
| Constante Ke | Falta tensão terminal real, R anotada e corrente verificada |
| Constante Kt | Pode ser relacionada a Ke em SI sob o modelo ideal, ou medida com torque conhecido |
| Inércia e atrito equivalentes | Exigem constantes elétricas/torque e hipóteses de carga verificadas |
| Inércia/atrito somente do motor | Não separados dos efeitos do redutor/disco neste ensaio |
| Indutância La | Não identificada; falta ensaio elétrico apropriado e resolução temporal demonstrada |
| Rendimento do redutor | Falta medição de torque/potência e caracterização de perdas |

Conhecer R e a relação 6:1 não elimina essas dependências.

O modelo ideal de referência é:

```text
v_a = R_a*i + L_a*di/dt + K_e*omega_motor
J_eq*domega_motor/dt = K_t*i − B_eq*omega_motor − torque_resistente
```

A igualdade numérica entre Ke e Kt pressupõe unidades SI e o modelo eletromagnético ideal. As relações de força contraeletromotriz e torque estão descritas na [referência de motor DC da MathWorks](https://www.mathworks.com/help/simscape-electrical/ref/dcmotor.html).

Um modelo empírico `PWM → RPM` incluirá a ponte e a carga na planta medida. Isso pode ser útil para projetar um controlador dessa bancada, mas seus coeficientes não devem ser renomeados automaticamente como parâmetros físicos intrínsecos do Maxon.

## 5. Limitações concretas da instrumentação atual

### Não há medição da tensão efetiva na armadura

A fonte informada é de 12 V; isso não significa que o motor recebe `12 × PWM/255` como tensão média exata. A L298 possui queda de tensão dependente da corrente e a comutação envolve recirculação. O [datasheet da ST](https://www.st.com/resource/en/datasheet/l298.pdf) informa, por exemplo, queda total típica de 1,8 V na ponte a 1 A.

Antes de estimar Ke e La, é necessário medir ou caracterizar a tensão diferencial aplicada entre os terminais do motor e seu comportamento sob PWM. O CSV atual não tem essa grandeza.

### A corrente precisa de verificação e melhor caracterização temporal

A zeragem foi obtida em repouso, mas o ganho não foi comparado com instrumento de referência. A faixa de 20 A, em conjunto com ADC de 10 bits e sensibilidade de 0,1 V/A, dá cerca de 49 mA por código nas condições nominais.

O firmware coleta oito conversões próximas entre si a cada 50 ms. Isso não equivale a medir a média da corrente durante todos os 50 ms ou durante vários períodos completos de PWM. A ondulação e a fase de amostragem podem afetar o valor observado. Antes de interpretar transitórios elétricos, é preciso avaliar aquisição contínua/filtragem ou sincronização com o PWM.

### Amostragem e alinhamento

- Telemetria do firmware: 50 ms, 20 Hz.
- CSV padrão do painel: seleciona uma linha a cada 100 ms, 10 Hz.
- A RPM de cada linha foi calculada no firmware a partir da última janela de 50 ms. O CSV não faz uma média de 100 ms.
- O comando periódico do painel é enviado a cada 200 ms. O CSV indica o último comando enviado no computador e o estado informado pelo firmware; não é um registro exato do instante elétrico de cada degrau.
- Reduzir o intervalo do CSV não cria dados entre as amostras que o firmware realmente enviou.

Para a próxima etapa, proponho testar aquisição de 10 ms/100 Hz, mantendo um registro bruto e verificando UART, interrupções e perdas na rotação pretendida. Isso ainda não foi implementado nem validado nesta etapa. A taxa final deve resolver a dinâmica observada; não é uma garantia prévia para identificar La.

### Não há ensaio independente de validação

O CSV existente na tag inicial contém uma única partida. A nova gravação observada acrescenta outros níveis e desligamento, mas não constitui um ensaio de validação independente planejado. Dados de entrada e saída são a base da identificação, mas uma excitação limitada pode não distinguir adequadamente os modelos. A [visão geral de identificação da MathWorks](https://www.mathworks.com/help/ident/gs/about-system-identification.html) discute escolha de entradas e suficiência da excitação.

## 6. Próximo ensaio proposto

Antes de acionar novamente pelo roteiro de pesquisa:

1. Recuperar a resistência medida ou medir novamente, com método e condição registrados.
2. Confirmar o modelo/limites do motor e a limitação de corrente real da fonte e da ponte.
3. Medir a referência do ADC e conferir o sensor com corrente conhecida.
4. Registrar a montagem, disco, massa/raio quando disponíveis e a posição do encoder.
5. Definir uma sequência de PWM dentro dos limites da bancada.

O ensaio deverá conter repouso inicial, vários patamares de PWM, retorno a zero e repetições. Usar uma sequência para ajuste e outra para validação. Registrar tensão da fonte e, para identificar parâmetros físicos, tensão efetiva da armadura. A parada por sobrecorrente no software, se adicionada, não substitui o limite elétrico da fonte/driver.

Não foi assumido um limite de corrente que o usuário não informou. Não foi realizado ensaio de rotor travado.

## 7. Como repetir as verificações sem acionar o motor

Feche o painel para liberar a serial e utilize o ambiente Python do app.

```bash
# Apenas STOP/DISCONNECT: zero estimado, CSVs e metadados.
python dashboard/capture_idle.py --prefixo dados/pesquisa/novo_repouso --segundos 8

# Auditoria do CSV sem abrir a serial.
python dashboard/audit_csv.py dados/pesquisa/novo_repouso.csv --salvar docs/pesquisa/novo_repouso.json

# Plotagem.
python dashboard/plot_csv.py dados/pesquisa/novo_repouso.csv --salvar docs/pesquisa/novo_repouso.png --sem-janela

# Testes de software.
python -m unittest discover -s tests -v
```

O script de repouso recusa arquivos de destino já existentes, registra a revisão Git e os hashes dos CSVs e termina se detectar PWM diferente de zero ou movimento durante a estimativa do zero.

O parâmetro opcional `interval_ms` foi acrescentado a `CsvRecorder` para preservar uma cópia a 50 ms. O app continua usando o padrão de 100 ms; sua interface e seus comandos não foram alterados nesta branch.
