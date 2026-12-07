"""Conferencia independente das previsoes MATLAB por recorrencia Python pura."""
from pathlib import Path
import csv
import json
import math

out = Path(__file__).resolve().parent
root = out.parents[2]
r = json.loads((out / "resultados.json").read_text())
m = r["modelo"]
raw = root / "dados/identificacao/campanha_20261114_auditoria/brutos"
conferencias = []
for nome, esperado in zip(r["arquivos_avaliacao"], r["avaliacao_E09"]["tabela"]):
    with (raw / nome).open(newline="") as f:
        rows = list(csv.DictReader(f))
    first = next(k for k, row in enumerate(rows) if float(row["pwm_aplicado"]) > 0)
    last = next(k for k in range(first, len(rows)) if float(rows[k]["pwm_aplicado"]) == 0)
    start = float(rows[first]["tempo_s"]) + 1
    rows = [row for row in rows[first:last] if float(row["tempo_s"]) >= start]
    u = [float(row["pwm_aplicado"]) for row in rows]
    y = [float(row["velocidade_rpm"]) for row in rows]
    target = []
    branch = 1
    for k, pwm in enumerate(u):
        if k and pwm != u[k - 1]:
            branch = 1 if pwm > u[k - 1] else -1
        q = (pwm - 80) / 16
        target.append(m["rpm80"] + m["ganho_por_16pwm"] * q + m["curvatura_rpm"] * q*q + m["histerese_rpm"] * branch)
    delay = m["atraso_amostras"]
    if delay:
        target = [target[0]] * delay + target[:-delay]
    def prever(tau):
        state = sum(y[:30]) / 30
        a = math.exp(-.01 / tau)
        pred = []
        for value in target:
            pred.append(value + (state - value) * (tau / .01) * (1-a))
            state = a * state + (1-a) * value
        return pred
    pred = prever(m["tau1_s"])
    if m["tau2_s"] > 0:
        fast = prever(m["tau2_s"])
        pred = [(m["tau1_s"] * a - m["tau2_s"] * b) / (m["tau1_s"] - m["tau2_s"]) for a,b in zip(pred,fast)]
    error = [a-b for a,b in zip(y,pred)]
    rmse = math.sqrt(sum(e*e for e in error) / len(error))
    avg = sum(y) / len(y)
    fit = 100 * (1-math.sqrt(sum(e*e for e in error) / sum((a-avg)**2 for a in y)))
    assert abs(rmse-esperado["RMSE_RPM"]) < 1e-8, nome
    assert abs(fit-esperado["FIT_percent"]) < 1e-8, nome
    conferencias.append({"arquivo": nome, "RMSE_RPM": rmse, "FIT_percent": fit})
print(json.dumps({"status": "OK", "tolerancia": 1e-8, "conferencias": conferencias}, indent=2))
