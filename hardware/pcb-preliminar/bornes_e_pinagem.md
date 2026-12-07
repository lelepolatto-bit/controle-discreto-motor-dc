# Bornes externos — revisão B

Todos os cabos que saem da PCB terão borne de parafuso, preferencialmente conectores plugáveis com trava e identificação na serigrafia. Passo de **5,08 mm sugerido** para motor/alimentação; passo de **3,5 mm ou 5,08 mm a selecionar** para sinais. Não encomendar footprints até escolher a família real dos bornes e medir espaçamento.

| Referência | Borne | Posição / etiqueta na PCB | Rede | Destino externo |
|---|---|---|---|---|
| J1 | 2 vias | 1 = +12V IN; 2 = GND IN | +12V_MOTOR; GND | Fonte do motor, antes de fusível/proteção |
| J2 | 3 vias | 1 = +12V L298; 2 = GND L298; 3 = 5V L298 NC | +12V_MOTOR_PROT; GND; sem conexão | Borne 3 vias de alimentação do módulo L298N; 5V só após revisar jumper/regulador |
| J3 | 7 vias | 1 = ENA; 2 = IN1; 3 = IN2; 4 = IN3; 5 = IN4; 6 = ENB; 7 = GND | PWM_A; DIR_A1; DIR_A2; DIR_B1; DIR_B2; PWM_B; GND | Conector de controle do módulo L298N |
| J4 | 2 vias | 1 = M1+; 2 = M1- | MOTOR1_OUT1; MOTOR1_OUT2 | Motor 1; sinais vindos de OUT1/OUT2 do módulo |
| J5 | 4 vias | 1 = 5V; 2 = GND; 3 = ENC1_A; 4 = ENC1_B | +5V_LOGIC; GND; ENC1_A; ENC1_B | Encoder motor 1 |
| J6 | 2 vias | 1 = M2+; 2 = M2- | MOTOR2_OUT3; MOTOR2_OUT4 | Motor 2 opcional; sinais vindos de OUT3/OUT4 do módulo |
| J7 | 4 vias | 1 = 5V; 2 = GND; 3 = ENC2_A; 4 = ENC2_B | +5V_LOGIC; GND; ENC2_A; ENC2_B | Encoder motor 2 opcional |
| J8 | 2 vias | 1 = +5V EXT; 2 = GND | +5V_EXTERNAL; GND | Entrada de fonte lógica regulada, requer isolamento USB |
| J9 | 3 vias | 1 = 5V; 2 = I_SENSE; 3 = GND | +5V_LOGIC; CURR_SENSE; GND | Sensor de corrente opcional, saída analógica A0 |
| J10 | 3 vias | 1 = 5V; 2 = V_SENSE; 3 = GND | +5V_LOGIC; VOLT_SENSE; GND | Sensor de tensão condicionado opcional, saída A1 |
| J11 | 2 vias | 1 = STOP; 2 = GND | STOP_REQUEST; GND | Botão externo de solicitação de parada; circuito de corte físico independente necessário |
| J12 | 2 vias | 1 = OUT1 L298; 2 = OUT2 L298 | MOTOR1_OUT1; MOTOR1_OUT2 | Entrada de saída de potência **vinda** do L298N, ponte A |
| J13 | 2 vias | 1 = OUT3 L298; 2 = OUT4 L298 | MOTOR2_OUT3; MOTOR2_OUT4 | Entrada de saída de potência **vinda** do L298N, ponte B |

### Por que há dois bornes por motor?

Os terminais OUT1/OUT2 e OUT3/OUT4 já estão no módulo L298N. Com J12/J13 recebendo esses fios do módulo, a PCB pode encaminhá-los pelos pares J4/J6 até os motores, permitindo que **tudo seja conectado pelos bornes da PCB**. Essas trilhas levarão a corrente do motor; largura e bornes devem ser dimensionados após medir a corrente de travamento. Como alternativa, conectar módulo→motor diretamente e omitir J4/J6/J12/J13 da placa, reduzindo ruído e corrente nas trilhas. A escolha deve ser documentada antes de roteamento.

### Conexões no Arduino Nano

| Nano | Rede |
|---|---|
| D2 | ENC1_A (interrupção externa) |
| D3 | ENC1_B (interrupção externa) |
| D4 | ENC2_A (leitura por pin-change interrupt/polling) |
| D5 | ENC2_B (leitura por pin-change interrupt/polling) |
| D9 | PWM_A (ENA) |
| D7 | DIR_A1 (IN1) |
| D8 | DIR_A2 (IN2) |
| D10 | PWM_B (ENB) |
| D11 | DIR_B1 (IN3) |
| D12 | DIR_B2 (IN4) |
| A0 | CURR_SENSE, opcional |
| A1 | VOLT_SENSE, opcional |
| D6 | STOP_REQUEST (reservado; não usar D4 agora) |

**Ponto de atenção:** Nano ATmega328P só dispõe de interrupções externas em D2/D3. A leitura do segundo encoder exige biblioteca/ISR por mudança de pino ou hardware dedicado; avaliar taxa máxima de pulsos e carga do controlador. D11/D12 ficam ocupados, portanto não utilizar SPI nessas linhas simultaneamente.

### Observações das fotos recebidas

- Nano clássico com micro-USB e L298N vermelho com dissipador e bornes existentes.
- Etiqueta do encoder mostra `Green-B`, `White-A`, `Black-0V` e referência a `Shield-Grounded`. A linha do positivo aparece parcialmente encoberta: **não definir a cor do +5 V até verificar toda a etiqueta**.
- Há um módulo auxiliar de três pinos rotulados `VCC OUT GND` com borne de parafuso na foto. Sua identidade/faixa não estão legíveis: não associar automaticamente a A0 nem usá-lo em série com o motor antes de identificar o CI.
- Módulo L298N mostrado possui regulador/jumpers de versão não completamente identificada; **J2 pino 3 não deve ser ligado ao 5 V do Nano até inspeção**.

### Antes da fabricação

Confirmar corrente nominal/travamento dos dois motores (ou só um); disposição real dos cabos; se o projeto terá segundo motor; pinagem e tensão dos encoders; tamanho físico dos bornes; corrente das trilhas de potência; regulador de 5 V; proteção e sistema de desligamento.
