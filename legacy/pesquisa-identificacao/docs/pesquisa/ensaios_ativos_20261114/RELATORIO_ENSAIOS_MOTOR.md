# Relatório dos ensaios reais do motor — aquisição e modelo local

Data: **14/11/2026**. Repositório local na branch **`pesquisa/identificacao-motor`**.

## Resultado principal

Foram realizados **12 ensaios reais**, com **25.846 amostras** e aproximadamente **258,34 s de dados registrados**, a **100 Hz / 10 ms**. Nove ensaios concluíram a sequência prevista e três foram interrompidos pelos critérios registrados. Os arquivos interrompidos foram preservados.

Após os primeiros testes curtos, o usuário pediu rampa e patamares de 5 s. Foram executados ensaios de 5 s por nível, testes de partida, comparação entre sentidos e dois conjuntos separados: um para identificar o modelo e outro para validar seus parâmetros congelados.

Foi obtido um **modelo empírico local PWM → velocidade**, válido como aproximação da bancada no sentido da versão inicial e na faixa **PWM 64–96**, com rotação contínua:

```text
y = −RPM_saida_do_CSV

0,060706 * dy/dt + y = 1,796488 * PWM − 4,326724
```

Para variações em torno de um ponto de operação dentro dessa faixa:

```text
G(s) = Δy(s) / ΔPWM(s) = 1,796488 / (0,060706*s + 1)
```

`y` está em RPM de saída orientado positivo. Para trabalhar diretamente com o sinal negativo registrado no CSV, o ganho de pequenas variações é **−1,796488 RPM/unidade PWM**.

Na validação independente:

- **RMSE:** 5,7511 RPM na saída.
- **MAE:** 4,7039 RPM na saída.
- **Erro médio medido − modelo:** −1,7044 RPM, na orientação positiva adotada.
- **Índice NRMSE:** 72,18%.

É um resultado de identificação **preliminar e local**, não uma determinação completa dos parâmetros físicos intrínsecos do Maxon. O erro tem estrutura temporal; o modelo ainda pode ser refinado e não deve ser extrapolado para partida, sentido contrário ou outra carga.

## 1. Condições conhecidas e limitações de medição

| Item | Condição utilizada |
|---|---|
| Arduino | Nano, ATmega328P, clock configurado de 16 MHz |
| Comunicação | `/dev/ttyUSB0`, 115200 baud |
| Fonte do motor | 12 V informados pelo usuário |
| Driver | L298N |
| Redução | 6:1 informada |
| Encoder | Depois da redução, 1440 contagens por volta de saída configuradas |
| Carga | Disco de PLA; massa e raio não medidos |
| Sensor de corrente | ACS712-20A informado pelo usuário |
| Conversão de corrente | Vref nominal de 5 V e sensibilidade nominal de 0,100 V/A |
| Zero do sensor | Estimado novamente em repouso antes de cada ensaio |
| Resistência de armadura | Valor não disponível nesta sessão |
| Tensão efetiva da armadura | Não medida |
| Limite elétrico da fonte | Não informado |
| Temperatura do motor/ponte | Não instrumentada |

As correntes deste relatório são **calculadas usando a sensibilidade nominal do sensor**. Isso não significa corrente nominal de placa do motor. O ganho e a referência do ADC não foram verificados com instrumentos externos nesta sessão.

O usuário havia observado aproximadamente 1,5 A em PWM 255. Na gravação anterior, a média de um patamar foi 1,474 A e houve uma amostra de partida de 2,691 A. Corrente de regime e pico de partida não foram tratados como a mesma grandeza.

A L298 especifica 2 A DC por canal e possui condições específicas para corrente de pico e dissipação. Os limites de software usados aqui não substituem proteção elétrica nem validam a capacidade térmica de qualquer módulo. Referência: [datasheet da ST](https://www.st.com/resource/en/datasheet/l298.pdf).

## 2. Preparação e alterações no firmware

A versão inicial continua preservada em `v0.1.0-app-inicial`, commit `57d9fcc`.

Antes de alterar o código, foi encontrada uma modificação local em `motor.c`: as máscaras de IN1/IN2 haviam sido trocadas, invertendo o sentido efetivo da versão inicial. A modificação foi preservada em [patch](alteracao_motor_preexistente.patch). Os nomes das macros foram corrigidos mantendo esse sentido como padrão.

Foram criados dois ambientes de pesquisa no PlatformIO:

| Ambiente | Sentido | Telemetria |
|---|---|---|
| `nano_pesquisa` | Sentido da alteração local: IN1 baixo / IN2 alto | 10 ms |
| `nano_pesquisa_oposto` | Sentido da versão inicial: IN1 alto / IN2 baixo | 10 ms |

A comparação foi sempre iniciada em repouso, após reset e verificação de zero. Não foi comandada uma inversão instantânea com o eixo girando.

Alterações comuns aos ambientes de pesquisa:

- Taxa de telemetria aumentada de 20 para 100 Hz.
- Timeout de PWM reduzido de 1000 para 300 ms.
- Limite de PWM no firmware.
- Corte adicional por janela ADC fora da faixa, com trava até reset.
- Emissão do mesmo protocolo `MOTOR,1`; o painel anterior continua interpretando a telemetria.

### Limites usados durante a sessão

| Etapa | PWM máximo permitido no firmware | Corte no roteiro | Faixa ADC do firmware |
|---|---:|---:|---|
| Ensaios 01–04 | 80 | 0,85 A nominal em módulo | 492–534 |
| Ensaios 05–12 | 110 | 1,25 A nominal em módulo | 487–539 |

A revisão foi feita após analisar os primeiros resultados, para explorar a partida sem repetir PWM 255. O limite não foi aumentado além de 1,25 A nesta sessão.

A faixa ADC final corresponde aproximadamente a ±1,27 A perto do zero ADC 513, com os parâmetros nominais utilizados. A corrente pode ultrapassar o limiar entre duas leituras; não se trata de um regulador ou limitador instantâneo de corrente.

O roteiro também interrompe o ensaio diante de:

- Falta de telemetria por aproximadamente 100 ms.
- Intervalo de telemetria informado acima de 30 ms.
- Velocidade do motor inferida acima de 1500 RPM em módulo.
- PWM informado diferente do alvo após o período de acomodação de comunicação.
- Falta de movimento pelo prazo configurado por patamar.

Para explorar a zona de partida por 5 s, o prazo sem movimento foi ajustado a 5,5 s por patamar; os limites de corrente, tempo total e PWM continuaram ativos. Houve pausas de repouso e duração total limitada por sequência.

Todas as saídas dos roteiros terminam em `DISCONNECT` dentro de `finally`, inclusive após os cortes, e o firmware tem seu próprio timeout de comando.

## 3. Aquisição e rastreabilidade

Cada ensaio tem três arquivos com o mesmo prefixo:

- **`.csv`:** todas as amostras válidas recebidas a 10 ms.
- **`.json`:** condições, zero estimado, limites, sequência, revisão Git, hash do firmware, eventos e SHA-256 do CSV.
- **`.log`:** registro textual real de comandos, etapas e motivo da interrupção.

O relógio `tempo_s` é relativo à primeira amostra gravada e utiliza o contador do Arduino. Os comandos têm ainda marcação de tempo do computador nos metadados. Ambos os relógios e a latência serial não foram calibrados entre si.

O aquecimento inicial e as aproximadamente 2 s usadas para estimar o zero precedem o CSV de cada ensaio. Os parâmetros da zeragem são registrados nos metadados. Por isso, a duração do programa é maior que o período de dados listado na tabela.

Todos os CSVs tiveram intervalos de 10 ms no relógio do Arduino, sem lacunas nas séries preservadas. Duração programada de 5 s refere-se ao relógio do computador; as tabelas usam os tempos realmente informados pelo Arduino, com pequenas diferenças entre os relógios e os limites das janelas.

Nenhuma amostra foi criada para preencher dados ausentes. As interrupções e resultados desfavoráveis não foram apagados.

### Colunas do CSV

```text
tempo_s,tempo_arduino_ms,pwm_enviado,pwm_aplicado,corrente_adc,tensao_sensor_v,corrente_a,encoder_contagens,angulo_graus,velocidade_rpm
```

O contador do encoder e os sinais de velocidade/corrente foram preservados com seus sinais. A multiplicação por 6 para converter ao eixo do motor é feita na análise, não no CSV original.

## 4. Inventário dos ensaios

O pico abaixo é o maior módulo da corrente nominal calculada no CSV; não é uma medição do pico elétrico entre amostras.

| CSV do ensaio | Estado | Amostras | Tempo registrado (s) | Pico de corrente (A) | Pico RPM da saída |
|---|---|---:|---:|---:|---:|
| [01_sondagem](../../../dados/pesquisa/ativos_20261114/01_sondagem.csv) | interrompido | 229 | 2.28 | 0.880 | 4.17 |
| [02_verificacao_parada](../../../dados/pesquisa/ativos_20261114/02_verificacao_parada.csv) | concluido | 200 | 1.99 | 0.049 | 0.00 |
| [03_patamares_baixos](../../../dados/pesquisa/ativos_20261114/03_patamares_baixos.csv) | interrompido | 170 | 1.69 | 0.637 | 0.00 |
| [04_rampa](../../../dados/pesquisa/ativos_20261114/04_rampa.csv) | concluido | 512 | 5.11 | 0.784 | 0.00 |
| [05_rampa_ampliada](../../../dados/pesquisa/ativos_20261114/05_rampa_ampliada.csv) | interrompido | 284 | 2.83 | 1.271 | 8.33 |
| [06_patamares_5s](../../../dados/pesquisa/ativos_20261114/06_patamares_5s.csv) | concluido | 4491 | 44.90 | 1.173 | 33.33 |
| [07_sentido_original_5s](../../../dados/pesquisa/ativos_20261114/07_sentido_original_5s.csv) | concluido | 2495 | 24.94 | 0.880 | 158.33 |
| [08_partida_5s](../../../dados/pesquisa/ativos_20261114/08_partida_5s.csv) | concluido | 4491 | 44.90 | 0.535 | 4.17 |
| [09_rampa_partida_5s](../../../dados/pesquisa/ativos_20261114/09_rampa_partida_5s.csv) | concluido | 4491 | 44.90 | 0.733 | 120.83 |
| [10_identificacao_local](../../../dados/pesquisa/ativos_20261114/10_identificacao_local.csv) | concluido | 3992 | 39.91 | 1.026 | 183.33 |
| [11_validacao_local](../../../dados/pesquisa/ativos_20261114/11_validacao_local.csv) | concluido | 3992 | 39.91 | 1.024 | 179.17 |
| [12_estado_final](../../../dados/pesquisa/ativos_20261114/12_estado_final.csv) | concluido | 499 | 4.98 | 0.051 | 0.00 |

Os metadados e logs ficam na mesma pasta dos CSVs, substituindo `.csv` por `.json` e `.log`.

### Ensaios 01–05: sondagens iniciais e cortes

1. **01:** sondagem curta em PWM 32, 48 e 64. Corte em aproximadamente −0,880 A. Houve somente quatro contagens líquidas de avanço.
2. **02:** verificação de parada, sem comando de movimento.
3. **03:** patamar baixo em 48, interrompido pelo prazo inicial de 0,7 s sem movimento.
4. **04:** rampa curta em degraus até 60, concluída sem rotação sustentada.
5. **05:** rampa ampliada, interrompida quando a corrente nominal chegou a −1,271 A, ao atingir o nível 96.

Esses ensaios documentam por que não era adequado simplesmente repetir PWM 255 ou ajustar um modelo de rotação a partir dos primeiros dados.

![Sondagem inicial com corte](01_sondagem.png)

### Ensaio 06: patamares de 5 s no sentido local

Sequência: zero, 48, zero, 64, zero, 80, zero, 88, zero; cada estágio com 5 s.

Houve movimento intermitente em PWM 80, mas o comportamento não foi semelhante ao giro contínuo do CSV anterior. A configuração local não foi classificada como uma planta simétrica ou linear com base nesse ensaio.

![Patamares de cinco segundos no sentido local](06_patamares_5s.png)

Apenas o valor de RPM ao terminar um estágio não descreve toda a trajetória. O CSV completo e as contagens acumuladas foram usados na análise.

### Ensaio 07: comparação de sentido

No sentido da versão inicial, PWM 64 e 80 mantiveram rotação contínua. Na última janela de 1 s desse ensaio, as médias foram aproximadamente −110,83 e −141,46 RPM na saída. A corrente nominal máxima foi aproximadamente 0,880 A.

A diferença entre sentidos está demonstrada pelos dados, mas sua causa não foi isolada. Pode envolver condições mecânicas, redutor, contato do disco, acionamento ou outros efeitos; não foi diagnosticado defeito específico em um componente. Antes de generalizar os parâmetros do motor para os dois sentidos, essa assimetria deve ser investigada.

![Comparação no sentido inicial](07_sentido_original_5s.png)

### Ensaios 08 e 09: região de partida

No ensaio 08, os patamares isolados de PWM 16, 24, 32 e 40 não sustentaram rotação contínua.

No ensaio 09, foi usada uma rampa em degraus de 5 s: 40, 44, 48, 52, 56, 60 e 64.

Resultado observado:

```text
PWM 40: não sustentou giro.
PWM 44: passou a sustentar giro.
```

Portanto, para essa trajetória e essa montagem, o limiar de partida ficou na faixa **40 < PWM_partida <= 44**, aproximadamente entre 15,7% e 17,3% de duty. Não é uma constante universal: a sequência crescente, o aquecimento, o atrito e a carga influenciam a partida.

Na última janela de 1 s de cada patamar do ensaio 09:

| PWM | RPM média da saída |
|---:|---:|
| 40 | 0,00 |
| 44 | −56,25 |
| 48 | −70,08 |
| 52 | −80,42 |
| 56 | −91,96 |
| 60 | −101,25 |
| 64 | −110,54 |

Isso evidencia uma região de partida diferente da resposta local em giro contínuo.

![Rampa de partida com patamares de cinco segundos](09_rampa_partida_5s.png)

### Ensaios 10 e 11: identificação e validação

**10 — identificação:** `0 → 64 → 80 → 96 → 72 → 88 → 64 → 0`.

**11 — validação independente:** `0 → 64 → 88 → 72 → 96 → 80 → 64 → 0`.

Cada patamar foi programado para 5 s. Ambos terminaram normalmente. A corrente nominal máxima foi aproximadamente 1,026 A no conjunto de identificação e 1,024 A no de validação.

Foram usadas as janelas de **9 a 34 s** para modelagem. Elas incluem rotação contínua, excluindo a primeira partida e o desligamento final. O modelo foi ajustado exclusivamente no ensaio 10, salvo e congelado **antes de executar o ensaio 11**.

![Dados completos para identificação](10_identificacao_local.png)

![Dados completos para validação](11_validacao_local.png)

### Ensaio 12: estado final

Após retornar ao ambiente `nano_pesquisa`, com o sentido local preservado, foram registrados mais 5 s em PWM zero. As 499 amostras registradas ficaram com PWM zero e RPM zero, sem deslocamento líquido do encoder.

O último comando foi `DISCONNECT`, e a porta foi liberada.

## 5. Método do ajuste matemático

O modelo escolhido foi de primeira ordem, com relação estática afim na faixa de giro contínuo:

```text
tau * dx/dt + x = K*u + b
```

- `u`: PWM aplicado informado pelo firmware, em unidades de 0 a 255.
- `x`: velocidade de saída orientada positiva para o sentido ensaiado.
- `K`: ganho local em RPM da saída por unidade PWM.
- `b`: termo estático local em RPM.
- `tau`: constante de tempo empírica em segundos.

Foi usada simulação com entrada mantida entre amostras e integração exata do polo de primeira ordem. Como o encoder mede variação de contagem em uma janela de 10 ms, a comparação utiliza a **média da velocidade simulada na mesma janela**, em vez de tratá-la como medição instantânea.

O atraso efetivo foi testado em candidatos de 0, 1, 2 e 3 amostras, escolhendo o menor erro no conjunto de identificação. Os parâmetros foram ajustados por mínimos quadrados não lineares com perda robusta `soft_l1`. A seleção do atraso também usou somente o conjunto de identificação.

A condição inicial de cada simulação foi estimada com a média dos primeiros 0,3 s da janela, em regime. Isso foi feito também na validação, mas **K, b, tau e atraso não foram reajustados**.

Não houve suavização artificial dos sinais medidos para aumentar a qualidade aparente do ajuste. A orientação `y = −RPM_CSV` é uma troca explícita de convenção, não o apagamento de valores negativos.

Arquivos do método:

- [Parâmetros congelados](modelo_local.json).
- [Métricas de ajuste](ajuste_metricas.json).
- [Métricas de validação](validacao_metricas.json).
- [Modelo discreto derivado](modelo_discreto_derivado.json).
- [Diagnóstico dos erros](diagnostico_residuos.json).

## 6. Parâmetros e equações obtidos

| Parâmetro empírico | Estimativa |
|---|---:|
| Ganho local K | 1,796488 RPM de saída / unidade PWM |
| Termo estático local b | −4,326724 RPM de saída |
| Constante de tempo tau | 0,060706 s, aproximadamente 61 ms |
| Polo contínuo | −16,4728 s⁻¹ |
| Atraso efetivo selecionado | 0 amostras adicionais |
| Período de amostragem | 0,010 s no relógio do Arduino |
| Faixa dos dados locais | PWM 64 a 96 |

O atraso selecionado zero não comprova latência física nula. O comando pode mudar dentro de uma janela e a serial possui latência; o instante de aplicação tem incerteza da ordem de uma amostra. A constante de tempo cobre aproximadamente seis amostras e deve continuar sendo tratada como estimativa, sem intervalo de confiança físico certificado.

### Modelo de pequenas variações na saída

```text
Δy(s)/Δu(s) = 1,796488 / (0,060706*s + 1)
```

O termo constante b desaparece ao trabalhar em pequenas variações em torno de um ponto de operação. Para usar o sinal original do CSV, troque o sinal do ganho.

### Modelo no eixo do motor

Como o encoder está depois da redução:

```text
RPM_motor = 6 * RPM_saida
omega_motor = RPM_motor * 2*pi/60
```

Na orientação positiva escolhida:

```text
Δomega_motor(s)/ΔPWM(s) = 1,128767 / (0,060706*s + 1)
```

A unidade do ganho é **rad/s por unidade PWM**. Não é Ke, Kt nem ganho por volt.

### Modelo discreto equivalente do estado de velocidade

Para Ts = 0,010 s:

```text
a = exp(−Ts/tau) = 0,8481241
b_d = K*(1−a)    = 0,2728432

Δx[k+1] = 0,8481241*Δx[k] + 0,2728432*Δu[k]
```

Esse estado representa a velocidade do polo modelado. Para reproduzir a média de velocidade da janela do encoder, o modelo de medição é:

```text
Δy_media[k+1] = 0,9219781*Δx[k] + 0,1401653*Δu[k]
```

A aproximação de entrada mantida durante a janela e seu alinhamento com a telemetria fazem parte do método. O roteiro de ajuste reproduz a implementação usada nas figuras.

Não extrapole a relação afim até PWM zero: ela produziria um resultado incompatível com o repouso. Partida, atrito estático, desligamento e sentido contrário ficaram fora do domínio do modelo local.

## 7. Comparação com dados independentes

![Ajuste no conjunto de identificação](ajuste.png)

![Validação independente com parâmetros congelados](validacao.png)

O índice apresentado foi calculado por:

```text
FIT_NRMSE = 100 * (1 − ||y − y_modelo|| / ||y − media(y)||)
```

Na validação, foi **72,18%**. Isso não deve ser descrito como “72% de precisão do sensor” ou probabilidade de acerto. O RMSE de 5,75 RPM na saída corresponde a aproximadamente 34,51 RPM inferidos no eixo do motor pela redução.

### Limites revelados pelos erros

O erro de simulação apresentou autocorrelação de aproximadamente **0,740 no atraso de uma amostra**, indicando estrutura temporal remanescente. A correlação contemporânea erro/entrada foi aproximadamente −0,044. Não foi realizado um teste completo de independência com todos os atrasos.

Esse diagnóstico usa **erros de simulação livre**, não as inovações de um preditor de um passo. A banda de referência aproximada de ruído branco é apenas indicativa; não é um intervalo de confiança dos parâmetros.

Portanto, a validação apoia o uso como aproximação local inicial, mas não confirma que toda a dinâmica e perturbações foram explicadas. Há espaço para modelar perturbações, oscilações mecânicas, dependência do ganho com a condição de operação e dinâmica de ordem superior, sempre validando em dados separados. Referência metodológica: [análise de resíduos e suas exceções para modelos de erro de saída](https://www.mathworks.com/help/ident/ug/what-is-residual-analysis.html).

## 8. Print do painel

A imagem abaixo é uma **captura real da janela do app reproduzindo uma amostra real do ensaio 10**, em t = 18,000 s. A porta não foi aberta para obter o print. O rodapé identifica que é reprodução; não é uma fotografia do motor nem telemetria ao vivo no momento da captura.

![Painel reproduzindo uma amostra do CSV real](print_painel_reproducao.png)

A origem e o hash estão em [proveniência do print](print_painel_proveniencia.json). Os demais PNGs deste relatório são gráficos gerados diretamente dos CSVs reais, não capturas simulando resultados de bancada.

## 9. O que já pode ser usado em pesquisa e o que falta

### Já disponível

- Dados reais em ambos os sentidos, com condições e cortes registrados.
- Rampa e faixa de partida observada no sentido que sustentou giro.
- Dados de 100 Hz para estudo de transientes mais rápidos que o CSV antigo de 10 Hz.
- Ganho e constante de tempo de uma aproximação local do conjunto.
- Conjunto independente de validação e erros quantitativos.
- CSV bruto com ADC, sinal do encoder e comandos preservados.

Esse material pode ser usado como **ensaio piloto documentado**, com as limitações declaradas. Não é calibração rastreável nem validação universal de um motor isolado.

### Parâmetros físicos ainda não identificados

| Parâmetro | Situação e medição necessária |
|---|---|
| Resistência Ra | Não havia valor anotado; recuperar a medição ou medir novamente |
| Indutância La | Exige medir tensão/corrente e resolver a dinâmica elétrica; esta aquisição não demonstra essa capacidade |
| Constante Ke | Falta tensão efetiva da armadura, Ra e corrente verificada |
| Constante Kt | Requer Ke sob hipóteses apropriadas/unidades SI ou ensaio de torque conhecido |
| Inércia J do rotor | Não separada do redutor, disco e carga |
| Atrito B e Coulomb | Não separados de carga, perdas da ponte e perdas do redutor |
| Eficiência da redução | Não medida; falta caracterização de torque/potência e perdas |

A referência física continua sendo:

```text
v_a = R_a*i + L_a*di/dt + K_e*omega_motor
J_eq*domega_motor/dt = K_t*i − B_eq*omega_motor − torque_resistente
```

As relações de força contraeletromotriz e torque e a igualdade ideal de Ke/Kt em unidades SI são apresentadas na [referência de motor DC da MathWorks](https://www.mathworks.com/help/simscape-electrical/ref/dcmotor.html). Os coeficientes do modelo PWM/RPM acima não foram renomeados como constantes físicas.

Para avançar, medir a tensão efetiva diferencial da armadura com instrumentação apropriada, verificar o ganho do sensor de corrente, recuperar Ra e caracterizar a carga. A tensão nominal da fonte de 12 V não foi usada como se fosse tensão terminal exata: a L298 tem perdas e a ponte envolve recirculação sob PWM.

Para um modelo referido ao motor, a inércia ideal do disco na saída seria refletida por `J_disco/6²`. Sem massa, raio e distribuição de massa da peça impressa, não foi atribuída uma inércia ao disco nem ele foi desconsiderado.

## 10. Scripts e comandos para reproduzir a análise

Os comandos de análise abaixo não acionam o motor:

```bash
python -m pip install -r dashboard/requirements-research.txt

# Figura e resumo de todos os CSVs com hashes conferidos.
python dashboard/summarize_runs.py --dados dados/pesquisa/ativos_20261114 --saida docs/pesquisa/ensaios_ativos_20261114

# Ajustar em outro nome para nao sobrescrever o modelo congelado.
python dashboard/identify_motor.py --ajuste dados/pesquisa/ativos_20261114/10_identificacao_local.csv --modelo /tmp/modelo_reproduzido.json --saida /tmp/analise_motor --inicio 9 --fim 34

# Validar sem reestimar os parametros.
python dashboard/identify_motor.py --validacao dados/pesquisa/ativos_20261114/11_validacao_local.csv --modelo /tmp/modelo_reproduzido.json --saida /tmp/analise_motor --inicio 9 --fim 34
```

O programa de ajuste recusa um modelo de destino já existente. A análise usa SciPy e NumPy como dependências opcionais de pesquisa; não foram adicionadas ao funcionamento obrigatório do painel simples.

### Exemplo de captura física utilizada

O comando abaixo **aciona a bancada**, exigindo a mesma montagem e o ambiente correto já gravado. Use um prefixo novo e confira as condições antes de repetir:

```bash
python dashboard/research_run.py --prefixo dados/pesquisa/novo_ensaio --sequencia '0:5,64:5,80:5,96:5,72:5,88:5,64:5,0:5' --prazo-sem-movimento 5.5 --firmware-env nano_pesquisa_oposto
```

`--firmware-env` registra qual binário foi gravado; não troca o sentido nem faz upload automaticamente.

Os limites do roteiro e do firmware são complementares. Não aumente apenas o valor do painel presumindo que os limites de pesquisa também mudaram.

## 11. Testes de software e compilação

- **18 testes de software passaram** na verificação final.
- O teste de identificação usa uma referência sintética conhecida para verificar recuperação de ganho, termo estático, constante de tempo e atraso. Esses dados sintéticos não foram misturados aos CSVs reais.
- Foram verificadas recusa de entrada sem excitação, validade de sequência, limites de leitura, amostragem, CSV, decoder e conversões.
- Os ambientes `nanoatmega328`, `nano_novo`, `nano_pesquisa` e `nano_pesquisa_oposto` compilaram.
- Os uploads de pesquisa tiveram Flash verificada pelo avrdude.
- O firmware de pesquisa final usa 3928 bytes de Flash e 293 bytes de RAM estática informados pelo build. A pilha de execução não está toda incluída nesse valor de RAM.

Os binários finais estão preservados em [nano_pesquisa.hex](nano_pesquisa.hex) e [nano_pesquisa_oposto.hex](nano_pesquisa_oposto.hex). Cada ensaio registra o hash do binário usado e o commit de aquisição; as primeiras revisões com outros limites são reproduzíveis a partir desses commits.

## 12. Estado em que a bancada foi deixada

- Motor desabilitado; PWM zero e eixo parado confirmados no ensaio 12.
- Último comando `DISCONNECT`.
- Porta serial liberada.
- Firmware atualmente gravado: **`nano_pesquisa`**, com o sentido local que já estava no código do usuário.
- Limites ativos: PWM máximo **110**, timeout de comando **300 ms**, janela ADC **487–539** e trava por sobrecorrente até reset.
- O painel ainda possui escala de 0 a 255; no firmware de pesquisa, comandos acima de 110 são recusados e a saída é zerada. Não confundir essa recusa com falha do controle deslizante.
- O modelo local foi obtido no sentido oposto a esse padrão local: **`nano_pesquisa_oposto`**, correspondente ao sentido da versão inicial. Não aplicar seus parâmetros automaticamente ao outro sentido.
- Nenhum PID foi implementado.

As alterações e os dados estão na branch de pesquisa. A versão inicial continua recuperável pela tag, sem publicação remota. O CSV manual preexistente foi preservado; não foi utilizado no ajuste ou na validação desta sessão.

## Arquivos auxiliares

- [Resumo completo dos ensaios](resumo_ensaios.json).
- [Estatísticas dos patamares](estatisticas_patamares.csv).
- [Manifesto de integridade](manifesto_sha256.json).
- [Log de verificação final](verificacao_software.txt).
