# Modelo ajustado no MATLAB

O ajuste foi executado no MATLAB R2026a sobre os arquivos já gravados da
bancada, sem comunicação serial nem acionamento do motor. Os resultados
finais estão em [ajuste_matlab_20261114_232034](../../dados/modelagem/ajuste_matlab_20261114_232034/RELATORIO_AJUSTE.md).

Foram comparadas quatro famílias, cada uma com atrasos de 0, 10, 20 e 30 ms:
primeira ordem linear, primeira ordem com curva estática quadrática,
segunda ordem com curva quadrática e primeira ordem com curva quadrática e
histerese. Cada configuração recebeu três condições iniciais de otimização.
Os limites foram 350 iterações ou 600 avaliações por partida. A triagem e o
ajuste final somaram 19.405 avaliações da função objetivo; houve ainda vinte
ajustes internos de validação cruzada por arquivo.

Os quatro primeiros mapas foram usados no ajuste inicial e o quinto na
seleção do atraso. A comparação por arquivo e uma regra de uma margem de
erro padrão favoreceram a família quadrática de primeira ordem, pois as
famílias mais complexas ficaram praticamente empatadas. Essa validação
cruzada é interna: a escolha prévia do atraso já examinou os mapas.
Após essa escolha, o modelo foi reajustado aos cinco mapas. Os cinco E09
não participaram da otimização; entretanto, já haviam sido analisados antes,
portanto não representam uma nova validação cega.

## Equações e coeficientes

Com velocidade interna x em RPM no eixo de saída e q=(PWM−80)/16:

```text
F(PWM) = 130,81458 + 26,53886 q − 3,66633 q²
0,0415936 dx/dt + x = F(PWM(t − 0,020))
RPM prevista[k] = média de x no intervalo de aquisição de 10 ms
```

O modelo cobre PWM 64 a 96, giro positivo contínuo e esta montagem. Partida,
STOP, reversão e operação a PWM 255 não foram incluídos no ajuste. O estado
inicial é estimado uma vez com os primeiros 300 ms do trecho já estabilizado;
depois disso, a simulação não recebe correções pela velocidade medida.

| Coeficiente ajustado | Valor aproximado | Unidade |
|---|---:|---|
| Equilíbrio em PWM 80 | 130,815 | RPM |
| Ganho local em PWM 80 | 1,65868 | RPM/PWM |
| Curvatura para q² | −3,66633 | RPM |
| Constante de tempo | 41,59 | ms |
| Atraso selecionado | 20 | ms |

Atraso e constante de tempo são correlacionados. A seleção em uma grade de
10 ms não confirma um atraso físico de exatamente 20 ms. Casas adicionais
nos arquivos servem para reprodução numérica, sem representar precisão
metrológica.

A linearização no PWM 80, com entrada ΔPWM e saída Δvelocidade em rad/s, é:

```text
G(s) = 0,17369645 exp(−0,020s) / (0,04159361s + 1)
```

Essa FT descreve a velocidade interna; a média temporal do encoder é aplicada
separadamente na comparação com as amostras. A curva estática quadrática é
necessária para reproduzir o modelo completo ao variar o ponto de operação.

## Comparação e limite do ajuste

| Métrica nos cinco E09 | Modelo anterior | Modelo escolhido |
|---|---:|---:|
| RMSE médio | 8,512 RPM | 8,340 RPM |
| FIT médio | 58,79% | 59,61% |
| RMSE normalizado pelo mesmo span de 54,07594 RPM | 15,74% | 15,42% |

A melhora do RMSE foi de aproximadamente 2%. A meta de 5% normalizado não
foi atingida. Permanecem diferenças de nível entre sessões e correlação dos
erros. Não foram adicionados offsets específicos às sessões E09 para reduzir
artificialmente esses erros.

O menor RMSE exploratório dos dezesseis candidatos em E09 foi 8,323 RPM,
obtido com histerese e atraso de 10 ms. Seus coeficientes também foram
preservados. Essa pequena vantagem sobre 8,340 RPM não demonstrou benefício
suficiente na seleção interna para justificar sua complexidade como modelo
principal. Nenhum método empregado garante o mínimo global entre todos os
modelos possíveis.

O ajuste foi encerrado nos critérios de convergência e orçamento definidos.
As três partidas finais convergiram para o mesmo custo. Uma segunda execução
reproduziu exatamente os coeficientes, a validação cruzada e as métricas E09.
Testes com dados sintéticos verificaram a recorrência de primeira ordem, a
integração de segunda ordem por exponencial de matriz e o bloqueio de PWM
fora da faixa.

Os coeficientes são do modelo PWM–velocidade. Não substituem medições físicas
independentes de Ra, La, Ke, Kt, J ou b. Sem tensão terminal sincronizada,
calibração de corrente e informação adicional, ajustar livremente todas essas
constantes permitiria múltiplas combinações sem comprovar seus valores reais.

## Ordem do modelo físico e do modelo ajustado

O modelo eletromecânico de velocidade com indutância de armadura e inércia é
de segunda ordem. No eixo de saída, com carga perturbadora nula:

\[
\frac{\Omega_o(s)}{V_a(s)}=
\frac{NK_t}{L_aJ_{\mathrm{eq}}s^2+
(L_ab_{\mathrm{eq}}+R_aJ_{\mathrm{eq}})s+
R_ab_{\mathrm{eq}}+N^2K_eK_t}.
\]

As duas variáveis dinâmicas são corrente e velocidade. A redução de ordem
aproxima a corrente como quase estática na faixa observada; não afirma que a
indutância real seja zero. A estrutura elétrica com R e L e o acoplamento de
corrente, torque e velocidade são descritos no
[modelo de motor CC da MathWorks](https://www.mathworks.com/help/simscape-electrical/ref/dcmotor.html).

Nos dados, a família quadrática de segunda ordem teve RMSE médio interno de
5,62221 RPM contra 5,63094 RPM da família quadrática de primeira ordem: melhora
de aproximadamente 0,16%. O candidato de segunda ordem selecionado inicialmente,
ajustado nos quatro primeiros mapas, apresentou constantes de tempo de
53,25574 ms e 1,19741 ms, com atraso de 10 ms. A constante rápida está abaixo
da janela de aquisição de 10 ms e depende da separação entre atraso e polos;
não foi confirmada como constante elétrica do motor, nem usada para calcular La.

Portanto, segunda ordem é a estrutura física de referência para velocidade;
primeira ordem é a aproximação escolhida para os dados e a faixa desta bancada.
O termo quadrático da curva estática é uma não linearidade de entrada, não uma
segunda derivada temporal. Além disso, o atraso puro exp(−Td·s) é um elemento
não racional: a ordem indicada nas tabelas refere-se à parte racional do modelo.

## Uso no MATLAB

Na raiz do repositório:

```matlab
addpath('matlab');
S = load('dados/modelagem/ajuste_matlab_20261114_232034/modelo_ajustado.mat');
G = S.G;                   % Linearização contínua, saída rad/s.
Gz = S.Gz;                 % ZOH, Ts = 10 ms.
modelo = S.resultado.modelo;
disp(S.resultado.avaliacao_E09.tabela);
```

Para repetir toda a busca, preservando a saída anterior:

```matlab
testar_ajuste_motor;
r = ajustar_motor_bancada;  % Cria uma nova pasta com data e hora.
```

`prever_motor_ajustado(modelo, PWM, RPM_inicial, 0.01)` simula a saída média
do encoder para um vetor de PWM na faixa identificada. `modelo_ajustado.mat`
inclui o modelo principal, G, Gz, todos os candidatos e suas métricas.
Os CSVs, JSON, gráficos, fontes executados e hashes estão junto ao relatório.

![Modelo e ensaios](../../dados/modelagem/ajuste_matlab_20261114_232034/comparacao_cinco_ensaios.png)

![Transição e resíduos](../../dados/modelagem/ajuste_matlab_20261114_232034/transitorio_e_residuos.png)

Métodos: [validação de modelos — MathWorks](https://www.mathworks.com/help/ident/ug/validating-models-after-estimation.html)
e [fminsearch — MathWorks](https://www.mathworks.com/help/matlab/ref/fminsearch.html).
