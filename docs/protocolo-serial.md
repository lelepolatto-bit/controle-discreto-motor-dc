# Integração do dashboard com o Nano

Na versão da captura de 07/12/2026, USB-serial opera a **500000 baud, ASCII, 8 bits, sem paridade e 1 bit de parada (8N1)**. Cada quadro termina em LF. O receptor do firmware descarta CR. As fontes são [main.c](../firmware/src/main.c), [command.c](../firmware/src/command.c), [uart.c](../firmware/src/uart.c) e [protocol.py](../dashboard/protocol.py).

```mermaid
sequenceDiagram
    actor O as Operador
    participant P as Dashboard
    participant N as Arduino Nano
    participant M as BTS7960 e motor
    participant S as Encoder, ACS712 e MPU
    O->>P: Seleciona PWM e inicia
    P->>N: PWM pela serial USB
    N->>N: Interpreta e valida o comando
    N->>M: Aplica PWM e habilita a ponte
    M->>S: Movimento e corrente
    S->>N: Pulsos, ADC e I²C
    N->>N: Acumula e prepara amostras
    N-->>P: MOTOR e VIB pela USB
    P-->>O: Medições e gráficos
    P->>P: Escreve CSV e eventos durante a gravação
```

| PC → Nano | Efeito |
| --- | --- |
| `PWM,127` | Exemplo de comando. Aceita inteiros decimais entre 0 e 255 inclusive. PWM zero desabilita o acionamento. |
| `STOP` | Comanda PWM zero e desabilita a ponte. |
| `PING` | Atualiza a indicação de conexão. O contador de segurança do PWM continua independente. |
| `DISCONNECT` | Interrompe o acionamento e apaga o LED de conexão. |
| `DIAG` | Interrompe o acionamento e responde com `ENCODER`. |
| `MPUDIAG` | Interrompe o acionamento e executa diagnóstico I²C do MPU. |

Quadros enviados na ordem implementada. Identificadores do MPU são inteiros na linha.

```text
MOTOR,4,tempo_ms,intervalo_ms,contagem,delta,adc,pwm,cpr,mpu_ok,ax,ay,az,temp,gx,gy,gz,mpu_id
VIB,2,tempo_ms,sequencia,mpu_ok,ax,ay,az,temp,gx,gy,gz,mpu_id
ENCODER,nível_A,nível_B,bordas_A,bordas_B,transições_inválidas,pullup_A,pullup_B
MPUDIAG,velocidade_kHz,endereço,leitura_ok,identidade,níveis_SDA_SCL
```

- **MOTOR** chega nominalmente a cada 50 ms. O tempo e o intervalo são em ms, posição e incremento são contagens assinadas, ADC usa 0–1023, PWM usa 0–255 e CPR é contagens por volta. Os campos MPU representam o último estado amostrado.
- **VIB** é tentado a cada 2 ms. A sequência ajuda a detectar perdas. Nos dois quadros, `mpu_ok` sinaliza validade e os canais são inteiros brutos de 16 bits. Aceleração converte por 4096 contagens/g e giro por 131 contagens/(°/s). Temperatura em °C vale `temp/340 + 36.53` para ID 0x68 ou `temp/333.87 + 21` para ID 0x70.
- **ENCODER** reporta níveis lógicos, número de bordas por canal, transições inválidas e estado dos pull-ups. **MPUDIAG** reporta tentativas para 0x68 e 0x69 a 400 e 100 kHz. Os dois bits finais representam os níveis de SDA e SCL. A implementação do diagnóstico está em [mpu6050.c](../firmware/src/mpu6050.c).

A telemetria informa o PWM aplicado e funciona como retorno de estado. Comando inválido ou erro UART desliga a ponte. Em movimento, a ausência de renovação do comando por 1 s aciona o timeout do firmware. No painel, ausência de telemetria por 1 s solicita parada. Interromper a alimentação de potência continua sendo o meio de corte físico.

## Compatibilidade histórica

O painel decodifica `MOTOR,1` (apenas os sete campos até CPR), `MOTOR,2` e `MOTOR,3` (incluem o MPU sem campo de identidade), além de `MOTOR,4`. Em `MOTOR,2`, aceleração é dividida por 16384. `VIB,1` termina em `gz` e é interpretado com identidade 0x68. A campanha de 30/11 registrou `MOTOR,1` a 115200 baud. A velocidade serial faz parte da configuração do firmware e do programa de aquisição. Use a versão correspondente ao equipamento. [Versões históricas](../legacy/README.md)
