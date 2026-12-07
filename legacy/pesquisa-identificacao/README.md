# Controle simples de motor DC — Arduino Nano

**Estado atual da placa:** modo manual `nano_novo`, PWM **0–255**, sentido fisico
validado com leitura positiva do encoder, telemetria de 10 ms. Cortes
experimentais de PWM/corrente desativados conforme solicitado; PARAR e timeout
de comunicacao mantidos. Veja a [correcao de PWM e sentido](docs/CORRECAO_PWM_E_SENTIDO.md).

Para reconstruir o projeto do zero em C puro e Python, consulte o
[guia para refazer manualmente](GUIA_PARA_REFAZER_MANUALMENTE.md). Ele inclui
explicacoes por etapa, os arquivos essenciais completos e comandos de
verificacao testados a partir do proprio Markdown.

Firmware em **C puro / AVR Libc**, para ATmega328P de 16 MHz, e painel Python
Tkinter. O painel envia PWM direto de 0 a 255. **Sem PID, rampa ou controle de
RPM.** Direção fixa: IN1 alto e IN2 baixo durante acionamento.

A implementação anterior está preservada em `versao_anterior/`, incluindo
firmware, painel, documentação e testes. Os arquivos ativos usam um protocolo
novo e devem ser usados juntos; o painel simples exige o firmware simples.

## Pinos preservados

As macros de pinagem estao em `firmware/include/pins.h`: `L298N_ENA_*`,
`L298N_IN1_*`, `L298N_IN2_*`, `ENCODER_*` e `CURRENT_SENSOR_*`.
`motor.c` e `sensors.c` usam essas definicoes para configurar e acessar os pinos.
ENA permanece em D5 (Timer0 / OC0B), e o encoder em D2/D3 (INT0/INT1).
Mudar esses pinos exige adaptar tambem os perifericos correspondentes.


| Função | Nano | AVR |
|---|---|---|
| PWM / ENA do driver | D5 | PD5 / OC0B |
| IN1 do driver | D8 | PB0 |
| IN2 do driver | D9 | PB1 |
| LED L (conexão) | D13 | PB5 |
| Encoder A | D2 | PD2 / INT0 |
| Encoder B | D3 | PD3 / INT1 |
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

O painel repete o comando a cada 100 ms. Se a telemetria ficar ausente por 1 s,
solicita parada e exige novo clique em Iniciar. Se o programa fechar abruptamente
ou o USB cair, o timeout do firmware zera PWM em até 1 s após o último comando.
Ao parar, PWM, IN1 e IN2 ficam baixos; isso não garante parada mecânica imediata.

## LED L: estado da conexao

O LED L integrado ao Nano (D13 / PB5) acende ao receber comandos validos do
painel. Com o motor parado, o painel envia `PING` a cada 100 ms enquanto recebe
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
confiar nas unidades. RPM é a média por janela nominal de 10 ms e pode
oscilar em baixa rotação. A contagem por interrupções depende da frequência das
bordas e ainda precisa ser validada na rotação máxima do motor real.

## Corrente HW-872A/B/C — variante de 20 A

O firmware lê A0 e envia a média de oito amostras a cada janela nominal de 10 ms. O painel
mostra ADC e tensão; para exibir ampères, preencha:

- **Vref (V):** referência do ADC, nominalmente 5 V; prefira o valor medido.
- **Zero (V):** tensão de saída do sensor quando não circula corrente.
- **Sensibilidade (V/A):** `0.100` para a variante ACS712-20A a 5 V nominal,
  ou valor obtido por calibração.

Conversão: `I = (ADC × Vref / 1023 − Zero) / Sensibilidade`.
O usuário confirmou a marcação de 20 A. Para ACS712-20A, a sensibilidade nominal
é 100 mV/A, ou `0.100` V/A; sem corrente, OUT fica nominalmente perto de 2,5 V
com alimentação de 5 V. Use o zero realmente medido. Fonte:
[datasheet da Allegro](https://www.allegromicro.com/-/media/files/datasheets/acs712-datasheet.pdf).
O sensor mede corrente e a representa como tensão em OUT; o app converte essa
tensão para ampères na linha **Corrente**. Sem os parâmetros válidos, a corrente
em ampères fica pendente. Para calibração com
corrente conhecida: `Sensibilidade = (Vmedido − Vzero) / Iconhecida`.
Os campos de calibração precisam ser preenchidos novamente ao abrir o painel.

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
7. `dashboard/app.py`: conexao, recepcao, comandos e encaminhamento das amostras.
8. `dashboard/dashboard_ui.py`: montagem da tela e ligacao dos botoes.

Os comentarios estao em portugues. Os nomes das variaveis indicam sua funcao e,
quando necessario, a unidade: por exemplo, `elapsed_ms` e
`timeout_remaining_ms`. As rotinas de interrupcao sao curtas para atender o
encoder. O codigo continua em C puro, com acesso aos registradores do Nano.

## Arquivos e protocolo

`firmware/src/main.c` recebe comandos e envia telemetria; `motor.c` aplica PWM;
`sensors.c` lê encoder e ADC; `control.c` mantém o timeout. `uart.c` e `timebase.c`
fornecem comunicação e relógio. O painel está em `dashboard/app.py`, com conversões
em `dashboard/protocol.py`.

Serial: **115200 baud, 8N1**, ASCII, uma linha por mensagem.

```text
PC → Nano: PWM,127\n
PC → Nano: STOP\n
PC → Nano: PING\n
PC → Nano: DISCONNECT\n
Nano → PC: MOTOR,1,tempo_ms,intervalo_ms,contagem,delta,adc,pwm,cpr\n
```

`\n` representa a quebra de linha real. `PWM` aceita somente inteiros de 0 a 255;
comando inválido ou erro de recepção zera a saída. Não há confirmação separada:
o painel mostra o PWM efetivamente informado pela telemetria. O painel permite
gravação CSV de todas as amostras recebidas (atualmente 10 ms, 100 Hz). Não há reconexão automática ou suporte ao protocolo anterior.

## Verificação

Na raiz do projeto:

```bash
python3 -m unittest discover -s tests -v
gcc -std=c11 -Wall -Wextra -Werror -I firmware/include tests/test_control.c firmware/src/control.c firmware/src/command.c -o /tmp/motor_simples_tests
/tmp/motor_simples_tests
python3 -m py_compile dashboard/app.py dashboard/dashboard_ui.py dashboard/protocol.py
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
2. Para corrente em amperes, preencha referencia ADC, zero e sensibilidade.
3. Clique em **Gravar CSV**, escolha o nome e o local do arquivo.
4. Clique em **Parar gravacao** para finalizar. Isso nao para o motor;
   o botao **PARAR** continua sendo o comando de parada do acionamento.

O CSV usa virgulas como separador e ponto decimal. Todas as amostras recebidas
sao gravadas: atualmente a cada 10 ms (100 Hz), com tempo relativo iniciado em
`0.000`. A versao anterior do painel selecionava apenas uma linha a cada 100 ms.

```text
tempo_s,tempo_arduino_ms,pwm_enviado,pwm_aplicado,corrente_adc,tensao_sensor_v,corrente_a,encoder_contagens,angulo_graus,velocidade_rpm,intervalo_amostra_ms,encoder_delta
```

`pwm_enviado` e o ultimo valor transmitido com sucesso pelo app, e nao simplesmente
a posicao da barra. `pwm_aplicado` e o valor retornado na telemetria. O tempo e o
do Arduino; os comandos enviados sao observados no computador ao receber a amostra.
As colunas permitem acompanhar a diferenca entre comando e estado informado.
`intervalo_amostra_ms` e `encoder_delta` preservam o intervalo real de medicao
e a variacao bruta da contagem usada para calcular RPM.

Sem calibracao valida, `corrente_a` fica vazia e o ADC bruto continua sendo salvo.
A tensao e salva quando a referencia ADC e valida. A calibracao fica fixada e os
campos ficam bloqueados durante a gravacao; pare a gravacao para altera-la.

Nao sao criadas amostras artificiais para preencher falhas. Se houver perda de
amostras, os tempos mostram os intervalos reais. Perda de telemetria por 1 s,
reset do relogio, desconexao ou fechamento do painel encerram a gravacao.
Falha ao escrever o arquivo encerra a gravacao e informa o erro no painel.
Os dados sao descarregados no arquivo a cada linha.

A logica esta em `dashboard/csv_recorder.py`. Os testes em
`tests/test_csv_recorder.py` cobrem o intervalo, as unidades, falta de calibracao,
falhas na sequencia de amostras e retorno do contador de tempo a zero.
Nao foi necessario alterar ou regravar o firmware para adicionar o CSV.

## Grafico em tempo real

No painel, clique em **Grafico em tempo real** para abrir PWM enviado/aplicado,
rotacao e corrente alinhados no tempo. RPM e PWM ficam sobrepostos no painel
superior, com escalas independentes: RPM a esquerda e PWM a direita. A corrente
fica abaixo. Escolha a janela de 1, 2, 5 ou 10 segundos.
Para examinar o transitorio, pause a visualizacao e use o zoom da barra inferior.
Pausar ou fechar essa janela mantem a gravacao CSV e o controle do motor.

O grafico usa todas as amostras recebidas (atualmente 100 Hz); apenas o desenho
atualiza ate 10 vezes por segundo. Ao iniciar a gravacao, o tempo do grafico
volta a zero junto com o CSV. A corrente utiliza a mesma calibracao do arquivo.
Sem calibracao valida, a curva de amperes fica ausente.

Instale `dashboard/requirements.txt` no ambiente do painel para ter Matplotlib.
Consulte o [registro com print e verificacoes](docs/AMOSTRAGEM_E_TRANSITORIO.md#visualizacao-em-tempo-real-no-painel).

## Plotar o ensaio de controle a partir do CSV

O script `dashboard/plot_csv.py` abre dois paineis alinhados pelo mesmo tempo.
O superior sobrepoe RPM (eixo esquerdo) e PWM (eixo direito); o inferior mostra corrente:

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

O eixo horizontal utiliza `tempo_s`, sem substituir o tempo por um numero de
amostra. As curvas preservam o sinal de RPM/corrente, sem suavizacao. Intervalos
maiores que 1,5 vezes o intervalo predominante do arquivo sao mostrados com
interrupcao da linha. O intervalo e detectado a partir dos tempos reais,
inclusive para arquivos antigos de 100 ms. Campos vazios em `corrente_a` aparecem como lacunas;
se toda a coluna estiver vazia, o grafico pede calibracao. O script nao converte
ADC em amperes usando valores presumidos.

Por padrao, tambem abre uma segunda figura ampliando o primeiro degrau de PWM.
Para selecionar outra mudanca de PWM (contagem a partir de 1):

```bash
python3 dashboard/plot_csv.py dados/ensaio.csv --degrau 2 --antes 0.2 --depois 0.8
```

O tempo zero dessa figura corresponde a primeira amostra com o novo PWM aplicado.
Ao exportar a visao completa, o zoom automatico e salvo em `ensaio_transitorio.png`.
Veja [amostragem e estimativa de tau](docs/AMOSTRAGEM_E_TRANSITORIO.md), com um
exemplo real ampliado e o procedimento para encontrar 63,2% da variacao de RPM.

O PWM e a variavel manipulada; a rotacao e uma resposta da planta. Os graficos
mostram o ensaio medido, sem estimar automaticamente uma funcao de transferencia.
O script apenas le o arquivo: nao abre a serial nem envia comandos ao motor.


## Pesquisa e identificacao do motor

A versao inicial foi registrada na tag Git `v0.1.0-app-inicial`. Os novos trabalhos
estao na branch `pesquisa/identificacao-motor`.

A [avaliacao da bancada](docs/pesquisa/AVALIACAO_DA_BANCADA.md) registra os dados
reais, os CSVs de repouso, as condicoes informadas (12 V, reducao 6:1 e encoder
na saida), os limites de identificacao e o proximo ensaio proposto. A captura
nova desta etapa foi feita somente com PWM zero. O arquivo original com degrau
foi preservado e analisado; ainda nao ha modelo fisico completo identificado.


## Sessao de ensaios ativos a 100 Hz

Foram realizados ensaios reais com rampas, patamares de 5 s e validacao
independente. O [relatorio com graficos e print do painel](docs/pesquisa/ensaios_ativos_20261114/RELATORIO_ENSAIOS_MOTOR.md)
explica os 12 CSVs, os cortes e o modelo local obtido. A sessao ficou na branch
`pesquisa/identificacao-motor`.

**Estado ao final daquela sessao, posteriormente atualizado:** ambiente `nano_pesquisa`, telemetria de 10 ms,
PWM limitado a 110 e timeout de 300 ms. O painel conserva sua escala de 0 a 255;
valores acima do limite sao recusados pelo firmware de pesquisa. Motor parado e
serial liberada ao terminar. O modelo obtido vale no sentido da versao inicial,
ensaiado com `nano_pesquisa_oposto`; o sentido local do usuario foi preservado
como padrao e apresentou comportamento diferente.


## Atualizacao: sentido positivo e PWM completo

O [registro da correcao](docs/CORRECAO_PWM_E_SENTIDO.md) explica a separacao entre
sentido fisico e sinal do encoder, o teste real com RPM positiva e a liberacao
atual de 0 a 255. A interface recebe o limite diretamente do firmware. Reinicie
o app depois da atualizacao. Os relatorios anteriores preservam as configuracoes
historicas dos ensaios; o estado atual e o descrito no inicio deste README.


## Organizacao do painel Python

O painel mantem conexao serial, PWM manual, corrente/angulo/RPM, calibracao,
gravacao CSV e grafico ao vivo. O botao e a integracao do ensaio Ke/Kt foram
removidos. Dados e scripts de pesquisa anteriores continuam preservados.

- `app.py`: uma classe `Dashboard`, com estado, callbacks e ciclo `poll()`.
- `dashboard_ui.py`: funcoes comuns que montam cada secao da tela.
- `protocol.py`: interpreta as linhas e calcula as unidades fisicas.
- `csv_recorder.py` e `live_plot.py`: gravacao e visualizacao das amostras.

Para entender o fluxo, leia `__init__`, `toggle_connection`, `poll`,
`process_telemetry_line` e `save_measurement`, nessa ordem. O layout visual
continua o mesmo, com a opcao de ensaio retirada. A abertura continua sendo
`python3 dashboard/app.py`; nao ha threads nem novas dependencias.

O [relatorio historico de Ke/Kt](docs/modelagem/ENSAIO_KE_KT_APP.md) permanece
como registro do experimento anterior, sem representar uma funcao do painel atual.


## Medicoes da bancada e modelo local validado

Foram registrados tres ensaios novos de 5 s por patamar, com 15037 amostras a
100 Hz. A curva PWM/RPM/corrente, o modelo local de velocidade, a validacao e
as limitacoes da tentativa de obter inercia/atrito estao no
[relatorio das medicoes](docs/modelagem/bancada_20261114/RELATORIO_MEDICOES.md).
`dashboard/bench_measure.py` executa os perfis pelo painel e **aciona o motor**;
`dashboard/analyze_bench.py` apenas analisa os arquivos.


## Campanha de identificacao com cinco repeticoes

A auditoria, dados novos e modelos MATLAB estao organizados na campanha
`dados/identificacao/campanha_20261114_auditoria`. Foram executadas cinco
repeticoes validas por perfil automatico, com duas tentativas adicionais
preservadas em quarentena. Nao houve upload nem teste de rotor bloqueado.

- [Tabela de parametros e repetibilidade](docs/modelagem/parametros_identificados.md).
- [Auditoria dos sinais, fontes e firmware embarcado](docs/modelagem/auditoria_instrumentacao.md).
- [Protocolo e cobertura dos experimentos](docs/modelagem/protocolo_experimental.md).
- [Calibracao/ruido e suas limitacoes](docs/modelagem/relatorio_calibracao.md).
- [Validacao e modelos MATLAB](docs/modelagem/relatorio_validacao.md).
- [Limites da identificacao fisica](docs/modelagem/limitacoes_identificabilidade.md).

Os ICs entre cinco repeticoes nao representam incerteza metrologica total.
Parametros fisicos nao confirmados continuam NaN no projeto MATLAB.

O [ajuste nativo no MATLAB](docs/modelagem/ajuste_matlab.md) compara dezesseis
configuracoes com busca limitada, preserva os candidatos e disponibiliza o
modelo escolhido em MAT, com FT continua e discretizada por ZOH.
