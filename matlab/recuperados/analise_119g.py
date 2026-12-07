# Código recuperado de MOTOR-CC-DOCUMENTO-COMPLETO.pdf. Consulte README.md.
"""Ensaio de 03/12/2026: parafuso de 119,31 g + acelerômetro MPU-6050.

Usa as mesmas funções de ../Analise - Coleta de dados/analise.py (C0-C6) para
que os números novos e antigos sejam comparáveis. Não altera os dados brutos.
Uso: python analise_119g.py
"""
import os, json
import numpy as np
import pandas as pd

import analise as A

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
AQUI = os.environ.get("MOTOR_SAIDA") or os.path.join(RAIZ, "matlab", "saida")
NOVO = os.path.join(RAIZ, "data", "raw", "telemetria")
EVENTOS = os.path.join(RAIZ, "data", "raw", "metadados")
REFERENCIA = os.path.join(RAIZ, "data", "processed", "analise-2026-12-03")
BASE = "varredura_tempo_20261203_140045_650419"
M_G = 119.31
G = 9.81
DESCARTE_MS = 400          # mesmo tempo descartado no antigo (2 amostras de 200 ms)
JAN = 0.05                 # janela de 50 ms da medida de velocidade
RPM2RAD = 2 * np.pi / 60
ADC0 = 513.0
CAL_A, CAL_B = 0.0401, 0.045   # I [A] = 0,0401*dADC + 0,045 (calibração com multímetro)
# parâmetros identificados (R identificado / R = 1,2 ohm), eixo de saída
PAR = {"R_ident": dict(R=0.87, k=0.1147, b=0.0102),
       "R_1p2":   dict(R=1.2,  k=0.0816, b=0.0073)}


def b_eff(p):
    return p["b"] + p["k"] ** 2 / p["R"]


def carregar_novo():
    m = pd.read_csv(os.path.join(NOVO, BASE + ".csv"))
    ev = [json.loads(l) for l in open(os.path.join(EVENTOS, BASE + ".eventos.jsonl"), encoding="utf-8")]
    t_stop = [e for e in ev if e["tipo"] == "parada_varredura"][0]["tempo_arduino_ms"]
    m = m[m.tempo_arduino_ms < t_stop].copy()
    m["rpm_abs"] = m.velocidade_rpm.abs()
    m["encoder_contagem"] = m.encoder_contagens
    m["encoder_delta"] = m.encoder_delta_contagens
    # patamares: blocos consecutivos de PWM constante > 0
    m["bloco"] = (m.pwm_aplicado != m.pwm_aplicado.shift()).cumsum()
    linhas, amostras = [], {}
    for _, s in m[m.pwm_aplicado > 0].groupby("bloco"):
        pwm = int(s.pwm_aplicado.iloc[0])
        v = s[s.tempo_arduino_ms - s.tempo_arduino_ms.iloc[0] >= DESCARTE_MS]
        a1, fase = A.sincrono(v)
        piso = np.median([A.sincrono(v, embaralhar=True)[0] for _ in range(A.N_EMBARALHA)])
        linhas.append(dict(pwm=pwm, n=len(v), rpm_media=v.rpm_abs.mean(),
                           rpm_std=v.rpm_abs.std(ddof=1), a1_sincrono=a1,
                           fase_graus=np.degrees(fase), a1_piso_ruido=piso,
                           dadc_media=(v.corrente_adc - ADC0).mean(),
                           dadc_std=v.corrente_adc.std(ddof=1),
                           t0=v.tempo_arduino_ms.iloc[0], t1=v.tempo_arduino_ms.iloc[-1]))
        amostras[pwm] = v
    return m, pd.DataFrame(linhas), amostras


def conferir_antigo():
    ref = pd.read_csv(os.path.join(REFERENCIA, "metricas_por_patamar.csv"))
    ens = A.carregar()
    tab = []
    for nome, info in ens.items():
        p = A.patamares(info)
        p.insert(0, "condicao", nome)
        p["m_g"], p["r_mm"] = info["m_g"], info["r_mm"]
        tab.append(p)
    tab = pd.concat(tab, ignore_index=True)
    d_a1 = (tab.a1_sincrono - ref.a1_sincrono).abs().max()
    d_f = (tab.fase_graus - ref.fase_graus).abs().max()
    d_r = (tab.rpm_media - ref.rpm_media).abs().max()
    print(f"[conferência C0-C6] max|dA1|={d_a1:.4f} rpm  max|dfase|={d_f:.4f} graus  max|drpm|={d_r:.4f}")
    return tab


# ---------------------------------------------------------------- tau
def _wrap(x):
    return (x + 180) % 360 - 180


def ajuste_fase(grupos, taus=np.arange(0, 0.0601, 0.0001)):
    """grupos: lista de (w_rad_s, fase_graus). Modelo: fase = c_ensaio - atan(w*tau).

    c_ensaio é um deslocamento por ensaio (posição angular do parafuso).
    Retorna tau ótimo, custo(tau) e os atrasos relativos para gráfico.
    """
    custo = []
    for tau in taus:
        s = 0.0
        for w, f in grupos:
            r = f + np.degrees(np.arctan(w * tau))
            c = np.degrees(np.angle(np.mean(np.exp(1j * np.radians(r)))))
            s += np.sum(_wrap(r - c) ** 2)
        custo.append(s)
    custo = np.array(custo)
    k = int(np.argmin(custo))
    tau = taus[k]
    n = sum(len(w) for w, _ in grupos)
    sig2 = custo[k] / (n - len(grupos) - 1)
    # intervalo aproximado: custo <= custo_min*(1 + 4/(n-p)) (~2 sigma, 1 parâmetro)
    ok = taus[custo <= custo[k] * (1 + 4 / (n - len(grupos) - 1))]
    atrasos = []
    for w, f in grupos:
        r = f + np.degrees(np.arctan(w * tau))
        c = np.degrees(np.angle(np.mean(np.exp(1j * np.radians(r)))))
        atrasos.append((w, _wrap(c - f)))
    return dict(tau=tau, tau_min=ok.min(), tau_max=ok.max(), rms_graus=np.sqrt(sig2),
                taus=taus, custo=custo, atrasos=atrasos)


def sinc_jan(w):
    x = w * JAN / 2
    return np.where(x == 0, 1.0, np.sin(x) / np.where(x == 0, 1, x))


def ajuste_amplitude(w, a1, taus=np.arange(0, 0.0601, 0.0001)):
    """A1 = A0 * sinc(janela) / sqrt(1+(w tau)^2), A0 livre."""
    best = None
    for tau in taus:
        h = sinc_jan(w) / np.sqrt(1 + (w * tau) ** 2)
        a0 = (h @ a1) / (h @ h)
        e = np.sum((a1 - a0 * h) ** 2)
        if best is None or e < best[0]:
            best = (e, tau, a0)
    return dict(tau=best[1], A0=best[2], rms=np.sqrt(best[0] / len(w)))


# ---------------------------------------------------------------- MPU-6050
EIXOS = ["ax_g", "ay_g", "az_g", "gx_graus_s", "gy_graus_s", "gz_graus_s"]


def analisar_mpu(m, pat):
    v = pd.read_csv(os.path.join(NOVO, BASE + "_vibracao.csv"))
    v = v[v.mpu_ok == 1].copy()
    # ângulo do eixo em cada amostra: interpola a contagem do encoder no relógio do Arduino
    cont = np.interp(v.tempo_arduino_ms, m.tempo_arduino_ms, m.encoder_contagens)
    v["theta"] = 2 * np.pi * np.mod(cont, A.CPR_FISICO) / A.CPR_FISICO
    todas = pd.read_csv(os.path.join(NOVO, BASE + "_vibracao.csv"), usecols=["tempo_arduino_ms", "mpu_ok"])
    linhas = []
    for _, p in pat.iterrows():
        sel = (v.tempo_arduino_ms >= p.t0) & (v.tempo_arduino_ms <= p.t1)
        s = v[sel]
        tot = ((todas.tempo_arduino_ms >= p.t0) & (todas.tempo_arduino_ms <= p.t1)).sum()
        d = dict(pwm=p.pwm, w=p.rpm_media * RPM2RAD, n_validas=len(s),
                 frac_valida=len(s) / max(tot, 1))
        hist = np.histogram(s.theta, bins=12, range=(0, 2 * np.pi))[0] if len(s) else np.zeros(12)
        d["setores_cobertos"] = int((hist >= 3).sum())
        for e in EIXOS:
            d[e + "_rms"] = s[e].std(ddof=1) if len(s) > 2 else np.nan
            if d["setores_cobertos"] >= 9:
                X = np.c_[np.ones(len(s)), np.sin(s.theta), np.cos(s.theta)]
                c, *_ = np.linalg.lstsq(X, s[e].values, rcond=None)
                d[e + "_a1"] = np.hypot(c[1], c[2])
                d[e + "_fase"] = np.degrees(np.arctan2(c[2], c[1]))
            else:
                d[e + "_a1"] = np.nan
                d[e + "_fase"] = np.nan
        linhas.append(d)
    return pd.DataFrame(linhas), v


# ---------------------------------------------------------------- saída
R_MM = 50.0   # furo mais externo (informado pelo Wesley em 03/12/2026)
OUT = os.path.join(AQUI, "dados_tex")


def dat(nome, df, fmt="%.4f"):
    os.makedirs(OUT, exist_ok=True)
    df.to_csv(os.path.join(OUT, nome), sep=" ", index=False, float_format=fmt, na_rep="nan")


def main():
    pd.set_option("display.width", 250)
    old = conferir_antigo()
    ref = pd.read_csv(os.path.join(REFERENCIA, "resumo_por_ensaio.csv"))
    m, p, amostras = carregar_novo()
    p["w"] = p.rpm_media * RPM2RAD
    p["I_A"] = CAL_A * p.dadc_media + CAL_B
    p.to_csv(os.path.join(AQUI, "metricas_119g.csv"), index=False, float_format="%.4f")
    res = {}
    T_novo = M_G / 1000 * G * R_MM / 1000          # N.m
    res["torque_mNm"] = T_novo * 1000

    # 1. mapa estático e corrente
    nomes = list(old.condicao.unique())
    mapa = p[["pwm", "rpm_media", "rpm_std"]].rename(columns={"rpm_media": "novo", "rpm_std": "novo_sd"})
    for c, tag in ((nomes[0], "C0"), (nomes[6], "C6")):
        q = old[old.condicao == c].set_index("pwm")
        mapa[tag] = mapa.pwm.map(q.rpm_media)
        mapa["I" + tag] = mapa.pwm.map(CAL_A * q.dadc_media + CAL_B)
    mapa["Inovo"] = p.I_A.values
    old_rpm = old.pivot(index="pwm", columns="condicao", values="rpm_media")
    mapa["old_min"] = mapa.pwm.map(old_rpm.min(axis=1))
    mapa["old_max"] = mapa.pwm.map(old_rpm.max(axis=1))
    old_I = CAL_A * old.pivot(index="pwm", columns="condicao", values="dadc_media") + CAL_B
    mapa["Iold_min"] = mapa.pwm.map(old_I.min(axis=1))
    mapa["Iold_max"] = mapa.pwm.map(old_I.max(axis=1))
    dat("mapa.dat", mapa)
    s = p.pwm <= 240
    lin = np.polyfit(p.pwm[s], p.rpm_media[s], 1)
    res["ganho_lin"], res["interc_lin"] = lin
    res["ganho_lin_old"] = [ref.ganho_linear.min(), ref.ganho_linear.max()]
    res["K_rad_pwm"] = lin[0] * RPM2RAD
    res["salto_180_200"] = float(p.set_index("pwm").rpm_media[190] - p.set_index("pwm").rpm_media[180])
    dI = (mapa.Inovo - (mapa.Iold_max)).loc[s.values]
    res["dI_medio_vs_maxold"] = float(dI.mean())
    res["dI_medio_vs_C0"] = float((mapa.Inovo - mapa.IC0).loc[s.values].mean())

    # 2. ondulação síncrona
    a1 = p[["pwm", "w", "a1_sincrono", "a1_piso_ruido", "fase_graus"]].copy()
    a1["C6"] = a1.pwm.map(old[old.condicao == nomes[6]].set_index("pwm").a1_sincrono)
    a1["C3"] = a1.pwm.map(old[old.condicao == nomes[3]].set_index("pwm").a1_sincrono)
    # C6 em PWM 200: ponto isolado (16,5 rpm contra ~4 nos vizinhos); retirado do gráfico a pedido do Wesley
    a1.loc[a1.pwm == 200, "C6"] = np.nan
    dat("a1.dat", a1)
    b = p[p.pwm <= 100]
    a1_novo = float(np.sqrt(max(b.a1_sincrono.median() ** 2 - b.a1_piso_ruido.median() ** 2, 0)))
    res["a1_novo_50a100"] = float(b.a1_sincrono.median())
    res["a1_novo_50a100_corr"] = a1_novo
    tq = ref[["condicao", "torque_desb_mNm", "a1_50a100", "a1_piso_ruido_50a100"]].copy()
    tq["a1_corr"] = np.sqrt(np.maximum(tq.a1_50a100 ** 2 - tq.a1_piso_ruido_50a100 ** 2, 0))
    tq["rot"] = tq.condicao.str.split().str[0]
    c = tq.torque_desb_mNm > 0
    k_old = float((tq.torque_desb_mNm[c] @ tq.a1_corr[c]) / (tq.torque_desb_mNm[c] @ tq.torque_desb_mNm[c]))
    res["k_old_rpm_mNm"] = k_old
    res["k_novo_rpm_mNm"] = a1_novo / res["torque_mNm"]
    for nome_p, pp in PAR.items():
        res["a1_prev_" + nome_p] = T_novo / b_eff(pp) / RPM2RAD
    res["a1_prev_ganho_old"] = k_old * res["torque_mNm"]
    dat("torque.dat", pd.concat([tq[["rot", "torque_desb_mNm", "a1_corr"]],
        pd.DataFrame([dict(rot="N", torque_desb_mNm=res["torque_mNm"], a1_corr=a1_novo)])]), fmt="%.3f")

    # 3. tau pela fase e pela amplitude
    g_old = []
    for cnd in nomes[2:]:
        q = old[(old.condicao == cnd) & (old.pwm <= 240)]
        g_old.append((q.rpm_media.values * RPM2RAD, -q.fase_graus.values))  # encoder antigo conta para trás
    fo = ajuste_fase(g_old)
    fn = ajuste_fase([(p.w[s].values, p.fase_graus[s].values)])
    s180 = p.pwm <= 180
    fn180 = ajuste_fase([(p.w[s180].values, p.fase_graus[s180].values)])
    for k, f in (("fase_old", fo), ("fase_novo", fn), ("fase_novo180", fn180)):
        res[k] = dict(tau_ms=1000 * f["tau"], min_ms=1000 * f["tau_min"], max_ms=1000 * f["tau_max"],
                      rms_graus=float(f["rms_graus"]))
    am = ajuste_amplitude(p.w[s].values, p.a1_sincrono[s].values)
    res["amp_novo"] = dict(tau_ms=1000 * am["tau"], A0=am["A0"], rms=am["rms"])
    fa_n = pd.DataFrame({"w": fn["atrasos"][0][0], "atraso": fn["atrasos"][0][1]})
    dat("fase_novo.dat", fa_n)
    fa_o = pd.DataFrame({"w": np.concatenate([a for a, _ in fo["atrasos"]]),
                         "atraso": np.concatenate([d for _, d in fo["atrasos"]])})
    dat("fase_antigo.dat", fa_o)
    cus = pd.DataFrame({"tau_ms": 1000 * fn["taus"], "novo": fn["custo"] / fn["custo"].min(),
                        "antigo": fo["custo"] / fo["custo"].min()})
    dat("custo_tau.dat", cus.iloc[::5])

    # 4. forma de onda: velocidade x ângulo (PWM 100), novo e C6
    def onda(v, sinal):
        th = np.mod(sinal * (v.encoder_contagem - v.encoder_delta / 2), A.CPR_FISICO) / A.CPR_FISICO * 360
        return pd.DataFrame({"th": th, "dw": v.rpm_abs - v.rpm_abs.mean()}).sort_values("th")
    on = onda(amostras[100], 1)
    dat("onda_novo.dat", on)
    e6 = A.carregar()[nomes[6]]["df"]
    e6 = e6[(e6.etapa == "exploratoria") & (e6.pwm_aplicado == 100)].iloc[A.DESCARTE:]
    dat("onda_C6.dat", onda(e6, -1))

    # 5. MPU
    mp, v = analisar_mpu(m, p)
    mp["w2"] = mp.w ** 2
    mp.to_csv(os.path.join(AQUI, "mpu_119g.csv"), index=False, float_format="%.5f")
    dat("mpu.dat", mp[["pwm", "w", "w2", "frac_valida", "setores_cobertos", "n_validas",
                       "ax_g_a1", "ay_g_a1", "az_g_a1", "ax_g_rms", "ay_g_rms", "az_g_rms",
                       "gx_graus_s_a1", "gy_graus_s_a1", "gz_graus_s_a1"]], fmt="%.5f")
    q = mp.dropna(subset=["ax_g_a1"])
    for e in ("ax_g", "ay_g", "az_g"):
        y = q[e + "_a1"].values
        k = (q.w2 @ y) / (q.w2 @ q.w2)
        r2 = 1 - ((y - k * q.w2) ** 2).sum() / ((y - y.mean()) ** 2).sum()
        res["mpu_k_" + e] = dict(k=float(k), r2=float(r2))
    res["mpu_frac_total"] = float(len(v) / len(pd.read_csv(os.path.join(NOVO, BASE + "_vibracao.csv"), usecols=["mpu_ok"])))
    res["mpu_frac_pwm50"] = float(mp.frac_valida.iloc[0])
    res["mpu_frac_alta"] = [float(mp.frac_valida[mp.pwm >= 150].min()), float(mp.frac_valida[mp.pwm >= 150]. max())]
    res["F_desb_N_w40"] = M_G / 1000 * R_MM / 1000 * 40 ** 2
    # onda do acelerômetro em PWM 240
    s240 = v[(v.tempo_arduino_ms >= p.t0[p.pwm == 240].iloc[0]) & (v.tempo_arduino_ms <= p.t1[p.pwm == 240]. iloc[0])]
    dat("onda_ax240.dat", pd.DataFrame({"th": np.degrees(s240.theta), "ax": s240.ax_g - s240.ax_g.mean()}). sort_values("th"))

    json.dump(res, open(os.path.join(AQUI, "resumo_119g.json"), "w", encoding="utf-8"), indent=1, default= float)
    print(json.dumps(res, indent=1, default=float))


if __name__ == "__main__":
    os.makedirs(AQUI, exist_ok=True)
    main()
