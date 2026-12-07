# Controle de velocidade de motor CC com PI/PID, LQI e LQG integral

**Protocolo de bancada • 26/11/2026 • versão pré-coleta comparativa**

A pergunta é como as três estratégias se comportam no mesmo eixo e na mesma faixa de operação ao variar a referência, a carga, o ruído de medição e o período de controle. A unidade experimental é uma execução completa de um perfil com um controlador. As amostras consecutivas de uma execução servem para calcular suas métricas. A dispersão entre execuções descreve a repetibilidade.

## Evidência disponível

O [relatório de bancada](relatorio_bancada_20261126.pdf) reúne três janelas de repouso e um pulso no dashboard, totalizando 2.264 amostras reais. O encoder acusou −81 contagens no piloto com PWM 50. A0 passou de 513 para 535 contagens e o painel enviou parada após 57,1 ms. Houve uma amostra com PWM aplicado. Esse registro verifica a resposta da instrumentação ao acionamento. Ganho estacionário, constante de tempo e corrente de pico continuam indeterminados nesse ensaio. As curvas e o modelo de 14/11 pertencem a uma campanha anterior.

Na tentativa posterior das 18h57, com o perfil anterior de 1 s, o Nano registrou 20 amostras a PWM 50 e 13 a PWM 60. O software enviou STOP ao atingir o critério de desvio de A0 de 32 contagens. A amostra máxima foi de 546 contagens. O trecho final da captura e uma verificação serial separada confirmaram PWM zero. A operadora esclareceu que o valor 360 era uma observação de RPM. A escala do encoder em contagens por volta da saída continua desconhecida. Conservar os deltas e os tempos brutos e adiar a conversão para RPM físico até verificar essa escala. A nova duração de 1,7 s se aplica à próxima aquisição.

## Bancada e instrumentação

A operadora informou fonte de 12 V / 3 A, limitador no motor, corrente máxima de 1,8 A, 6000 RPM no lado do motor e 1000 RPM na saída do redutor. O encoder mede o eixo de saída. Anotar no ensaio o ajuste do limitador e a identificação disponível do motor, redutor, encoder, driver e instrumentos. Registrar a fixação, o estado inicial de carga e a posição do dispositivo físico de corte. Usar sempre RPM do eixo de saída nos gráficos de velocidade.

1. **Escala do encoder.** Com a potência do motor isolada, aguardar telemetria, marcar o eixo de saída e um ponto fixo. Gravar pelo menos dois segundos de repouso. Girar o eixo exatamente uma volta a partir da marca, parar na marca por dois segundos e repetir. Fazer três voltas num sentido e três no outro. A coleta usa o comando STOP e registra contagens inteiras. Analisar com `scripts_analise/conferir_voltas.py`. Comparar cada magnitude com 1440, documentar a resolução da marca e investigar desvios além da incerteza de alinhamento. Se o redutor oferecer resistência, usar um método de referência apropriado ao conjunto. Comparar o RPM com tacômetro no mesmo eixo quando disponível.
2. **Corrente.** Identificar a posição e polaridade do sensor. Registrar corrente nula com alimentação lógica presente por pelo menos 30 s. Medir Vref e OUT em volts com instrumento independente. Comparar vários pontos dentro da faixa permitida com um amperímetro de referência apropriado à forma de onda e ao ramo medido. Registrar o método, as faixas dos instrumentos e se os valores são médios ou RMS. Ajustar tensão em função de corrente (intercepto e inclinação), reportar resíduos e verificar em outro ponto. Preservar ADC e corrente com sinal. Usar o limite em zero somente na exibição.
3. **Proteções.** Confirmar a atuação do limitador por indicação do dispositivo ou procedimento de verificação aplicável. Na aquisição, parar em caso de telemetria inválida, perda de amostras que comprometa a proteção, acionamento do limitador, travamento, excesso de velocidade, desacoplamento, aquecimento ou ruído anormal. Interromper fisicamente se a parada por software falhar. Documentar o disparo e a desaceleração. O corte por ADC do primeiro piloto foi experimental e expresso em contagens.

## Mapa estático e degraus em malha aberta

- Iniciar em repouso. Os **patamares candidatos** são PWM 50, 60, 70, …, 250 e 255, na escala de 0 a 255. PWM 255 é o teto solicitado. Cada avanço depende da resposta no patamar anterior, da velocidade ainda disponível até o limite e da proteção de corrente. Encerrar a subida quando o próximo patamar puder ultrapassar o limite, quando os sinais indicarem risco ou quando houver esforço sem giro sustentado. Registrar a faixa efetivamente atingida e o motivo da parada. Não usar o eixo bloqueado.
- Na primeira subida exploratória, aplicar o [perfil temporal solicitado](../protocolos/perfil_pwm_10_a_cada_1p7s.csv). Após o repouso inicial, manter PWM 50 por 1,7 s e aumentar 10 unidades a cada 1,7 s até 250. Manter 255 por 1,7 s no último patamar e enviar STOP aos 37,4 s, ou antes em caso de corte. Continuar gravando a desaceleração. Registrar o relógio do Arduino em cada amostra e identificar a primeira observação de cada PWM aplicado. Comparar os intervalos efetivos com o perfil planejado. Com amostragem nominal de 50 ms, esperam-se cerca de 34 amostras por patamar. Usar essa subida para avaliar a resposta dinâmica.
- Para o mapa estacionário posterior, usar ao menos 2 s de dados por patamar e avaliar o último segundo. O critério inicial de estabilidade é amplitude pico a pico do RPM de até o maior valor entre 5 RPM e 5% do módulo do RPM médio da janela. O [script de patamares](../scripts_analise/resumir_patamares.py) registra também os patamares insuficientes ou variáveis. Antes das repetições definitivas, congelar a duração usando o maior tempo de acomodação observado no piloto e registrar a margem escolhida. Manter os dados dos patamares que falharem.
- Na faixa aprovada, realizar três ciclos completos de subida e descida. Registrar RPM e corrente média com dispersão, primeiro movimento sustentado, último patamar descendente que mantém giro, diferenças entre sentidos da varredura, tensão da fonte e condição térmica. Se o PWM 50 já estiver acima do limiar, reportar o limite que as observações permitem. Evitar inferir o valor exato de partida entre patamares.
- Selecionar pelo menos três pontos dentro da faixa útil em giro sustentado. Em cada vizinhança aplicar degraus ascendentes e descendentes por sequência temporizada. Registrar patamares inicial e final e repetir a condição. Fixar a duração e a ordem antes dos ensaios comparáveis. Examinar quantas amostras descrevem a subida e o atraso. Se o intervalo de 50 ms resolver o transitório em poucas amostras, diminuir o período e verificar perdas e tempo de execução antes da coleta definitiva.
- Separar arquivos inteiros por finalidade antes do ajuste. Usar repetições independentes para ajuste, seleção de estrutura e validação final. Manter ao menos uma execução inédita de cada condição de validação. Registrar essa divisão com os identificadores de ensaio.

## Identificação e implementação dos controladores

Começar por uma relação local entre PWM aplicado e RPM de saída em torno de um ponto de operação. Comparar um modelo discreto de primeira ordem, atraso de transporte quando observável e uma estrutura de ordem superior somente se melhorar a predição fora do ajuste. Simular livremente os ensaios de validação com seus comandos e condições iniciais. Reportar RMSE, viés, resíduos no tempo, autocorrelação e dependência dos resíduos com a entrada. Registrar a faixa de aplicação. Um modelo físico de corrente e velocidade exige tensão de armadura e parâmetros com origem justificável. A medição PWM–RPM, isoladamente, não determina Ra, La, Ke, Kt, J e b.

| Estratégia | Implementação e registro antes de congelar os ganhos |
|---|---|
| PI ou PID | Escolher a variante com os dados de sintonia. Registrar equação discreta, ganhos, período, sinais, tratamento da saturação e anti-windup. Se houver derivada, especificar sua entrada e filtro. |
| LQI | Discretizar o modelo no período adotado. Integrar erro em RPM, declarar estados e unidades, verificar estabilizabilidade do sistema aumentado, documentar Q, R, ganho, estados disponíveis e ação com saída saturada. |
| LQG integral | Verificar observabilidade ou detectabilidade com as medições realmente disponíveis. Documentar modelo do estimador, covariâncias, inicialização e ganho de Kalman. Usar no preditor o comando efetivamente aplicado. Registrar estados estimados e a integração de erro. |

Testar cada estratégia primeiro por simulação e depois em uma faixa física reduzida. Verificar sinal da realimentação, partida e parada, saturação, recuperação e perda de telemetria. Conferir o tempo máximo de cálculo frente ao período programado. O firmware atual oferece acionamento unidirecional. Projetar referências e saturação compatíveis com essa atuação. Congelar modelo, ganhos, estimador, limites e versões antes da comparação.

## Comparação experimental

Usar os mesmos três níveis de referência dentro da faixa validada. Incluir subidas e descidas no mesmo perfil. Salvar o perfil, as janelas, o ponto inicial e a tolerância antes da coleta. Planejar pelo menos três repetições por controlador e condição. Dentro de cada bloco usar as ordens PI/PID–LQI–LQG, LQI–LQG–PI/PID e LQG–PI/PID–LQI. Isso distribui a posição de cada controlador ao longo do aquecimento. Registrar temperatura ou condição térmica inicial, tensão e configuração de carga.

| Condição | Manipulação e registro |
|---|---|
| Seguimento | Usar o mesmo arquivo de referências em todas as estratégias. Registrar valor solicitado, RPM medido e o instante real de cada mudança. |
| Carga | Em referência constante, aplicar e retirar a mesma carga usando dispositivo reproduzível. Registrar configuração e eventos no relógio do ensaio. Só expressar torque em N·m se medido. |
| Ruído | Medir o ruído nominal e definir antes da comparação os níveis de perturbação. Usar a mesma realização em todos os controladores de cada bloco. Registrar distribuição, amplitude, semente e ponto de inserção. Gravar separadamente sinal físico e sinal perturbado. |
| Período | Escolher dois ou mais períodos suportados após medir resolução temporal e custo computacional. No experimento principal, reprojetar cada estratégia para cada período mantendo os objetivos. Qualquer ensaio com ganhos fixos constitui condição separada. |

## Métricas por repetição

Adotar o relógio do Arduino. Calcular e = referência − velocidade. Para integrais, usar a duração efetiva de cada intervalo dentro da janela comum. Documentar a convenção de retenção em cada sinal. Analisar cada degrau em sua direção, inclusive os descendentes.

- **Seguimento.** Tempo de subida entre 10% e 90% da amplitude do degrau. Sobressinal percentual em relação à amplitude. Tempo de acomodação desde a mudança até a primeira permanência na faixa de ±5% da amplitude até o fim da janela. Registrar valores não atingidos. Erro estacionário médio no último segundo de patamar válido. IAE em RPM·s e RMSE em RPM.
- **Carga.** Maior módulo do desvio da referência em RPM, IAE numa janela comum e tempo até retornar e permanecer na tolerância. Fixar a tolerância absoluta para esse teste a partir da dispersão nominal antes da comparação.
- **Atuação.** Integral de PWM aplicado ao quadrado em unidades PWM²·s, tempo em saturação em segundos e soma de |ΔPWM|. A energia elétrica exigiria medições de tensão e corrente adequadas ao ramo e à largura de banda.
- **Execução.** Tempo de cálculo médio e máximo em microssegundos, média e dispersão do período efetivo, atraso frente ao instante programado e contagem de prazos perdidos. Incluir referência, erro, comandos antes/depois da saturação e indicador de saturação em cada amostra de controle.
- **Apresentação.** Mostrar cada repetição, média e desvio-padrão entre repetições, com número de ensaios válidos e interrompidos por condição. Conservar as curvas individuais. Interpretar diferenças de informação disponível, atuação saturada, faixa de operação e deriva térmica.

## Arquivo e publicação

Vincular CSV bruto, diário JSONL, metadados manuais, código, modelo e figura pelo identificador do ensaio. Gravar fonte e versão de cada parâmetro. Guardar dados tratados separadamente. Informar sinais, unidades, eixo, período, controlador e condição na legenda. Registrar toda exclusão com justificativa e conservar o arquivo completo. Figuras previstas: calibração dos sensores, mapa estático com histerese e dispersão, degraus e validação de modelo, seguimento e atuação, rejeição de carga e métricas por repetição. No manuscrito, usar o futuro para as etapas pendentes e o passado apenas para ensaios realmente executados.
