# Observação física da bancada em 26/11/2026

Foram recebidas duas séries do Nano pela interface CH340 em 115200 baud. O único comando do programa de aquisição foi STOP. A operadora confirmou o isolamento físico da potência antes da segunda série. As duas janelas têm relógios de origem independentes.

| Série | Tempo entre primeira e última amostras | Amostras | A0 médio (contagens) | Desvio-padrão amostral | Mínimo–máximo |
|---|---:|---:|---:|---:|---:|
| 1 | 35,000 s | 701 | 513,101 | 0,320 | 512–514 |
| 2 | 35,000 s | 701 | 513,133 | 0,527 | 512–514 |

Em ambas as séries, o intervalo reportado foi de 50 ms em cada amostra, o PWM aplicado foi zero e a contagem absoluta ficou em 1. Houve três linhas inválidas antes da primeira amostra válida da série 1. Os intervalos entre amostras válidas foram contínuos nas duas janelas. Todas as amostras válidas entraram na tabela.

O delta na primeira amostra da série 2 foi +1, equivalente a 0,833 RPM pela resolução configurada de 1440 contagens/volta. Todas as demais amostras das duas séries indicaram 0 RPM. Uma sessão de diagnóstico posterior registrou dez respostas com A baixo, B alto, pull-ups internos habilitados e contador de transições inválidas em zero. Os contadores de borda ficaram em A=0 e B=1 durante o diagnóstico.

O patamar de A0 com o driver isolado foi de 513,13 contagens. Usando a referência nominal de 5,000 V, isso corresponderia a 2,508 V. A referência efetiva do ADC, a tensão de OUT e o ganho em V/A dependem de instrumentação independente. O zero em contagens é candidato para esta montagem. A verificação da sensibilidade exige pontos de corrente conhecidos.

A telemetria disponível cobre o ADC de A0, o encoder, o PWM aplicado e o relógio do Nano. A tensão entre B+ e B−, as alimentações de fato presentes, os níveis elétricos em volts de A/B e a corrente de referência requerem pontas de prova nos respectivos terminais. A escala mecânica exige uma volta física conhecida do eixo, e a validação independente de RPM exige um tacômetro ou outra referência de velocidade. O piloto com potência permanece pendente da validação dos sensores e dos limites da bancada.

## Arquivos do ensaio

- Série 1 · [CSV integral](../dados_brutos/observacao_20261126_143236_414010.csv) e [diário de aquisição](../metadados/observacao_20261126_143236_414010.eventos.jsonl)
- Série 2 · [CSV integral](../dados_brutos/observacao_20261126_143332_651214.csv) e [diário de aquisição](../metadados/observacao_20261126_143332_651214.eventos.jsonl)
- [Diagnóstico dos canais do encoder](../metadados/diagnostico_encoder_20261126_143409.txt)
- [Gráfico de A0 nas duas janelas](../figuras/observacao_estatica_20261126_1432.png)
- [Código da captura](../scripts_analise/capturar_repouso.py) e [código das estatísticas e da figura](../scripts_analise/observacao_estatica.py)
