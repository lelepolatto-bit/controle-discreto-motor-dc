# Modelagem e identificação

Com velocidade e posição referidas ao eixo de saída do redutor, a aproximação eletromecânica usada nos relatórios é

$$
L\dot i=V-Ri-k_e\omega,\qquad
J\dot\omega=k_t i-b\omega-T_c\operatorname{sgn}(\omega)-T_L,\qquad
\dot\theta=\omega.
$$

A força contraeletromotriz $k_e\omega$ se opõe à tensão na armadura. O torque eletromagnético é $k_ti$, o atrito viscoso é $b\omega$ e o atrito de Coulomb $T_c\operatorname{sgn}(\omega)$ muda de sinal com a rotação. O torque $T_L$ representa carga externa, incluindo o desbalanceamento do disco. Na simulação, aproxima-se o atrito de Coulomb por uma tangente hiperbólica na vizinhança de zero.

Se $n=\omega_m/\omega$ é a razão do redutor e $\eta$ sua eficiência, a inércia do rotor referida à saída é $n^2J_m$ e o torque útil idealizado na saída é $n\eta T_m$. A força contraeletromotriz mantém a referência à velocidade do rotor, isto é, $k_{e,m}\omega_m=(nk_{e,m})\omega$. A igualdade numérica $k_t=k_e$ no SI foi adotada no modelo efetivo para a identificação. Com eficiência menor que a unidade, as constantes referidas à saída não têm necessariamente o mesmo valor físico.

## Ajustes e procedência

Foi interpolada a velocidade de C0 nos pontos de PWM do ensaio com multímetro. Ajustou-se $V=Ri+k_e\omega$ por mínimos quadrados em regime estacionário, na faixa comum até PWM 225. Uma regressão de $k_t i$ em $\omega$ estimou $b$ e $T_c$. A reta de tensão pelo PWM forneceu $k_V$. A regressão de fase do harmônico de uma volta, com atraso $\arctan(\omega\tau)$, sustentou a adoção de $\tau$ em torno de 10 ms. A inércia nominal foi calculada a partir desse valor. [Código original](../matlab/originais) · [Relatório de modelagem](../results/relatorios/MODELAGEM-E-CONTROLE-MOTOR.pdf)

| Parâmetro | Valor nominal | Origem e referência |
| --- | ---: | --- |
| $R$ | 0,87 ± 0,14 Ω | Resistência efetiva do modelo de circuito, incerteza do ajuste, com velocidade referida à saída |
| $L$ | 0,024 mH | Valor de catálogo da armadura |
| $k_e$ | 0,1147 V·s/rad | Ajuste com velocidade no eixo de saída |
| $k_t$ | 0,1147 N·m/A | Hipótese $k_t=k_e$ do modelo efetivo na saída |
| $b$ | 0,0102 N·m·s/rad | Inclinação de $k_ti$ por velocidade, referida à saída |
| $T_c$ | 0,0316 N·m | Intercepto da mesma reta |
| $J$ | $2{,}53\times10^{-4}$ kg·m² | Calculado de $\tau=10$ ms no eixo de saída |
| $k_V$ | 0,0304 V/PWM | Inclinação da reta tensão nos terminais × PWM |
| $\tau$ | 10 ms | Nominal de projeto, orientado pelo ajuste de fase C2–C6 |
| $T_s$ | 5 ms | Período de projeto, diferente da janela de velocidade da coleta |

O caso de sensibilidade fixa $R=1{,}2\ \Omega$ e reajusta as demais constantes com os mesmos dados, resultando em $k_e=k_t=0{,}0816$, $b=0{,}0073$, $T_c=0{,}0225$, $J\approx1{,}28\times10^{-4}$ e $K\approx0{,}1615$. A resistência de catálogo da armadura de 0,115 Ω não representa a resistência efetiva do modelo estimado.

## Modelo completo

No modelo linear sem o termo de Coulomb, com $x=[i\ \omega\ \theta]^\mathsf{T}$ e entradas $[V\ T_L]^\mathsf{T}$, usa-se

$$
A_f=\begin{bmatrix}-R/L&-k_e/L&0\\k_t/J&-b/J&0\\0&1&0\end{bmatrix},\quad
B_f=\begin{bmatrix}1/L&0\\0&-1/J\\0&0\end{bmatrix},\quad
C_f=\begin{bmatrix}0&1&0\\0&0&1\end{bmatrix},\quad D_f=0.
$$

O modo elétrico $L/R\approx0{,}028$ ms é rápido perante a dinâmica mecânica. Para projeto, toma-se $i\simeq(V-k_e\omega)/R$, usa-se $V\simeq k_Vu$ em incrementos e agrupa-se o atrito seco em um deslocamento de velocidade. Assim,

$$
G(s)=\frac{K}{\tau s+1},\qquad K=\frac{k_V k_t}{Rb+k_tk_e}\simeq0{,}1583,\qquad
\tau=\frac{JR}{Rb+k_tk_e}.
$$

A função descreve a relação incremental PWM–velocidade em torno da operação. Baixo PWM, saturação, atrito de partida, limite da fonte e carga periódica exigem termos ou ensaios adicionais.

## Modelo reduzido e ZOH

Para $x=[\theta\ \omega]^\mathsf{T}$, $y=[\theta\ \omega]^\mathsf{T}$ e entrada PWM $u$,

$$
A=\begin{bmatrix}0&1\\0&-1/\tau\end{bmatrix},\quad
B=\begin{bmatrix}0\\K/\tau\end{bmatrix},\quad C=I_2,\quad D=0.
$$

A leitura de posição do encoder isoladamente usa $C_\theta=[1\ 0]$. A função de transferência de velocidade usa $C_\omega=[0\ 1]$. Com PWM constante em cada intervalo, $\Phi=e^{AT_s}$ e $\Gamma=\int_0^{T_s}e^{A\lambda}B\,d\lambda$. Para $a=e^{-T_s/\tau}$,

$$
\Phi=\begin{bmatrix}1&\tau(1-a)\\0&a\end{bmatrix}
\simeq\begin{bmatrix}1&0{,}003935\\0&0{,}606531\end{bmatrix},\qquad
\Gamma=\begin{bmatrix}K[T_s-\tau(1-a)]\\K(1-a)\end{bmatrix}
\simeq\begin{bmatrix}1{,}687\times10^{-4}\\0{,}06229\end{bmatrix}.
$$

Para verificações numéricas, o bloco exponencial $\exp(T_s[\,A\ B;\ 0\ 0\,])$ fornece ambas as matrizes, inclusive as do modelo físico se forem usadas $A_f,B_f$. Com o sinal de posição, o sistema reduzido é observável e controlável com os parâmetros nominais. Para velocidade escalar, $G_d(z)=0{,}06229/(z-0{,}60653)$.

## Validação disponível

O relatório apresenta erro RMS de 0,59 rad/s em velocidade e 0,067 A em corrente para o ajuste identificado, contra 0,73 rad/s e 0,079 A para o caso $R=1{,}2\ \Omega$. É uma verificação de regime com dados disponíveis, que inclui a base de ajuste. O degrau de PWM 0→100 do relatório compara a integração do modelo físico com a aproximação reduzida. A constante de tempo de aproximadamente 16 ms estimada na campanha de 119,31 g e a robustez simulada com 20 ms ajudam a analisar sensibilidade ao modelo nominal. [Resultados de bancada e simulação](../results/README.md)
