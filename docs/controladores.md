# Projeto dos controladores discretos

O erro usado nas simulações é $e[k]=r[k]-\hat\omega[k]$. A velocidade estimada vem do incremento do encoder em $T_s=5$ ms, com resolução nominal de 0,873 rad/s por contagem. O PWM é saturado em 0–255 e arredondado para inteiro. Nos controladores integrais, o integrador só aceita a atualização quando o comando está dentro dos limites ou quando o erro ajuda a sair da saturação.

| Controle | Lei discreta antes da saturação | Característica |
| --- | --- | --- |
| PD | $u=K_p e[k]+K_d(e[k]-e[k-1])/T_s$ | A derivada atua no transitório. O erro persistente é necessário para manter o esforço proporcional. |
| PI | $I[k]=I[k-1]+K_i T_s e[k]$, $u=K_p e[k]+I[k]$ | Compensa carga constante e atrito em regime, sujeito à capacidade do atuador. |
| PID | $u=K_p e[k]+I[k]+K_d(e[k]-e[k-1])/T_s$ | A derivada melhora a acomodação no cenário nominal e amplifica variações da medição quantizada. |
| LQR | $u=\bar N r[k]-k_\omega\hat\omega[k]$ | A realimentação minimiza um custo quadrático e o pré-filtro define ganho estático unitário para a planta linear nominal. O erro com carga constante permanece. |
| LQI | $z[k]=z[k-1]+T_s e[k]$, $u=-k_\omega\hat\omega[k]+k_I z[k]$ | Usa realimentação de velocidade e estado integral, com ação proporcional sobre a medida e rejeição de carga constante quando há autoridade de controle. |

A sintonia de PD, PI e PID usa `pidtune` com frequência alvo de 120 rad/s e margem de fase desejada de 65°. A comparação JME usa as leis explícitas acima na simulação. O LQR/LQI usa `dlqr` e a equação de Riccati para minimizar $\sum_k(x_k^\mathsf{T}Qx_k+R_u u_k^2)$. O script de referência usa $Q=1$ no LQR e procura $R_u$ para o polo alvo $e^{-120T_s}$. No LQI, fixa $R_u=10^{-2}$ e ajusta o peso integral em $Q=\mathrm{diag}(1,10^q)$ pelo raio espectral do sistema aumentado. Para $a=e^{-T_s/\tau}$, $b_d=K(1-a)$, o projeto usa $A_a=[\,a\ 0;\ -T_s\ 1\,]$ e $B_a=[\,b_d;\ 0\,]$. No LQR, $\bar N=(1-a+b_d k_\omega)/b_d$. A implementação simulada calcula o candidato a integrador com o erro corrente antes de saturar o PWM.

## Ganhos registrados

| Controlador | $K_p$ ou $k_\omega$ | $K_i$ ou $k_I$ | $K_d$ | $\bar N$ |
| --- | ---: | ---: | ---: | ---: |
| PD | 10,18 | — | 0,0254 | — |
| PI | 8,90 | 868 | — | — |
| PID | 12,04 | 969 | 0,0291 | — |
| LQR | 0,927 | — | — | 7,24 |
| LQI | 9,08 | 736 | — | — |

Valores para a planta com $R$ identificado. O caso $R=1{,}2\ \Omega$ e seus ganhos estão na [Tabela 6 do relatório](../results/relatorios/MODELAGEM-E-CONTROLE-MOTOR.pdf) e nos [scripts recuperados](../matlab/recuperados/README.md).

## Degrau nominal com carga

O cenário simula 0→20 rad/s em 0,05 s, 20→30 rad/s em 0,35 s e degrau de carga de 0,05 N·m em 0,60 s. O integrador da planta usa passo de 0,1 ms e a lei de controle é atualizada a cada 5 ms. O sobressinal toma como base a amplitude de 10 rad/s do segundo degrau. A acomodação usa ±5% de 30 rad/s antes da carga. O erro final da tabela é a média pré-carga de $r-\omega$ (0,50–0,60 s), e a queda é $30-\min\omega$ após a carga. IAE é a integral do erro absoluto e TV é a soma das mudanças absolutas do PWM ao longo do cenário.

| Controlador | Sobressinal | Acomodação | Erro pré-carga (rad/s) | Queda (rad/s) | IAE | TV do PWM |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| PD | 0% | — | 11,98 | 13,72 | 9,26 | 2964 |
| PI | 7,8% | 25,5 ms | 0,02 | 0,98 | 0,36 | 1751 |
| PID | 12,0% | 18,3 ms | −0,01 | 1,55 | 0,47 | 3733 |
| LQR | 0% | 25,7 ms | 1,04 | 2,89 | 1,66 | 307 |
| LQI | 4,6% | 33,6 ms | 0,00 | 0,97 | 0,60 | 1299 |

![Resposta nominal dos controladores com degrau de carga, figura original](../results/figuras/documento-tecnico/p19-resposta-nominal.png)

No cenário nominal, o PI teve menor IAE. O LQI combinou a menor queda observada com sobressinal e variação de PWM inferiores aos do PI/PID, aceitando maior acomodação. O PID acomodou mais rápido e teve maior TV e sobressinal. O LQR usou o PWM mais suave, mas ficou com mais erro sob carga. O PD ficou fora da faixa de acomodação. O LQI escalar pode ser interpretado como um PI de dois graus de liberdade, com ação proporcional sobre a medida. O resultado depende da sintonia, da saturação e da perturbação escolhida.

Na simulação do parafuso de 119,31 g, o PI e o LQI reduziram a componente de velocidade a uma volta por ciclo em cerca de quatro vezes em relação à malha aberta. A aceleração prevista a uma volta foi similar para PI, PID e LQI na vizinhança de 30 rad/s, pois o modelo vincula essa componente à rotação e ao desbalanceamento. Os cinco controladores foram avaliados em simulação. A avaliação física em malha fechada permanece pendente. O LQG aparece como extensão de projeto para estudo de observador e ruído. [Comparação com carga periódica](../results/relatorios/COMPARACAO-ENSAIO-119G_v3.pdf)
