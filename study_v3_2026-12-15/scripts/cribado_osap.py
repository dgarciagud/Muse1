"""Cribado unitario de factores OSAP. Metodo fijado antes de ejecutar:
A) 24 caracteristicas con equivalente OSAP, 665 acciones, mensual 2012-2026, datos v3.
   IC = Spearman entre senal (rango, menos media del sector) y retorno del mes siguiente
   (cierre t+1 a cierre t+1; menos beta x SPY y menos media del sector). Signo de OSAP, una cola.
   Criterio 1: BH al 5 % sobre p de Newey-West (3 retardos). Criterio 2: IC medio > percentil 95 de las
   sombras: misma senal desplazada circularmente K meses, K = 12..T-12 (todas las posibles).
B) Todas las carteras long-short de OSAP: t de la media, BH 5 %, 2012-2025."""
import sys, json
from pathlib import Path
import numpy as np, pandas as pd
from scipy import stats
sys.path.insert(0, str(Path(__file__).parent)); sys.path.insert(0, "/home/claude")
import v3, contraste_osap as co

def t_nw(x, L=3):
    x = np.asarray(x, float); x = x[np.isfinite(x)]; n = len(x); e = x-x.mean()
    s = e@e/n + 2*sum((1-l/(L+1))*(e[l:]@e[:-l])/n for l in range(1, L+1))
    return x.mean()/np.sqrt(s/n), n
def bh(p):
    p = np.asarray(p); o = np.argsort(p); m = len(p); q = np.empty(m)
    q[o] = np.minimum.accumulate((p[o]*m/np.arange(1, m+1))[::-1])[::-1]; return np.minimum(q, 1)

ns = v3.entorno(); C = ns["close"]; tk = ns["tickers"]; sec = np.array([ns["sector_map"][t] for t in tk])
m = pd.read_parquet(v3.D/"panel_monthly_raw.parquet"); fs = sorted(m.date.unique())
i = C.index.get_indexer(fs)+1; F = C.ffill().where(C.ffill().notna()); spy = ns["spy"].ffill()
R = np.full((len(fs)-1, len(tk)), np.nan); R0 = R.copy()
B = m.pivot(index="date", columns="ticker", values="beta").reindex(index=fs, columns=tk).values
def demean(X):
    X = X.copy()
    for s in np.unique(sec):
        k = sec == s; X[:, k] -= np.nanmean(X[:, k], axis=1, keepdims=True)
    return X
def rango(X): return pd.DataFrame(X).rank(axis=1, pct=True).values
for t in range(len(fs)-1):
    vivo = np.isfinite(C.values[i[t]-1]) & np.isfinite(C.values[i[t]])
    r = F.values[i[t+1]]/F.values[i[t]]-1; r[~vivo] = np.nan; R0[t] = r
    R[t] = r - np.where(np.isfinite(B[t]), B[t], 1)*(spy.iloc[i[t+1]]/spy.iloc[i[t]]-1)
def matriz(X, Y):
    """IC entre senal de la fecha a (filas) y retorno del mes b (columnas) sobre valores comunes."""
    mx, my = np.isfinite(X).astype(float), np.isfinite(Y).astype(float); x, y = np.nan_to_num(X), np.nan_to_num(Y)
    n = mx@my.T; sx, sy = x@my.T, mx@y.T
    c = x@y.T - sx*sy/n; vx = (x*x)@my.T - sx**2/n; vy = mx@(y*y).T - sy**2/n
    return np.where(n >= 100, c/np.sqrt(vx*vy), np.nan)
Y, Y0 = rango(demean(R)), rango(R0); T = len(Y); Ks = np.arange(12, T-11)
sg = {c: s for v in v3.FACTORS.values() for c, s in v}; sg["mom12_1"] = 1; sg["beta"] = 1
L = []; ICS = {}
for c, (o, cerca) in co.MAPA.items():
    X = sg[c]*m.pivot(index="date", columns="ticker", values=c).reindex(index=fs[:-1], columns=tk).values.astype(float)
    M = matriz(rango(demean(rango(X))), Y); ic = np.diag(M); ICS[c] = ic
    som = np.array([np.nanmean(M[(np.arange(T)-k) % T, np.arange(T)]) for k in Ks])
    t, n = t_nw(ic); ic0 = np.diag(matriz(rango(X), Y0)); d = np.array(pd.DatetimeIndex(fs[:-1]).year)
    L.append(dict(factor=c, osap=o, ic=np.nanmean(ic), t=t, p=stats.norm.sf(t), n=n, pct_sombras=(som < np.nanmean(ic)).mean()*100,
                  sombra95=np.percentile(som, 95), sombra_media=som.mean(), ic_2012_18=np.nanmean(ic[d <= 2018]), ic_2019_26=np.nanmean(ic[d >= 2019]), t_sin_neutralizar=t_nw(ic0)[0]))
r = pd.DataFrame(L); r["q_bh"] = bh(r.p); r["q_bh_2colas"] = bh(2*stats.norm.sf(r.t.abs()))
r["BH"] = r.q_bh <= .05; r["sombras"] = r.pct_sombras > 95; r["pasa"] = r.BH & r.sombras
pd.set_option("display.width", 250); r = r.sort_values("p"); r.to_csv(v3.OUT/"cribado_osap_universo.csv", index=False)
print("T", T, "sombras", len(Ks)); print(r.round(4).to_string(index=False))
# comprobacion del metodo con ruido persistente y con senal plantada
rng = np.random.default_rng(1); fp = fb = 0
for z in range(200):
    X = np.cumsum(rng.standard_normal((T, len(tk))), 0); M = matriz(rango(demean(rango(X))), Y); ic = np.diag(M)
    som = [np.nanmean(M[(np.arange(T)-k) % T, np.arange(T)]) for k in Ks]; fp += np.nanmean(ic) > np.percentile(som, 95); fb += stats.norm.sf(t_nw(ic)[0]) < .05
print("ruido: supera sombras", fp/200, "p<.05", fb/200)
X = Y*.03*12**.5 + rng.standard_normal(Y.shape); M = matriz(rango(demean(X)), Y); print("senal plantada IC", np.nanmean(np.diag(M)).round(3), "t", round(t_nw(np.diag(M))[0], 1))
# B
ls, g = co.descarga_osap(v3.V2/"data"/"osap"); doc = pd.read_csv("/tmp/osap/SignalDoc.csv").set_index("Acronym")
for nom, W in (("carteras originales", ls), ("sin microcaps (ME>NYSE20)", g)):
    W = W.loc["2012-01":"2025-12"].apply(pd.to_numeric, errors="coerce"); W = W.loc[:, W.notna().sum() >= 120]
    b = pd.DataFrame({k: (W[k].mean()*12, *t_nw(W[k])) for k in W}, index=["anual", "t", "n"]).T
    b["p"] = stats.norm.sf(b.t); b["q"] = bh(b.p); b["desc"] = doc.LongDescription.reindex(b.index); b["cat"] = doc["Cat.Economic"].reindex(b.index)
    b = b.sort_values("p"); b.to_csv(v3.OUT/f"cribado_osap_carteras_{'todas' if 'orig' in nom else 'grandes'}.csv")
    print("==", nom, "n factores", len(b), "pasan BH5%", int((b.q <= .05).sum()), "BH10%", int((b.q <= .10).sum()), "media anual", round(b.anual.mean(), 2), "p<.05 sin corregir", int((b.p < .05).sum())); print(b.head(16).round(3).to_string())
