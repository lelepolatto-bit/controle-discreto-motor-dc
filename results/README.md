# Resultados e discussão

## Ensaios físicos em malha aberta

No ensaio C0, a faixa estudada passou de aproximadamente 76,6 RPM em PWM 50 a 213,4 RPM em PWM 150 e 422,1 RPM em PWM 255. Os dados de baixa a média velocidade se ajustam bem a uma relação aproximadamente linear. A região de PWM alto mostra mudanças de inclinação e variações entre montagens. O ADC fornece um indicador de corrente, com nível de repouso próximo de 513. O ensaio de multímetro encontrou 7,694 V nos terminais e 3,307 A em PWM 255, em uma série separada. A associação entre carga, corrente e PWM requer comparar patamares equivalentes e controlar as diferenças de montagem e de medição.

![Velocidade média por PWM para as condições da campanha de novembro](figuras/analise-2026-12-03/02_mapa_estatico.png)

Com maior massa ou maior raio, aumenta a amplitude do torque gravitacional. Para PWM 50–100, a amplitude síncrona registrada progride de aproximadamente 0,89 RPM em C0 para 4,14 RPM em C6. Em 03/12, com 119,31 g a 50 mm, a documentação registra cerca de 17,8 RPM para a componente de uma volta, ganho estático de 0,163 rad/s por PWM e constante de tempo de 16 ms estimada pela fase até PWM 180. Incluindo todos os patamares, o mesmo cálculo deu 21,8 ms. A estimativa histórica para C2–C6 é da ordem de 9–10 ms. As diferenças entre os modelos com resistências efetiva e fixa aparecem na previsão de ondulação. O relatório de dezembro estima excesso de aproximadamente 24% para a resistência identificada e 145% para o caso de 1,2 Ω, pela referência de baixa velocidade.

O arquivo dedicado do MPU registra 58.591 linhas e 14.066 marcadas válidas (24,0%). Perdas, defeitos de leitura, orientação de montagem e possíveis saturações restringem inferências sobre a aceleração e o espectro. A janela de 50 ms da velocidade suaviza e atrasa a medição. A exportação para 200 ms reduz a frequência de observação, com risco de aliasing. A constante de tempo de 16 ms é uma estimativa indireta por fase, com dispersão de aproximadamente 11,5–21,4 ms no relatório, e deve ser interpretada no contexto da massa adicional. [Reprocessamento de 119,31 g](../data/processed/reproducao-119g/README.md) · [Relatório da campanha de dezembro](relatorios/COMPARACAO-ENSAIO-119G_v3.pdf)

## Resultados simulados

O modelo nominal de projeto usa 10 ms e a comparação de robustez considera 20 ms com ganho reduzido. O [quadro dos cinco controladores](../docs/controladores.md#degrau-nominal-com-carga) inclui sobressinal, acomodação e rejeição de carga. No ensaio simulado com desbalanceamento periódico, a redução da ondulação da velocidade é mais clara com PI e LQI que em malha aberta. As curvas abaixo foram fornecidas para o manuscrito.

![Comparação simulada em seis painéis, incluindo malha aberta e cinco controladores sob carga periódica](figuras/documento-tecnico/resposta-periodica-119g.png)

## Figuras de origem

| Tema | Arquivo |
| --- | --- |
| Séries temporais de bancada de novembro | [Patamares de PWM e velocidade](figuras/analise-2026-12-03/01_serie_temporal.png) |
| Aquisição motor e vibração de dezembro | [Registro de coleta](figuras/bancada/varredura_tempo_20261203_140045_650419_coleta_com_vibracao.png) |
| Tensão e corrente por PWM | [Medições do multímetro e corrente por PWM](figuras/calibracao/pwm_tensao_corrente_unificado.png) |
| Efeito de massa e raio | [Ondulação por torque](figuras/analise-2026-12-03/04_ondulacao_vs_torque.png) |
| Ajuste da constante de tempo | [Fase por velocidade](figuras/analise-2026-12-03/05_fase_tau.png) · [Custo do ajuste](figuras/analise-2026-12-03/06_ajuste_tau.png) |
| Modelo versus dados e degrau de PWM | [Ajuste em regime](figuras/documento-tecnico/p39-figura-11.png) · [Transitório](figuras/documento-tecnico/p40-figura-12.png) |
| Controladores | [Degrau nominal](figuras/documento-tecnico/p19-resposta-nominal.png) · [Robustez](figuras/documento-tecnico/p48-figura-15.png) · [Variante R=1,2 Ω](figuras/documento-tecnico/p63-figura-24.png) |
| Relatórios, figuras e tabelas | [Relatórios de origem](relatorios) · [Imagens recuperadas do PDF, com página no nome](figuras/documento-tecnico) |

O [relatório da análise de novembro](../data/processed/analise-2026-12-03/RELATORIO-ANALISE.md) documenta medidas e hipóteses intermediárias. Os resultados finais deste repositório seguem os relatórios de modelagem e de 119,31 g identificados acima.
