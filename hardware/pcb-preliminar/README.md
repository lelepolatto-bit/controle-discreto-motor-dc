# PCB — Controle Discreto (revisão preliminar A)

Projeto: Arduino Nano clássico (ATmega328P, 5 V), motor GA12/JGA12 12 V com encoder 5 V, módulo comercial L298N externo.

**STATUS: NÃO LIBERADO PARA FABRICAÇÃO.** O pacote documenta uma proposta de interfaces, ainda sem dimensionamento validado de proteção, alimentação, conectores e trilhas.

## Projeto nativo KiCad (revisão C)

Os arquivos `Controle_Discreto_Nano_L298N.kicad_sch` e `.kicad_pcb` abrem no KiCad 9 e foram gerados a partir de `gerar_esquematico.py` e `gerar_kicad.py`. Há um Nano com footprint real e 13 bornes Phoenix PT de passo 5 mm, definidos como **placeholder de componente**, não compra aprovada.

- Esquemático: símbolos de interface próprios `CD:Nano` e `CD:Block*`, com as redes identificadas por etiquetas de mesmo nome. O KiCad exportou a netlist com êxito.
- PCB: footprints posicionados em contorno provisório de 168 × 152 mm, com nets atribuídas, **sem trilhas de cobre roteadas**.
- Verificação PCB: 0 violações geométricas e **31 conexões não roteadas** na checagem inicial (KiCad 9). Isso não significa que o projeto esteja eletricamente pronto.
- Verificação do esquemático: 46 avisos/erros de ERC, incluindo pinos intencionalmente livres, etiquetas de redes isoladas, coordenadas fora da grade de conexão e biblioteca de símbolos local ainda não instalada. **Todos devem ser resolvidos antes de fabricar.**
- A malha `+12V_INPUT` foi intencionalmente separada de `+12V_MOTOR_PROT`, pois ainda faltam fusível/proteção contra inversão. `+5V_EXTERNAL` também foi mantida isolada da linha de 5 V do Nano, pois falta a seleção de alimentação USB/externa.

**Não gerar Gerbers para produção a partir desta revisão.** O objetivo desta revisão é fornecer um ponto de partida editável no KiCad, com bornes físicos, referência dos pinos e redes reais.

**Revisão B:** adicionar o arquivo `bornes_e_pinagem.md` como referência atualizada de conectores. A lista de conectores deste README e o arquivo `conexoes.csv` são da primeira revisão; para pinagem de bornes usar `bornes_e_pinagem.md` e `conexoes_revB.csv`.

## Arquitetura

- PCB é uma placa de interconexão do Nano, não uma placa com o chip L298N soldado.
- J1: entrada 12 V / GND da fonte. J2: saída 12 V / GND ao módulo L298N. A alimentação de potência do motor passa pelo módulo, não pelo Nano.
- J3: ENA, IN1, IN2, GND (controle do módulo). Remover o jumper ENA do módulo para utilizar PWM.
- J4: M+, M- do motor, conectados diretamente a OUT1/OUT2 **no módulo L298N**. Não curto-circuitar esses sinais ao 12 V fixo.
- J5: VENC, GND, A, B, conector de encoder. VENC=5 V somente após conferir encoder e consumo.
- J6: +5V, GND regulados para uso autônomo, **a implementação deve impedir retorno de alimentação pela USB do Nano**. Durante desenvolvimento, alimentar Nano pela USB e o motor pela fonte externa; compartilhar GND.
- TP1/TP2: pontos de teste de GND e 12 V. TP3: PWM. TP4: encoder A. TP5: encoder B.
- JP1: habilitação de driver / modo de manutenção opcional. Preferir pull-down em ENA (por exemplo 10 kΩ) para desabilitar o motor durante reset; conferir se o jumper ENA não contorna essa função.
- Entrada de medição de corrente A0 e tensão A1 são reservas: **não ligar 12 V diretamente em A1**. Dimensionar módulos condicionadores/divisor, filtro e proteção antes de montar.

## Hardware adicional obrigatório a dimensionar

1. Fusível F1 na entrada 12 V conforme corrente máxima comprovada.
2. Proteção reversão de polaridade, preferencialmente MOSFET ideal-diode dimensionado; verificar queda e dissipação.
3. Capacitor bulk entre +12 V/GND próximo ao conector do driver, valor/tensão/ESR conforme ensaio; 100 nF cerâmico de desacoplamento próximo à interface de 5 V.
4. Conversor buck 12→5 V com corrente suficiente, caso alimentação autônoma; circuito de seleção/isolamento USB obrigatório.
5. Para sinais do encoder, definir se são push-pull ou coletor aberto; resistores pull-up para 5 V somente se apropriados e fios curtos/filtragem ou buffer quando necessários.
6. Proteção física da potência e desligamento independente de firmware; botão de emergência ou circuito de corte conforme bancada.
7. Verificar dissipação do L298N, tensão real no motor sob carga, corrente de travamento e compatibilidade do módulo.

## Orientação para o KiCad

1. Criar projeto `Controle_Discreto_Nano_L298N`.
2. Inserir `MCU_Module:Arduino_Nano_v3.x`, footprint `Module:Arduino_Nano`; conferir compatibilidade mecânica do Nano efetivamente comprado (orientação USB e passo das duas fileiras).
3. Inserir conectores 2 vias (12 V), 4 vias (L298N), 4 vias (encoder) e 2 vias (5 V). Os conectores e footprints **ainda não estão selecionados**.
4. Aplicar etiquetas de rede **exatamente** como no arquivo `conexoes.csv` e verificar contra a numeração dos conectores físicos.
5. Separar as nets `+12V_MOTOR`, `+5V_LOGIC` e `GND`; não unir `+12V_MOTOR` a `+5V_LOGIC`.
6. Aplicar símbolos de proteção, conversor DC-DC, capacitores e medição após dimensionamento.
7. Executar ERC, revisar todos os avisos e verificar ligação dos cabos. Só então iniciar placement e roteamento, executar DRC e revisar arquivo Gerber e furação.

## Dados pendentes antes de fabricar

- Fabricante e código exato do GA12/JGA12; corrente nominal, partida/travamento, potência, redução e RPM.
- Resolução e topologia de saída do encoder (PPR/CPR, quadratura, coletor aberto/push-pull), pinagem/cores do chicote, consumo em 5 V.
- Modelo/versão do Nano (oficial ou clone, conector USB, dimensões e alimentação).
- Foto da frente e verso do módulo L298N: pinagem real, regulador de 5 V, jumpers, dissipador e furação.
- Fonte de 12 V: corrente disponível, polaridade, conector e ambiente de laboratório.
- Escolha dos bornes, bitola dos fios, comprimento dos cabos e dimensões da placa.
- Se corrente e tensão serão efetivamente medidas: qual sensor, escala, banda e referência de aterramento.
- Se o computador ficará conectado por USB durante o ensaio e como será isolada a alimentação de 5 V.

**Nota científica:** o L298N é bipolar e apresenta queda de tensão significativa, exigindo registrar a tensão efetiva nos terminais do motor durante os ensaios comparativos.
