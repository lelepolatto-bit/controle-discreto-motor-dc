# Arduino Nano — firmware e monitor de telemetria

O app Python oferece **telemetria e controle manual por barra de 0 a 100%**,
sem CSV ou PID. Ele lê os dados que o Nano já transmite em
115200 baud / 8N1 e mostra encoder, velocidade em contagens/s, ADC, tensão do
sensor, PWM e estado quando disponível.

## Abrir o app

A partir de `controle_discreto/`:

```bash
cd dashboard
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

No Windows, ative com `.venv\Scripts\activate`. No Debian/Ubuntu, Tkinter vem
no pacote `python3-tk`.

O app tenta conectar automaticamente ao Arduino/CH340/FTDI. Também é possível
selecionar ou digitar a porta e clicar em **Conectar**. A placa encontrada neste
ambiente foi `/dev/ttyUSB0`. Feche outros monitores seriais para evitar disputa
pela porta. Ao abrir, o Nano pode reiniciar: aguarde até 8 segundos pelo bootloader.

## Controlar o motor

1. Aguarde o reconhecimento do firmware C v2 e a confirmação de motor parado.
2. Selecione o percentual na barra e clique em **Habilitar**.
3. Enquanto habilitado, mover a barra atualiza a referência no Nano.
4. **PARAR** corta PWM e desabilita o motor, sem aguardar a rampa.

100% na barra significa **255/255 de PWM**, não 100% de RPM. A rampa de zero até
esse limite dura 5 s. O Nano executa a rampa; o PC envia apenas a referência.
ARM precisa ser confirmado antes do primeiro SET. A referência é enviada no
máximo a cada 100 ms, e PING a cada 200 ms enquanto habilitado. Perda de dados ou
ACK solicita parada; o timeout de 1 s do firmware também corta PWM. Conectar ou
reconectar nunca inicia movimento. A telemetria continua independente dos ACKs.

O Nano conectado em `/dev/ttyUSB0` foi atualizado para o firmware C v2 usando
**bootloader novo (`nano_novo`)**. Antes da gravação, sua Flash anterior foi salva
em [backup HEX](firmware/backups/nano_antes_slider_20261113.hex).
A comunicação ARM/SET/STOP foi conferida na placa com **PWM zero**.

O firmware antigo continua aceito para telemetria, mas sua barra fica desabilitada:
os comandos `g` e `p` observados não permitem selecionar um percentual arbitrário.

## Correção da comunicação

A placa conectada estava executando um firmware antigo com este formato:

```text
tempo_ms,acs_adc,acs_volts,encoder_contagem,pwm
100,0.1,0.000,1,0
```

O app anterior esperava JSON v2. O monitor atual aceita **ambos os formatos**:

- Firmware antigo: cinco valores separados por vírgula, com ADC decimal.
  A tensão é a informada pela placa. A velocidade em contagens/s é calculada
  entre amostras; RPM não é presumido porque a decodificação antiga não foi confirmada.
- Firmware C deste projeto: mensagens `hello`, `data` e `ack` JSON v2.
  RPM usa 360 PPR por canal × 4 = 1440 contagens/volta. A tensão do sensor é
  estimada a partir do ADC com AVcc nominal de 5 V.

O formato com vírgulas é apenas o transporte serial do firmware antigo; **nenhum
arquivo CSV é criado**. O app envia ARM/SET/PING/STOP somente após identificar
o firmware v2. Não envia comandos de movimento ao firmware antigo.

Linhas parciais são acumuladas até `\n`; dados inválidos são contados e a próxima
linha continua sendo processada. A telemetria não depende de ACK nem de receber `hello`
antes dos dados válidos; o controle do motor exige identificação e confirmações. Silêncio não fecha/reabre a porta continuamente. Erro de
USB permite reconexão automática; desconectar manualmente pausa essa função.
A tela mostra a última linha recebida e erros de abertura/decodificação para diagnóstico.

## Firmware C puro

Projeto AVR Libc (`<avr/io.h>`) sem framework Arduino, para Nano ATmega328P de
16 MHz / 5 V. O monitor é compatível com esse firmware, mas não é necessário
regravar a placa apenas para visualizar a telemetria antiga.

| Função | Nano | AVR |
|---|---|---|
| ENA / PWM | D5 | PD5 / OC0B |
| IN1 | D8 | PB0 |
| IN2 | D9 | PB1 |
| Sensor analógico | A0 | PC0 / ADC0 |
| Encoder A | D2 | PD2 / INT0 |
| Encoder B | D3 | PD3 / INT1 |

Timer0 gera PWM de aproximadamente 976,6 Hz. Timer1 mantém o tick de 1 ms.
O firmware oferece PWM máximo 255/255, rampa de 5 s, timeout serial de 1 s e
comandos manuais documentados no [protocolo](docs/protocolo_serial.md). O app utiliza esses comandos para a barra manual. PID não implementado.

O encoder usa quadratura x4. ADC em free running, cerca de 9,6 kS/s, com resumo
por janela de 20 ms: média arredondada, mínimo, máximo e quantidade de conversões.
Os contadores de qualidade ajudam a identificar atrasos/perdas.

Para compilar/gravar, a partir de `controle_discreto/`:

```bash
cd firmware
~/.platformio/penv/bin/pio run -e nano_novo
~/.platformio/penv/bin/pio run -e nano_novo -t upload --upload-port /dev/ttyUSB0
```

Use `-e nanoatmega328` para placas com bootloader antigo. Ajuste a porta e feche o monitor antes
do upload. Pode usar `pio` se o executável do PATH estiver funcionando; neste
ambiente `/usr/bin/pio` apresentou erro `resultcallback`.

## Medições e hardware

O sensor foi informado como **2 A**, sem modelo/sensibilidade confirmados: o app
mostra ADC e volts, sem presumir ampères. A faixa de 2 A não cobre os 6 A nominais
citados para o RE40. O limite de PWM não é limite de corrente; não há proteção de
sobrecorrente implementada. Use driver dimensionado para o motor; o L298N citado
é insuficiente para os 6 A informados.

Mantenha GND comum e encoder compatível com níveis de 5 V. O caminho informado
+12 V → sensor → alimentação do driver mede corrente de entrada do driver, não
necessariamente corrente de armadura durante a recirculação do PWM.
Veja [as notas de medição](docs/medicoes.md).

## Testes

A partir de `controle_discreto/`:

```bash
python3 -m unittest discover -s tests -v
gcc -std=c11 -Wall -Wextra -Werror -I firmware/include tests/test_control.c firmware/src/control.c firmware/src/command.c -o /tmp/motor_controle_tests
/tmp/motor_controle_tests
```

Os testes Python cobrem ambos os formatos, fragmentação, linhas inválidas,
reconexão e transporte pyserial em uma porta virtual POSIX. Testes da interface
precisam de `DISPLAY` ou Xvfb. Os testes também cobrem habilitação, referência, heartbeat, parada e timeout.
