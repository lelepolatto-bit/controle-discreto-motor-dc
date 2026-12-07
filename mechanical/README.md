# Montagem mecânica

![Render original do CAD da bancada](../images/bancada-cad.jpeg)

[Diagrama anotado sobre uma cópia do CAD](../images/bancada-cad-anotado.svg) · [Vista lateral](../images/montagem-lateral.jpeg) · [Vista geral](../images/montagem-visao-geral.jpeg) · [Detalhe do disco com parafuso](../images/disco-com-massa.jpeg)

| Componente | Função |
| --- | --- |
| Motor Maxon RE40 e redutor GP52C | O motor produz torque eletromagnético. O redutor baixa a velocidade e aumenta o torque disponível no eixo de saída segundo sua relação de transmissão e eficiência. |
| Eixo de saída | Transmite rotação ao disco. Sua referência angular é compartilhada pelo encoder e pela análise de ondulação. |
| Disco ranhurado | Recebe os parafusos em diferentes raios, de modo a modificar a inércia e o desbalanceamento. |
| Acoplamento | Transmite o movimento do disco/eixo ao encoder. O alinhamento evita forçar os eixos e evita contato do disco com a estrutura. |
| Dois suportes e base | Mantêm motorredutor e encoder alinhados. A base fixa o conjunto à bancada e os suportes limitam o movimento das carcaças. |
| Parafusos de desbalanceamento | Aplicam carga gravitacional cíclica quando a montagem está na horizontal. Incluem a configuração de 119,31 g a 50 mm. |
| Encoder incremental | Mede a rotação no eixo de saída. O sensor fornece posição relativa e velocidade pelo incremento de contagem. |

## Efeito da massa e do raio

Para uma massa pontual fixa a raio $r$, o incremento de inércia referido ao disco é $\Delta J=mr^2$. Com eixo horizontal e fase de referência $\theta_0$, a amplitude do torque de carga é $mgr$ e um modelo para a componente periódica é $T_L= mgr\sin(\theta-\theta_0)$. A referência de zero angular define o sinal e a fase da expressão. A 50 mm, 119,31 g correspondem a $\Delta J\approx2{,}98\times10^{-4}$ kg·m² e $mgr\approx0{,}0585$ N·m pelo modelo de massa pontual. O valor de $J$ adotado no projeto é uma estimativa para a planta nominal, baseada em $\tau$.

A montagem deve girar livremente com a potência cortada. Fixe a base, alinhe os eixos, confira a folga do disco e use retenção adequada das massas e uma proteção física antes de acionar. As fotografias documentam a montagem, e os raios confirmados de ensaio constam em [dados e ensaios](../docs/ensaios.md). O acervo disponível fornece o render e as fotografias. Os arquivos CAD editáveis, tolerâncias, cotas de fabricação e especificações de materiais seguem pendentes.

A [malha STL histórica do disco](../legacy/pesquisa-identificacao/dados/identificacao/campanha_20261114_auditoria/brutos/disco.stl) integra o acervo da campanha histórica de identificação. A malha registra a geometria do disco usada na análise daquela campanha.
