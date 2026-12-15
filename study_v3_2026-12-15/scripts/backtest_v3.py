"""Backtest unico composite_weekly_v3. Aborta si el codigo no es el congelado o si ya se ejecuto."""
import hashlib, json, sys
from pathlib import Path
import numpy as np, pandas as pd
from scipy import stats
sys.path.insert(0, str(Path(__file__).parent)); import v3
REG = v3.V2/"trials.jsonl"; NOMBRE = "composite_weekly_v3"
h = (v3.OUT/"congelado.sha256").read_text().split()[0]
assert hashlib.sha256((v3.V3/"scripts"/"v3.py").read_bytes()).hexdigest() == h
previos = [json.loads(l) for l in REG.read_text().splitlines()]
assert all(t["trial"] != NOMBRE for t in previos), "ya ejecutado"
ns = v3.entorno(); p = pd.read_parquet(v3.D/"panel_weekly.parquet"); C = ns["close"].ffill()
# --- pruebas mecanicas con senales artificiales (no son pruebas de la estrategia)
rng = np.random.default_rng(0); q = p.copy(); ok = q.composite.notna()
q.loc[ok, "composite"] = rng.standard_normal(ok.sum()); a, _ = v3.simula(ns, q)
t_az = a.bruto.mean()/a.bruto.std()*len(a)**.5
fut = (C.shift(-6)/C.shift(-1) - 1).stack(); q["f"] = fut.reindex(pd.MultiIndex.from_frame(q[["date", "ticker"]])).values
q["composite"] = q.groupby("date").f.transform(lambda x: (x-x.mean())/x.std()).where(ok); b, _ = v3.simula(ns, q)
print("azar: t bruto", round(t_az, 2), "| futuro conocido: semanas positivas", round((b.bruto > 0).mean(), 3))
assert abs(t_az) < 3 and (b.bruto > 0).mean() > .95
# --- ejecucion unica
h, W = v3.simula(ns, p)
def m(r):
    an, vo = r.mean()*52, r.std(ddof=1)*52**.5; e = (1+r).cumprod(); s = an/vo; n = len(r)
    se = (52*(1 + (s/52**.5)**2/2*1)/n)**.5
    return dict(ann_return=an, ann_vol=vo, sharpe=s, ic95=[s-1.96*se, s+1.96*se], max_dd=float((e/e.cummax().clip(lower=1)-1).min()),
                cagr=float(e.iloc[-1]**(52/n)-1), hit_rate=float((r > 0).mean()), n_periods=n)
R = m(h.neto); r = h.neto
sh = np.array([t["metrics"]["sharpe"] for t in previos if "nocost" not in t["trial"]]); N = len(sh)+1; g = np.euler_gamma
emax = sh.std(ddof=1)*((1-g)*stats.norm.ppf(1-1/N) + g*stats.norm.ppf(1-1/(N*np.e)))
sw, e0 = r.mean()/r.std(ddof=1), emax/52**.5
den = np.sqrt(1 - stats.skew(r)*sw + (stats.kurtosis(r, fisher=False)-1)/4*sw**2)
R["dsr"] = float(stats.norm.cdf((sw-e0)*np.sqrt(len(r)-1)/den)); R["psr0"] = float(stats.norm.cdf(sw*np.sqrt(len(r)-1)/den)); R["n_trials"], R["sharpe_max_esperado"] = N, emax
spy = ns["spy"].ffill(); f0 = [ns["close"].index[ns["close"].index.get_loc(d)+1] for d in h.senal]
sp = spy.loc[h.index].values/spy.loc[f0].values - 1
R["beta_spy"] = float(np.polyfit(sp, r, 1)[0]); R["turnover_weekly_1way"] = float(h.rotacion.mean())
R["bruto_anual"], R["costes_anual"], R["fin_anual"] = float(h.bruto.mean()*52), float(h.coste.mean()*52), float(v3.FIN*h.base_fin.mean()*52)
R["sensibilidad_financiacion"] = {str(x): m(h.bruto-h.coste-x*h.base_fin)["sharpe"] for x in (.015, .026, .035)}
R["bruto"] = m(h.bruto); R["tramo_2012_2015"] = m(r[:"2015"]); R["tramo_2016_2026"] = m(r["2016":])
R["por_anio"] = {int(y): float((1+x).prod()-1) for y, x in r.groupby(r.index.year)}
with open(REG, "a") as f:
    f.write(json.dumps({"trial": NOMBRE, "config": {"rebalance": "weekly", "band": v3.BAND, "gross": v3.GROSS, "cap": v3.CAP, "exec": "t+1 close",
            "financing": v3.FIN, "prior_weights": v3.PRIOR_W, "sha256": hashlib.sha256((v3.V3/"scripts"/"v3.py").read_bytes()).hexdigest()}, "metrics": R, "date_run": "2026-12-15"}, default=float)+"\n")
h.to_parquet(v3.OUT/"backtest_v3.parquet"); W.to_parquet(v3.OUT/"pesos_v3.parquet")
(v3.OUT/"resultado_v3.json").write_text(json.dumps(R, indent=1, default=float)); print(json.dumps(R, indent=1, default=float))
