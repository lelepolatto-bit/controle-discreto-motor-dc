# Firmware Arduino Nano

O código original ativo é C para AVR Libc. [platformio.ini](platformio.ini) declara ambientes para os dois bootloaders de Nano. O programa inicia com o motor desabilitado.

| Etapa | Implementação |
| --- | --- |
| Inicialização | [main.c](src/main.c) configura relógio, UART, motor, sensores e LED. A pinagem está em [pins.h](include/pins.h). |
| PWM e parada | [motor.c](src/motor.c) configura Timer0 em Fast PWM e aplica o valor em OC0B. PWM zero desabilita a ponte. [control.c](src/control.c) trata o timeout de 1 s. |
| Encoder e ADC | [sensors.c](src/sensors.c) lê os estados A/B pelas interrupções externas e faz a média arredondada de oito conversões do ADC. |
| MPU | [mpu6050.c](src/mpu6050.c) configura I²C e tenta ler 14 bytes de aceleração, temperatura e giro. O firmware marca falhas e o painel mantém as lacunas. |
| Protocolo | [uart.c](src/uart.c), [main.c](src/main.c) e [command.c](src/command.c) leem comandos por linha e enviam as amostras no formato documentado. |

## PWM e posição

O Timer0 a 16 MHz, prescaler 64 e 256 estados produz aproximadamente $16\,000\,000/(64\times256)=976{,}56$ Hz. Para interpretar o acionamento, o ciclo de trabalho nominal é $D\simeq u/255$ e a aproximação ideal é $V_{méd}\simeq D V_{barramento}$. Em contexto experimental, use a reta de tensão medida no motor. As quedas na ponte, na fonte e nos condutores e a dinâmica da corrente limitam a aproximação.

A sequência A/B resolve o sentido da quadratura, acumulando $N$ com sinal. O firmware transmite contagem e incremento. O painel calcula $\theta=360^\circ (N\bmod CPR)/CPR$ e $\mathrm{RPM}=60000\Delta N/(CPR\Delta t_{ms})$. Use $2\pi\mathrm{RPM}/60$ para rad/s. A aquisição posiciona o zero ao iniciar. O firmware usa 1440, e o cálculo histórico de RPM/ângulo da campanha de 30/11 usa 1432 pela verificação de uma volta marcada na saída.

## Corrente

No painel, $V_{out}=ADC\,V_{ref}/1023$ e $I=(V_{out}-V_0)/S$. Os valores iniciais (5,0 V, 2,510 V e 0,100 V/A) são provisórios. Foi ajustado com multímetro $I=0{,}0401\,\Delta ADC+0{,}045\ \mathrm A$, com $\Delta ADC$ em relação à leitura sem corrente. A regressão experimental, usada na análise, tem inclinação em A por contagem e intercepto em A. Para comparar com ela, confira zero, referência, polaridade e a faixa experimental com a bancada de interesse. O ADC enviado pelo Nano preserva o caminho para reprocessamento.

[Conexões](../hardware/README.md) · [Quadros seriais](../docs/protocolo-serial.md) · [Compilação e montagem](../docs/reproducao.md)
