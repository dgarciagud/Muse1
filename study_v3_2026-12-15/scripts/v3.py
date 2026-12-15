"""Cartera factorial v3 (especificacion aprobada el 2026-12-15).
Etapas: python v3.py fund | panel | controles | backtest
Todo lo que no cambia se toma literalmente de analysis.py / build_fundamentals.py (v2)."""
import ast, importlib.util, json, sys
from datetime import date, timedelta
from multiprocessing import Pool
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats

V3 = Path(__file__).resolve().parents[1]; ROOT = V3.parent; V2 = ROOT/"study_2026-12-14"
D, OUT = V3/"data", V3/"output"
EXCLUIDOS = ["IBKR", "VIRT", "RRR"]
GROSS, CAP, BAND, FIN = 2.0, 0.02, 0.0025, 0.015
FIN_DATE = pd.Timestamp("2026-12-11")
FACTORS = {
    "momentum": [("resid_mom", 1), ("mom6_1", 1), ("dist52", 1)],
    "value": [("ey", 1), ("cfy", 1), ("bm", 1), ("sp", 1), ("ebitda_ev", 1), ("payout_yield", 1)],
    "quality": [("gp_assets", 1), ("op_assets", 1), ("roe", 1), ("fcf_margin", 1),
                ("accruals", -1), ("leverage", -1)],
    "investment": [("asset_growth", -1), ("capex_dev", -1), ("share_issuance", -1), ("debt_issuance", -1)],
    "low_risk": [("resid_vol", -1), ("beta", -1), ("down_vol", -1), ("max5", -1)],
    "fund_momentum": [("sue", 1), ("rev_accel", 1), ("margin_change", 1)],
}
PRIOR_W = {"momentum": 0.25, "value": 0.20, "quality": 0.20,
           "investment": 0.10, "low_risk": 0.10, "fund_momentum": 0.15}
CHARS = sorted({c for v in FACTORS.values() for c, _ in v})

_s = importlib.util.spec_from_file_location("bf", V2/"scripts"/"build_fundamentals.py")
bf = importlib.util.module_from_spec(_s); _s.loader.exec_module(bf)


def splits_dict():
    s = pd.read_parquet(D/"splits.parquet")
    return {t: [(d, float(r)) for d, r in s[t][s[t] > 0].items()] for t in s}

def factor(spl, t, desde):
    """Splits con fecha posterior a 'desde'."""
    return float(np.prod([r for f, r in spl.get(t, []) if f > pd.Timestamp(desde)]))

# Yahoo anota escisiones como "splits". Parte que si cambio el numero de acciones,
# comprobada con las acciones declaradas antes y despues de cada evento:
PARTE_REAL = {("MSI", "2011-01-04"): 1/7, ("LDOS", "2013-09-30"): 1/4, ("DD", "2019-06-03"): 1/3,
              ("HLT", "2017-01-04"): 1/3, ("ENOV", "2022-04-05"): 1/3, ("HON", "2026-06-29"): 1/2,
              ("AA", "2016-11-01"): 1/3, ("ITT", "2011-11-01"): 1/2, ("JCI", "2016-09-06"): 0.955,
              ("GOOGL", "2014-04-03"): 2.0, ("ZG", "2015-08-17"): 3.0, ("SNX", "2020-12-01"): 1.0}

def parte_real(t, f, r):
    k = (t, str(f.date()))
    if k in PARTE_REAL:
        return PARTE_REAL[k]
    for y in (r, 1/r):
        for m in (1, 2, 4):
            if abs(y - round(y*m)/m) < 1e-3*y:
                return r
    return 1.0

def reales(spl):
    return {t: [(f, parte_real(t, f, r)) for f, r in l] for t, l in spl.items()}

# ---------- fundamentales ----------
def prepara(t, cik, spl):
    """Hechos EDGAR con BPA en base comun y acciones depuradas en orden de presentacion.
    Cada dato de acciones se compara solo con los presentados antes (o el mismo dia)."""
    F = bf.load_facts(cik); tr = reales({t: spl.get(t, [])})
    F["eps_diluted"] = [(e, f, s, d, v/factor(tr, t, f)) for e, f, s, d, v in F.get("eps_diluted", [])]
    ser = [(x[1], 0, x) for x in F.get("shares_diluted", [])
           if x[3] is not None and (80 <= x[3] <= 100 or x[3] >= 350)]
    ser += [(x[1], 1, x) for x in F.get("shares_out", [])]
    ser.sort(key=lambda z: (z[0], z[1], z[2][0], -(z[2][3] or 0)))
    port, dil, hist, previo = [], [], [], {}
    for filed, tipo, x in ser:
        v, base = x[4], (x[0] if tipo else filed)
        if not v > 0:
            continue
        esc = factor(tr, t, base); bruto = v*esc
        ant = previo.get(tipo); previo[tipo] = (x[0], bruto)
        if hist and ant and ant[0] != x[0] and 1/2 < bruto/ant[1] < 2 and 1e6 <= v <= 3e10 \
                and not 1/2 < (q0 := bruto/float(np.median(hist[-5:]))) < 2 \
                and not (len(hist) >= 4 and any(1/2 < q0/k < 2 for k in (1e3, 1e6, 1e-3, 1e-6))):
            hist = []          # dos informes seguidos coinciden: es el nivel real
        if tipo and hist and not port and 1e6 <= v <= 3e10 and bruto/float(np.median(hist[-5:])) > 500:
            hist, dil = [], []  # las diluidas venian en miles: manda la primera portada
        if hist:
            q = v*esc/float(np.median(hist[-5:]))
            arreglo = [k for k in (1e3, 1e6, 1e-3, 1e-6) if 1/2 < q/k < 2] + \
                      [k for k in (10., .1) if 1/1.15 < q/k < 1.15]
            if True:            # informe ya reexpresado por un split posterior a la fecha base
                arreglo += [k for f, k in tr[t] if pd.Timestamp(base) < f <= pd.Timestamp(filed) + pd.Timedelta(days=45)
                            and abs(k-1) > .2 and 1/1.15 < q/k < 1.15]
            if arreglo:
                v /= arreglo[0]; q /= arreglo[0]
            if not 1/20 < q < 20:
                continue
        if not 1e6 <= v <= 3e10:
            continue
        hist.append(v*esc); (port if tipo else dil).append((x[0], filed, None, None, v))
    F["_portada"], F["_diluidas"] = port, dil
    return F

def acciones(F, t, spl, corte):
    """Acciones en base real a la fecha de corte (sin escisiones)."""
    tr = reales({t: spl.get(t, [])}); hoy = factor(tr, t, corte)
    so = F["_portada"]; v, fin = bf.latest_instant(so, corte)
    d = [x for x in F["_diluidas"] if x[1] <= corte and (corte-x[0]).days <= 400]
    # una portada con mas de 120 dias de retraso frente a las diluidas esta obsoleta
    # o contradicha en mas de 3 veces por un dato diluido mas reciente
    def obsoleta():
        if not d: return False
        m = max(x[0] for x in d); y = max((x for x in d if x[0] == m), key=lambda x: x[1])
        q = y[4]*factor(tr, t, y[1])/(v*factor(tr, t, fin))
        return (m - fin).days > 120 or (m > fin and not 1/3 < q < 3)
    if fin is not None and v > 0 and not obsoleta():
        obj = fin - timedelta(days=365)
        el = [x for x in so if x[1] <= corte and abs((x[0]-obj).days) <= 60]
        v1 = np.nan
        if el:
            m = max(x[0] for x in el)
            v1 = max((x for x in el if x[0] == m), key=lambda x: x[1])[4]*factor(tr, t, m)/hoy
        return v*factor(tr, t, fin)/hoy, v1, "portada"
    if not d:
        return np.nan, np.nan, "ninguna"
    m = max(x[0] for x in d); x = max((x for x in d if x[0] == m), key=lambda x: x[1])
    return x[4]*factor(tr, t, x[1])/hoy, np.nan, "diluidas"

def foto(F, t, spl, d):
    r = bf.snapshot(F, d)
    r["acc"], r["acc_1y"], r["fuente"] = acciones(F, t, spl, d - timedelta(days=1))
    r["ticker"], r["date"], r["corte_acc"] = t, d, pd.Timestamp(d - timedelta(days=1))
    return r

def _uno(a):
    t, cik, fechas, spl = a
    F = prepara(t, cik, spl)
    return [foto(F, t, spl, d) for d in fechas]

def etapa_fund():
    cik = json.loads((V2/"data"/"ticker_cik.json").read_text())["mapping"]
    fechas = pd.date_range("2011-11-30", "2026-11-30", freq="ME").date.tolist() + [date(2026, 12, 11)]
    spl = splits_dict()
    with Pool(2) as p:
        filas = [r for l in p.imap_unordered(_uno, [(t, c, fechas, {t: spl.get(t, [])}) for t, c in cik.items()
                 if (bf.CACHE/f"CIK{c:010d}.json").exists()], chunksize=5) for r in l]
    df = pd.DataFrame(filas).sort_values(["ticker", "date"])
    df.to_parquet(D/"fundamentals.parquet"); print("fund", df.shape)

# ---------- panel ----------
def entorno(corte=None, fund=None):
    """Funciones v2 (price_chars, add_fundamentals, rank_gauss, transform, target_weights) con datos v3."""
    close = pd.read_parquet(D/"adj.parquet"); vol = pd.read_parquet(D/"volume.parquet")
    px = pd.read_parquet(D/"close.parquet")
    if corte is not None:
        close, vol, px = (x.loc[:corte] for x in (close, vol, px))
    spy = close.pop("SPY")
    sec = pd.read_csv(ROOT/"data"/"darwinex_zero_por_sector_2026-12-14.csv")
    sm = dict(zip(sec.ticker, sec.sector_gics))
    tk = [t for t in close.columns if t in sm]
    close, vol, px = close[tk], vol[tk], px[tk]
    rets, sr = close.pct_change(fill_method=None), spy.pct_change(fill_method=None)
    vm = sr.rolling(252).var(); beta = rets.rolling(252).cov(sr).div(vm, axis=0)
    rv = rets.rolling(252).var() - beta**2*vm.values[:, None]
    if fund is None:
        fund = pd.read_parquet(D/"fundamentals.parquet")
    fund = fund.copy(); fund["date"] = pd.to_datetime(fund["date"]).astype("datetime64[ns]")
    ns = dict(np=np, pd=pd, stats=stats, close=close, rets=rets, tickers=tk, sector_map=sm, raw=px,
              beta_df=beta, resid_vol_df=np.sqrt(rv.clip(lower=0))*np.sqrt(252),
              down_vol_df=np.sqrt((rets.clip(upper=0)**2).rolling(252).mean())*np.sqrt(252),
              roll_max252=close.rolling(252).max(), adv21=(close*vol).rolling(21).mean(),
              fund=fund.sort_values("date"), FACTORS=FACTORS, PRIOR_W=PRIOR_W, ALL_CHARS=CHARS, spy=spy)
    arbol = ast.parse((V2/"scripts"/"analysis.py").read_text())
    quiero = {"price_chars", "add_fundamentals", "rank_gauss", "transform", "target_weights", "week_ends", "month_ends"}
    nodos = [n for n in arbol.body if isinstance(n, ast.FunctionDef) and n.name in quiero]
    assert {n.name for n in nodos} == quiero
    exec(compile(ast.Module(nodos, []), "analysis_v2", "exec"), ns)
    return ns

def build_chars(df, sm):
    df = df.copy(); df["sector"] = df.ticker.map(sm)
    # acciones reales a la fecha de la senal x precio realmente cotizado ese dia
    spl = splits_dict(); tr = reales(spl); aj = np.ones(len(df))
    for t, ix in df.groupby("ticker").indices.items():
        d, c = df.date.values[ix], df.corte_acc.values[ix].astype("datetime64[ns]")
        for (f, a), (_, b) in zip(spl.get(t, []), tr.get(t, [])):
            f = np.datetime64(f)
            aj[ix] *= np.where(f > d, a, 1.0)*np.where((f > c) & (f <= d), b, 1.0)
    df["mktcap"] = df.acc*df.raw_close*aj
    df["log_mktcap"] = np.log(df.mktcap.where(df.mktcap > 0))
    g = df.groupby(["date", "sector"])["mom12_1"]; m, n = g.transform("mean"), g.transform("count")
    df["resid_mom"] = df.mom12_1 - (m*n - df.mom12_1)/(n-1)
    df["ey"] = df.net_income_ttm.where(df.net_income_ttm > 0)/df.mktcap
    df["cfy"] = df.ocf_ttm/df.mktcap; df["bm"] = df.equity/df.mktcap; df["sp"] = df.revenue_ttm/df.mktcap
    ev = df.mktcap + df.debt_total.fillna(0) - df.cash.fillna(0)
    df["ebitda_ev"] = (df.op_income_ttm + df.depr_ttm.fillna(0))/ev.where(ev > 0)
    df["payout_yield"] = (df.dividends_ttm.fillna(0) + df.buybacks_ttm.fillna(0))/df.mktcap
    df["gp_assets"] = df.gross_profit_ttm/df.assets; df["op_assets"] = df.op_income_ttm/df.assets
    df["roe"] = df.net_income_ttm/df.equity.where(df.equity > 0)
    df["fcf_margin"] = (df.ocf_ttm - df.capex_ttm)/df.revenue_ttm.where(df.revenue_ttm > 0)
    df["accruals"] = (df.net_income_ttm - df.ocf_ttm)/df.assets
    df["leverage"] = df.assets/df.equity.where(df.equity > 0)
    df["asset_growth"] = df.assets/df.assets_1y - 1
    df["share_issuance"] = df.acc/df.acc_1y.where(df.acc_1y > 0) - 1
    df["debt_issuance"] = (df.debt_total - df.debt_total_1y)/df.assets
    df.loc[df.ticker.isin(EXCLUIDOS), CHARS + ["mktcap", "log_mktcap"]] = np.nan
    return df.replace([np.inf, -np.inf], np.nan)

def panel(ns, fechas):
    return ns["transform"](build_chars(ns["add_fundamentals"](ns["price_chars"](fechas)), ns["sector_map"]))

def semanas(ns):
    w = pd.DatetimeIndex(ns["week_ends"](ns["close"].index))
    # la ultima senal necesita una sesion posterior para ejecutarse
    return w[(w >= "2012-01-01") & (w < FIN_DATE)].sort_values()

def etapa_panel():
    ns = entorno(); p = panel(ns, semanas(ns)); p.to_parquet(D/"panel_weekly.parquet"); print("panel", p.shape)
    me = pd.DatetimeIndex(ns["month_ends"](ns["close"].index)); me = me[(me >= "2011-12-01") & (me < "2026-12-01")]
    q = build_chars(ns["add_fundamentals"](ns["price_chars"](me)), ns["sector_map"]); q.to_parquet(D/"panel_monthly_raw.parquet")

# ---------- cartera ----------
def neutraliza(w, opera, sec, b):
    """Ajuste de norma minima sobre los valores que ya se negocian: sector y beta a cero."""
    idx = np.flatnonzero(opera)
    if len(idx) == 0:
        return w
    S = np.unique(sec)
    A = np.vstack([(sec == s).astype(float) for s in S] + [b])
    x = np.linalg.lstsq(A[:, idx], -(A @ w), rcond=1e-8)[0]
    w = w.copy(); w[idx] += x
    return w

def simula(ns, p):
    tk = ns["tickers"]; C = ns["close"]; sec = np.array([ns["sector_map"][t] for t in tk])
    spl = splits_dict()
    real = ns["raw"].copy()                     # precio realmente cotizado en cada fecha
    for t in tk:
        for f, r in spl.get(t, []):
            real.loc[real.index < f, t] *= r
    fechas = sorted(p.date.unique()); g = dict(list(p.groupby("date")))
    pos = C.index.get_indexer(fechas) + 1       # ejecucion: cierre siguiente
    V = C.ffill().values; W = np.zeros(len(tk)); H = []; pesos = {}
    for k, d in enumerate(fechas):
        i = pos[k]; j = pos[k+1] if k+1 < len(pos) else len(C)-1
        if j <= i:
            break
        x = g[d].set_index("ticker").reindex(tk)
        act = x.composite.notna().values & np.isfinite(C.values[i-1]) & np.isfinite(C.values[i])
        b = x.beta.values.astype(float).copy()
        for s in np.unique(sec):
            m = sec == s; b[m] = np.where(np.isfinite(b[m]), b[m], np.nanmedian(b[m & act]))
        tgt = np.zeros(len(tk))
        tgt[act] = ns["target_weights"](x.composite.values[act], sec[act], betas=b[act], cap=CAP, gross=GROSS)
        opera = act & ((np.abs(tgt - W) > BAND) | (k == 0))
        new = np.where(opera, tgt, W); new[~act] = 0.0
        new = neutraliza(new, opera, sec, b)
        dw = new - W
        bps = np.clip(0.02/real.values[i]*1e4 + 6, None, 40); bps = np.where(np.isfinite(bps), bps, 40)
        r = np.nan_to_num(V[j]/V[i] - 1); dias = (C.index[j] - C.index[i]).days
        bruto, coste = float(new @ r), float(np.abs(dw) @ bps/1e4)
        base = dias/365*np.abs(new).sum()/2
        neto = bruto - coste - FIN*base
        H.append(dict(fecha=C.index[j], senal=d, bruto=bruto, coste=coste, base_fin=base, neto=neto,
                      rotacion=np.abs(dw).sum()/2, gross=np.abs(new).sum(), neta=new.sum(),
                      max_sector=max(abs(new[sec == s].sum()) for s in np.unique(sec)), beta=float(new @ b),
                      max_peso=np.abs(new).max(), n=int((new != 0).sum()), activos=int(act.sum()),
                      peso_sin_score=float(np.abs(new[~x.composite.notna().values]).sum())))
        pesos[d] = new
        W = new*(1+r)/(1+neto)
    return pd.DataFrame(H).set_index("fecha"), pd.DataFrame(pesos, index=tk).T

# ---------- controles ----------
def etapa_controles():
    ns = entorno(); p = pd.read_parquet(D/"panel_weekly.parquet"); m = pd.read_parquet(D/"panel_monthly_raw.parquet")
    R = {}
    R["1 mktcap<=0"] = int((p.mktcap <= 0).sum())
    f = pd.read_parquet(D/"fundamentals.parquet"); u = f[f.date == date(2026, 12, 11)].set_index("ticker")
    cap = p[p.date == p.date.max()].set_index("ticker").mktcap*ns["raw"].iloc[-1]/ns["raw"].loc[p.date.max()]
    cap = cap.drop(EXCLUIDOS, errors="ignore")
    q = (cap/pd.read_csv("/tmp/v/caps.csv", index_col=0).yahoo).dropna()
    R["2 dentro 10% Yahoo"] = (round(float((abs(q-1) <= .1).mean()), 3), len(q), q[abs(q-1) > .1].round(2).to_dict())
    s = m.sort_values(["ticker", "date"]); j = np.log(s.mktcap/s.groupby("ticker").mktcap.shift())
    sal = s[j.abs() > np.log(3)].assign(x=np.exp(j)); sal = sal.assign(a=s.groupby("ticker").acc.shift())
    R["3 saltos>3x"] = len(sal); print(sal[["ticker", "date", "x", "acc", "a", "fuente"]].to_string())
    sys.path.insert(0, "/home/claude"); import contraste_osap as co
    o, _ = co.descarga_osap(V2/"data"/"osap"); C = ns["close"]; me = sorted(m.date.unique())
    fwd = {a: (pd.Timestamp(b).to_period("M"), C.loc[b]/C.loc[a]-1) for a, b in zip(me[:-1], me[1:])}
    for c, sg, n in (("ey", 1, "EP"), ("leverage", -1, "BookLeverage")):
        R["4 OSAP "+c] = [round(float(v), 2) for v in co.correlacion(co.long_short(m, c, sg, fwd), o[n])]
    h, w = simula(ns, p)
    h.drop(columns=["bruto", "neto"]).to_parquet(D/"control_exposicion.parquet")
    R["5 peso sin score"] = float(h.peso_sin_score.max())
    R["6 semanas neutrales"] = round(float(((h.max_sector <= .005) & (h.beta.abs() <= .02)).mean()), 4)
    R["  max sector/beta"] = (float(h.max_sector.max()), float(h.beta.abs().max()))
    R["  gross medio/min/max, peso max, n medio"] = [round(float(v), 4) for v in (h.gross.mean(), h.gross.min(), h.gross.max(), h.max_peso.max(), h.n.mean())]
    R["  cobertura score por anio"] = {int(y): round(float(v), 3) for y, v in (h.activos/[C.loc[d].notna().sum() for d in h.senal]).groupby(h.senal.dt.year.values).mean().items()}
    # 7 informacion futura: recalculo completo con datos truncados
    cik = json.loads((V2/"data"/"ticker_cik.json").read_text())["mapping"]; spl = splits_dict()
    fs = sorted(p.date.unique()); prueba = [pd.Timestamp(fs[i]) for i in np.linspace(5, len(fs)-1, 12).astype(int)]
    fotos = pd.to_datetime(sorted(f.date.unique())); trozos = {}
    for d in prueba: trozos[d] = []
    for t, c in cik.items():
        if not (bf.CACHE/f"CIK{c:010d}.json").exists(): continue
        F = prepara(t, c, spl)
        for d in prueba:
            e = max(x for x in fotos if x <= d).date()
            T = {k: [x for x in v if x[1] <= d.date()] for k, v in F.items()}  # depuracion causal por construccion
            trozos[d].append(foto(T, t, spl, e))
    peor = 0
    for d in prueba:
        a = panel(entorno(d, pd.DataFrame(trozos[d])), pd.DatetimeIndex([d])).set_index("ticker").composite
        b = p[p.date == d].set_index("ticker").composite
        assert (a.notna() == b.reindex(a.index).notna()).all(), d
        peor = max(peor, float((a-b).abs().max()))
    R["7 dif. maxima de score con datos truncados"] = peor
    print(json.dumps(R, indent=1, ensure_ascii=False, default=str)); (OUT/"controles.json").write_text(json.dumps(R, indent=1, ensure_ascii=False, default=str))

if __name__ == "__main__":
    {"fund": etapa_fund, "panel": etapa_panel, "controles": etapa_controles}[sys.argv[1]]()
