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

Linearizacao local no PWM80: entrada Delta_PWM, saida Delta_omega_o [rad/s]. Nao e Va->omega e nao fornece constantes fisicas independentes.

```text

G =
 
  From input "Delta_PWM" to output "Delta_omega_o":
                    0.1737
  exp(-0.02*s) * -------------
                 0.04159 s + 1
 
Continuous-time transfer function.
<a href="matlab:disp(char([10 32 32 32 32 32 32 32 78 117 109 101 114 97 116 111 114 58 32 123 91 48 32 48 46 49 55 51 55 93 125 10 32 32 32 32 32 68 101 110 111 109 105 110 97 116 111 114 58 32 123 91 48 46 48 52 49 54 32 49 93 125 10 32 32 32 32 32 32 32 32 86 97 114 105 97 98 108 101 58 32 39 115 39 10 32 32 32 32 32 32 32 32 32 73 79 68 101 108 97 121 58 32 48 10 32 32 32 32 32 32 73 110 112 117 116 68 101 108 97 121 58 32 48 46 48 50 48 48 10 32 32 32 32 32 79 117 116 112 117 116 68 101 108 97 121 58 32 48 10 32 32 32 32 32 32 32 73 110 112 117 116 78 97 109 101 58 32 123 39 68 101 108 116 97 95 80 87 77 39 125 10 32 32 32 32 32 32 32 73 110 112 117 116 85 110 105 116 58 32 123 39 39 125 10 32 32 32 32 32 32 73 110 112 117 116 71 114 111 117 112 58 32 91 49 215 49 32 115 116 114 117 99 116 93 10 32 32 32 32 32 32 79 117 116 112 117 116 78 97 109 101 58 32 123 39 68 101 108 116 97 95 111 109 101 103 97 95 111 39 125 10 32 32 32 32 32 32 79 117 116 112 117 116 85 110 105 116 58 32 123 39 39 125 10 32 32 32 32 32 79 117 116 112 117 116 71 114 111 117 112 58 32 91 49 215 49 32 115 116 114 117 99 116 93 10 32 32 32 32 32 32 32 32 32 32 32 78 111 116 101 115 58 32 91 48 215 49 32 115 116 114 105 110 103 93 10 32 32 32 32 32 32 32 32 85 115 101 114 68 97 116 97 58 32 91 93 10 32 32 32 32 32 32 32 32 32 32 32 32 78 97 109 101 58 32 39 39 10 32 32 32 32 32 32 32 32 32 32 32 32 32 32 84 115 58 32 48 10 32 32 32 32 32 32 32 32 84 105 109 101 85 110 105 116 58 32 39 115 101 99 111 110 100 115 39 10 32 32 32 32 83 97 109 112 108 105 110 103 71 114 105 100 58 32 91 49 215 49 32 115 116 114 117 99 116 93 10]))">Model Properties</a>


Gz =
 
            0.03712
  z^(-2) * ----------
           z - 0.7863
 
Sample time: 0.01 seconds
Discrete-time transfer function.
<a href="matlab:disp(char([10 32 32 32 32 32 32 32 78 117 109 101 114 97 116 111 114 58 32 123 91 48 32 48 46 48 51 55 49 93 125 10 32 32 32 32 32 68 101 110 111 109 105 110 97 116 111 114 58 32 123 91 49 32 45 48 46 55 56 54 51 93 125 10 32 32 32 32 32 32 32 32 86 97 114 105 97 98 108 101 58 32 39 122 39 10 32 32 32 32 32 32 32 32 32 73 79 68 101 108 97 121 58 32 48 10 32 32 32 32 32 32 73 110 112 117 116 68 101 108 97 121 58 32 50 10 32 32 32 32 32 79 117 116 112 117 116 68 101 108 97 121 58 32 48 10 32 32 32 32 32 32 32 73 110 112 117 116 78 97 109 101 58 32 123 39 39 125 10 32 32 32 32 32 32 32 73 110 112 117 116 85 110 105 116 58 32 123 39 39 125 10 32 32 32 32 32 32 73 110 112 117 116 71 114 111 117 112 58 32 91 49 215 49 32 115 116 114 117 99 116 93 10 32 32 32 32 32 32 79 117 116 112 117 116 78 97 109 101 58 32 123 39 39 125 10 32 32 32 32 32 32 79 117 116 112 117 116 85 110 105 116 58 32 123 39 39 125 10 32 32 32 32 32 79 117 116 112 117 116 71 114 111 117 112 58 32 91 49 215 49 32 115 116 114 117 99 116 93 10 32 32 32 32 32 32 32 32 32 32 32 78 111 116 101 115 58 32 91 48 215 49 32 115 116 114 105 110 103 93 10 32 32 32 32 32 32 32 32 85 115 101 114 68 97 116 97 58 32 91 93 10 32 32 32 32 32 32 32 32 32 32 32 32 78 97 109 101 58 32 39 39 10 32 32 32 32 32 32 32 32 32 32 32 32 32 32 84 115 58 32 48 46 48 49 48 48 10 32 32 32 32 32 32 32 32 84 105 109 101 85 110 105 116 58 32 39 115 101 99 111 110 100 115 39 10 32 32 32 32 83 97 109 112 108 105 110 103 71 114 105 100 58 32 91 49 215 49 32 115 116 114 117 99 116 93 10]))">Model Properties</a>

```

Dispersao dos parametros entre folds: os valores completos estao em resultados.json/cv_modelos. Nao interpretar essa dispersao como incerteza metrologica nem como IC95: folds compartilham dados. Ra/La/Ke/Kt/J/b nao foram preenchidos artificialmente.

O melhor RMSE de E09 entre candidatos e apenas comparacao exploratoria. Escolhe-lo por E09 exigiria uma nova bateria independente para avaliar a escolha. O modelo principal conserva a regra estabelecida usando mapas.

![Cinco ensaios](comparacao_cinco_ensaios.png)

![Transitorio e residuos](transitorio_e_residuos.png)
