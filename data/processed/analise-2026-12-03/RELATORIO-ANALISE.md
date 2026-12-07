# Análise dos Dados Experimentais — Motor CC em Malha Aberta

**Ensaios:** 30/11/2026, 14:04 a 17:07 · **Dados brutos:** `Coleta de dados/Coleta de dados/` (7 arquivos CSV, não alterados)
**Reprodução:** `python analise.py` nesta pasta · **Saídas:** `metricas_por_patamar.csv`, `resumo_por_ensaio.csv`, `figuras/`

Convenção: **FATO** é o que os arquivos mostram diretamente. **SUPOSIÇÃO** é interpretação que depende de informação ainda não confirmada.

---

## 1. O que foi medido

Os sete ensaios seguem o mesmo protocolo, registrado nos próprios eventos dos arquivos: 20 s em repouso, uma escada de PWM em malha aberta de 50 a 240 em passos de 10, seguida de 250 e 255 (22 patamares de 10 s), e 5 s de desaceleração após o comando de parada. O sentido de rotação é negativo no encoder em todos os ensaios; a análise usa o módulo da velocidade.

A carga é um parafuso preso ao disco em raio conhecido, o que cria desbalanceamento de massa.

| Condição | Arquivo | Início | Massa (g) | Raio (mm) | m·r (g·mm) | m·g·r (mN·m) |
|---|---|---|---|---|---|---|
| C0 | `Sem_Peso.csv` | 14:04 | 0 | — | 0 | 0 |
| C1 | `02_parafuso_raio_25mm…` | 14:53 | 16,00 | 25 | 400 | 3,92 |
| C2 | `03_parafuso_raio_35mm…` | 15:01 | 16,00 | 35 | 560 | 5,49 |
| C3 | `04_parafuso_raio_50mm…` | 16:31 | 16,00 | 50 | 800 | 7,85 |
| C4 | `05_parafuso_30p52g_raio_25mm…` | 16:42 | 30,52 | 25 | 763 | 7,48 |
| C5 | `06_parafuso_30p52g_raio_35mm…` | 16:56 | 30,52 | 35 | 1068 | 10,48 |
| C6 | `07_parafuso_30p52g_raio_50mm…` | 17:03 | 30,52 | 50 | 1526 | 14,97 |

Cada condição tem **uma única execução**, e a ordem dos ensaios coincide com o aumento da carga.

---

## 2. Qualidade e integridade dos dados

**FATO.** Nenhuma lacuna de comunicação: o intervalo entre leituras do Arduino é exatamente 50 ms em todas as 1.225 linhas de cada arquivo, e a coluna `lacuna_ms` está vazia. A cópia em `Coleta de dados.zip` é idêntica byte a byte aos CSVs da pasta.

**FATO.** A aquisição ocorre a cada 50 ms, mas o arquivo guarda **uma amostra a cada quatro** (`intervalo_saida_ms = 200`). A coluna `rpm_medido` é a média de velocidade na janela de 50 ms que antecede cada registro.

**FATO.** O logger converte contagens em velocidade e ângulo usando **1.432 contagens por volta**, não as 1.440 informadas na coluna `encoder_cpr`. O passo de velocidade é 0,83799 rpm = 60/(1.432 × 0,05), e o ângulo relativo coincide com o resto da divisão da contagem por 1.432 com erro nulo em seis dos sete arquivos. A diferença é de 0,56% em toda velocidade calculada. Esta análise preserva as velocidades como o logger as gravou.

**FATO.** As colunas `tensao_v` e `corrente_a` estão vazias. A corrente existe apenas como leitura bruta do ADC (`corrente_adc`), com repouso em 512,8 ± 0,1 contagens, coerente com um sensor de efeito Hall de saída centrada em meia escala. A análise reporta corrente como **ΔADC**, contagens acima do repouso, sem converter para ampères.

**FATO.** O código do firmware e do logger não está na pasta do projeto, no `Projeto.rar` nem no `native-client-master.zip`, que é um utilitário sem relação com o ensaio.

---

## 3. Resultados

### 3.1 Característica estática velocidade × PWM

**FATO.** Entre PWM 50 e 240 a relação é linear em todos os ensaios, com R² ≥ 0,998 e resíduo RMS de 2,2 a 4,1 rpm (Figura 2). O ganho estático médio é **1,43 ± 0,03 rpm por unidade de PWM**, isto é, cerca de 0,150 rad/s por unidade, com interceptos entre −1 e +12 rpm.

| Condição | Ganho (rpm/PWM) | Resíduo RMS (rpm) | |ω| em PWM 150 (rpm) | |ω| em PWM 240 (rpm) |
|---|---|---|---|---|
| C0 | 1,46 | 4,1 | 213,4 | 353,3 |
| C1 | 1,44 | 2,8 | 217,4 | 349,3 |
| C2 | 1,38 | 2,6 | 215,1 | 348,8 |
| C3 | 1,42 | 2,2 | 212,4 | 343,7 |
| C4 | 1,40 | 4,0 | 221,2 | 344,7 |
| C5 | 1,41 | 3,7 | 225,9 | 347,1 |
| C6 | 1,48 | 2,7 | 227,8 | 363,8 |

Nenhum PWM abaixo de 50 foi ensaiado, então **a zona morta não está caracterizada**. Os interceptos próximos de zero não autorizam extrapolar a reta até a origem.

### 3.2 Mudança de regime no topo da faixa

**FATO.** Em PWM 250 e 255 o comportamento deixa de seguir a reta. Em C0 e C6 a velocidade salta cerca de 67 a 69 rpm entre PWM 240 e 255, contra 21 a 28 rpm nos demais ensaios, e nesses mesmos dois ensaios a corrente **cai** (ΔADC de 81,6 para 70,5 em C0; de 77,0 para 67,3 em C6). C4 mostra o mesmo efeito de forma parcial. Velocidade maior com corrente menor indica mudança no acionamento, não na carga.

**FATO (informado).** O driver é uma ponte H BTS7960.

**SUPOSIÇÃO.** Próximo de 100% de ciclo útil, a tensão efetiva entregue pela ponte deixa de ser proporcional ao PWM. No Arduino, `analogWrite(255)` não gera PWM: mantém o pino em nível alto constante. O salto aparecer já em 250, e só em alguns ensaios, indica que há outro fator envolvido; a frequência de PWM e o tratamento do topo da faixa no sketch devem esclarecer. Por isso o ajuste estático exclui 250 e 255, e **o projeto do controlador deve limitar o sinal de controle a PWM ≤ 240**.

### 3.3 Ondulação síncrona e desbalanceamento: o resultado principal

**FATO.** A velocidade oscila uma vez por volta do eixo, e essa oscilação cresce com o desbalanceamento. Para medi-la sem confundir com ruído ou deriva, cada patamar foi ajustado pelo modelo $|\omega| = c_0 + a\,\mathrm{sen}\,\theta + b\cos\theta$, em que $\theta$ é o ângulo do eixo no centro da janela de 50 ms de cada registro, obtido da própria contagem do encoder. A amplitude síncrona é $A_1 = \sqrt{a^2+b^2}$. Uma perturbação ligada à posição angular, como o peso do parafuso, mantém a mesma fase em todos os patamares; ruído e deriva lenta não têm fase definida.

O ajuste usa 1.440 contagens por volta. Uma varredura de 1.420 a 1.450 em C6 dá máximo raso em 1.440–1.442, e o resultado muda menos de 4% com 1.432, a constante do logger.

| Condição | m·g·r (mN·m) | A1, PWM 50–100 (rpm) | Piso de ruído (rpm) | Coerência de fase |
|---|---|---|---|---|
| C0 | 0,00 | 0,89 | 0,33 | 0,80 |
| C1 | 3,92 | 1,40 | 0,40 | 0,94 |
| C2 | 5,49 | 1,72 | 0,43 | 1,00 |
| C3 | 7,85 | 2,24 | 0,48 | 0,96 |
| C4 | 7,48 | 2,79 | 0,58 | 0,99 |
| C5 | 10,48 | 2,69 | 0,57 | 0,99 |
| C6 | 14,97 | 4,14 | 0,82 | 1,00 |

O piso de ruído é o A1 obtido com as velocidades do mesmo patamar embaralhadas (100 permutações). A coerência de fase vale 1 quando os seis patamares de PWM 50 a 100 têm a mesma fase e 0 quando a fase é aleatória.

**FATO.** Nos seis ensaios com carga, A1 fica 3 a 5 vezes acima do piso de ruído e a fase é praticamente a mesma em todos os patamares (coerência de 0,94 a 1,00). A oscilação está travada no ângulo do eixo. O ajuste linear de C1 a C6 dá **0,237 rpm/(mN·m) com intercepto de 0,52 rpm (R² = 0,92, p = 0,003)**; forçado pela origem, dá 0,289 rpm/(mN·m) (Figura 4).

**FATO.** O ensaio sem carga também tem componente síncrona, de 0,89 rpm, acima do piso de 0,33 rpm, e com fase menos estável (coerência 0,80). Os resíduos dos ensaios carregados em relação à reta pela origem ficam entre −0,34 e +0,63 rpm, sempre menores que esses 0,89 rpm.

**FATO.** A ordem dos ensaios coincide com a carga, e A1 também cresce com o horário (correlação de postos 0,96 com a ordem e 0,89 com o torque). O par C3 e C4, de torques quase iguais, tem C4 acima de C3, e C4 foi executado depois.

**SUPOSIÇÃO.** O travamento de fase é o argumento que separa causa mecânica de deriva: uma deriva de atrito ao longo da tarde mudaria o nível de ruído, mas não criaria uma oscilação com fase fixa no ângulo do eixo, nem a faria crescer de forma proporcional ao torque m·g·r. O peso do parafuso, com o eixo na horizontal, é a explicação mais simples. Os 0,89 rpm de C0 indicam um desbalanceamento ou excentricidade intrínseca do disco ou do acoplamento. Como a posição do parafuso em relação a essa excentricidade não foi registrada, as duas parcelas se somam com fase desconhecida, o que explica o intercepto positivo e a dispersão de C3, C4 e C5 em torno da reta. **A inclinação, porém, não pode ser separada da ordem dos ensaios com estes dados**, e por isso é reportada como faixa: 0,24 a 0,29 rpm/(mN·m).

**Faixa de análise.** A métrica usa PWM 50 a 100 (até cerca de 150 rpm). Nessa faixa a atenuação pela dinâmica do motor e pela média de 50 ms é pequena. Acima dela, A1 fica mais irregular, e em PWM 200 a 210 (cerca de 300 rpm, isto é, 5 Hz) aparecem picos sem significado físico: a rotação coincide com a taxa de gravação de 5 Hz, o ângulo quase não muda entre registros e o ajuste fica mal condicionado (Figura 3). É um exemplo direto de amostragem estroboscópica.

**FATO (informado).** O eixo do motor estava na horizontal, com o parafuso preso no disco paralelo ao eixo, e o encoder montado no mesmo eixo. O peso do parafuso, portanto, gera um torque $m g r \,\mathrm{sen}\,\theta$ ao longo da volta, exatamente o mecanismo que o ajuste síncrono detecta.

**Interpretação.** Com o eixo horizontal, k mede a sensibilidade da velocidade ao torque de carga. Na faixa de 8 a 16 rad/s de rotação, com τ ≤ 48 ms, a dinâmica atenua a ondulação em no máximo cerca de 20%. Corrigindo essa atenuação, a faixa de k corresponde a um amortecimento efetivo $B_{ef} = k_t k_e / R_a + b$ entre **0,026 e 0,040 N·m·s/rad**, da ordem de 0,03 N·m·s/rad. Esse parâmetro entra diretamente no modelo de espaço de estados da Seção 6.1 do roteiro.

### 3.4 Velocidade média: a carga não aparece, a deriva aparece

**FATO.** A velocidade média por patamar **não diminui** com a carga. Em PWM 150, os ensaios mais carregados giram mais rápido: 225,9 rpm em C5 e 227,8 rpm em C6, contra 213,4 rpm sem carga. A corrente segue o caminho oposto: ΔADC em PWM 150 cai de 57 a 59 contagens nos primeiros ensaios para 53 em C5 e C6 (Figuras 2, 5 e 6). Velocidade e corrente se correlacionam com a ordem dos ensaios (ρ = +0,75 e −0,75).

**Interpretação.** Com o eixo horizontal, o desbalanceamento produz torque de média nula ao longo da volta, então não deveria alterar a velocidade média de forma apreciável, e de fato não altera no sentido esperado. A tendência observada, mais velocidade com menos corrente no mesmo PWM ao longo da tarde, aponta para **redução do atrito**: amaciamento ou aquecimento de mancais e escovas. Um aumento da tensão de alimentação ou um enfraquecimento dos ímãs elevaria a corrente, e não a reduziria. Como cada condição tem uma só execução e a ordem coincide com a carga, **os dados não permitem separar deriva de efeito de carga na média**. A ondulação da Seção 3.3 sofre o mesmo confundimento na sua inclinação, mas não na sua existência: o travamento de fase no ângulo do eixo é uma assinatura que a deriva não produz.

### 3.5 Corrente

**FATO.** O ΔADC cresce de forma quase linear com o PWM, de cerca de 20 contagens em PWM 50 a cerca de 80 em PWM 240, e é praticamente igual entre as condições até PWM 100 (Figura 5). A corrente média, portanto, não detecta o desbalanceamento, pela mesma razão da velocidade média.

**SUPOSIÇÃO.** O sensor informado, um módulo simples com bornes de parafuso, corresponde ao ACS712, com saída em meia escala (repouso de 512,8 contagens confirma isso). A conversão depende da versão, gravada no chip (`ACS712ELCTR-05B`, `-20A` ou `-30A`). Com ADC de 10 bits e 5 V, cada contagem vale 4,88 mV:

| Versão | Sensibilidade | mA por contagem | Faixa observada (ΔADC 20 a 85) |
|---|---|---|---|
| 5 A | 185 mV/A | 26,4 | 0,5 a 2,2 A |
| 20 A | 100 mV/A | 48,8 | 1,0 a 4,1 A |
| 30 A | 66 mV/A | 74,0 | 1,5 a 6,3 A |

Com a versão de 30 A, uma contagem vale 74 mA, e a corrente fica mal resolvida para identificar o motor. Para isso, a versão de 5 A ou a saída de corrente do próprio BTS7960 (pinos IS) seriam mais adequadas.

### 3.6 Dinâmica: o que a amostragem de 200 ms permite e não permite

**FATO.** A primeira amostra de cada patamar já está em regime: difere da média do patamar em 3,7 a 9,6 rpm, valor da mesma ordem da dispersão dentro do patamar. O transitório de cada degrau termina antes de 200 ms e **não é observável** nestes arquivos.

**FATO.** A parada fornece um limite superior para a constante de tempo. O limite só é válido quando a janela de 50 ms do primeiro registro de desaceleração começa depois do comando de parada. Isso ocorre em três ensaios: C0 (registro 152 ms após o comando), C5 (161 ms) e C6 (185 ms). Neles a velocidade cai de cerca de 380 a 440 rpm para 9 a 15 rpm, o que, supondo decaimento exponencial, dá **τ ≤ 44 a 48 ms**. Nos demais ensaios o registro ocorreu 27 a 70 ms após o comando, e a janela ainda inclui o motor girando, sem limite útil (Figura 7).

**SUPOSIÇÃO.** Segundo o Wesley, o motor apenas para. No BTS7960, PWM zero nas duas entradas com os pinos de habilitação ativos liga os dois transistores inferiores e curto-circuita o motor (frenagem dinâmica); desabilitar a ponte deixa o motor em roda livre. O sketch dirá qual dos dois ocorre. Em curto-circuito dos terminais, o decaimento tem o mesmo amortecimento da operação acionada, $J/(b + k_t k_e/R_a)$; em roda livre, o motor só perde energia por atrito, $J/b$, e decai mais devagar. Nos dois casos, 48 ms é **limite superior** da constante de tempo em operação. Só uma frenagem por tensão reversa invalidaria o limite.

**Consequência para o projeto.** Com τ da ordem de 40 ms ou menos, a regra de 10 a 20 amostras por constante de tempo exige período de amostragem de **2 a 4 ms** para a malha de controle. O período de aquisição atual (50 ms) e o de gravação (200 ms) servem para caracterização estática, mas **não servem para identificar a dinâmica nem para fechar a malha**. Um ensaio de resposta ao degrau gravado a 1 a 5 ms é necessário antes do projeto do LQR.

### 3.7 Evento espontâneo em C5

**FATO.** No patamar de PWM 70 de C5, a velocidade muda sozinha de cerca de 96 para cerca de 110 rpm no 23º registro (cerca de 4,4 s após o início do patamar), sem mudança de PWM e com corrente um pouco menor depois. O desvio-padrão desse patamar (7,2 rpm) é o maior da faixa de baixa velocidade em todos os ensaios.

**SUPOSIÇÃO.** O parafuso pode ter se acomodado no disco ou o atrito de um mancal mudou. Em qualquer caso, a montagem da carga não foi perfeitamente estacionária nesse ensaio.

---

## 4. Síntese

| Resultado | Valor | Confiabilidade |
|---|---|---|
| Ganho estático, PWM 50 a 240 | 1,43 ± 0,03 rpm/PWM (≈ 0,150 rad/s por unidade) | Alta: 7 ensaios, R² ≥ 0,998 |
| Faixa linear útil do atuador | PWM 50 a 240 | Alta; zona morta abaixo de 50 não medida |
| Ondulação síncrona 1×volta ligada ao desbalanceamento | presente em C1–C6, fase travada (coerência 0,94–1,00), 3–5× o piso de ruído | Alta quanto à existência |
| Inclinação A1 × m·g·r | 0,24 a 0,29 rpm/(mN·m) | Moderada: confundida com a ordem dos ensaios |
| Amortecimento efetivo | 0,026 a 0,040 N·m·s/rad | Moderada: eixo horizontal confirmado; inclinação confundida com a ordem |
| Constante de tempo | τ ≤ 44 a 48 ms | Limite superior; depende do modo de parada |
| Efeito da carga na velocidade média | Não detectável; mascarado por deriva | Baixa: confundido com a ordem dos ensaios |

---

## 5. Implicações para o artigo

1. **Hardware.** O último registro do conselho (`.conias/REUNIAO.md`) indicava motor de passo sem encoder, no Caminho B. Estes dados são de um **motor CC com encoder e sensor de corrente**, o que volta a viabilizar a Proposta 1 original do roteiro, a de LQR/LQG em motor CC, e a métrica de discrepância simulação × hardware.
2. **Modelo.** O ganho estático e o amortecimento efetivo já restringem dois parâmetros do modelo. Falta a dinâmica, que só um ensaio rápido fornece.
3. **Atuador.** A saturação prática do sinal de controle é PWM 240, não 255.
4. **Perturbação de carga.** O desbalanceamento é uma perturbação periódica e conhecida, com amplitude proporcional a m·g·r. Isso encaixa diretamente no ensaio de rejeição de perturbação previsto no roteiro (Seção 7.3, item 2), agora com uma perturbação quantificada.
5. **Repetições.** Para que a inclinação da ondulação e qualquer comparação de médias sobrevivam à revisão, cada condição precisa de pelo menos três execuções em **ordem aleatória**, com a tensão de alimentação registrada e a posição angular do parafuso marcada em relação ao zero do encoder.

---

## 6. Respostas recebidas e pendências

**Respondido:** driver BTS7960; eixo na horizontal, parafuso paralelo ao eixo, encoder no mesmo eixo; sensor de corrente de módulo com bornes; parada simples; sketches serão colocados na pasta.

**Ainda em aberto:**

1. Qual é a tensão de alimentação do BTS7960? Sem ela, PWM não pode ser convertido em volts.
2. Qual é a versão do ACS712, gravada no chip (05B, 20A ou 30A)?
3. Em que posição angular o parafuso foi preso a cada troca, em relação ao zero do encoder?
4. Houve repetições de alguma condição?
5. Os sketches vão confirmar a frequência de PWM, o modo de parada do BTS7960 e a constante de 1.432 contagens por volta.

---

## Figuras

| Arquivo | Conteúdo |
|---|---|
| `figuras/01_serie_temporal.png` | Velocidade e PWM ao longo do ensaio, C0 e C6 |
| `figuras/02_mapa_estatico.png` | Velocidade em regime × PWM, sete ensaios, barras de ±1 desvio-padrão |
| `figuras/03_sincrono_por_pwm.png` | Amplitude síncrona A1 × PWM, com piso de ruído e os picos estroboscópicos em ~300 rpm |
| `figuras/04_ondulacao_vs_torque.png` | A1 em PWM 50 a 100 × m·g·r, com os dois ajustes |
| `figuras/05_corrente_adc.png` | ΔADC de corrente × PWM |
| `figuras/06_deriva_entre_ensaios.png` | Velocidade em regime × horário do ensaio |
| `figuras/07_parada.png` | Registros em torno do comando de parada |

**Critérios adotados:** descarte das 2 primeiras amostras de cada patamar (400 ms); agrupamento por `pwm_aplicado`; velocidade em módulo; ajuste estático em PWM 50 a 240; componente síncrona de 1 vez por volta com 1.440 contagens por volta, mediana dos patamares de PWM 50 a 100.
