"""Tendencia con ETFs (especificacion aprobada). Etapas: datos | controles | backtest"""
import sys, json, hashlib
from pathlib import Path
import numpy as np, pandas as pd
from scipy import stats
B = Path(__file__).resolve().parents[1]; D, OUT = B/"data", B/"output"; REG = B.parent/"study_2026-12-14"/"trials.jsonl"; NOM = "etf_trend_monthly_v1"
GR = {"SPY": "bolsa", "EFA": "bolsa", "EEM": "bolsa", "IYR": "bolsa", "XLE": "bolsa", "TLT": "bonos", "TIP": "bonos", "EMB": "bonos", "GLD": "metales", "SLV": "metales"}
T = list(GR); CAP, BAND, INI = .20, .01, pd.Timestamp("2005-12-30")

def datos():
    import yfinance as yf
    x = yf.download(T+["^IRX"], start="1998-01-01", end="2026-12-12", auto_adjust=False, actions=True, progress=False)
    for c, n in (("Adj Close", "adj"), ("Close", "close"), ("Stock Splits", "splits")):
        y = x[c][T+(["^IRX"] if n == "adj" else [])]; y.index = pd.to_datetime(y.index).tz_localize(None).normalize(); y[y["SPY"].notna() if n != "splits" else y.index == y.index].to_parquet(D/f"{n}.parquet"); print(n, y.shape)

def carga(corte=None):
    a = pd.read_parquet(D/"adj.parquet"); c = pd.read_parquet(D/"close.parquet"); s = pd.read_parquet(D/"splits.parquet").fillna(0)
    f = pd.DataFrame(1., c.index, T)
    for t in T:
        for d, r in s[t][s[t] > 0].items(): f.loc[f.index < d, t] *= r
    real = c[T]*f; rf = a.pop("^IRX").ffill()/100
    return (a, real, rf) if corte is None else (a.loc[:corte], real.loc[:corte], rf.loc[:corte])

def meses(i):
    s = pd.Series(i, i); m = s.groupby(i.to_period("M")).max(); return pd.DatetimeIndex(m.values)

def base_y_senal(a, rf, d):
    """Peso base y senal con datos hasta d incluido."""
    a = a.loc[:d]; me = meses(a.index); P = a.ffill(limit=5).loc[me]; dias = np.diff(a.index.values).astype("timedelta64[D]").astype(int)
    ac = pd.Series(np.r_[0, np.cumsum(np.log1p(rf.loc[:d].values[:-1]*dias/365))], a.index).loc[me]
    vol = a.pct_change(fill_method=None).iloc[-60:]; ok = P.iloc[-1].notna() & P.iloc[-13].notna() & (vol.notna().sum() >= 55); sig = vol.std()
    s = sum(np.sign(P.iloc[-1]/P.iloc[-1-k]-1 - (np.exp(ac.iloc[-1]-ac.iloc[-1-k])-1)) for k in (1, 3, 12))/3
    g = pd.Series(GR); n = ok.groupby(g).sum(); b = pd.Series({t: 1/n[g[t]]/sig[t] if ok[t] else 0. for t in T}); w = b/b.sum()
    for _ in range(100):
        ex = w > CAP+1e-12
        if not ex.any(): break
        tope = w >= CAP-1e-12; libre = ~tope; e = (w-CAP).clip(lower=0).sum(); w = w.clip(upper=CAP); w[libre] += e*w[libre]/w[libre].sum()
    return w.reindex(T).fillna(0), s.reindex(T).where(ok, 0.).fillna(0)

def objetivos(a, rf):
    me = meses(a.index); me = me[(me >= INI) & (me < a.index[-1])]; R = [base_y_senal(a, rf, d) for d in me]
    return pd.DataFrame([r[0] for r in R], me), pd.DataFrame([r[1] for r in R], me)

def simula(a, real, tgt):
    V = a[T].ffill().values; ix = a.index; pos = ix.get_indexer(tgt.index)+1; w = np.zeros(len(T)); H = []; W = {}; C = []
    for k, d in enumerate(tgt.index):
        i = pos[k]; j = pos[k+1] if k+1 < len(pos) else len(ix)-1
        if j <= i: break
        t = tgt.values[k]; op = (np.abs(t-w) > BAND) | (np.abs(w) > CAP) | (k == 0) | ((t == 0) & (w != 0)); n = np.where(op, t, w); n = n/max(np.abs(n).sum(), 1.)
        dw = n-w; bps = np.where(np.isfinite(real.values[i]), .02/real.values[i]*1e4+5, 0.); r = np.nan_to_num(V[j]/V[i]-1)
        br, co = float(n@r), float(np.abs(dw)@bps/1e4); ne = br-co; W[d] = n; C.append(n*r)
        H.append(dict(fecha=ix[j], senal=d, bruto=br, coste=co, neto=ne, gross=np.abs(n).sum(), neta=n.sum(), max_peso=np.abs(n).max(), rotacion=np.abs(dw).sum()/2, ordenes=int((np.abs(dw) > 1e-9).sum()),
            base_cortos=(ix[j]-ix[i]).days/365*np.abs(n[n < 0]).sum())); w = n*(1+r)/(1+ne)
    return pd.DataFrame(H).set_index("fecha"), pd.DataFrame(W, index=T).T, pd.DataFrame(C, [x["fecha"] for x in H], T)

def controles():
    a, real, rf = carga(); R = {}
    g = {t: int((a[t].loc[a[t].first_valid_index():].isna().astype(int).groupby(a[t].loc[a[t].first_valid_index():].notna().cumsum()).sum()).max()) for t in T}; R["hueco maximo"] = max(g.values()); R["rf nulos"] = int(rf.loc["2004":].isna().sum())
    r = a[T].pct_change(fill_method=None); j = r.loc["2004":].stack(); j = j[j.abs() > .15]; R["saltos >15%"] = {f"{d.date()} {t}": round(v, 3) for (d, t), v in j.items()}
    b, s = objetivos(a, rf); tgt = b*s; h, W, _ = simula(a, real, tgt); R["bruto max"] = float(h.gross.max()); R["bruto medio"] = float(h.gross.mean()); R["peso max"] = float(h.max_peso.max()); R["base suma min/max"] = [float(b.sum(axis=1).min()), float(b.sum(axis=1).max())]
    R["meses"] = len(h); R["ETFs 1er mes"] = int((b.iloc[0] > 0).sum()); R["alta"] = {t: str(b.index[(b[t] > 0)][0].date()) for t in T}; R["ordenes/mes"] = float(h.ordenes.mean()); R["rotacion"] = float(h.rotacion.mean())
    p = 0.
    for d in b.index[np.linspace(0, len(b)-1, 12).astype(int)]:
        x, y = base_y_senal(*[carga(d)[k] for k in (0, 2)], d); p = max(p, float((x-b.loc[d]).abs().max()), float((y-s.loc[d]).abs().max()))
    R["futuro dif max"] = p
    rng = np.random.default_rng(0); m = []
    for _ in range(300):
        q = pd.DataFrame(rng.choice([-1, -1/3, 1/3, 1], s.shape, p=[1/8, 3/8, 3/8, 1/8]), s.index, T); z = simula(a, real, b*q)[0].bruto; m.append(z.mean()/z.std()*12**.5)
    R["azar Sharpe medio, error"] = [float(np.mean(m)), float(np.std(m)/300**.5)]
    i = a.index.get_indexer(b.index)+1; V = a[T].ffill(); e = np.r_[i[1:], len(a)-1]; f = pd.DataFrame(np.sign(V.values[e]/V.values[i]-1), b.index, T).fillna(0); R["futuro conocido, meses positivos"] = float((simula(a, real, b*f)[0].bruto > 0).mean())
    print(json.dumps(R, indent=1)); (OUT/"controles.json").write_text(json.dumps(R, indent=1))

def m(r):
    an, vo = r.mean()*12, r.std(ddof=1)*12**.5; s = an/vo; n = len(r); e = (1+r).cumprod(); se = ((1+s*s/24)*12/n)**.5
    return dict(ann_return=an, ann_vol=vo, sharpe=s, ic95=[s-1.96*se, s+1.96*se], max_dd=float((e/e.cummax().clip(lower=1)-1).min()), cagr=float(e.iloc[-1]**(12/n)-1), hit_rate=float((r > 0).mean()), n_periods=n)

def backtest():
    c = (OUT/"congelado.sha256").read_text().split(); assert hashlib.sha256(Path(__file__).read_bytes()).hexdigest() == c[0]
    prev = [json.loads(l) for l in REG.read_text().splitlines()]; assert all(t["trial"] != NOM for t in prev)
    a, real, rf = carga(); b, s = objetivos(a, rf); h, W, C = simula(a, real, b*s); p, _, _ = simula(a, real, b); r, q = h.neto, p.neto; R = m(r)
    sh = np.array([t["metrics"]["sharpe"] for t in prev if "nocost" not in t["trial"]]); N = len(sh)+1; g = np.euler_gamma; em = sh.std(ddof=1)*((1-g)*stats.norm.ppf(1-1/N)+g*stats.norm.ppf(1-1/(N*np.e)))
    sw = r.mean()/r.std(ddof=1); den = np.sqrt(1-stats.skew(r)*sw+(stats.kurtosis(r, fisher=False)-1)/4*sw**2); f = lambda x: float(stats.norm.cdf((sw-x/12**.5)*np.sqrt(len(r)-1)/den))
    X = np.column_stack([np.ones(len(r)), q]); be, *_ = np.linalg.lstsq(X, r.values, rcond=None); e = r.values-X@be; se = np.sqrt(np.diag(np.linalg.inv(X.T@X))*(e@e)/(len(r)-2))
    R.update(dsr=f(em), psr0=f(0), n_trials=N, sharpe_max_esperado=em, alfa_vs_pasiva=float(be[0]*12), t_alfa=float(be[0]/se[0]), beta_pasiva=float(be[1]), pasiva=m(q), bruto_anual=float(h.bruto.mean()*12), costes_anual=float(h.coste.mean()*12), gross_medio=float(h.gross.mean()),
        rotacion_mensual=float(h.rotacion.mean()), ordenes_mes=float(h.ordenes.mean()), sharpe_prestamo_1pct=m(r-.01*h.base_cortos)["sharpe"], contribucion_anual={k: float(v) for k, v in (C.mean()*12).groupby(pd.Series(GR)).sum().items()},
        por_anio={int(y): [float((1+x).prod()-1), float((1+q[x.index]).prod()-1)] for y, x in r.groupby(r.index.year)}, mitades=[m(r[:"2015"])["sharpe"], m(r["2016":])["sharpe"]])
    with open(REG, "a") as o: o.write(json.dumps({"trial": NOM, "config": {"etfs": T, "lookbacks": [1, 3, 12], "rebalance": "monthly", "band": BAND, "cap": CAP, "financing": 0, "exec": "t+1 close"}, "metrics": R, "date_run": "2026-12-15"}, default=float)+"\n")
    h.to_csv(OUT/"backtest.csv"); p.to_csv(OUT/"pasiva.csv"); W.to_csv(OUT/"pesos.csv"); (OUT/"resultado.json").write_text(json.dumps(R, indent=1, default=float)); print(json.dumps(R, indent=1, default=float))
    ix = a.index; A = a.ffill(); v = [sum(w*(A[t].loc[x]/A[t].iloc[ix.get_loc(d)+1]-1) for t, w in W.loc[d].items() if w) for x, d in zip(h.index, h.senal)]; print("dif bruto", float(np.abs(np.array(v)-h.bruto.values).max()))
if __name__ == "__main__": {"datos": datos, "controles": controles, "backtest": backtest}[sys.argv[1]]()
