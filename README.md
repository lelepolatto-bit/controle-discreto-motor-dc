# Controle Discreto de Motor de Corrente Contínua

Desenvolvimento de uma bancada experimental para identificação, modelagem matemática e controle discreto de um motor de corrente contínua submetido a diferentes condições de carga.

<p align="center"><img src="images/bancada-disco-girando.gif" alt="Animação do disco girando em torno do eixo na bancada CAD" width="760"></p>

<p align="center"><a href="images/bancada-cad.jpeg">Ver o CAD estático</a></p>

**IFSP — Campus Catanduva** · Engenharia de Controle e Automação · Controle Discreto

**Equipe** :
Letícia Polatto de Novaes, 
Diogo Hantke, 
Luiz Menino,
Wesley Basso.

**Professor** : 
Prof. Dr. João Domingos

## Sumário

1. [Bancada mecânica e instrumentação](#bancada-mecânica-e-instrumentação)
2. [Firmware, dashboard e comunicação](#firmware-dashboard-e-comunicação)
3. [Ensaios e identificação](#ensaios-e-identificação)
4. [Controladores e resultados](#controladores-e-resultados)
5. [Artigo científico](#artigo-científico)
6. [Reprodução](#reprodução)

## Percurso do projeto

```mermaid
flowchart LR
  A["Montagem mecânica e eletrônica"] --> B["Firmware Arduino"]
  B <-->|"Serial USB"| C["Dashboard Python"]
  A --> D["Ensaios sob diferentes cargas"]
  C --> D --> E["Dados CSV"] --> F["Processamento Python e MATLAB"]
  F --> G["Identificação e modelagem"] --> H["Discretização ZOH"]
  H --> I["Projeto de PD, PI, PID, LQR e LQI"]
  I --> J["Simulações MATLAB e Simulink"]
  J --> K["Análise dos resultados"]
  E --> K --> L["Artigo científico"]
```

## Bancada mecânica e instrumentação

O disco no eixo de saída do redutor recebe parafusos em diferentes raios. A inércia adicional varia com o quadrado do raio. Com o eixo na horizontal, o peso da massa excêntrica produz torque periódico a cada volta.

| Componente | Especificação do projeto |
| --- | --- |
| Motor e transmissão | Maxon RE40 12 V, referência de catálogo 148866, e redutor GP52C de relação informada próxima de 6:1 |
| Acionamento | BTS7960/IBT-2, PWM de 8 bits a aproximadamente 977 Hz, um sentido |
| Aquisição | Arduino Nano (ATmega328P, 16 MHz) |
| Encoder | Incremental em quadratura, 1440 contagens por volta configuradas no firmware |
| Corrente e vibração | ACS712-20A e MPU6050, com suporte no software à identificação de MPU6500 |
| Tensão nos ensaios | 7,694 V nos terminais do motor em PWM 255 na série do multímetro, faixa efetiva documentada em torno de 7,9 V |

[CAD anotado, fotos e montagem](mechanical/README.md) · [Diagrama eletrônico, pinos e PCB histórica](hardware/README.md)

## Firmware, dashboard e comunicação

O painel Tkinter controla manualmente o PWM, apresenta os dados ao operador e grava o motor e a vibração em CSV. O Nano recebe comandos pela USB, aplica o PWM e envia a telemetria a 500000 baud, 8N1. O firmware é escrito em C com AVR Libc.

<p align="center"><img src="images/dashboard-tkinter.png" alt="Captura original da interface Tkinter" width="820"></p>

[Firmware e calibração](firmware/README.md) · [Instalação do painel](dashboard/README.md) · [Protocolo serial](docs/protocolo-serial.md)

## Ensaios e identificação

### Como os dados foram coletados

1. Com o eixo na horizontal, a equipe registrou o motor parado, aplicou uma sequência de comandos de PWM em malha aberta e gravou a desaceleração após a parada. Em C0, o disco girou sem massa extra. De C1 a C6, foram combinadas duas massas (16 g e 30,52 g) com três distâncias ao eixo (25, 35 e 50 mm).
2. Cada varredura percorreu 22 níveis, de 50 a 250 em passos de 10 e um último patamar em 255. A série C0–C6 manteve cada nível por cerca de 10 s. A série com 119,31 g a 50 mm manteve cada nível por cerca de 5 s e acrescentou o registro do acelerômetro e do giroscópio.
3. O Arduino enviou pela USB o tempo, o PWM que chegou a ser aplicado, os pulsos do encoder e a leitura bruta de corrente. A velocidade veio da diferença entre contagens do encoder em janelas de cerca de 50 ms. Os CSVs de C0–C6 usados no processamento trazem uma amostra a cada 200 ms. Na série de 119,31 g, a telemetria do motor e a do sensor inercial foram guardadas em arquivos separados e alinhadas pelo relógio do Arduino.

[Campos dos CSVs e tratamento dos patamares](docs/ensaios.md)

### Como os dados entraram no MATLAB

A análise dos CSVs foi feita primeiro em Python. Foram separados os patamares pelo PWM aplicado, descartados os primeiros 400 ms de cada patamar e calculados a média e o desvio-padrão da velocidade, o nível do ADC em relação ao repouso e a ondulação associada a uma volta do disco.

Os scripts originais do MATLAB receberam os dados em vetores definidos no próprio código. Na condição de referência C0, entraram os valores médios de velocidade e a variação do ADC por nível de PWM. Em vetores separados entraram as tensões e correntes medidas com multímetro em outro ensaio. Como os níveis de PWM dessas séries eram diferentes, o MATLAB converteu RPM para rad/s e usou `interp1` para comparar os pontos em uma escala comum. Em seguida, ajustou a calibração da corrente e estimou os parâmetros do motor por mínimos quadrados.

A fase da ondulação serviu para adotar uma constante de tempo nominal de 10 ms. O modelo foi comparado com as curvas de velocidade e corrente em regime e discretizado para um período de amostragem de 5 ms. O ensaio com 119,31 g indicou um ganho de 0,163 rad/s por unidade de PWM e uma constante de tempo de aproximadamente 16 ms no ajuste até PWM 180. O modelo nominal de projeto foi

$$
G(s)=\frac{0{,}158}{0{,}010s+1},\qquad T_s=5\ \mathrm{ms}.
$$

[Protocolo, dados e tratamento](docs/ensaios.md) · [Parâmetros e discretização](docs/modelagem.md) · [Scripts MATLAB e Python](matlab/README.md)

## Controladores e resultados

No cenário simulado de 20 a 30 rad/s com degrau de carga de 0,05 N·m, o PI apresentou a menor integral do erro absoluto (0,36 rad). O LQI teve 4,6% de sobressinal, erro pré-carga arredondado a 0,00 rad/s e queda de 0,97 rad/s com carga. O PID teve a menor acomodação (18,3 ms) e maior variação do PWM. As campanhas físicas são de acionamento em malha aberta.

[Ganhos, equações e comparação](docs/controladores.md) · [Figuras e discussão](results/README.md) · [Reconstrução no Simulink](simulink/README.md)

## Artigo científico

O manuscrito integra a metodologia da bancada, a identificação experimental e a comparação em simulação. A revisão explicita as limitações das medições e discute o LQR como referência para a comparação com as leis integrais. [Evolução, autoria e fontes editoriais](article/README.md)

## Reprodução

Para começar pelos resultados, use os dados já registrados e execute a análise fora da bancada. Para montar ou operar o equipamento, siga a sequência de verificações elétricas e mecânicas antes de ligar a potência. [Guia completo de reprodução](docs/reproducao.md) · [Inventário e pendências](docs/rastreabilidade.md) · [Versões históricas](legacy/README.md)

**Tecnologias** | Arduino Nano, C/AVR Libc, PlatformIO, Python, Tkinter, Matplotlib, MATLAB, Simulink, CAD 3D, KiCad, Git e LaTeX
