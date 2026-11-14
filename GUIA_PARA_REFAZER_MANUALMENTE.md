# Guia para refazer o projeto manualmente

Registro do trabalho realizado em **14/11/2026**, com uma sequência para reconstruir o projeto por etapas e entender cada parte.

Projeto: `/home/diogohantke/Documentos/PlatformIO/Projects/motor_controle/controle_discreto`.

A proposta é implementar uma etapa, compilar, conferir o resultado e só depois avançar. Os arquivos atuais servem como referência quando aparecer alguma dúvida. Não é necessário memorizar os registradores.

## 1. O que a versão atual faz

O Arduino Nano, com ATmega328P de 16 MHz, recebe um valor de PWM do computador e aplica esse valor à ponte H. Também conta o encoder e lê a entrada analógica do sensor de corrente.

O painel Python mostra corrente, ângulo, RPM e PWM aplicado. A barra seleciona PWM de 0 a 255. O botão **Iniciar** libera o envio periódico do PWM, e **PARAR** zera o comando.

O projeto atual tem:

- Firmware em C puro, com AVR Libc e acesso aos registradores.
- Ponte H L298N, com um sentido de acionamento.
- Encoder de 360 PPR por canal, interpretado em quadratura x4.
- Sensor de corrente HW-872A/B/C na entrada A0.
- Comunicação serial a 115200 baud, 8 bits, sem paridade e 1 bit de parada.
- Telemetria a cada 50 ms, aproximadamente 20 amostras por segundo.
- Corte do PWM após 1 segundo sem receber um novo comando de PWM.
- LED L indicando atividade de comunicação com o painel.

**Não há PID, referência de RPM, rampa de aceleração, controle de posição, inversão de sentido pelo painel ou corte por sobrecorrente.** A velocidade é medida, mas não é controlada em malha fechada.

## 2. O que foi alterado no projeto original

| Alteração | Motivo |
|---|---|
| Cópia da versão anterior para `versao_anterior/` | Preservar os arquivos antes da simplificação |
| Retirada da rampa de 5 segundos | Aplicar o PWM escolhido diretamente |
| Retirada da habilitação ARM e dos ACKs com identificadores | Reduzir os estados e comandos necessários |
| Troca do JSON anterior por uma linha simples com vírgulas | Facilitar a leitura e a reprodução manual |
| Retirada da compatibilidade com firmware antigo | Usar somente um protocolo entre painel e firmware |
| ADC por média de oito conversões, em vez de aquisição contínua por interrupção | Simplificar a leitura do sensor |
| Manutenção do timeout do motor | Parar o acionamento quando os comandos deixarem de chegar |
| Nomes mais descritivos, funções menores e comentários em português | Facilitar a leitura do código |
| Criação de `pins.h` | Centralizar a pinagem em macros |
| Documentação dos pull-ups do encoder | Deixar explícita a necessidade das saídas NPN open collector |
| Correção da configuração de C/C++ do VS Code | Usar os cabeçalhos e o compilador AVR |
| Reorganização e posterior simplificação visual do painel | Separar conexão, medições, controle e calibração com controles padrão |
| Criação da indicação pelo LED L | Mostrar comunicação ativa, inclusive com o motor parado |
| Portas USB primeiro na lista do painel | Evitar selecionar inicialmente uma porta interna do computador |

Os arquivos ativos e os de `versao_anterior/` usam protocolos diferentes. Não misture o painel antigo com o firmware novo.

## 3. Organização dos arquivos

```text
controle_discreto/
├── GUIA_PARA_REFAZER_MANUALMENTE.md
├── README.md
├── firmware/
│   ├── platformio.ini
│   ├── include/
│   │   ├── config.h
│   │   ├── pins.h
│   │   ├── command.h
│   │   ├── control.h
│   │   ├── motor.h
│   │   ├── sensors.h
│   │   ├── encoder_decode.h
│   │   ├── timebase.h
│   │   ├── uart.h
│   │   └── connection_led.h
│   └── src/
│       ├── main.c
│       ├── command.c
│       ├── control.c
│       ├── motor.c
│       ├── sensors.c
│       ├── timebase.c
│       ├── uart.c
│       └── connection_led.c
├── dashboard/
│   ├── app.py
│   ├── protocol.py
│   ├── csv_recorder.py
│   ├── plot_csv.py
│   ├── requirements-plot.txt
│   ├── diagnose_encoder.py
│   └── requirements.txt
├── tests/
│   ├── test_control.c
│   ├── test_protocol.py
│   └── test_csv_recorder.py
└── versao_anterior/
```

Os arquivos `.h` apresentam as funções e definições que outros módulos podem usar. Os `.c` implementam essas funções. `main.c` organiza a execução.

## 4. Etapa 1 — configurar o PlatformIO

Crie uma pasta `firmware` com as subpastas `src` e `include`. Dentro dela, escreva este `platformio.ini`:

```ini
[env:nanoatmega328]
platform = atmelavr
board = nanoatmega328
build_flags = -std=gnu11 -Wall -Wextra
monitor_speed = 115200

[env:nano_novo]
extends = env:nanoatmega328
board = nanoatmega328new
```

Não foi definido `framework = arduino`, porque a implementação usa C puro. Portanto, não existem `setup()`, `loop()`, `Serial`, `analogRead()` ou `analogWrite()`.

A entrada do programa é:

```c
int main(void)
{
    /* Inicializar os perifericos. */

    for (;;) {
        /* Repetir as tarefas do programa. */
    }
}
```

A placa conectada foi gravada com sucesso usando **`nano_novo`**. O ambiente `nanoatmega328` fica disponível para placas com bootloader antigo.

Para compilar, a partir da raiz do projeto:

```bash
~/.platformio/penv/bin/pio run -d firmware -e nano_novo
```

Se `pio` estiver configurado corretamente no PATH, pode substituir o caminho completo por `pio`. Neste computador foi utilizado o executável dentro de `~/.platformio/penv/bin/`.

**Resultado esperado:** compilação concluída, mesmo antes de ligar sensores ou motor.

## 5. Etapa 2 — escrever a configuração e a pinagem

Em [config.h](firmware/include/config.h), mantenha os parâmetros gerais:

```c
#define SERIAL_BAUD 115200UL
#define SAMPLE_PERIOD_MS 50UL
#define LINK_TIMEOUT_MS 1000U
#define ENCODER_PULLUPS 1
#define ENCODER_CPR 1440UL
```

`ENCODER_CPR` representa contagens por volta após a decodificação, enquanto o valor de 360 PPR foi considerado como pulsos por volta de cada canal.

Em [pins.h](firmware/include/pins.h), centralize a ligação física:

| Componente | Sinal | Pino Nano | Registrador/bit | Macros principais |
|---|---|---|---|---|
| L298N | ENA/PWM | D5 | PORTD / PD5, saída OC0B | `L298N_ENA_*` |
| L298N | IN1 | D8 | PORTB / PB0 | `L298N_IN1_*` |
| L298N | IN2 | D9 | PORTB / PB1 | `L298N_IN2_*` |
| Encoder | A | D2 | PIND / PD2, INT0 | `ENCODER_A_BIT` |
| Encoder | B | D3 | PIND / PD3, INT1 | `ENCODER_B_BIT` |
| Sensor de corrente | Saída analógica | A0 | PC0 / ADC0 | `CURRENT_SENSOR_*` |
| LED integrado | L | D13 | PORTB / PB5 | `CONNECTION_LED_*` |

Exemplo de um grupo de macros:

```c
#define L298N_IN1_DDR  DDRB
#define L298N_IN1_PORT PORTB
#define L298N_IN1_BIT  PB0
```

O significado é:

- `DDR`: configura o pino como entrada ou saída.
- `PORT`: escreve na saída; quando o pino é entrada, controla seu pull-up.
- `PIN`: lê os níveis lógicos das entradas.
- `BIT`: posição do pino dentro do registrador.

Exemplos de operações usadas no firmware:

```c
/* Configurar IN1 como saida. */
L298N_IN1_DDR |= _BV(L298N_IN1_BIT);

/* Colocar IN1 em nivel alto. */
L298N_IN1_PORT |= _BV(L298N_IN1_BIT);

/* Colocar IN1 em nivel baixo, preservando os outros pinos. */
L298N_IN1_PORT &= (uint8_t)~_BV(L298N_IN1_BIT);
```

`_BV(bit)` cria a máscara de um bit. `|=` liga os bits selecionados; `&= ~mascara` desliga os bits selecionados.

As macros não tornam todos os pinos intercambiáveis: o PWM implementado depende de **D5/OC0B**, e o encoder depende de **D2/INT0 e D3/INT1**. Trocar esses pinos exige alterar também a configuração dos periféricos.

## 6. Etapa 3 — criar o relógio de 1 ms

Referência: [timebase.c](firmware/src/timebase.c).

O Timer1 gera uma interrupção a cada milissegundo. O firmware usa esse relógio para agendar a telemetria e para tratar o timeout do motor.

A configuração implementada é:

```c
TCCR1A = 0;
TCCR1B = 0;
TCNT1 = 0;
OCR1A = 249;
TIFR1 = _BV(OCF1A);
TIMSK1 = _BV(OCIE1A);
TCCR1B = _BV(WGM12) | _BV(CS11) | _BV(CS10);
```

Com clock de 16 MHz e divisor 64, o contador recebe 250 mil ciclos por segundo. Contar de 0 a 249 consome 250 ciclos: isso corresponde a 1 ms.

A interrupção executa duas tarefas curtas:

```c
ISR(TIMER1_COMPA_vect)
{
    ++ticks_ms;
    motor_tick_isr();
}
```

D9 é utilizado como GPIO para IN2. O Timer1 está configurado com suas saídas de comparação desconectadas, permitindo esse uso.

Para ler `ticks_ms`, use `ATOMIC_BLOCK(ATOMIC_RESTORESTATE)`. O ATmega328P é de 8 bits, portanto uma variável de 32 bits não é lida em uma única operação. A interrupção não deve modificar o contador no meio dessa leitura.

`volatile` informa que uma variável pode mudar fora do fluxo normal do programa, por exemplo, dentro de uma interrupção. **Ele não substitui a proteção de uma leitura de vários bytes.**

## 7. Etapa 4 — implementar PWM e timeout

Referências: [motor.c](firmware/src/motor.c) e [control.c](firmware/src/control.c).

### PWM e direção

O Timer0 funciona em Fast PWM de 8 bits, com divisor 64:

```c
TCCR0A = _BV(WGM01) | _BV(WGM00);
TCCR0B = _BV(CS01) | _BV(CS00);
TIMSK0 = 0;
```

A frequência configurada é aproximadamente:

```text
16.000.000 / (64 × 256) = 976,5625 Hz
```

`OCR0B` recebe o comando de 0 a 255. A saída PWM é conectada ao pino com `COM0B1`.

Durante o acionamento:

- IN1 fica alto.
- IN2 fica baixo.
- ENA recebe PWM.

Ao parar:

- A saída OC0B é desconectada do Timer0.
- ENA é colocado em nível baixo.
- IN1 e IN2 são colocados em nível baixo.
- `OCR0B` é zerado.

O tratamento especial do zero evita depender apenas de escrever zero no registrador de comparação.

### Timeout do motor

A estrutura `control_t` guarda o PWM e o tempo restante para receber um novo comando.

Ao receber `PWM,valor`, `control_set()` aplica o valor e renova o prazo para 1000 ms, quando o valor é diferente de zero. A cada interrupção de 1 ms, `control_tick()` decrementa esse prazo. Ao chegar a zero, o PWM é zerado e a saída é atualizada.

O corte continua funcionando mesmo que o processamento normal da serial deixe de renovar os comandos, desde que o relógio e as interrupções continuem operando.

**Resultado esperado:** quando o painel parar de enviar PWM, o firmware retorna o comando a zero após o timeout. Isso é corte elétrico do acionamento; não comprova parada mecânica instantânea.

## 8. Etapa 5 — configurar a UART

Referência: [uart.c](firmware/src/uart.c).

A configuração usa:

- `U2X0` para velocidade dupla da UART.
- `UBRR0H` e `UBRR0L` para o divisor do baud rate.
- `UCSZ01` e `UCSZ00` para caracteres de 8 bits.
- `RXEN0`, `TXEN0` e `RXCIE0` para recepção, transmissão e interrupção de recepção.

O divisor é calculado por:

```c
#define UART_DIVISOR ((F_CPU + 4UL * SERIAL_BAUD) / (8UL * SERIAL_BAUD) - 1UL)
```

O firmware utiliza buffers circulares: 64 bytes para recepção e 128 bytes para transmissão. Um índice informa onde escrever e outro informa onde ler. Ao chegar ao fim do buffer, o índice volta ao início.

Os tamanhos são potências de dois, permitindo usar a máscara `SIZE - 1` para esse retorno. Não altere o tamanho para um valor qualquer sem revisar essa lógica.

A interrupção de recepção guarda os bytes; o programa principal interpreta os comandos. A interrupção de transmissão envia os bytes enfileirados. Evite montar mensagens ou fazer cálculos demorados dentro dessas interrupções.

**Resultado esperado:** transmitir e receber linhas completas, sem esperar cada byte sair antes de continuar o programa.

## 9. Etapa 6 — definir o protocolo serial

Referências: [command.c](firmware/src/command.c), [main.c](firmware/src/main.c) e [protocol.py](dashboard/protocol.py).

Todos os comandos terminam com uma quebra de linha real, representada aqui por `\n`.

| Comando | Função |
|---|---|
| `PWM,127\n` | Aplica PWM 127 e renova o timeout de PWM |
| `PWM,0\n` | Zera o PWM |
| `STOP\n` | Zera o PWM, mantendo a indicação de conexão |
| `PING\n` | Renova somente a indicação de conexão |
| `DISCONNECT\n` | Zera o PWM e apaga o LED L |

`command_parse()` interpreta `STOP` e `PWM`. Os comandos `PING` e `DISCONNECT` são tratados antes, em `execute_command()`, dentro de `main.c`.

O parser de PWM aceita somente inteiros de 0 a 255. Texto inválido, número fora da faixa, linha longa demais ou erro de recepção provoca corte do PWM. Depois de uma linha corrompida, a leitura se recupera na próxima quebra de linha.

O Arduino transmite:

```text
MOTOR,1,tempo_ms,intervalo_ms,contagem,delta,adc,pwm,cpr
```

Exemplo de formato, com números ilustrativos:

```text
MOTOR,1,100,50,360,72,512,127,1440
```

| Campo | Significado |
|---|---|
| `MOTOR` | Identificação da mensagem |
| `1` | Versão do protocolo simples |
| `tempo_ms` | Tempo do firmware desde sua inicialização |
| `intervalo_ms` | Intervalo real entre as amostras |
| `contagem` | Contagem acumulada do encoder |
| `delta` | Variação da contagem desde a amostra anterior |
| `adc` | Média de oito leituras, de 0 a 1023 |
| `pwm` | Valor de PWM mantido pelo firmware |
| `cpr` | Contagens por volta configuradas no firmware |

A mensagem informa o estado do firmware. O campo `pwm` não é uma medição elétrica do sinal no pino nem prova que o motor girou.

Não existe ACK separado nessa versão. O painel acompanha o PWM retornado na telemetria.

## 10. Etapa 7 — ler o encoder NPN open collector

Referências: [sensors.c](firmware/src/sensors.c) e [encoder_decode.h](firmware/include/encoder_decode.h).

### Pull-ups

Os canais A e B são saídas **NPN open collector**. Cada um precisa de pull-up. A implementação habilita os pull-ups internos em D2 e D3:

```c
ENCODER_DDR &= (uint8_t)~(_BV(ENCODER_A_BIT) | _BV(ENCODER_B_BIT));
ENCODER_PORT |= _BV(ENCODER_A_BIT) | _BV(ENCODER_B_BIT);
```

Primeiro os pinos são configurados como entradas. Depois, escrever 1 nos respectivos bits de PORTD habilita os pull-ups.

Quando o transistor do encoder conduz, ele leva a entrada a zero. Quando não conduz, o pull-up mantém o nível alto. Conecte o GND do encoder ao GND do Nano. Se forem usados pull-ups externos, eles devem referenciar a lógica de 5 V do Nano, não a alimentação do motor.

A suficiência dos pull-ups internos ainda precisa ser verificada com o encoder real, a fiação e a velocidade de trabalho.

### Contagem em quadratura

INT0 e INT1 estão configuradas para qualquer mudança de nível. Cada interrupção lê o estado dos dois canais e consulta uma tabela de transições.

A tabela retorna:

- `+1` para uma transição válida em um sentido.
- `-1` para uma transição válida no sentido oposto.
- `0` quando não houve mudança ou a transição é inválida.

O estado anterior é lido antes de habilitar as interrupções. A leitura de A/B usa uma única captura de PIND para observar os dois canais no mesmo instante.

A contagem acumulada usa armazenamento de 32 bits e é copiada atomicamente para o programa principal. Na transmissão, é interpretada como valor com sinal para representar os dois sentidos.

### Conversões no Python

A hipótese usada é **360 PPR por canal × 4 = 1440 contagens/volta**. Confirme essa interpretação pela especificação do encoder e girando uma volta completa.

```text
ângulo = (contagem % CPR) × 360 / CPR
RPM = delta × 60000 / (intervalo_ms × CPR)
```

Exemplos:

- 360 contagens correspondem a 90° quando CPR = 1440.
- 72 contagens em 50 ms correspondem a 60 RPM.
- Delta negativo produz RPM negativa.

A posição é relativa ao momento em que o firmware começa. Não há referência absoluta, homing ou compensação de redutor.

## 11. Etapa 8 — medir corrente com o sensor de 20 A

Referências: `current_adc()` em [sensors.c](firmware/src/sensors.c) e `current_amperes()` em [protocol.py](dashboard/protocol.py).

### Identificação da variante

O módulo foi informado como HW-872A/B/C. Depois, o usuário confirmou a marcação
**20 A**. Para a variante **ACS712-20A**, a sensibilidade nominal com alimentação
de 5 V é **100 mV/A**, equivalente a **0,100 V/A**.

No campo de sensibilidade do painel, digite **`0.100`**. O programa também aceita
vírgula decimal. Não digite `100`, pois o campo usa V/A, e não mV/A.

A referência para esses valores é o [datasheet do ACS712, da Allegro](https://www.allegromicro.com/-/media/files/datasheets/acs712-datasheet.pdf), que diferencia as variantes 05B, 20A e 30A.

Se o módulo for substituído no futuro, confira novamente o código do chip antes
de reutilizar a sensibilidade. A inscrição genérica HW-872A/B/C não basta para
identificar a escala de qualquer módulo.

### Ligação elétrica usada

A ligação informada foi alimentação de 5 V, GND unido ao Nano, OUT em A0 e o
caminho de corrente do sensor inserido no fio do motor, interrompendo esse fio.

A alimentação e o sinal do módulo ficam assim:

```text
VCC do sensor ── 5 V
GND do sensor ── GND do Nano
OUT do sensor ── A0 do Nano
```

Os dois bornes de corrente ficam em série no ramo do motor:

```text
Saída da ponte H ── borne de corrente do sensor
                    outro borne do sensor ── terminal do motor
Outra saída da ponte H ───────────────────── outro terminal do motor
```

Isso descreve o sensor entre a saída da ponte e o motor. Se ele for instalado
antes da alimentação da ponte, passará a medir a corrente de entrada do driver,
que pode diferir da corrente de armadura durante a recirculação PWM.

Os bornes de corrente são o caminho por onde passa a corrente medida.
O pino **OUT é um sinal analógico** e vai para A0; ele não é o borne que leva
corrente para o motor. A identificação IP+/IP−, quando presente, define o
sentido positivo da medição.

### Por que a medição aparece primeiro como tensão

O objetivo é medir **corrente**. O ACS712 transforma a corrente do seu caminho
primário em uma tensão na saída OUT. O ADC do Nano mede essa tensão, e o Python
calcula a corrente correspondente.

A sequência é:

```text
Corrente no fio → sensor → tensão em OUT → ADC em A0 → cálculo → ampères
```

No ACS712-20A alimentado com 5 V, a saída sem corrente é nominalmente próxima de
metade da alimentação: **2,5 V**, e não 0 V. Cada ampère altera a saída em
aproximadamente 0,1 V, conforme o sentido da corrente. São valores nominais;
o zero real deve ser medido.

| OUT, supondo zero de 2,500 V | Corrente calculada com 0,100 V/A |
|---|---:|
| 2,500 V | 0 A |
| 2,600 V | +1 A |
| 2,700 V | +2 A |
| 2,400 V | −1 A |

A tabela é um exemplo de conversão, não um registro de medições da montagem.
Corrente negativa pode representar o sentido oposto no sensor; não aplique
valor absoluto automaticamente, pois isso descartaria a informação de sentido.

### Leitura do ADC no firmware

A entrada A0 utiliza **AVcc do Nano** como referência do ADC. O divisor do ADC é
128. A função executa oito conversões, soma os resultados e calcula uma média
arredondada:

```text
média = (soma + 4) / 8
```

O firmware espera cada conversão terminar, mas mantém as interrupções do encoder
e do relógio habilitadas durante a espera. Ele envia a média em unidades ADC,
de 0 a 1023, pela telemetria. O firmware não precisa ser alterado para configurar
a sensibilidade do sensor, pois a conversão para ampères ocorre no Python.

### Conversão para ampères no Python

```text
V_sensor = ADC × Vref / 1023
Corrente_A = (V_sensor − V_zero) / sensibilidade_V_por_A
```

Para o ACS712-20A, usando a sensibilidade nominal a 5 V:

```python
sensor_voltage = adc * vref / 1023
current_a = (sensor_voltage - zero_voltage) / 0.100
```

No projeto, o mesmo cálculo já está implementado em `current_amperes()`, com
validação dos parâmetros. Exemplo de uso:

```python
from protocol import current_amperes

# adc: leitura recebida; vref: referência do Nano; zero: tensão sem corrente.
current_a = current_amperes(adc, vref, zero, 0.100)
```

**Vref é a referência do ADC do Nano**, não a tensão de alimentação do motor.
A tensão de 5,36 V foi mencionada na conversa sobre o encoder; não deve ser
copiada automaticamente para esse campo. Use a referência real do Nano.

### Calibrar manualmente no painel

1. Se houver gravação CSV ativa, clique em **Parar gravação** para liberar os campos.
2. Clique em **PARAR** para zerar o PWM e aguarde o motor parar. Garanta que não
   circula corrente pelo caminho do sensor durante a calibração do zero.
3. Mantenha o sensor alimentado e ligado a A0, com GND comum ao Nano.
4. Preencha **Referência ADC (V)** com a referência real do Nano. `5.0` é o valor
   nominal inicial, se ainda não houver uma medição mais precisa.
5. Observe a tensão mostrada em **Entrada do sensor** com corrente zero. Ela pode
   oscilar um pouco; obtenha um valor representativo ou confira com multímetro
   entre OUT e GND. Não use a leitura de A0 desconectado para calibrar.
6. Digite a tensão obtida no campo **Zero (V)**. Use `2.500` somente se esse for
   o valor apropriado para a medição; não presuma que todo módulo terá zero exato.
7. Preencha **Sensibilidade (V/A)** com **`0.100`** para o ACS712-20A a 5 V nominal.
8. Confira se a linha **Corrente** fica próxima de zero sem corrente no circuito.
9. Ao fazer um ensaio com o motor, compare a leitura com uma referência de
   corrente para verificar a calibração da montagem.

No painel:

- **Corrente**, com unidade **A**, é o resultado convertido que interessa à medição.
- **Entrada do sensor** mostra ADC e tensão para conferir o sinal que gerou o cálculo.

A presença de uma linha em volts não significa que o app deixou de medir
corrente. Ela permite verificar a etapa intermediária da medição.

Para refinar a sensibilidade com uma corrente conhecida:

```text
sensibilidade = (tensão com corrente conhecida − tensão sem corrente) / corrente conhecida
```

Considere o sentido positivo definido pelo sensor nessa calibração. A
sensibilidade e o zero também dependem da alimentação; os valores nominais
citados para o ACS712 são referidos a 5 V.

### Gravação da corrente no CSV

Preencha a calibração **antes de clicar em Gravar CSV**. A coluna `corrente_a`
será salva em ampères a cada 0,1 segundo, junto com os demais dados. Também são
preservadas as colunas `corrente_adc` e `tensao_sensor_v`.

Sem calibração válida, `corrente_a` fica vazia, mas o ADC continua sendo gravado.
O arquivo usa a calibração fixada no início da captura; os campos ficam
bloqueados até parar a gravação. Os parâmetros não são salvos entre execuções
do app, portanto precisam ser preenchidos novamente ao abrir o painel.

A média ADC não captura todos os picos rápidos e não representa automaticamente
corrente RMS. A escala de 20 A é a variante do sensor, não um limite automático
de corrente do sistema. Não existe proteção de sobrecorrente nesta versão.

Com A0 desconectado, a entrada pode apresentar valores variáveis. Esses valores
não representam corrente no motor.

## 12. Etapa 9 — organizar o ciclo principal

Referência: [main.c](firmware/src/main.c).

A inicialização acontece com interrupções globais desabilitadas:

```c
cli();
connection_led_init();
motor_init();
sensors_init();
uart_init();
timebase_init();
sei();
```

O ciclo principal faz o seguinte:

1. Recebe uma quantidade limitada de bytes e executa comandos completos.
2. Lê o relógio e atualiza o timeout do LED de conexão.
3. Verifica se já passaram 50 ms desde a amostra anterior.
4. Copia a contagem do encoder e calcula seu delta.
5. Lê a média do ADC.
6. Formata e enfileira a telemetria.

A transmissão utiliza `snprintf_P()` e `PSTR()` para manter a string de formato na memória Flash. Os campos numéricos são inteiros; a conversão para unidades físicas fica no computador.

Evite colocar uma espera longa no ciclo principal. O programa precisa atender a serial e atualizar as medições regularmente.

## 13. Etapa 10 — implementar o LED L de conexão

Referência: [connection_led.c](firmware/src/connection_led.c).

O LED integrado usa D13/PB5 e começa apagado na inicialização do firmware. Sua indicação usa um prazo próprio, separado do timeout do PWM.

| Situação | LED L |
|---|---|
| Firmware inicializado, sem comunicação | Apagado |
| Recebe `PING`, `PWM` ou `STOP` válido | Aceso; renova seu prazo |
| Painel conectado, motor parado | Aceso por causa dos PINGs periódicos |
| Recebe `DISCONNECT` | Apaga imediatamente |
| Fica 1 s sem comandos válidos | Apaga por timeout |
| Recebe comando inválido ou ocorre erro de recepção tratado | Apaga e corta o PWM |

O painel envia `PING` a cada 200 ms enquanto recebe telemetria recente e o motor está parado. Quando o controle está ativo, envia PWM no mesmo intervalo.

**PING não renova o timeout de PWM.** Essa separação permite indicar conexão sem prolongar um acionamento cujo comando de PWM deixou de chegar.

O bootloader pode piscar o LED durante reset ou upload; essa fase acontece antes do programa principal.

## 14. Etapa 11 — construir o painel Python

### Dependências

Na pasta `dashboard`, `requirements.txt` contém:

```text
pyserial>=3.5,<4
```

Crie o ambiente e instale a dependência:

```bash
cd /home/diogohantke/Documentos/PlatformIO/Projects/motor_controle/controle_discreto/dashboard
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

Tkinter também precisa estar disponível na instalação de Python. No computador utilizado, Tkinter e pyserial estavam disponíveis.

### Ordem para escrever a interface

Referência: [app.py](dashboard/app.py).

1. Crie a janela principal com `tk.Tk`.
2. Crie as variáveis de interface com `StringVar` e `IntVar`.
3. Adicione a seleção de porta e os botões de conexão.
4. Adicione os indicadores de corrente, ângulo e RPM.
5. Adicione a barra de PWM e os botões Iniciar/PARAR.
6. Adicione os campos de calibração.
7. Só depois conecte os eventos da interface à serial.

O layout foi simplificado a pedido do usuário. A versão atual usa os controles
padrão do Tkinter/ttk, sem tema colorido, cartões ou números muito grandes:

- Quadro de conexão com porta, botões e estado da comunicação.
- Tabela de medições com corrente, ângulo, RPM, PWM aplicado e ADC/tensão.
- Quadro de PWM manual com uma barra, valor/porcentagem e Iniciar/PARAR.
- Quadro de calibração com referência ADC, zero e sensibilidade.
- Mensagem de estado no rodapé.

A barra decorativa de PWM aplicado foi removida; o valor continua na tabela.
Com os controles de CSV, a janela abre em 680 × 770 e permite redução até 620 × 760.
A lógica serial, os timeouts e os comandos foram preservados.

### Comunicação sem travar a janela

O app abre a serial com leitura não bloqueante:

```python
serial.Serial(
    porta,
    baudrate=115200,
    timeout=0,
    write_timeout=0.1,
)
```

O Tkinter chama `poll()` a cada 20 ms usando `after()`. Não há thread adicional para a comunicação.

Cada execução de `poll()`:

1. Lê os bytes disponíveis, com um limite por ciclo.
2. Acumula fragmentos até encontrar `\n`.
3. Valida a linha em `protocol.py`.
4. Atualiza o horário da última telemetria válida.
5. Envia PWM ou PING se já passaram 200 ms.
6. Atualiza os indicadores e o estado dos botões.
7. Agenda o próximo ciclo.

Uma leitura USB pode trazer meia linha ou várias linhas. Por isso, não interprete cada bloco recebido como se fosse sempre uma mensagem completa.

### Comportamento dos controles

- Conectar envia uma parada inicial e espera a telemetria.
- Iniciar só é liberado com telemetria recente.
- Mover a barra antes de Iniciar seleciona o valor, sem iniciar o envio de PWM.
- Enquanto ativo, o PWM é repetido a cada 200 ms.
- PARAR zera a barra e envia `STOP` imediatamente.
- Perda de telemetria por 1 s solicita parada e exige novo clique em Iniciar.
- Fechar ou desconectar envia `DISCONNECT` e fecha a porta.
- Reconectar não retoma automaticamente o acionamento.
- As portas USB aparecem primeiro, mas a conexão continua sendo manual.

## 15. Corrigir os cabeçalhos no VS Code

Foi encontrada uma configuração que apontava para GCC do computador e ROS 2. Isso fazia o editor analisar o firmware como se fosse um programa para Linux.

A correção usou o compilador do PlatformIO:

```text
/home/diogohantke/.platformio/packages/toolchain-atmelavr/bin/avr-gcc
```

E a configuração do processador:

```text
-mmcu=atmega328p
F_CPU=16000000UL
__AVR_ATmega328P__
```

Também foram definidos os caminhos de `firmware/include`, `firmware/src` e dos cabeçalhos AVR. As configurações de abertura em `motor_controle/` e em `controle_discreto/` foram ajustadas. A configuração anterior da pasta superior foi preservada em `c_cpp_properties.antes_avr.json.bak`.

Para regenerar os metadados, a partir de `controle_discreto/`:

```bash
~/.platformio/penv/bin/pio project init -d firmware --ide vscode -e nano_novo
~/.platformio/penv/bin/pio run -d firmware -e nano_novo -t compiledb
```

O segundo comando gera `firmware/compile_commands.json`, que registra os comandos reais de compilação. As configurações do editor nas pastas superiores apontam para esse arquivo.

Os caminhos de usuário e a versão do compilador podem mudar em outro computador. Nesse caso, regenere os metadados em vez de copiar caminhos antigos sem conferir.

Para usar os botões do PlatformIO, abra a pasta **`firmware`**, onde está o `platformio.ini`. Se o editor continuar com marcações antigas, execute `Developer: Reload Window` na paleta de comandos.

## 16. Compilar e gravar na placa

Feche o painel e qualquer monitor serial antes de gravar. A partir da raiz:

```bash
cd /home/diogohantke/Documentos/PlatformIO/Projects/motor_controle/controle_discreto
~/.platformio/penv/bin/pio device list
```

No teste realizado, o Nano apareceu como `/dev/ttyUSB0`, com interface USB serial VID:PID `1A86:7523`.

Para conferir se algum programa está usando a porta:

```bash
fuser -v /dev/ttyUSB0
```

Sem processo listado, a porta estava livre no momento da verificação. O comando pode retornar código 1 nessa situação.

Compilar:

```bash
~/.platformio/penv/bin/pio run -d firmware -e nano_novo
```

Compilar e gravar:

```bash
~/.platformio/penv/bin/pio run -d firmware -e nano_novo -t upload --upload-port /dev/ttyUSB0
```

A porta pode mudar em outra conexão. Confira novamente em vez de assumir que será sempre USB0.

### Resultado da gravação feita

- Assinatura lida: `0x1e950f`, correspondente ao ATmega328P informado pela ferramenta.
- Ambiente utilizado: `nano_novo`.
- Flash escrita e verificada nesse primeiro upload: **3550 bytes**.
- RAM estática informada pela compilação: **280 bytes** de 2048.
- Firmware compilado também para o ambiente com bootloader antigo.

Posteriormente, o firmware com o comando de diagnóstico do encoder foi gravado
e verificado com **3830 bytes de Flash** e **292 bytes de RAM estática**.

O valor de RAM mostrado pelo build não inclui todo o uso de pilha em execução. Esses números registram a versão compilada naquele momento.

Depois do upload, foram recebidas três amostras válidas a 115200 baud, com PWM zero e CPR 1440. Ao terminar, foi enviado `DISCONNECT` e a porta foi liberada.

## 17. Testes que podem ser repetidos sem o motor

### Testes de software

Execute na raiz do projeto:

```bash
python3 -m unittest discover -s tests -v
```

Os testes Python verificam conversões, valores negativos, calibração inválida e rejeição de mensagens fora do formato/faixa.

Teste C no computador:

```bash
gcc -std=c11 -Wall -Wextra -Werror -I firmware/include tests/test_control.c firmware/src/control.c firmware/src/command.c -o /tmp/motor_simples_tests
/tmp/motor_simples_tests
```

Esse teste verifica interpretação de comandos, PWM imediato, expiração e renovação do timeout e uma sequência de quadratura. Ele executa a lógica independente de hardware, não os registradores físicos do Nano.

Verificação de sintaxe Python:

```bash
python3 -m py_compile dashboard/app.py dashboard/protocol.py
```

Também foi feito um teste temporário do LED com registradores simulados no computador, incluindo expiração do prazo, desconexão e passagem do contador de tempo por zero. Esse ensaio não é uma confirmação visual do LED físico e não está incluído na suíte permanente em `tests/`.

### Teste manual com apenas o Arduino ligado ao USB

Repita os testes de PWM abaixo **com motor, ponte H e sensores desconectados**, como na bancada usada nesta etapa.

1. Grave o firmware atualizado e abra o painel atualizado.
2. Selecione a porta do Nano e clique em Conectar.
3. Aguarde o estado Conectado e os indicadores serem atualizados.
4. Confira visualmente se o LED L permanece aceso.
5. Sem calibração, a corrente deve aparecer como `—`.
6. Com as entradas do encoder desconectadas e os pull-ups habilitados, confira se contagem/ângulo e RPM ficam estáveis, sem movimento.
7. Escolha PWM 64 e clique em Iniciar. Aguarde a indicação do PWM aplicado.
8. Repita com 128, 255 e 0. Os valores confirmam o estado do comando, sem medir a forma de onda elétrica.
9. Clique em PARAR. A barra e o PWM retornado devem ficar em zero.
10. Clique em Desconectar. O LED deve apagar; os indicadores devem voltar a `—`.
11. Conecte novamente. O acionamento deve continuar parado.
12. Feche o painel. Confira a liberação da serial para o próximo uso.

Não interprete oscilações do ADC sem sensor como falha na medição de corrente: nessa montagem a entrada analógica está desconectada.

## 18. Resultado do teste real do painel

Foi executado um ensaio automatizado que abriu a janela Tkinter e utilizou a serial real do Nano. Somente o Arduino estava conectado, sem os outros componentes.

| Verificação | Resultado observado |
|---|---|
| Conexão e recebimento de telemetria | Passou |
| PING enviado com motor parado | Passou |
| Valores PWM 64, 128, 255 e 0 retornados pelo firmware | Passou |
| Atualização da barra de PWM aplicado | Passou |
| Botão PARAR | Passou |
| Interrupção do envio de comandos PWM | Firmware retornou PWM zero por timeout |
| Interrupção da leitura de telemetria no app | Painel solicitou parada por timeout |
| Retomada da leitura | PWM zero confirmado |
| Desconexão explícita | `DISCONNECT` enviado e serial fechada |
| Reconexão | Retornou com acionamento parado |
| Encoder desconectado | Contagem e RPM ficaram em zero durante o ensaio |
| Corrente sem calibração | Ficou pendente, como previsto |
| Erros de callback da interface | Nenhum observado |

Foram coletadas **139 amostras**, todas com `dt = 50 ms`. O ADC desconectado variou de **195 a 384** naquele teste. Essa faixa é somente um registro do ensaio, não um valor esperado para todas as placas ou montagens.

Para provocar as falhas sem desconectar fisicamente o USB, o roteiro temporário suspendeu o envio de comandos e, em outra etapa, suspendeu a leitura do painel. Não foi um teste de remoção física do cabo. O roteiro temporário não faz parte dos testes permanentes do projeto.

Durante o teste foi percebido que o painel selecionava inicialmente uma porta interna `/dev/ttyS*`. A lista foi corrigida para colocar portas USB primeiro, e a seleção inicial de `/dev/ttyUSB0` foi conferida novamente. Essa alteração não abre a porta nem inicia o motor automaticamente.

O teste terminou com parada solicitada e a porta serial liberada.

## 19. O que ainda precisa ser validado com o hardware completo

A comunicação, o estado de PWM informado pelo firmware e os timeouts foram verificados com a placa. Permanecem pendentes:

- Observar fisicamente o LED L acender e apagar nas situações previstas.
- Medir a saída PWM no pino, se for necessário confirmar sua forma de onda.
- Conferir a ligação e o funcionamento da L298N com o motor real.
- Confirmar que a ponte e a alimentação atendem à corrente do motor.
- Validar uma volta completa do encoder e o sentido positivo.
- Verificar a qualidade das bordas e a contagem na rotação máxima de trabalho.
- Calibrar o zero e verificar a sensibilidade da variante de 20 A informada pelo usuário.
- Comparar a corrente apresentada com uma medição de referência.

Se o sensor ficar antes da alimentação do driver, ele mede a corrente de entrada do driver. Durante a recirculação PWM, esse valor pode diferir da corrente de armadura.

PID e controle por RPM continuam fora desta versão. Primeiro é preciso confiar nas leituras e no acionamento manual.

### Atualização após conectar o encoder

Durante o diagnóstico, chegavam interrupções nas duas entradas, mas a contagem
não acompanhava o giro. Os pull-ups estavam habilitados. O usuário informou que
o GND do encoder não estava unido ao GND do Nano. Após fazer essa ligação,
confirmou que a leitura passou a funcionar.

O Nano interpreta A/B em relação ao seu próprio GND. Quando o transistor NPN do
encoder conduz, ele leva o sinal ao GND do encoder. A ligação dos GNDs fornece
a referência comum e fecha o caminho da corrente do pull-up. Unir os GNDs não
significa unir os positivos das fontes.

Isso registra a correção que resolveu a falta de leitura. A contagem de uma
volta completa, a qualidade dos sinais e o funcionamento na rotação máxima
continuam precisando de validação específica.

O diagnóstico adicional ficou no comando `DIAG` do firmware e no script
[diagnose_encoder.py](dashboard/diagnose_encoder.py). Consulte a seção de
diagnóstico do README para repetir o ensaio com PWM zero.

## 20. Sequência de estudo para escrever sem copiar tudo de uma vez

| Passo | O que escrever | Como conferir |
|---|---|---|
| 1 | Um GPIO para o LED L | Acender e apagar sem serial |
| 2 | Relógio de 1 ms | Contar tempo e alternar o LED por intervalo |
| 3 | UART | Enviar uma linha e recebê-la no computador |
| 4 | Parser de STOP/PWM | Rejeitar valores inválidos no teste C |
| 5 | PWM e direção | Compilar e observar os estados, inicialmente sem motor |
| 6 | Timeout | Interromper comandos e confirmar retorno a zero |
| 7 | ADC | Receber valores brutos antes de converter para corrente |
| 8 | Encoder | Contar antes de calcular graus/RPM |
| 9 | Protocolo completo | Receber todas as colunas no Python |
| 10 | Tkinter básico | Mostrar dados e enviar comandos |
| 11 | LED de conexão | Separar PING de renovação do PWM |
| 12 | Layout | Aplicar estilos depois de validar os comandos |

Para cada passo, tente escrever uma função pequena, explique em voz alta o que ela faz e confira o comportamento. Quando precisar consultar o código atual, use a consulta para entender o trecho e depois tente escrevê-lo novamente.


## 21. Adicionar a gravacao CSV a cada 0,1 segundo

A gravacao foi adicionada somente ao painel, sem alterar o firmware. O botao
**Gravar CSV** abre a escolha do arquivo; durante a captura, muda para
**Parar gravacao**. O acionamento do motor permanece independente da gravacao.

Para reproduzir a implementacao:

1. Crie `dashboard/csv_recorder.py` e utilize `csv.writer` da biblioteca padrao.
2. Abra o arquivo com `newline=''` e codificacao UTF-8; escreva o cabecalho.
3. Receba cada amostra valida do parser, antes de atualizar a tela novamente.
4. Use o campo `t` do Arduino para acumular o tempo relativo. A primeira linha
   tem tempo zero, e a proxima e escolhida ao atingir 100 ms.
5. Ignore as amostras intermediarias de 50 ms para obter a taxa de 10 Hz.
6. Nao crie linhas para tempos sem amostras; preserve os intervalos reais.
7. Grave o ultimo PWM enviado com sucesso pelo app, separadamente do PWM que o
   firmware informou. Mover a barra sem transmitir nao muda `pwm_enviado`.
8. Grave ADC, tensao, corrente calibrada, contagem do encoder, angulo e RPM.
9. Fixe a calibracao no inicio e bloqueie os campos ate finalizar a captura.
10. Feche o arquivo ao parar a gravacao, desconectar, fechar o painel, detectar
    perda de telemetria por 1 s ou identificar reset do relogio do Arduino.

Colunas:

```text
tempo_s,tempo_arduino_ms,pwm_enviado,pwm_aplicado,corrente_adc,tensao_sensor_v,corrente_a,encoder_contagens,angulo_graus,velocidade_rpm
```

Exemplo dos tempos, com telemetria regular: `0.000`, `0.100`, `0.200`, `0.300`.
O separador de colunas e virgula, com ponto decimal. A corrente em amperes fica
vazia quando nao houver calibracao valida; o ADC continua sendo gravado.

Foram adicionados testes em `tests/test_csv_recorder.py`. A interface foi testada
com serial simulada, incluindo inicio/parada, arquivos, intervalo e fechamento
na desconexao. Nao foi acionado o motor real para testar essa funcionalidade.

## 22. Plotar as respostas da planta a partir do CSV

Foi criado [plot_csv.py](dashboard/plot_csv.py), com Matplotlib, para visualizar
os sinais de um ensaio no formato usado em sistemas de controle:

| Grafico | Coluna do CSV | Unidade e interpretacao |
|---|---|---|
| PWM por tempo | `pwm_enviado` e `pwm_aplicado` | 0 a 255; entrada manipulada |
| Rotacao por tempo | `velocidade_rpm` | RPM; resposta mecanica |
| Corrente por tempo | `corrente_a` | A; resposta eletrica |

Os tres graficos compartilham o eixo `tempo_s`. Assim, a mudanca do comando PWM
pode ser comparada com a resposta de velocidade e de corrente no mesmo instante.
O programa desenha o PWM em degraus e os dados dos sensores com suas amostras.
Nao existe referencia de RPM nesta versao do controle manual; ela nao e criada
artificialmente no grafico.

Para reproduzir manualmente:

1. Instale Matplotlib no ambiente Python: `python -m pip install -r dashboard/requirements-plot.txt`.
2. Leia o arquivo com `csv.DictReader`, verificando os nomes das cinco colunas.
3. Converta os campos numericos em `float` e confira se sao finitos.
4. Verifique se o tempo e crescente e se os dois campos PWM estao entre 0 e 255.
5. Trate corrente vazia como dado ausente, sem transformar isso em corrente zero.
6. Separe as series em listas: tempo, PWM enviado, PWM aplicado, RPM e corrente.
7. Use `plt.subplots(3, 1, sharex=True)` para alinhar os graficos no mesmo tempo.
8. Desenhe o PWM com `step(..., where='post')` e os sensores com `plot()`.
9. Configure os nomes e unidades nos eixos; use uma grade discreta para leitura.
10. Use `plt.show()` para visualizar e `figure.savefig()` para exportar.

Na raiz do projeto:

```bash
# Selecionar o CSV em uma janela.
python dashboard/plot_csv.py

# Abrir diretamente um arquivo que ja foi gravado.
python dashboard/plot_csv.py dados/ensaio.csv

# Visualizar e salvar em PNG.
python dashboard/plot_csv.py dados/ensaio.csv --salvar dados/ensaio.png

# Exportar sem interface grafica.
python dashboard/plot_csv.py dados/ensaio.csv --salvar dados/ensaio.png --sem-janela
```

`dados/ensaio.csv` e um exemplo de caminho: substitua pelo arquivo real. A opcao
`--salvar` tambem aceita extensoes PDF e SVG. A dependência de Matplotlib fica em
`requirements-plot.txt`, separada das dependencias necessarias ao painel.

O script preserva os tempos reais e interrompe a linha em falhas maiores que
0,15 s. Nao aplica filtros nem ajusta um modelo matematico. Sem corrente
calibrada no CSV, mostra a ausencia desses dados, em vez de presumir uma escala.

Foram adicionados testes de leitura e validacao em `tests/test_plot_csv.py`.
A exportacao da figura foi conferida com um CSV temporario de dados simulados,
sem acessar a serial ou acionar o motor. Esses dados foram usados apenas para
validar o script; nao representam o comportamento medido do motor do projeto.


## 23. Ensaios reais, rampa, patamares de 5 s e modelo local

A sessao de pesquisa foi registrada no [relatorio de ensaios ativos](docs/pesquisa/ensaios_ativos_20261114/RELATORIO_ENSAIOS_MOTOR.md).
Ele inclui os 12 CSVs, logs, metadados, graficos, um print do painel em reproducao,
limites usados, comparacao dos sentidos e as equacoes do modelo local obtido.

Naquela sessao a versao de pesquisa usava telemetria de 10 ms, mas o painel
exportava a cada 100 ms. O roteiro `research_run.py` preservou todas as amostras.
A correcao posterior da secao 25 faz o painel tambem preservar todas elas.
Nao confunda o modelo local PWM/RPM com constantes fisicas intrinsecas do motor.
O estado final da placa e seus limites estao descritos no relatorio.


## 24. Corrigir o sinal sem inverter a ponte e liberar PWM completo

Consulte [CORRECAO_PWM_E_SENTIDO.md](docs/CORRECAO_PWM_E_SENTIDO.md) para as
alteracoes posteriores aos ensaios. O sentido fisico validado usa IN1 alto/IN2
baixo; o sinal e corrigido por `ENCODER_SIGN=-1`. O firmware normal atual permite
0..255 e anuncia o limite ao painel por STATUS. O modo de pesquisa e separado.
O documento inclui os comandos para compilar/gravar, verificacoes e o estado
atual, sem alterar os CSVs historicos.


## 25. Preservar a amostragem de 10 ms e ampliar o transitorio

O procedimento completo esta em [AMOSTRAGEM_E_TRANSITORIO.md](docs/AMOSTRAGEM_E_TRANSITORIO.md),
com um grafico de dados reais e as verificacoes executadas.

Para refazer: em `dashboard/csv_recorder.py`, retire a selecao obrigatoria de
100 ms e grave cada amostra recebida com seu instante real. O padrao atual e
`interval_ms=None`; valores inteiros permitem decimacao explicita em ferramentas
antigas. Acrescente `intervalo_amostra_ms` e `encoder_delta` ao cabecalho e a linha.
Nao preencha falhas com amostras inventadas. Em `app.py`, indique a taxa anunciada
pelo firmware e mantenha a gravacao dentro do processamento de cada linha serial.

Em `plot_csv.py`, detecte o intervalo predominante pelos tempos do CSV para
interromper curvas nas lacunas. Localize mudancas de `pwm_aplicado`, recorte as
amostras ao redor da mudanca e subtraia o instante dessa amostra do eixo de tempo.
O argumento `--degrau 2 --antes 0.2 --depois 0.8` exibe um desses recortes.
O firmware atual ja usa `SAMPLE_PERIOD_MS=10UL`; esta correcao nao exige regravacao.
Reinicie o painel e grave um CSV novo: arquivos antigos de 100 ms nao recuperam
os pontos descartados. Esta secao substitui os intervalos antigos descritos
nas secoes de implementacao inicial do CSV e dos graficos.


## 26. Adicionar o grafico em tempo real

O modulo `dashboard/live_plot.py` separa o historico (`LiveSamples`) da janela
Tkinter com Matplotlib (`LivePlot`). Instale `matplotlib` junto com `pyserial`
pelo arquivo `dashboard/requirements.txt`.

Em `app.py`, crie o historico ao iniciar o painel. Dentro de
`process_telemetry_line()`, depois de registrar a amostra no CSV, acrescente
seu tempo, PWM enviado/aplicado, RPM e corrente no historico. Use a calibracao
fixada no gravador enquanto ele estiver ativo. A funcao
`read_current_calibration()` e compartilhada para manter a mesma conversao.

Adicione o botao que abre a janela com tres eixos e uma barra de zoom. Um
`after(100, ...)` atualiza as curvas usando todos os pontos da janela temporal;
nao desenhe a cada linha da serial. Mantenha a coleta independente da pausa
da visualizacao. Ao comecar um CSV, limpe o historico para alinhar os tempos.
Fechar a janela cancela seu temporizador; fechar o painel tambem fecha a janela.

O [registro de amostragem](docs/AMOSTRAGEM_E_TRANSITORIO.md#visualizacao-em-tempo-real-no-painel)
inclui o print do teste com dados simulados e a comparacao numerica com o CSV.


## 27. Sobrepor RPM e PWM com unidades independentes

Em `dashboard/live_plot.py` e `dashboard/plot_csv.py`, crie apenas dois paineis
verticais com tempo compartilhado. Use o painel superior para RPM e crie nele
um segundo eixo com `pwm_axis = rpm_axis.twinx()`. Desenhe os dois PWM nesse eixo
direito, mantendo sua escala de 0 a 255, e a rotacao no eixo esquerdo. A corrente
permanece no painel inferior. Combine as tres linhas na legenda e identifique
unidades e cores dos eixos para evitar confusao entre as escalas.

Na atualizacao ao vivo, ajuste automaticamente a escala de RPM e corrente,
preservando a escala fixa de PWM. O historico, a conversao de corrente, a
resolucao temporal e a gravacao CSV continuam com o mesmo funcionamento.
O [registro de amostragem](docs/AMOSTRAGEM_E_TRANSITORIO.md#rpm-e-pwm-sobrepostos)
mostra a figura exportada e as verificacoes. Quando implementar PID, acrescente
a referencia de RPM ao eixo esquerdo para comparar referencia e velocidade.
