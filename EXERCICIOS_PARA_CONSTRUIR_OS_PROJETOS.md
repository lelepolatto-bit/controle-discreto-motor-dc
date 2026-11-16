# Enunciados de desenvolvimento — software e firmwares deste projeto

## Objetivo e escopo

Desenvolva o sistema de acionamento e medição de um motor DC com Arduino Nano/ATmega328P e um painel Python. Construa cada módulo nas etapas propostas, até conseguir enviar PWM, adquirir sensores, exibir medições, gravar ensaios e gerar gráficos.

Este roteiro cobre os fontes presentes nesta pasta na branch `main`, incluindo os gráficos em tempo real incorporados ao painel. Também inclui uma trilha separada para reconstruir o firmware e o painel preservados em `versao_anterior/`. Os projetos de outros repositórios do GitHub não fazem parte dos exercícios.

A versão atual usa protocolo textual `MOTOR,1`, PWM direto e amostras de 50 ms. A versão anterior usa protocolo JSON v2, habilitação com confirmação e rampa. Desenvolva as duas em pastas separadas: cada painel deve conversar com seu firmware correspondente.

| Parte | Fontes a desenvolver | Etapas |
|---|---|---|
| Configuração e compilação | `firmware/platformio.ini`, `include/config.h`, `include/pins.h` | 0.1–0.2, 1.1 |
| Acionamento e relógio | `motor.c/.h`, `control.c/.h`, `timebase.c/.h` | 1.2–1.3 |
| Comunicação | `uart.c/.h`, `command.c/.h` | 1.4, 1.9–1.10 |
| Sensores | `sensors.c/.h`, `encoder_decode.h` | 1.5–1.6, 1.11 |
| Integração e conexão | `main.c`, `connection_led.c/.h` | 1.7–1.8, 1.12 |
| Decodificação no PC | `dashboard/protocol.py` | 2.1 |
| Interface e serial | `dashboard/app.py` | 2.2–2.4, 2.6 |
| Registro de ensaios | `dashboard/csv_recorder.py` | 2.5 |
| Gráficos ao vivo | `dashboard/live_plot.py` e integração em `app.py` | 3.1–3.5 |
| Diagnóstico | `dashboard/diagnose_encoder.py` | 4.1–4.2 |
| Gráficos de arquivos | `dashboard/plot_csv.py` | 5.1–5.3 |
| Verificação | `tests/test_*.py`, `tests/test_control.c` | 6.1–6.3 |
| Firmware anterior | `versao_anterior/firmware/` | 7.1–7.4 |
| Painel e protocolo anteriores | `versao_anterior/dashboard/` | 7.5–7.7 |
| Testes anteriores | `versao_anterior/tests/` | 7.8 |

Os nomes de arquivos são referências de entrega. Implemente sem copiar os corpos das funções existentes. Os critérios de aceite descrevem comportamentos observáveis; use-os para conferir seu trabalho.

Cada entrega deve conter o código da etapa, uma explicação curta das decisões e um registro das entradas usadas e dos resultados obtidos. Só avance nas etapas dependentes depois de conferir a anterior. As etapas 1.9–1.10 detalham a UART e devem ser feitas junto com a 1.4; a 1.11 complementa sensores antes do diagnóstico.

## 0. Preparação do projeto

### Etapa 0.1 — Compilação do firmware

**Enunciado:** crie um projeto PlatformIO para ATmega328P a 16 MHz, com C e AVR Libc, sem framework Arduino. Configure os ambientes `nanoatmega328` e `nano_novo` para os respectivos bootloaders, C GNU11, avisos do compilador e monitor a 115200 baud.

**Entrega:** `platformio.ini` e um `main.c` mínimo que compile nos dois ambientes.

**Aceite:** os dois builds passam. Explique a diferença entre compilar e gravar e documente como selecionar ambiente e porta. Não grave o firmware apenas para verificar compilação.

### Etapa 0.2 — Ambiente Python

**Enunciado:** prepare o ambiente virtual, as dependências PySerial e Matplotlib e as instruções para disponibilizar Tkinter. Preserve os arquivos `requirements.txt` e `requirements-plot.txt`, identificando quais programas precisam de cada biblioteca.

**Aceite:** os módulos podem ser importados sem abrir janelas ou portas seriais. O painel só inicia pelo ponto de entrada. Documente como executar o painel e as ferramentas a partir da raiz do projeto.

## 1. Motor DC — reconstruir o firmware desta pasta

Referências locais: [firmware/src](firmware/src), [config.h](firmware/include/config.h) e [pins.h](firmware/include/pins.h).

O alvo inicial é a versão manual da `main`: C com AVR Libc, PWM de 0 a 255, direção fixa e medições a cada 50 ms. PID e controle automático de RPM ficam fora desta etapa.

### Etapa 1.1 — Definir a configuração

**Enunciado:** Crie os cabeçalhos de pinagem e parâmetros e documente as unidades.

| Função | Pino | Periférico |
|---|---|---|
| ENA do driver | D5 / PD5 | Timer0, OC0B |
| IN1 / IN2 | D8 / PB0 e D9 / PB1 | GPIO |
| Encoder A / B | D2 / PD2 e D3 / PD3 | INT0 e INT1 |
| Corrente | A0 / PC0 | ADC0 |
| LED de conexão | D13 / PB5 | GPIO |

**Aceite:** as definições de pinos ficam centralizadas. Você explica por que trocar um pino associado a um periférico pode exigir mudanças além de uma macro.

### Etapa 1.2 — Implementar o PWM

**Enunciado:** Configure Fast PWM no Timer0, com clock de 16 MHz e prescaler 64, e implemente `motor_init()` e `motor_set(pwm)`.

**Aceite:** calcule a frequência por `16000000 / (64 × 256)`. Com PWM zero, ENA, IN1 e IN2 ficam baixos. Com PWM positivo, IN1 fica alto e IN2 baixo. Confira inicialmente os sinais com o motor desconectado.

### Etapa 1.3 — Criar relógio e timeout

**Enunciado:** Configure o Timer1 para uma base de 1 ms. Implemente uma contagem de 1000 ms renovada por comandos de PWM positivo.

**Aceite:** o vencimento corta PWM mesmo se o ciclo principal ficar ocupado. Parar zera a contagem. Leia o relógio de 32 bits de forma atômica e explique o motivo no AVR de 8 bits.

### Etapa 1.4 — Receber comandos pela UART

**Enunciado:** Configure 115200 baud e implemente recepção por interrupção com um buffer limitado.

Aceite os comandos abaixo, terminados por quebra de linha:

```text
PWM,127
STOP
PING
DISCONNECT
DIAG
```

**Aceite:** `PWM,0` e `PWM,255` são válidos. Rejeite valores negativos, maiores que 255, campos vazios e sufixos como `PWM,10abc`. Linha longa ou erro de recepção corta o acionamento e descarta o restante da linha. A próxima linha válida pode ser processada normalmente.

### Etapa 1.5 — Decodificar o encoder

**Enunciado:** Leia os canais juntos e use as transições anterior/atual para contar quadratura x4. Habilite os pull-ups para as saídas NPN open collector da montagem.

**Aceite:** `00 → 01 → 11 → 10 → 00` e sua sequência inversa produzem quatro contagens de sinais opostos. Uma transição inválida é diagnosticada. A leitura da contagem compartilhada é atômica.

Use inicialmente 1440 contagens por volta, correspondentes à hipótese de 360 pulsos por canal com quadratura x4. Confirme essa interpretação na montagem.

### Etapa 1.6 — Amostrar o ADC

**Enunciado:** Leia ADC0 e calcule a média arredondada de oito amostras.

**Aceite:** o acumulador comporta oito valores de 1023. As interrupções do encoder continuam atendidas durante a aquisição. O firmware transmite o ADC bruto, e a conversão para ampères fica no Python.

### Etapa 1.7 — Transmitir telemetria

**Enunciado:** Envie uma linha por janela de aproximadamente 50 ms, usando o intervalo efetivamente medido.

```text
MOTOR,1,tempo_ms,intervalo_ms,contagem,delta,adc,pwm,cpr
MOTOR,1,1000,50,1440,24,512,127,1440
```

**Aceite:** a linha tem nove campos. `delta` corresponde à diferença de contagem entre amostras. O agendamento funciona quando o relógio de 32 bits passa pelo zero. Não use um atraso bloqueante de 50 ms no ciclo principal.

### Etapa 1.8 — Indicar conexão

**Enunciado:** Acenda o LED ao receber comandos válidos e apague após 1000 ms sem renovação ou ao receber `DISCONNECT`.

**Aceite:** `PING` mantém o LED aceso, mas não liga o motor nem renova seu timeout de PWM. `STOP` para o motor e mantém a indicação de conexão.

### Etapa 1.9 — Transmitir sem bloquear a aquisição

**Enunciado:** implemente um buffer circular TX de 128 bytes e transmita pela interrupção de registrador de dados vazio. A função de envio deve aceitar uma mensagem completa somente quando houver espaço para todos os bytes.

**Aceite:** fila cheia retorna falha sem transmitir uma linha parcial. Os índices circulam corretamente. Publique a nova posição de escrita somente após copiar o conteúdo. Desabilite a interrupção TX quando a fila esvaziar. A espera por transmissão não impede a execução do ciclo principal.

### Etapa 1.10 — Tratar erros e limitar a recepção

**Enunciado:** implemente RX circular de 64 bytes, detecção de framing, overrun, paridade e fila cheia. Entregue a indicação de erro ao ciclo principal de forma atômica. Monte comandos em um buffer de 20 bytes e processe até 64 bytes por passagem pelo ciclo principal.

**Aceite:** um erro descarta bytes pendentes, solicita parada e inicia descarte até o próximo delimitador. Aceite CRLF. Rejeite caracteres fora da faixa ASCII imprimível, exceto os delimitadores tratados. Tráfego contínuo não impede o atendimento dos sensores.

### Etapa 1.11 — Implementar diagnóstico do encoder

**Enunciado:** mantenha contadores de bordas A/B e transições inválidas. Crie uma leitura atômica dos contadores e informe os níveis atuais e os pull-ups habilitados. Ao receber `DIAG`, zere o acionamento antes de responder.

```text
ENCODER,A,B,bordas_A,bordas_B,invalidas,pullup_A,pullup_B
```

**Aceite:** a resposta possui identificação e sete valores. Girar manualmente o eixo altera os contadores. O diagnóstico não aplica PWM positivo. Esses contadores são acumulativos nesta versão e podem circular quando atingem o limite do tipo escolhido.

### Etapa 1.12 — Integrar o ciclo principal

**Enunciado:** reúna inicialização, comandos, LED e medições no `main.c`. Configure os periféricos antes de liberar interrupções. Separe recepção, execução de comando, diagnóstico e formatação de telemetria em funções.

**Aceite:** inicialização mantém o motor desligado; comandos continuam atendidos entre amostras. Use buffers de tamanho definido e mantenha textos constantes de formatação na Flash quando apropriado ao AVR. Confira o relatório de Flash e RAM e justifique os tamanhos dos buffers considerando os 2 KB de SRAM do Nano.

## 2. Painel Python — serial, interface e CSV

Referências locais: [app.py](dashboard/app.py), [protocol.py](dashboard/protocol.py) e [csv_recorder.py](dashboard/csv_recorder.py).

### Etapa 2.1 — Validar e converter a telemetria

**Enunciado:** Implemente `decode_line(line)` sem depender da interface gráfica.

Confira identificação, versão, número de campos, inteiros e faixas. Rejeite intervalo e CPR iguais a zero.

```text
ângulo = (contagem % CPR) × 360 / CPR
RPM = delta × 60000 / (intervalo_ms × CPR)
tensão = ADC × Vref / 1023
corrente = (tensão - zero) / sensibilidade
```

**Aceite:** a linha de exemplo do etapa 1.7 produz ângulo de 0° e rotação de 20 RPM. Rejeite calibração não finita, Vref não positiva e sensibilidade não positiva. Corrente negativa pode ser um resultado válido.

### Etapa 2.2 — Reconstruir linhas fragmentadas

**Enunciado:** Acumule bytes recebidos até encontrar `\n`, com limite de tamanho.

**Aceite:** uma mensagem recebida em três fragmentos produz uma amostra. Duas mensagens na mesma leitura produzem duas amostras. Uma linha inválida não impede a seguinte. Leia sem esperar indefinidamente pela serial.

### Etapa 2.3 — Montar a interface

**Enunciado:** Crie seleção de porta, conectar/desconectar, barra PWM, Iniciar, Parar e indicadores de ângulo, RPM, ADC e corrente.

Use `after()` para executar ciclos curtos de aproximadamente 20 ms. Não coloque `while True` ou `sleep()` dentro de callbacks.

**Aceite:** a janela continua respondendo enquanto chegam dados. Abrir ou reconectar não inicia o motor. O botão Iniciar só libera o acionamento após telemetria recente.

### Etapa 2.4 — Renovar comandos e tratar desconexões

**Enunciado:** Envie PWM a cada 200 ms durante o acionamento e `PING` durante a conexão em repouso.

**Aceite:** um segundo sem telemetria solicita parada e exige novo clique em Iniciar. Fechar ou desconectar solicita parada e fecha a porta. Registre o PWM realmente enviado, além da posição da barra.

### Etapa 2.5 — Gravar CSV

**Enunciado:** Grave tempo relativo, tempo do Arduino, PWM enviado/aplicado, ADC, tensão, corrente, contagem, ângulo e RPM.

Reproduza inicialmente a gravação de 100 ms da `main`, selecionando amostras recebidas pelo relógio do Arduino. Não invente pontos para preencher intervalos perdidos. Congele a calibração durante a gravação.

**Aceite:** a primeira linha tem tempo relativo zero. Sem calibração, ADC continua sendo salvo e corrente fica vazia. Erro de escrita encerra a gravação com uma mensagem. Reinício do Arduino encerra o arquivo atual para não misturar linhas do tempo.

### Etapa 2.6 — Finalizar os estados da interface

**Enunciado:** implemente indicação de desconectado, aguardando dados, conectado e acionamento ativo. Permita atualizar ou digitar a porta. Atualize a descrição da barra em valor absoluto e percentual. Exiba erros de comunicação e de arquivo em mensagens do painel.

**Aceite:** Parar zera a barra e solicita parada imediata; reconectar não recupera uma referência antiga. Sem calibração, ADC e demais indicadores continuam disponíveis. Desconectar encerra a gravação, limpa os indicadores e bloqueia Iniciar. Uma escrita serial incompleta é tratada como falha.

## 3. Gráficos em tempo real — integrar sem travar o painel

Referências locais: [live_plot.py](dashboard/live_plot.py) e sua integração em [app.py](dashboard/app.py).

### Etapa 3.1 — Guardar o histórico

**Enunciado:** Crie `LiveSamples` com uma `deque` limitada a 5000 amostras.

Guarde tempo relativo, PWM enviado, PWM aplicado, RPM, corrente e intervalo da medição. Alimente o histórico com todas as amostras válidas, independentemente da seleção usada pelo CSV.

**Aceite:** repetir o mesmo timestamp não duplica o ponto. A passagem de `4294967290` para `4` representa 10 ms. Uma volta para um tempo anterior, incompatível com esse avanço modular, limpa o histórico e começa outra linha do tempo.

### Etapa 3.2 — Selecionar a janela visível

**Enunciado:** Implemente `window(seconds)` para retornar os pontos dos últimos 1, 2, 5 ou 10 segundos.

Insira uma quebra com `NaN` quando a distância entre pontos superar 1,5 vez o intervalo esperado da amostra atual.

**Aceite:** os pontos preservam seus timestamps reais. Uma falha de comunicação aparece como interrupção da curva, sem interpolar medições inexistentes.

### Etapa 3.3 — Desenhar com Matplotlib

**Enunciado:** Crie uma janela `Toplevel` com rotação e PWM na parte superior e corrente na parte inferior.

Use eixos verticais separados para RPM e PWM, curva em degraus para os comandos e pontos nas medições. Atualize os objetos de linha existentes, em vez de criar uma figura a cada amostra.

**Aceite:** os eixos têm unidades; PWM enviado e aplicado são distinguíveis; sem calibração, a corrente fica sem pontos e aparece uma orientação para preencher os parâmetros.

### Etapa 3.4 — Separar aquisição e desenho

**Enunciado:** Atualize o desenho a cada 100 ms, sem reduzir a quantidade de medições guardadas.

**Aceite:** o histórico recebe amostras a cada 50 ms mesmo com desenho a cada 100 ms. Pausar a visualização mantém recepção, comandos e gravação CSV ativos. Fechar o gráfico cancela seu callback; reabri-lo funciona.

### Etapa 3.5 — Integrar ao painel

**Enunciado:** Acrescente o botão de gráfico, reutilize uma janela já aberta e limpe o histórico ao conectar ou iniciar um novo CSV.

**Aceite:** a primeira amostra após iniciar CSV tem tempo relativo zero nas duas saídas. O gráfico recebe todas as amostras; o CSV mantém a seleção de 100 ms desta versão. Encerrar o painel fecha o gráfico e cancela suas atualizações.

**Pergunta:** por que amostrar a cada 50 ms e desenhar a cada 100 ms não significa necessariamente perder metade dos dados?

## 4. Ferramenta de diagnóstico por terminal

### Etapa 4.1 — Criar a aquisição de diagnóstico

**Enunciado:** desenvolva `diagnose_encoder.py` com opções `--port` e `--seconds`. Abra a serial a 115200 baud e envie `STOP` e `DIAG` a cada 0,5 s durante a duração solicitada. O painel precisa estar fechado para liberar a porta.

**Aceite:** aceite durações maiores que zero e de até 300 s. Leia telemetria e diagnóstico sem confundir seus formatos. Linhas malformadas são ignoradas. O programa nunca envia PWM positivo.

### Etapa 4.2 — Apresentar resultados e encerrar

**Enunciado:** mostre níveis A/B, bordas, transições inválidas e pull-ups; complemente com a última contagem, RPM e PWM recebidos na telemetria.

**Aceite:** ao finalizar, tente enviar `DISCONNECT` e feche a porta mesmo em saída excepcional. Ausência de telemetria válida produz mensagem de falha. Documente um procedimento de giro manual para investigar canal sem bordas, sentido e resolução por volta.

## 5. Ferramenta de gráficos a partir de CSV

### Etapa 5.1 — Ler e validar arquivos

**Enunciado:** desenvolva `ExperimentData` e `read_csv(path)` em `plot_csv.py`. Leia as colunas `tempo_s`, `pwm_enviado`, `pwm_aplicado`, `velocidade_rpm` e `corrente_a`. Aceite UTF-8 com BOM. Corrente vazia representa ausência de medição.

**Aceite:** rejeite arquivo sem amostras, coluna ausente, linha incompleta, valor não numérico, infinito, tempo negativo ou não estritamente crescente e PWM fora de 0–255. A mensagem identifica a linha e a causa quando aplicável. Preserve corrente ausente como `NaN`.

### Etapa 5.2 — Gerar as figuras

**Enunciado:** crie três gráficos alinhados no tempo: PWM enviado/aplicado, RPM e corrente. Use degraus para PWM, unidades nos eixos e legenda. Para o CSV de 100 ms desta versão, interrompa as curvas quando o intervalo entre amostras superar 150 ms.

**Aceite:** não interpole dados perdidos. Um arquivo com uma única amostra gera figura válida. Se toda corrente estiver ausente, mostre essa condição no gráfico. Separe preparação dos dados e criação da figura.

### Etapa 5.3 — Implementar a linha de comando e exportação

**Enunciado:** aceite caminho opcional do CSV, `--salvar destino` e `--sem-janela`. Quando não houver caminho, abra um seletor de arquivo. Exporte PNG, PDF ou SVG conforme o destino.

**Aceite:** cancelar o seletor encerra sem erro. `--sem-janela` exige origem e destino e funciona com backend sem interface gráfica. Rejeite usar o CSV de origem como destino da figura. Informe quantidade de amostras, intervalo temporal e ausência de corrente. Erros encerram com código diferente de zero, sem deixar figuras abertas. A ferramenta não acessa a serial.

## 6. Verificação do sistema atual

### Etapa 6.1 — Verificar as regras do firmware no computador

**Enunciado:** use `tests/test_control.c` para verificar parser, timeout e decodificação do encoder sem periféricos AVR. Mantenha essas regras separadas do acesso a registradores para permitir compilação no computador.

**Aceite:** cubra extremos de PWM, números longos, entrada inválida, parada e renovação do prazo. Verifique o instante anterior ao timeout e o instante em que ele zera a saída. Confira quadratura nos dois sentidos e transição inválida.

### Etapa 6.2 — Verificar processamento e arquivos em Python

**Enunciado:** desenvolva verificações em `test_protocol.py`, `test_csv_recorder.py`, `test_plot_csv.py` e `test_live_plot.py`, usando amostras conhecidas e arquivos temporários.

**Aceite:** cubra conversões físicas, mensagens inválidas, seleção de 100 ms do CSV, ausência de calibração, reinício e passagem do relógio pelo zero. Confira monotonicidade dos tempos lidos e preservação de lacunas. Nos gráficos ao vivo, confira que todas as amostras válidas são guardadas e a janela seleciona o intervalo correto.

### Etapa 6.3 — Demonstrar a integração

**Enunciado:** use uma fonte serial simulada para reproduzir repouso, degrau de PWM, aumento de RPM, corrente variável, linha fragmentada, silêncio e reinício. Depois confira no hardware os sinais de PWM e encoder e faça um ensaio registrado.

**Aceite:** painel, CSV e gráficos apresentam valores compatíveis nos mesmos timestamps. Perder a renovação de comandos zera o PWM no firmware; reconectar exige novo início. Diferencie taxa de aquisição de 50 ms, seleção CSV de 100 ms e desenho de até 10 vezes por segundo. Documente CPR, calibração e observações do ensaio.

## 7. Reconstrução da versão anterior preservada

Esta trilha cobre o software existente em `versao_anterior/`. Faça-a em uma cópia separada após concluir o sistema atual. Seus protocolos e seus estados de controle são diferentes dos usados nas etapas 1–6.

Referências: [firmware anterior](versao_anterior/firmware), [painel anterior](versao_anterior/dashboard) e [especificação do protocolo v2](versao_anterior/docs/protocolo_serial.md).

### Etapa 7.1 — Criar controle com habilitação e rampa

**Enunciado:** implemente `control_t`, habilitação, parada, referência percentual, timeout e rampa. `ARM` habilita em zero; `SET` aceita 0–100 apenas habilitado; `PING` renova o prazo apenas habilitado; `STOP` desabilita e zera imediatamente.

Converta percentual em alvo PWM com arredondamento e limite configurado. Faça a rampa subir ou descer com taxa fixa equivalente a percorrer 0 até `PWM_MAX` em 5000 ms, usando uma atualização por milissegundo.

**Aceite:** mudar o alvo não cria salto de PWM. Parar não espera a rampa. Timeout de 1000 ms desabilita e registra falha de comunicação. `PING` não rearma. Aritmética intermediária comporta os valores máximos.

### Etapa 7.2 — Implementar comandos identificados

**Enunciado:** desenvolva parser estrito para `ARM id`, `SET id percentual`, `PING id` e `STOP id`. Aceite IDs de 1 a 65535 e gere ACK JSON com o ID correspondente, resultado e código da operação.

**Aceite:** rejeite sinal, unidades, argumentos extras e valores fora dos limites. Comando inválido não renova timeout. Erros de recepção e linha excessiva cortam a saída. Considere os buffers desta versão: RX 64 bytes, TX 512 bytes e comando de até 39 caracteres. Preserve envio completo ou descarte completo de cada linha.

### Etapa 7.3 — Adquirir sensores por janela

**Enunciado:** mantenha encoder x4 com contagem de erros e bordas. Configure ADC em execução contínua com interrupção e acumule soma, quantidade, mínimo e máximo. Faça leitura e reinicialização atômica da janela ADC.

**Aceite:** a média é arredondada; quantidade zero é tratada explicitamente; a soma não transborda dentro da quantidade admitida. As bordas por canal são entregues e zeradas a cada captura; contagem e erros acumulados seguem a semântica documentada. Explique a diferença entre esta aquisição e a média de oito conversões do firmware atual.

### Etapa 7.4 — Publicar identificação e dados JSON

**Enunciado:** envie `hello` uma vez por segundo com dispositivo, protocolo 2, limite PWM, rampa e período. Publique `data` nominalmente a cada 20 ms com sequência, tempo, intervalo, encoder, delta, estatísticas ADC, PWM, referência, habilitação, falha, erros de encoder, descartes e atrasos.

**Aceite:** respeite os campos e tipos descritos em `docs/protocolo_serial.md` da versão anterior. Contabilize mensagens descartadas e janelas atrasadas. Use tempo e delta da placa para velocidade. Documente que os sinais são capturados em sequência e não são simultâneos por hardware.

### Etapa 7.5 — Implementar o decodificador de formatos

**Enunciado:** construa `TelemetryStream` em `versao_anterior/dashboard/protocol.py`. Reconheça identificação, ACK e dados JSON v2, além do formato antigo de cinco colunas `tempo_ms,acs_adc,acs_volts,encoder_contagem,pwm`.

**Aceite:** reconstrua mensagens fragmentadas, trate entradas malformadas e mantenha os formatos identificáveis. No formato antigo, calcule intervalo e delta entre mensagens consecutivas; a primeira amostra não tem velocidade. Não invente campos ausentes nem envie comandos `g` ou `p` automaticamente. Dados podem ser exibidos antes da identificação, mas o controle exige firmware compatível.

### Etapa 7.6 — Criar a lógica de controle no computador

**Enunciado:** implemente `MotorControl` separadamente do Tkinter, recebendo uma função de escrita e um relógio substituível. Gere IDs circulares de 1 a 65535, acompanhe comandos pendentes e espere ACK de `ARM` antes do primeiro `SET`.

**Aceite:** envie `PING` a cada 200 ms e limite `SET` a 10 Hz. ACK ausente por 800 ms ou dados ausentes por 500 ms solicitam parada e bloqueiam novos movimentos. Conectar nunca inicia o motor. Confirme a parada e trate falha reportada pelo firmware. Escrita incompleta é erro.

### Etapa 7.7 — Construir o painel anterior

**Enunciado:** desenvolva seleção manual e procura automática de portas candidatas Arduino/CH340/FTDI. Integre o decodificador e `MotorControl` a uma interface com percentual, habilitar, parar, estado e indicadores de qualidade.

**Aceite:** permitir visualização da telemetria independe da habilitação do controle. Exiba última linha, formato, tempo, encoder, ADC, tensão, PWM, falhas e perdas. A procura por portas não bloqueia o Tkinter. Falha do controle não fecha por si só o fluxo de visualização. Ao reconectar, solicite parada e exija nova habilitação. Esta versão anterior não recebe as funções de CSV e gráficos das etapas 2–5.

### Etapa 7.8 — Verificar o conjunto anterior

**Enunciado:** reconstrua as verificações de `versao_anterior/tests/`: `test_control.c`, `test_protocol.py`, `test_motor_control.py` e `test_dashboard.py`. Use relógio e transporte simulados para os prazos e ACKs.

**Aceite:** confira rampa, timeout, habilitação, ACK atrasado ou ausente, perda de dados, formato antigo e prevenção de acionamento ao conectar. Demonstre que o painel atual não é intercambiável com o firmware anterior sem uma adaptação explícita de protocolo.

## 8. Entrega final

**Enunciado:** entregue as duas versões em pastas distintas, com instruções de compilação, dependências, execução, testes e protocolo correspondente. Para a versão atual, inclua um CSV e figuras geradas pelas duas modalidades de visualização. Explique como reproduzir os diagnósticos e os cenários de falha.

**Aceite:** cada módulo do inventário inicial tem uma implementação e uma etapa de verificação. Diferencie funções efetivamente implementadas de melhorias desejadas. Backups `.hex` são artefatos históricos; os exercícios de firmware correspondem aos fontes disponíveis, sem presumir equivalência com esses binários.

O alvo é acionamento manual por PWM e medição. Nenhuma das trilhas exige PID ou controle automático de RPM. No sistema atual, PWM não limita corrente e não há corte por sobrecorrente; o timeout zera o acionamento elétrico, mas não garante parada mecânica imediata.
