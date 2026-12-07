# Controle Discreto de Motor de Corrente Contínua

**IFSP — Campus Catanduva** · Engenharia de Controle e Automação · Controle Discreto

**Equipe** — Letícia Polatto de Novaes, Diogo Hantke, Luiz Menino e Wesley Basso

**Professor** — Prof. Dr. João Domingos

## Resumo

O projeto investigou a relação entre o acionamento por PWM e a velocidade de um motor de corrente contínua sujeito a diferentes desbalanceamentos. A equipe construiu uma bancada com massas ajustáveis, instrumentou o eixo e realizou duas séries de ensaios em malha aberta. Os dados serviram para identificar um modelo de velocidade e comparar, em simulação, cinco estratégias de controle discreto. A série com 119,31 g a 50 mm apresentou ganho estático de aproximadamente 0,163 rad/s por unidade de PWM. No cenário simulado com degrau de carga, PI e LQI limitaram a queda de velocidade a aproximadamente 1 rad/s.

**Palavras-chave** — motor CC, identificação de sistemas, desbalanceamento, controle discreto.

## Sumário

1. [Introdução](#1-introdução)
2. [Objetivos](#2-objetivos)
3. [Materiais e métodos](#3-materiais-e-métodos)
4. [Resultados e discussão](#4-resultados-e-discussão)
5. [Conclusão](#5-conclusão)
6. [Reprodução e documentação](#6-reprodução-e-documentação)
7. [Vídeo explicativo](#7-vídeo-explicativo)

## 1. Introdução

A velocidade de um motor CC depende da tensão média aplicada e da carga no eixo. Nesta bancada, uma massa fixada fora do centro do disco altera a inércia e, com o eixo na horizontal, produz um torque gravitacional que varia a cada volta. A bancada permite estudar como essa perturbação aparece na velocidade e avaliar, por simulação, quanto diferentes controladores conseguem atenuá-la.

<p align="center"><img src="images/bancada-disco-girando.gif" alt="Animação do disco girando no modelo CAD da bancada" width="680"></p>

<p align="center"><a href="images/bancada-cad.jpeg">Ver o CAD estático</a></p>

## 2. Objetivos

- Medir a resposta do motor a diferentes níveis de PWM e condições de desbalanceamento.
- Identificar, a partir dos dados coletados, um modelo que relacione PWM e velocidade no eixo de saída.
- Discretizar o modelo e comparar PD, PI, PID, LQR e LQI quanto ao rastreamento de referência e à rejeição de carga.

## 3. Materiais e métodos

### 3.1. Bancada e instrumentação

O motor Maxon RE40 aciona o disco por um redutor GP52C. Um Arduino Nano comanda a ponte BTS7960, lê o encoder incremental e registra a saída analógica do sensor de corrente ACS712. O dashboard em Python recebe a telemetria pela USB, envia os comandos de PWM e grava os dados. A série com maior desbalanceamento também usou um sensor inercial MPU para medir aceleração e velocidade angular.

| Grandeza | Origem |
| --- | --- |
| PWM, tempo e contagens por intervalo | Telemetria do Arduino |
| Ângulo e velocidade no eixo de saída | Contagem acumulada e diferença de contagens do encoder |
| Corrente | ADC do ACS712, com calibração a partir de medidas de referência |
| Tensão e corrente de referência | Medidas com multímetro em ensaio separado |
| Aceleração e giro | Registro inercial da série com 119,31 g |

[Montagem mecânica](mechanical/README.md) · [Esquema eletrônico](hardware/README.md) · [Dashboard e captura da interface](dashboard/README.md) · [Protocolo serial](docs/protocolo-serial.md)

### 3.2. Protocolo experimental e coleta

Cada aquisição registrou o repouso inicial, a subida em patamares de PWM e a desaceleração após a parada. O PWM percorreu 22 níveis, de 50 a 250 em passos de 10, com 255 como último nível. Os ensaios foram feitos em malha aberta, com PWM constante dentro de cada patamar.

| Série | Condição mecânica | Duração aproximada por patamar |
| --- | --- | ---: |
| C0 | Disco sem massa adicional | 10 s |
| C1–C6 | Massas de 16 g e 30,52 g combinadas com raios de 25, 35 e 50 mm | 10 s |
| Ensaio com MPU | Massa de 119,31 g a 50 mm do eixo | 5 s |

O painel gravou em CSV o PWM confirmado pelo Arduino, o tempo da placa, as contagens do encoder e o ADC. A velocidade foi estimada pela diferença de contagens em janelas de aproximadamente 50 ms. Para a série C0–C6, a exportação destinada à análise selecionou uma amostra a cada 200 ms e preservou o intervalo original usado no cálculo da velocidade. Na série com MPU, os registros do motor e da vibração ficaram em arquivos separados. O relógio do Arduino serviu para alinhar as duas séries e os indicadores de validade ajudaram a identificar lacunas. [Condições, arquivos brutos e dicionário de dados](docs/ensaios.md)

### 3.3. Tratamento em Python e identificação no MATLAB

1. **Separação dos patamares.** O processamento em Python separou as amostras pelo PWM aplicado, excluiu os primeiros 400 ms de cada patamar e calculou média e desvio-padrão da velocidade. Também comparou o ADC com o nível de repouso e ajustou a ondulação de velocidade em função da posição angular.
2. **Entrada no MATLAB.** Os scripts originais receberam vetores com os valores médios da condição C0 e, separadamente, os pontos de tensão e corrente medidos com multímetro. A velocidade foi convertida de RPM para rad/s. Como os ensaios usaram níveis de PWM diferentes, `interp1` interpolou a velocidade para os pontos comparáveis da série elétrica.
3. **Ajuste do modelo.** A relação de regime $V=Ri+k_e\omega$ foi ajustada por mínimos quadrados para estimar a resistência efetiva e a constante de força contraeletromotriz. A relação entre torque estimado e velocidade serviu ao ajuste de atrito. A fase da ondulação de uma volta orientou a escolha de uma constante de tempo nominal de 10 ms. As velocidades e correntes previstas foram comparadas com os dados disponíveis em regime.

[Scripts, vetores de entrada e ordem de execução](matlab/README.md) · [Equações e parâmetros do modelo](docs/modelagem.md)

### 3.4. Discretização e cenários simulados

Adotou-se um modelo nominal de primeira ordem para a relação incremental entre PWM e velocidade. A discretização por retenção de ordem zero considera o PWM constante entre atualizações, com período de 5 ms.

$$
G(s)=\frac{0{,}158}{0{,}010s+1},\qquad T_s=5\ \mathrm{ms}.
$$

PD, PI, PID, LQR e LQI foram comparados no mesmo cenário de simulação, com mudança de referência de 20 para 30 rad/s e degrau de carga de 0,05 N·m. As métricas incluem sobressinal, tempo de acomodação, erro antes da carga e queda de velocidade após a perturbação. [Procedimento de sintonia e métricas](docs/controladores.md) · [Modelo Simulink](simulink/README.md)

## 4. Resultados e discussão

### 4.1. Resposta medida na bancada

Em C0, a velocidade média foi de aproximadamente 76,6 RPM em PWM 50 e 213,4 RPM em PWM 150. Para a faixa de PWM 50 a 100, a amplitude da ondulação de uma volta passou de aproximadamente 0,89 RPM em C0 para 4,14 RPM em C6. Na série com 119,31 g a 50 mm, a amplitude corrigida foi de 17,8 RPM. O ajuste pela fase resultou em 16,1 ms até PWM 180 e em 21,8 ms ao incluir todos os patamares. Essa diferença mostra a sensibilidade da estimativa à faixa de operação escolhida. Cerca de 24% dos registros inerciais foram marcados como válidos, o que limita a comparação de vibração entre patamares.

<p align="center"><img src="results/figuras/analise-2026-12-03/02_mapa_estatico.png" alt="Velocidade média por PWM para as condições de carga C0 a C6" width="670"></p>

[Gráficos, tabelas e arquivos de resultados experimentais](results/README.md) · [Reprocessamento do ensaio com 119,31 g](data/processed/reproducao-119g/README.md)

### 4.2. Comparação dos controladores em simulação

| Controlador | Sobressinal | Acomodação | Erro antes da carga (rad/s) | Queda sob carga (rad/s) |
| --- | ---: | ---: | ---: | ---: |
| PD | 0% | — | 11,98 | 13,72 |
| PI | 7,8% | 25,5 ms | 0,02 | 0,98 |
| PID | 12,0% | 18,3 ms | −0,01 | 1,55 |
| LQR | 0% | 25,7 ms | 1,04 | 2,89 |
| LQI | 4,6% | 33,6 ms | 0,00 | 0,97 |

Neste cenário, o PI teve a menor integral do erro absoluto, de 0,36 rad. O PID acomodou mais rapidamente entre as estratégias estudadas, com o maior sobressinal. O LQI teve a menor queda de velocidade sob carga, com tempo de acomodação maior que o PI. Esses resultados correspondem ao cenário modelado. A implementação e a validação dos controladores em malha fechada na bancada permanecem como etapas futuras. [Curvas simuladas e critérios de comparação](docs/controladores.md#degrau-nominal-com-carga)

**Resposta à carga periódica.** A figura do artigo compara a velocidade no eixo de saída em malha aberta e com PD, PI, PID, LQR e LQI. A simulação considera uma massa de 119,31 g a 50 mm do centro do disco. As linhas tracejadas indicam a referência de velocidade.

![Seis gráficos de velocidade simulada sob carga periódica: malha aberta, PD, PI, PID, LQR e LQI](results/figuras/documento-tecnico/resposta-periodica-119g.png)

## 5. Conclusão

A bancada permitiu medir a relação entre PWM e velocidade e observar o aumento da ondulação com o desbalanceamento do disco. O modelo nominal serviu para comparar os controladores sob as mesmas condições de simulação. Para a perturbação escolhida, PI e LQI tiveram as menores quedas de velocidade. A variação da constante de tempo estimada com a faixa de PWM e as lacunas da medição inercial devem ser consideradas na próxima etapa de validação física.

## 6. Reprodução e documentação

O roteiro de reprodução começa pelos CSVs e pelos scripts de análise. Os procedimentos de montagem e operação ficam no guia da bancada. O repositório também reúne desenhos, firmware, dados, resultados e o histórico da pesquisa.

[Guia de reprodução](docs/reproducao.md) · [Firmware e calibração](firmware/README.md) · [Inventário dos arquivos](docs/rastreabilidade.md) · [Desenvolvimento do artigo](article/README.md) · [Versões históricas](legacy/README.md)

## 7. Vídeo explicativo

https://github.com/user-attachments/assets/47ec5466-1aef-4651-8d0f-bc470959ac1d

[Baixar o vídeo original · 52 s](media/video-explicativo.mp4)
