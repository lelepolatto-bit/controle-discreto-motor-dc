# Montagem — guia textual e checklist

Este documento consolida ligações descritas no código/README original e dados informados. **Não é um esquema elétrico de potência certificado.** Antes de ligar o motor, verificar projeto elétrico, capacidade do driver, proteção e pinagem real do módulo.

## Parte lógica, com potência do motor DESLIGADA

1. Nano D5 -> L298N ENA, com o jumper ENA removido caso o módulo o mantenha permanentemente habilitado.
2. Nano D8 -> L298N IN1. Nano D9 -> L298N IN2.
3. Nano GND -> GND lógico L298N; manter referência comum apropriada com encoder e ACS712 (considerar o circuito de potência e ruídos).
4. Encoder E38S6 A -> Nano D2 e B -> D3. GND encoder -> GND lógico. **Confirmar alimentação do modelo exato do encoder**; saídas NPN abertas usam pull-up para 5 V do Nano, nunca para tensão maior. O firmware habilita pull-ups internos (`ENCODER_PULLUPS=1`). Verificar níveis com multímetro/osciloscópio antes de conectar as entradas, inclusive quando a alimentação do encoder for 6–24 V.
5. ACS712-20A VCC -> 5 V lógico, GND -> GND do Nano, OUT -> A0. Não confundir os três pinos lógicos com os bornes de corrente. O circuito de corrente do sensor deve ser **em série** no ramo escolhido; o README original descreve o ramo entre driver e motor, mas ligação exata deve ser confirmada fisicamente, incluindo a polaridade e isolação.
6. LED L do Nano está integrado no D13: nenhuma ligação extra.
7. USB Nano -> computador. Não ligar cargas ao USB sem dimensionamento; verificar a forma de alimentação do Nano caso também exista outra fonte de 5 V.

## Potência — antes da primeira energização

- Motor RE40 -> saídas do L298N, passando em série pelos terminais de corrente do ACS712 conforme topologia e polaridade verificadas.
- Fonte DC -> alimentação do driver conforme o módulo físico e limites do fabricante, **não presumir** tensão com base apenas na família RE40.
- Validar se L298N pode atender corrente de operação, partida e bloqueio do RE40. A presença de um ACS712-20A não amplia a capacidade do L298N. O L298N é tipicamente uma ponte de baixa corrente com perdas consideráveis; nunca interpretar a escolha do módulo como compatibilidade comprovada de 150 W.
- Prever fusível/proteção de sobrecorrente, botão/interruptor físico de desligamento, isolação de conexões, gestão térmica e mecânica segura antes de ensaios energizados.
- Não retirar/conectar fios de encoder, sensor ou motor enquanto energizado. Não usar o software/timeout como parada de emergência.

## Verificações por etapas

**Etapa A:** fonte de potência desconectada, verificar curto, GND, 5 V e níveis A/B; compilar e gravar. **Etapa B:** abrir painel e confirmar valores ADC/telemetria/LED; testar encoder girando manualmente sem riscos mecânicos; validar 1440 contagens por volta do eixo medido. **Etapa C:** calibrar zero do ACS712 com corrente nula; ler diagnósticos. **Etapa D:** só após dimensionamento elétrico e proteção, realizar teste controlado com motor sem carga e instrumentação. **Etapa E:** coletar curvas e avaliar melhorias. 

A tensão do motor **não é medida** por sensor no projeto. Não inventar essa leitura.
