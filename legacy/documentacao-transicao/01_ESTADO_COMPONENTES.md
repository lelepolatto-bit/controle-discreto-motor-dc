# Estado consolidado: fatos, hipóteses e pendências

## Componentes físicos / informados

| Peça | Informação disponível | Observações |
|---|---|---|
| Controle | Arduino Nano clássico, ATmega328P, 16 MHz | Firmware em C puro/AVR Libc. USB para PC. |
| Driver | Módulo L298N | ENA D5, IN1 D8, IN2 D9; escolhido para o projeto. Corrente/temperatura exigem validação física. |
| Motor | Maxon RE40, família 150 W | Tensão e `part number` EXATOS não confirmados; catálogo tem versões 12/24/48 V. |
| Redutor | Maxon GP52C | Usuário informou relação **6:1**. Catálogo disponível não exibe 6:1 entre versões padrão listadas: confirmar placa/contagem mecânica antes de usar em cálculos finais. |
| Encoder | E38S6, incremental A/B, NPN coletor aberto, **360 pulsos/volta** | A D2 e B D3; `ENCODER_CPR=1440` pressupõe 360 ciclos de canal e quadratura x4. Posição mecânica de instalação (motor/saída do redutor) ainda não confirmada. |
| Corrente | ACS712-20A (módulo família HW-872) | Alimentação 5 V; OUT A0; sensibilidade nominal 0,100 V/A, tensão zero nominal ~2,5 V. Requer calibração. |
| Indicador | LED L do Nano | D13 interno. |
| Conversor disponível no acervo | MP1584 | Há imagem de pinagem; uso/conexão no circuito não comprovado. Não assumir que alimenta o Nano. |
| Fonte | Não especificada | Tensão/corrente e fusível não documentados. |
| Sensor de tensão | **Não existe** | Não criar nem adicionar função. |

## Pinagem do firmware original

| Sinal | Nano | Registrador | Ligação |
|---|---|---|---|
| ENA (PWM) | D5 | PD5 / OC0B | ENA no L298N (remover jumper ENA, se presente, para comandar PWM) |
| IN1 | D8 | PB0 | IN1 no L298N |
| IN2 | D9 | PB1 | IN2 no L298N |
| Encoder A | D2 | PD2 / INT0 | Saída A via interface NPN coletor aberto/pull-up 5 V |
| Encoder B | D3 | PD3 / INT1 | Saída B via interface NPN coletor aberto/pull-up 5 V |
| ACS712 OUT | A0 | PC0 / ADC0 | Saída analógica |
| LED L | D13 | PB5 | Já integrado à placa |
| Serial USB | D0/D1 | UART interna | Via conversor USB da placa; evitar usar D0/D1 em outros circuitos |

## Cálculos condicionais

- Quadratura x4 com 360 ciclos de cada canal -> 1440 contagens/volta do eixo medido.
- Se (e somente se) o encoder estiver **no motor** e redução real for 6:1: 8640 contagens por volta na saída; 0,0416667° por contagem ideal. O firmware atual NÃO aplica redução ao ângulo/RPM exibidos.
- Se encoder estiver **na saída**, ele mede 1440 contagens por volta da saída, sem multiplicar pela redução.
- Sensor ACS712-20A: `I[A]=(ADC*Vref/1023 - Vzero)/0.100` usando Vref e Vzero calibrados. Aproximação para 5 V: ~0,0489 A por contagem ADC. O zero e o Vref reais devem ser medidos.

## Ainda depende de confirmação física

1. `part number`/tensão e corrente do RE40; fonte disponível e proteção.
2. Redução 6:1 informada versus catálogo GP52C (verificar mecanicamente e etiqueta).
3. Local do encoder e definição se 360 PPR significa ciclos/canal ou contagens já decodificadas.
4. Calibração ACS712 com corrente zero, sinal e posição exata dos bornes de corrente.
5. Viabilidade do L298N com motor/carga e corrente de partida; limites térmicos.
6. Resultados de teste real com motor, sensor e redutor; objetivo futuro do controle (posição/velocidade/ambos).

Não transformar nenhuma dessas hipóteses em fato sem teste.
