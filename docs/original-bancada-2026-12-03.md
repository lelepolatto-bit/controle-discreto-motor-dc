# Controle simples de motor DC — Arduino Nano

O [guia histórico de reconstrução](GUIA_PARA_REFAZER_MANUALMENTE.md) descreve
a montagem de 14/11/2026 com L298N. Use a pinagem abaixo e o
[registro de bancada](relatorios/registro_bancada.md) para a configuração atual.

Firmware em **C puro / AVR Libc**, para ATmega328P de 16 MHz, e painel Python
Tkinter. O painel envia PWM direto de 0 a 255. **Sem PID, rampa ou controle de
RPM.** Direção fixa: RPWM recebe PWM e LPWM fica baixo durante o acionamento.

A implementação anterior está preservada em `versao_anterior/`, incluindo
firmware, painel, documentação e testes. Os arquivos ativos usam um protocolo
novo e devem ser usados juntos; o painel simples exige o firmware simples.

## Pinos preservados

As macros de pinagem estao em `firmware/include/pins.h`: `BTS7960_*`, `ENCODER_*` e `CURRENT_SENSOR_*`.
`motor.c` e `sensors.c` usam essas definicoes para configurar e acessar os pinos.
RPWM usa D5 (Timer0 / OC0B), e o encoder em D2/D3 (INT0/INT1).
Mudar esses pinos exige adaptar tambem os perifericos correspondentes.


| Função | Nano | AVR |
|---|---|---|
| RPWM do BTS7960 | D5 | PD5 / OC0B |
| LPWM do BTS7960 | D6 | PD6 |
| R_EN do BTS7960 | D8 | PB0 |
| L_EN do BTS7960 | D9 | PB1 |
| LED L (conexão) | D13 | PB5 |
| Encoder A (branco) | D2 | PD2 / INT0 |
| Encoder B (verde) | D3 | PD3 / INT1 |
| Saída analógica do sensor de corrente | A0 | PC0 / ADC0 |

PWM de aproximadamente 977 Hz no Timer0. Timer1 fornece o relógio de 1 ms e
corta o PWM após 1 segundo sem renovar o comando. GND comum entre Nano, sensor,
encoder e driver; entradas do Nano devem respeitar sua alimentação de 5 V.
O motor é alimentado pelo driver, dimensionado para sua corrente.

## Compilar e gravar

Na pasta `controle_discreto`:

```bash
cd firmware
~/.platformio/penv/bin/pio run -e nano_novo
~/.platformio/penv/bin/pio run -e nano_novo -t upload --upload-port /dev/ttyUSB0
```

Ajuste a porta. Use `nanoatmega328` no lugar de `nano_novo` para bootloader antigo.
Feche o painel e outros monitores seriais antes de gravar. Compilar não grava a
placa. O firmware atualizado foi gravado e verificado em `/dev/ttyUSB0` com
o ambiente `nano_novo` em 14/11/2026.

## Abrir o painel

```bash
cd dashboard
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

Tkinter deve estar instalado; no Debian/Ubuntu, pacote `python3-tk`.
Selecione ou digite a porta serial e clique em **Conectar**. Aguarde os dados
aparecerem: abrir a porta pode reiniciar o Nano. Ajuste o PWM e clique em
**Iniciar**. Enquanto ativo, a barra altera o PWM diretamente, sem rampa.
**PARAR** zera a barra e envia parada imediatamente. Desconectar ou fechar o
painel também solicita parada. Abrir ou reconectar nunca inicia o motor.

O painel repete o comando a cada 200 ms. Se a telemetria ficar ausente por 1 s,
solicita parada e exige novo clique em Iniciar. Se o programa fechar abruptamente
ou o USB cair, o timeout do firmware zera PWM em até 1 s após o último comando.
Ao parar, RPWM, LPWM e os dois enables ficam baixos; isso não garante parada mecânica imediata.

## LED L: estado da conexao

O LED L integrado ao Nano (D13 / PB5) acende ao receber comandos validos do
painel. Com o motor parado, o painel envia `PING` a cada 200 ms enquanto recebe
telemetria recente; em movimento, os comandos PWM mantem a indicacao acesa.
**PARAR** interrompe o motor e mantem a indicacao de conexao.

Ao desconectar ou fechar o painel, `DISCONNECT` zera o PWM e apaga o LED.
Se o USB cair ou o programa encerrar abruptamente, o LED apaga apos 1 s sem
comandos. `PING` nao altera o PWM nem renova seu timeout. O LED inicia apagado
no firmware; o bootloader pode piscar esse LED durante o reset/upload.
A pinagem esta nas macros `CONNECTION_LED_*` de `pins.h`.

## Encoder, ângulo e RPM

O encoder possui saidas **NPN open collector**. Os dois canais precisam de
pull-up: `ENCODER_PULLUPS = 1` em `firmware/include/config.h` habilita os
pull-ups internos do ATmega328P em D2 e D3. A inicializacao configura ambos
como entradas e escreve 1 nos respectivos bits de PORTD. Quando o transistor
do encoder conduz, o canal vai a zero; quando desliga, o pull-up leva a entrada
ao nivel alto. O GND do encoder deve estar conectado ao GND do Nano.

Essa configuracao habilita os pull-ups, mas a qualidade dos sinais ainda deve
ser conferida na montagem e na velocidade real. Pull-ups externos, se usados,
devem ir para a alimentacao logica de 5 V do Nano, e nao para a alimentacao
do motor.


Quadratura x4 em D2/D3: **360 PPR por canal × 4 = 1440 contagens/volta**.
Ajuste `ENCODER_CPR` em `firmware/include/config.h` caso a especificação de 360
já inclua a quadratura. O firmware informa essa configuração ao painel.

- Ângulo: `(contagem % CPR) × 360 / CPR`, relativo à posição ao ligar a placa.
- RPM: `delta_contagens × 60000 / (intervalo_ms × CPR)`.

Não há referência absoluta, homing ou compensação de redutor. O sentido do sinal
depende da ligação A/B. Confirme a contagem girando o eixo uma volta antes de
confiar nas unidades. RPM é a média por janela de aproximadamente 50 ms e pode
oscilar em baixa rotação. A contagem por interrupções depende da frequência das
bordas e ainda precisa ser validada na rotação máxima do motor real.

## Corrente HW-872A/B/C — variante de 20 A

O firmware lê A0 e envia a média de oito amostras a cada janela de 50 ms. O painel
mostra ADC e tensão; para exibir ampères, preencha:

- **Vref (V):** referência do ADC, nominalmente 5 V; prefira o valor medido.
- **Zero (V):** tensão de saída do sensor quando não circula corrente.
- **Sensibilidade (V/A):** `0.100` para a variante ACS712-20A a 5 V nominal,
  ou valor obtido por calibração.

O painel e o gráfico ao vivo exibem `max(0, I)`, onde
`I = (ADC × Vref / 1023 − Zero) / Sensibilidade`.
O CSV salva a corrente com sinal em `corrente_sem_limite_a` e a limitada em
`corrente_a`.
O usuário confirmou a marcação de 20 A. Para ACS712-20A, a sensibilidade nominal
é 100 mV/A, ou `0.100` V/A; sem corrente, OUT fica nominalmente perto de 2,5 V
com alimentação de 5 V. Use o zero realmente medido. Fonte:
[datasheet da Allegro](https://www.allegromicro.com/-/media/files/datasheets/acs712-datasheet.pdf).
O sensor mede corrente e a representa como tensão em OUT; o app converte essa
tensão para ampères na linha **Corrente**. Sem os parâmetros válidos, a corrente
em ampères fica pendente. Para calibração com
corrente conhecida: `Sensibilidade = (Vmedido − Vzero) / Iconhecida`.
O painel inicia com valores provisórios de Vref de 5,0 V, zero de 2,510 V e
sensibilidade de 0,100 V/A. Confira os três na montagem atual. Os campos
continuam editáveis e as alterações manuais são reiniciadas ao fechar o app.

A ligação informada é VCC em 5 V, GND comum ao Nano e OUT em A0. Os bornes de
corrente foram inseridos em série no fio entre a ponte H e o motor. OUT é o
sinal analógico para o Nano, separado dos bornes por onde passa a corrente.

Preencha a calibração antes de gravar CSV. O guia explica o procedimento manual,
a diferença entre ADC, tensão e corrente, e o motivo do GND comum do encoder.

A medição depende da posição do sensor no circuito. Antes do driver, ela mede
corrente de alimentação do driver; a recirculação PWM pode tornar esse valor
diferente da corrente de armadura. A média ADC não captura picos rápidos.
Não há corte por sobrecorrente implementado; PWM não limita corrente.

## Por onde comecar a leitura do codigo

1. `firmware/include/config.h`: intervalos, baud rate e resolucao do encoder.
2. `firmware/src/main.c`: inicializacao e ciclo principal; as funcoes de recepcao
   de comandos e envio de medicoes ficam no mesmo arquivo.
3. `firmware/src/command.c` e `control.c`: interpretar PWM e tratar timeout.
4. `firmware/src/motor.c` e `sensors.c`: configuracao dos pinos e perifericos.
5. `firmware/src/timebase.c` e `uart.c`: relogio e buffers da serial.
6. `dashboard/protocol.py`: validacao e conversoes para graus, RPM e amperes.
7. `dashboard/app.py`: montagem da tela, conexao, recepcao e envio periodico.

Os comentarios estao em portugues. Os nomes das variaveis indicam sua funcao e,
quando necessario, a unidade: por exemplo, `elapsed_ms` e
`timeout_remaining_ms`. As rotinas de interrupcao sao curtas para atender o
encoder. O codigo continua em C puro, com acesso aos registradores do Nano.

## Arquivos e protocolo

`firmware/src/main.c` recebe comandos e envia telemetria; `motor.c` aplica PWM;
`sensors.c` lê encoder e ADC; `control.c` mantém o timeout. `uart.c` e `timebase.c`
fornecem comunicação e relógio. O painel está em `dashboard/app.py`, com conversões
em `dashboard/protocol.py`.

Serial: **500000 baud, 8N1**, ASCII, uma linha por mensagem.

```text
PC → Nano: PWM,127\n
PC → Nano: STOP\n
PC → Nano: PING\n
PC → Nano: DISCONNECT\n
Nano → PC: MOTOR,1,tempo_ms,intervalo_ms,contagem,delta,adc,pwm,cpr\n
```

`\n` representa a quebra de linha real. `PWM` aceita somente inteiros de 0 a 255;
comando inválido ou erro de recepção zera a saída. Não há confirmação separada:
o painel mostra o PWM efetivamente informado pela telemetria. A gravação
preserva todas as amostras válidas recebidas.

## Verificação

Na raiz do projeto:

```bash
python3 -m unittest discover -s tests -v
gcc -std=c11 -Wall -Wextra -Werror -I firmware/include tests/test_control.c firmware/src/control.c firmware/src/command.c -o /tmp/motor_simples_tests
/tmp/motor_simples_tests
python3 -m py_compile dashboard/app.py dashboard/protocol.py
```

Testes cobrem comandos válidos/inválidos, PWM imediato, timeout e sua renovação,
decodificação quadratura, ângulo, RPM e conversão de corrente. Compilação do Nano
validada com ambos os bootloaders. A interface foi aberta e verificada com dados
simulados, incluindo leituras, calibração, parada e fechamento. Também foi
testada com o Nano real, sem sensores ou motor: conexão, PWM, parada, timeouts e
reconexão passaram, com 139 amostras de 50 ms. As medições físicas, o acionamento
do motor e a observação visual do LED permanecem pendentes. O guia detalha os
resultados e as limitações do ensaio.

## Diagnosticar o encoder

O comando serial `DIAG\n` corta o PWM e retorna:

```text
ENCODER,nivel_A,nivel_B,bordas_A,bordas_B,transicoes_invalidas,pullup_A,pullup_B
```

Os contadores de diagnostico usam 16 bits e retornam a zero apos 65535 eventos.
Os campos `pullup_A/B` mostram os bits configurados no registrador PORT.
Interrupcoes contadas nao comprovam, por si so, uma quadratura valida.

Com o painel fechado, execute na pasta `dashboard`, no ambiente Python do app:

```bash
python diagnose_encoder.py --port /dev/ttyUSB0 --seconds 15
```

Observe primeiro com o eixo parado e depois girando manualmente. O script
mantem PWM zero durante toda a leitura. Em quadratura limpa e giro continuo,
os dois canais devem ter atividade e a contagem deve acompanhar o sentido.
Atividade intensa com eixo parado exige investigar o sinal e a ligacao.


## Gravar os sensores em CSV

1. Conecte o painel e aguarde a telemetria.
2. Para corrente em ampères, preencha a referência ADC, o zero e a sensibilidade.
   Para adquirir apenas o ADC, deixe o zero e a sensibilidade em branco.
3. Clique em **Gravar CSV** e escolha um nome novo. O painel sugere `dados_brutos/`.
4. Use **PARAR** para cortar o PWM e gravar a desaceleração. Use **Parar gravação**
   para fechar os arquivos ao fim do ensaio.

A gravação preserva cada amostra válida recebida, normalmente a cada 50 ms.
`tempo_arduino_ms` guarda o relógio original e `intervalo_arduino_ms` guarda a
janela efetiva usada no cálculo de RPM. `tempo_s` começa em zero dentro de cada
`segmento`. Se o relógio retroceder de forma incompatível com o retorno natural
do contador, o painel salva a primeira amostra no novo segmento e encerra a
gravação. O tempo entre as duas referências permanece desconhecido.

`pwm_enviado` é o último comando transmitido pelo PC ao receber a linha, e
`pwm_aplicado` vem do Arduino. Use `pwm_aplicado` no eixo de tempo da planta.
`corrente_adc` é a média arredondada de oito conversões feita no firmware.
O CSV também guarda a tensão calculada, as duas conversões de corrente, a
contagem, o delta do encoder, a resolução configurada e o RPM. A calibração
fica fixa durante a gravação. Campos derivados ficam vazios sem os parâmetros
correspondentes.

O arquivo `.eventos.jsonl` reúne as configurações de aquisição, a impressão
digital do painel, a versão do protocolo, os eventos e o motivo de encerramento.
Por padrão ele é salvo em `metadados/`. Ao escolher outro destino para o CSV, o
diário é salvo na mesma pasta do CSV. O campo `ensaio_id` liga os dois
arquivos. Nas lacunas, `lacuna_ms` informa a parte do intervalo entre linhas
recebidas que a janela da amostra atual não cobre. O protocolo não tem número
de sequência nem identificador de boot, o que limita a detecção de perdas e
reinícios. Um segundo sem telemetria encerra a gravação. Consulte o
[registro de bancada](relatorios/registro_bancada.md) para o procedimento e o
estado da validação física.

## Plotar o ensaio de controle a partir do CSV

O script `dashboard/plot_csv.py` abre tres graficos alinhados pelo mesmo tempo:

- PWM enviado e aplicado: entrada de controle, em degraus.
- Rotacao em RPM: resposta de velocidade do motor.
- Corrente em amperes: resposta eletrica registrada.

Na raiz do projeto, usando o ambiente Python escolhido:

```bash
python -m pip install -r dashboard/requirements-plot.txt
python dashboard/plot_csv.py
```

Sem argumentos, abre a selecao de arquivo CSV. Para indicar o caminho diretamente:

```bash
python dashboard/plot_csv.py dados/ensaio.csv
```

Para visualizar e exportar a figura:

```bash
python dashboard/plot_csv.py dados/ensaio.csv --salvar dados/ensaio.png
```

Para exportar sem abrir janela, inclusive em ambiente sem tela:

```bash
python dashboard/plot_csv.py dados/ensaio.csv --salvar dados/ensaio.png --sem-janela
```

Substitua `dados/ensaio.csv` pelo arquivo que voce gravou. O script tambem permite
exportar PDF e SVG pela extensao de `--salvar`. A janela do Matplotlib oferece
zoom, deslocamento e salvamento da figura.

O eixo horizontal utiliza `tempo_s`. As curvas usam RPM com sinal e a coluna
`corrente_a` do CSV. A linha é interrompida nas lacunas registradas. Nos
arquivos antigos de 100 ms, intervalos acima de 0,15 s indicam lacunas.
Use `--segmento 1` para examinar os dados logo após um reinício registrado.
Campos vazios em `corrente_a` aparecem como lacunas no gráfico.

O PWM e a variavel manipulada; a rotacao e uma resposta da planta. Os graficos
mostram o ensaio medido, sem estimar automaticamente uma funcao de transferencia.
O script apenas le o arquivo: nao abre a serial nem envia comandos ao motor.

## Capturar vibração com MPU-6050 (03/12/2026)

Use o firmware e o painel atuais juntos: a serial passou para **500000 baud**.
A coleta de encoder e corrente continua aproximadamente a cada 50 ms (20 Hz).
Uma mensagem separada `VIB,2` transmite a leitura do MPU a cada 2 ms nominais
(500 amostras/s). O painel atual aceita MOTOR versões 1, 2, 3 e 4, mas firmwares
antigos usam outra velocidade serial e precisam ser atualizados.

### Como gravar

1. Fixe firmemente o módulo na estrutura que deseja medir. Anote a orientação
   dos eixos X/Y/Z e mantenha os fios curtos.
2. Conecte o painel. As linhas de aceleração/giro devem mostrar números;
   **Sem leitura** indica que o sensor não está fornecendo dados válidos.
3. Clique em **Gravar CSV** e escolha o nome do ensaio. São criados o CSV do
   motor, o diário de eventos e um segundo CSV com sufixo `_vibracao.csv`.
4. Colete primeiro um trecho parado e depois o trecho em movimento. Use
   **PARAR** para cortar PWM e **Parar gravação** para fechar os dois CSVs.

Não há início automático de movimento ou gravação ao conectar o painel.
O CSV de vibração guarda: horário do Nano, sequência, indicador `mpu_ok`,
valores brutos, aceleração X/Y/Z em g, giro em graus/s e temperatura em °C.
Também registra perdas de mensagens, intervalos reais, reinícios e saturação
próxima ao limite do acelerômetro. Valores inválidos ficam vazios.
Cada par de CSVs compartilha o `ensaio_id`. O primeiro `tempo_s` de cada arquivo
é zero em instantes potencialmente diferentes: use `tempo_arduino_ms` para
alinhar vibração e motor, e não simplesmente os dois eixos relativos.

### Configuração e limites

Acelerômetro em ±8 g (4096 unidades/g); giroscópio em ±250 graus/s
(131 unidades por grau/s). Temperatura: bruto/333,87 + 21 no MPU-6500; bruto/340 + 36,53 no MPU-6050.
Filtro do acelerômetro em **92 Hz para MPU-6500** (ACCEL_CONFIG2=2)
ou **94 Hz para MPU-6050** (DLPF_CFG=2). O giroscópio usa DLPF_CFG=2.
O sensor atualiza internamente a 1 kHz; o programa lê o último conjunto de
registradores a cada 2 ms nominais, em uma transação de 14 bytes.
A coleta não usa FIFO nem interrupção DATA_READY. Não é sincronizada com o
relógio interno do MPU e o horário registrado é o início da leitura no Nano.
Atrasos do programa/USB são possíveis: confira os intervalos e as perdas no CSV.

500 amostras/s não significa uma faixa útil de 500 Hz. O filtro atenua a
aceleração perto e acima de 94 Hz; avalie vibrações na faixa abaixo desse corte,
considerando sua resposta. O filtro não elimina completamente componentes
acima de Nyquist (250 Hz); sinais com frequências altas podem sofrer aliasing.
Não foi validada resposta em frequência ou amplitude com referência calibrada.
Aceleração inclui gravidade e offset: para analisar vibração, use um trecho de
montagem fixa e remova a média por eixo. Não confunda a magnitude da aceleração
bruta com amplitude de vibração. Não há RMS ou FFT automático no painel.

Referência dos registradores e sensibilidades:
[mapa do fabricante, hospedado pela Olimex](https://www.olimex.com/Products/Modules/Sensors/MOD-MPU6050/resources/RM-MPU-60xxA_rev_4.pdf).

### Ligação e diagnóstico

GY-521: SDA em A4, SCL em A5, GND comum. AD0 em GND seleciona 0x68;
o programa também procura 0x69. A alimentação deve seguir a especificação
do módulo; 5 V em VCC somente se o módulo tiver regulador e aceitar essa tensão.
As linhas I²C precisam de pull-ups para 3,3 V (muitos módulos já os incluem).
O firmware não habilita pull-ups de 5 V nesses pinos. INT, XDA e XCL não são usados.
I²C agora opera a 400 kHz. Em falha, tenta reinicializar o sensor a cada segundo,
sem bloquear indefinidamente o atendimento do motor. A espera inicial é 100 ms.

Com o painel desconectado, o comando `MPUDIAG` para o motor e informa, para
0x68 e 0x69 a 400 e 100 kHz: velocidade, endereço decimal, sucesso de leitura
do WHO_AM_I, ID lido, níveis SDA/SCL (bit 0 SDA, bit 1 SCL).
IDs aceitos: 104 (0x68, MPU-6050) e 112 (0x70, MPU-6500), independentemente
do endereço I²C. O ID detectado segue nos protocolos MOTOR,4 e VIB,2 e nos CSVs.

### Verificação desta alteração

32 testes Python passaram. Firmware compilado para ambos os bootloaders;
5512 bytes de Flash e 454 bytes de RAM estática. Gravado e verificado no Nano
em /dev/ttyUSB0, com motor parado. O diagnóstico identificou WHO_AM_I=0x70
no endereço 0x68: o módulo se identifica como MPU-6500. O programa anterior
rejeitava esse ID e, por isso, informava ausência de leitura.

Após adicionar suporte específico ao MPU-6500, o teste recebeu 3157 mensagens
VIB, das quais 3107 válidas após a espera de inicialização, sem perdas de sequência.
A taxa medida foi aproximadamente 490 Hz, com intervalos de 2 ou 3 ms. Uma linha
incompleta foi descartada durante a abertura da serial. A norma da aceleração média
foi aproximadamente 0,981 g, coerente com um sensor em repouso. Isso verifica
comunicação e plausibilidade; não substitui calibração ou ensaio de vibração com
referência. O giroscópio apresenta offset e não foi calibrado.

O firmware mantém 500 Hz como alvo, mas a leitura ADC e o processamento causam
jitter. Use os intervalos reais na análise e reamostre antes de FFT se necessário.
Os resultados não validam carga de encoder na rotação máxima. Antes do ensaio,
confira fixação, orientação, offsets e ausência de saturação.

Referência adicional para a variante detectada:
[mapa do fabricante MPU-6500](https://www.ic-components.sk/files/5b/MPU-6500.pdf).

Os scripts antigos de campanha/repouso e diagnóstico do encoder foram ajustados
para a nova velocidade e ignoram as mensagens VIB válidas. Para salvar a série
de vibração em alta taxa, use **Gravar CSV no painel**; os scripts de campanha
continuam salvando apenas sua telemetria de motor.
