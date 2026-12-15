"""Cartera bayesiana v4 (especificacion aprobada). Etapas: prior | controles. El backtest va en backtest_v4.py."""
import sys, json, ast
from pathlib import Path
import numpy as np, pandas as pd
from scipy import stats
sys.path.insert(0, str(Path(__file__).parent)); import factores_v4 as fv; import v3
D, OUT = fv.D, fv.OUT
ADM = [l.split(",")[0] for l in (OUT/"admision.csv").read_text().splitlines()[1:] if l.strip().endswith("True")]
GROSS, CAP, BAND, NPOS, NKEEP = 1.0, .01, .00125, 100, 150

# ---------- prior (solo OSAP 1972-07..2011-12) ----------
def etapa_prior():
    import yfinance as yf, contraste_osap as co
    _, g = co.descarga_osap(v3.V2/"data"/"osap"); w = g.loc["1972-07":"2011-12", fv.TODOS].apply(pd.to_numeric, errors="coerce")
    m = yf.download("^GSPC", start="1972-05-01", end="2012-01-05", progress=False, auto_adjust=False)["Close"].squeeze()
    m = (m.groupby(m.index.to_period("M")).last().pct_change()*100).reindex(w.index); assert m.notna().all() and w.index.max() == pd.Period("2011-12")
    r = w - np.outer(m, w.apply(lambda x: x.cov(m)/m.var())); sr = r.mean()/r.std()*12**.5; se = (12/len(r))**.5
    tau2 = max(sr.var()-se**2, 0); k = tau2/(tau2+se**2); mu = .5*(sr.mean()+k*(sr-sr.mean()))   # encogimiento sobre los 29 de la especificacion
    P = dict(mu=mu[ADM].to_dict(), sd=float(np.hypot(.5*se*k**.5, .15)), R=(.5*r[ADM].corr().values+.5*np.eye(len(ADM))).tolist())
    (D/"prior.json").write_text(json.dumps(P)); print(len(ADM), "sd", P["sd"])

def pesos(mu, R):
    x = np.clip(np.linalg.solve(R, mu), 0, None)
    if x.sum() <= 0: return np.full(len(mu), 1/len(mu))
    for _ in range(200):
        x = x/x.sum(); y = np.minimum(x, .10)
        if 1-y.sum() < 1e-12: return x
        l = y < .10; y[l] += (1-y.sum())*(y[l]/y[l].sum() if y[l].sum() > 0 else 1/l.sum()); x = y
    return x

# ---------- normalizacion ----------
def normaliza(p):
    F = {"value": [(c, 1) for c in ADM if c in ("BM", "EP", "PayoutYield")], "resto": [(c, 1) for c in ADM if c not in ("BM", "EP", "PayoutYield")]}
    ns = dict(np=np, pd=pd, stats=stats, FACTORS=F, PRIOR_W={"value": .5, "resto": .5}, ALL_CHARS=ADM)
    A = ast.parse((v3.V2/"scripts"/"analysis.py").read_text())
    exec(compile(ast.Module([n for n in A.body if isinstance(n, ast.FunctionDef) and n.name in ("rank_gauss", "transform")], []), "v2", "exec"), ns)
    q = p[["ticker", "date", "sector", "beta", "log_mktcap", "rev1m"]+ADM].reset_index(drop=True); z = ns["transform"](q)
    if "Illiquidity" in ADM:                # no se limpia de tamano
        g = q.groupby("date")["Illiquidity"].transform(ns["rank_gauss"]).where(q.Illiquidity.notna() & q.log_mktcap.notna())
        g = g - g.groupby([q.date, q.sector]).transform("mean"); z["z_Illiquidity"] = g.groupby(q.date).transform(lambda x: (x-x.mean())/x.std(ddof=0))
    return z[["ticker", "date", "sector", "beta"]+["z_"+c for c in ADM]]

# ---------- retornos propios de los factores y pesos por fecha ----------
def retornos_factores(p, C, spy):
    """Quintiles equiponderados, cubiertos con beta previa. Periodo k: ejecucion k -> ejecucion k+1."""
    fs = sorted(p.date.unique()); pos = C.index.get_indexer(fs)+1; V = C.ffill(); S = spy.ffill(); R = {}
    for k in range(len(fs)-1):
        if pos[k+1] >= len(C): break
        a, b = C.index[pos[k]], C.index[pos[k+1]]; g = p[p.date == fs[k]].set_index("ticker")
        r = (V.loc[b]/V.loc[a]-1).where(C.loc[a].notna()).reindex(g.index) - g.beta.fillna(1)*(S[b]/S[a]-1); f = {}
        for c in ADM:
            x = pd.DataFrame({"s": g[c], "r": r}).dropna()
            if len(x) >= 100:
                q = x.s.rank(pct=True); f[c] = x.r[q > .8].mean()-x.r[q <= .2].mean()
        R[b] = f                                     # indice: dia en que el retorno ya se conoce
    return pd.DataFrame(R).T.reindex(columns=ADM)

def pesos_por_anio(FR, fechas):
    P = json.loads((D/"prior.json").read_text()); m = np.array([P["mu"][c] for c in ADM]); R = np.array(P["R"]); O = np.eye(len(m))/P["sd"]**2; W = {}
    for y in sorted({d.year + (d.month == 12) for d in fechas}):
        corte = pd.Timestamp(f"{y-1}-12-31"); x = FR[FR.index <= corte]; mu = m
        if len(x) >= 12:
            s = (x.mean()/x.std()*12**.5).values; T = len(x)/12; L = T*np.linalg.inv(R); mu = np.linalg.solve(O+L, O@m+L@s)
        W[y] = pd.Series(pesos(mu, R), ADM)
    return pd.DataFrame(W).T

def scores(z, W):
    y = z.date.dt.year + (z.date.dt.month == 12); w = W.loc[y].values; Z = z[["z_"+c for c in ADM]].values; ok = np.isfinite(Z)
    s = (np.nan_to_num(Z)*w).sum(1); n = (ok*w).sum(1); o = z[["ticker", "date", "sector", "beta"]].copy()
    o["composite"] = np.where(n >= .6, s/np.where(n > 0, n, 1), np.nan)
    o["composite"] = o.groupby("date").composite.transform(lambda x: (x-x.mean())/x.std(ddof=0)); return o

# ---------- cartera ----------
def objetivo(s, sec, b, act, prev):
    """100 largos y 100 cortos con permanencia; neutral por sector y beta; bruto 100 %; maximo 1 %."""
    r = pd.Series(np.where(act, s, np.nan)); lado = np.zeros(len(s))
    for sg in (1, -1):
        rk = (-sg*r).rank(method="first").values
        sig = act & (np.sign(prev) == sg) & (rk <= NKEEP) & (sg*np.nan_to_num(s) > 0); el = set(np.flatnonzero(sig))
        if len(el) > NPOS: el = set(sorted(el, key=lambda i: rk[i])[:NPOS])
        for i in np.argsort(np.where(np.isfinite(rk), rk, np.inf)):
            if len(el) >= NPOS or not np.isfinite(rk[i]): break
            if sg*s[i] > 0: el.add(i)
        lado[list(el)] = sg
    sel = lado != 0; w = np.where(sel, np.clip(np.nan_to_num(s), -2, 2), 0.)
    for _ in range(200):
        w = v3.neutraliza(w, sel, sec, b); w = np.where(w*lado > 0, w, 0.); w *= GROSS/np.abs(w).sum(); w = np.clip(w, -CAP, CAP)
    return w

def simula(ns, p):
    tk = ns["tickers"]; C = ns["close"]; sec = np.array([ns["sector_map"][t] for t in tk]); spl = v3.splits_dict(); real = ns["raw"].copy()
    for t in tk:
        for f, r in spl.get(t, []): real.loc[real.index < f, t] *= r
    fechas = sorted(p.date.unique()); g = dict(list(p.groupby("date"))); pos = C.index.get_indexer(fechas)+1; V = C.ffill().values; W = np.zeros(len(tk)); H = []; PS = {}
    for k, d in enumerate(fechas):
        i = pos[k]; j = pos[k+1] if k+1 < len(pos) else len(C)-1
        if j <= i: break
        x = g[d].set_index("ticker").reindex(tk); s = x.composite.values.astype(float)
        act = np.isfinite(s) & np.isfinite(C.values[i-1]) & np.isfinite(C.values[i]); b = x.beta.values.astype(float).copy()
        for q in np.unique(sec):
            m = sec == q; b[m] = np.where(np.isfinite(b[m]), b[m], np.nanmedian(b[m & act]))
        tgt = objetivo(s, sec, b, act, W); sel = tgt != 0
        opera = sel & ((np.abs(tgt-W) > BAND) | (k == 0)); new = np.where(opera, tgt, W); new[~sel] = 0.
        new = v3.neutraliza(new, opera, sec, b); gr = np.abs(new).sum(); new = new/max(gr, 1.)
        dw = new-W; bps = np.clip(.02/real.values[i]*1e4+6, None, 40); bps = np.where(np.isfinite(bps), bps, 40)
        r = np.nan_to_num(V[j]/V[i]-1); bruto, coste = float(new@r), float(np.abs(dw)@bps/1e4); dias = (C.index[j]-C.index[i]).days; neto = bruto-coste
        H.append(dict(fecha=C.index[j], senal=d, bruto=bruto, coste=coste, neto=neto, base_cortos=dias/365*np.abs(new[new < 0]).sum(), rotacion=np.abs(dw).sum()/2,
            gross=np.abs(new).sum(), neta=new.sum(), max_sector=max(abs(new[sec == q].sum()) for q in np.unique(sec)), beta=float(new@b), max_peso=np.abs(new).max(),
            largos=int((new > 0).sum()), cortos=int((new < 0).sum()), activos=int(act.sum()), cotizan=int(np.isfinite(C.values[i-1]).sum()), ordenes=int((np.abs(dw) > 1e-6).sum())))
        PS[d] = new; W = new*(1+r)/(1+neto)
    return pd.DataFrame(H).set_index("fecha"), pd.DataFrame(PS, index=tk).T

def carga():
    base = pd.read_parquet(v3.D/"panel_monthly_raw.parquet"); p = pd.read_parquet(D/"panel_v4.parquet").merge(base[["ticker", "date", "rev1m"]], on=["ticker", "date"], how="left")
    ns = v3.entorno(); return ns, p

def monta(ns, p):
    FR = retornos_factores(p, ns["close"], ns["spy"]); W = pesos_por_anio(FR, [pd.Timestamp(x) for x in sorted(p.date.unique())]); return scores(normaliza(p), W), W, FR

def etapa_controles():
    from datetime import timedelta
    ns, p = carga(); q, W, FR = monta(ns, p); R = {"factores": len(ADM)}; q.to_parquet(D/"scores.parquet"); W.to_csv(OUT/"pesos_bayes.csv")
    h, _ = simula(ns, q); h = h.drop(columns=["bruto", "neto"]); h.to_parquet(D/"control_exposicion.parquet")
    c = (h.activos/h.cotizan).groupby(h.senal.dt.year).mean(); R["cobertura min anual"] = round(float(c.min()), 3); R["cobertura"] = {int(a): round(float(v), 2) for a, v in c.items()}
    R["neutral"] = round(float(((h.max_sector <= .005) & (h.beta.abs() <= .02)).mean()), 3); R["max sector/beta"] = [float(h.max_sector.max()), float(h.beta.abs().max())]
    R["gross med/max"] = [float(h.gross.mean()), float(h.gross.max())]; R["posiciones max"] = int((h.largos+h.cortos).max()); R["largos/cortos min"] = [int(h.largos.min()), int(h.cortos.min())]
    R["peso max"] = float(h.max_peso.max()); R["rotacion mensual"] = float(h.rotacion.mean()); R["ordenes/mes"] = float(h.ordenes.mean())
    # informacion futura: todo recalculado con precios y hechos truncados en 12 fechas
    fs = [pd.Timestamp(x) for x in sorted(p.date.unique())]; T = [fs[i] for i in np.linspace(3, len(fs)-1, 12).astype(int)]
    cik = json.loads((v3.V2/"data"/"ticker_cik.json").read_text())["mapping"]; spl = v3.splits_dict(); fotos = pd.to_datetime(sorted(pd.read_parquet(v3.D/"fundamentals.parquet", columns=["date"]).date.unique()))
    A, B = {d: [] for d in T}, {d: [] for d in T}
    for t, c in cik.items():
        if not (v3.bf.CACHE/f"CIK{c:010d}.json").exists(): continue
        F3 = v3.prepara(t, c, spl); F4 = fv.lee(c); pres = sorted({x[1] for L in F4.values() for x in L})
        for d in T:
            e = max(x for x in fotos if x <= d).date(); A[d].append(v3.foto({k: [x for x in v if x[1] <= d.date()] for k, v in F3.items()}, t, spl, e))
            K = {k: [x for x in v if x[1] <= d.date()] for k, v in F4.items()}; B[d].append({"ticker": t, "date": d, **fv.foto({k: v for k, v in K.items() if v}, d.date()-timedelta(days=1))})
    C, PX, VOL, spy = fv.precios(); peor = 0.; pw = 0.; dist = 0
    for d in T:
        n3 = v3.entorno(d, pd.DataFrame(A[d])); base = v3.build_chars(n3["add_fundamentals"](n3["price_chars"](pd.DatetimeIndex([d]))), n3["sector_map"])
        x = fv.arma(base, pd.DataFrame(B[d]), C.loc[:d], PX.loc[:d], VOL.loc[:d], spy.loc[:d], [d]).merge(base[["ticker", "date", "rev1m"]], on=["ticker", "date"])
        ant = p[p.date < d]; FRt = retornos_factores(ant, ns["close"].loc[:d], ns["spy"].loc[:d]); Wt = pesos_por_anio(FRt, [d])
        yy = d.year+(d.month == 12); pw = max(pw, float((Wt.loc[yy]-W.loc[yy]).abs().max()))
        a = scores(normaliza(x), Wt).set_index("ticker").composite; b = q[q.date == d].set_index("ticker").composite.reindex(a.index); dist += int((a.notna() != b.notna()).sum()); peor = max(peor, float((a-b).abs().max()))
        print(d.date(), "dif", float((a-b).abs().max()), "n>1e-6", int(((a-b).abs() > 1e-6).sum()), flush=True)
    R["futuro: dif max score"] = peor; R["futuro: dif max pesos"] = pw; R["futuro: distinta cobertura"] = dist
    (OUT/"controles.json").write_text(json.dumps(R, indent=1)); print(json.dumps(R, indent=1)); print(W.round(3).loc[[2012, 2017, 2022, 2026]].T.to_string())

if __name__ == "__main__": {"prior": etapa_prior, "controles": etapa_controles}[sys.argv[1]]()
