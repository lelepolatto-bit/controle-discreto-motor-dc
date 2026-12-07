# Ajuste MATLAB aos dados da bancada

Analise offline, sem acionamento. Dez arquivos reais selecionados pela campanha; dados brutos preservados.

Quatro familias, quatro atrasos (0/10/20/30ms), tres partidas por configuracao, maximo600 avaliacoes por partida. Depois20 ajustes de validacao cruzada e tres partidas finais. Semente328. Parada por convergencia ou limite de iteracoes; nenhum ciclo ilimitado.

Os quatro primeiros mapas ajustam; o quinto seleciona o atraso. CV por arquivo compara familias; regra de uma SE prefere a mais simples. A selecao precedente usa os mesmos mapas: CV e diagnostico interno. E09 nao e usado na otimizacao nem na escolha; ja foi visto historicamente e nao constitui nova validacao cega.

Modelo escolhido: **quadratico_1ordem**, PWM64..96, giro positivo continuo. Exclui partida/parada e primeiro segundo. Saida RPM no eixo apos reducao.

q=(PWM-80)/16; equilibrio=rpm80+ganho*q+curvatura*q^2+histerese*sentido_do_ultimo_degrau. A media temporal do encoder e incluida exatamente na simulacao.

| Coeficiente | Valor | Unidade |
|---|---:|---|
| rpm80 | 130.8145825 | RPM |
| ganho por16PWM | 26.53886244 | RPM |
| curvatura | -3.666332819 | RPM |
| histerese | 0 | RPM |
| tau1 | 0.04159361173 | s |
| tau2 | 0 | s |
| atraso selecionado | 0.02 | s |

| Avaliacao E09 | Modelo anterior | Modelo novo |
|---|---:|---:|
| RMSE medio RPM | 8.51179 | 8.34040 |
| FIT medio % | 58.78718 | 59.61430 |

Normalizacao fixa=54,07594RPM (span do modelo anterior entre64e96), comum a todos candidatos. Novo erro normalizado medio=15.4235%. Meta5% atingida: false.

Linearizacao local no PWM80: entrada Delta_PWM, saida Delta_omega_o [rad/s]. Nao e Va->omega e nao fornece constantes fisicas independentes. G e Gz salvos no MAT descrevem velocidade instantanea latente; a previsao comparada com encoder inclui adicionalmente a media em cada janela de10ms.

```matlab
K_SI = 0.173696448497;
tau1 = 0.0415936117301;
tau2 = 0;
atraso = 0.02;
G = tf(K_SI,[tau1,1],InputDelay=atraso);
if tau2>0, G = G*tf(1,[tau2,1]); end
Gz = c2d(G,0.01,'zoh');
```

Atraso e constante de tempo sao correlacionados. A grade de10ms nao permite tratar20ms ou tau com muitas casas decimais como precisao fisica. As casas adicionais no JSON permitem reproduzir calculos.

| Coeficiente da familia escolhida | Minimo entre folds | Maximo entre folds |
|---|---:|---:|
| rpm80 | 130.22382 | 131.4499 |
| ganho_por_16pwm | 26.515333 | 26.556991 |
| tau1_s | 0.037151482 | 0.045865351 |
| curvatura_rpm | -3.75289 | -3.6130506 |

Dispersao dos parametros entre folds: os valores completos estao em resultados.json/cv_modelos. Nao interpretar essa dispersao como incerteza metrologica nem como IC95: folds compartilham dados. Ra/La/Ke/Kt/J/b nao foram preenchidos artificialmente.

O melhor RMSE de E09 entre candidatos e apenas comparacao exploratoria. Escolhe-lo por E09 exigiria uma nova bateria independente para avaliar a escolha. O modelo principal conserva a regra estabelecida usando mapas.

Menor RMSE exploratorio entre16 candidatos: 8.323365RPM (quadratico_histerese, atraso10ms, ajustado nos primeiros quatro mapas). Parametros completos preservados em parametros_todos_candidatos.csv, resultados.json/candidatos e MAT. Diferenca pequena para o principal nao comprova superioridade fora destes dados.

Reproducao: addpath('matlab'); testar_ajuste_motor; r=ajustar_motor_bancada;

Referencias: [MathWorks: validacao de modelos](https://www.mathworks.com/help/ident/ug/validating-models-after-estimation.html) e [fminsearch](https://www.mathworks.com/help/matlab/ref/fminsearch.html).

![Cinco ensaios](comparacao_cinco_ensaios.png)

![Transitorio e residuos](transitorio_e_residuos.png)
