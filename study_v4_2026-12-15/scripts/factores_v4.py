"""Factores v4: 15 nuevos y 3 corregidos, segun el codigo de OSAP, con datos conocidos en cada fecha.
Etapas: precios | fund | panel | admision"""
import sys, json
from datetime import timedelta
from multiprocessing import Pool
from pathlib import Path
import numpy as np, pandas as pd
V4 = Path(__file__).resolve().parents[1]; ROOT = V4.parent; D, OUT = V4/"data", V4/"output"
sys.path.insert(0, str(ROOT/"study_v3_2026-12-15"/"scripts")); sys.path.insert(0, "/home/claude"); sys.path.insert(0, str(ROOT))
import v3; bf = v3.bf
MIN_FECHA = "2005-01-01"
I = dict(at=["Assets"], act=["AssetsCurrent"], lct=["LiabilitiesCurrent"],
    che1=["CashCashEquivalentsAndShortTermInvestments"],
    cash=["CashAndCashEquivalentsAtCarryingValue", "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents"],
    sti=["ShortTermInvestments", "MarketableSecuritiesCurrent", "AvailableForSaleSecuritiesCurrent"],
    dltt=["LongTermDebtNoncurrent", "LongTermDebtAndCapitalLeaseObligations", "LongTermDebt"],
    dcur=["DebtCurrent"], ltdc=["LongTermDebtCurrent"], stb=["ShortTermBorrowings", "CommercialPaper"],
    mib=["MinorityInterest"], ceq=["StockholdersEquity"], txp=["AccruedIncomeTaxesCurrent", "TaxesPayableCurrent"],
    rect=["AccountsReceivableNetCurrent", "ReceivablesNetCurrent"], invt=["InventoryNet"],
    aco=["PrepaidExpenseAndOtherAssetsCurrent", "OtherAssetsCurrent"], ppent=["PropertyPlantAndEquipmentNet"],
    gdwl=["Goodwill"], intg=["IntangibleAssetsNetExcludingGoodwill", "FiniteLivedIntangibleAssetsNet"],
    ap=["AccountsPayableCurrent", "AccountsPayableAndAccruedLiabilitiesCurrent"],
    lco=["AccruedLiabilitiesCurrent", "OtherLiabilitiesCurrent"], lo=["OtherLiabilitiesNoncurrent"])
F = dict(sale=["RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "SalesRevenueNet", "SalesRevenueGoodsNet",
               "RevenueFromContractWithCustomerIncludingAssessedTax"],
    ib=["NetIncomeLoss", "ProfitLoss"], gp=["GrossProfit"],
    cogs=["CostOfGoodsAndServicesSold", "CostOfRevenue", "CostOfGoodsSold"], txt=["IncomeTaxExpenseBenefit"],
    xint=["InterestExpense", "InterestExpenseNonoperating", "InterestExpenseDebt"],
    xsga=["SellingGeneralAndAdministrativeExpense", "GeneralAndAdministrativeExpense"])
Y = dict(fopt=["NetCashProvidedByUsedInOperatingActivities", "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations"],
    capx=["PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets"],
    dp=["DepreciationDepletionAndAmortization", "DepreciationAmortizationAndAccretionNet", "Depreciation"],
    dltis=["ProceedsFromIssuanceOfLongTermDebt", "ProceedsFromIssuanceOfDebt", "ProceedsFromIssuanceOfSeniorLongTermDebt",
           "ProceedsFromDebtNetOfIssuanceCosts", "ProceedsFromNotesPayable", "ProceedsFromLongTermLinesOfCredit"],
    dltr=["RepaymentsOfLongTermDebt", "RepaymentsOfDebt", "RepaymentsOfLongTermDebtAndCapitalSecurities",
          "RepaymentsOfSeniorDebt", "RepaymentsOfNotesPayable", "RepaymentsOfLongTermLinesOfCredit"],
    dlcch=["ProceedsFromRepaymentsOfShortTermDebt", "ProceedsFromRepaymentsOfCommercialPaper"],
    dnet=["ProceedsFromRepaymentsOfDebt"])

def lee(cik):
    from datetime import date
    u = json.loads((bf.CACHE/f"CIK{cik:010d}.json").read_text()).get("facts", {}).get("us-gaap", {})
    R = {}
    for g in (I, F, Y):
        for tags in g.values():
            for t in tags:
                L = [(date.fromisoformat(f["end"]), date.fromisoformat(f["filed"]),
                      date.fromisoformat(f["start"]) if "start" in f else None, f["val"])
                     for f in u.get(t, {}).get("units", {}).get("USD", []) if "end" in f and "filed" in f and f.get("val") is not None]
                if L: R[t] = [(e, fl, s, (e-s).days if s else None, float(v)) for e, fl, s, v in L]
    return R

def foto(R, corte):
    K = {t: [x for x in L if x[1] <= corte and x[0] <= corte] for t, L in R.items()}
    K = {t: L for t, L in K.items() if L}
    A = [x for x in K.get("Assets", []) if (corte-x[0]).days <= 400]
    r = {}
    if not A: return r
    E0 = max(x[0] for x in A); finales = [E0 - timedelta(days=365*k) for k in range(3)]
    def saldo(tags, E, tol):
        for t in tags:
            c = [x for x in K.get(t, []) if abs((x[0]-E).days) <= tol]
            if c:
                m = min(abs((x[0]-E).days) for x in c); return max((x for x in c if abs((x[0]-E).days) == m), key=lambda x: x[1])[4]
        return np.nan
    for n, tags in I.items():
        for k in (0, 1, 2): r[f"{n}{k}"] = saldo(tags, finales[k], 10 if k == 0 else 45)
    cache = {}
    def qs(t, y):
        if t not in cache: cache[t] = bf.quarters(K[t], corte, ytd=y)
        return cache[t]
    def flujo(tags, E, y):
        if "Revenues" in tags or "CostOfRevenue" in tags:     # etiquetas que cambian en 2018: serie trimestral unida
            u = {}
            for t in reversed([t for t in tags if t in K]): u.update(dict(qs(t, y)))
            q = sorted(u.items()); j = [i for i, (e, _) in enumerate(q) if abs((e-E).days) <= 45]
            if j:
                i = min(j, key=lambda i: abs((q[i][0]-E).days))
                if i >= 3 and 240 <= (q[i][0]-q[i-3][0]).days <= 310: return sum(v for _, v in q[i-3:i+1])
        for t in tags:
            if t not in K: continue
            q = qs(t, y); j = [i for i, (e, _) in enumerate(q) if abs((e-E).days) <= 45]
            if j:
                i = min(j, key=lambda i: abs((q[i][0]-E).days))
                if i >= 3 and 240 <= (q[i][0]-q[i-3][0]).days <= 310: return sum(v for _, v in q[i-3:i+1])
            a = [x for x in K[t] if x[3] is not None and 350 <= x[3] <= 380 and abs((x[0]-E).days) <= 100]
            if a:
                m = min(abs((x[0]-E).days) for x in a); return max((x for x in a if abs((x[0]-E).days) == m), key=lambda x: x[1])[4]
        return np.nan
    for g, y in ((F, False), (Y, True)):
        for n, tags in g.items():
            for k in (0, 1, 2, 3): r[f"{n}{k}"] = flujo(tags, E0 - timedelta(days=365*k), y)
    for k in (0, 1):                       # impuesto trimestral
        r[f"txtq{k}"] = np.nan
        if "IncomeTaxExpenseBenefit" in K:
            j = [(abs((e-finales[k]).days), v) for e, v in qs("IncomeTaxExpenseBenefit", False) if abs((e-finales[k]).days) <= 30]
            if j: r[f"txtq{k}"] = min(j)[1]
    return r

def _uno(a):
    t, c, fechas = a; R = lee(c); pres = sorted({x[1] for L in R.values() for x in L}); out = []; ult = None; f = {}
    for d in fechas:
        corte = d.date() - timedelta(days=1)
        if ult is None or any(ult < p <= corte for p in pres) or (corte-ult).days > 85:
            f = foto(R, corte); ult = corte
        out.append({"ticker": t, "date": d, **f})
    return out

def fechas_mes():
    p = pd.read_parquet(v3.D/"panel_monthly_raw.parquet", columns=["date"]); return sorted(p.date.unique())

def etapa_precios():
    import yfinance as yf, time
    tk = list(pd.read_parquet(v3.D/"adj.parquet").columns); sim = {("BRK-B" if t == "BRKb" else t): t for t in tk}
    P, falta = [], list(sim)
    for _ in range(4):
        ok = []
        for i in range(0, len(falta), 60):
            x = yf.download(falta[i:i+60], start=MIN_FECHA, end="2026-12-12", auto_adjust=False, progress=False)
            b = x["Close"].dropna(axis=1, how="all").columns; ok += list(b); P.append(x.loc[:, x.columns.get_level_values(1).isin(b)])
        falta = [t for t in falta if t not in set(ok)]
        if not falta: break
        time.sleep(20)
    if falta: sys.exit(f"faltan {falta}")
    x = pd.concat(P, axis=1)
    for c, n in (("Adj Close", "adj"), ("Close", "close"), ("Volume", "volume")):
        y = x[c].rename(columns=sim); y = y.loc[:, ~y.columns.duplicated()].sort_index(); y.index = pd.to_datetime(y.index).tz_localize(None).normalize()
        y.to_parquet(D/f"{n}_2005.parquet"); print(n, y.shape)

def etapa_fund():
    cik = json.loads((v3.V2/"data"/"ticker_cik.json").read_text())["mapping"]; fs = [pd.Timestamp(d) for d in fechas_mes()]
    L = [(t, c, fs) for t, c in cik.items() if (bf.CACHE/f"CIK{c:010d}.json").exists()]
    with Pool(2) as p: R = [r for l in p.imap_unordered(_uno, L, chunksize=4) for r in l]
    d = pd.DataFrame(R).sort_values(["ticker", "date"]); d.to_parquet(D/"fund_v4.parquet"); print("fund", d.shape)

def de_precio(C, PX, VOL, spy, fechas):
    """C ajustado, PX cierre, VOL volumen (diarios). Solo usa filas <= fecha."""
    mes = C.index.to_period("M"); fin = pd.Series(C.index, C.index).groupby(mes).max()
    Cm = C.loc[fin.values]; Cm.index = fin.index; Rm = Cm.pct_change(fill_method=None)
    r = C.pct_change(fill_method=None); rs = spy.pct_change(fill_method=None)
    Vm = VOL.where(VOL > 0).groupby(mes).sum(min_count=1)
    ill = (r.abs()/(PX*VOL)).replace([np.inf, -np.inf], np.nan).groupby(mes).mean()
    S = spy.loc[fin.values]; S.index = fin.index; Sm = S.pct_change()
    L = pd.DataFrame({k: rs.shift(k) for k in range(5)}); out = []
    for d in fechas:
        d = pd.Timestamp(d); m = d.to_period("M"); i = Cm.index.get_loc(m); x = pd.DataFrame(index=C.columns)
        x["LRreversal"] = Cm.iloc[i-13]/Cm.iloc[i-37] - 1 if i >= 37 else np.nan     # retornos t-36..t-13
        x["MomSeason"] = Rm.iloc[[i-k for k in (23, 35, 47, 59) if i-k >= 1]].mean() if i >= 24 else np.nan
        a = Rm.iloc[max(1, i-59):i+1]; b = Sm.iloc[max(1, i-59):i+1]; M = a.notna()
        e = a - a.mean(); bb = pd.DataFrame(np.where(M, b.values[:, None], np.nan), a.index, a.columns); bb = bb - bb.mean()
        x["Coskewness"] = ((e*bb**2).mean()/(np.sqrt((e**2).mean())*(bb**2).mean())).where(M.sum() >= 12)
        rr = r[r.index.to_period("M") == m] if False else r.loc[m.start_time:d]
        x["ReturnSkew"] = rr.skew().where(rr.notna().sum() >= 15)
        v = Vm.iloc[max(0, i-59):i+1]; t = pd.DataFrame(np.where(v.notna(), np.arange(len(v))[:, None], np.nan), v.index, v.columns)
        x["VolumeTrend"] = (((t-t.mean())*(v-v.mean())).sum()/((t-t.mean())**2).sum()/v.mean()).where(v.notna().sum() >= 30)
        q = ill.iloc[max(0, i-11):i+1]; x["Illiquidity"] = q.mean().where(q.notna().sum() == 12)
        # retraso: regresion diaria de 12 meses, estimada con datos hasta la fecha
        yy = r.loc[:d].iloc[-252:]; X = L.loc[yy.index]; g = X.notna().all(axis=1).values; X1 = np.column_stack([np.ones(g.sum()), X.values[g]]); Yv = yy.values[g]
        comp = np.isfinite(Yv).all(axis=0); B = np.full((6, Yv.shape[1]), np.nan)
        B[:, comp] = np.linalg.lstsq(X1, Yv[:, comp], rcond=None)[0]
        x["PriceDelaySlope"] = (B[2:]*np.arange(1, 5)[:, None]).sum(0)/B[1:].sum(0)
        x["date"] = d; out.append(x.rename_axis("ticker").reset_index())
    y = pd.concat(out)
    for c in ("VolumeTrend", "PriceDelaySlope"):
        g = y.groupby("date")[c]; y[c] = y[c].where(y[c].between(g.transform(lambda z: z.quantile(.01)), g.transform(lambda z: z.quantile(.99))))
    return y.replace([np.inf, -np.inf], np.nan)

def de_balance(f, base):
    """f: fotos EDGAR; base: panel v3 (sector, mktcap, acc, acc_1y, bm)."""
    x = f.merge(base[["ticker", "date", "sector", "acc", "acc_1y", "bm"]], on=["ticker", "date"], how="left")
    z = lambda c: x[c].fillna(0)
    for k in (0, 1, 2):
        x[f"che{k}"] = x[f"che1{k}"].fillna(x[f"cash{k}"] + z(f"sti{k}"))
        x[f"dlc{k}"] = x[f"dcur{k}"].fillna(z(f"ltdc{k}") + z(f"stb{k}"))
        x[f"tmp{k}"] = (z(f"rect{k}")+z(f"invt{k}")+z(f"aco{k}")+x[f"ppent{k}"]+z(f"gdwl{k}")+z(f"intg{k}")-z(f"ap{k}")-z(f"lco{k}")-z(f"lo{k}")).where(x[f"rect{k}"].notna() | x[f"invt{k}"].notna())
    pos = lambda s: s.where(s > 0); at0, at1 = pos(x.at0), pos(x.at1)
    x["NOA"] = (z("dltt0")+z("mib0")+x.ceq0-x.che0)/at1
    T = [x[f"sale{k}"]/((x[f"tmp{k}"]+x[f"tmp{k+1}"])/2) for k in (0, 1)]
    x["ChAssetTurnover"] = T[0].where(T[0] >= 0) - T[1].where(T[1] >= 0)
    iv = [x[f"capx{k}"]/pos(x[f"sale{k}"]) for k in range(3)]; m = pd.concat(iv, axis=1)
    x["Investment"] = (iv[0]/m.mean(axis=1)).where((m.notna().sum(axis=1) >= 2) & (x.sale0 >= 1e7))
    gr = lambda n: (x[f"{n}0"]/pos((x[f"{n}1"]+x[f"{n}2"])/2) - 1).fillna(x[f"{n}0"]/pos(x[f"{n}1"]) - 1)
    x["GrSaleToGrOverhead"] = gr("sale") - gr("xsga")
    nwc = [((x[f"act{k}"]-x[f"che{k}"])-(x[f"lct{k}"]-x[f"dlc{k}"]))/a for k, a in ((0, at0), (1, at1))]; x["ChNWC"] = nwc[0]-nwc[1]
    x["ChTax"] = (x.txtq0-x.txtq1)/at1
    x["PctAcc"] = (x.ib0-x.fopt0)/x.ib0.abs().where(x.ib0 != 0, .01)
    mayor = lambda s: (s.replace([np.inf, -np.inf], np.nan).fillna(np.inf) > 0).astype(int)
    menor = lambda s: (s.replace([np.inf, -np.inf], np.nan).fillna(np.inf) < 0).astype(int)
    eb = x.ib0+x.txt0+x.xint0; dl0, dl1 = x.dltt0, x.dltt1
    x["PS"] = (mayor(x.ib0)+mayor(x.fopt0)+mayor(x.ib0/at0-x.ib1/at1)+mayor(x.fopt0-x.ib0)+menor(dl0/at0-dl1/at1)
               +mayor(x.act0/x.lct0-x.act1/x.lct1)+mayor(eb/x.sale0-eb/x.sale1)+mayor(x.sale0/at0-x.sale1/at1)
               +((x.acc_1y-x.acc).fillna(np.inf) >= 0).astype(int)).astype(float)
    falta = x[["fopt0", "ib0", "at0", "dltt0", "sale0", "act0", "acc"]].isna().any(axis=1) | eb.isna()
    q = x.bm.where(x.bm > 0).groupby(x.date).rank(pct=True); x.loc[falta | ~(q > .8), "PS"] = np.nan
    fin = x.sector.isin(["Finanzas", "Inmobiliario"])
    x["GP"] = ((x.gp0.fillna(x.sale0-x.cogs0))/at0).where(~fin)
    x["Accruals"] = ((x.act0-x.act1)-(x.che0-x.che1)-((x.lct0-x.lct1)-(x.dlc0-x.dlc1)-(z("txp0")-z("txp1")))-x.dp0)/((at0+at1)/2)
    nd = (x.dltis0-x.dltr0).where(x.dltis0.notna() & x.dltr0.notna()); nd = nd.fillna(z("dltis0")-z("dltr0")).where(x.dltis0.notna() | x.dltr0.notna())+z("dlcch0")
    nd = nd.fillna(x.dnet0); s = nd/((at0+at1)/2); x["NetDebtFinance"] = s.where(s.abs() <= 1)
    return x[["ticker", "date"]+BAL].replace([np.inf, -np.inf], np.nan)
BAL = "NOA ChAssetTurnover Investment GrSaleToGrOverhead ChNWC ChTax PctAcc PS GP Accruals NetDebtFinance".split()
PRE = "LRreversal MomSeason Coskewness ReturnSkew VolumeTrend Illiquidity PriceDelaySlope".split()
VIEJOS = {"BM": "bm", "EP": "ey", "PayoutYield": "payout_yield", "RoE": "roe", "IdioVolAHT": "resid_vol", "Mom12m": "mom12_1",
          "High52": "dist52", "EarningsSurprise": "sue", "RevenueSurprise": "rev_accel", "AssetGrowth": "asset_growth", "grcapx3y": "capex_dev"}
SIGNO = {**{k: 1 for k in list(VIEJOS)+BAL+PRE}, **{k: -1 for k in "IdioVolAHT AssetGrowth grcapx3y NOA Investment ChNWC PctAcc Accruals NetDebtFinance LRreversal Coskewness ReturnSkew VolumeTrend".split()}}
TODOS = list(VIEJOS)+BAL+PRE

def arma(base, f, C, PX, VOL, spy, fechas):
    b = base[["ticker", "date", "sector", "beta", "mktcap", "log_mktcap"]+list(VIEJOS.values())].rename(columns={v: k for k, v in VIEJOS.items()})
    x = b.merge(de_balance(f, base), on=["ticker", "date"], how="left", validate="1:1").merge(de_precio(C, PX, VOL, spy, fechas), on=["ticker", "date"], how="left", validate="1:1")
    for k, s in SIGNO.items(): x[k] = s*x[k]
    x.loc[x.ticker.isin(v3.EXCLUIDOS), TODOS] = np.nan; return x

def precios():
    C, PX, VOL = (pd.read_parquet(D/f"{n}_2005.parquet") for n in ("adj", "close", "volume")); spy = C["SPY"]
    tk = [t for t in pd.read_parquet(v3.D/"panel_monthly_raw.parquet", columns=["ticker"]).ticker.unique()]
    return C[tk], PX[tk], VOL[tk], spy

def etapa_panel():
    base = pd.read_parquet(v3.D/"panel_monthly_raw.parquet"); x = arma(base, pd.read_parquet(D/"fund_v4.parquet"), *precios(), fechas_mes())
    x.to_parquet(D/"panel_v4.parquet"); print("panel", x.shape); y = x[x.mktcap.notna()]
    print((y.groupby(y.date.dt.year)[BAL+PRE].agg(lambda s: s.notna().mean())).loc[[2011, 2012, 2014, 2018, 2022, 2026]].T.round(2).to_string())

def etapa_admision():
    import contraste_osap as co
    x = pd.read_parquet(D/"panel_v4.parquet"); _, g = co.descarga_osap(v3.V2/"data"/"osap"); C = pd.read_parquet(v3.D/"adj.parquet"); fs = fechas_mes()
    fwd = {a: (pd.Timestamp(b).to_period("M"), C.loc[b]/C.loc[a]-1) for a, b in zip(fs[:-1], fs[1:])}; R = []
    for k in TODOS:
        co.MIN_NOMBRES = 60 if k == "PS" else 100
        c, lo, hi, n = co.correlacion(co.long_short(x, k, 1, fwd), pd.to_numeric(g[k], errors="coerce"))
        R.append((k, k in VIEJOS, c, lo, hi, n, bool(n >= 60 and c >= .5)))
    r = pd.DataFrame(R, columns="factor previo corr lo hi meses admitido".split()); r.to_csv(OUT/"admision.csv", index=False)
    print(r.round(2).to_string(index=False)); print("admitidos", r.admitido.sum())

if __name__ == "__main__": {"precios": etapa_precios, "fund": etapa_fund, "panel": etapa_panel, "admision": etapa_admision}[sys.argv[1]]()
