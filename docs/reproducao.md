# Guia de reprodução

## Reproduzir os resultados registrados

1. Instale Python 3 com as bibliotecas de [análise](../matlab/README.md#ordem-de-execução). Comece por `analise.py` para C0–C6 e execute `analise_119g.py` para o ensaio com 119,31 g. Confira os CSVs de saída e as figuras com o [acervo de resultados](../results/README.md).
2. Execute os [scripts MATLAB](../matlab/README.md) na ordem identificação, modelagem, discretização e controle. Use Control System Toolbox para sintonia e Simulink para reconstruir e rodar o [modelo de blocos](../simulink/README.md).
3. Para traçar um CSV de motor já registrado pelo painel, use Matplotlib por meio do próprio plotador. Este comando roda na raiz do repositório com as dependências do dashboard instaladas.

```bash
mkdir -p data/local
.venv/bin/python dashboard/plot_csv.py \
  data/raw/telemetria/varredura_tempo_20261203_140045_650419.csv \
  --sem-janela --salvar data/local/registro-motor-119g.png
```

## Preparar a montagem física

1. Separe motorredutor RE40/GP52C, disco, eixo, acoplamento, base, suportes, massas, encoder incremental, Nano, BTS7960, ACS712, MPU, fonte CC com limitação de corrente, corte físico, USB e multímetro. [Ferragens e fotos](../mechanical/README.md) · [Componentes e ligações](../hardware/README.md)
2. Com a alimentação cortada, fixe a base, alinhe o encoder, verifique disco e acoplamento girando à mão e confira se o parafuso está retido no raio previsto. Proteja a zona de partes rotativas, mantenha fios e mãos fora do alcance e aguarde a parada total antes de tocar o disco.
3. Conecte potência e sinais conferindo cada terminal com o respectivo esquema. Verifique continuidade, polaridade, GND comum, faixa de corrente e tensão dos módulos. Confirme que o corte físico interrompe a alimentação do driver e posicione-o ao alcance do operador. Use a limitação da fonte adequada à montagem. Os valores experimentais de PWM, corrente e tensão documentam aqueles ensaios.
4. Aplique apenas USB/lógica para verificar placa, comunicação e leituras iniciais com a potência do motor cortada. Confirme posição do disco, polaridade do encoder e parada via interface. A parada por software com a ponte desabilitada deixa o conjunto desacelerar por inércia.

## Compilar e gravar

Instale PlatformIO Core. Na raiz, teste a compilação para o ambiente do seu bootloader. Por exemplo, para um Nano com bootloader novo:

```bash
pio run --project-dir firmware -e nano_novo
pio run --project-dir firmware -e nano_novo -t upload --upload-port /dev/ttyUSB0
```

Para bootloader antigo, selecione `nanoatmega328`. Substitua a porta pelo dispositivo efetivamente enumerado no Linux ou `COMn` no Windows. Feche o dashboard antes do upload. Compile e grave com potência cortada. Use o mesmo protocolo e a mesma taxa serial no firmware e no computador.

## Calibrar e gravar um ensaio

1. Abra o [dashboard](../dashboard/README.md), selecione a porta serial enumerada, conecte e aguarde a telemetria. Confirme que indica PWM zero.
2. Marque uma posição de referência e gire uma volta manual com o acionamento desenergizado. Registre contagem, sentido e CPR efetivo. Com motor sem corrente, meça Vref e o nível de zero do ACS712. Use um multímetro em série e pontos conhecidos dentro da faixa de operação para estimar sensibilidade. Registre quais colunas são medidas e quais são derivadas.
3. Fixe o MPU no ponto de medição, registre orientação dos eixos e verifique os campos de aceleração, giro e temperatura em repouso. Registre se há lacunas antes de iniciar.
4. Escolha um nome novo no painel e inicie a gravação com o motor parado. Energize o driver e teste um PWM baixo dentro da capacidade verificada da montagem. Em caso de giro irregular, folga, vibração excessiva ou falha de telemetria, interrompa a alimentação física.
5. Conforme a capacidade verificada do conjunto, execute patamares e anote horário, massa, raio e identificação da configuração. A campanha de referência usou 50 a 250 em passos de 10, terminando em 255. O painel também oferece gravação para ensaios manuais.
6. Comande **PARAR**, deixe registrar a desaceleração, corte a alimentação de potência e só então finalize os CSVs. Preserve os arquivos e os logs da sessão. Mantenha os brutos em seu acervo e direcione transformações a uma área de saída. [Protocolo das campanhas e variáveis](ensaios.md)

## Verificação sem motor

No ambiente Python com dependências do dashboard, execute `python -m unittest discover -s tests -v`. Para o teste de lógica em C no Linux:

```bash
gcc -std=c11 -Wall -Wextra -Werror -I firmware/include \
  tests/test_control.c firmware/src/control.c firmware/src/command.c \
  -o /tmp/controle-discreto-teste
/tmp/controle-discreto-teste
```

O build PlatformIO verifica a compilação para os dois ambientes. A validação com carga exige a montagem, a medição e as proteções descritas acima.
