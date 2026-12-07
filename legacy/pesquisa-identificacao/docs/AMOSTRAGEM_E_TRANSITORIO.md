# Amostragem de 10 ms e visualizacao do transitorio

O firmware atual ja envia uma amostra a cada 10 ms, ou 100 Hz. O painel recebia
todas, mas selecionava apenas uma a cada 100 ms para gravar. Esse descarte
reduzia o CSV a 10 Hz. Agora o painel grava todas as amostras recebidas,
aumentando em dez vezes a resolucao temporal do arquivo.

## Alteracoes para refazer manualmente

1. Em `dashboard/csv_recorder.py`, o intervalo padrao passou a `None`: salvar
   cada amostra recebida. A decimacao so ocorre se uma ferramenta pedir
   explicitamente `interval_ms=100`, por exemplo. `capture_idle.py` declara
   seus intervalos explicitamente para preservar a finalidade daquele teste.
2. O tempo continua vindo do Arduino, com origem na primeira amostra gravada.
   Instantes repetidos sao ignorados; lacunas reais permanecem no arquivo.
   Nao ha preenchimento de pontos ausentes.
3. Foram acrescentadas as colunas `intervalo_amostra_ms` e `encoder_delta`,
   respectivamente o intervalo efetivo de medicao e a variacao da contagem.
   As colunas anteriores foram mantidas para compatibilidade.
4. `dashboard/app.py` informa o periodo anunciado pela placa ao iniciar a
   gravacao. O ciclo da interface continua em 20 ms, mas processa e grava
   cada linha recebida, inclusive quando chegam varias no mesmo ciclo.
5. `dashboard/plot_csv.py` abre a visao completa e, havendo mudanca de PWM,
   outra figura ampliando o primeiro degrau. As lacunas sao detectadas pelo
   intervalo predominante do proprio arquivo, em vez de supor 100 ms.

O firmware permanece com `SAMPLE_PERIOD_MS=10UL`, PWM ate 255 e o sentido
positivo ja configurado. Nao foi necessario compilar ou regravar para esta
correcao. A resolucao do ADC e o numero de pulsos do encoder permanecem iguais.

## Como usar

Reinicie o painel, conecte a placa e grave um CSV novo. Comece a gravacao antes
de alterar o PWM, preservando o estado inicial e o regime final. As amostras
descartadas em arquivos antigos de 100 ms nao podem ser recuperadas.

Na raiz do projeto, com as dependencias de `dashboard/requirements-plot.txt`:

```bash
python3 dashboard/plot_csv.py dados/ensaio.csv
```

Para escolher o segundo degrau, mostrando 0,2 s antes e 0,8 s depois:

```bash
python3 dashboard/plot_csv.py dados/ensaio.csv --degrau 2 --antes 0.2 --depois 0.8
```

Cada mudanca de `pwm_aplicado` conta como um degrau, inclusive parada e pequenos
ajustes da barra. O zero do recorte corresponde a primeira amostra que informa
o novo PWM aplicado, com a incerteza temporal de amostragem correspondente.

Para recortar por tempo absoluto ou exportar sem janela:

```bash
python3 dashboard/plot_csv.py dados/ensaio.csv --inicio 9.8 --fim 10.8
python3 dashboard/plot_csv.py dados/ensaio.csv --salvar dados/ensaio.png --sem-janela
```

A ultima chamada salva a visao completa e `ensaio_transitorio.png`. Os pontos
das curvas sao amostras reais; a linha apenas os conecta. Nao ha suavizacao ou
criacao de amostras intermediarias.

## Encontrar tau no grafico de velocidade

Para uma resposta aproximadamente de primeira ordem, estime a media de RPM
antes do degrau, `y0`, e a media no patamar final, `y_inf`. Calcule:

```text
y_tau = y0 + 0.632 * (y_inf - y0)
tau = t_cruzamento - t_degrau
```

Localize o primeiro cruzamento coerente de `y_tau` no transitorio. A expressao
tambem funciona para degraus descendentes ou RPM negativas. Havendo atraso
puro perceptivel, separe esse atraso: o tempo de cruzamento desde o degrau
corresponde aproximadamente a atraso + tau. Com ruido, prefira ajustar o modelo
a varios pontos/degraus em vez de concluir pelo primeiro ponto que cruza o nivel.

Uma constante de tempo de aproximadamente 60 ms teria apenas 0,6 intervalo no
CSV antigo de 100 ms; com 10 ms, ha cerca de seis intervalos por tau. Isso
melhora a observacao do transitorio mecanico, mas nao garante capturar a dinamica
eletrica rapida da corrente. Quantizacao do encoder e ruido ainda limitam o
ajuste. A velocidade atual e calculada pela contagem em cada janela de 10 ms;
com 1440 contagens/volta, uma contagem equivale a aproximadamente 4,17 RPM
no eixo de saida. O tau observado descreve a bancada com sua carga e reducao.

## Exemplo real e verificacoes

Esta figura usa o segundo degrau do arquivo historico
[`10_identificacao_local.csv`](../dados/pesquisa/ativos_20261114/10_identificacao_local.csv),
que ja havia sido adquirido a 100 Hz pelo roteiro de pesquisa. O degrau
64 para 80 aparece em t=9,980 s. O sinal negativo e o original daquele ensaio,
anterior a correcao da convencao do encoder; o arquivo nao foi alterado.

![Transitorio real ampliado, amostras de 10 ms](amostragem/transitorio_10ms.png)

Verificacoes desta alteracao:

- 29 testes Python passaram, incluindo preservacao de todas as amostras,
  tempos com lacunas, compatibilidade da decimacao opcional e recorte de degraus.
- O painel Tkinter foi instanciado e recebeu 100 quadros simulados de 10 ms,
  em pares por leitura serial, reproduzindo seu ciclo de 20 ms. O CSV preservou
  as 100 linhas entre 0,000 e 0,990 s. Esse teste valida o software e nao e um
  novo ensaio fisico.
- A leitura das 3992 amostras reais do arquivo acima, a exportacao da visao
  completa com zoom automatico, o segundo degrau e o recorte absoluto passaram.
- A imagem exportada foi inspecionada visualmente.

O Arduino nao estava disponivel em `/dev/ttyUSB*` durante esta alteracao.
Nao houve novo acionamento ou captura fisica. Para verificar a aquisicao atual
na bancada, grave um novo CSV e confira `tempo_s` e `intervalo_amostra_ms`.


## Visualizacao em tempo real no painel

O botao **Grafico em tempo real** abre uma janela com RPM e PWM enviado/aplicado
sobrepostos no painel superior (RPM a esquerda, PWM a direita), e corrente
em amperes no painel inferior. Os dois paineis compartilham o tempo. A janela
fica separada dos comandos do motor para manter o painel simples.

- Escolha 1, 2, 5 ou 10 segundos para acompanhar as amostras mais recentes.
- **Pausar visualizacao** congela as curvas para usar zoom, deslocamento e
  salvamento pela barra do Matplotlib. A aquisicao e o CSV continuam ativos.
- **Retomar visualizacao** volta a acompanhar as amostras mais recentes.
- Fechar o grafico mantem o painel e o gravador funcionando; o botao reabre a janela.
- Ao iniciar um CSV, o historico do grafico e limpo. A primeira amostra gravada
  passa a ser t=0 nos dois. Se a visualizacao estiver pausada, retome para ver
  o novo ensaio.

O historico em memoria usa uma fila limitada a 5000 amostras, suficiente para as
janelas oferecidas na taxa atual de 100 Hz. O arquivo CSV continua completo e
nao tem esse limite. O desenho ocorre ate dez vezes por segundo, enquanto todas
as linhas recebidas continuam sendo processadas e gravadas. A tela inclui cada
ponto de 10 ms da janela, sem suavizacao ou interpolacao. Lacunas interrompem
as curvas; nao recebem pontos inventados. O historico reinicia na reconexao
ou se detectar reinicio do relogio da placa, e trata a volta natural do contador.

Enquanto ha gravacao, a corrente do grafico usa a calibracao fixada no gravador.
Sem gravacao, usa os campos do painel no momento de cada amostra. Sem calibracao
valida, a curva em amperes fica vazia e aparece uma orientacao. Os indicadores
numericos e as outras curvas continuam funcionando.

Implementacao: `dashboard/live_plot.py`, integracao em `dashboard/app.py` e
Matplotlib acrescentado a `dashboard/requirements.txt`. A importacao do Matplotlib
so acontece quando a janela e aberta; se faltar a dependencia, o painel orienta
a instalacao. Nao houve alteracao no firmware.

### Verificacao da janela

Os 32 testes Python passaram, incluindo tres novos testes de historico, lacunas,
retorno do contador e reinicio. Tambem foi executado um teste com Tkinter e
Matplotlib reais e serial simulada, sem acessar o Arduino:

1. Envio de 300 amostras de 10 ms ao longo de aproximadamente tres segundos,
   com o grafico aberto e gravacao CSV ativa.
2. Pausa e retomada da visualizacao durante a aquisicao, sem perda de linhas.
3. Comparacao de tempo, PWM enviado/aplicado, RPM e corrente entre os pontos
   do historico e as linhas do CSV, com igualdade dentro do arredondamento
   de seis casas decimais do arquivo.
4. Fechamento do grafico e recebimento de mais uma amostra: o CSV preservou
   todas as 301 linhas. A reabertura da janela tambem passou.
5. Inspecao do print abaixo. As curvas sao **dados simulados para testar o
   software**, e nao uma medicao ou um modelo identificado do motor.

![Janela real do Tkinter com dados SIMULADOS para verificacao](amostragem/grafico_tempo_real_simulado.png)

A placa continuava indisponivel em `/dev/ttyUSB*` durante esta verificacao.
O proximo ensaio fisico pode ser acompanhado abrindo essa janela no painel,
sem necessidade de recompilar ou regravar o firmware.


## RPM e PWM sobrepostos

O painel ao vivo e o script de CSV agora sobrepoem as curvas de RPM e PWM no
mesmo painel, usando `twinx()` do Matplotlib. O eixo esquerdo, verde, mostra
RPM; o direito, azul, mostra PWM de 0 a 255. A corrente permanece abaixo,
compartilhando o tempo. A legenda identifica PWM enviado, PWM aplicado e rotacao.
As imagens das etapas anteriores deste documento registram o layout anterior.

A sobreposicao ajuda a comparar o instante da mudanca de entrada com o inicio
e a evolucao da resposta, preservando as unidades originais. Alturas iguais
na tela nao representam valores fisicos iguais, pois as escalas sao independentes.
Quando houver PID de velocidade, a referencia de RPM devera ser desenhada
junto com a velocidade medida no eixo de RPM; o PWM sera o esforco de controle
no outro eixo. Esta alteracao nao implementa PID nem modifica o CSV ou a taxa.

Os 32 testes existentes passaram. Foi exportado o segundo degrau do ensaio
historico de 100 Hz, e a janela ao vivo foi verificada com a reproducao de
81 amostras reais do mesmo intervalo. Os pontos foram preservados, RPM e PWM
ocuparam a mesma area, os tempos dos paineis coincidiram e a escala PWM se
manteve fixa. Nao houve acesso a serial fisica ou novo acionamento.

![RPM e PWM sobrepostos: segundo degrau do ensaio historico, anterior a correcao do sinal do encoder](amostragem/transitorio_sobreposto.png)
