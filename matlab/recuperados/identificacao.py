# Código recuperado de MOTOR-CC-DOCUMENTO-COMPLETO.pdf. Consulte README.md.
"""Identificação do motor CC com redução a partir dos ensaios de 30/11/2026.

Não usa a corrente (canal ainda não calibrado). Combina:
  - ganho estático PWM -> velocidade (escada de PWM);
  - resposta da velocidade ao torque conhecido do parafuso (m∙g∙r∙sen θ),
    em amplitude e fase, por ajuste síncrono de 1 vez por volta;
  - R_a medido com multímetro.
Uso: python identificacao.py
"""
import os
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
AQUI = os.environ.get("MOTOR_SAIDA") or os.path.join(RAIZ, "matlab", "saida")
DADOS = os.path.join(RAIZ, "data", "processed", "exportacao-200ms")
FIG = os.path.join(AQUI, "figuras")

VCC = 12.0                 # V, fonte (nominal, informado)
RA = 1.86                  # ohm, média de 5 leituras (2,1; 1,7; 1,6; 2,0; 1,9)
RA_DP = 0.21
G = 9.81
N_CPR = 1440               # contagens por volta do eixo de saída (ajuste síncrono)
W = 0.050                  # s, janela de média da velocidade no firmware
DESCARTE = 2
PWM_MAX = 240
COND_MAX = 3.0             # descarta patamares com ajuste síncrono mal condicionado

ENSAIOS = [  # nome, arquivo, massa (g), raio (mm)
    ("C0", "Sem_Peso.csv", 0.0, 0.0),
    ("C1", "02_parafuso_raio_25mm_200ms_2026-11-30.csv", 16.0, 25.0),
    ("C2", "03_parafuso_raio_35mm_200ms_2026-11-30.csv", 16.0, 35.0),
    ("C3", "04_parafuso_raio_50mm_200ms_2026-11-30.csv", 16.0, 50.0),
    ("C4", "05_parafuso_30p52g_raio_25mm_200ms_2026-11-30.csv", 30.52, 25.0),
    ("C5", "06_parafuso_30p52g_raio_35mm_200ms_2026-11-30.csv", 30.52, 35.0),
    ("C6", "07_parafuso_30p52g_raio_50mm_200ms_2026-11-30.csv", 30.52, 50.0),
]


def patamares():
    """Média, componente síncrona e condicionamento de cada patamar."""
    linhas = []
    for nome, arq, m, r in ENSAIOS:
        df = pd.read_csv(os.path.join(DADOS, arq))
        e = df[df.etapa == "exploratoria"].copy()
        e["i"] = e.groupby("pwm_aplicado").cumcount()
        e = e[(e.i >= DESCARTE) & (e.pwm_aplicado <= PWM_MAX)]
        for pwm, s in e.groupby("pwm_aplicado"):
            y = s.rpm_medido.abs().values * np.pi / 30          # rad/s
            th = 2 * np.pi * np.mod(s.encoder_contagem - s.encoder_delta / 2, N_CPR) / N_CPR
            X = np.c_[np.ones(len(y)), np.sin(th), np.cos(th)]
            c, *_ = np.linalg.lstsq(X, y, rcond=None)
            linhas.append(dict(ens=nome, torque=m / 1000 * G * r / 1000, pwm=pwm,
                               w=y.mean(), a1=np.hypot(c[1], c[2]),
                               fase=np.arctan2(c[2], c[1]), cond=np.linalg.cond(X)))
    return pd.DataFrame(linhas)


def atenuacao_janela(w):
    x = w * W / 2
    return np.sin(x) / x


def ajusta_tau(p, ensaios_fase):
    """Fase: phi_i = phi0_ensaio + atan(w_i∙tau). Varredura em tau, offset por ensaio
    resolvido pela média circular, peso = A1 (sinal) ao quadrado."""
    q = p[p.ens.isin(ensaios_fase) & (p.cond < COND_MAX)]
    taus = np.linspace(-0.02, 0.10, 1201)
    custo = []
    for tau in taus:
        tot = 0.0
        for _, s in q.groupby("ens"):
            r = s.fase - np.arctan(s.w * tau)
            off = np.angle(np.sum(s.a1 ** 2 * np.exp(1j * r)))
            d = np.angle(np.exp(1j * (r - off)))
            tot += np.sum(s.a1 ** 2 * d ** 2)
        custo.append(tot)
    custo = np.array(custo)
    i = custo.argmin()
    # intervalo aproximado: custo até 1 + 1/n_eff acima do mínimo (critério tipo F)
    n = len(q)
    lim = custo[i] * (1 + 4.0 / max(n - len(ensaios_fase) - 1, 1))
    dentro = taus[custo <= lim]
    return taus[i], (dentro.min(), dentro.max()), taus, custo, q


def ajusta_tau_amplitude(p, ensaios_amp):
    """Amplitude: A1_i = A0_ensaio ∙ sinc(w_i W/2) / sqrt(1 + (w_i tau)^2)."""
    q = p[p.ens.isin(ensaios_amp) & (p.cond < COND_MAX)]
    taus = np.linspace(0.0, 0.10, 1001)
    custo = []
    for tau in taus:
        tot = 0.0
        for _, s in q.groupby("ens"):
            g = atenuacao_janela(s.w) / np.sqrt(1 + (s.w * tau) ** 2)
            a0 = (s.a1 * g).sum() / (g * g).sum()
            tot += (((s.a1 - a0 * g) / a0) ** 2).sum()
        custo.append(tot)
    custo = np.array(custo)
    return taus[custo.argmin()], taus, custo


def estatico(p):
    """Ganho estático: w = K∙PWM + w0, todos os ensaios juntos (PWM 50-240)."""
    m = p.groupby(["ens", "pwm"]).w.mean().reset_index()
    K, w0 = np.polyfit(m.pwm, m.w, 1)
    res = m.w - (K * m.pwm + w0)
    porens = m.groupby("ens").apply(lambda s: np.polyfit(s.pwm, s.w, 1)[0], include_groups=False)
    return K, w0, np.sqrt((res ** 2).mean()), porens


def sensibilidade_torque(p, tau):
    """|dw/dT_L| a partir da ondulação em baixa velocidade (PWM 50-100), corrigida
    pela atenuação da janela de 50 ms e pela dinâmica de 1ª ordem com tau."""
    q = p[(p.pwm <= 100) & (p.cond < COND_MAX)].copy()
    q["a1c"] = q.a1 / (atenuacao_janela(q.w) / np.sqrt(1 + (q.w * tau) ** 2))
    a = q.groupby("ens").agg(torque=("torque", "first"), a1c=("a1c", "median")).reset_index()
    c = a[a.torque > 0]
    k_origem = (c.torque @ c.a1c) / (c.torque @ c.torque)
    k_lin, b_lin = np.polyfit(c.torque, c.a1c, 1)
    return a, k_lin, b_lin, k_origem


def zoh(tau, K, T):
    """Discretização ZOH de w/u = K/(tau s + 1) e do modelo [theta, w]."""
    a = np.exp(-T / tau)
    Phi = np.array([[1.0, tau * (1 - a)], [0.0, a]])
    Gam = np.array([[K * (T - tau * (1 - a))], [K * (1 - a)]])
    return a, Phi, Gam


def main():
    p = patamares()
    K, w0, rms, porens = estatico(p)
    print(f"Ganho estático K = {K:.4f} rad/s por PWM (w0 = {w0:+.2f} rad/s, resíduo RMS {rms:.2f} rad/s)")
    print("  por ensaio:", porens.round(4).to_dict())
    KV = K * 255 / VCC
    print(f"  em volts (12 V nominal): {KV:.3f} rad/(s∙V)")

    fase_ens = ["C2", "C3", "C4", "C5", "C6"]
    tau_f, ic_f, tf, cf, qf = ajusta_tau(p, fase_ens)
    print(f"tau pela fase ({', '.join(fase_ens)}; {len(qf)} patamares): {tau_f*1000:.1f} ms  [~{ic_f [0]*1000:.1f}; {ic_f[1]*1000:.1f}]")
    for e in fase_ens:
        t1, *_ = ajusta_tau(p, [e])
        print(f"  só {e}: {t1*1000:.1f} ms")
    tau_a, ta, ca = ajusta_tau_amplitude(p, ["C6"])
    tau_a2, *_ = ajusta_tau_amplitude(p, ["C3", "C4", "C5", "C6"])
    print(f"tau pela amplitude: C6 {tau_a*1000:.1f} ms | C3-C6 {tau_a2*1000:.1f} ms")
    return p, K, KV, w0, tau_f, ic_f, tau_a, tau_a2, tf, cf, ta, ca


def figuras(p, K, w0, tf, cf, ta, ca, t):
    cor = {"C0": "#1b1b1b", "C1": "#4c9be8", "C2": "#1f5fa8", "C3": "#0b2f5c",
           "C4": "#f0a35e", "C5": "#d0631a", "C6": "#7a2e05"}

    # 1. Mapa estático e reta do modelo
    fig, ax = plt.subplots(figsize=(7.2, 4.4))
    m = p.groupby(["ens", "pwm"]).w.mean().reset_index()
    for e, s in m.groupby("ens"):
        ax.plot(s.pwm, s.w, "o", ms=3, color=cor[e], label=e)
    x = np.array([50, 240])
    ax.plot(x, K * x + w0, "k--", lw=1, label=f"modelo: {K:.4f}∙PWM {w0:+.2f}")
    ax.set_xlabel("PWM aplicado (0-255)"); ax.set_ylabel("ω em regime (rad/s)")
    ax.grid(alpha=0.3); ax.legend(frameon=False, fontsize=8, ncol=2)
    fig.tight_layout(); fig.savefig(os.path.join(FIG, "01_ganho_estatico.png"), dpi=160); plt.close(fig)

    # 2. Fase da ondulação síncrona: dados (offset por ensaio removido) e atanω( τ)
    q = p[p.ens.isin(["C2", "C3", "C4", "C5", "C6"]) & (p.cond < COND_MAX)]
    fig, ax = plt.subplots(figsize=(7.2, 4.4))
    for e, s in q.groupby("ens"):
        r = s.fase - np.arctan(s.w * TAU_NOM)
        off = np.angle(np.sum(s.a1 ** 2 * np.exp(1j * r)))
        d = np.degrees(np.angle(np.exp(1j * (s.fase - off))))
        ax.scatter(s.w, d, s=8 + 400 * s.a1, color=cor[e], alpha=0.7, label=e)
    ww = np.linspace(0, 40, 100)
    for tau, ls in ((TAU_MIN, ":"), (TAU_NOM, "-"), (TAU_MAX, ":")):
        ax.plot(ww, np.degrees(np.arctan(ww * tau)), "k" + ls, lw=1, label=f"atanωτ(), τ = {tau*1000:.0f} ms" )
    ax.plot(ww, np.degrees(np.arctan(ww * 0.048)), color="grey", ls="--", lw=1, label="τ = 48 ms (limite da parada)")
    ax.set_ylim(-40, 80)
    ax.set_xlabel("ω (rad/s)"); ax.set_ylabel("atraso de fase da ondulação (graus)")
    ax.grid(alpha=0.3); ax.legend(frameon=False, fontsize=7, ncol=2)
    fig.tight_layout(); fig.savefig(os.path.join(FIG, "02_fase_tau.png"), dpi=160); plt.close(fig)

    # 3. Custo do ajuste de tau (fase e amplitude)
    fig, ax = plt.subplots(figsize=(7.2, 4.0))
    ax.plot(tf * 1000, cf / cf.min(), label="fase, C2-C6")
    ax.plot(ta * 1000, ca / ca.min(), label="amplitude, C6")
    ax.axvspan(TAU_MIN * 1000, TAU_MAX * 1000, color="grey", alpha=0.15, label="faixa adotada")
    ax.set_xlim(-5, 60); ax.set_ylim(0.9, 3)
    ax.set_xlabel("τ (ms)"); ax.set_ylabel("custo relativo ao mínimo")
    ax.grid(alpha=0.3); ax.legend(frameon=False, fontsize=8)
    fig.tight_layout(); fig.savefig(os.path.join(FIG, "03_ajuste_tau.png"), dpi=160); plt.close(fig)

    # 4. Resposta ao degrau prevista (PWM 0 -> 120) e ao torque do parafuso
    tt = np.linspace(0, 0.08, 400)
    fig, ax = plt.subplots(figsize=(7.2, 4.0))
    for tau, ls in ((TAU_MIN, ":"), (TAU_NOM, "-"), (TAU_MAX, ":")):
        ax.plot(tt * 1000, K * 120 * (1 - np.exp(-tt / tau)), "k" + ls, lw=1.2,
                label=f"τ = {tau*1000:.0f} ms")
    ax.set_xlabel("tempo (ms)"); ax.set_ylabel("ω (rad/s)")
    ax.set_title("Degrau previsto, PWM 0 → 120", fontsize=10)
    ax.grid(alpha=0.3); ax.legend(frameon=False, fontsize=8)
    fig.tight_layout(); fig.savefig(os.path.join(FIG, "04_degrau_previsto.png"), dpi=160); plt.close(fig)


TAU_NOM, TAU_MIN, TAU_MAX = 0.010, 0.005, 0.015   # s, síntese de fase e amplitude


def modelo(p, K, KV):
    linhas = []
    for nome, tau in (("mín", TAU_MIN), ("nom", TAU_NOM), ("máx", TAU_MAX)):
        a, k_lin, b_lin, k_or = sensibilidade_torque(p, tau)
        for kn, kv in (("com intercepto", k_lin), ("pela origem", k_or)):
            # torque em N∙m e A1 em rad/s: kv já está em rad/(s∙N∙m); B_ef = 1/|dw/dT|
            dwdT = kv
            B = 1 / dwdT
            kt = RA * KV * B          # N∙m/A, eixo de saída
            J = tau * B
            linhas.append(dict(tau_ms=tau * 1000, ajuste=kn, dwdT=dwdT, B_ef=B,
                               kt_out=kt, J=J))
    t = pd.DataFrame(linhas)
    print(t.round(5).to_string(index=False))
    t.to_csv(os.path.join(AQUI, "faixa_parametros.csv"), index=False, float_format="%.6g")
    a, *_ = sensibilidade_torque(p, TAU_NOM)
    print("A1 corrigido (rad/s) por ensaio, PWM 50-100:", a.round(4).to_dict("records"))
    return t


def discretos(K):
    linhas = []
    for T in (0.001, 0.002, 0.005, 0.010, 0.050):
        for tau in (TAU_MIN, TAU_NOM, TAU_MAX):
            a, Phi, Gam = zoh(tau, K, T)
            linhas.append(dict(T_ms=T * 1000, tau_ms=tau * 1000, a=a, b=K * (1 - a),
                               Phi12=Phi[0, 1], Gam1=Gam[0, 0], Gam2=Gam[1, 0],
                               amostras_por_tau=tau / T))
    d = pd.DataFrame(linhas)
    print(d.round(6).to_string(index=False))
    d.to_csv(os.path.join(AQUI, "modelos_discretos.csv"), index=False, float_format="%.6g")
    return d


if __name__ == "__main__":
    os.makedirs(FIG, exist_ok=True)
    p, K, KV, w0, tau_f, ic_f, tau_a, tau_a2, tf, cf, ta, ca = main()
    t = modelo(p, K, KV)
    d = discretos(K)
    figuras(p, K, w0, tf, cf, ta, ca, t)
