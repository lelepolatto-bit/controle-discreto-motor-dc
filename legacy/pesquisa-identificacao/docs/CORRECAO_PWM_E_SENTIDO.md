# Correção do sentido e retorno ao PWM completo

Atualização em 14/11/2026, após os ensaios de pesquisa.

## Causa do problema

O CSV manual recente registrava `pwm_enviado=255` e `pwm_aplicado=0`. A placa
estava com `nano_pesquisa`, que recusava valores acima de 110 e mantinha uma
trava de corrente. O painel antigo ainda permitia escolher 255.

Também havia sido invertida a ponte para tornar a rotação lida positiva. Isso
mudava o sentido físico; nos ensaios, os dois sentidos tiveram comportamentos
diferentes.

## Sentido positivo corrigido

A configuração atual usa:

```c
#define MOTOR_DIRECTION 1
#define ENCODER_SIGN -1
```

`MOTOR_DIRECTION=1` coloca IN1 alto e IN2 baixo, no sentido que sustentou giro
nos ensaios. `ENCODER_SIGN=-1` ajusta somente a convenção de contagem. Assim,
a rotação desse sentido aparece positiva sem trocar as entradas da ponte.

A contagem, o ângulo e o RPM enviados pelo firmware seguem a nova convenção.
Os CSVs e modelos históricos não foram alterados. Para comparar com os dados
antigos do mesmo sentido físico, use `RPM_novo = -RPM_antigo`.

O alias histórico `nano_pesquisa_oposto` continua disponível, mas utiliza o
sentido inicial que agora é o padrão positivo. Para outras configurações de
sentido, altere `MOTOR_DIRECTION` de forma explícita, mantendo a convenção do
encoder independente.

## Teste real do sentido

Antes de liberar o modo manual completo, foi feito um teste do app real com
PWM 64 durante 5 segundos, seguido de parada:

- Velocidade média de regime: **+107,93 RPM na saída**.
- Contagem final positiva: **12881**.
- Sem erros de interface.
- PWM e RPM finais em zero.

Registros: [CSV](../dados/pesquisa/correcao_sentido_20261114/validacao_painel.csv)
e [metadados](../dados/pesquisa/correcao_sentido_20261114/validacao_painel.json).
Esse teste utilizava os limites de pesquisa que ainda estavam ativos naquele
momento; a configuração de direção e o sinal foram mantidos na versão normal.

## Versão normal solicitada: 0 a 255

Foi gravado o ambiente **`nano_novo`**, definido como padrão do PlatformIO:

- PWM permitido: **0 a 255**, com 255 representando o máximo/100%.
- `RESEARCH_MODE=0`: sem limite experimental de 110 e sem corte experimental por ADC/corrente.
- Telemetria: **10 ms / 100 Hz**.
- Timeout por perda dos comandos PWM: **1000 ms**.
- Botão PARAR, comando STOP, parada na desconexão e tratamento de erro serial mantidos.
- Inicialização com motor desabilitado.

A alimentação e a capacidade elétrica da ponte não mudaram. A retirada desses
cortes de software foi solicitada pelo usuário; ela não transforma a L298 em
um driver de maior corrente. O pico nominal anterior de 2,69 A e os limites da
ponte estão registrados no relatório dos ensaios.

Os ambientes de pesquisa permanecem no projeto para reprodução dos testes,
com seus limites próprios. Eles não são o firmware atualmente gravado.

## Sincronização com o painel

O firmware responde ao comando `STATUS` e publica sua configuração uma vez
por segundo. Exemplo do modo normal atual:

```text
STATUS,1,255,0,0,-1,1,10,1000
```

Ordem dos campos: identificação, versão, PWM máximo, modo pesquisa, trava de
corrente, sinal do encoder, direção física, intervalo de amostragem e timeout.

O app recebe esses parâmetros, ajusta o limite da barra e mostra o modo e a
faixa na conexão e no título do controle. Ele aguarda a configuração antes de
liberar Iniciar. A repetição dos comandos passou a ser a cada 100 ms.

No modo normal, a barra permite 255 e indica 100%. Se for usado um firmware de
pesquisa, o app respeita o limite anunciado e informa a trava de corrente.
Uma referência antiga maior que o novo limite provoca parada, em vez de ser
convertida automaticamente em acionamento no limite.

Os roteiros automáticos de pesquisa agora verificam o modo anunciado e recusam
executar no firmware normal sem as proteções esperadas por esses roteiros.

## Compilar e gravar novamente

Na raiz do projeto:

```bash
~/.platformio/penv/bin/pio run -d firmware -e nano_novo
~/.platformio/penv/bin/pio run -d firmware -e nano_novo -t upload --upload-port /dev/ttyUSB0
```

Feche o painel antes do upload e reabra-o após atualizar os arquivos Python.
O ambiente padrão também permite usar `pio run -d firmware`.

## Verificação final

- 25 testes Python passaram, incluindo sincronização de limites e envio simulado de PWM 255.
- Os testes C de parser, timeout e convenção do encoder passaram.
- Upload normal verificado: **4092 bytes de Flash**, **298 bytes de RAM estática** informados pelo build.
- A placa real anunciou `pwm_max=255`, `research=0`, `current_trip=0`, sinal −1 e direção +1.
- A interface real reconheceu a faixa completa e indicou 100% ao selecionar 255.
- Essa verificação de configuração não acionou o motor em PWM 255; nenhum PWM foi enviado nesse teste real.
- Motor deixado parado, último comando DISCONNECT e porta liberada.

A verificação da configuração está em [verificacao_pwm_completo.json](verificacao_pwm_completo.json).
