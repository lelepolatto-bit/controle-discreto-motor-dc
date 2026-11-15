# Guia para reconstruir a bancada em C puro e Python

Este guia descreve a versão atual do projeto, consolidada em 14/11/2026.
Você pode começar em uma pasta vazia e escrever os arquivos por etapas. O
apêndice contém o código completo dos arquivos essenciais, com o nome e o
caminho de cada um. Você não precisa da versão antiga para reconstruir o sistema.

A implementação do ATmega328P usa **C, AVR Libc e registradores**, sem framework
Arduino. O computador usa **Python, Tkinter, pyserial e Matplotlib**. O firmware
aplica PWM manual; **PID ainda não está implementado**.

Este documento substitui as instruções antigas de aquisição de 50 ms, gravação
de 100 ms e três gráficos separados. Os relatórios de ensaios anteriores
continuam sendo registros históricos, com as condições daquela aquisição.

## Como estudar e usar o guia

Leia a explicação de uma etapa, escreva seus arquivos e confira a verificação
indicada. Depois compare com o código de referência no apêndice. Não é preciso
memorizar nomes de registradores: você precisa entender o papel deles e saber
consultar sua definição. Os cabeçalhos AVR fazem parte da ferramenta de compilação.

Na primeira passagem, monte o programa completo sem alimentar o motor para
validar compilação e comunicação. Na segunda, use os pontos de verificação
para entender cada periférico. Evite trocar simultaneamente pinagem, protocolo
e cálculos: uma mudança por vez facilita descobrir a causa de um problema.

Índice:

1. [Resultado esperado e parâmetros atuais](#1-resultado-esperado-e-parametros-atuais)
2. [Ligações e pinos](#2-ligacoes-e-pinos)
3. [Ferramentas e pasta de trabalho](#3-ferramentas-e-pasta-de-trabalho)
4. [Divisão do programa e conceitos de C](#4-divisao-do-programa-e-conceitos-de-c)
5. [Relógio, PWM e timeout](#5-relogio-pwm-e-timeout)
6. [Encoder e cálculos](#6-encoder-e-calculos)
7. [ADC e corrente](#7-adc-e-corrente)
8. [UART e protocolo](#8-uart-e-protocolo)
9. [Ciclo principal e LED](#9-ciclo-principal-e-led)
10. [Compilar, resolver cabeçalhos e gravar](#10-compilar-resolver-cabecalhos-e-gravar)
11. [Parser Python e conversões](#11-parser-python-e-conversoes)
12. [Painel Tkinter](#12-painel-tkinter)
13. [CSV de todas as amostras](#13-csv-de-todas-as-amostras)
14. [Gráficos ao vivo e do CSV](#14-graficos-ao-vivo-e-do-csv)
15. [Ensaio e estimativa de tau](#15-ensaio-e-estimativa-de-tau)
16. [Verificação por etapas](#16-verificacao-por-etapas)
17. [Diagnóstico de problemas](#17-diagnostico-de-problemas)
18. [Guardar a versão e continuar depois](#18-guardar-a-versao-e-continuar-depois)
19. [Código completo dos arquivos essenciais](#19-codigo-completo-dos-arquivos-essenciais)
20. [Verificações deste documento](#20-verificacoes-deste-documento)
21. [Ensaios adicionais e análise](#21-ensaios-adicionais-e-analise)

## 1. Resultado esperado e parametros atuais

O caminho dos dados é:

```text
Python: barra de PWM → serial → Nano → L298N → motor
                                   ↑          ↓
                                   └── encoder e sensor de corrente

Nano → amostras serial → Python → indicadores + CSV + gráficos
```

| Item | Configuração atual |
|---|---|
| Microcontrolador | ATmega328P, Nano, clock de 16 MHz |
| Firmware | `.c` e `.h`, AVR Libc, sem `framework = arduino` |
| Ponte H | L298N, ENA em D5, IN1 em D8, IN2 em D9 |
| Comando manual | Inteiro de 0 a 255, sem rampa automática |
| Sentido usado | `MOTOR_DIRECTION=1`: IN1 alto, IN2 baixo |
| Convenção de leitura | `ENCODER_SIGN=-1`: torna positiva a rotação validada |
| Encoder | 360 PPR por canal, quadratura x4, 1440 contagens/volta |
| Local do encoder | Eixo de saída, depois da redução 6:1 |
| Sensor de corrente | Módulo informado como HW-872, variante marcada 20 A, OUT em A0 |
| Conversão nominal usada | ACS712-20A, 0,100 V/A com alimentação nominal de 5 V |
| Serial | 115200 baud, 8N1 |
| Aquisição nominal | 10 ms, 100 amostras/s |
| Gravação CSV | Toda amostra válida recebida; sem descarte obrigatório |
| Atualização da interface | Ciclo de 20 ms; processa várias linhas por ciclo |
| Atualização das curvas | Até 10 desenhos/s, incluindo os pontos de 10 ms |
| Reenvio do comando pelo painel | A cada 0,1 s |
| Timeout normal do acionamento | 1000 ms sem renovar um comando PWM não nulo |
| Indicação de conexão | LED L em D13, mantido por PWM válido ou PING |

O ambiente padrão `nano_novo` permite PWM 0..255 e não aplica o corte experimental
de corrente. `STOP`, erros de recepção, desconexão e timeout continuam existindo.
O ambiente opcional `nano_pesquisa` tem limites próprios, descritos no código;
não o selecione para reproduzir o funcionamento manual normal deste guia.

Os indicadores de RPM e ângulo correspondem **ao eixo do encoder**, portanto ao
eixo de saída. O ângulo mostrado é a posição dentro de uma volta, não um zero
absoluto de fábrica nem uma posição com referência de homing.

## 2. Ligacoes e pinos

### 2.1 Pinagem que deve coincidir com o código

| Componente / sinal | Pino Nano | ATmega328P / função | Configuração |
|---|---|---|---|
| L298N ENA | D5 | PD5 / OC0B | Saída PWM do Timer0 |
| L298N IN1 | D8 | PB0 | Saída digital |
| L298N IN2 | D9 | PB1 | Saída digital; OC1A desconectada |
| Encoder A | D2 | PD2 / INT0 | Entrada com pull-up |
| Encoder B | D3 | PD3 / INT1 | Entrada com pull-up |
| Sensor OUT | A0 | PC0 / ADC0 | Entrada analógica, sem pull-up |
| LED L integrado | D13 | PB5 | Saída, acende em nível alto |
| UART RX / TX | D0 / D1 | PD0 / PD1 | Ligados ao conversor USB/serial do Nano |

Todas as macros ficam em `firmware/include/pins.h`. `config.h` guarda taxa,
timeout, CPR e convenções de sinal. Mudar apenas uma macro não muda as funções
físicas do chip: mover ENA para outro pino exige rever o timer; mover A/B exige
rever as interrupções externas; mover A0 exige ajustar canal e DIDR juntos.

### 2.2 Referência comum de GND e encoder NPN

Una o GND do Nano, GND lógico da ponte, GND da alimentação do encoder e GND
do sensor. A alimentação do motor entra nos bornes de potência da ponte.
O motor é ligado às saídas da ponte, não a um pino do Nano. Se o módulo L298N
usa jumper de ENA, retire esse jumper para que o sinal de D5 controle ENA.
A alimentação lógica e o jumper do regulador dependem do módulo usado:
identifique os bornes da sua placa antes de alimentar ou unir saídas de 5 V.

O encoder NPN open collector pode puxar cada canal para o próprio GND, mas não
produz sozinho o nível alto. Por isso o firmware configura entrada e pull-up:

```c
DDRD &= (uint8_t)~(_BV(PD2) | _BV(PD3));
PORTD |= _BV(PD2) | _BV(PD3);
```

Com o transistor desligado, o pull-up leva a entrada ao nível alto. Com ele
ligado, o canal vai ao GND comum. Sem unir os GNDs, o Nano não possui a referência
do nível baixo produzido pelo encoder; a leitura pode falhar mesmo com todos
os outros fios aparentemente certos. Foi essa ligação que resolveu a ausência
de contagem na bancada.

O modelo informado foi `E389S6G5-360B-G24N`. A tensão de 5,36 V mencionada na
conversa era da alimentação do encoder: ela não define a referência do ADC.
A faixa permitida de alimentação do encoder e a identificação dos fios devem
ser conferidas na identificação elétrica desse modelo; este guia não deduz
uma faixa de alimentação a partir do código do nome.

### 2.3 Caminho da corrente

```text
Sensor: VCC → 5 V; GND → GND do Nano; OUT → A0

Saída 1 da ponte → borne de corrente do sensor
Outro borne do sensor → terminal 1 do motor
Saída 2 da ponte → terminal 2 do motor
```

Os dois bornes de corrente ficam em série com um dos fios do motor. OUT é o
sinal de medição, não um terminal por onde passa a corrente de armadura.
Se instalar o sensor antes da alimentação da ponte, você estará medindo a
corrente de entrada do driver, que pode diferir da corrente do motor durante PWM.

## 3. Ferramentas e pasta de trabalho

Use uma pasta nova para praticar, preservando o projeto que já funciona:

```bash
mkdir -p ~/motor_controle_manual/firmware/include
mkdir -p ~/motor_controle_manual/firmware/src
mkdir -p ~/motor_controle_manual/dashboard
mkdir -p ~/motor_controle_manual/tests
mkdir -p ~/motor_controle_manual/dados
cd ~/motor_controle_manual
```

Os caminhos relativos dos comandos seguintes partem dessa pasta, salvo quando
um comando indicar explicitamente outro diretório. Os blocos do apêndice são
o conteúdo a digitar em cada arquivo; não digite as cercas de Markdown.

Você precisa de Python 3, suporte Tkinter, ambiente virtual, GCC do computador
para o pequeno teste C, e PlatformIO para obter AVR GCC e gravar o Nano.
Neste computador, o PlatformIO está em `~/.platformio/penv/bin/pio`.

Em Linux baseado em Debian/Ubuntu, se Python/Tkinter/venv/GCC estiverem faltando:

```bash
sudo apt install python3 python3-venv python3-tk gcc
```

Se o executável do PlatformIO ainda não existir, uma instalação isolada possível é:

```bash
python3 -m venv ~/.platformio/penv
~/.platformio/penv/bin/python -m pip install platformio
```

Não recrie esse ambiente se sua instalação já funciona. Os exemplos seguintes
usam o caminho completo; se `pio` já estiver no PATH, pode usar `pio`.

Crie o ambiente do painel na pasta de prática:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Depois de escrever `dashboard/requirements.txt` conforme o apêndice:

```bash
python -m pip install -r dashboard/requirements.txt
python -m tkinter
```

O último comando deve abrir a janela de demonstração do Tkinter. Feche-a para
continuar. `tkinter`, `csv`, `time`, `math`, `collections` e `unittest` fazem parte
da distribuição Python ou de seus componentes do sistema. `pyserial` e
`matplotlib` são dependências instaladas com pip. O nome de instalação é
`pyserial`, mas o código importa `serial`.

## 4. Divisao do programa e conceitos de C

Cada módulo tem uma responsabilidade. Os `.h` declaram o que outros arquivos
podem chamar; os `.c` implementam. Escreva primeiro os cabeçalhos de todos os
módulos para que os nomes usados pelas implementações já estejam definidos.

| Arquivo | Responsabilidade |
|---|---|
| `config.h`, `pins.h` | Parâmetros e pinos |
| `control.h/.c` | Estado de PWM e contagem regressiva de timeout |
| `motor.h/.c` | Timer0, ENA, IN1 e IN2 |
| `timebase.h/.c` | Timer1 e relógio de milissegundos |
| `encoder_decode.h` | Tabela das transições A/B |
| `sensors.h/.c` | Interrupções do encoder, snapshot e ADC |
| `uart.h/.c` | Filas de recepção/transmissão serial |
| `command.h/.c` | Validação de STOP e PWM |
| `connection_led.h/.c` | LED de atividade do painel |
| `main.c` | Inicializações, comandos e telemetria |
| `protocol.py` | Validação das linhas e conversões físicas |
| `csv_recorder.py` | Arquivo, tempo relativo e calibração fixa |
| `live_plot.py` | Histórico limitado e janela ao vivo |
| `app.py` | Interface, serial e coordenação |
| `plot_csv.py` | Leitura e gráficos dos arquivos |

Conceitos para entender os exemplos:

- `uint8_t`, `uint16_t`, `uint32_t` são inteiros sem sinal de 8, 16 e 32 bits.
  `int32_t` tem sinal. Escolher a largura deixa o uso de memória e o retorno
  do contador explícitos em um processador de 8 bits.
- `_BV(n)` cria a máscara `1 << n`. `registrador |= máscara` liga os bits;
  `registrador &= ~máscara` desliga os bits, preservando os demais.
- `DDRx` define entrada ou saída; `PORTx` escreve uma saída ou habilita o
  pull-up de uma entrada; `PINx` lê o nível dos pinos.
- `static` em uma variável de arquivo restringe sua visibilidade ao módulo.
  Sua memória permanece entre chamadas.
- `volatile` informa que uma variável pode mudar fora do fluxo principal,
  como em uma interrupção. Não torna a leitura de vários bytes atômica.
- `ISR(...)` define a rotina chamada por uma interrupção do periférico.
  Ela deve ser curta: contar e voltar, sem imprimir nem calcular gráficos.
- `ATOMIC_BLOCK(ATOMIC_RESTORESTATE)` protege uma cópia ou atualização que não
  pode ser interrompida no meio. O estado anterior das interrupções é restaurado.
- `#ifndef` e `#define` nos cabeçalhos evitam definições repetidas.
- `PSTR` e `snprintf_P` mantêm o texto de formatação na Flash, reduzindo o
  consumo de SRAM. O ATmega328P dispõe de 2 KB de SRAM.

## 5. Relogio, PWM e timeout

### 5.1 Timer1: relógio de 1 ms

Com clock de 16 MHz e prescaler 64:

```text
16.000.000 / 64 = 250.000 contagens/s
250 contagens = 1 ms
OCR1A = 250 - 1 = 249
```

`timebase_init()` usa modo CTC. A comparação com OCR1A dispara
`TIMER1_COMPA_vect`, que incrementa `ticks_ms` e chama `motor_tick_isr()`.
D9 permanece GPIO porque `TCCR1A=0` desconecta as saídas OC1A/B.

`timebase_ms()` copia os quatro bytes do relógio em um bloco atômico. Assim,
o programa principal não recebe uma mistura de bytes de instantes diferentes.

### 5.2 Timer0: PWM em D5

`motor_init()` usa Fast PWM de 8 bits em OC0B, prescaler 64:

```text
frequência PWM = 16.000.000 / (64 × 256) = 976,5625 Hz
```

O valor em `OCR0B` define a saída. Para PWM não nulo, `COM0B1` conecta OC0B
à D5 e o sentido padrão usa IN1 alto/IN2 baixo. Ao zerar, o firmware desconecta
OC0B, coloca ENA em baixo e zera IN1/IN2; isso evita pulsos residuais do modo PWM
no valor zero. O topo 255 corresponde ao comando de 100% no painel.

`MOTOR_DIRECTION` escolhe o sentido físico. `ENCODER_SIGN` escolhe a convenção
de leitura. Se o motor gira como desejado mas a RPM está negativa, ajuste a
convenção do encoder, não uma entrada da ponte apenas para mudar o sinal exibido.

### 5.3 Timeout independente da interface

`control_t` guarda PWM e milissegundos restantes. `control_set()` recebe o PWM:
valor não nulo renova o prazo; zero limpa o prazo. `control_tick()` é chamado
uma vez por milissegundo e zera o PWM quando o prazo termina.

O código de `control.c` não acessa registradores, então pode ser testado com GCC
no computador. `motor.c` aplica a mudança aos pinos. Um bloco atômico protege
o estado de 16 bits enquanto o programa principal o modifica.

O painel renova PWM a cada 100 ms enquanto estiver em execução. `PING` apenas
mantém o LED: ele não renova o prazo do acionamento. Assim um painel parado
não mantém um PWM antigo apenas por continuar enviando PING.

**Verificação:** o teste C do apêndice confere renovação, expiração e comandos.

## 6. Encoder e calculos

### 6.1 Capturar transições

Em `sensors_init()`, INT0 e INT1 disparam em qualquer mudança de nível. Cada ISR
lê A e B juntos por `PIND`, monta um número de dois bits e consulta a tabela
`steps[16]`, indexada por `(anterior << 2) | atual`.

Um ciclo válido percorre quatro estados de quadratura. Cada transição soma ou
subtrai uma contagem. Saltos em que ambos os bits mudam juntos não são aceitos
como movimento e incrementam o diagnóstico de transições inválidas.

```text
360 pulsos por canal × 4 transições = 1440 contagens por volta do encoder
```

O acumulador usa `uint32_t`: a aritmética modular permite avançar ou recuar sem
estouro de inteiro com sinal no acumulador. Na transmissão, ele é apresentado
como `int32_t`, conforme a representação usada pelo AVR GCC. `encoder_snapshot()`
faz a cópia atômica. O delta entre snapshots é a medida usada para RPM.

### 6.2 Transformar em ângulo e RPM

No Python:

```text
posição_na_volta = contagem % CPR
ângulo_graus = posição_na_volta × 360 / CPR
RPM_saída = delta_contagens × 60000 / (dt_ms × CPR)
RPM_motor = 6 × RPM_saída
```

Exemplo de cálculo, não de medição: 24 contagens em 10 ms, com CPR 1440,
correspondem a 100 RPM no eixo de saída e 600 RPM no motor.

O app mostra RPM de saída; não multiplica automaticamente por seis. Uma volta
da saída possui 1440 contagens; não multiplique o CPR por seis porque o encoder
já está depois da redução. A contagem é relativa ao momento em que a placa
inicializa, e o ângulo mostrado retorna a zero a cada volta.

Com 10 ms, uma contagem corresponde a aproximadamente 4,17 RPM na saída.
Aumentar a taxa temporal não aumenta a resolução angular do encoder e pode
acentuar a quantização da velocidade obtida por contagem em janelas curtas.

**Verificação:** gire manualmente uma volta completa da saída e compare o
módulo da diferença de contagem com 1440. Confira também o sinal no sentido usado.

## 7. ADC e corrente

### 7.1 Ler A0 em C

A referência é AVcc (`REFS0=1`), canal ADC0 e prescaler 128. O clock do ADC fica
em 125 kHz. `current_adc()` executa oito conversões, com interrupções habilitadas,
e retorna `(soma + 4) / 8`, uma média inteira arredondada.

A0 não usa pull-up. O buffer digital desse canal é desligado por DIDR0.
A leitura enviada é um inteiro de 0 a 1023. Essa média é formada por conversões
consecutivas; não é uma média de toda a janela de PWM e não equivale a corrente RMS.

### 7.2 Converter no computador

O sensor mede corrente e representa essa corrente como tensão em OUT. O ADC
mede OUT; o Python faz a conversão final:

```text
V_sensor = adc × Vref / 1023
I = (V_sensor - V_zero) / sensibilidade_em_V_por_A
```

Para a variante de 20 A usada no projeto, a sensibilidade nominal adotada a
5 V é 0,100 V/A. Digite `0.100`, não `100`, no campo em V/A. O zero nominal é
próximo de 2,5 V, mas o valor real deve ser obtido sem corrente. A identificação
HW-872 sozinha não define a sensibilidade de todas as variantes.

Exemplo: OUT de 2,600 V com zero 2,500 V e sensibilidade 0,100 V/A resulta em 1 A.
Corrente negativa pode representar o sentido inverso no sensor; não tome o
valor absoluto automaticamente. O `Vref` é a referência do Nano, não os 12 V do motor.

### 7.3 Calibrar na sua montagem

1. Pare o motor e garanta ausência de corrente no caminho primário do sensor.
2. Mantenha o sensor alimentado e conectado a A0, com GND comum.
3. Preencha a referência ADC com a AVcc real do Nano. `5.0` é o valor nominal
   inicial, não uma medição que o programa fez.
4. Observe OUT sem corrente, por leitura representativa no painel ou medição
   entre OUT e GND, e preencha **Zero (V)**.
5. Preencha **Sensibilidade (V/A)** com `0.100` para a variante nominal de 20 A.
6. Confirme corrente próxima de zero e, depois, compare um valor não nulo com
   uma medição de referência para conferir a escala.

Se tiver uma corrente conhecida, a sensibilidade pode ser calculada por
`(V_com_corrente - V_zero) / I_conhecida`. Mantenha a convenção de sinal coerente.
Os campos precisam ser preenchidos novamente ao abrir o app; o programa não
salva calibração entre execuções. Durante o CSV eles ficam bloqueados para
que todas as linhas mantenham a mesma escala.

Sem calibração válida, a corrente fica vazia no CSV e ausente no gráfico;
o ADC bruto continua disponível. A variante de 20 A é a escala do sensor,
não a corrente permitida pela ponte ou uma proteção automática do firmware.

## 8. UART e protocolo

### 8.1 Configuração e filas

`uart_init()` habilita velocidade dupla com `U2X0`, define o divisor e usa 8N1.
A fórmula do projeto é:

```c
#define UART_DIVISOR ((F_CPU + 4UL * SERIAL_BAUD) / (8UL * SERIAL_BAUD) - 1UL)
```

A recepção usa uma fila de 64 bytes; a transmissão, de 128. Os tamanhos são
potências de dois, então `(indice + 1) & (tamanho - 1)` faz o índice retornar
sem divisão. Um espaço fica livre para distinguir fila cheia de vazia.

A ISR RX guarda bytes e sinaliza erros. A ISR UDRE entrega o próximo byte ao
hardware. `uart_send()` enfileira uma linha inteira ou retorna zero se não
houver espaço. O chamador atual não repete automaticamente uma linha recusada;
por isso os tempos gravados devem ser conferidos para detectar lacunas.

Não use `printf` dentro das ISRs do encoder. O programa principal prepara os
textos e deixa o periférico transmitir em paralelo. O tamanho das mensagens
e a taxa precisam caber no enlace: 115200 baud em 8N1 comportam nominalmente
11520 bytes/s, pois cada byte ocupa dez bits na linha.

### 8.2 Comandos do computador

Cada comando termina com uma quebra de linha real, `\n`.

| Comando | Ação |
|---|---|
| `PWM,80` | Aplica PWM 80 e renova o prazo do motor |
| `PWM,0` | Zera a saída |
| `STOP` | Zera a saída |
| `PING` | Mantém o LED de conexão; não renova PWM |
| `DISCONNECT` | Zera a saída e apaga o LED |
| `STATUS` | Solicita parâmetros e estado do firmware |
| `DIAG` | Zera PWM e retorna diagnóstico do encoder |

`command_parse()` aceita STOP ou PWM com inteiro completo 0..255. Os outros
comandos são tratados por `execute_command()` em `main.c`. `PWM,-1`, `PWM,256`,
`PWM,20x` e uma linha inválida não são aceitos como PWM válido. Comandos
inválidos ou erros de recepção interrompem o acionamento. Linhas longas são
descartadas até a próxima quebra de linha.

### 8.3 Telemetria do Nano

```text
MOTOR,1,tempo_ms,dt_ms,contagem,delta,adc,pwm,cpr\n
STATUS,1,pwm_max,research,current_trip,encoder_sign,motor_direction,sample_ms,timeout_ms\n
ENCODER,nivel_A,nivel_B,bordas_A,bordas_B,transicoes_invalidas,pullup_A,pullup_B\n
```

STATUS no modo normal atual:

```text
STATUS,1,255,0,0,-1,1,10,1000
```

O `1` de MOTOR e STATUS identifica a versão de cada formato. STATUS é enviado
no início, a cada segundo e quando solicitado. O painel espera os parâmetros
para liberar o acionamento e sincronizar o limite da barra.

Uma linha MOTOR ilustrativa:

```text
MOTOR,1,1000,10,240,24,532,80,1440
```

Esse exemplo contém tempo 1000 ms, intervalo de 10 ms, contagem 240, delta 24,
ADC 532 e PWM aplicado 80. O Python calcularia 60° e 100 RPM na saída.
O exemplo foi escolhido para explicar os campos; não é um novo dado experimental.

## 9. Ciclo principal e LED

Em `main.c`, configure os módulos com interrupções inicialmente desligadas e
ative-as com `sei()` depois da inicialização. O `for (;;)` executa:

1. Trata até 64 bytes recebidos por passagem, evitando prender o ciclo na serial.
2. Lê o relógio e verifica o LED de conexão.
3. Envia STATUS quando seu intervalo vence.
4. Verifica se passaram pelo menos 10 ms desde a amostra anterior.
5. Copia o encoder, calcula delta e intervalo real, lê o ADC e envia MOTOR.

Use `uint32_t elapsed = now - previous`: a subtração sem sinal trata a volta
natural do contador. Envie o `elapsed` real; não declare que toda amostra levou
exatamente 10 ms se alguma tarefa atrasou. O firmware atual não inventa as
amostras que faltaram nem tenta recuperar todas as janelas atrasadas.

O LED L em PB5 começa apagado. PWM válido, STOP tratado como comando e PING
renovam sua atividade. Se não chegarem comandos por 1000 ms, ele apaga.
`DISCONNECT` apaga imediatamente. STATUS sozinho não indica uma sessão ativa.
Esse LED indica atividade do protocolo, não a simples presença do cabo USB.

A amostra reúne medições obtidas sequencialmente: snapshot do encoder, média
ADC e estado PWM não são conversões simultâneas de instrumentação dedicada.
Para o transitório mecânico isso deve ser considerado no erro de tempo do ajuste.

## 10. Compilar, resolver cabecalhos e gravar

Depois de escrever todos os `.h`, `.c` e `firmware/platformio.ini` do apêndice:

```bash
~/.platformio/penv/bin/pio run -d firmware -e nano_novo
```

Os arquivos de resultado ficam em `firmware/.pio/build/nano_novo/`. Compilar
não grava a placa. O ambiente `nano_novo` usa bootloader novo; `nanoatmega328`
está disponível para placas com bootloader antigo. O código continua em C puro
mesmo usando o bootloader de uma placa Nano.

### 10.1 Cabeçalhos que a IDE não reconhece

`avr/io.h`, `avr/interrupt.h` e `util/atomic.h` vêm da ferramenta AVR, não do GCC
Linux. Se a compilação passa mas a IDE acusa esses includes, a configuração
é do editor. Gere os metadados pelo ambiente correto:

```bash
~/.platformio/penv/bin/pio project init -d firmware --ide vscode -e nano_novo
~/.platformio/penv/bin/pio run -d firmware -e nano_novo -t compiledb
```

Para usar os botões do PlatformIO, abra `firmware/` no VS Code. Se abrir a raiz
da pasta de prática, a extensão C/C++ pode usar esta configuração em
`.vscode/c_cpp_properties.json`:

```json
{
  "configurations": [
    {
      "name": "AVR",
      "compileCommands": "${workspaceFolder}/firmware/compile_commands.json"
    }
  ],
  "version": 4
}
```

O banco de comandos informa o compilador e os argumentos reais, incluindo
`-mmcu=atmega328p` e `F_CPU=16000000UL`. Não substitua os cabeçalhos AVR por
arquivos Arduino nem adicione caminhos de ROS/Linux para fazer o erro sumir.
Recarregue a janela do editor se ele mantiver diagnósticos antigos.

### 10.2 Porta e gravação

Feche o painel e monitores que estejam usando a serial. Consulte a porta:

```bash
~/.platformio/penv/bin/pio device list
fuser -v /dev/ttyUSB0
```

A porta deste projeto já foi `/dev/ttyUSB0`, mas pode mudar. Use o nome realmente
listado no computador. Para compilar e gravar:

```bash
~/.platformio/penv/bin/pio run -d firmware -e nano_novo -t upload --upload-port /dev/ttyUSB0
```

Se houver erro de permissão na serial, confira `ls -l /dev/ttyUSB0` e os grupos
do usuário com `id -nG`. Em sistemas que atribuem a serial ao grupo `dialout`,
a inclusão persistente é `sudo usermod -aG dialout "$USER"`, seguida de nova
sessão de login. Isso só se aplica se esse for o grupo usado no seu sistema.

Não altere os fuses para corrigir um erro de porta ou de bootloader. Para a
montagem existente, o ambiente que foi gravado com sucesso foi `nano_novo`.

## 11. Parser Python e conversoes

Escreva `dashboard/protocol.py` antes da interface. Ele recebe uma linha em
bytes e retorna um dicionário com os campos validados, ângulo e RPM.

`decode_line()` exige nove campos MOTOR, versão 1, valores inteiros, ADC 0..1023,
PWM 0..255, intervalo positivo e CPR positivo. Não use `eval()` para interpretar
a serial. `decode_firmware_status()` valida separadamente os nove campos STATUS.

Confira sem conectar o Arduino, a partir da raiz da pasta de prática:

```bash
PYTHONPATH=dashboard python - <<'PYTHON'
from protocol import decode_line, current_amperes, decode_firmware_status
m = decode_line(b'MOTOR,1,1000,10,240,24,532,80,1440')
assert m['angle'] == 60
assert m['rpm'] == 100
assert abs(current_amperes(512, 5.0, 2.5, 0.100)) < 0.03
s = decode_firmware_status(b'STATUS,1,255,0,0,-1,1,10,1000')
assert s['sample_ms'] == 10 and s['pwm_max'] == 255
print('Parser e conversoes passaram.')
PYTHON
```

O resultado do ADC 512 não é exatamente zero com referência 5,0 e zero 2,5 V,
porque o código usa 1023 como escala e a leitura é quantizada.

## 12. Painel Tkinter

O painel é a classe `Dashboard(tk.Tk)` em `app.py`. Ao escrever, siga esta ordem:

1. Crie os atributos de conexão, PWM desejado, execução, última amostra e gravador.
2. Crie `StringVar` para os indicadores e `IntVar` para a barra de PWM.
3. Monte as seções de conexão, medições, controle, calibração e arquivo.
4. Implemente `send()`, `toggle_connection()`, `start()`, `stop()` e `disconnect()`.
5. Implemente o buffer de linhas e o agendamento periódico com `after()`.
6. Ligue o gravador e, depois, a janela de gráficos.

### 12.1 Comunicação sem travar a janela

A serial abre com `timeout=0`. `receive_telemetry()` lê até 2048 bytes, percorre
cada byte, acumula fragmentos e processa uma linha quando recebe `\n`. Uma
chamada pode receber meia linha ou várias linhas: não trate um `read()` como
se fosse uma amostra completa.

O método `poll()` é agendado a cada 20 ms. Ele recebe dados, mantém os comandos,
atualiza indicadores e agenda o próximo ciclo. Não use `while True`,
`time.sleep()` ou uma leitura serial bloqueante dentro de um callback Tkinter.
Os indicadores mostram a amostra mais recente, mas o CSV recebe cada linha
válida dentro de `process_telemetry_line()`, antes da atualização visual seguinte.

### 12.2 Estados dos botões

- Conectar envia STOP e pede STATUS; abrir a porta pode reiniciar o Nano.
- Iniciar só é liberado com telemetria recente, STATUS recebido e sem falha anunciada.
- Mover a barra seleciona o valor. O envio de PWM ocorre quando o controle está ativo.
- PARAR envia STOP e zera a barra. Não é necessário fechar o gráfico para parar.
- Sem execução, o painel manda PING a cada 100 ms; em execução, manda PWM.
- Telemetria ausente por 1 s para o controle e encerra o CSV.
- Desconectar ou fechar envia DISCONNECT e fecha o arquivo e a porta.
- Reconectar não inicia movimento automaticamente.

O PWM registrado como enviado só muda depois de uma escrita serial completa,
não apenas quando você move o controle. `pwm_aplicado` vem do Nano.
Os dois registros não são um osciloscópio de comandos com relógios sincronizados:
o instante de envio é observado pelo computador e associado à amostra recebida.
Para localizar o degrau nos gráficos, o script usa a mudança de PWM aplicado.

Para abrir o painel, com o ambiente virtual ativo:

```bash
python dashboard/app.py
```

## 13. CSV de todas as amostras

Escreva `csv_recorder.py` com `csv.writer`. O arquivo abre com `newline=''`,
codificação UTF-8, vírgula como separador e ponto decimal.

```text
tempo_s,tempo_arduino_ms,pwm_enviado,pwm_aplicado,corrente_adc,tensao_sensor_v,corrente_a,encoder_contagens,angulo_graus,velocidade_rpm,intervalo_amostra_ms,encoder_delta
```

| Coluna | Significado / unidade |
|---|---|
| `tempo_s` | Tempo relativo desde a primeira amostra gravada, em s |
| `tempo_arduino_ms` | Contador original da placa, em ms |
| `pwm_enviado` | Último PWM transmitido completamente pelo painel |
| `pwm_aplicado` | PWM informado pelo firmware na amostra |
| `corrente_adc` | Média bruta do ADC, 0..1023 |
| `tensao_sensor_v` | OUT convertido com Vref, em V |
| `corrente_a` | Corrente convertida com calibração fixada, em A |
| `encoder_contagens` | Contagem acumulada do encoder |
| `angulo_graus` | Posição dentro da volta, em graus |
| `velocidade_rpm` | RPM do eixo de saída |
| `intervalo_amostra_ms` | Intervalo usado para o delta/RPM daquela amostra |
| `encoder_delta` | Variação de contagem na amostra |

O padrão `interval_ms=None` mantém todas as amostras recebidas. Com aquisição
regular de 10 ms, os tempos serão `0.000, 0.010, 0.020, ...`. Não selecione apenas
uma linha por ciclo gráfico nem introduza uma espera de 100 ms no gravador.
Um inteiro passado explicitamente a `interval_ms` permite decimação em outras
ferramentas, mas o painel atual não solicita esse descarte.

O tempo é acumulado pela diferença modular entre os contadores do Arduino.
Instantes duplicados são ignorados, a volta natural do contador é aceita e um
reinício detectado encerra a gravação. Se faltou uma amostra, preserve o salto
de tempo; não crie uma linha artificial para tornar a coluna regular.

O gravador fixa a calibração na abertura, escreve cada linha e faz `flush()`.
Isso disponibiliza as linhas ao sistema operacional; não é uma garantia de
persistência imediata em caso de perda de energia. Feche o arquivo para terminar.

### 13.1 Conferir o arquivo sem o motor

```bash
PYTHONPATH=dashboard python - <<'PYTHON'
import csv
import tempfile
from pathlib import Path
from protocol import decode_line
from csv_recorder import CsvRecorder
with tempfile.TemporaryDirectory() as directory:
    path = Path(directory) / 'teste.csv'
    recorder = CsvRecorder(path, (5.0, 2.5, 0.100), 5.0)
    try:
        for t in range(100, 1100, 10):
            m = decode_line(f'MOTOR,1,{t},10,240,24,532,80,1440'.encode())
            recorder.record(m, 80)
    finally:
        recorder.close()
    with path.open() as file:
        rows = list(csv.DictReader(file))
    assert len(rows) == 100
    assert rows[0]['tempo_s'] == '0.000'
    assert rows[-1]['tempo_s'] == '0.990'
    assert all(row['intervalo_amostra_ms'] == '10' for row in rows)
    print('CSV: 100 amostras preservadas; dados sinteticos para verificar o software.')
PYTHON
```

## 14. Graficos ao vivo e do CSV

### 14.1 Disposição atual

Os dois modos usam a mesma disposição:

- Painel superior: RPM em verde no eixo esquerdo; PWM enviado e aplicado no eixo direito.
- Painel inferior: corrente em A, no mesmo tempo dos dados superiores.

Use `rpm_axis.twinx()` para criar o eixo PWM sobre o mesmo retângulo de desenho.
A legenda deve reunir as três linhas superiores. O PWM mantém sua escala 0..255;
a escala de RPM acompanha os valores medidos. Os valores não são normalizados:
altura igual na tela não significa igualdade entre RPM e PWM.

No futuro PID, acrescente a referência de velocidade em RPM no **mesmo eixo da
velocidade medida**. O PWM será o esforço de controle no eixo direito. Esta
organização visual prepara a comparação, mas não implementa uma malha fechada.

### 14.2 Janela em tempo real

`LiveSamples` guarda uma fila de até 5000 amostras. Cada linha contém tempo
relativo, PWM enviado, PWM aplicado, RPM, corrente e intervalo de amostragem.
`LivePlot` abre uma `Toplevel`, cria o `FigureCanvasTkAgg` e a barra do Matplotlib.

A coleta acontece dentro do processamento serial do painel, mesmo com a janela
fechada. O gráfico seleciona 1, 2, 5 ou 10 segundos recentes, inclui todos os
pontos disponíveis e redesenha até dez vezes por segundo. O limite do histórico
em memória não limita o arquivo CSV.

Ao começar um CSV, limpe o histórico para que a próxima amostra tenha tempo zero
nos dois. Durante a gravação, use a calibração do próprio gravador ao calcular
corrente para a curva. Sem calibração, use `nan`, não corrente zero inventada.

Clique em **Gráfico em tempo real**. Para examinar um transitório, clique em
**Pausar visualização** e use zoom/deslocamento na barra inferior. A gravação
continua. Ao retomar, o gráfico acompanha as amostras recentes; ele não mantém
um histórico visual ilimitado. Fechar a janela também não encerra o CSV.
Fechar o painel cancela os temporizadores e fecha as janelas.

### 14.3 Arquivo gravado e zoom dos degraus

`plot_csv.py` valida o arquivo, preserva o sinal das curvas e usa os tempos
reais. O intervalo mais frequente do arquivo determina onde interromper uma
linha por lacuna. O script aceita arquivos antigos de 100 ms, mas não recupera
as amostras que foram descartadas na gravação antiga.

```bash
python dashboard/plot_csv.py dados/ensaio.csv
python dashboard/plot_csv.py dados/ensaio.csv --degrau 2 --antes 0.2 --depois 0.8
python dashboard/plot_csv.py dados/ensaio.csv --inicio 9.8 --fim 10.8
python dashboard/plot_csv.py dados/ensaio.csv --salvar dados/ensaio.png --sem-janela
```

Troque `dados/ensaio.csv` pelo arquivo realmente gravado. Cada mudança de PWM
aplicado conta como um degrau, inclusive uma parada. No recorte `--degrau`,
o tempo zero é a primeira amostra que informa o novo PWM. `--inicio/--fim`
usam o tempo absoluto relativo ao início do CSV.

Sem recorte explícito, o script abre a visão completa e um zoom do primeiro
degrau, quando existir. Ao exportar, esse zoom usa o nome `ensaio_transitorio.png`.
As extensões PNG, PDF e SVG podem ser usadas em `--salvar`. O script de arquivo
não abre a serial nem envia comandos ao motor.

Um exemplo real do layout atual, usando um ensaio anterior à correção de sinal:

![RPM e PWM sobrepostos no segundo degrau de um ensaio historico de 100 Hz](docs/amostragem/transitorio_sobreposto.png)

O sinal negativo nesse exemplo foi preservado do arquivo histórico. A
configuração atual usa a convenção positiva para o sentido físico já validado.

### 14.4 Medir Ke e estimar Kt pelo proprio painel

O botao **Ensaio Ke / Kt** abre uma coleta dedicada de regime permanente.
O modulo `motor_constants.py` tem duas partes: `RegimeCapture`, que grava
as amostras e faz os calculos, e `MotorConstantsWindow`, que coleta os
parametros e mostra o resultado.

Primeiro calibre a corrente e inicie o motor manualmente pelo painel. Aguarde
estabilizar. Na janela informe Ra, reducao, duracao e Va medido no motor.
Clique em Iniciar coleta e escolha um nome novo. Durante a janela de 20 s,
leia o multimetro e clique em **Registrar Va agora**. Va e manual e considerado
constante; cada registro tem seu tempo anotado no JSON. O ultimo valor
registrado e o usado no calculo. Sem registro durante a coleta, o resumo
avisa que a tensao inicial nao foi confirmada nesse intervalo.

A cada linha MOTOR, `process_telemetry_line()` passa a amostra para a coleta.
Ela exige PWM aplicado e enviado constantes, fixa a calibracao e grava todos
os dados. A duracao vem do relogio do Arduino, nao de `sleep()` no Tkinter.
Ao completar, fecha o CSV, calcula medias/desvios e usa:

```text
omega_m = N * RPM_saida_media * 2*pi/60
Ke = (Va - Ra*I_media)/omega_m
Kt_estimado = Ke em unidades SI
```

O JSON registra parametros informados, calibracao, leituras manuais de tensao,
dispersao, maior intervalo entre amostras e SHA-256 do CSV. Nao confunda esses
parametros informados com sensores adicionais. Ra nao e identificado por esse
calculo. Va e medido entre os terminais do motor, nao obtido da barra de PWM.

A janela cancela uma coleta se o PWM mudar. PARAR, desconexao e perda de
telemetria tambem a interrompem. Dados parciais sao preservados, sem constantes
validas. Ao concluir normalmente, envia STOP pelo painel. Ela nao inicia
movimento sozinha: usa o PWM que ja estava em execucao.

O CSV comum e a coleta de constantes nao ficam ativos simultaneamente para
manter o fluxo simples e a calibracao fixa. Feche ou cancele o ensaio para
voltar a gravar pelo botao comum. Para reconstruir, escreva primeiro o modulo
`motor_constants.py`, importe `MotorConstantsWindow` em `app.py` e integre os
callbacks conforme os blocos completos do apendice.

O [relatorio do ensaio real pelo painel](docs/modelagem/ENSAIO_KE_KT_APP.md)
registra 20 s a PWM255 com os resultados, dados brutos e limitacoes.

## 15. Ensaio e estimativa de tau

A resolução temporal de 10 ms ajuda a enxergar o transitório mecânico, mas a
qualidade do ajuste também depende de quantização, ruído, carga e tamanho do
degrau. O comportamento medido é o da bancada com redução e disco de PLA;
o disco não passa a ter inércia nula por ser leve.

### 15.1 Registrar uma entrada útil

1. Confira a leitura do encoder e calibre o sensor antes de iniciar o arquivo.
2. Abra o gráfico ao vivo e clique em **Gravar CSV** antes de mudar o PWM.
3. Registre um patamar inicial estável. Para analisar uma resposta local de
   primeira ordem, um degrau entre duas velocidades de giro pode ser mais
   informativo que uma partida dominada por atrito estático.
4. Aplique o novo PWM e mantenha o patamar por tempo suficiente para estabilizar.
   Os ensaios anteriores usaram patamares de 5 s; isso não é uma exigência do firmware.
5. Registre o patamar final, pare o motor e finalize o CSV.
6. Confira `intervalo_amostra_ms` e diferenças de `tempo_s`. Mantenha lacunas
   explícitas e anote condições do ensaio, fonte, carga e calibração.

Não há um roteiro automático de acionamento implementado neste painel: você
escolhe e envia os degraus manualmente. O limite de 255 do comando não informa
por si só a corrente admissível de toda a montagem.

### 15.2 Encontrar 63,2% da variação

Para resposta aproximadamente de primeira ordem sem atraso significativo:

```text
y_tau = y0 + 0,632 × (y_infinito - y0)
tau = t_cruzamento - t_degrau
```

`y0` e `y_infinito` são médias dos patamares de RPM antes e depois. Use o tempo
da mudança de PWM aplicado. A fórmula também funciona para descida e valores
negativos. Se houver atraso puro, o tempo do degrau até 63,2% corresponde
aproximadamente a `atraso + tau`; separe os dois no modelo.

Exemplo didático: se RPM vai de 100 para 140, o nível é 125,28 RPM. Se o degrau
está em 1,000 s e o cruzamento coerente em 1,060 s, a estimativa sem atraso é
60 ms. Esses números são um exemplo, não uma nova estimativa experimental.
Com 10 ms, 60 ms correspondem a cerca de seis intervalos; com 100 ms, o mesmo
transitório poderia ocorrer entre dois pontos e ficar praticamente invisível.

Com ruído, prefira ajustar o modelo a várias amostras/degraus e verificar a
previsão em outro ensaio. O gráfico não estima tau automaticamente. A taxa
atual não garante observar a constante elétrica rápida da corrente.

### 15.3 O que o modelo representa

Um modelo local possível é `tau * dy/dt + y = K*u + b`, com `u` em PWM e `y`
em RPM de saída, em uma faixa de operação especificada. Sua identificação não
determina sozinha resistência, indutância, constante de torque, força contraeletromotriz,
inércia e atrito separadamente. PWM não é uma medição da tensão de armadura:
a ponte possui quedas e a corrente recircula. A relação 6:1 converte velocidades,
mas não elimina o efeito da redução e da carga no modelo observado.

O material de pesquisa já feito está em
[relatório de ensaios](docs/pesquisa/ensaios_ativos_20261114/RELATORIO_ENSAIOS_MOTOR.md).
O [plano de identificação das constantes físicas](docs/PLANO_IDENTIFICACAO_CONSTANTES.md)
detalha os ensaios de Ra, Ke/Kt, La, inércia e atrito, com os dados ainda necessários.

Os scripts `research_run.py` e `identify_motor.py` pertencem à etapa de pesquisa;
não são necessários para montar este painel manual e não estão reproduzidos
como parte da implementação essencial abaixo.

## 16. Verificacao por etapas

| Etapa | O que conferir | Critério esperado |
|---|---|---|
| Arquivos e includes | Compilar com PlatformIO | AVR GCC conclui sem faltar símbolos |
| Lógica sem placa | Teste C de parser/timeout/quadratura | Processo termina com código 0 |
| Parser Python | Comando da seção 11 | Conversões e STATUS corretos |
| CSV | Comando da seção 13 | 100 linhas em 0,990 s de dados sintéticos |
| Nano no USB | Conectar pelo painel | STATUS recebido, PWM zero, sem início automático |
| LED | Manter painel conectado; desconectar | Aceso com PING e apagado após desconexão |
| Encoder manual | Uma volta no eixo de saída | Diferença próxima de 1440, sinal coerente |
| Corrente zero | Sensor ligado, sem corrente | ADC estável e corrente calibrada próxima de zero |
| Comando | Iniciar com referência escolhida; PARAR | PWM aplicado acompanha e retorna a zero |
| Timeout | Interromper renovação de PWM | Firmware zera após o prazo configurado |
| CSV com sensores | Gravar antes/durante/depois do degrau | Tempo, PWM, RPM e corrente preservados |
| Visualização | Pausar e fechar só o gráfico | CSV continua gravando |
| Offline | Plotar o arquivo | Mesmos degraus e tempos que foram gravados |

Para testar a lógica C, crie `tests/test_control.c` com o bloco do apêndice:

```bash
gcc -std=c11 -Wall -Wextra -Werror -I firmware/include tests/test_control.c firmware/src/control.c firmware/src/command.c -o /tmp/motor_manual_test
/tmp/motor_manual_test
```

Esse teste usa apenas a lógica sem acesso a registradores. Não compile
`motor.c`, `sensors.c` ou `main.c` com GCC Linux: eles são destinados ao AVR.

Confira a sintaxe dos arquivos Python essenciais:

```bash
python -m py_compile dashboard/protocol.py dashboard/csv_recorder.py dashboard/live_plot.py dashboard/app.py dashboard/plot_csv.py
```

Se você também estiver usando a pasta completa do projeto original com todos
os scripts e testes, pode executar `python -m unittest discover -s tests -v`.
A pasta mínima reconstruída pelo apêndice não contém esses testes extras de
pesquisa; use nela as verificações autocontidas descritas acima.

## 17. Diagnostico de problemas

| Sintoma | Verificações |
|---|---|
| IDE não reconhece `avr/io.h` | Use metadados do AVR GCC e confira a compilação real |
| Upload não sincroniza | Porta, programa ocupando serial, placa e ambiente de bootloader |
| `No module named serial` | Ative o mesmo venv e instale `dashboard/requirements.txt` |
| Matplotlib ausente | Instale requirements no Python que executa o painel |
| Tkinter não abre | Confira pacote do sistema e sessão gráfica |
| Iniciar permanece bloqueado | STATUS, versão do protocolo, dados recentes e falha anunciada |
| Encoder não conta | GND comum, alimentação, A/D2, B/D3 e pull-ups |
| Encoder conta sem girar | Investigue sinal, referências e transições inválidas |
| RPM tem sinal inesperado | Convenção `ENCODER_SIGN`, sentido real e ordem A/B |
| Motor inicia e para | PWM renovado, timeout, fonte/driver e perfil STATUS selecionado |
| Corrente vazia | Campos de referência, zero e sensibilidade válidos |
| Corrente parece tensão | OUT é tensão; confira o resultado em A e sensibilidade 0,100 V/A |
| ADC oscila sem sensor | A0 flutuante não mede corrente do motor |
| Não aparece transitório | CSV novo de 10 ms e zoom do degrau, não só visão de dezenas de segundos |
| Gráfico pausado | Retome para ver as amostras recentes; a aquisição pode continuar |
| CSV antigo tem 100 ms | Pontos descartados não são recuperáveis pelo plot |

Para inspecionar o encoder com o painel fechado, este exemplo Python usa
somente os comandos já implementados. Altere a porta quando necessário:

```python
import time
import serial

with serial.Serial('/dev/ttyUSB0', 115200, timeout=0.2) as port:
    time.sleep(2)  # Neste script de console, aguarda o reset; não é um callback Tkinter.
    port.write(b'STOP\nDIAG\n')
    deadline = time.monotonic() + 2
    while time.monotonic() < deadline:
        line = port.readline().decode('ascii', errors='replace').strip()
        if line.startswith('ENCODER,'):
            print(line)
    port.write(b'DISCONNECT\n')
```

Faça uma leitura parado e outra depois de girar manualmente. Os contadores
DIAG têm 16 bits e retornam a zero após 65535. Pull-up anunciado confirma a
configuração do registrador, não comprova a integridade elétrica do sinal.

## 18. Guardar a versao e continuar depois

Antes de versionar, crie o `.gitignore` indicado abaixo para excluir arquivos
gerados. Para uma pasta de prática ainda sem Git:

```bash
git init
git add firmware/platformio.ini firmware/include firmware/src dashboard tests/test_control.c
git commit -m "Versao manual: PWM, sensores, CSV e graficos"
git switch -c estudo/pid-futuro
```

Configure seu nome e email de autor se o Git solicitar. Não adicione `.venv`,
`firmware/.pio`, `__pycache__` ou arquivos temporários gerados. Um `.gitignore`
mínimo para a pasta nova pode conter:

```gitignore
.venv/
**/__pycache__/
firmware/.pio/
firmware/compile_commands.json
```

Na pasta original, o trabalho está na branch `pesquisa/identificacao-motor`;
a base inicial foi marcada como `v0.1.0-app-inicial`. Não é necessário reiniciar
o Git nessa pasta. Preserve os CSVs brutos e anote as condições de cada ensaio.

Antes de adicionar PID, mantenha uma versão funcional desta malha aberta.
Depois defina referência em RPM, período de controle, saturação de saída e
tratamento do integrador. Acrescentar um gráfico de referência não substitui
a implementação e a validação do controlador.

## 19. Codigo completo dos arquivos essenciais

Os blocos seguintes reproduzem os arquivos ativos na consolidação deste guia.
Crie os arquivos com os nomes indicados. O `.ini` inclui os ambientes históricos
de pesquisa para corresponder ao projeto; o padrão continua sendo `nano_novo`.
As explicações anteriores permitem escrever por conta própria antes de consultar
os blocos. Uma sequência de implementação é:

```text
config/pins + cabeçalhos → control/command → motor/timebase → encoder/sensors
→ uart/LED/main → compilação → protocol.py → csv_recorder.py
→ live_plot.py → app.py → plot_csv.py → testes e ensaio
```

### 19.1. `firmware/platformio.ini`

Seleção de placa e compilação sem framework Arduino.

```ini
[platformio]
default_envs = nano_novo

[env:nanoatmega328]
platform = atmelavr
board = nanoatmega328
; AVR Libc e avr-gcc, sem framework Arduino.
build_flags = -std=gnu11 -Wall -Wextra
monitor_speed = 115200

; Para Nano com bootloader novo, execute: pio run -e nano_novo -t upload
[env:nano_novo]
extends = env:nanoatmega328
board = nanoatmega328new

; Ensaios de identificacao: 100 Hz, timeout curto e limites adicionais.
[env:nano_pesquisa]
extends = env:nano_novo
build_flags = ${env:nanoatmega328.build_flags} -DSAMPLE_PERIOD_MS=10UL -DLINK_TIMEOUT_MS=300U -DRESEARCH_MODE=1

; Alias historico dos ensaios no sentido inicial, agora o sentido positivo padrao.
[env:nano_pesquisa_oposto]
extends = env:nano_pesquisa
build_flags = ${env:nano_pesquisa.build_flags}
```

### 19.2. `firmware/include/config.h`

Parâmetros atuais: 10 ms, timeout, sentido, sinal e CPR.

```c
#ifndef CONFIG_H
#define CONFIG_H

/* Configuracao geral do Nano. Pinagem centralizada em pins.h. */
#define SERIAL_BAUD 115200UL
#ifndef SAMPLE_PERIOD_MS
#define SAMPLE_PERIOD_MS 10UL
#endif
#ifndef LINK_TIMEOUT_MS
#define LINK_TIMEOUT_MS 1000U
#endif

/* Limites adicionais usados apenas pelo ambiente nano_pesquisa.
 * ADC 487..539 corresponde aproximadamente a +/-1,27 A perto do zero ADC 513.
 * Sao limites nominais do software, nao protecao eletrica independente. */
#ifndef RESEARCH_MODE
#define RESEARCH_MODE 0 /* Uso normal: PWM 0..255, sem corte experimental de corrente. */
#endif
/* Sentido fisico validado: +1 = IN1 alto/IN2 baixo; -1 = sentido contrario. */
#ifndef MOTOR_DIRECTION
#define MOTOR_DIRECTION 1
#endif

/* Convencao do encoder: tornar positivo o giro fisico validado, sem trocar A/B. */
#ifndef ENCODER_SIGN
#define ENCODER_SIGN -1
#endif
#if (MOTOR_DIRECTION != 1 && MOTOR_DIRECTION != -1) || (ENCODER_SIGN != 1 && ENCODER_SIGN != -1)
#error "MOTOR_DIRECTION e ENCODER_SIGN devem ser +1 ou -1."
#endif
#define RESEARCH_MAX_PWM 110U
#define RESEARCH_ADC_MIN 487U
#define RESEARCH_ADC_MAX 539U

/* Encoder NPN open collector: habilitar pull-ups internos em A e B.
 * Manter em 1 para a ligacao atual, que depende desses pull-ups. */
#define ENCODER_PULLUPS 1

/* 360 pulsos por canal, contando as quatro transicoes da quadratura. */
#define ENCODER_CPR 1440UL

#endif
```

### 19.3. `firmware/include/pins.h`

Macros de todos os componentes e restrições dos periféricos.

```c
#ifndef PINS_H
#define PINS_H

#include <avr/io.h>

/* Pinagem do Arduino Nano / ATmega328P.
 * DDR: configura entrada (0) ou saida (1).
 * PORT: escreve na saida ou habilita o pull-up de uma entrada.
 * PIN: le o nivel logico de uma entrada.
 * BIT: posicao do pino dentro do registrador; use _BV(BIT) como mascara.
 *
 * Os numeros D5, D8, etc. sao os nomes na placa. Em C puro usamos os
 * registradores e bits abaixo, em vez da numeracao do framework Arduino.
 */

/* Ponte H L298N: ENA = D5 / PD5 / OC0B.
 * O PWM deste firmware usa a saida OC0B do Timer0, portanto exige D5.
 * Mudar para outro pino PWM exige adaptar tambem o Timer em motor.c.
 */
#define L298N_ENA_DDR  DDRD
#define L298N_ENA_PORT PORTD
#define L298N_ENA_BIT  PD5

/* Ponte H L298N: IN1 = D8 / PB0. */
#define L298N_IN1_DDR  DDRB
#define L298N_IN1_PORT PORTB
#define L298N_IN1_BIT  PB0

/* Ponte H L298N: IN2 = D9 / PB1. */
#define L298N_IN2_DDR  DDRB
#define L298N_IN2_PORT PORTB
#define L298N_IN2_BIT  PB1

/* Encoder: A = D2 / PD2 / INT0; B = D3 / PD3 / INT1.
 * Saidas NPN open collector: A e B precisam de pull-up.
 * ENCODER_PULLUPS = 1 em config.h habilita os dois pull-ups internos.
 * Os dois canais pertencem ao mesmo PORTD e sao lidos juntos.
 * As interrupcoes externas em sensors.c exigem esta ligacao D2/D3.
 */
#define ENCODER_DDR   DDRD
#define ENCODER_PORT  PORTD
#define ENCODER_INPUT PIND
#define ENCODER_A_BIT PD2
#define ENCODER_B_BIT PD3

/* Sensor de corrente HW-872A/B/C: saida analogica = A0 / PC0 / ADC0.
 * Ao mudar a entrada analogica, ajuste o bit, o canal e o bit DIDR juntos.
 */
#define CURRENT_SENSOR_DDR         DDRC
#define CURRENT_SENSOR_PORT        PORTC
#define CURRENT_SENSOR_BIT         PC0
#define CURRENT_SENSOR_ADC_CHANNEL 0U
#define CURRENT_SENSOR_ADC_DIDR_BIT ADC0D

/* LED L integrado ao Nano: D13 / PB5, ativo em nivel alto. */
#define CONNECTION_LED_DDR  DDRB
#define CONNECTION_LED_PORT PORTB
#define CONNECTION_LED_BIT  PB5

#endif
```

### 19.4. `firmware/include/control.h`

Estado e funções de timeout.

```c
#ifndef CONTROL_H
#define CONTROL_H

#include <stdint.h>

/* Estado compartilhado entre o programa principal e a interrupcao de 1 ms. */
typedef struct {
    uint16_t timeout_remaining_ms;
    uint8_t pwm;
} control_t;

/* Aplica PWM direto e renova o prazo de comunicacao. Nao implementa PID. */
void control_set(volatile control_t *state, uint8_t pwm);

/* Chamar uma vez a cada milissegundo. Ao expirar o prazo, zera o PWM. */
void control_tick(volatile control_t *state);

#endif
```

### 19.5. `firmware/include/command.h`

Interface do parser de comando.

```c
#ifndef COMMAND_H
#define COMMAND_H

#include <stdint.h>

/* Retorna 1 somente para STOP ou PWM,0..255 completos. */
uint8_t command_parse(const char *line, uint8_t *pwm);

#endif
```

### 19.6. `firmware/include/motor.h`

Interface de acionamento.

```c
#ifndef MOTOR_H
#define MOTOR_H

#include <stdint.h>

void motor_init(void);

/* PWM direto (0 a 255); zero desliga PWM e as duas entradas de direcao. */
void motor_set(uint8_t pwm);
uint8_t motor_pwm(void);

/* Chamado exclusivamente pela interrupcao do relogio de 1 ms. */
void motor_tick_isr(void);

#endif
```

### 19.7. `firmware/include/timebase.h`

Interface do relógio.

```c
#ifndef TIMEBASE_H
#define TIMEBASE_H

#include <stdint.h>

void timebase_init(void);
uint32_t timebase_ms(void);

#endif
```

### 19.8. `firmware/include/encoder_decode.h`

Tabela de quadratura e convenção de sinal.

```c
#ifndef ENCODER_DECODE_H
#define ENCODER_DECODE_H

#include <stdint.h>
#include "config.h"

/* A ocupa o bit 0; B ocupa o bit 1. Cada combinacao AB vai de 0 a 3.
 * A tabela retorna +1 ou -1 por transicao valida, conforme o sentido.
 * Sem mudanca ou com os dois bits mudando juntos, retorna zero. */
static inline int8_t encoder_step(uint8_t previous_ab, uint8_t current_ab)
{
    /* Colunas: AB atual. Linhas: AB anterior. */
    static const int8_t steps[16] = {
         0, -1,  1,  0,
         1,  0,  0, -1,
        -1,  0,  0,  1,
         0,  1, -1,  0
    };

    return steps[(previous_ab << 2) | current_ab];
}

/* Ajusta somente a convencao de leitura, sem inverter a ponte H. */
static inline int8_t encoder_signed_step(uint8_t previous_ab, uint8_t current_ab)
{
    return ENCODER_SIGN * encoder_step(previous_ab, current_ab);
}

#endif
```

### 19.9. `firmware/include/sensors.h`

Interfaces do ADC, encoder e diagnóstico.

```c
#ifndef SENSORS_H
#define SENSORS_H

#include <stdint.h>

void sensors_init(void);

/* Contagem acumulada x4 desde que a placa foi ligada. Leitura atomica. */
uint32_t encoder_snapshot(void);

/* Contadores de diagnostico de 16 bits; voltam a zero apos 65535 eventos. */
typedef struct {
    uint16_t edges_a;
    uint16_t edges_b;
    uint16_t invalid_transitions;
    uint8_t levels_ab;
    uint8_t pullups_ab;
} encoder_diagnostics_t;

encoder_diagnostics_t encoder_diagnostics(void);

/* Media de oito leituras de A0, em unidades ADC (0 a 1023). */
uint16_t current_adc(void);

#endif
```

### 19.10. `firmware/include/uart.h`

Interface de filas e erros da UART.

```c
#ifndef UART_H
#define UART_H

#include <stdint.h>

void uart_init(void);

/* Retorna 1 se havia um byte disponivel; escreve esse byte em value. */
uint8_t uart_read(char *value);

/* Retorna e limpa o indicador de erro de recepcao. */
uint8_t uart_take_error(void);

/* Enfileira uma linha; retorna 0 se nao houver espaco. Nao bloqueia. */
uint8_t uart_send(const char *text);

#endif
```

### 19.11. `firmware/include/connection_led.h`

Interface do LED de conexão.

```c
#ifndef CONNECTION_LED_H
#define CONNECTION_LED_H

#include <stdint.h>

/* LED L aceso enquanto chegam comandos validos do painel. */
void connection_led_init(void);
void connection_led_refresh(uint32_t now_ms);
void connection_led_disconnect(void);
void connection_led_update(uint32_t now_ms);

#endif
```

### 19.12. `firmware/src/control.c`

Lógica que pode ser testada no computador.

```c
#include "control.h"
#include "config.h"

void control_set(volatile control_t *state, uint8_t pwm)
{
    state->pwm = pwm;

    if (pwm > 0) {
        state->timeout_remaining_ms = LINK_TIMEOUT_MS;
    } else {
        state->timeout_remaining_ms = 0;
    }
}

void control_tick(volatile control_t *state)
{
    if (state->timeout_remaining_ms == 0) {
        return;
    }

    --state->timeout_remaining_ms;
    if (state->timeout_remaining_ms == 0) {
        state->pwm = 0;
    }
}
```

### 19.13. `firmware/src/command.c`

Parser estrito de STOP/PWM.

```c
/* Comandos aceitos: STOP ou PWM,<numero de 0 a 255>. */
#include <string.h>

#include "command.h"

uint8_t command_parse(const char *line, uint8_t *pwm)
{
    if (strcmp(line, "STOP") == 0) {
        *pwm = 0;
        return 1;
    }

    if (strncmp(line, "PWM,", 4) != 0) {
        return 0;
    }

    const char *digit = line + 4; /* Pular o prefixo "PWM,". */
    uint16_t parsed_pwm = 0;
    if (*digit == '\0') {
        return 0;
    }

    while (*digit != '\0') {
        if (*digit < '0' || *digit > '9') {
            return 0;
        }

        parsed_pwm = parsed_pwm * 10 + (*digit - '0');
        if (parsed_pwm > 255) {
            return 0;
        }
        ++digit;
    }

    *pwm = (uint8_t)parsed_pwm;
    return 1;
}
```

### 19.14. `firmware/src/motor.c`

Timer0 e aplicação da direção/PWM.

```c
/* Ponte H L298N. Consulte a pinagem em pins.h. */
#include <avr/io.h>
#include <util/atomic.h>
#include "control.h"
#include "config.h"
#include "motor.h"
#include "pins.h"

static volatile control_t state;


static void apply_motor_output(void)
{
    if (state.pwm == 0) {
        /* Desconectar OC0B e manter D5 baixo evita pulsos residuais no zero. */
        TCCR0A &= (uint8_t)~_BV(COM0B1);
        L298N_ENA_PORT &= (uint8_t)~_BV(L298N_ENA_BIT);
        L298N_IN1_PORT &= (uint8_t)~_BV(L298N_IN1_BIT);
        L298N_IN2_PORT &= (uint8_t)~_BV(L298N_IN2_BIT);
        OCR0B = 0;
    } else {
#if MOTOR_DIRECTION == 1
        /* Sentido positivo fisico: o mesmo que girou continuamente nos ensaios. */
        L298N_IN2_PORT &= (uint8_t)~_BV(L298N_IN2_BIT);
        L298N_IN1_PORT |= _BV(L298N_IN1_BIT);
#else
        /* Sentido fisico contrario. O sinal do encoder continua independente. */
        L298N_IN1_PORT &= (uint8_t)~_BV(L298N_IN1_BIT);
        L298N_IN2_PORT |= _BV(L298N_IN2_BIT);
#endif
        OCR0B = state.pwm;
        TCCR0A |= _BV(COM0B1);
    }
}

void motor_init(void)
{
    L298N_ENA_PORT &= (uint8_t)~_BV(L298N_ENA_BIT);
    L298N_IN1_PORT &= (uint8_t)~_BV(L298N_IN1_BIT);
    L298N_IN2_PORT &= (uint8_t)~_BV(L298N_IN2_BIT);
    L298N_ENA_DDR |= _BV(L298N_ENA_BIT);
    L298N_IN1_DDR |= _BV(L298N_IN1_BIT);
    L298N_IN2_DDR |= _BV(L298N_IN2_BIT);
    /* D5 / OC0B, Fast PWM 8 bits, /64: aproximadamente 977 Hz. */
    TCCR0A = _BV(WGM01) | _BV(WGM00);
    TCCR0B = _BV(CS01) | _BV(CS00);
    TIMSK0 = 0;
    motor_set(0);
}

void motor_set(uint8_t pwm)
{
    /* O ATmega e de 8 bits: proteger o estado de 16 bits contra interrupcoes. */
    ATOMIC_BLOCK(ATOMIC_RESTORESTATE) {
        control_set(&state, pwm);
        apply_motor_output();
    }
}

uint8_t motor_pwm(void)
{
    return state.pwm;
}

void motor_tick_isr(void)
{
    uint8_t previous_pwm = state.pwm;
    control_tick(&state);
    if (previous_pwm != state.pwm) {
        apply_motor_output();
    }
}
```

### 19.15. `firmware/src/timebase.c`

Timer1 e interrupção de 1 ms.

```c
#include <avr/io.h>
#include <avr/interrupt.h>
#include <util/atomic.h>
#include "timebase.h"
#include "motor.h"

#if F_CPU != 16000000UL

#error "A base de tempo exige clock de 16 MHz."
#endif
static volatile uint32_t ticks_ms;

void timebase_init(void)
{
    /* Timer1 CTC /64, 250 contagens = 1 ms. OC1A/B desconectados (D9 e GPIO). */
    TCCR1A = 0;
    TCCR1B = 0;
    TCNT1 = 0;
    OCR1A = 249;
    ticks_ms = 0;
    TIFR1 = _BV(OCF1A);
    TIMSK1 = _BV(OCIE1A);
    TCCR1B = _BV(WGM12) | _BV(CS11) | _BV(CS10);
}

ISR(TIMER1_COMPA_vect)
{
    ++ticks_ms;
    motor_tick_isr(); /* Timeout independente do processamento serial. */
}

uint32_t timebase_ms(void)
{
    uint32_t snapshot;
    ATOMIC_BLOCK(ATOMIC_RESTORESTATE) {
        snapshot = ticks_ms;
    }
    return snapshot;
}
```

### 19.16. `firmware/src/sensors.c`

Encoder por interrupção e média ADC.

```c
#include <avr/io.h>
#include <avr/interrupt.h>
#include <util/atomic.h>
#include "config.h"
#include "sensors.h"
#include "encoder_decode.h"
#include "pins.h"

#define ADC_SAMPLE_COUNT 8U

/* volatile: o valor muda dentro das interrupcoes do encoder. */
static volatile uint32_t encoder_count;
static uint8_t previous_ab;
static volatile uint16_t encoder_edges_a;
static volatile uint16_t encoder_edges_b;
static volatile uint16_t encoder_invalid_transitions;

static inline uint8_t encoder_read_ab(void)
{
    /* Uma unica leitura captura A e B no mesmo instante.
     * A decodificacao espera A no bit 0 e B no bit 1. */
    uint8_t input_levels = ENCODER_INPUT;
    uint8_t channel_a = (input_levels >> ENCODER_A_BIT) & 1U;
    uint8_t channel_b = (input_levels >> ENCODER_B_BIT) & 1U;
    return channel_a | (channel_b << 1);
}

static inline void encoder_update(void)
{
    uint8_t current_ab = encoder_read_ab();
    if ((previous_ab ^ current_ab) == 3U) {
        ++encoder_invalid_transitions;
    }
    encoder_count += encoder_signed_step(previous_ab, current_ab);
    previous_ab = current_ab;
}

/* Qualquer mudanca em A ou B atualiza a contagem de quadratura. */
ISR(INT0_vect)
{
    ++encoder_edges_a;
    encoder_update();
}

ISR(INT1_vect)
{
    ++encoder_edges_b;
    encoder_update();
}

void sensors_init(void)
{
    /* D2 / INT0 = encoder A; D3 / INT1 = encoder B. */
    ENCODER_DDR &= (uint8_t)~(_BV(ENCODER_A_BIT) | _BV(ENCODER_B_BIT));
#if ENCODER_PULLUPS
    /* NPN open collector: PORT em 1, com DDR em 0, ativa o pull-up
     * interno de cada canal. O transistor do encoder leva o sinal a zero. */
    ENCODER_PORT |= _BV(ENCODER_A_BIT) | _BV(ENCODER_B_BIT);
#else
    ENCODER_PORT &= (uint8_t)~(_BV(ENCODER_A_BIT) | _BV(ENCODER_B_BIT));
#endif
    previous_ab = encoder_read_ab();
    EICRA = _BV(ISC00) | _BV(ISC10);
    EIFR = _BV(INTF0) | _BV(INTF1);
    EIMSK = _BV(INT0) | _BV(INT1);
    /* A0 = sensor de corrente; ADC com referencia AVcc e clock /128. */
    CURRENT_SENSOR_DDR &= (uint8_t)~_BV(CURRENT_SENSOR_BIT);
    CURRENT_SENSOR_PORT &= (uint8_t)~_BV(CURRENT_SENSOR_BIT);
    ADMUX = _BV(REFS0) | CURRENT_SENSOR_ADC_CHANNEL;
    ADCSRB = 0;
    DIDR0 = _BV(CURRENT_SENSOR_ADC_DIDR_BIT);
    ADCSRA = _BV(ADEN) | _BV(ADPS2) | _BV(ADPS1) | _BV(ADPS0);
}

uint32_t encoder_snapshot(void)
{
    uint32_t count_snapshot;
    /* A leitura dos quatro bytes deve acontecer sem uma interrupcao no meio. */
    ATOMIC_BLOCK(ATOMIC_RESTORESTATE) {
        count_snapshot = encoder_count;
    }
    return count_snapshot;
}

encoder_diagnostics_t encoder_diagnostics(void)
{
    encoder_diagnostics_t diagnostics;
    ATOMIC_BLOCK(ATOMIC_RESTORESTATE) {
        diagnostics.edges_a = encoder_edges_a;
        diagnostics.edges_b = encoder_edges_b;
        diagnostics.invalid_transitions = encoder_invalid_transitions;
        diagnostics.levels_ab = encoder_read_ab();
        uint8_t pullup_register = ENCODER_PORT;
        diagnostics.pullups_ab = ((pullup_register >> ENCODER_A_BIT) & 1U)
                              | (((pullup_register >> ENCODER_B_BIT) & 1U) << 1);
    }
    return diagnostics;
}

uint16_t current_adc(void)
{
    uint16_t adc_sum = 0;
    /* Media de 8 leituras; interrupcoes do encoder continuam ativas. */
    for (uint8_t sample = 0; sample < ADC_SAMPLE_COUNT; ++sample) {
        ADCSRA |= _BV(ADSC);
        while (ADCSRA & _BV(ADSC)) {
            /* Esperar a conversao terminar; o encoder continua sendo atendido. */
        }
        adc_sum += ADC;
    }
    /* Somar metade do divisor faz o arredondamento para o inteiro mais proximo. */
    return (adc_sum + ADC_SAMPLE_COUNT / 2) / ADC_SAMPLE_COUNT;
}
```

### 19.17. `firmware/src/uart.c`

Recepção e transmissão com filas circulares.

```c
/* UART com buffers circulares: o programa principal nao espera cada byte sair.
 * Os tamanhos sao potencias de dois; a mascara faz o indice voltar ao inicio. */
#include <avr/io.h>
#include <avr/interrupt.h>
#include <util/atomic.h>
#include <string.h>
#include "config.h"
#include "uart.h"

#define UART_DIVISOR ((F_CPU + 4UL * SERIAL_BAUD) / (8UL * SERIAL_BAUD) - 1UL)
#define RX_SIZE 64U
#define TX_SIZE 128U
static volatile char receive_buffer[RX_SIZE];
static char transmit_buffer[TX_SIZE];
static volatile uint8_t receive_write_index;
static volatile uint8_t receive_read_index;
static volatile uint8_t receive_error;
static volatile uint16_t transmit_write_index;
static volatile uint16_t transmit_read_index;

void uart_init(void)
{
    UCSR0B = 0;
    UCSR0A = _BV(U2X0); /* Velocidade dupla para aproximar 115200 baud. */
    UBRR0H = (uint8_t)(UART_DIVISOR >> 8);
    UBRR0L = (uint8_t)UART_DIVISOR;
    UCSR0C = _BV(UCSZ01) | _BV(UCSZ00); /* 8 bits, sem paridade, 1 stop. */
    UCSR0B = _BV(TXEN0) | _BV(RXEN0) | _BV(RXCIE0);
}

ISR(USART_RX_vect)
{
    uint8_t status = UCSR0A;
    char received_byte = UDR0;
    uint8_t next_write_index = (receive_write_index + 1U) & (RX_SIZE - 1U);
    if ((status & (_BV(FE0) | _BV(DOR0) | _BV(UPE0))) || next_write_index == receive_read_index) {
        receive_error = 1;
        return;
    }
    receive_buffer[receive_write_index] = received_byte;
    receive_write_index = next_write_index;
}

ISR(USART_UDRE_vect)
{
    if (transmit_read_index == transmit_write_index) {
        UCSR0B &= (uint8_t)~_BV(UDRIE0);
    } else {
        UDR0 = transmit_buffer[transmit_read_index];
        transmit_read_index = (transmit_read_index + 1U) & (TX_SIZE - 1U);
    }
}

uint8_t uart_read(char *received_byte)
{
    if (receive_read_index == receive_write_index) {
        return 0;
    }
    *received_byte = receive_buffer[receive_read_index];
    receive_read_index = (receive_read_index + 1U) & (RX_SIZE - 1U);
    return 1;
}

uint8_t uart_take_error(void)
{
    uint8_t error;
    ATOMIC_BLOCK(ATOMIC_RESTORESTATE) {
        error = receive_error;
        receive_error = 0;
        if (error) {
            receive_read_index = receive_write_index;
        }
    }
    return error;
}

uint8_t uart_send(const char *text)
{
    uint16_t write_index;
    uint16_t read_index;
    uint16_t length = strlen(text);
    ATOMIC_BLOCK(ATOMIC_RESTORESTATE) {
        write_index = transmit_write_index;
        read_index = transmit_read_index;
    }

    uint16_t free_space = (read_index - write_index - 1U) & (TX_SIZE - 1U);
    if (length > free_space) {
        return 0;
    }
    /* Copia com IRQs ativas; publica a nova cabeca apenas apos a linha completa. */
    for (uint16_t i = 0; i < length; ++i) {
        transmit_buffer[write_index] = text[i];
        write_index = (write_index + 1U) & (TX_SIZE - 1U);
    }
    ATOMIC_BLOCK(ATOMIC_RESTORESTATE) {
        transmit_write_index = write_index;
        UCSR0B |= _BV(UDRIE0);
    }
    return 1;
}
```

### 19.18. `firmware/src/connection_led.c`

Atividade, expiração e desconexão do LED.

```c
#include "config.h"
#include "connection_led.h"
#include "pins.h"

static uint8_t connection_active;
static uint32_t last_command_ms;

void connection_led_init(void)
{
    CONNECTION_LED_PORT &= (uint8_t)~_BV(CONNECTION_LED_BIT);
    CONNECTION_LED_DDR |= _BV(CONNECTION_LED_BIT);
    connection_active = 0;
}

void connection_led_refresh(uint32_t now_ms)
{
    last_command_ms = now_ms;
    connection_active = 1;
    CONNECTION_LED_PORT |= _BV(CONNECTION_LED_BIT);
}

void connection_led_disconnect(void)
{
    connection_active = 0;
    CONNECTION_LED_PORT &= (uint8_t)~_BV(CONNECTION_LED_BIT);
}

void connection_led_update(uint32_t now_ms)
{
    /* O USB pode cair sem enviar DISCONNECT; nesse caso, usar o timeout. */
    if (connection_active && (uint32_t)(now_ms - last_command_ms) >= LINK_TIMEOUT_MS) {
        connection_led_disconnect();
    }
}
```

### 19.19. `firmware/src/main.c`

Integração dos módulos e protocolo.

```c
/* Fluxo principal: receber PWM, medir sensores e transmitir uma amostra. */
#include <avr/interrupt.h>
#include <avr/pgmspace.h>
#include <stdio.h>
#include <string.h>

#include "command.h"
#include "config.h"
#include "connection_led.h"
#include "motor.h"
#include "sensors.h"
#include "timebase.h"
#include "uart.h"

#define COMMAND_BUFFER_SIZE 20U
#define TELEMETRY_BUFFER_SIZE 110U
#define MAX_BYTES_PER_LOOP 64U

static char command_buffer[COMMAND_BUFFER_SIZE];
static uint8_t command_length;
static uint8_t discarding_command;
#if RESEARCH_MODE
/* A sobrecorrente fica travada ate reiniciar a placa. */
static uint8_t research_current_trip;
#endif

static void send_firmware_status(void)
{
    char output[80];
#if RESEARCH_MODE
    uint8_t pwm_limit = RESEARCH_MAX_PWM;
    uint8_t current_trip = research_current_trip;
#else
    uint8_t pwm_limit = 255;
    uint8_t current_trip = 0;
#endif
    /* Limites e falha ficam explicitos para o painel. STATUS nao aciona o motor. */
    snprintf_P(output, sizeof(output),
        PSTR("STATUS,1,%u,%u,%u,%d,%d,%lu,%u\n"),
        pwm_limit, RESEARCH_MODE, current_trip, ENCODER_SIGN, MOTOR_DIRECTION,
        (unsigned long)SAMPLE_PERIOD_MS, LINK_TIMEOUT_MS);
    uart_send(output);
}

static void send_encoder_diagnostics(void)
{
    char output[80];
    encoder_diagnostics_t diagnostics = encoder_diagnostics();

    /* Niveis A/B, bordas A/B, transicoes invalidas e pull-ups A/B. */
    snprintf_P(output, sizeof(output),
        PSTR("ENCODER,%u,%u,%u,%u,%u,%u,%u\n"),
        diagnostics.levels_ab & 1U,
        (diagnostics.levels_ab >> 1) & 1U,
        diagnostics.edges_a,
        diagnostics.edges_b,
        diagnostics.invalid_transitions,
        diagnostics.pullups_ab & 1U,
        (diagnostics.pullups_ab >> 1) & 1U);
    uart_send(output);
}

static void execute_command(void)
{
    uint8_t requested_pwm;
    command_buffer[command_length] = '\0';

    if (strcmp(command_buffer, "STATUS") == 0) {
        send_firmware_status();
        return;
    }

    if (strcmp(command_buffer, "DIAG") == 0) {
        /* Diagnostico sempre realizado com a saida do motor desligada. */
        motor_set(0);
        send_encoder_diagnostics();
        return;
    }

    if (strcmp(command_buffer, "PING") == 0) {
        /* Mantem a indicacao de conexao mesmo com o motor parado.
         * Nao renova o timeout de PWM nem altera o acionamento. */
        connection_led_refresh(timebase_ms());
        return;
    }

    if (strcmp(command_buffer, "DISCONNECT") == 0) {
        motor_set(0);
        connection_led_disconnect();
        return;
    }

    if (command_parse(command_buffer, &requested_pwm)) {
#if RESEARCH_MODE
        if (requested_pwm > RESEARCH_MAX_PWM || (requested_pwm > 0 && research_current_trip)) {
            motor_set(0);
            send_firmware_status();
            return;
        }
#endif
        motor_set(requested_pwm);
        connection_led_refresh(timebase_ms());
    } else {
        /* Um comando invalido interrompe o acionamento. */
        motor_set(0);
        connection_led_disconnect();
    }
}

static void receive_commands(void)
{
    char received_byte;

    if (uart_take_error()) {
        motor_set(0);
        connection_led_disconnect();
        command_length = 0;
        discarding_command = 1;
    }

    /* Limitar a leitura permite atender os sensores mesmo com muito trafego. */
    for (uint8_t bytes_read = 0; bytes_read < MAX_BYTES_PER_LOOP; ++bytes_read) {
        if (!uart_read(&received_byte)) {
            break;
        }

        if (received_byte == '\n') {
            if (!discarding_command && command_length > 0) {
                execute_command();
            }
            command_length = 0;
            discarding_command = 0;
            continue;
        }

        if (received_byte == '\r' || discarding_command) {
            continue;
        }

        uint8_t invalid_character = received_byte < 32 || received_byte > 126;
        uint8_t buffer_full = command_length >= COMMAND_BUFFER_SIZE - 1;
        if (invalid_character || buffer_full) {
            motor_set(0);
            connection_led_disconnect();
            /* Ignorar o restante desta linha; a proxima comeca normalmente. */
            discarding_command = 1;
            continue;
        }

        command_buffer[command_length] = received_byte;
        ++command_length;
    }
}

static void send_measurements(uint32_t now_ms, uint32_t elapsed_ms, uint32_t encoder_count, int32_t encoder_delta)
{
    char telemetry_buffer[TELEMETRY_BUFFER_SIZE];
    uint16_t adc_reading = current_adc();
#if RESEARCH_MODE
    if (!research_current_trip && (adc_reading < RESEARCH_ADC_MIN || adc_reading > RESEARCH_ADC_MAX)) {
        research_current_trip = 1;
        motor_set(0);
        send_firmware_status();
    }
#endif

    /* Ordem: identificacao, versao, tempo, intervalo, encoder, delta, ADC, PWM, CPR.
     * PSTR guarda o formato na Flash. No Nano, a RAM disponivel e de apenas 2 KB.
     * O Python converte os inteiros para graus, RPM e amperes. */
    snprintf_P(telemetry_buffer, sizeof(telemetry_buffer),
        PSTR("MOTOR,1,%lu,%lu,%ld,%ld,%u,%u,%lu\n"),
        (unsigned long)now_ms,
        (unsigned long)elapsed_ms,
        (long)(int32_t)encoder_count,
        (long)encoder_delta,
        adc_reading,
        motor_pwm(),
        (unsigned long)ENCODER_CPR);

    uart_send(telemetry_buffer);
}

int main(void)
{
    uint32_t previous_status_ms = (uint32_t)-1000;
    uint32_t previous_sample_ms = 0;
    uint32_t previous_encoder_count = 0;

    cli(); /* Configurar o hardware antes de permitir interrupcoes. */
    connection_led_init();
    motor_init();
    sensors_init();
    uart_init();
    timebase_init();
    sei();

    for (;;) {
        receive_commands();

        uint32_t now_ms = timebase_ms();
        connection_led_update(now_ms);
        if ((uint32_t)(now_ms - previous_status_ms) >= 1000) {
            send_firmware_status();
            previous_status_ms = now_ms;
        }
        /* Subtracao sem sinal tambem funciona quando o relogio volta a zero. */
        uint32_t elapsed_ms = now_ms - previous_sample_ms;
        if (elapsed_ms < SAMPLE_PERIOD_MS) {
            continue;
        }

        uint32_t encoder_count = encoder_snapshot();
        int32_t encoder_delta = (int32_t)(encoder_count - previous_encoder_count);
        previous_sample_ms = now_ms;
        previous_encoder_count = encoder_count;

        send_measurements(now_ms, elapsed_ms, encoder_count, encoder_delta);
    }
}
```

### 19.20. `dashboard/requirements.txt`

Dependências Python do painel e dos gráficos.

```text
pyserial>=3.5,<4
matplotlib>=3.6,<4
```

### 19.21. `dashboard/requirements-plot.txt`

Dependência suficiente para plotar arquivos sem o painel.

```text
# Graficos ao vivo no painel e visualizacao/exportacao de CSVs.
matplotlib>=3.6,<4
```

### 19.22. `dashboard/protocol.py`

Validação dos campos e conversões em unidades físicas.

```python
"""Validacao da telemetria e conversoes para unidades fisicas.

Linha: MOTOR,1,tempo_ms,intervalo_ms,contagem,delta,adc,pwm,cpr
Os nomes curtos do dicionario correspondem aos campos enviados pelo firmware.
"""
import math

UINT32_MAX = 0xFFFFFFFF
INT32_MIN = -0x80000000
INT32_MAX = 0x7FFFFFFF
ADC_MAX = 1023
PWM_MAX = 255


def decode_line(line):
    """Converte uma linha completa em uma amostra; rejeita campos invalidos."""
    fields = line.decode('ascii').strip().split(',')
    if len(fields) != 9 or fields[:2] != ['MOTOR', '1']:
        raise ValueError('Telemetria MOTOR,1 esperada')

    field_names = ('t', 'dt', 'enc', 'delta', 'adc', 'pwm', 'cpr')
    measurement = dict(zip(field_names, map(int, fields[2:])))
    validate_measurement(measurement)

    counts_per_revolution = measurement['cpr']
    position_counts = measurement['enc'] % counts_per_revolution
    elapsed_ms = measurement['dt']
    delta_counts = measurement['delta']

    measurement['angle'] = position_counts * 360 / counts_per_revolution
    measurement['rpm'] = delta_counts * 60000 / (elapsed_ms * counts_per_revolution)
    return measurement


def validate_measurement(measurement):
    """Confere os limites dos inteiros e evita divisoes por zero."""
    valid_time = 0 <= measurement['t'] <= UINT32_MAX
    valid_interval = 1 <= measurement['dt'] <= UINT32_MAX
    valid_encoder = INT32_MIN <= measurement['enc'] <= INT32_MAX
    valid_delta = INT32_MIN <= measurement['delta'] <= INT32_MAX
    valid_adc = 0 <= measurement['adc'] <= ADC_MAX
    valid_pwm = 0 <= measurement['pwm'] <= PWM_MAX
    valid_resolution = 1 <= measurement['cpr'] <= UINT32_MAX

    if not all((valid_time, valid_interval, valid_encoder, valid_delta,
                valid_adc, valid_pwm, valid_resolution)):
        raise ValueError('Telemetria fora da faixa')


def current_amperes(adc, vref, zero, sensitivity):
    """I = (tensao medida - tensao sem corrente) / sensibilidade em V/A."""
    calibration_is_finite = all(
        math.isfinite(value) for value in (vref, zero, sensitivity)
    )
    if not calibration_is_finite or vref <= 0 or sensitivity <= 0:
        raise ValueError('Vref e sensibilidade devem ser positivas e finitas')

    sensor_voltage = adc * vref / ADC_MAX
    voltage_above_zero = sensor_voltage - zero
    return voltage_above_zero / sensitivity


def decode_firmware_status(line):
    """Configuracao/falha enviada pelo Nano; nao altera o formato do CSV."""
    fields = line.decode('ascii').strip().split(',')
    if len(fields) != 9 or fields[:2] != ['STATUS', '1']:
        raise ValueError('STATUS,1 esperado')
    names = ('pwm_max', 'research', 'current_trip', 'encoder_sign',
             'motor_direction', 'sample_ms', 'timeout_ms')
    status = dict(zip(names, map(int, fields[2:])))
    if not (1 <= status['pwm_max'] <= 255
            and status['research'] in (0, 1) and status['current_trip'] in (0, 1)
            and status['encoder_sign'] in (-1, 1) and status['motor_direction'] in (-1, 1)
            and 1 <= status['sample_ms'] <= UINT32_MAX
            and 1 <= status['timeout_ms'] <= 65535):
        raise ValueError('Configuracao do firmware invalida')
    return status
```

### 19.23. `dashboard/csv_recorder.py`

Registro de todas as amostras e calibração fixa.

```python
"""Grava todas as amostras recebidas; usa o tempo real do Arduino."""
import csv

from protocol import current_amperes

SAMPLE_INTERVAL_MS = None  # None: preservar a taxa real; inteiro: decimacao opcional.
CSV_COLUMNS = (
    'tempo_s', 'tempo_arduino_ms', 'pwm_enviado', 'pwm_aplicado',
    'corrente_adc', 'tensao_sensor_v', 'corrente_a',
    'encoder_contagens', 'angulo_graus', 'velocidade_rpm',
    'intervalo_amostra_ms', 'encoder_delta',
)


class CsvRecorder:
    def __init__(self, path, calibration=None, vref=None, interval_ms=SAMPLE_INTERVAL_MS):
        if interval_ms is not None and (type(interval_ms) is not int or interval_ms <= 0):
            raise ValueError("O intervalo deve ser None ou um inteiro positivo em ms.")
        self.interval_ms = interval_ms
        # A calibracao e fixada no inicio para manter a mesma escala no arquivo.
        self.calibration = calibration
        self.vref = vref
        self.rows_written = 0
        self.previous_time_ms = None
        self.elapsed_ms = 0
        self.next_sample_ms = 0
        self.file = open(path, 'w', newline='', encoding='utf-8')
        try:
            self.writer = csv.writer(self.file)
            self.writer.writerow(CSV_COLUMNS)
            self.file.flush()
        except Exception:
            self.file.close()
            raise

    def record(self, measurement, sent_pwm):
        now_ms = measurement['t']
        if self.previous_time_ms is not None:
            elapsed = (now_ms - self.previous_time_ms) & 0xffffffff
            if elapsed >= 0x80000000:
                raise ValueError('Relogio do Arduino reiniciou; inicie outro arquivo.')
            if elapsed == 0:
                return False  # Nao repetir a mesma amostra no mesmo instante.
            self.elapsed_ms += elapsed
        self.previous_time_ms = now_ms

        if self.interval_ms is not None and self.elapsed_ms < self.next_sample_ms:
            return False

        # Em uma falha de comunicacao, manter o tempo real e nao inventar linhas.
        if self.interval_ms is not None:
            self.next_sample_ms = (self.elapsed_ms // self.interval_ms + 1) * self.interval_ms
        voltage = ''
        amps = ''
        if self.vref is not None:
            voltage = f'{measurement["adc"] * self.vref / 1023:.6f}'
        if self.calibration is not None:
            amps = f'{current_amperes(measurement["adc"], *self.calibration):.6f}'
        self.writer.writerow((
            f'{self.elapsed_ms / 1000:.3f}', now_ms, sent_pwm, measurement['pwm'],
            measurement['adc'], voltage, amps, measurement['enc'],
            f'{measurement["angle"]:.6f}', f'{measurement["rpm"]:.6f}',
            measurement['dt'], measurement['delta'],
        ))
        self.file.flush()
        self.rows_written += 1
        return True

    def close(self):
        self.file.close()
```

### 19.24. `dashboard/live_plot.py`

Histórico, RPM/PWM sobrepostos e corrente embaixo.

```python
"""Grafico ao vivo: guarda as amostras e redesenha em ritmo separado da serial."""
from collections import deque
import math
import tkinter as tk
from tkinter import ttk


class LiveSamples:
    """Historico limitado em memoria, com o relogio real do Arduino."""
    def __init__(self):
        self.rows = deque(maxlen=5000)
        self.previous_ms = None
        self.elapsed_ms = 0

    def clear(self):
        self.rows.clear()
        self.previous_ms = None
        self.elapsed_ms = 0

    def append(self, measurement, sent_pwm, current):
        timestamp = measurement['t']
        if self.previous_ms is not None:
            interval = (timestamp - self.previous_ms) & 0xffffffff
            if interval == 0:
                return
            if interval >= 0x80000000:
                self.clear()  # A placa reiniciou: comecar outra linha do tempo.
            else:
                self.elapsed_ms += interval
        self.previous_ms = timestamp
        self.rows.append((self.elapsed_ms / 1000, sent_pwm, measurement['pwm'],
                          measurement['rpm'], current, measurement['dt'] / 1000))

    def window(self, seconds):
        """Retorna pontos reais, interrompendo linhas onde faltam amostras."""
        if not self.rows:
            return []
        start = self.rows[-1][0] - seconds
        result = []
        previous = None
        for row in self.rows:
            if row[0] < start:
                continue
            if previous is not None and row[0] - previous[0] > 1.5 * row[5] + 1e-9:
                result.append((previous[0] + previous[5],) + (math.nan,) * 5)
            result.append(row)
            previous = row
        return result


class LivePlot(tk.Toplevel):
    """Janela independente: fechar ou pausar o desenho nao altera a aquisicao."""
    def __init__(self, parent, samples):
        # Importacao tardia: o controle do motor funciona sem Matplotlib.
        from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
        from matplotlib.figure import Figure

        super().__init__(parent)
        self.title('Motor DC — gráfico em tempo real')
        self.geometry('920x740')
        self.minsize(680, 540)
        self.samples = samples
        self.paused = False
        self.dirty = True
        self.after_id = None
        self.seconds = tk.StringVar(value='5')

        actions = ttk.Frame(self, padding=10)
        actions.pack(fill='x')
        ttk.Label(actions, text='Janela (s)').pack(side='left')
        selector = ttk.Combobox(actions, textvariable=self.seconds,
                                values=('1', '2', '5', '10'), width=5, state='readonly')
        selector.pack(side='left', padx=8)
        selector.bind('<<ComboboxSelected>>', lambda event: self.request_draw())
        self.pause_button = ttk.Button(actions, text='Pausar visualização', command=self.toggle_pause)
        self.pause_button.pack(side='left')
        ttk.Label(actions, text='Pausar o gráfico mantém a gravação CSV.').pack(side='right')

        figure = Figure(figsize=(9, 6), dpi=100, layout='constrained')
        rpm_axis, current_axis = figure.subplots(2, 1, sharex=True)
        pwm_axis = rpm_axis.twinx()
        # PWM e RPM compartilham o tempo, mas mantem suas unidades e escalas.
        self.axes = (pwm_axis, rpm_axis, current_axis)
        for axis, label in ((rpm_axis, 'Rotação (RPM)'), (current_axis, 'Corrente (A)')):
            axis.set_ylabel(label)
            axis.grid(True, color='#dddddd', linewidth=.6)
            axis.spines[['top', 'right']].set_visible(False)
        rpm_axis.set_title('Rotação e comando aplicado', loc='left', fontsize=10)
        rpm_axis.yaxis.label.set_color('#26734d')
        rpm_axis.tick_params(axis='y', colors='#26734d')
        pwm_axis.set_ylabel('PWM (0–255)', color='#1f77b4')
        pwm_axis.tick_params(axis='y', colors='#1f77b4')
        pwm_axis.spines['top'].set_visible(False)
        self.lines = [
            pwm_axis.step([], [], where='post', label='PWM enviado', color='#1f77b4')[0],
            pwm_axis.step([], [], where='post', label='PWM aplicado', color='#d97706', linestyle='--')[0],
            rpm_axis.plot([], [], label='Rotação', color='#26734d', marker='.', markersize=3, linewidth=1)[0],
            current_axis.plot([], [], color='#b63636', marker='.', markersize=3, linewidth=1)[0],
        ]
        rpm_axis.legend(handles=self.lines[:3], loc='upper left', frameon=True, facecolor='white',
                        edgecolor='none', framealpha=.95, ncol=3, fontsize=9)
        pwm_axis.set_ylim(-8, 263)
        current_axis.set_xlabel('Tempo do ensaio (s)')
        self.current_note = current_axis.text(.5, .5, 'Preencha a calibração para visualizar amperes.',
                                             ha='center', transform=current_axis.transAxes)
        self.canvas = FigureCanvasTkAgg(figure, master=self)
        toolbar = NavigationToolbar2Tk(self.canvas, self, pack_toolbar=False)
        toolbar.pack(side='bottom', fill='x')
        self.canvas.get_tk_widget().pack(fill='both', expand=True)
        ttk.Label(self, text='Todas as amostras recebidas · desenho até 10 vezes/s · ao iniciar CSV, tempo volta a zero',
                  padding=(10, 4)).pack(side='bottom', fill='x')
        self.protocol('WM_DELETE_WINDOW', self.close)
        self.refresh()

    def request_draw(self):
        self.dirty = True

    def toggle_pause(self):
        self.paused = not self.paused
        self.pause_button.configure(text='Retomar visualização' if self.paused else 'Pausar visualização')
        self.dirty = True

    def refresh(self):
        if not self.paused:
            rows = self.samples.window(float(self.seconds.get()))
            # Sem dados novos, conservar tambem o zoom manual da barra de ferramentas.
            if rows and (self.dirty or rows[-1] != getattr(self, 'last_row', None)):
                times = [row[0] for row in rows]
                for column, line in enumerate(self.lines, start=1):
                    line.set_data(times, [row[column] for row in rows])
                end = rows[-1][0]
                self.axes[0].set_xlim(max(0, end-float(self.seconds.get())), max(end, .01))
                for axis in self.axes[1:]:
                    axis.relim()
                    axis.autoscale_view(scalex=False)
                self.current_note.set_visible(not any(math.isfinite(row[4]) for row in rows))
                self.last_row = rows[-1]
                self.dirty = False
                self.canvas.draw_idle()
        self.after_id = self.after(100, self.refresh)

    def close(self):
        if self.after_id is not None:
            self.after_cancel(self.after_id)
        self.destroy()
```

### 19.25. `dashboard/app.py`

Painel completo; callbacks coordenam serial, arquivo e gráficos.

```python
"""Painel de PWM manual.

Fluxo: abrir a serial -> receber telemetria -> liberar Iniciar -> repetir PWM.
O Tkinter chama poll() periodicamente, sem uma thread adicional.
"""
import time
import math
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

import serial
from serial.tools import list_ports
from protocol import decode_line, current_amperes, decode_firmware_status
from csv_recorder import CsvRecorder
from live_plot import LiveSamples, LivePlot
from motor_constants import MotorConstantsWindow

SERIAL_BAUD = 115200
POLL_INTERVAL_MS = 20
COMMAND_INTERVAL_SECONDS = 0.1
TELEMETRY_TIMEOUT_SECONDS = 1.0
MAX_SERIAL_READ_BYTES = 2048
MAX_TELEMETRY_LINE_BYTES = 160


class Dashboard(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('Motor DC — PWM manual')
        self.geometry('680x770')
        self.minsize(620, 760)
        self.connection = None
        self.firmware_info = None
        self.running = False
        self.last_sent_pwm = 0
        self.recorder = None
        self.live_samples = LiveSamples()
        self.live_plot = None
        self.constants_window = None
        self.last_telemetry_at = 0
        self.last_command_at = 0
        self.receive_buffer = bytearray()
        self.discarding_line = False
        self.latest_measurement = None
        self.status = tk.StringVar(value='Selecione a porta e conecte.')
        self.pwm = tk.IntVar(value=0)
        measurement_names = ('current', 'angle', 'rpm', 'adc', 'applied')
        self.values = {
            name: tk.StringVar(value='—') for name in measurement_names
        }
        self.control_description = tk.StringVar(value='PWM desejado (aguardando placa)')
        self.pwm_description = tk.StringVar(value='0 / 255  ·  0%')
        self.link_description = tk.StringVar(value='115200 baud · 8N1')
        self.connection_state = tk.StringVar(value='DESCONECTADO')
        self.recording_status = tk.StringVar(value='Gravação parada · todas as amostras')
        self.current_note = tk.StringVar(value='Preencha a calibração abaixo')
        self.build_ui()
        self.pwm.trace_add('write', self.update_pwm_description)
        self.refresh_ports()
        self.protocol('WM_DELETE_WINDOW', self.close)
        self.poll_id = self.after(POLL_INTERVAL_MS, self.poll)

    def build_ui(self):
        """Interface compacta com controles padrao e secoes bem delimitadas."""
        page = ttk.Frame(self, padding=16)
        page.pack(fill='both', expand=True)
        page.columnconfigure(0, weight=1)
        page.rowconfigure(5, weight=1)

        self.build_connection_section(page)
        self.build_measurement_section(page)
        self.build_control_section(page)
        self.build_calibration_section(page)
        self.build_recording_section(page)

        ttk.Separator(page).grid(row=6, column=0, sticky='ew', pady=(12, 8))
        self.status_label = ttk.Label(page, textvariable=self.status, wraplength=600)
        self.status_label.grid(row=7, column=0, sticky='w')
        page.bind('<Configure>', self.resize_status_text)

    def resize_status_text(self, event):
        self.status_label.configure(wraplength=max(200, event.width - 32))

    def build_connection_section(self, page):
        section = ttk.LabelFrame(page, text='Conexão', padding=10)
        section.grid(row=0, column=0, sticky='ew', pady=(0, 10))
        section.columnconfigure(1, weight=1)
        ttk.Label(section, text='Porta').grid(row=0, column=0, padx=(0, 8))
        self.port = ttk.Combobox(section, width=22)
        self.port.grid(row=0, column=1, sticky='ew', padx=(0, 8))
        ttk.Button(section, text='Atualizar', command=self.refresh_ports).grid(
            row=0, column=2, padx=(0, 8)
        )
        self.connect_button = ttk.Button(
            section, text='Conectar', command=self.toggle_connection
        )
        self.connect_button.grid(row=0, column=3)
        ttk.Label(section, textvariable=self.link_description).grid(
            row=1, column=0, sticky='w', pady=(8, 0)
        )
        ttk.Button(section, text='Ensaio Ke / Kt', command=self.open_constants).grid(
            row=1, column=1, sticky='w', pady=(8, 0)
        )
        ttk.Label(section, textvariable=self.connection_state).grid(
            row=1, column=2, columnspan=2, sticky='e', pady=(8, 0)
        )

    def build_measurement_section(self, page):
        section = ttk.LabelFrame(page, text='Medições', padding=10)
        section.grid(row=1, column=0, sticky='ew', pady=(0, 10))
        section.columnconfigure(1, weight=1)
        measurements = (
            ('current', 'Corrente', 'A'),
            ('angle', 'Ângulo', '°'),
            ('rpm', 'Velocidade', 'RPM'),
            ('applied', 'PWM aplicado', ''),
            ('adc', 'Entrada do sensor', ''),
        )
        for row, (key, label, unit) in enumerate(measurements):
            ttk.Label(section, text=label, width=20).grid(
                row=row, column=0, sticky='w', pady=4
            )
            ttk.Label(section, textvariable=self.values[key], anchor='e').grid(
                row=row, column=1, sticky='ew', padx=(12, 10), pady=4
            )
            ttk.Label(section, text=unit, width=4).grid(
                row=row, column=2, sticky='w', pady=4
            )

    def build_control_section(self, page):
        section = ttk.LabelFrame(page, text='Controle manual de PWM', padding=10)
        section.grid(row=2, column=0, sticky='ew', pady=(0, 10))
        section.columnconfigure(0, weight=1)
        ttk.Label(section, textvariable=self.control_description).grid(row=0, column=0, sticky='w')
        ttk.Label(section, textvariable=self.pwm_description).grid(
            row=0, column=1, sticky='e'
        )
        self.slider = tk.Scale(
            section, from_=0, to=255, orient='horizontal', variable=self.pwm,
            showvalue=False, resolution=1, tickinterval=51,
            highlightthickness=0, state='disabled',
        )
        self.slider.grid(row=1, column=0, columnspan=2, sticky='ew', pady=(4, 8))
        actions = ttk.Frame(section)
        actions.grid(row=2, column=0, columnspan=2, sticky='e')
        self.start_button = ttk.Button(
            actions, text='Iniciar', command=self.start, state='disabled'
        )
        self.start_button.pack(side='left', padx=(0, 8))
        ttk.Button(actions, text='PARAR', command=self.stop).pack(side='left')

    def build_calibration_section(self, page):
        section = ttk.LabelFrame(page, text='Calibração da corrente', padding=10)
        section.grid(row=3, column=0, sticky='ew')
        self.calibration = {}
        self.calibration_entries = []
        fields = (
            ('vref', 'Referência ADC (V)', '5.0'),
            ('zero', 'Zero (V)', ''),
            ('sensitivity', 'Sensibilidade (V/A)', ''),
        )
        for column, (key, label, default) in enumerate(fields):
            section.columnconfigure(column, weight=1, uniform='calibration')
            field = ttk.Frame(section)
            field.grid(row=0, column=column, sticky='ew',
                       padx=(0 if column == 0 else 6, 0 if column == 2 else 6))
            ttk.Label(field, text=label).pack(anchor='w')
            field_value = tk.StringVar(value=default)
            entry = ttk.Entry(field, textvariable=field_value, width=12)
            entry.pack(fill='x', pady=(5, 0))
            self.calibration_entries.append(entry)
            self.calibration[key] = field_value
        ttk.Label(section, textvariable=self.current_note, wraplength=560).grid(
            row=1, column=0, columnspan=3, sticky='w', pady=(8, 0)
        )

    def build_recording_section(self, page):
        section = ttk.Frame(page)
        section.grid(row=4, column=0, sticky='ew', pady=(12, 0))
        section.columnconfigure(1, weight=1)
        self.record_button = ttk.Button(
            section, text='Gravar CSV', command=self.toggle_recording
        )
        self.record_button.grid(row=0, column=0, sticky='w', padx=(0, 12))
        ttk.Label(section, textvariable=self.recording_status, wraplength=410).grid(
            row=0, column=1, sticky='w'
        )
        ttk.Button(section, text='Gráfico em tempo real', command=self.open_live_plot).grid(
            row=1, column=0, columnspan=2, sticky='w', pady=(8, 0)
        )

    def open_constants(self):
        if self.constants_window is not None and self.constants_window.winfo_exists():
            self.constants_window.deiconify()
            self.constants_window.lift()
        else:
            self.constants_window = MotorConstantsWindow(self)

    def constants_capture_active(self):
        return (self.constants_window is not None and self.constants_window.winfo_exists()
                and self.constants_window.capture is not None)

    def open_live_plot(self):
        if self.live_plot is not None and self.live_plot.winfo_exists():
            self.live_plot.deiconify()
            self.live_plot.lift()
            return
        try:
            self.live_plot = LivePlot(self, self.live_samples)
        except ImportError:
            messagebox.showerror(
                'Gráfico em tempo real',
                'Instale as dependências no ambiente do painel:\n'
                'python3 -m pip install -r dashboard/requirements.txt', parent=self,
            )

    def read_current_calibration(self):
        """Mesma calibracao para o CSV e as curvas ao vivo."""
        calibration = None
        vref = None
        try:
            vref = float(self.calibration['vref'].get().replace(',', '.'))
            if not math.isfinite(vref) or vref <= 0:
                vref = None
            zero = float(self.calibration['zero'].get().replace(',', '.'))
            sensitivity = float(self.calibration['sensitivity'].get().replace(',', '.'))
            current_amperes(0, vref if vref is not None else 0, zero, sensitivity)
            calibration = (vref, zero, sensitivity)
        except ValueError:
            pass  # ADC continua sendo gravado mesmo sem conversao para amperes.

        return calibration, vref

    def toggle_recording(self):
        if self.constants_capture_active():
            self.recording_status.set('O ensaio Ke/Kt já grava um CSV; aguarde ou cancele o ensaio.')
            return
        if self.recorder is not None:
            self.stop_recording()
            return
        if (not self.connection or self.latest_measurement is None
                or time.monotonic() - self.last_telemetry_at >= TELEMETRY_TIMEOUT_SECONDS):
            self.recording_status.set('Conecte e aguarde a telemetria antes de gravar.')
            return

        path = filedialog.asksaveasfilename(
            parent=self, title='Salvar dados dos sensores',
            defaultextension='.csv', filetypes=[('Arquivo CSV', '*.csv')],
            initialfile=time.strftime('motor_%Y%m%d_%H%M%S.csv'),
        )
        if not path:
            return

        calibration, vref = self.read_current_calibration()

        try:
            self.recorder = CsvRecorder(path, calibration, vref)
        except OSError as error:
            self.recording_status.set(f'Erro ao abrir CSV: {error}')
            return
        for entry in self.calibration_entries:
            entry.configure(state='disabled')
        self.live_samples.clear()  # Primeira linha do grafico e do CSV terao tempo zero.
        self.record_button.configure(text='Parar gravação')
        note = ' · sem calibração em A' if calibration is None else ''
        sample_ms = (self.firmware_info['sample_ms'] if self.firmware_info
                     else self.latest_measurement['dt'])
        self.recording_status.set(f'Gravando: {Path(path).name} · {sample_ms} ms · todas{note}')

    def stop_recording(self, message=None):
        if self.recorder is None:
            return
        recorder = self.recorder
        self.recorder = None
        try:
            recorder.close()
        except OSError as error:
            message = f'Erro ao fechar CSV: {error}'
        for entry in self.calibration_entries:
            entry.configure(state='normal')
        self.record_button.configure(text='Gravar CSV')
        self.recording_status.set(
            message or f'CSV salvo · {recorder.rows_written} linhas gravadas'
        )

    def update_pwm_description(self, *_):
        requested_pwm = self.pwm.get()
        percent = requested_pwm * 100 / 255
        self.pwm_description.set(f'{requested_pwm} / 255  ·  {percent:.0f}%')

    def update_connection_state(self):
        if not self.connection:
            label = 'Desconectado'
        elif time.monotonic() - self.last_telemetry_at >= TELEMETRY_TIMEOUT_SECONDS:
            label = 'Aguardando dados'
        elif self.running:
            label = 'Controle ativo'
        else:
            label = 'Conectado'
        self.connection_state.set(label)

    def refresh_ports(self):
        # As portas USB aparecem primeiro; as portas internas continuam na lista.
        devices = sorted(
            list_ports.comports(),
            key=lambda port: (port.vid is None, port.device),
        )
        ports = [port.device for port in devices]
        self.port['values'] = ports
        if not self.port.get() and ports:
            self.port.set(ports[0])

    def send(self, command):
        """Envia um comando ASCII completo, incluindo a quebra de linha."""
        payload = (command + '\n').encode('ascii')
        if self.connection.write(payload) != len(payload):
            raise OSError('Envio serial incompleto')
        # Registrar o comando enviado de fato, em vez da posicao da barra.
        if command.startswith('PWM,'):
            self.last_sent_pwm = int(command.split(',')[1])
        elif command in ('STOP', 'DISCONNECT'):
            self.last_sent_pwm = 0

    def toggle_connection(self):
        if self.connection:
            self.disconnect()
            return
        try:
            self.connection = serial.Serial(
                self.port.get().strip(),
                baudrate=SERIAL_BAUD,
                timeout=0,  # Ler apenas os bytes ja disponiveis.
                write_timeout=0.1,
                exclusive=True,  # Exclusao cooperativa da porta no Linux.
            )
            self.send('STOP')
            self.send('STATUS')
        except (OSError, serial.SerialException, ValueError) as exc:
            self.disconnect(f'Falha ao conectar: {exc}')
            return
        self.receive_buffer.clear()
        self.discarding_line = False
        self.live_samples.clear()
        self.last_telemetry_at = 0
        self.last_command_at = 0
        self.latest_measurement = None
        self.firmware_info = None
        self.slider.configure(state='disabled')
        self.link_description.set('115200 baud · aguardando configuração')
        self.connect_button.configure(text='Desconectar')
        self.status.set('Aguardando firmware simples. O Nano pode reiniciar ao abrir a porta.')

    def start(self):
        telemetry_is_recent = (
            self.last_telemetry_at > 0
            and time.monotonic() - self.last_telemetry_at < TELEMETRY_TIMEOUT_SECONDS
        )
        if (self.connection and telemetry_is_recent and self.firmware_info
                and not self.firmware_info['current_trip']):
            self.running = True
            self.last_command_at = 0
            self.start_button.configure(state='disabled')

    def stop(self):
        if self.constants_capture_active():
            self.constants_window.abort('Parada solicitada durante a coleta.')
        self.running = False
        self.pwm.set(0)
        if self.connection:
            try:
                self.send('STOP')
            except (OSError, serial.SerialException) as exc:
                self.disconnect(f'Falha serial: {exc}')
        self.status.set('Motor parado; PWM desejado zerado.')

    def disconnect(self, message='Desconectado'):
        if self.constants_capture_active():
            self.constants_window.abort('Desconexão durante a coleta.')
        self.stop_recording()
        self.running = False
        self.pwm.set(0)
        if self.connection:
            try:
                self.send('DISCONNECT')
            except (OSError, serial.SerialException):
                pass
            self.connection.close()
        self.connection = None
        self.firmware_info = None
        self.slider.configure(state='disabled')
        self.link_description.set('115200 baud · 8N1')
        self.control_description.set('PWM desejado (aguardando placa)')
        self.last_telemetry_at = 0
        self.latest_measurement = None
        self.start_button.configure(state='disabled')
        self.connect_button.configure(text='Conectar')
        for var in self.values.values():
            var.set('—')
        self.current_note.set('Preencha a calibração abaixo')
        self.status.set(message)

    def measurements(self, data):
        """Atualiza os indicadores; corrente depende da calibracao preenchida."""
        self.values['angle'].set(f'{data["angle"]:.2f}')
        self.values['rpm'].set(f'{data["rpm"]:.2f}')
        self.values['applied'].set(
            f'{data["pwm"]} / 255  ·  {data["pwm"] * 100 / 255:.0f}%'
        )
        self.values['adc'].set(f'ADC {data["adc"]}')
        try:
            vref = float(self.calibration['vref'].get().replace(',', '.'))
            sensor_voltage = data['adc'] * vref / 1023
            self.values['adc'].set(f'ADC {data["adc"]}  ·  {sensor_voltage:.3f} V')
            zero = float(self.calibration['zero'].get().replace(',', '.'))
            sensitivity = float(self.calibration['sensitivity'].get().replace(',', '.'))
            amps = current_amperes(data['adc'], vref, zero, sensitivity)
            self.values['current'].set(f'{amps:.3f}')
            self.current_note.set('Calculada com a calibração informada')
        except ValueError:
            self.values['current'].set('—')
            self.current_note.set('Preencha zero e sensibilidade válidos')

    def receive_telemetry(self):
        """Acumula fragmentos USB ate receber uma quebra de linha."""
        received_bytes = self.connection.read(MAX_SERIAL_READ_BYTES)
        for received_byte in received_bytes:
            if received_byte == ord('\n'):
                self.process_telemetry_line()
                self.receive_buffer.clear()
                self.discarding_line = False
                continue

            if self.discarding_line:
                continue

            self.receive_buffer.append(received_byte)
            if len(self.receive_buffer) > MAX_TELEMETRY_LINE_BYTES:
                self.receive_buffer.clear()
                self.discarding_line = True

    def apply_firmware_status(self, info):
        """Sincroniza a barra e mostra cortes do firmware sem esconder a causa."""
        self.firmware_info = info
        mode = 'Pesquisa' if info['research'] else 'Manual'
        self.link_description.set(f'115200 baud · {mode} · PWM 0–{info["pwm_max"]}')
        self.control_description.set(f'PWM desejado (0 a {info["pwm_max"]})')
        previous_reference = self.pwm.get()
        self.slider.configure(to=info['pwm_max'], tickinterval=max(1, info['pwm_max']//5))
        if previous_reference > info['pwm_max']:
            self.stop()  # Nao transformar uma referencia antiga em movimento inesperado.
        if info['current_trip']:
            self.start_button.configure(state='disabled')
            if self.running:
                self.stop()
            self.pwm.set(0)
            self.slider.configure(state='disabled')
        else:
            self.slider.configure(state='normal')

    def process_telemetry_line(self):
        """Uma linha invalida e ignorada; a proxima pode ser lida normalmente."""
        if self.discarding_line:
            return

        if self.receive_buffer.startswith(b'STATUS,'):
            try:
                info = decode_firmware_status(bytes(self.receive_buffer))
            except (ValueError, UnicodeError):
                return
            self.apply_firmware_status(info)
            return

        try:
            measurement = decode_line(bytes(self.receive_buffer))
        except (ValueError, UnicodeError):
            return

        self.latest_measurement = measurement
        self.last_telemetry_at = time.monotonic()
        if self.recorder is not None:
            try:
                self.recorder.record(measurement, self.last_sent_pwm)
            except (OSError, ValueError) as error:
                self.stop_recording(f'Gravação interrompida: {error}')
        if self.recorder is not None:
            calibration = self.recorder.calibration
        else:
            calibration, _ = self.read_current_calibration()
        amps = current_amperes(measurement['adc'], *calibration) if calibration else math.nan
        self.live_samples.append(measurement, self.last_sent_pwm, amps)
        if self.constants_capture_active():
            self.constants_window.on_measurement(measurement, self.last_sent_pwm)

    def update_motor_command(self, now, telemetry_is_recent):
        """Repete PWM em movimento ou PING para manter o LED de conexao aceso."""
        if self.running and not telemetry_is_recent:
            self.stop()
            self.status.set(
                'Telemetria perdida. Motor parado; pressione Iniciar para retomar.'
            )

        elapsed_since_send = now - self.last_command_at
        if telemetry_is_recent and elapsed_since_send >= COMMAND_INTERVAL_SECONDS:
            if self.running:
                self.send(f'PWM,{self.pwm.get()}')
            else:
                self.send('PING')
            self.last_command_at = now

    def poll(self):
        """Executa um ciclo curto e agenda o proximo, sem bloquear a interface."""
        try:
            if self.connection:
                self.receive_telemetry()

                now = time.monotonic()
                telemetry_is_recent = (
                    self.last_telemetry_at > 0
                    and now - self.last_telemetry_at < TELEMETRY_TIMEOUT_SECONDS
                )
                if not telemetry_is_recent and self.recorder is not None:
                    self.stop_recording('CSV encerrado: telemetria interrompida.')
                self.update_motor_command(now, telemetry_is_recent)

                can_start = (telemetry_is_recent and self.firmware_info is not None
                             and not self.firmware_info['current_trip'] and not self.running)
                self.start_button.configure(
                    state='normal' if can_start else 'disabled'
                )
                if self.latest_measurement:
                    self.measurements(self.latest_measurement)

                if telemetry_is_recent:
                    if self.firmware_info and self.firmware_info['current_trip']:
                        self.status.set('Corte por corrente do firmware. Desconecte e reconecte para reiniciar a placa.')
                    elif self.firmware_info is None:
                        self.status.set('Telemetria recebida; aguardando limites do firmware atualizado.')
                    elif self.running:
                        self.status.set('PWM manual ativo')
                    else:
                        self.status.set(
                            'Conectado. Ajuste o PWM e pressione Iniciar.'
                        )
        except (OSError, serial.SerialException) as error:
            self.disconnect(f'Conexão perdida: {error}')
        finally:
            self.update_connection_state()
            # Mesmo sem conexao, o Tkinter precisa continuar atendendo a tela.
            self.poll_id = self.after(POLL_INTERVAL_MS, self.poll)

    def close(self):
        self.after_cancel(self.poll_id)
        self.disconnect()
        if self.live_plot is not None and self.live_plot.winfo_exists():
            self.live_plot.close()
        self.destroy()


if __name__ == '__main__':
    Dashboard().mainloop()
```

### 19.26. `dashboard/plot_csv.py`

Gráficos completos, recorte e exportação do transitório.

```python
"""Plota o ensaio do motor: PWM, rotacao e corrente em funcao do tempo.

Exemplos, a partir da raiz do projeto:
    python dashboard/plot_csv.py dados/ensaio.csv
    python dashboard/plot_csv.py dados/ensaio.csv --salvar dados/ensaio.png
    python dashboard/plot_csv.py dados/ensaio.csv --salvar dados/ensaio.png --sem-janela

Sem caminho, abre uma janela para selecionar o CSV. Nao acessa a serial.
"""
import argparse
import csv
from collections import Counter
import math
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class ExperimentData:
    time_s: list = field(default_factory=list)
    sent_pwm: list = field(default_factory=list)
    applied_pwm: list = field(default_factory=list)
    speed_rpm: list = field(default_factory=list)
    current_a: list = field(default_factory=list)


REQUIRED_COLUMNS = (
    'tempo_s', 'pwm_enviado', 'pwm_aplicado', 'velocidade_rpm', 'corrente_a',
)


def read_number(row, column, line_number):
    try:
        value = float(row[column])
    except (ValueError, TypeError):
        raise ValueError(f'Linha {line_number}: valor invalido em {column}.') from None
    if not math.isfinite(value):
        raise ValueError(f'Linha {line_number}: valor nao finito em {column}.')
    return value


def read_csv(path):
    """Le o formato gravado pelo app. Corrente vazia significa dado ausente."""
    data = ExperimentData()
    with Path(path).open(newline='', encoding='utf-8-sig') as file:
        reader = csv.DictReader(file)
        missing = set(REQUIRED_COLUMNS) - set(reader.fieldnames or ())
        if missing:
            raise ValueError('Colunas ausentes: ' + ', '.join(sorted(missing)))

        for row in reader:
            line_number = reader.line_num
            time_s = read_number(row, 'tempo_s', line_number)
            sent_pwm = read_number(row, 'pwm_enviado', line_number)
            applied_pwm = read_number(row, 'pwm_aplicado', line_number)
            speed_rpm = read_number(row, 'velocidade_rpm', line_number)
            current_text = row.get('corrente_a')
            if current_text is None:
                raise ValueError(f'Linha {line_number}: linha incompleta.')
            current_a = (
                read_number(row, 'corrente_a', line_number)
                if current_text.strip() else math.nan
            )
            if time_s < 0 or (data.time_s and time_s <= data.time_s[-1]):
                raise ValueError(f'Linha {line_number}: tempo deve ser crescente e nao negativo.')
            if not 0 <= sent_pwm <= 255 or not 0 <= applied_pwm <= 255:
                raise ValueError(f'Linha {line_number}: PWM fora de 0 a 255.')

            data.time_s.append(time_s)
            data.sent_pwm.append(sent_pwm)
            data.applied_pwm.append(applied_pwm)
            data.speed_rpm.append(speed_rpm)
            data.current_a.append(current_a)

    if not data.time_s:
        raise ValueError('O CSV nao contem amostras.')
    return data


def observed_sample_interval(time_s):
    """Intervalo mais frequente; empates usam o menor, sem confundir lacuna com taxa."""
    intervals = [round(b-a, 6) for a,b in zip(time_s, time_s[1:]) if b > a]
    if not intervals:
        return None
    counts = Counter(intervals)
    return min(counts, key=lambda interval: (-counts[interval], interval))


def break_at_missing_samples(time_s, values):
    """Interrompe a curva nas lacunas, adaptando-se a 10, 50 ou 100 ms."""
    interval = observed_sample_interval(time_s)
    plot_time = []
    plot_values = []
    for index, (timestamp, value) in enumerate(zip(time_s, values)):
        if index > 0 and interval and timestamp-time_s[index-1] > 1.5*interval + 1e-9:
            plot_time.append(time_s[index-1]+interval)
            plot_values.append(math.nan)
        plot_time.append(timestamp)
        plot_values.append(value)
    return plot_time, plot_values


def subset_data(data, indices, time_origin=0):
    return ExperimentData(
        [data.time_s[i]-time_origin for i in indices],
        [data.sent_pwm[i] for i in indices],
        [data.applied_pwm[i] for i in indices],
        [data.speed_rpm[i] for i in indices],
        [data.current_a[i] for i in indices],
    )


def crop_data(data, start, end):
    if not math.isfinite(start) or not math.isfinite(end) or start >= end:
        raise ValueError('Inicio/fim devem ser finitos e inicio deve ser menor que fim.')
    indices = [i for i,t in enumerate(data.time_s) if start <= t <= end]
    if not indices:
        raise ValueError('Nao ha amostras no intervalo solicitado.')
    return subset_data(data, indices)


def zoom_step(data, number=1, before=.2, after=.8):
    if number < 1 or not all(math.isfinite(v) and v > 0 for v in (before, after)):
        raise ValueError('Numero do degrau e janelas devem ser positivos.')
    changes = [i for i in range(1,len(data.time_s))
               if data.applied_pwm[i] != data.applied_pwm[i-1]]
    if number > len(changes):
        raise ValueError(f'O CSV possui {len(changes)} mudancas de PWM aplicado.')
    step_time = data.time_s[changes[number-1]]
    indices = [i for i,t in enumerate(data.time_s)
               if step_time-before-1e-9 <= t <= step_time+after+1e-9]
    return subset_data(data, indices, step_time), step_time


def create_figure(data, title, relative_step=False):
    """RPM e PWM sobrepostos, cada um com sua escala; corrente abaixo."""
    import matplotlib.pyplot as plt

    figure, (rpm_axis, current_axis) = plt.subplots(
        2, 1, sharex=True, figsize=(10, 7), constrained_layout=True)
    pwm_axis = rpm_axis.twinx()
    figure.suptitle(title, fontsize=13)

    time_s, sent_pwm = break_at_missing_samples(data.time_s, data.sent_pwm)
    _, applied_pwm = break_at_missing_samples(data.time_s, data.applied_pwm)
    sent_line, = pwm_axis.step(time_s, sent_pwm, where='post', label='PWM enviado',
                               color='#1f77b4', linewidth=1.5)
    applied_line, = pwm_axis.step(time_s, applied_pwm, where='post', label='PWM aplicado',
                                  color='#d97706', linestyle='--', linewidth=1.2)
    pwm_axis.set_ylabel('PWM (0–255)', color='#1f77b4')
    pwm_axis.tick_params(axis='y', colors='#1f77b4')
    pwm_axis.set_ylim(-8, 263)
    pwm_axis.spines['top'].set_visible(False)

    _, speed_rpm = break_at_missing_samples(data.time_s, data.speed_rpm)
    speed_line, = rpm_axis.plot(time_s, speed_rpm, label='Rotação', color='#26734d',
                                linewidth=1.3, marker='.', markersize=3)
    rpm_axis.set_title('Rotação e comando aplicado', loc='left', fontsize=10)
    rpm_axis.set_ylabel('Rotação (RPM)', color='#26734d')
    rpm_axis.tick_params(axis='y', colors='#26734d')
    rpm_axis.legend(handles=[sent_line, applied_line, speed_line], loc='upper left',
                    frameon=True, facecolor='white', edgecolor='none', framealpha=.95, fontsize=9, ncol=3)

    _, current_a = break_at_missing_samples(data.time_s, data.current_a)
    current_axis.plot(time_s, current_a, color='#b63636', linewidth=1.3, marker='.', markersize=3)
    current_axis.set_title('Resposta de corrente', loc='left', fontsize=10)
    current_axis.set_ylabel('Corrente (A)')
    current_axis.set_xlabel('Tempo em relação ao degrau (s)' if relative_step else 'Tempo (s)')
    if all(math.isnan(value) for value in data.current_a):
        current_axis.text(.5, .5, 'Sem corrente em ampères no CSV.\nCalibre o sensor antes de gravar.',
                          transform=current_axis.transAxes, ha='center', va='center', fontsize=10)

    for axis in (rpm_axis, current_axis):
        if relative_step:
            axis.axvline(0, color='#555555', linestyle=':', linewidth=.9)
        axis.grid(True, color='#dddddd', linewidth=.6)
        axis.set_axisbelow(True)
        axis.spines['top'].set_visible(False)
        axis.spines['right'].set_visible(False)
        axis.margins(x=.01)
    if len(data.time_s) == 1:
        current_axis.set_xlim(data.time_s[0] - .05, data.time_s[0] + .05)
    return figure


def select_csv():
    import tkinter as tk
    from tkinter import filedialog

    root = tk.Tk()
    root.withdraw()
    try:
        return filedialog.askopenfilename(
            parent=root, title='Selecionar ensaio do motor',
            filetypes=[('Arquivo CSV', '*.csv')],
        )
    finally:
        root.destroy()


def main():
    parser = argparse.ArgumentParser(description='Graficos de PWM, RPM e corrente, com zoom do transitorio.')
    parser.add_argument('arquivo', nargs='?', type=Path, help='CSV gerado pelo painel')
    parser.add_argument('--salvar', type=Path, help='Exportar figura para PNG, PDF ou SVG')
    parser.add_argument('--sem-janela', action='store_true', help='Somente exportar a figura')
    parser.add_argument('--degrau', type=int, help='Mostrar apenas a N-esima mudanca de PWM, contando a partir de 1')
    parser.add_argument('--antes', type=float, default=.2, help='Segundos antes do degrau (padrao: 0.2)')
    parser.add_argument('--depois', type=float, default=.8, help='Segundos apos o degrau (padrao: 0.8)')
    parser.add_argument('--inicio', type=float, help='Recortar o grafico a partir deste tempo absoluto em segundos')
    parser.add_argument('--fim', type=float, help='Recortar o grafico ate este tempo absoluto em segundos')
    arguments = parser.parse_args()
    if arguments.sem_janela and (arguments.salvar is None or arguments.arquivo is None):
        parser.error('--sem-janela exige o caminho do CSV e --salvar.')
    if arguments.degrau is not None and (arguments.inicio is not None or arguments.fim is not None):
        parser.error('Use --degrau ou --inicio/--fim, separadamente.')
    path = arguments.arquivo
    if path is None:
        selected = select_csv()
        if not selected:
            return
        path = Path(selected)
    if arguments.salvar and arguments.salvar.resolve() == path.resolve():
        parser.error('O destino da figura deve ser diferente do CSV de origem.')

    figures = []
    try:
        data = read_csv(path)
        if arguments.sem_janela:
            import matplotlib
            matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        title = f'Ensaio do motor DC — {path.name}'
        if arguments.degrau is not None:
            zoom, step_time = zoom_step(data, arguments.degrau, arguments.antes, arguments.depois)
            title += f'\nDegrau {arguments.degrau}, observado em t={step_time:.3f} s'
            figures.append((create_figure(zoom, title, relative_step=True), arguments.salvar))
        else:
            cropped = arguments.inicio is not None or arguments.fim is not None
            shown = crop_data(data,
                              data.time_s[0] if arguments.inicio is None else arguments.inicio,
                              data.time_s[-1] if arguments.fim is None else arguments.fim) if cropped else data
            figures.append((create_figure(shown, title), arguments.salvar))
            if not cropped and any(a != b for a,b in zip(data.applied_pwm, data.applied_pwm[1:])):
                zoom, step_time = zoom_step(data, 1, arguments.antes, arguments.depois)
                destination = None
                if arguments.salvar:
                    destination = arguments.salvar.with_name(
                        arguments.salvar.stem+'_transitorio'+arguments.salvar.suffix)
                figures.append((create_figure(zoom,
                    f'Transitório do primeiro degrau — {path.name}\nt={step_time:.3f} s no CSV',
                    relative_step=True), destination))
        for figure, destination in figures:
            if destination:
                figure.savefig(destination, dpi=200)
                print(f'Figura salva em: {destination.resolve()}')
        print(f'{len(data.time_s)} amostras · tempo: {data.time_s[0]:.3f} a {data.time_s[-1]:.3f} s')
        interval = observed_sample_interval(data.time_s)
        if interval:
            print(f'Intervalo observado: {interval*1000:g} ms ({1/interval:g} Hz).')
        if any(math.isnan(value) for value in data.current_a):
            print('Aviso: faltam valores de corrente em A; o grafico preserva essas lacunas.')
        if not arguments.sem_janela:
            plt.show()
    except (OSError, ValueError, ImportError) as error:
        parser.exit(1, f'Erro: {error}\n')
    finally:
        if figures:
            for figure, _ in figures:
                plt.close(figure)


if __name__ == '__main__':
    main()
```

### 19.27. `tests/test_control.c`

Teste de comandos, timeout e quadratura sem acessar a placa.

```c
#include <assert.h>
#include "control.h"
#include "command.h"
#include "config.h"
#include "encoder_decode.h"
int main(void)
{
    control_t s = {0};
    uint8_t pwm;
    assert(command_parse("PWM,255", &pwm) && pwm == 255);
    assert(command_parse("STOP", &pwm) && pwm == 0);
    const char *bad[] = {"PWM,256", "PWM,-1", "PWM,", "PWM,20x", "PWM,65536", "SET 1 100"};
    for (unsigned i = 0; i < sizeof(bad)/sizeof(*bad); ++i) assert(!command_parse(bad[i], &pwm));
    control_set(&s, 255);
    assert(s.pwm == 255); /* Sem rampa. */
    for (unsigned i = 0; i < LINK_TIMEOUT_MS - 1; ++i) control_tick(&s);
    assert(s.pwm == 255);
    control_set(&s, 80); /* Renova o prazo. */
    for (unsigned i = 0; i < LINK_TIMEOUT_MS; ++i) control_tick(&s);
    assert(s.pwm == 0);
    control_set(&s, 255); control_set(&s, 0); assert(s.pwm == 0);
    assert(encoder_step(0, 3) == 0);
    assert(encoder_step(0, 2) + encoder_step(2, 3) + encoder_step(3, 1) + encoder_step(1, 0) == 4);
    assert(encoder_signed_step(0, 2) + encoder_signed_step(2, 3) + encoder_signed_step(3, 1) + encoder_signed_step(1, 0) == 4 * ENCODER_SIGN);
    return 0;
}
```

### 19.28. `dashboard/motor_constants.py`

Ensaio em regime, tensao manual, CSV e resumo JSON com Ke/Kt preliminares.

```python
"""Ensaio em regime: CSV bruto e estimativa de Ke/Kt com tensao manual."""
import hashlib
import json
import math
from pathlib import Path
from statistics import mean, pstdev
import time
import tkinter as tk
from tkinter import ttk, filedialog

from csv_recorder import CsvRecorder
from protocol import current_amperes


def positive_number(text):
    value = float(str(text).replace(',', '.'))
    if not math.isfinite(value) or value <= 0:
        raise ValueError('Use numeros positivos e finitos.')
    return value


class RegimeCapture:
    """Mantem dados medidos separados dos parametros informados pelo operador."""
    def __init__(self, path, resistance, voltage, ratio, duration, calibration, pwm):
        self.resistance = positive_number(resistance)
        self.voltage = positive_number(voltage)
        self.ratio = positive_number(ratio)
        self.duration = positive_number(duration)
        if calibration is None:
            raise ValueError('Calibre o sensor de corrente antes do ensaio.')
        current_amperes(0, *calibration)
        self.path = Path(path)
        self.pwm = pwm
        self.samples = []
        self.voltage_readings = []
        self.closed = False
        self.recorder = CsvRecorder(self.path, calibration, calibration[0])

    def add(self, measurement, sent_pwm):
        if measurement['pwm'] != self.pwm or sent_pwm != self.pwm:
            raise ValueError('PWM mudou durante a coleta; repita com patamar constante.')
        if self.recorder.record(measurement, sent_pwm):
            amps = current_amperes(measurement['adc'], *self.recorder.calibration)
            self.samples.append((self.recorder.elapsed_ms/1000, amps, measurement['rpm']))
        return bool(self.samples) and self.samples[-1][0] >= self.duration

    def register_voltage(self, voltage):
        if not self.samples or self.closed:
            raise ValueError('Registre a leitura durante uma coleta ativa.')
        self.voltage = positive_number(voltage)
        self.voltage_readings.append({'tempo_s': self.samples[-1][0], 'va_v': self.voltage})

    def finish(self, interruption=None):
        if self.closed:
            raise ValueError('Coleta ja encerrada.')
        self.closed = True
        self.recorder.close()
        result = {
            'status': 'interrompido' if interruption else 'concluido',
            'motivo': interruption,
            'csv': self.path.name,
            'sha256': hashlib.sha256(self.path.read_bytes()).hexdigest(),
            'pwm': self.pwm, 'amostras': len(self.samples),
            'ra_ohm_informado': self.resistance, 'reducao_informada': self.ratio,
            'calibracao': dict(zip(('vref_v', 'zero_v', 'sensibilidade_v_por_a'), self.recorder.calibration)),
            'va_v_manual': self.voltage,
            'leituras_multimetro_durante_coleta': self.voltage_readings,
            'hipoteses': ['Va manual considerado constante no intervalo.',
                         'Ra informado pelo operador, sem verificacao automatica.',
                         'Modelo ideal de ima permanente; queda de escovas nao separada.',
                         'Encoder no eixo de saida; Kt estimado por igualdade SI com Ke.'],
        }
        if self.samples:
            times, currents, speeds = zip(*self.samples)
            result.update(duracao_real_s=times[-1], corrente_media_a=mean(currents),
                          corrente_desvio_a=pstdev(currents), rpm_saida_media=mean(speeds),
                          rpm_saida_desvio=pstdev(speeds))
            gaps = [b-a for a,b in zip(times, times[1:])]
            result['maior_intervalo_s'] = max(gaps, default=0)
        if not interruption:
            try:
                if len(self.samples) < 2 or self.samples[-1][0] < self.duration:
                    raise ValueError('Coleta incompleta.')
                rpm = result['rpm_saida_media']
                amps = result['corrente_media_a']
                if rpm <= 0 or amps <= 0:
                    raise ValueError('Verifique sentido do encoder e polaridade/calibracao de corrente.')
                omega = self.ratio * rpm * 2*math.pi/60
                emf = self.voltage - self.resistance*amps
                if emf <= 0:
                    raise ValueError('Va-Ra*I deve ser positivo; confira os parametros e a calibracao.')
                ke = emf/omega
                result.update(omega_motor_rad_s=omega, fem_estimada_v=emf,
                              ke_v_s_por_rad=ke, kt_estimado_nm_por_a=ke)
                quarter = max(1, len(speeds)//4)
                result['variacao_rpm_entre_quartos'] = mean(speeds[-quarter:])-mean(speeds[:quarter])
                result['aviso'] = ('Estimativa preliminar. Confira estabilidade, Ra e calibracao; '
                                   'a tensao e manual e nao uma amostra sincronizada do Arduino.')
                if not self.voltage_readings:
                    result['aviso'] += ' A tensao nao foi confirmada durante esta coleta.'
            except ValueError as error:
                result['status'] = 'sem_estimativa'
                result['motivo'] = str(error)
        metadata = self.path.with_suffix('.json')
        with metadata.open('w', encoding='utf-8') as file:
            json.dump(result, file, ensure_ascii=False, indent=2, allow_nan=False)
            file.write('\n')
        return result


class MotorConstantsWindow(tk.Toplevel):
    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.capture = None
        self.title('Motor DC — estimar Ke e Kt')
        self.geometry('640x500')
        self.minsize(600, 490)
        self.fields = {}
        self.fixed_entries = []
        page = ttk.Frame(self, padding=16)
        page.pack(fill='both', expand=True)
        ttk.Label(page, text='1. Calibre a corrente no painel. Inicie o motor e aguarde estabilizar.\n'
                  '2. Capture 20 s e registre a tensão do multímetro durante a coleta.',
                  wraplength=600).pack(anchor='w', pady=(0, 12))
        for key, label, default in (
            ('ra', 'Ra informado (Ω)', '1.35'), ('va', 'Tensão nos terminais do motor (V)', '10.3'),
            ('ratio', 'Redução motor/saída', '6'), ('duration', 'Duração da coleta (s)', '20'),
        ):
            row = ttk.Frame(page)
            row.pack(fill='x', pady=4)
            ttk.Label(row, text=label).pack(side='left')
            value = tk.StringVar(value=default)
            entry = ttk.Entry(row, textvariable=value, width=12)
            entry.pack(side='right')
            self.fields[key] = value
            if key != 'va':
                self.fixed_entries.append(entry)
        actions = ttk.Frame(page)
        actions.pack(fill='x', pady=12)
        self.start_button = ttk.Button(actions, text='Iniciar coleta', command=self.start_capture)
        self.start_button.pack(side='left')
        self.voltage_button = ttk.Button(actions, text='Registrar Va agora', command=self.register_voltage, state='disabled')
        self.voltage_button.pack(side='left', padx=8)
        ttk.Button(actions, text='Cancelar / PARAR', command=app.stop).pack(side='left')
        self.message = tk.StringVar(value='O ensaio usa o PWM já aplicado. Ao completar a coleta, o motor será parado.')
        ttk.Label(page, textvariable=self.message, wraplength=590, justify='left').pack(anchor='w', pady=8)
        ttk.Label(page, text='Va vem do multímetro; o Arduino mede somente corrente e encoder.\n'
                  'Kt é uma estimativa ideal em SI. Este ensaio não mede Ra nem La.',
                  wraplength=590).pack(anchor='w', side='bottom', pady=8)
        self.protocol('WM_DELETE_WINDOW', self.close)

    def start_capture(self):
        if self.capture:
            return
        try:
            app = self.app
            if (not app.connection or not app.running or app.latest_measurement is None
                    or time.monotonic()-app.last_telemetry_at >= 1):
                raise ValueError('Conecte, inicie o motor no painel e aguarde estabilizar.')
            if app.recorder is not None:
                raise ValueError('Finalize o CSV comum antes deste ensaio, que grava seu próprio CSV.')
            pwm = app.latest_measurement['pwm']
            if pwm <= 0 or pwm != app.last_sent_pwm or pwm != app.pwm.get():
                raise ValueError('Aguarde o PWM aplicado coincidir com o escolhido.')
            values = [positive_number(self.fields[key].get()) for key in ('ra', 'va', 'ratio', 'duration')]
            calibration, _ = app.read_current_calibration()
            if calibration is None:
                raise ValueError('Preencha a calibração da corrente no painel.')
            path = filedialog.asksaveasfilename(parent=self, title='Salvar ensaio Ke/Kt',
                defaultextension='.csv', filetypes=[('CSV', '*.csv')],
                initialfile=time.strftime('constantes_%Y%m%d_%H%M%S.csv'))
            if not path:
                return
            # O resumo usa o mesmo nome com extensao .json; nao substituir arquivo existente.
            if Path(path).exists() or Path(path).with_suffix('.json').exists():
                raise ValueError('Escolha um nome novo para CSV e JSON.')
            self.capture = RegimeCapture(path, *values, calibration, pwm)
            for entry in app.calibration_entries + self.fixed_entries:
                entry.configure(state='disabled')
            self.start_button.configure(state='disabled')
            self.voltage_button.configure(state='normal')
            self.message.set('Coletando. Leia o multímetro, preencha Va e clique em Registrar Va agora.')
        except (ValueError, OSError) as error:
            self.message.set(str(error))

    def register_voltage(self):
        if not self.capture:
            return
        try:
            self.capture.register_voltage(self.fields['va'].get())
            self.message.set('Tensão manual registrada durante a coleta; aguarde o término.')
        except ValueError as error:
            self.message.set(str(error))

    def on_measurement(self, measurement, sent_pwm):
        if not self.capture:
            return
        try:
            complete = self.capture.add(measurement, sent_pwm)
            if complete:
                self.finish_capture()
                self.app.stop()
        except (OSError, ValueError) as error:
            self.abort(str(error))
            self.app.stop()

    def finish_capture(self, interruption=None):
        capture = self.capture
        if capture is None:
            return
        self.capture = None
        for entry in self.app.calibration_entries + self.fixed_entries:
            entry.configure(state='normal')
        self.start_button.configure(state='normal')
        self.voltage_button.configure(state='disabled')
        try:
            result = capture.finish(interruption)
            if result['status'] == 'concluido':
                self.message.set(f"Concluído: {result['amostras']} amostras em {result['duracao_real_s']:.2f} s.\n"
                    f"I = {result['corrente_media_a']:.3f} A; saída = {result['rpm_saida_media']:.2f} RPM\n"
                    f"Ke = {result['ke_v_s_por_rad']:.6f} V·s/rad\n"
                    f"Kt estimado = {result['kt_estimado_nm_por_a']:.6f} N·m/A\n"
                    f"{result['aviso']}\nCSV e resumo JSON: {capture.path.name}")
            else:
                self.message.set(f"Sem resultado válido: {result['motivo']}\nDados parciais: {capture.path}")
        except (OSError, ValueError) as error:
            self.message.set(f'Erro ao finalizar: {error}. Confira o CSV em {capture.path}.')

    def abort(self, reason):
        self.finish_capture(reason)

    def close(self):
        if self.capture:
            self.app.stop()
        self.destroy()
```

## 20. Verificacoes deste documento

A consolidação foi feita conferindo o guia com os arquivos ativos, e os blocos
completos foram extraídos desses próprios arquivos para evitar versões de código
incompatíveis entre si. O guia não pede retornar a 50 ms nem descartar nove em
cada dez amostras no CSV.

Nesta revisão, foram executadas as seguintes verificações:

- Na consolidação inicial, extração dos 27 arquivos do apêndice para uma pasta temporária vazia e
  comparação de cada bloco com o arquivo ativo correspondente: todos iguais.
- Compilação de sintaxe dos módulos Python essenciais extraídos do guia.
- Execução dos exemplos autocontidos de parser/conversões e CSV: passaram.
  O exemplo CSV preservou 100 amostras sintéticas entre 0,000 e 0,990 s.
- Compilação com GCC e execução do teste C extraído do guia: passou.
- Compilação do firmware reconstruído do Markdown pelo PlatformIO, ambiente
  `nano_novo`, para ATmega328P: passou, com 4092 bytes de Flash e 298 bytes de
  SRAM estática declarada. Esse número de SRAM não inclui o uso de pilha em execução.

Na atualização do ensaio Ke/Kt, os 28 blocos completos foram novamente
comparados aos arquivos atuais, e a sintaxe dos seis módulos Python foi
conferida. A compilação de referência não fez upload. Posteriormente foi executado o
ensaio real de 20 s pelo painel, documentado no relatório acima; os 36 testes
Python passaram antes desse acionamento. Uma validação de
software não substitui repetir na sua montagem os passos de encoder,
calibração e acionamento da seção 16.
Os ensaios e prints de etapas anteriores estão em
[AMOSTRAGEM_E_TRANSITORIO.md](docs/AMOSTRAGEM_E_TRANSITORIO.md) e no
[relatório de pesquisa](docs/pesquisa/ensaios_ativos_20261114/RELATORIO_ENSAIOS_MOTOR.md).

O ensaio novo criou CSV/JSON próprios. Os arquivos históricos não foram
alterados e não houve regravação do Nano para esta funcionalidade.


## 21. Ensaios adicionais e analise

O [relatorio das medicoes reais](docs/modelagem/bancada_20261114/RELATORIO_MEDICOES.md)
registra tres coletas com a bancada atual: patamares, ajuste e validacao, com
15037 amostras reais a 100 Hz. O firmware e os arquivos essenciais anteriores
permaneceram com o mesmo funcionamento. Os scripts abaixo sao ferramentas
adicionais de pesquisa; instale `dashboard/requirements-research.txt` para usar
NumPy/SciPy, alem das dependencias do painel.

Para escrever por conta propria:

1. Em `bench_measure.py`, derive `BenchRun` de `Dashboard` para usar os mesmos
   metodos de recepcao serial, PWM, parada e timeout do painel.
2. Defina perfis explicitos, todos iniciando e terminando em zero, com patamares
   de aproximadamente 5 s. Confira STATUS antes de movimentar o motor.
3. Obtenha o zero ADC com eixo parado e fixe a calibracao por arquivo. Use o
   gravador ja existente para salvar cada linha MOTOR recebida.
4. Avance de etapa pelo tempo real do Arduino, mantendo o ciclo Tkinter livre.
   Uma parada ou mudanca manual deve cancelar, em vez de ser desfeita pela
   proxima etapa automatica. Termine enviando STOP e fechando o arquivo.
5. Guarde metadados, eventos, hashes e o perfil executado. Uma sequencia
   interrompida deve ficar identificada como tal, com seus dados parciais.
6. Em `analyze_bench.py`, separe patamares pelo PWM efetivamente informado.
   Descarte o primeiro segundo de cada patamar apenas para calcular as medias;
   mantenha o CSV bruto completo para estudar o transitorio.
7. Ajuste um modelo PWM/RPM em um ensaio e congele seus parametros. Use outro
   ensaio para verificar o erro de previsao. Nao reajuste usando a validacao.
8. Para investigar J/b, declare Kt e as hipoteses de transmissao/carga. Compare
   metodos e janelas; um numero que varia fortemente com o metodo nao deve ser
   apresentado como constante fisica identificada. O caso atual foi registrado
   dessa forma no relatorio, sem ocultar as tentativas que nao foram robustas.

Os comandos de execucao estao no relatorio. O coletor **aciona o motor**;
o analisador somente le CSVs e exporta resultados. O antigo `research_run.py`
continua reservado ao firmware limitado de pesquisa e nao foi alterado para
contornar sua verificacao de modo.

### Codigo completo: `dashboard/bench_measure.py`

```python
"""Patamares de 5 s pela mesma classe Dashboard do painel, firmware normal.

Exemplo: python dashboard/bench_measure.py --perfil patamares --saida dados/ensaio
PARAR, alteracao manual do PWM ou perda de comunicacao interrompem a sequencia.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from statistics import mean, pstdev
import subprocess
import time

from app import Dashboard
from csv_recorder import CsvRecorder

PROFILES = {
    'patamares': [0, 48, 64, 96, 128, 160, 192, 224, 255, 192, 128, 64, 0],
    'ajuste': [0, 96, 128, 160, 112, 144, 96, 160, 0],
    'validacao': [0, 96, 144, 112, 160, 128, 96, 0],
}


class BenchRun(Dashboard):
    def __init__(self, port, profile, output):
        self.automating = False
        self.internal_stop = False
        super().__init__()
        self.title(f'Motor DC — ensaio {profile}; PARAR cancela a sequência')
        self.prefix = Path(output)
        self.prefix.parent.mkdir(parents=True, exist_ok=True)
        self.csv_path = self.prefix.with_suffix('.csv')
        self.json_path = self.prefix.with_suffix('.json')
        if self.csv_path.exists() or self.json_path.exists():
            self.destroy()
            raise ValueError('Escolha um nome novo; nao substituir ensaio existente.')
        self.profile = profile
        self.targets = PROFILES[profile]
        self.phase = 'conexao'
        self.zero_samples = []
        self.failure = None
        self.stage = None
        self.stage_start_ms = None
        self.last_t = None
        self.opened_at = time.monotonic()
        self.metadata = {
            'inicio_utc': datetime.now(timezone.utc).isoformat(),
            'perfil': profile, 'sequencia_pwm': self.targets, 'patamar_nominal_s': 5,
            'fonte_v_informada': 12, 'va_medida_neste_ensaio': None,
            'reducao_informada': 6, 'encoder_posicao': 'saida', 'encoder_cpr': 1440,
            'carga': 'disco PLA; massa/geometria nao medidas',
            'vref_nominal_v': 5, 'sensibilidade_nominal_v_a': .1,
            'calibracao_ganho_verificada': False, 'eventos': [],
            'git_base': subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip(),
            'sha256_fontes': {},
        }
        root = Path(__file__).resolve().parents[1]
        for name in ('dashboard/bench_measure.py', 'dashboard/app.py', 'dashboard/csv_recorder.py',
                     'firmware/include/config.h', 'firmware/src/main.c'):
            self.metadata['sha256_fontes'][name] = hashlib.sha256((root/name).read_bytes()).hexdigest()
        self.port.set(port)
        self.toggle_connection()
        self.automating = True
        self.advance_id = self.after(50, self.advance)

    def stop(self):
        if getattr(self, 'automating', False) and not self.internal_stop:
            self.failure = 'PARAR ou interrupcao do painel durante a sequencia.'
        super().stop()

    def process_telemetry_line(self):
        previous = self.latest_measurement
        super().process_telemetry_line()
        sample = self.latest_measurement
        if sample is None or (previous and previous['t'] == sample['t']):
            return
        if self.phase == 'zero':
            self.zero_samples.append(dict(sample))
        if self.phase == 'sequencia':
            if self.last_t is not None and (sample['t']-self.last_t) & 0xffffffff >= 0x80000000:
                self.failure = 'Relogio da placa reiniciou.'
            self.last_t = sample['t']
            if sample['delta'] != 0:
                self.last_movement_at = time.monotonic()

    def set_stage(self, index):
        self.stage = index
        target = self.targets[index]
        self.stage_start_ms = self.latest_measurement['t']
        self.last_movement_at = time.monotonic()
        if target == 0:
            self.internal_stop = True
            self.stop()
            self.internal_stop = False
        else:
            self.pwm.set(target)
            self.start()
            if not self.running:
                raise RuntimeError('Painel recusou o inicio do acionamento.')
            self.send(f'PWM,{target}')
            self.last_command_at = time.monotonic()
        self.metadata['eventos'].append({
            'etapa': index, 'pwm': target, 'ultimo_t_arduino_ms': self.stage_start_ms,
            'utc': datetime.now(timezone.utc).isoformat(),
        })
        print(f'{self.profile}: etapa {index+1}/{len(self.targets)}, PWM={target}, 5 s', flush=True)

    def advance(self):
        try:
            if self.failure:
                raise RuntimeError(self.failure)
            if not self.connection:
                raise RuntimeError(self.status.get())
            if time.monotonic()-self.opened_at > 12+len(self.targets)*6:
                raise RuntimeError('Prazo total excedido.')
            if self.phase == 'conexao':
                if self.firmware_info and self.latest_measurement:
                    info = self.firmware_info
                    if (info['research'] or info['current_trip'] or info['pwm_max'] != 255
                            or info['sample_ms'] != 10 or info['encoder_sign'] != -1
                            or info['motor_direction'] != 1):
                        raise RuntimeError(f'Firmware diferente do perfil normal validado: {info}')
                    self.metadata['firmware_status'] = info
                    self.phase = 'zero'
                elif time.monotonic()-self.opened_at > 8:
                    raise RuntimeError('STATUS/telemetria ausentes.')
            elif self.phase == 'zero' and len(self.zero_samples) >= 200:
                samples = self.zero_samples[-150:]
                adc = [row['adc'] for row in samples]
                if any(row['pwm'] or abs(row['delta']) > 1 for row in samples):
                    raise RuntimeError('Movimento/acionamento durante calibracao de zero.')
                if not 480 < mean(adc) < 540 or max(adc)-min(adc) > 12:
                    raise RuntimeError('Zero ADC inesperado ou instavel.')
                zero_v = mean(adc)*5/1023
                self.metadata.update(zero_adc=mean(adc), zero_adc_desvio=pstdev(adc),
                                     zero_v=zero_v, amostras_zero=len(adc))
                self.calibration['vref'].set('5')
                self.calibration['zero'].set(str(zero_v))
                self.calibration['sensitivity'].set('.100')
                self.recorder = CsvRecorder(self.csv_path, (5, zero_v, .1), 5)
                for entry in self.calibration_entries:
                    entry.configure(state='disabled')
                self.phase = 'sequencia'
                self.last_movement_at = time.monotonic()
                print(f'Zero ADC={mean(adc):.4f}; iniciando aquisicao 100 Hz.', flush=True)
                self.set_stage(0)
            elif self.phase == 'sequencia':
                target = self.targets[self.stage]
                if self.recorder is None:
                    raise RuntimeError('Arquivo de aquisicao encerrado antes do fim.')
                if self.pwm.get() != target or bool(self.running) != bool(target):
                    raise RuntimeError('Comando manual/estado alterado; sequencia interrompida.')
                if target and time.monotonic()-self.last_movement_at > 2:
                    raise RuntimeError('Ausencia de movimento por 2 s; ensaio interrompido.')
                elapsed = (self.latest_measurement['t']-self.stage_start_ms) & 0xffffffff
                if elapsed >= 5000:
                    if self.stage+1 == len(self.targets):
                        self.finish_run()
                        return
                    self.set_stage(self.stage+1)
            self.advance_id = self.after(25, self.advance)
        except Exception as error:
            self.finish_run(str(error))

    def finish_run(self, error=None):
        if self.phase == 'fim':
            return
        self.phase = 'fim'
        self.failure = error
        self.automating = False
        self.stop()
        self.stop_recording()
        self.metadata['status'] = 'interrompido' if error else 'concluido'
        self.metadata['motivo'] = error
        self.metadata['fim_utc'] = datetime.now(timezone.utc).isoformat()
        if self.csv_path.exists():
            self.metadata['sha256_csv'] = hashlib.sha256(self.csv_path.read_bytes()).hexdigest()
        self.metadata['limites'] = ('Firmware normal mantido. Sem medicao automatica de Va; '
                                   'nenhuma nova constante eletrica atribuida por PWM.')
        self.json_path.write_text(json.dumps(self.metadata, ensure_ascii=False, indent=2)+'\n')
        print(f"Ensaio {self.metadata['status']}: {self.csv_path}; {error or 'STOP enviado.'}", flush=True)
        self.after(500, self.quit)

    def close(self):
        if getattr(self, '_closed', False):
            return
        self._closed = True
        self.after_cancel(self.advance_id)
        if self.phase != 'fim':
            self.finish_run('Janela fechada durante ensaio.')
        super().close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--porta', default='/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0')
    parser.add_argument('--perfil', choices=PROFILES, required=True)
    parser.add_argument('--saida', type=Path, required=True)
    args = parser.parse_args()
    app = BenchRun(args.porta, args.perfil, args.saida)
    try:
        app.mainloop()
    finally:
        app.close()
    if app.failure:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
```

### Codigo completo: `dashboard/analyze_bench.py`

```python
"""Resume ensaios reais e verifica modelos locais sem inventar tensao terminal."""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
from statistics import mean, pstdev

import numpy as np
from scipy.optimize import lsq_linear, least_squares
from scipy.signal import lfilter

from identify_motor import fit_model, metrics, model_prediction
from plot_csv import read_csv


def segments(data):
    boundaries = [0]+[i for i in range(1,len(data.time_s))
                      if data.applied_pwm[i] != data.applied_pwm[i-1]]+[len(data.time_s)]
    return list(zip(boundaries, boundaries[1:]))


def summarize(data):
    result = []
    for start, end in segments(data):
        selected = [i for i in range(start,end) if data.time_s[i] >= data.time_s[start]+1]
        if len(selected) < 10:
            continue
        rpm = [data.speed_rpm[i] for i in selected]
        amps = [data.current_a[i] for i in selected]
        result.append({'pwm': data.applied_pwm[start], 'inicio_s':data.time_s[start],
                       'fim_s':data.time_s[end-1], 'amostras_regime':len(selected),
                       'rpm_saida_media':mean(rpm), 'rpm_saida_desvio':pstdev(rpm),
                       'corrente_media_a':mean(amps), 'corrente_desvio_a':pstdev(amps)})
    return result


def step_times(data):
    result = []
    parts = segments(data)
    for index in range(1,len(parts)):
        start,end = parts[index]
        prev_start,prev_end = parts[index-1]
        before = [data.speed_rpm[i] for i in range(prev_start,prev_end)
                  if data.time_s[i] >= data.time_s[start]-1]
        after = [data.speed_rpm[i] for i in range(start,end)
                 if data.time_s[i] >= data.time_s[end-1]-1]
        if not before or not after:
            continue
        initial, final = mean(before),mean(after)
        change = final-initial
        if abs(change)<10:
            continue
        threshold = initial+.632*change
        crossing = next((i for i in range(start,end)
                         if (data.speed_rpm[i]-threshold)*change >= 0),None)
        result.append({'pwm_inicial':data.applied_pwm[prev_start],
                       'pwm_final':data.applied_pwm[start], 'inicio_degrau_s':data.time_s[start],
                       'rpm_inicial_media':initial, 'rpm_final_media':final,
                       'nivel_63_rpm':threshold,
                       't63_desde_degrau_s':None if crossing is None else data.time_s[crossing]-data.time_s[start],
                       'metodo':'Primeiro cruzamento de amostra bruta; inclui atraso e ruido, sem interpolacao.'})
    return result


def motion_window(data):
    moving = [i for i,u in enumerate(data.applied_pwm) if u>0]
    start = next(i for i in moving if data.time_s[i] >= data.time_s[moving[0]]+1)
    end = moving[-1]+1
    times = np.asarray(data.time_s[start:end])
    pwm = np.asarray(data.applied_pwm[start:end])
    speed = np.asarray(data.speed_rpm[start:end])
    amps = np.asarray(data.current_a[start:end])
    dt = float(np.median(np.diff(times)))
    if np.max(np.abs(np.diff(times)-dt)) > 1e-6:
        raise ValueError('Ajuste exige janela uniforme; nao preencher lacunas.')
    if not np.all(np.isfinite(amps)) or np.any(speed <= 0):
        raise ValueError('Corrente ausente ou giro nao continuo na janela.')
    return times, pwm, speed, amps, dt


def mechanical_fit(speed, amps, dt, kt, ratio, window_s):
    """Regressao integral; coeficientes referidos a saida, transmissao ideal."""
    omega = np.asarray(speed)*2*np.pi/60
    torque = ratio*kt*np.asarray(amps)
    width = max(3, round(window_s/dt))
    rows, targets = [], []
    for i in range(0, len(omega)-width, max(1,width//4)):
        section = slice(i,i+width+1)
        # Trapezios explicitos para compatibilidade com NumPy 1.x e 2.x.
        integral_w = dt*np.sum((omega[section][1:]+omega[section][:-1])/2)
        integral_t = dt*np.sum((torque[section][1:]+torque[section][:-1])/2)
        rows.append([omega[i+width]-omega[i], integral_w, width*dt])
        targets.append(integral_t)
    x, y = np.asarray(rows), np.asarray(targets)
    scale = np.linalg.norm(x,axis=0)
    if np.any(scale == 0):
        raise ValueError('Excitacao insuficiente para regressao mecanica.')
    normalized = x/scale
    unconstrained = np.linalg.lstsq(normalized,y,rcond=None)[0]/scale
    positive = lsq_linear(normalized,y,bounds=(0,np.inf)).x/scale
    residual = y-x@positive
    return {'janela_integracao_s':width*dt, 'j_eq_kg_m2':float(positive[0]),
            'b_eq_nm_s_rad':float(positive[1]), 'torque_constante_nm':float(positive[2]),
            'sem_restricoes':unconstrained.tolist(),
            'condicao_matriz_normalizada':float(np.linalg.cond(normalized)),
            'rmse_integral_nm_s':float(np.sqrt(np.mean(residual**2))), 'janelas':len(y)}


def simulate_mechanical(speed, amps, dt, model, kt, ratio):
    j,b,c = (model[k] for k in ('j_eq_kg_m2','b_eq_nm_s_rad','torque_constante_nm'))
    if j < 1e-8:
        raise ValueError('Inercia no limite numerico: modelo dinamico nao identificado.')
    omega = np.empty(len(speed))
    omega[0] = float(np.mean(speed[:max(1,round(.3/dt))]))*2*np.pi/60
    decay = math.exp(-b*dt/j)
    for k in range(1,len(speed)):
        torque = ratio*kt*(amps[k]+amps[k-1])/2-c
        omega[k] = decay*omega[k-1]+(1-decay)*torque/b if b>1e-12 else omega[k-1]+dt*torque/j
    return omega*60/(2*np.pi)


def predict_viscous(values, inertia, damping, kt, ratio):
    _, _, speed, amps, dt = values
    initial = float(np.mean(speed[:max(1,round(.3/dt))]))*2*np.pi/60
    mean_current = np.r_[amps[0], (amps[1:]+amps[:-1])/2]
    decay = np.exp(-damping*dt/inertia)
    omega, _ = lfilter([1-decay], [1,-decay], ratio*kt*mean_current/damping,
                       zi=[decay*initial])
    return omega*60/(2*np.pi)


def fit_viscous(values, kt, ratio):
    # Hipotese adicional: carga/atrito representados somente por b*omega.
    fitted = least_squares(
        lambda logs: predict_viscous(values,*np.exp(logs),kt,ratio)-values[2],
        np.log([.0005,.0126]), bounds=(np.log([1e-6,1e-5]),np.log([1,1])))
    inertia, damping = np.exp(fitted.x)
    return {'j_eq_kg_m2':float(inertia), 'b_eq_nm_s_rad':float(damping),
            'tau_corrente_para_velocidade_s':float(inertia/damping),
            'hipotese':'Somente atrito viscoso, torque constante zero, Kt preliminar e transmissao ideal.',
            'status':'Aproximacao condicional; divergencia entre metodos impede confirmar parametros fisicos.'}


def plot_comparison(times, pwm, speed, predicted, title, output):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    figure, (response, residual) = plt.subplots(2,1,sharex=True,figsize=(10,7),layout='constrained')
    figure.suptitle(title)
    command = response.twinx()
    measured, = response.plot(times,speed,color='#26734d',lw=.7,label='RPM medida')
    modeled, = response.plot(times,predicted,color='#8b3faf',lw=1.4,label='RPM do modelo')
    applied, = command.step(times,pwm,where='post',color='#d97706',lw=1,label='PWM aplicado')
    response.set_ylabel('RPM da saída')
    command.set_ylabel('PWM (0–255)')
    command.set_ylim(-8,263)
    response.legend(handles=[measured,modeled,applied],loc='upper left',fontsize=9,ncol=3)
    residual.plot(times,speed-predicted,color='#9a3030',lw=.7)
    residual.axhline(0,color='black',lw=.5)
    residual.set_ylabel('Erro de previsão (RPM)')
    residual.set_xlabel('Tempo do CSV (s)')
    for axis in (response,residual):
        axis.grid(True,alpha=.25)
    figure.savefig(output,dpi=180)
    plt.close(figure)


def analyze(folder, output, kt=.046061770647127395, ratio=6):
    output.mkdir(parents=True,exist_ok=True)
    names = ['01_patamares','02_ajuste','03_validacao']
    data = {name:read_csv(folder/(name+'.csv')) for name in names}
    result = {'fontes':{}, 'patamares':summarize(data[names[0]]),
              'degraus':step_times(data[names[0]]),
              'kt_preliminar_usado_nm_a':kt, 'reducao_informada':ratio,
              'tensao_automatica_disponivel':False,
              'hipoteses_mecanicas':'Kt preliminar; transmissao ideal; torque de carga constante nao separado do atrito seco.'}
    for name in names:
        path = folder/(name+'.csv')
        time_s = data[name].time_s
        intervals = np.diff(time_s)
        result['fontes'][name] = {'csv':str(path),'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
            'amostras':len(time_s),'duracao_s':time_s[-1]-time_s[0],
            'intervalo_min_s':float(min(intervals)), 'intervalo_max_s':float(max(intervals))}
    with (output/'patamares.csv').open('w',newline='') as file:
        writer = csv.DictWriter(file, fieldnames=list(result['patamares'][0]))
        writer.writeheader()
        writer.writerows(result['patamares'])
    train = motion_window(data['02_ajuste'])
    validation = motion_window(data['03_validacao'])
    model = fit_model(train[1],train[2],train[4])
    model['dt_s'] = train[4]
    model['faixa_pwm'] = [float(min(train[1])),float(max(train[1]))]
    model['janela_ajuste_s'] = [float(train[0][0]),float(train[0][-1])]
    model['janela_validacao_s'] = [float(validation[0][0]),float(validation[0][-1])]
    result['modelo_pwm_rpm'] = model
    for name,values in (('ajuste',train),('validacao',validation)):
        times,pwm,speed,amps,dt = values
        predicted = model_prediction(pwm,speed,model)
        result['modelo_pwm_rpm'][name] = metrics(speed,predicted)
        plot_comparison(times,pwm,speed,predicted,'Modelo PWM → RPM: '+name,output/(name+'_modelo_pwm.png'))
    candidates = []
    for window_s in (.1,.2,.3):
        fitted = mechanical_fit(train[2],train[3],train[4],kt,ratio,window_s)
        try:
            predicted = simulate_mechanical(validation[2],validation[3],validation[4],fitted,kt,ratio)
            fitted['validacao'] = metrics(validation[2],predicted)
        except ValueError as error:
            fitted['erro_validacao'] = str(error)
        candidates.append(fitted)
    result['tentativas_mecanicas'] = candidates
    # Criterio exploratorio declarado antes de aceitar parametros como uteis.
    accepted = [m for m in candidates if m.get('validacao',{}).get('fit_nrmse_percent',-100) >= 50
                and all(v>0 for v in m['sem_restricoes']) and m['j_eq_kg_m2']>1e-8]
    spread = max(m['j_eq_kg_m2'] for m in candidates)/max(1e-15,min(m['j_eq_kg_m2'] for m in candidates))
    result['razao_maior_menor_j_entre_janelas'] = spread
    result['mecanica_aceita_exploratoriamente'] = len(accepted)==3 and spread <= 1.5
    result['criterio_mecanica'] = ('Todas as tres janelas: ajuste irrestrito positivo, '
        'validacao NRMSE>=50%, J>1e-8 e razao max/min de J<=1.5. Criterio exploratorio, nao certificacao.')
    if result['mecanica_aceita_exploratoriamente']:
        result['mecanica_preliminar'] = candidates[1]
    viscous = fit_viscous(train,kt,ratio)
    for name, values in (('ajuste',train),('validacao',validation)):
        predicted = predict_viscous(values,viscous['j_eq_kg_m2'],viscous['b_eq_nm_s_rad'],kt,ratio)
        viscous[name] = metrics(values[2],predicted)
        if name == 'validacao':
            plot_comparison(values[0],values[1],values[2],predicted,
                            'Aproximação viscosa condicional: validação',output/'viscoso_condicional.png')
    result['aproximacao_viscosa_condicional'] = viscous
    result['nao_identificados'] = ['La','Ra confirmado','Ke multiponto','inercia isolada do rotor',
                                  'inercia isolada do disco/redutor','atrito intrinseco separado da carga']
    result['sha256_analisador'] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    (output/'resultados.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dados',type=Path)
    parser.add_argument('--saida',type=Path,required=True)
    args=parser.parse_args()
    print(json.dumps(analyze(args.dados,args.saida),ensure_ascii=False,indent=2))
```


## 22. Campanha reproduzivel de cinco repeticoes

O roteiro cientifico posterior esta nos documentos de modelagem ligados pelo
[README](README.md#campanha-de-identificacao-com-cinco-repeticoes). Ele conserva
todos os ensaios anteriores e separa diagnostico, acionamento e analise.

Para refazer as rotinas novas em Python, leia nesta ordem:

1. `audit_campaign.py`: reutiliza o auditor CSV, compara hashes, verifica dados
   e integra tetraedros da malha STL. A malha nao e uma medicao da massa impressa.
2. `campaign_idle.py`: envia somente STOP/STATUS/DIAG/DISCONNECT e grava cinco
   registros completos de 30 s. O ganho de corrente nao e calibrado por esse zero.
3. `campaign_motion.py`: deriva do sequenciador existente, impõe faixa 0..96,
   cortes nominais e verifica PWM final zero. Exige autorizacao explicita de
   acionamento e identidade de firmware. Usa pulsos curtos no teste de partida.
4. `campaign_results.py`: seleciona os cinco primeiros ensaios que cumprem o
   perfil, conserva falhas em quarentena, ajusta so os mapas e valida em E09.
   Calcula IC parcial entre repeticoes, nunca fingindo uma calibracao independente.
5. Os seis arquivos `matlab/*.m`: importam SI, constroem modelo empirico,
   verificam simulacoes e ZOH, e bloqueiam modelo fisico com parametros desconhecidos.

Os resultados atuais tem lacunas que nao devem ser preenchidas ao copiar o
codigo: E04/E05 sao manuais, Kt nao foi medido por torque, La nao foi observado,
e J/b sao dependentes do modelo. O relatorio explica porque duas coletas foram
rejeitadas e substituidas; convergencia de algoritmo nao significa valor correto.

A reproducao de movimento exige as mesmas condicoes fisicas e autorizacao da
campanha, nao apenas executar um comando copiado deste documento. Para repetir
so a analise dos arquivos ja gravados, use os scripts offline e uma pasta nova
para as saidas, preservando os resultados publicados.

Depois desta campanha, a abertura serial de `app.py` passou a usar `exclusive=True`
no Linux, para evitar outro cliente cooperativo na mesma porta. Os ensaios
anteriores preservam o fonte realmente executado nos metadados; esse ajuste
nao deve ser interpretado como exclusividade que ja existia retroativamente.

## 23. Ajustar o modelo aos dados no MATLAB

O procedimento, as equacoes, a separacao dos arquivos e os limites da busca
estao em [Modelo ajustado no MATLAB](docs/modelagem/ajuste_matlab.md).
Na raiz do projeto, execute `addpath('matlab')`, `testar_ajuste_motor` e
`r = ajustar_motor_bancada`. Esse processo e offline: nao usa a serial nem
move o motor. Ele cria uma nova pasta, compara os candidatos e salva MAT,
CSV, JSON, relatorio e figuras. O arquivo MAT disponibiliza `G` e `Gz` para
trabalho posterior. Os coeficientes ajustados sao do modelo PWM-velocidade;
nao devem ser copiados como constantes fisicas independentes do motor.
