# Auditoria da instrumentacao e do projeto

Entrega inicial e atualizacao da campanha de cinco repeticoes, 14/11/2026.
Revisao-base: `70e69034ec6c8652912b4bf89cb692a7381f5efe`. Dados historicos
permanecem intocados. As autorizacoes posteriores do operador para repetir
cinco vezes foram registradas separadamente do estado inicial da auditoria.

## Inventario obrigatorio dos sinais

| Sinal | Como e adquirido | Unidade / resolucao | Frequencia | O que permite identificar |
|---|---|---|---|---|
| Relogio t e dt | Timer1, CTC de 1 ms, F_CPU nominal 16 MHz | ms; passo 1 ms | 100 Hz nominal; 10 ms observado | Dinamica local e lacunas; nao relogio calibrado |
| Contagem encoder | INT0/INT1 em D2/D3, quadratura x4, pull-ups | contagens; 1440/volta configurado | Transicoes assincronas; snapshot por amostra | Posicao relativa; CPR e eixo fisico ainda dependem de verificacao conhecida |
| Delta do encoder | Diferenca de snapshots; sinal ENCODER_SIGN=-1 | contagens/intervalo | 100 Hz | RPM media por janela; nao velocidade instantanea |
| ADC de corrente | A0, AVcc, /128, media inteira de 8 conversoes | 0..1023; media de conversoes | 100 Hz exportado | Offset/ruido do canal; nao 8 valores individuais |
| Corrente indicada | (ADC*Vref/1023-V0)/S, calculada em Python | A; ~0,04888 A/contagem nominal | 100 Hz; ganho nominal 0,100 V/A | Torque somente com hipoteses e Kt; ganho sem referencia independente |
| PWM reportado | Estado logico do firmware/OCR0B, nao medicao de tensao | 0..255; PWM nominal 976,56 Hz | 100 Hz no MOTOR | Entrada digital do modelo empirico; nao Va |
| PWM enviado | Ultima escrita serial completa do painel | 0..255 | Reenvio nominal a cada 100 ms | Nao possui ACK temporal dedicado; observar PWM aplicado |
| Angulo | (contagem % CPR)*360/CPR no painel | graus; passo nominal 0,25 grau | 100 Hz | Uma volta; para theta continuo usar contagem desembrulhada |
| Tensao da armadura | Multimetro manual, sem canal ADC diferencial | V; resolucao/modelo nao informados | Uma leitura historica de 10,3 V a PWM255 | Ke apenas condicional; sem curva Va(PWM,I) nova |
| Torque, La, temperatura, massa real | Sem sensores correspondentes | indisponivel | indisponivel | Nao preencher por extrapolacao de PWM ou STL |

Tabela legivel por programa: [inventario_sinais.csv](../../dados/identificacao/campanha_20261114_auditoria/processados/inventario_sinais.csv).

## Identidade do firmware realmente conectado

O diagnostico enviou apenas STOP, STATUS, DIAG e DISCONNECT. Foram registradas
531 amostras em 5.30 s, com PWM zero em todas.
STATUS: `255,0,0,-1,1,10,1000` apos `STATUS,1,`: firmware normal, sem corte
experimental, direcao +1 e sinal do encoder -1. A identidade nao foi inferida
apenas desse STATUS: foi lida a Flash por avrdude com **operacao somente leitura**
`-n -U flash:r:...:i`. Os **4092 bytes** dos enderecos
presentes no HEX local coincidiram, com **zero diferencas**. Nao houve upload.

- [Identidade e hashes](../../dados/identificacao/campanha_20261114_auditoria/metadados/identidade_firmware.json).
- [Flash lida](../../dados/identificacao/campanha_20261114_auditoria/brutos/flash_lida.hex).
- [Log serial do diagnostico](../../dados/identificacao/campanha_20261114_auditoria/brutos/diagnostico_pwm_zero.serial).
- [Amostras decodificadas](../../dados/identificacao/campanha_20261114_auditoria/brutos/diagnostico_pwm_zero.csv).

A comparacao identifica a aplicacao nos enderecos do artefato local; o hash
textual de um HEX completo nao precisa coincidir com um HEX parcial. A leitura
inclui possivelmente bootloader/Flash restante. O estado nao comprova fuses ou
que o circuito fisico corresponda ao esquema, e abrir a serial pode reiniciar o Nano.

## Firmware: auditoria integral dos modulos ativos

Foram lidos main, motor, sensors, uart, timebase, control, command, LED, todos
os cabecalhos e platformio.ini. O mapa de pinos real e ENA D5, IN1 D8, IN2 D9,
encoder D2/D3 com pull-ups, sensor A0 e LED D13. Nao ha framework Arduino.

- Protocolo: PWM, STOP, PING, DISCONNECT, STATUS e DIAG; linhas MOTOR e STATUS
  versao 1. DIAG zera PWM antes de responder. PING nao renova o acionamento.
- Timer0: Fast PWM, /64, 976,56 Hz nominal. Timer1: relogio e timeout por ISR.
- Timeout normal: 1000 ms sem renovar PWM; pesquisa: 300 ms. Isso nao e um
  watchdog de hardware independente: o codigo nao habilita WDT; fuses nao auditados.
- Normal: PWM255 permitido, sem limite de corrente/velocidade no firmware.
- Pesquisa: PWM110, corte por ADC fora de 487..539, travado ate reset. A corrente
  correspondente depende do zero e ganho; nao e protecao eletrica independente.
- UART: RX64/TX128, enfileiramento nao bloqueante. Falta de espaco pode descartar
  uma linha sem contador de perda transmitido; deve ser detectada pelos tempos.
- Em zero: OC0B desconectado, ENA baixo, IN1/IN2 baixos. Segundo ST, Enable baixo
  corresponde a parada com saidas desabilitadas, nao ao modo ativo de curto
  por entradas iguais. Recirculacao e circuito real ainda impedem assumir
  ausencia total de torque eletrico durante todo o transitorio.
- Encoder e relogio usam snapshots atomicos. A media ADC acontece depois do
  snapshot do encoder. Os sinais nao sao simultaneos de um conversor multicanal.
- ADC a 125 kHz nominal: oito conversoes normais ocupam cerca de 0,832 ms,
  mais software/interrupcoes, segundo a temporizacao de 13 ciclos do datasheet.
  O primeiro ciclo de conversao apos habilitar tem duracao diferente.
- A janela de corrente nao e a mesma media temporal de 10 ms da velocidade,
  nem uma media de um periodo PWM sincronizada. Filtros da placa sao desconhecidos.

## Software e arquivos reais

| Modulo | O que ja funciona | Lacuna para uma campanha cientifica |
|---|---|---|
| app.py/protocol.py | Controle, parser, STATUS, timeout, CSV por linha | Porta sem exclusive=True; sem registro completo de cada comando/tempo no CSV comum |
| csv_recorder.py | Todas as amostras, calibracao fixa, lacunas/reinicio | CSV comum abre em modo w; proteger caminhos; A0 ja e media inteira de oito conversoes |
| live_plot.py/plot_csv.py | RPM/PWM sobrepostos e corrente; tempo real/zoom | Desenho nao e aquisicao; nao filtrar dados brutos para melhorar aparencia |
| motor_constants.py | Coleta estacionaria, Va manual e resumo | Va pre-preenchido 10,3 V; sem instrumento/modo/adequacao ou serie sincronizada; nao validacao de Ke |
| capture_idle.py | Apenas STOP/DISCONNECT e zero | Exporta 100/50 ms; nao atende sozinho E01 completo de 100 Hz |
| diagnose_encoder.py | DIAG e telemetria com PWM zero | Sem exclusividade nem arquivo de proveniencia completo |
| research_run.py | Verifica pesquisa, corrente, RPM, dt, movimento | Recusa normal; artefato pesquisa local precisa existir; falta confirmar PWM final apos DISCONNECT |
| bench_measure.py | Sequencia pelo Dashboard, metadados e hashes | Normal ate255, sem limites de corrente/velocidade; nao reutilizar cegamente como protocolo protegido |
| identify_motor.py | FOPDT e media de janela do encoder; validacao separada | Delay em grade 0..3; sem IC ou ruido/correlacao; precisao temporal limitada |
| analyze_bench.py | Metodos mecanicos integral/trajetoria, condicoes explicitas | Trajetoria mecanica usa RPM de janela como estado instantaneo; nao identifica Va nem calibracao |
| audit_csv.py/summarize_runs.py | Integridade, tempos e estatisticas | Estatistica/CI por amostra nao substitui repeticoes; preservar arquivos de saida |

Foram inventariados 22 CSVs de telemetria e 3
tabelas derivadas. Das declaracoes de hash resolvidas, 90 coincidiram; nenhuma
divergiu ou faltou apos interpretar corretamente `arquivo_csv` em metadados
de screenshot. Isso verifica integridade dos bytes, nao exatidao metrologica.
A copia de screenshot antiga e explicitamente reproducao, nao foto de ensaio ao vivo.

Ha dados a 100 Hz, 20 Hz e 10 Hz: nao confundir frequencia de gravacao com a
janela de velocidade reportada. Os tres ensaios recentes mantem 6518/4511/4008
amostras e 65,17/45,10/40,07 s. Houve recalculo de RPM/delta, contagem, tempo,
angulo e corrente quando os campos/metadados permitem; campos nao verificaveis
ficam null, nao zero erros artificialmente. Fontes antigas e ZIPs sao
inventariados sem extracao ou substituicao dos ativos. O CSV da raiz estava
modificado pelo usuario antes desta campanha e nao foi restaurado.

## Disco STL

Localizado em `/home/diogohantke/Downloads/disco.stl`, com SHA-256
`8289349430c70cc1ca3683dba46457126e9e07d9d37fc445609d51949f8e9b9c`; copia preservada em [brutos/disco.stl](../../dados/identificacao/campanha_20261114_auditoria/brutos/disco.stl).
Malha com 33056 triangulos, arestas fechadas e orientacao consistente;
auto-intersecoes nao foram verificadas. STL nao declara unidade: mm foi uma
hipotese coerente com 120 x 120 x 15 mm informados.

Integracao de tetraedros reproduziu volume 58.623060 cm3 e massa
teorica 72.69259 g para densidade **hipotetica** de
1240 kg/m3. Em Z pela origem: J=0.000124162006 kg.m2;
em Z pelo centro de massa geometrico: J=0.0001241081 kg.m2.
O valor informado de 1,24162e-4 corresponde ao eixo pela origem. O centro tem
x=-0.861107 mm, y=-0.007434 mm;
a diferenca e pequena, mas a convencao do eixo precisa ser explicita.
Massa real, preenchimento e alinhamento fisico ainda nao foram medidos.
Nao substituir Jeq por nenhum desses numeros geometricos.

## Condicoes e autorizacoes

O operador respondeu que a montagem esta em ordem e que nao ha protecao
eletrica independente, dispensando preocupacao com essa ausencia. Isso foi
registrado como ausencia, nao como protecao confirmada. O meio especifico de
corte fisico, modelo do multimetro e verificacao visual dos fios nao foram
informados de forma detalhada. Nao houve mudanca fisica pela ferramenta.

Posteriormente o operador autorizou explicitamente repetir os testes cinco
vezes e comecar. A execucao adotou faixa reduzida, maximo PWM96, sem inversao,
sem rotor bloqueado e sem repetir PWM255. O coletor interrompe por corrente
**indicada** acima de 1,25 A, RPM_motor acima de 1500, dt acima de 30 ms,
telemetria ausente ou falta de movimento. Nao se afirmou que esses limites
substituem um fusivel/limitador independente. Nenhum limite do firmware foi alterado.

A campanha pode produzir repetibilidade e modelos condicionais; nao ha
certificacao de exatidao dos parametros fisicos apenas por repetir cinco vezes.

## Referencias primarias consultadas

- [ST L298](https://www.st.com/resource/en/datasheet/l298.pdf): tabela de Enable baixo e quedas na ponte.
- [Allegro ACS712](https://www.allegromicro.com/-/media/files/datasheets/acs712-datasheet.pdf): sensibilidade e filtro; a placa montada nao foi caracterizada por esse datasheet.
- [Microchip ATmega328P](https://ww1.microchip.com/downloads/en/DeviceDoc/Atmel-7810-Automotive-Microcontrollers-ATmega328P_Datasheet.pdf): ADC, interrupcoes, timers e watchdog.
- [MathWorks DC Motor](https://www.mathworks.com/help/simscape-electrical/ref/dcmotor.html): modelo eletromecanico e hipotese ideal Ke/Kt.
- [Michigan CTMS Motor Speed](https://ctms.engin.umich.edu/CTMS/?example=MotorSpeed&section=SystemModeling): convencoes do modelo de velocidade; nenhum valor do exemplo foi usado como medicao.
- [MathWorks resid](https://www.mathworks.com/help/ident/ref/resid.html): analise de residuos; erros de simulacao livre aqui nao sao automaticamente inovacoes de um preditor.
- [NIST TN1297](https://www.nist.gov/pml/nist-technical-note-1297): incertezas de tipo A/B, combinacao e relato.


## Ajuste posterior a coleta

A falta de exclusao de porta identificada na auditoria foi corrigida com
`exclusive=True` em app.py para Linux, sem reimplementar a interface. O fonte
realmente usado nos ensaios permanece em metadados/app_executado.py. Essa
mudanca nao atribui retroativamente uma trava aos ensaios ja realizados;
ela evita concorrencia cooperativa nas proximas aquisicoes. Nao foi atribuida
a essa falta, sem prova, a causa dos dois eventos de PWM inesperado.
