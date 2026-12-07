# Limites de identificabilidade e divergencia de J

## Informacao efetivamente disponivel

Com i e omega apenas, a equacao mecanica identifica razoes como J/(N*Kt),
b/(N*Kt) e torque_constante/(N*Kt). Multiplicar simultaneamente Kt, J, b e o
torque por um mesmo fator produz a mesma trajetoria. Sem referencia de torque,
Kt confiavel ou inercia independente, a escala absoluta fica condicional.

Offset de corrente confunde-se com torque constante em um sentido. Atrito
Coulomb, carga constante, perdas do redutor e erro de zero nao sao separados
por uma unica direcao. Nao adicionar uma eficiencia independente quando as
perdas ja foram absorvidas nos termos equivalentes.

## Por que as estimativas de J divergem

Achados de codigo e dados, nao causas fisicas comprovadas isoladamente:

1. A regressao integral usa diferencas de RPM nas extremidades, apesar de a RPM
   ser media de 10 ms. Ruido/quantizacao nessas diferencas entra nos regressores
   e pode causar vies de erro nas variaveis, sobretudo nas longas regioes estaveis.
2. Janelas de 0,1/0,2/0,3 s sao sobrepostas e ponderam de modo diferente os
   poucos transitorios e os muitos pontos estaveis. O numero de janelas nao e
   o numero de experimentos independentes.
3. As colunas de omega integrada e duracao tem forte correlacao em faixa
   estreita. Torque constante e b podem se compensar. No ajuste anterior,
   o torque irrestrito ficou negativo em duas janelas e o restrito encostou em zero.
4. O metodo de trajetoria impos torque constante zero e ajustou erro de saida;
   o integral ajustou erro de equilibrio integrado. Sao hipoteses e criterios
   diferentes, nao duas medicoes equivalentes de uma inercia conhecida.
5. A media ADC de oito conversoes nao e a media de corrente nos mesmos 10 ms
   do encoder. Ripple, aliasing, fase da amostra e filtro desconhecido podem
   contaminar o torque indicado. Nao ha sincronismo eletrico medido com osciloscopio.
6. Kt veio de Ke condicional: Ra preliminar, Va manual e ganho de corrente
   nominal. Os erros e correlacoes desses parametros nao foram propagados.
7. Redutor e disco nao foram caracterizados separadamente; J e referido a
   saida e nao pode ser comparado diretamente ao J do rotor ou substituido por Jd.

A inercia integral historica foi 2,214e-4 a 5,570e-4 kg.m2; a trajetoria apenas
viscosa deu 1,542e-3. O ajuste pode ser numericamente estavel em cada metodo
sem representar uma constante fisica confirmada. O limite positivo do otimizador
nao e evidencia de identificacao. Os novos ensaios devem avaliar repetibilidade,
faixa, residuos e sensibilidade, preservando tambem os ajustes rejeitados.

## La e modelo reduzido

Nao ha resolucao de corrente rapida e tensao diferencial sincronizada. A
exportacao a 100 Hz e a media ADC nao identificam confiavelmente um tau eletrico
muito menor que 10 ms. Os 36,1 ou 60,7 ms historicos sao do conjunto PWM/RPM,
nao tau_e. Nao multiplicar esses tempos por Ra para inventar La.

A aproximacao sem La*di/dt pode ser investigada para velocidade em baixa
frequencia, mas nao significa medir La=0. Sem Va medido e J/b confirmados,
o bom ajuste PWM/RPM nao valida automaticamente a FT fisica reduzida.

## Modelo de estados que permanece parametrizado

Para x=[i;omega_o;theta_o] e entradas [Va;tau_L]:

```text
A = [-Ra/La, -N*Ke/La, 0;
      N*Kt/J, -b/J,    0;
      0,       1,     0]
B = [1/La, 0;
     0,   -1/J;
     0,    0]
```

O denominador de Omega/Va e
`La*J*s^2 + (La*b+Ra*J)*s + Ra*b + N^2*Ke*Kt`.
A relacao de reducao nao deve aparecer com apenas N no termo KeKt, e o eixo
referencial deve permanecer o de saida. Parametros nao identificados ficam
NaN no projeto MATLAB. O modelo completo nao e construido com numeros ficticios.

## Ruido para LQG

Variancia em repouso nao contem todo o ruido com PWM. Theta e omega sao
calculados do mesmo encoder e podem ter erros correlacionados no tempo e entre
si. Variancia zero de RPM parado nao autoriza um R de Kalman exatamente zero.
Residuos do modelo contem ruido, erro estrutural e perturbacoes; nao atribuir
toda sua variancia a Q de processo. Q/R do estimador nao sao os pesos Q/R do LQR.

## Referencias primarias consultadas

- [ST L298](https://www.st.com/resource/en/datasheet/l298.pdf): tabela de Enable baixo e quedas na ponte.
- [Allegro ACS712](https://www.allegromicro.com/-/media/files/datasheets/acs712-datasheet.pdf): sensibilidade e filtro; a placa montada nao foi caracterizada por esse datasheet.
- [Microchip ATmega328P](https://ww1.microchip.com/downloads/en/DeviceDoc/Atmel-7810-Automotive-Microcontrollers-ATmega328P_Datasheet.pdf): ADC, interrupcoes, timers e watchdog.
- [MathWorks DC Motor](https://www.mathworks.com/help/simscape-electrical/ref/dcmotor.html): modelo eletromecanico e hipotese ideal Ke/Kt.
- [Michigan CTMS Motor Speed](https://ctms.engin.umich.edu/CTMS/?example=MotorSpeed&section=SystemModeling): convencoes do modelo de velocidade; nenhum valor do exemplo foi usado como medicao.
- [MathWorks resid](https://www.mathworks.com/help/ident/ref/resid.html): analise de residuos; erros de simulacao livre aqui nao sao automaticamente inovacoes de um preditor.
- [NIST TN1297](https://www.nist.gov/pml/nist-technical-note-1297): incertezas de tipo A/B, combinacao e relato.
