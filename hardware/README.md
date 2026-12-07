# Montagem eletrônica

A configuração mais recente combina Arduino Nano de 16 MHz, BTS7960/IBT-2, Maxon RE40 12 V com GP52C, encoder incremental NPN em quadratura, ACS712-20A e MPU6050. A pinagem abaixo vem de [pins.h](../firmware/include/pins.h), [motor.c](../firmware/src/motor.c), [sensors.c](../firmware/src/sensors.c) e [mpu6050.c](../firmware/src/mpu6050.c). O [registro de bancada](../results/relatorios/bancada/registro_bancada.md) descreve as ligações informadas para a montagem física.

```mermaid
flowchart LR
  PC["PC / dashboard"] <-->|"USB serial"| N["Nano"]
  S["Fonte CC com limitação e corte físico"] -->|"B+ / B−"| H["BTS7960"]
  N -->|"D5 RPWM, D6 LPWM, D8 R_EN, D9 L_EN"| H
  H -->|"saída de potência"| CS["Bornes ACS712 em série"]
  CS --> M["Motorredutor"]
  H -->|"outro fio da ponte"| M
  M -->|"rotação"| E["Encoder"]
  E -->|"D2 A e D3 B"| N
  CS -->|"OUT em A0"| N
  I["MPU6050"] <-->|"A4 SDA, A5 SCL"| N
  V["Alimentação lógica conforme os módulos"] --> H & E & CS & I
  G["GND comum da lógica e da fonte"] --- N & H & E & CS & I
```

O diagrama mostra o caminho funcional. A corrente de armadura passa pela saída da ponte e por um dos bornes em série do ACS712. O pino OUT do sensor fornece uma tensão para o ADC. Faça o retorno de potência chegar à fonte por condutores adequados e evite encaminhá-lo pelo aterramento fino dos sensores. O GND comum fornece a referência dos sinais. A tensão do barramento, sua queda e a tensão nos terminais do motor são pontos de medição distintos.

| Sinal | Pino / terminal | Ligação |
| --- | --- | --- |
| RPWM | D5 / PD5 / OC0B | PWM no sentido fixado pelo firmware |
| LPWM | D6 / PD6 | Mantido baixo no acionamento atual |
| R_EN e L_EN | D8 / PB0 e D9 / PB1 | Habilitação ativa em nível alto durante movimento |
| Canal A e B | D2 / INT0 e D3 / INT1 | Entradas com pull-ups a 5 V no Nano, comum ao GND do encoder |
| ACS712 OUT | A0 / ADC0 | Saída analógica, VCC a 5 V e GND comum |
| SDA / SCL | A4 / A5 | TWI 400 kHz, pull-ups a 3,3 V previstos no código, conferir a interface do módulo |
| LED de conexão | D13 / PB5 | LED integrado do Nano |
| UART | D0 RX e D1 TX internamente para USB-serial | 500000 baud, 8N1 |
| Potência BTS7960 | B+ e B−; saídas para motor | Fonte externa com corte físico e limitação de corrente |

Confirme as tensões de alimentação do encoder e do breakout MPU pelo modelo físico antes de energizar. A previsão de firmware para o MPU é a interface I²C com níveis de 3,3 V. Registre a versão do breakout, a alimentação e a orientação dos eixos no ensaio. A referência 148866 e a relação aproximada de 6:1 vêm da documentação do projeto. A identificação por foto da etiqueta e a relação exata do redutor seguem pendentes.

## PCB preliminar

O [projeto KiCad preliminar](pcb-preliminar/README.md) inclui placa, esquemático, desenhos e tabelas para a arquitetura Arduino Nano + L298N. Seu uso é histórico. A configuração BTS7960 encontra-se no diagrama e nas fontes acima. A fabricação ou utilização da PCB preliminar na bancada e uma PCB final para BTS7960 carecem de comprovação no acervo.
