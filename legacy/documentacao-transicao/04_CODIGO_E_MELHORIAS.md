# Como o firmware funciona e possíveis melhorias posteriores

## Versão ativa — não modificar antes de gravar

O código original está em `motor_controle/controle_discreto/firmware` e `dashboard`.

| Arquivo | Função |
|---|---|
| `firmware/platformio.ini` | Ambientes de compilação Nano bootloader antigo/novo, AVR Libc |
| `firmware/include/pins.h` | Pinos em registradores AVR |
| `firmware/include/config.h` | baud, amostragem, timeout, pull-ups e CPR |
| `firmware/src/main.c` | inicialização, comandos, telemetria e loop |
| `firmware/src/motor.c` | Timer0 PWM ~977 Hz, sentido fixo e parada |
| `firmware/src/sensors.c` | INT0/INT1 quadratura x4, diagnósticos e ADC |
| `firmware/src/control.c`, `command.c` | PWM manual e tratamento de comandos/timeout |
| `firmware/src/timebase.c` | Tick de 1 ms por Timer1 |
| `firmware/src/uart.c` | UART e buffers |
| `firmware/src/connection_led.c` | LED de conexão |
| `dashboard/app.py` | interface gráfica Tkinter |
| `dashboard/protocol.py` | protocolo e conversões |
| `dashboard/csv_recorder.py`, `live_plot.py`, `plot_csv.py` | dados e gráficos |
| `tests/` | testes automáticos |
| `versao_anterior/` | código legado (NÃO é a versão ativa) |
| `dados/` | medições e modelagem anteriores; verificar validade de cada conjunto |

**Comportamento confirmado pelo código:** PWM 0..255, sentido único IN1=1/IN2=0, coleta ADC e contagens do encoder, envio Serial e timeout de comunicação. **Não há PID**, nem referência de RPM ou controle de posição; as medições são apenas observadas no painel. O algoritmo não utiliza relação 6:1; aplicação deve ser decidida após confirmar onde está o encoder.

## Limites de medição e matemática

- Grau do eixo do encoder (relativo à inicialização): `(count % CPR)*360/CPR`.
- RPM do eixo medido: `delta_count*60000/(delta_ms*CPR)`.
- Se encoder está no motor e redução 6:1 real, `rpm_saida=rpm_motor/6` e `graus_saida_relativos=contagens*360/(1440*6)`; ignorar folga/reversão para aproximação ideal.
- ADC mede tensão do ACS712; não mede a tensão do motor. Amostragem média de 8 leituras não captura picos de partida.
- Sensor e código não implementam corte por excesso de corrente.
- O L298N limita as possibilidades de acionamento com potência: confirmar limites com part number do motor e carga.

## Melhoria sugerida — depois da primeira gravação

1. Verificar/certificar ligação elétrica e segurança e registrar versão de firmware da bancada.
2. Verificar resolução real do encoder e eixo de instalação; confrontar redução indicada de 6 com documentação/ensaio.
3. Calibrar ACS712-20A em zero e corrente conhecida; validar sinal/ruído e comparar com instrumento confiável.
4. Coletar experimentos reprodutíveis PWM x RPM x corrente, com carga e condições registradas; revisar datasets existentes sem presumir que todos foram obtidos com mesma montagem.
5. Implementar saturações/proteções físicas e de software apropriadas e estratégias de falha segura, se hardware permitir.
6. Identificar modelo discreto da planta a partir dos experimentos e escolher amostragem considerando dinâmica/ruído.
7. Projetar PID discreto/PI, anti-windup, limites, referência e testes em malha fechada somente após o sistema estar validado.
8. Avaliar filtro de velocidade e resolução a baixas rotações; telemetria mais robusta e registro de versão.

**Regra de continuidade:** não reescrever firmware original, não assumir que o motor suporta L298N em potência nominal, não declarar PID já implementado, não inventar sensor de tensão.
