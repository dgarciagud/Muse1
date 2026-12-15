"""Backtest unico bayes_monthly_v4."""
import sys, json, subprocess
from pathlib import Path
import numpy as np, pandas as pd
from scipy import stats
sys.path.insert(0, str(Path(__file__).parent)); import cartera_v4 as cv, v3
V4 = cv.OUT.parent; subprocess.run(["sha256sum", "-c", "--quiet", "output/congelado.sha256"], cwd=V4, check=True)
REG = v3.V2/"trials.jsonl"; NOM = "bayes_monthly_v4"; prev = [json.loads(l) for l in REG.read_text().splitlines()]; assert all(t["trial"] != NOM for t in prev)
ns = v3.entorno(); p = pd.read_parquet(cv.D/"scores.parquet"); C = ns["close"].ffill(); ok = p.composite.notna(); rng = np.random.default_rng(0); ts = []
for _ in range(5):
    q = p.copy(); q.loc[ok, "composite"] = rng.standard_normal(ok.sum()); a, _ = cv.simula(ns, q); ts.append(a.bruto.mean()/a.bruto.std()*len(a)**.5)
fs = sorted(p.date.unique()); pos = C.index.get_indexer(fs)+1; fut = []
for k in range(len(fs)): fut.append(C.iloc[pos[k+1] if k+1 < len(fs) else -1]/C.iloc[pos[k]]-1)
fut = pd.DataFrame(fut, index=pd.DatetimeIndex(fs)).stack(); q = p.copy(); q["f"] = fut.reindex(pd.MultiIndex.from_frame(q[["date", "ticker"]])).values
q["composite"] = q.groupby("date").f.transform(lambda x: (x-x.mean())/x.std()).where(ok); b, _ = cv.simula(ns, q)
print("azar t", np.round(ts, 2), "| futuro conocido meses positivos", (b.bruto > 0).mean()); assert abs(np.mean(ts)) < 1.5 and (b.bruto > 0).mean() > .95
h, W = cv.simula(ns, p)
def m(r):
    an, vo = r.mean()*12, r.std(ddof=1)*12**.5; s = an/vo; n = len(r); e = (1+r).cumprod(); se = ((1+s*s/24)*12/n)**.5
    return dict(ann_return=an, ann_vol=vo, sharpe=s, ic95=[s-1.96*se, s+1.96*se], max_dd=float((e/e.cummax().clip(lower=1)-1).min()), cagr=float(e.iloc[-1]**(12/n)-1), hit_rate=float((r > 0).mean()), n_periods=n)
r = h.neto; R = m(r); sh = np.array([t["metrics"]["sharpe"] for t in prev if "nocost" not in t["trial"]]); N = len(sh)+1; g = np.euler_gamma
em = sh.std(ddof=1)*((1-g)*stats.norm.ppf(1-1/N)+g*stats.norm.ppf(1-1/(N*np.e))); sw = r.mean()/r.std(ddof=1); den = np.sqrt(1-stats.skew(r)*sw+(stats.kurtosis(r, fisher=False)-1)/4*sw**2)
R.update(dsr=float(stats.norm.cdf((sw-em/12**.5)*np.sqrt(len(r)-1)/den)), psr0=float(stats.norm.cdf(sw*np.sqrt(len(r)-1)/den)), n_trials=N, sharpe_max_esperado=em)
i = C.index; spy = ns["spy"].ffill(); sp = np.array([spy[e]/spy.iloc[i.get_loc(d)+1]-1 for e, d in zip(h.index, h.senal)]); B = np.polyfit(sp, r, 1); res = r-B[0]*sp
R.update(beta_spy=float(B[0]), alfa_anual=float(res.mean()*12), t_alfa=float(res.mean()/res.std()*len(r)**.5), bruto_anual=float(h.bruto.mean()*12), costes_anual=float(h.coste.mean()*12),
    turnover_monthly_1way=float(h.rotacion.mean()), sharpe_bruto=m(h.bruto)["sharpe"], sharpe_prestamo_1pct=m(r-.01*h.base_cortos)["sharpe"],
    tramo_2012_2018=m(r[:"2018-12-31"]), tramo_2019_2026=m(r["2019":]), por_anio={int(y): float((1+x).prod()-1) for y, x in r.groupby(r.index.year)})
with open(REG, "a") as f: f.write(json.dumps({"trial": NOM, "config": {"rebalance": "monthly", "band": cv.BAND, "gross": cv.GROSS, "cap": cv.CAP, "npos": 200, "factores": cv.ADM, "haircut": .5, "financing": 0, "exec": "t+1 close"}, "metrics": R, "date_run": "2026-12-15"}, default=float)+"\n")
h.to_parquet(cv.OUT/"backtest_v4.parquet"); W.to_parquet(cv.OUT/"pesos_v4.parquet"); (cv.OUT/"resultado_v4.json").write_text(json.dumps(R, indent=1, default=float)); print(json.dumps(R, indent=1, default=float))
# verificacion por otra via
g2 = [sum(w*(C[t].loc[e]/C[t].iloc[i.get_loc(d)+1]-1) for t, w in W.loc[d].items() if w) for e, d in zip(h.index, h.senal)]; print("dif bruto", float(np.abs(np.array(g2)-h.bruto.values).max()))
