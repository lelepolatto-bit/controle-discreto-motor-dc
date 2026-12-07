# Análise no MATLAB e no Python

O fluxo parte da separação dos patamares de C0–C6, cruza velocidade e PWM com a tabela de tensão/corrente do multímetro, estima os parâmetros elétricos e mecânicos, ajusta a escala temporal pela ondulação e compara a planta identificada com os dados. Em seguida, discretiza a planta e aplica os cinco controladores. As etapas têm fontes e períodos de aquisição próprios. [Ensaios](../docs/ensaios.md) · [Modelagem](../docs/modelagem.md) · [Controladores](../docs/controladores.md)

| Script | Procedência | Função |
| --- | --- | --- |
| [analise.py](recuperados/analise.py) | PDF, pp. 96–100 | Importa C0–C6, calcula regime por patamar, RMS, fase e ondulação síncrona e exporta tabelas e figuras. |
| [analise_motor.m](originais/analise_motor.m) | Original, pacote de 03/12 | Analisa a relação V/I com PWM, calibra o sensor e ajusta R, constantes e atrito com as medições tabuladas. |
| [modelo_motor.m](originais/modelo_motor.m) | Original, pacote de 03/12 | Compara equações físicas e modelo reduzido, verifica o ajuste em regime, simula um degrau e discretiza por ZOH. |
| [controladores_motor.m](recuperados/controladores_motor.m) | PDF, pp. 43–51 | Sintoniza PD, PI, PID, LQR e LQI, calcula desempenho no degrau e simula robustez a $\tau=20$ ms e ganho −15%. |
| [modelo_motor_R1p2.m](recuperados/modelo_motor_R1p2.m) | PDF, pp. 52–59 | Refaz o ajuste e as matrizes com $R=1{,}2\ \Omega$ fixo. |
| [controladores_motor_R1p2.m](recuperados/controladores_motor_R1p2.m) | PDF, pp. 60–68 | Recalcula a sintonia e compara desempenho nominal e robustez no caso alternativo. |
| [parametros_motor.m](recuperados/parametros_motor.m) | PDF, p. 93 | Monta a estrutura de parâmetros e ganhos do modelo Simulink para o caso selecionado. |
| [cria_sistema_simulink.m](recuperados/cria_sistema_simulink.m) | PDF, pp. 94–95 | Constrói a planta, encoder, ZOH, controlador e pontos de medição do `sistema_motor.slx`. |
| [documenta_sistema.m](recuperados/documenta_sistema.m) | PDF, pp. 69–74 | Roda o modelo para os controladores e gera figuras do diagrama, curvas e tabelas. |
| [analise_119g.py](recuperados/analise_119g.py) | PDF, pp. 101–105 | Compara o ensaio de 119,31 g com C0–C6, ajusta $\tau$ e avalia a aquisição inercial. |
| [controladores_119g.m](recuperados/controladores_119g.m) | PDF, pp. 88–91 | Simula a carga periódica, compara a velocidade com a malha aberta e produz dados de vibração prevista. |
| [identificacao.py](recuperados/identificacao.py) | PDF, pp. 106–110 | Registra identificação exploratória anterior à calibração do ACS712. |

## Ordem de execução

1. Na raiz do repositório, instale as bibliotecas Python em um ambiente virtual. Execute a análise principal, seguida da análise de 119,31 g. As saídas ficam em `matlab/saida/` ou em `MOTOR_SAIDA`, quando definido.
2. No MATLAB, execute `analise_motor.m` e `modelo_motor.m`. Os pontos do multímetro e de C0 usados no ajuste estão nas tabelas internas dos originais. A análise Python reconstrói as métricas a partir dos CSVs.
3. Execute `controladores_motor.m` para a planta de referência. Em seguida pode executar `modelo_motor_R1p2.m` e `controladores_motor_R1p2.m` para a variante. Requer Control System Toolbox para as rotinas de sintonia.
4. Execute `controladores_119g.m` a partir de uma cópia das fontes recuperadas em uma pasta de saída. O script escreve `dados_tex/` junto à própria cópia. Para o modelo de blocos, siga [o roteiro Simulink](../simulink/README.md).

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r matlab/requirements.txt
.venv/bin/python matlab/recuperados/analise.py
.venv/bin/python matlab/recuperados/analise_119g.py
```

O relatório de origem dos scripts está no acervo editorial local. As figuras de bancada, ajuste e simulação já existentes estão em [Resultados](../results/README.md). [Notas sobre a recuperação](recuperados/README.md)
