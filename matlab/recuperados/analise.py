# Código recuperado de MOTOR-CC-DOCUMENTO-COMPLETO.pdf. Consulte README.md.
"""Análise dos ensaios de 30/11/2026: motor CC em malha aberta, degraus de PWM.

Lê os CSVs brutos sem alterá-los e gera métricas e figuras nesta pasta.
Uso: python analise.py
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
DESCARTE = 2          # amostras descartadas no início de cada patamar
G = 9.81
CPR_LOGGER = 1432     # constante usada pelo logger (verificada em rpm e ângulo)
CPR_FISICO = 1440     # contagens/volta do eixo para o ajuste síncrono (varredura 1420-1450 em C6: máximo raso em 1440-1442)
PWM_MAX_AJUSTE = 240  # limite do ajuste estático
PWM_SEM_ALIAS = 100   # faixa de baixa velocidade (até ~150 rpm): atenuação dinâmica e da janela de 50 ms pequenas
N_EMBARALHA = 100     # permutações para o piso de ruído de A1
RNG = np.random.default_rng(0)

ARQS = {
    "C0 sem carga":        "Sem_Peso.csv",
    "C1 16 g ∙ 25 mm":     "02_parafuso_raio_25mm_200ms_2026-11-30.csv",
    "C2 16 g ∙ 35 mm":     "03_parafuso_raio_35mm_200ms_2026-11-30.csv",
    "C3 16 g ∙ 50 mm":     "04_parafuso_raio_50mm_200ms_2026-11-30.csv",
    "C4 30,52 g ∙ 25 mm":  "05_parafuso_30p52g_raio_25mm_200ms_2026-11-30.csv",
    "C5 30,52 g ∙ 35 mm":  "06_parafuso_30p52g_raio_35mm_200ms_2026-11-30.csv",
    "C6 30,52 g ∙ 50 mm":  "07_parafuso_30p52g_raio_50mm_200ms_2026-11-30.csv",
}


def carregar():
    ensaios = {}
    for nome, arq in ARQS.items():
        df = pd.read_csv(os.path.join(DADOS, arq))
        df["rpm_abs"] = df["rpm_medido"].abs()
        m = float(df["massa_adicionada_g"].iloc[0])
        r = 0.0 if pd.isna(df["raio_mm"].iloc[0]) else float(df["raio_mm"].iloc[0])
        inicio = pd.to_datetime(df["recebido_utc"].iloc[0])
        offset = df.loc[df.etapa == "repouso", "corrente_adc"].mean()
        ensaios[nome] = dict(df=df, m_g=m, r_mm=r, mr=m * r, inicio=inicio,
                             adc0=offset, arq=arq)
    return ensaios


def patamares(info):
    df = info["df"]
    e = df[df.etapa == "exploratoria"].copy()
    e["idx_pat"] = e.groupby("pwm_aplicado").cumcount()
    linhas = []
    for pwm, s in e.groupby("pwm_aplicado"):
        v = s[s.idx_pat >= DESCARTE]
        a1, fase = sincrono(v)
        linhas.append(dict(
            pwm=pwm, n=len(v),
            rpm_media=v.rpm_abs.mean(), rpm_std=v.rpm_abs.std(ddof=1),
            rpm_primeira=s.rpm_abs.iloc[0],
            a1_sincrono=a1, fase_graus=np.degrees(fase),
            a1_piso_ruido=np.median([sincrono(v, embaralhar=True)[0]
                                     for _ in range(N_EMBARALHA)]),
            dadc_media=(v.corrente_adc - info["adc0"]).mean(),
            dadc_std=v.corrente_adc.std(ddof=1)))
    return pd.DataFrame(linhas)


def sincrono(s, embaralhar=False):
    """Componente de 1 vez por volta: ajusta |rpm| = c0 + a∙senθ() + b∙cosθ().

    θ é o ângulo do eixo no centro da janela de 50 ms de cada registro. Uma
    perturbação ligada à posição angular (peso do parafuso) aparece aqui com
    fase estável; ruído e deriva lenta não. Com `embaralhar`, as velocidades
    são permutadas para estimar o piso de A1 produzido só pelo ruído.
    """
    th = 2 * np.pi * np.mod(s.encoder_contagem - s.encoder_delta / 2, CPR_FISICO) / CPR_FISICO
    y = s.rpm_abs.values
    if embaralhar:
        y = RNG.permutation(y)
    X = np.c_[np.ones(len(y)), np.sin(th), np.cos(th)]
    c, *_ = np.linalg.lstsq(X, y, rcond=None)
    return np.hypot(c[1], c[2]), np.arctan2(c[2], c[1])


def coastdown(info):
    df = info["df"]
    e = df[df.etapa == "exploratoria"]
    d = df[df.etapa == "desaceleracao"]
    w0 = e.rpm_abs.iloc[-(1 + DESCARTE):].mean()
    w1 = d.rpm_abs.iloc[0]
    # Instante do comando de parada, registrado no campo de eventos.
    ev = df.evento.dropna()
    ev = ev[ev.str.contains("stop_enviado@")].iloc[-1]
    t_stop = pd.to_datetime(ev.split("stop_enviado@")[1].split(" |")[0])
    dt = (pd.to_datetime(d.recebido_utc.iloc[0]) - t_stop).total_seconds()
    # w1 é média dos últimos 50 ms; com decaimento exponencial a média supera o
    # valor final, logo dt/ln(w0/w1) é limite superior de tau. Se w1 = 0, usa-se
    # a resolução de 1 contagem (0,838 rpm) como teto da velocidade residual.
    w1_eff = max(w1, 60 / (CPR_LOGGER * 0.05))
    tau_max = dt / np.log(w0 / w1_eff) if dt > 0 and w0 > w1_eff else np.nan
    return dict(rpm_antes=w0, rpm_1a_amostra=w1, rpm_2a_amostra=d.rpm_abs.iloc[1],
                dt_stop_1a_amostra_ms=dt * 1000, tau_max_ms=tau_max * 1000)


def main():
    ens = carregar()
    tab = []
    for nome, info in ens.items():
        p = patamares(info)
        p.insert(0, "condicao", nome)
        p["m_g"], p["r_mm"], p["mr_gmm"] = info["m_g"], info["r_mm"], info["mr"]
        p["torque_desb_mNm"] = info["m_g"] / 1000 * G * info["r_mm"] / 1000 * 1000
        tab.append(p)
    tab = pd.concat(tab, ignore_index=True)
    tab.to_csv(os.path.join(AQUI, "metricas_por_patamar.csv"), index=False,
               float_format="%.3f")

    # Resumo por ensaio. O ajuste estático usa só PWM 50-240: em 250 e 255
    # alguns ensaios mudam de regime (salto de velocidade com queda de corrente).
    std0 = tab[(tab.condicao == list(ens)[0]) & (tab.pwm <= PWM_SEM_ALIAS)].rpm_std.median()
    res = []
    for nome, info in ens.items():
        p = tab[tab.condicao == nome]
        q = p[p.pwm <= PWM_MAX_AJUSTE]
        lin = np.polyfit(q.pwm, q.rpm_media, 1)
        resid_lin = q.rpm_media - np.polyval(lin, q.pwm)
        r2 = 1 - (resid_lin ** 2).sum() / ((q.rpm_media - q.rpm_media.mean()) ** 2).sum()
        c = np.polyfit(q.pwm, q.rpm_media, 2)
        resid = q.rpm_media - np.polyval(c, q.pwm)
        ganho150 = 2 * c[0] * 150 + c[1]
        b = p[p.pwm <= PWM_SEM_ALIAS]
        std_b = b.rpm_std.median()  # mediana: robusta a eventos isolados (ex.: C5, PWM 70)
        amp = np.sqrt(max(2 * (std_b ** 2 - std0 ** 2), 0.0))
        # Coerência de fase entre patamares: 1 = mesma fase em todos, 0 = fase aleatória.
        coer = np.abs(np.mean(np.exp(1j * np.radians(b.fase_graus))))
        cd = coastdown(info)
        df = info["df"]
        e = df[df.etapa == "exploratoria"]
        res.append(dict(
            condicao=nome, arquivo=info["arq"],
            inicio_local=(info["inicio"] - pd.Timedelta(hours=3)).strftime("%H:%M"),
            m_g=info["m_g"], r_mm=info["r_mm"], mr_gmm=info["mr"],
            torque_desb_mNm=info["m_g"] * G * info["r_mm"] / 1000,
            adc_repouso=info["adc0"],
            rpm_pwm50=p.loc[p.pwm == 50, "rpm_media"].iloc[0],
            rpm_pwm150=p.loc[p.pwm == 150, "rpm_media"].iloc[0],
            rpm_pwm255=p.loc[p.pwm == 255, "rpm_media"].iloc[0],
            rpm_pwm240=p.loc[p.pwm == 240, "rpm_media"].iloc[0],
            salto_240_255=p.loc[p.pwm == 255, "rpm_media"].iloc[0]
            - p.loc[p.pwm == 240, "rpm_media"].iloc[0],
            ganho_linear=lin[0], intercepto_linear=lin[1], r2_linear=r2,
            resid_rms_linear=np.sqrt((resid_lin ** 2).mean()),
            ganho_local_150=ganho150,
            resid_rms_quad=np.sqrt((resid ** 2).mean()),
            std_50a100=std_b,
            amp_ondulacao_excesso=amp,
            a1_50a100=b.a1_sincrono.median(),
            a1_piso_ruido_50a100=b.a1_piso_ruido.median(),
            coerencia_fase_50a100=coer,
            a1_110a240=p.loc[(p.pwm > PWM_SEM_ALIAS) & (p.pwm <= PWM_MAX_AJUSTE), "a1_sincrono"].median(),
            std_110a240=p.loc[(p.pwm > PWM_SEM_ALIAS) & (p.pwm <= PWM_MAX_AJUSTE), "rpm_std"].mean(),
            dadc_pwm150=p.loc[p.pwm == 150, "dadc_media"].iloc[0],
            dadc_pwm240=p.loc[p.pwm == 240, "dadc_media"].iloc[0],
            dadc_pwm255=p.loc[p.pwm == 255, "dadc_media"].iloc[0],
            dif_primeira_vs_media=(p.rpm_primeira - p.rpm_media).abs().mean(),
            voltas_totais=abs(e.encoder_contagem.iloc[-1] - e.encoder_contagem.iloc[0]) / CPR_LOGGER,
            **cd))
    res = pd.DataFrame(res)
    res.to_csv(os.path.join(AQUI, "resumo_por_ensaio.csv"), index=False,
               float_format="%.3f")
    figuras(ens, tab, res)
    pd.set_option("display.width", 250)
    print(res.drop(columns=["arquivo"]).round(2).to_string(index=False))
    return ens, tab, res


CORES = ["#1b1b1b", "#4c9be8", "#1f5fa8", "#0b2f5c", "#f0a35e", "#d0631a", "#7a2e05"]


def salvar(fig, nome):
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, nome), dpi=160)
    plt.close(fig)


def figuras(ens, tab, res):
    nomes = list(ens)

    # 1. Série temporal completa de dois ensaios
    fig, ax = plt.subplots(2, 1, figsize=(9, 5.4), sharex=True)
    for nome, cor in ((nomes[0], CORES[0]), (nomes[6], CORES[6])):
        df = ens[nome]["df"]
        t = df.tempo_relativo_ms / 1000
        ax[0].plot(t, df.rpm_abs, lw=0.8, color=cor, label=nome)
        ax[1].plot(t, df.pwm_aplicado, lw=1.0, color=cor)
    ax[0].set_ylabel("|velocidade| (rpm)")
    ax[1].set_ylabel("PWM aplicado (0-255)")
    ax[1].set_xlabel("tempo (s)")
    ax[0].legend(frameon=False)
    for a in ax:
        a.grid(alpha=0.3)
    salvar(fig, "01_serie_temporal.png")

    # 2. Mapa estático
    fig, ax = plt.subplots(figsize=(7.5, 4.8))
    for nome, cor in zip(nomes, CORES):
        p = tab[tab.condicao == nome]
        ax.errorbar(p.pwm, p.rpm_media, yerr=p.rpm_std, fmt="o-", ms=3,
                    lw=1, capsize=2, color=cor, label=nome)
    ax.set_xlabel("PWM aplicado (0-255)")
    ax.set_ylabel("|velocidade| em regime (rpm)")
    ax.grid(alpha=0.3)
    ax.legend(frameon=False, fontsize=8)
    salvar(fig, "02_mapa_estatico.png")

    # 3. Componente síncrona de 1 vez por volta, por patamar
    fig, ax = plt.subplots(figsize=(7.5, 4.6))
    for nome, cor in zip(nomes, CORES):
        p = tab[(tab.condicao == nome) & (tab.pwm <= PWM_MAX_AJUSTE)]
        ax.plot(p.pwm, p.a1_sincrono, "o-", ms=3, lw=1, color=cor, label=nome)
    piso = tab[tab.pwm <= PWM_MAX_AJUSTE].groupby("pwm").a1_piso_ruido.median()
    ax.fill_between(piso.index, 0, piso.values, color="grey", alpha=0.18,
                    label="piso de ruído (amostras embaralhadas)")
    ax.axvline(PWM_SEM_ALIAS, color="grey", ls=":", lw=1)
    ax.set_ylim(0, 6)
    ax.set_xlabel("PWM aplicado (0-255)")
    ax.set_ylabel("amplitude síncrona A1 (rpm)")
    ax.grid(alpha=0.3)
    ax.legend(frameon=False, fontsize=7, ncol=2)
    salvar(fig, "03_sincrono_por_pwm.png")

    # 4. Amplitude síncrona versus torque de desbalanceamento (PWM 50-100)
    fig, ax = plt.subplots(figsize=(7, 4.6))
    x = res.torque_desb_mNm.values
    y = res.a1_50a100.values
    c = res.torque_desb_mNm > 0
    k0 = (x[c] @ y[c]) / (x[c] @ x[c])
    lin = np.polyfit(x[c], y[c], 1)
    r2 = 1 - ((y[c] - np.polyval(lin, x[c])) ** 2).sum() / ((y[c] - y[c].mean()) ** 2).sum()
    xx = np.linspace(0, x.max() * 1.05, 50)
    ax.plot(xx, np.polyval(lin, xx), "-", color="grey", lw=1,
            label=f"ajuste C1-C6: {lin[0]:.3f} rpm/(mN∙m) + {lin[1]:.2f}, R² = {r2:.2f}")
    ax.plot(xx, k0 * xx, "--", color="grey", lw=1,
            label=f"ajuste C1-C6 pela origem: {k0:.3f} rpm/(mN∙m)")
    ax.fill_between(xx, 0, res.a1_piso_ruido_50a100.max(), color="grey", alpha=0.15,
                    label="piso de ruído")
    for nome, cor, xi, yi in zip(res.condicao, CORES, x, y):
        ax.plot(xi, yi, "o", ms=7, color=cor)
        ax.annotate(nome.split()[0], (xi, yi), textcoords="offset points",
                    xytext=(6, -10), fontsize=8)
    ax.set_xlabel("torque de desbalanceamento m∙g∙r (mN∙m)")
    ax.set_ylabel("amplitude síncrona A1, PWM 50-100 (rpm)")
    ax.grid(alpha=0.3)
    ax.legend(frameon=False, fontsize=8, loc="upper left")
    salvar(fig, "04_ondulacao_vs_torque.png")

    # 5. Corrente (contagens do ADC acima do repouso)
    fig, ax = plt.subplots(figsize=(7.5, 4.6))
    for nome, cor in zip(nomes, CORES):
        p = tab[tab.condicao == nome]
        ax.plot(p.pwm, p.dadc_media, "o-", ms=3, lw=1, color=cor, label=nome)
    ax.set_xlabel("PWM aplicado (0-255)")
    ax.set_ylabel("ΔADC de corrente (contagens)")
    ax.grid(alpha=0.3)
    ax.legend(frameon=False, fontsize=8)
    salvar(fig, "05_corrente_adc.png")

    # 6. Deriva entre ensaios: velocidade x horário
    fig, ax = plt.subplots(figsize=(7.5, 4.4))
    hora = [(ens[n]["inicio"] - pd.Timedelta(hours=3)) for n in nomes]
    for col, mk in (("rpm_pwm50", "o"), ("rpm_pwm150", "s"), ("rpm_pwm240", "^")):
        ax.plot(hora, res[col], mk + "--", lw=0.8, label=col.replace("rpm_pwm", "PWM "))
    for h, n, y in zip(hora, nomes, res.rpm_pwm240):
        ax.annotate(n.split()[0], (h, y), textcoords="offset points",
                    xytext=(0, 6), ha="center", fontsize=8)
    ax.set_xlabel("horário de início do ensaio (30/11/2026)")
    ax.set_ylabel("|velocidade| em regime (rpm)")
    ax.grid(alpha=0.3)
    ax.legend(frameon=False)
    fig.autofmt_xdate()
    salvar(fig, "06_deriva_entre_ensaios.png")

    # 7. Parada (coast-down)
    fig, ax = plt.subplots(figsize=(7, 4.2))
    for nome, cor in zip(nomes, CORES):
        df = ens[nome]["df"]
        i = df.index[df.etapa == "desaceleracao"][0]
        s = df.loc[i - 4:i + 3]
        ax.plot((s.tempo_relativo_ms - df.tempo_relativo_ms[i]) / 1000, s.rpm_abs,
                "o-", ms=3, lw=1, color=cor, label=nome)
    ax.axvline(-0.2, color="grey", ls=":", lw=0.8)
    ax.set_xlabel("tempo em relação ao 1º registro de desaceleração (s)")
    ax.set_ylabel("|velocidade| (rpm)")
    ax.grid(alpha=0.3)
    ax.legend(frameon=False, fontsize=8)
    salvar(fig, "07_parada.png")


if __name__ == "__main__":
    os.makedirs(FIG, exist_ok=True)
    main()
