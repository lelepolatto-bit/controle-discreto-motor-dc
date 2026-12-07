# Telemetria para medições

O app exibe dados ao vivo e permite controle manual pela barra com firmware v2.
Não grava CSV nem implementa PID. Para a análise, use o PWM aplicado recebido,
pois a referência selecionada na barra passa pela rampa de 5 s no Nano.
Os dados devem ser interpretados conforme o formato identificado na tela.

## Encoder

No firmware C v2, a contagem é x4. O encoder de 360 PPR por canal resulta em
1440 contagens/volta; RPM é `de × 1000 / dt × 60 / 1440`. Confirme girando uma
volta completa. Se 360 já representar a contagem após x4, a conversão precisa ser
ajustada. O sinal depende da ordem A/B; uma redução mecânica também altera a
relação entre a rotação do encoder e a do eixo de saída.

No firmware antigo, o monitor conhece apenas tempo e contagem acumulada. Mostra
contagens/s calculadas entre amostras, sem presumir qual decodificação é usada.
Essa contagem não prova que nenhuma borda se perdeu em alta rotação.

## Sensor de corrente

O sensor foi informado como 2 A, sem sensibilidade confirmada. Por isso, o
monitor não converte para ampères. Mostra ADC e tensão: no firmware antigo, usa
a tensão recebida; no firmware C, estima `ADC × 5 / 1023`, assumindo AVcc nominal
de 5 V. Para calibrar corrente, ainda serão necessários modelo/sensibilidade e
zero medido sem corrente. ADC próximo de zero ou 1023 merece verificar a ligação,
alimentação e faixa do sensor; receber dados não comprova que o sensor funciona.

O sensor no caminho +12 V → sensor → alimentação do driver mede a corrente de
entrada do driver. Isso não equivale automaticamente à corrente de armadura
nas fases de recirculação. Um sensor de 2 A não cobre os 6 A nominais informados
para o motor; limite de PWM não substitui limite de corrente.

## Intervalo e qualidade

Firmware C: janelas nominais de 20 ms, média/mínimo/máximo de cerca de 192
conversões ADC por janela. `dt` registra o intervalo efetivo; `n` informa o número
de conversões. Sequência, erros do encoder e perdas de transmissão ajudam no
diagnóstico. O app calcula velocidade pelo tempo do Nano, não pelo tempo de chegada USB.

50 Hz de saída não resolve necessariamente transitórios elétricos rápidos.
A média não substitui filtro antialias dimensionado. PWM é comando aplicado,
não medição de tensão nos terminais. Considere essas limitações ao modelar o motor.
