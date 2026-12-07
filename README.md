# Controle Discreto de Motor de Corrente Contínua

Desenvolvimento de uma bancada experimental para identificação, modelagem matemática e controle discreto de um motor de corrente contínua submetido a diferentes condições de carga.

<p align="center"><img src="images/bancada-cad.jpeg" alt="Modelo CAD original da bancada com motorredutor, disco e encoder" width="760"></p>

**IFSP — Campus Catanduva** · Engenharia de Controle e Automação · Controle Discreto · 2026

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

<p align="center"><img src="images/dashboard-2026-12-07.png" alt="Captura original da interface Tkinter em 7 de dezembro de 2026" width="820"></p>

[Firmware e calibração](firmware/README.md) · [Instalação do painel](dashboard/README.md) · [Protocolo serial](docs/protocolo-serial.md)

## Ensaios e identificação

Em 30/11/2026 foram registrados sete ensaios em malha aberta, de C0 sem massa a C6 com 30,52 g a 50 mm. Em 03/12/2026 a equipe estudou um desbalanceamento de 119,31 g a 50 mm e acrescentou aquisição inercial. O ajuste dessa última campanha indicou ganho de aproximadamente 0,163 rad/s por unidade de PWM e constante de tempo de aproximadamente 16 ms. O modelo nominal de projeto foi

$$
G(s)=\frac{0{,}158}{0{,}010s+1},\qquad T_s=5\ \mathrm{ms}.
$$

[Protocolo, dados e tratamento](docs/ensaios.md) · [Parâmetros e discretização](docs/modelagem.md) · [Scripts MATLAB e Python](matlab/README.md)

## Controladores e resultados

No cenário simulado de 20 a 30 rad/s com degrau de carga de 0,05 N·m, o PI apresentou a menor integral do erro absoluto (0,36 rad). O LQI teve 4,6% de sobressinal, erro pré-carga arredondado a 0,00 rad/s e queda de 0,97 rad/s com carga. O PID teve a menor acomodação (18,3 ms) e maior variação do PWM. As campanhas físicas são de acionamento em malha aberta.

[Ganhos, equações e comparação](docs/controladores.md) · [Figuras e discussão](results/README.md) · [Reconstrução no Simulink](simulink/README.md)

## Artigo científico

O manuscrito integra a metodologia da bancada, a identificação experimental e a comparação em simulação. A revisão de 04/12/2026 explicita as limitações das medições e discute o LQR como referência para a comparação com as leis integrais. [Evolução, autoria e fontes editoriais](article/README.md)

## Reprodução

Para começar pelos resultados, use os dados já registrados e execute a análise fora da bancada. Para montar ou operar o equipamento, siga a sequência de verificações elétricas e mecânicas antes de ligar a potência. [Guia completo de reprodução](docs/reproducao.md) · [Inventário e pendências](docs/rastreabilidade.md) · [Versões históricas](legacy/README.md)

**Tecnologias** | Arduino Nano, C/AVR Libc, PlatformIO, Python, Tkinter, Matplotlib, MATLAB, Simulink, CAD 3D, KiCad, Git e LaTeX
