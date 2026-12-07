# Coleta e tratamento dos dados

## Série de referência C0–C6

Com o eixo na horizontal, a equipe fixou os parafusos no disco, usou uma referência angular relativa e registrou repouso, subida de PWM e parada. Cada varredura nominal tem 22 níveis (50, 60, …, 250, 255) e patamares de aproximadamente 10 s. A janela da velocidade no firmware é da ordem de 50 ms. A exportação de análise seleciona a primeira amostra disponível em cada instante da malha de 200 ms, mantendo o intervalo original da janela usado para calcular RPM.

| Condição | Massa declarada | Raio | Campanha bruta | Exportação de 200 ms |
| --- | ---: | ---: | --- | --- |
| C0 | 0 g | — | `140427_6bf62dcd` | [Sem_Peso.csv](../data/processed/exportacao-200ms/Sem_Peso.csv) |
| C1 | 16 g | 25 mm | `145344_53ade174` | [02 · raio 25](../data/processed/exportacao-200ms/02_parafuso_raio_25mm_200ms_2026-11-30.csv) |
| C2 | 16 g | 35 mm | `150113_5b93dc1d` | [03 · raio 35](../data/processed/exportacao-200ms/03_parafuso_raio_35mm_200ms_2026-11-30.csv) |
| C3 | 16 g | 50 mm | `163118_15c0dfdf` | [04 · raio 50](../data/processed/exportacao-200ms/04_parafuso_raio_50mm_200ms_2026-11-30.csv) |
| C4 | 30,52 g | 25 mm | `164203_db268e65` | [05 · raio 25](../data/processed/exportacao-200ms/05_parafuso_30p52g_raio_25mm_200ms_2026-11-30.csv) |
| C5 | 30,52 g | 35 mm | `165626_fa80cc34` | [06 · raio 35](../data/processed/exportacao-200ms/06_parafuso_30p52g_raio_35mm_200ms_2026-11-30.csv) |
| C6 | 30,52 g | 50 mm | `170310_7a2a1ebe` | [07 · raio 50](../data/processed/exportacao-200ms/07_parafuso_30p52g_raio_50mm_200ms_2026-11-30.csv) |

A tabela usa os nomes dos arquivos, os campos de massa e raio da exportação e os metadados `exportacao_200ms.json`. A tentativa incompleta de C3 (`151123_61f3556e`) permanece no acervo. Há duas exportações de C0 com cabeçalhos diferentes. A série adotada na análise é `Sem_Peso.csv`. Os valores de 16 g são declarados na exportação e no relatório, e carecem de registro metrológico independente. [Telemetria original](../data/raw/telemetria) · [Metadados de exportação](../data/processed/campanhas)

## Série com 119,31 g e medição inercial

O ensaio de referência é `varredura_tempo_20261203_140045_650419`, com relato de 119,31 g a 50 mm e os mesmos 22 níveis de PWM. Cada nível ficou ativo por cerca de 5 s, seguido de uma etapa de parada ao fim da sequência. O Nano envia quadros do motor e um fluxo independente de aceleração, giroscópio e temperatura. Os identificadores de ensaio e o tempo do Nano permitem alinhamento. A massa é registrada no resumo da sessão e o raio é reportado na comparação técnica. [Registro motor](../data/raw/telemetria/varredura_tempo_20261203_140045_650419.csv) · [Vibração](../data/raw/telemetria/varredura_tempo_20261203_140045_650419_vibracao.csv) · [Resumo da sessão](../data/raw/metadados/varredura_tempo_20261203_140045_650419.resumo.json)

| Grandeza | C0–C6 | Série com 119,31 g |
| --- | --- | --- |
| Tempo, PWM aplicado, contagem e incremento | Telemetria e exportação | CSV motor |
| Posição e velocidade | Derivadas do encoder, com RPM registrado e rad/s obtido por conversão | Graus e RPM em CSV, rad/s por conversão |
| Corrente | ADC bruto. As colunas de tensão/corrente podem ficar vazias. Tensão e corrente de armadura medidas à parte com multímetro fundamentam a calibração. | ADC no CSV motor. Campos calibrados dependem dos parâmetros da sessão. `tensao_sensor_v` é a saída do ACS712. |
| Aceleração, giro e temperatura | Ausentes no protocolo gravado | CSV do MPU, com indicadores de validade e saturação |

## Do sinal medido ao CSV

O comando solicitado pelo computador e o PWM confirmado pelo Arduino aparecem em campos distintos. A análise usa `pwm_aplicado` para determinar quando cada patamar começou de fato. Em cada janela, a variação assinada das contagens do encoder é convertida em RPM com o intervalo efetivo da leitura. A contagem acumulada fornece o ângulo relativo, usado para relacionar a ondulação de velocidade com a posição do parafuso. O ADC bruto permanece no CSV, mesmo nas sessões sem conversão de corrente configurada.

Os CSVs originais e os diários de eventos permitem separar repouso, giro e parada e identificar interrupções. Nas séries C0–C6, a malha de 200 ms seleciona amostras do Arduino mantendo a janela original de aproximadamente 50 ms usada na velocidade. Na série de 119,31 g, o arquivo de vibração contém uma sequência própria e sinalização de amostras inválidas. O relógio do Arduino permite cruzar os registros do motor e da vibração, mesmo quando seus primeiros registros ocorrem em instantes diferentes.

## Tratamento

1. Use PWM aplicado e tempo do Arduino, encontre blocos contíguos de PWM e separe ensaios, repouso, parada e tentativas interrompidas. Preserve o sentido do encoder no bruto e use módulo para comparar magnitudes.
2. Na análise de C0–C6, descarte duas linhas de 200 ms em cada patamar. Na série com 119,31 g, descarte os primeiros 400 ms e recorte antes do evento de parada. Calcule médias, desvios-padrão amostrais e extrema por patamar junto com a contagem de amostras utilizadas.
3. Para a ondulação síncrona, ajuste $|\omega|=\bar\omega+a\sin\theta+b\cos\theta$. A amplitude de uma volta é $\sqrt{a^2+b^2}$. Compare-a com o piso obtido ao embaralhar a fase. Pico a pico do harmônico vale duas vezes a amplitude. Pico a pico bruto também inclui ruído, quantização e outras frequências.
4. Confira a validade do MPU e os intervalos. Leituras com `mpu_ok=0` são ausentes para a estimativa. O produto tratado com preenchimento por médias/extremos é exploratório e conserva indicadores de lacunas. O valor preenchido serve para visualização.
5. Recalcule a corrente da série a partir do ADC e do zero de referência, usando a calibração documentada quando a faixa for aplicável. As medidas de tensão/corrente do multímetro vieram de outra série de ensaio. Use essa distinção ao ajustar parâmetros.

[CSV originais](../data/raw/README.md) · [Dados tratados](../data/processed/README.md) · [Resultados e limitações](../results/README.md)
