| PWM | Rotação na saída | Corrente indicada com sensibilidade nominal, sem calibração independente de ganho |
|---:|---:|---:|
| 64 | 100,05 RPM | 0,514 A |
| 80 | 130,15 RPM | 0,629 A |
| 96 | 153,22 RPM | 0,736 A |

| Parâmetro | Valor | Unidade | Método | Incerteza | Status |
|---|---:|---|---|---|---|
| Ra | 1,35 | Ω | Multímetro, medição anterior | Não quantificada | Provisório |
| La | — | H | Transitório elétrico | Aquisição insuficiente | Não identificado |
| Ke | 0,04606 | V·s/rad | Cálculo histórico | Não quantificada | Condicional |
| Kt | 0,04606 | N·m/A | Igualdade SI com Ke | Herda a de Ke | Derivado |
| Jd | 1,24162 × 10⁻⁴ | kg·m² | STL com PLA sólido hipotético | Preenchimento e massa desconhecidos | Geométrico |
| Jeq | — | kg·m² | Ajustes integrais e de trajetória | Divergência entre métodos | Não confirmado |
| beq | — | N·m·s/rad | Ajustes dinâmicos | Dependente das hipóteses | Não confirmado |
| τc | — | N·m | Modelo mecânico | Confundido com carga e offset | Não separado |

| Coeficiente do modelo MATLAB escolhido | Valor | Unidade | Método | Incerteza | Status |
|---|---:|---|---|---|---|
| Equilíbrio em PWM 80 | 130,81458 | RPM de saída | Ajuste conjunto dos cinco mapas | Faixa entre folds: 130,22382–131,44990 RPM; não é IC95 | Empírico, PWM 64–96 |
| Ganho local em PWM 80 | 1,65868 | RPM/PWM | Derivada da curva estática em PWM 80 | Faixa entre folds: 1,65721–1,65981 RPM/PWM; não é IC95 | Empírico, não Ke nem Kt |
| Ganho local em PWM 80, SI | 0,17369645 | (rad/s)/PWM | Conversão de RPM para rad/s | Mesmas limitações do ganho em RPM/PWM | Linearização local |
| Ganho por 16 PWM | 26,53886 | RPM | Curva estática com q = (PWM − 80)/16 | Faixa entre folds: 26,51533–26,55699 RPM; não é IC95 | Coeficiente de q |
| Curvatura estática | −3,66633 | RPM | Ajuste da curva de equilíbrio | Faixa entre folds: −3,75289 a −3,61305 RPM; não é IC95 | Coeficiente de q²; não define a ordem dinâmica |
| Constante de tempo dominante | 41,59 | ms | Dinâmica de primeira ordem com atraso | Faixa entre folds: 37,15–45,87 ms, com atraso fixo; não é IC95 | Aproximação empírica reduzida |
| Atraso selecionado | 20 | ms | Busca em grade de 0, 10, 20 e 30 ms | Correlacionado com a constante de tempo; precisão física não determinada | Atraso efetivo |
| Período de aquisição | 10 | ms | Telemetria nos trechos usados | Uniformidade verificada no recorte | 100 Hz; velocidade média por janela |
| RMSE médio nos cinco E09 | 8,34040 | RPM | Simulação sem reajuste nos E09 | Desvio entre ensaios: 1,98599 RPM | Avaliação histórica reutilizada; não nova validação cega |
| FIT médio nos cinco E09 | 59,6143 | % | Comparação entre previsão e medição | Varia entre ensaios | Não comprova identificação física |
| RMSE normalizado | 15,4235 | % | RMSE dividido pelo span fixo de 54,07594 RPM | Não é incerteza dos parâmetros | Meta de 5% não atingida |

| Modelo de velocidade | Ordem dinâmica racional | Curva estática | RMSE médio na validação cruzada interna por arquivo | Interpretação |
|---|---:|---|---:|---|
| Linear de primeira ordem | 1, mais atraso | Linear | 5,90390 RPM | Referência entre famílias |
| Quadrático de primeira ordem | 1, mais atraso | Quadrática | 5,63094 RPM | Família escolhida pela regra de simplicidade |
| Quadrático de segunda ordem | 2, mais atraso | Quadrática | 5,62221 RPM | Melhora de cerca de 0,16% sobre primeira ordem quadrática |
| Quadrático com histerese | 1, mais atraso | Quadrática e memória do sentido do degrau | 5,60745 RPM | Benefício pequeno; não escolhido como principal |

| Coeficiente do candidato de segunda ordem | Valor | Unidade | Método | Incerteza | Status |
|---|---:|---|---|---|---|
| Constante de tempo lenta | 53,25574 | ms | Candidato ajustado nos quatro primeiros mapas; atraso selecionado pelo quinto | Correlacionada com atraso e polo rápido; incerteza não quantificada | Empírico, não constante física confirmada |
| Constante de tempo rápida | 1,19741 | ms | Mesmo candidato de segunda ordem | Menor que a janela de 10 ms; dinâmica rápida não confirmada | Não permite calcular La com confiança |
| Atraso selecionado | 10 | ms | Mesmo candidato de segunda ordem | Busca em grade de 10 ms | Não comparar como precisão superior ao modelo reduzido |

| Estrutura física | Ordem para entrada Va e saída velocidade | Justificativa | Situação nesta bancada |
|---|---:|---|---|
| Motor CC com indutância e inércia | 2 | Denominador La·Jeq·s² + (La·beq + Ra·Jeq)·s + Ra·beq + N²·Ke·Kt | Estrutura teórica; coeficientes físicos incompletos |
| Aproximação com dinâmica elétrica desprezada | 1 | Eliminação quase estática da corrente na faixa de interesse | Modelo reduzido; não implica La fisicamente igual a zero |
