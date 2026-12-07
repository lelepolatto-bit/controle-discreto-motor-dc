# Modelo Simulink

O relatório técnico mostra o modelo `sistema_motor.slx` e suas simulações. O binário original segue pendente. O [script construtor recuperado](../matlab/recuperados/cria_sistema_simulink.m) descreve os blocos, conexões, parâmetros e sinais de saída. A arquitetura modela a armadura, o eixo com atrito, o torque de carga, o encoder quantizado, a amostragem a 5 ms e uma lei de controle selecionável.

```mermaid
flowchart LR
  R["Referência"] --> C["Controlador discreto"]
  C --> P["PWM e retenção de ordem zero"] --> M["Motor eletromecânico"]
  L["Torque de carga"] --> M
  M --> E["Posição e encoder quantizado"]
  E -->|"Velocidade a 5 ms"| C
  M --> S["Velocidade, corrente e posição"]
```

No MATLAB com Simulink e Control System Toolbox, use uma pasta de saída para a reconstrução. A partir da raiz do repositório no MATLAB, execute:

```matlab
raiz = pwd;
addpath(fullfile(raiz,'matlab','recuperados'));
saida = fullfile(raiz,'simulink','saida');
if ~isfolder(saida), mkdir(saida); end
cd(saida);
R_caso = 'identificado';
parametros_motor;
cria_sistema_simulink;
ctrl_sel = 5;
out = sim('sistema_motor');
```

`ctrl_sel` escolhe 1=PD, 2=PI, 3=PID, 4=LQR, 5=LQI. `R_caso='informado'` seleciona o caso de resistência fixa. Para rodar a documentação comparativa, continue na pasta de saída e execute `documenta_sistema`. O script registra figuras e métricas na pasta corrente. Preserve o caminho das fontes de parâmetros ao abrir um modelo gerado em outra sessão.

[Diagrama original do sistema](../results/figuras/documento-tecnico/p70-figura-27.png) · [Diagrama do motor](../results/figuras/documento-tecnico/p70-figura-28.png) · [Diagrama do encoder](../results/figuras/documento-tecnico/p71-figura-29.png)
