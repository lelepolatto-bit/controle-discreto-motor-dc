# Ensaio real de Ke/Kt pelo painel

O ensaio foi realizado em 14/11/2026 pelo `Dashboard` de `dashboard/app.py`,
com `MotorConstantsWindow` e `RegimeCapture`. A serial fisica foi aberta pelo
proprio painel, e os mesmos metodos de inicio, coleta e parada disponiveis
na interface foram utilizados. Nao foram usados dados simulados neste ensaio.

## Resultado

| Grandeza | Valor |
|---|---:|
| PWM enviado e aplicado na coleta | 255 |
| Estabilizacao antes da janela | 5 s |
| Duracao da janela | 20.00 s |
| Amostras | 2001 |
| Intervalos entre amostras | 10 ms, sem lacunas no CSV |
| Tensao manual utilizada | 10.300 V |
| Corrente media | 1.474384 A |
| Desvio padrao populacional da corrente | 0.143129 A |
| RPM media na saida | 287.116858 RPM |
| Desvio padrao populacional da RPM | 9.890655 RPM |
| RPM media estimada no motor, N=6 | 1722.701149 RPM |
| Velocidade angular estimada no motor | 180.400843 rad/s |
| Ra informado, nao medido neste ensaio | 1.350 ohm |
| Ke estimado | 0.04606177 V.s/rad |
| Kt ideal estimado | 0.04606177 N.m/A |

```text
E = 10,3 - 1,35 * 1.474384 = 8.309582 V
Ke = E / 180.400843 = 0.04606177 V.s/rad
Kt = Ke numericamente no modelo ideal em SI
```

O registro manual de 10,3 V foi feito na janela durante a coleta em t=18,61 s.
Ele esta no JSON em `leituras_multimetro_durante_coleta`. Nao e uma serie de
tensao adquirida pelo Arduino: o calculo considera essa tensao constante em
todo o intervalo. O usuario tambem confirmou a leitura no chat.

## Procedencia e calibracao

- [CSV bruto](../../dados/modelagem/ensaio_app_20261114_202140.csv), com 2001 linhas de dados a 100 Hz.
- [Resumo e metadados JSON](../../dados/modelagem/ensaio_app_20261114_202140.json).
- SHA-256 do CSV: `f33b5a87ac83e033ecdf298661e3425396c47a118aa564131a0127acc96ad4ae`.
- Firmware observado: modo normal, limite 255, pesquisa 0, sinal do encoder -1,
  sentido do motor +1, aquisicao 10 ms e timeout de 1000 ms.
- Zero obtido em repouso a PWM0: media de 150 amostras ADC,
  509.726667 contagens, faixa 509..510.
- Vref usada: 5,0 V nominal. Sensibilidade: 0,100 V/A nominal.
- Zero de tensao fixado para o ensaio: 2.491332682 V.
- O firmware nao foi alterado ou regravado. Ao terminar, o painel enviou STOP,
  zerou sua referencia e, ao fechar, enviou DISCONNECT.

![PWM/RPM sobrepostos e corrente: janela real de regime permanente](ensaio_ke_kt_app.png)

## Limites da estimativa

Ra=1,35 ohm ainda e uma leitura de multimetro sem verificacao documentada das
pontas/escovas. Vref e sensibilidade sao nominais; o ganho do sensor nao foi
comparado com amperimetro de referencia. A tensao foi informada manualmente,
e nao adquirida de forma automatica junto a cada corrente/RPM.

A RPM apresentou desvio padrao de 9.89 RPM, e a diferenca
entre as medias do ultimo e do primeiro quarto foi
-2.39 RPM. Os desvios acima descrevem a dispersao
dos dados; nao sao intervalos de confianca das constantes. Um ponto de regime
nao valida Ke para toda a faixa, nem mede torque para validar Kt independentemente.

Nao foram identificados Ra, La, J ou b por este ensaio. As constantes calculadas
sao preliminares e devem ser repetidas com medicoes de Va/Ia/velocidade em outros
patamares e com as calibracoes conferidas.

## Repetir pela interface

1. Abra `python dashboard/app.py`, conecte o Nano e preencha a calibracao de corrente.
2. Selecione o PWM, clique em Iniciar e aguarde o giro estabilizar.
3. Abra **Ensaio Ke / Kt**. Confira Ra, reducao, duracao e tensao inicial informada.
4. Clique em **Iniciar coleta** e escolha um nome novo. O ensaio grava seu proprio
   CSV e JSON; finalize uma gravacao CSV comum antes de inicia-lo.
5. Durante os 20 s, leia o multimetro entre os terminais do motor, preencha Va
   e clique em **Registrar Va agora**. Cada clique guarda o tempo da leitura
   manual; o calculo utiliza o ultimo valor registrado, assumido constante.
6. Ao completar, o motor para e aparecem corrente/RPM medias, Ke e Kt estimado.
7. Mudanca do PWM, PARAR, falha de telemetria ou desconexao interrompem a coleta:
   os dados parciais ficam salvos sem constantes apresentadas como resultado valido.

As constantes nao sao calculadas usando `12 * PWM/255` como se isso fosse uma
medicao de tensao terminal. A janela nao implementa teste de rotor bloqueado.
