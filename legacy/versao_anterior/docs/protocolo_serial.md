# Protocolo serial v2

USB serial: 115200 baud, 8N1. Mensagens terminadas por `\n`; CRLF aceito no Nano.
Nano → PC: JSON por linha. PC → Nano: comandos ASCII pequenos, com parser estrito.
Buffers do Nano: RX 64 bytes, TX 512 bytes; comando até 39 caracteres.

## Identificação (uma vez por segundo)

```json
{"type":"hello","device":"motor_controle","protocol":2,"pwm_max":255,"ramp_ms":5000,"sample_ms":20}
```

O monitor abre candidatas Arduino/CH340/FTDI, mas tambem permite selecao manual.
Exibe dados validos mesmo quando a primeira mensagem `hello` foi perdida durante
a abertura. Parametros como periodo de amostragem sao informativos e nao precisam
ser identicos aos valores padrao. A recepcao de telemetria e independente dos comandos e nao fecha a porta por
silencio. O controle manual exige hello v2 e ACKs, e para ao perder telemetria.

## Comandos e confirmação

Estes comandos sao utilizados pela barra manual do app apos identificar o firmware v2. IDs de 1 a 65535, decimais; nenhuma unidade ou sinal no numero.

```text
ARM 1
SET 2 75
PING 3
STOP 4
```

| Comando | Efeito |
|---|---|
| ARM id | Habilita em zero, limpa falha e reinicia timeout de 1000 ms |
| SET id percentual | Aceita inteiro 0–100 somente se habilitado; aplica limite e rampa no Nano |
| PING id | Renova timeout somente se já habilitado; nunca rearma |
| STOP id | PWM zero, IN1/IN2 baixos, desabilitado; independe da rampa |

SET e ARM também renovam o timeout. Um cliente de controle deve esperar ACK do ARM
antes de enviar o primeiro SET e renovar o timeout enquanto houver acionamento.
Não há comando PID, direção reversa ou alteração remota do limite de PWM.

```json
{"type":"ack","id":2,"ok":1,"code":"set"}
{"type":"ack","id":2,"ok":0,"code":"disarmed"}
```

Códigos: `armed`, `set`, `pong`, `stopped`, `disarmed`, `invalid`. Comando inválido
não renova o timeout. Falha de enquadramento UART, overrun, RX cheio ou linha
excessiva corta PWM e descarta a linha afetada. O app aguarda ACK do ARM antes do primeiro SET, limita SET a 10 Hz e envia PING
a cada 200 ms. ACK ausente por 800 ms ou telemetria ausente por 500 ms solicita
STOP e desabilita novos comandos de movimento. O fluxo de telemetria fica aberto. IDs correlacionam respostas;
o firmware não faz deduplicação (um novo ARM sempre reinicia em zero).

## Dados (nominalmente a cada 20 ms)

```json
{"type":"data","seq":10,"t":200,"dt":20,"enc":480,"de":48,"adc":532,"lo":530,"hi":534,"n":192,"pwm":60,"ref":50,"on":1,"fault":0,"ee":0,"drop":0,"late":0}
```

| Campo | Significado |
|---|---|
| seq | Número da janela desde boot; uint32 com wrap |
| t | Tempo do Nano em ms; uint32 com wrap em cerca de 49,7 dias |
| dt | Intervalo efetivo desde a janela anterior, em ms |
| enc | Contagem acumulada x4, sinal conforme ordem A/B; int32 com wrap |
| de | Diferença de contagens na janela (inclusive se uma linha anterior se perdeu) |
| adc | Média arredondada das leituras ADC de 10 bits na janela |
| lo / hi | Menor/maior ADC observado na janela |
| n | Número de conversões acumuladas; zero significa ausência de amostras |
| pwm | PWM efetivamente aplicado em 0–255, divisor 255 |
| ref | Último comando percentual aceito, em 0–100 |
| on | 1 habilitado, 0 desabilitado |
| fault | 0 nenhuma; 1 timeout de comando; 2 falha de recepção serial |
| ee | Transições inválidas acumuladas do encoder |
| drop | Linhas de saída descartadas por fila cheia/tamanho insuficiente |
| late | Janelas que excederam o intervalo nominal |

O app usa `de/dt` para velocidade, não o tempo de chegada USB. Timestamp, encoder,
PWM e janela ADC são capturados sequencialmente no laço, com pequena defasagem;
não são medições simultâneas de hardware. As conversões ADC intermediárias não
são transmitidas individualmente. `seq` permite identificar lacunas, enquanto
`drop` inclui também perdas de ACK/hello.

## Compatibilidade com o firmware antigo da placa

Foi observado em `/dev/ttyUSB0`, a 115200 baud:

```text
g = rampa 0-120 em 5 s | p = parar
tempo_ms,acs_adc,acs_volts,encoder_contagem,pwm
100,0.1,0.000,1,0
```

O monitor reconhece o banner/cabecalho e aceita as cinco colunas numericas,
inclusive ADC decimal. Nao transmite `g` nem `p`. O intervalo e a diferenca do
encoder sao calculados entre linhas consecutivas; a primeira amostra nao tem
velocidade. Campos ausentes nao sao inventados. O formato de transporte separado
por virgulas nao implica gravacao CSV: essa funcionalidade foi removida.
