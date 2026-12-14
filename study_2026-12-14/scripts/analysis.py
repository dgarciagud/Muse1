"""Factor analysis + sector-neutral backtest + current proposal.
Universe: 665 Darwinex Zero tickers with Yahoo prices (K missing/delisted).
Signals: 6 factors, 27 characteristics (insiders omitted, declared).
Neutralisation: demean within GICS level-1 sector + residualise size
(value also vs 1m reversal). Weights: sector dollar-neutral, gross=2, cap 2%.
"""
import json
from pathlib import Path
import numpy as np
import pandas as pd
import polars as pl
from scipy import stats

ROOT = Path(__file__).resolve().parents[2]
STUDY = Path(__file__).resolve().parents[1]
OUT = STUDY/"output"; OUT.mkdir(exist_ok=True)
YF = Path.home()/"workspace"/"your_files"

sectors = pd.read_csv(ROOT/"data"/"darwinex_zero_por_sector_2026-12-14.csv")
sector_map = dict(zip(sectors.ticker, sectors.sector_gics))
name_map = dict(zip(sectors.ticker, sectors.nombre))
gics2 = pd.read_csv(ROOT/"data"/"darwinex_zero_gics_nivel2_2026-12-14.csv")
gics2_map = dict(zip(gics2.ticker, gics2.grupo_industrial_gics))

prices = pl.read_parquet(STUDY/"data"/"prices_daily_2014_2026-12-11.parquet").to_pandas()
prices["date"] = pd.to_datetime(prices["timestamp"]).dt.tz_localize(None).dt.normalize()
close = prices.pivot(index="date", columns="symbol", values="close").sort_index()
volume = prices.pivot(index="date", columns="symbol", values="volume").sort_index()
spy = close.pop("SPY")
tickers = [t for t in close.columns if t in sector_map]
close, volume = close[tickers], volume[tickers]
raw = pd.read_parquet(STUDY/"data"/"raw_close_daily.parquet")
raw.index = pd.to_datetime(raw.index)
raw = raw.reindex(close.index)[tickers]
rets = close.pct_change()
spy_ret = spy.pct_change()
print("close", close.shape, close.index.min(), close.index.max())

# rolling beta / residual vol vs SPY (252d)
cov = rets.rolling(252).cov(spy_ret)
var_m = spy_ret.rolling(252).var()
beta_df = cov.div(var_m, axis=0)
resid_var = rets.rolling(252).var() - beta_df**2 * var_m.values[:, None]
resid_vol_df = np.sqrt(resid_var.clip(lower=0)) * np.sqrt(252)
down_vol_df = np.sqrt((rets.clip(upper=0)**2).rolling(252).mean()) * np.sqrt(252)
roll_max252 = close.rolling(252).max()
adv21 = (close*volume).rolling(21).mean()

fund = pd.read_parquet(STUDY/"data"/"fundamentals_snapshots_monthly.parquet")
fund["date"] = pd.to_datetime(fund["date"]).astype("datetime64[ns]")
fund = fund.sort_values("date")

# ---------- signal dates ----------
def month_ends(idx):
    s = pd.Series(idx, index=idx)
    return s.groupby([idx.year, idx.month]).max().values

def week_ends(idx):
    iso = idx.isocalendar()
    s = pd.Series(idx, index=idx)
    return s.groupby([iso.year.values, iso.week.values]).max().values

ME = pd.DatetimeIndex(month_ends(close.index))
ME = ME[(ME >= "2015-12-01") & (ME <= "2026-11-30")]
WE = pd.DatetimeIndex(week_ends(close.index))
WE = WE[(WE >= "2016-01-01") & (WE <= "2026-12-11")]
CUR = pd.Timestamp("2026-12-11")

def price_chars(dates):
    """Characteristic panel (long) at given signal dates, price-based only."""
    pos = {d: close.index.get_loc(d) for d in dates}
    rows = {}
    C = close.values; R = rets.values
    for d in dates:
        i = pos[d]
        def ratio(a, b):
            return C[i-a]/C[i-b] - 1 if i-b >= 0 else np.full(len(tickers), np.nan)
        mom12 = ratio(21, 273); mom6 = ratio(21, 147); rev1m = ratio(0, 21)
        last21 = R[i-20:i+1]
        max5 = np.nanmean(np.partition(np.nan_to_num(last21, nan=-9), -5, axis=0)[-5:], axis=0)
        rows[d] = pd.DataFrame({
            "ticker": tickers, "date": d,
            "mom12_1": mom12, "mom6_1": mom6, "rev1m": rev1m,
            "dist52": C[i]/roll_max252.values[i],
            "beta": beta_df.values[i], "resid_vol": resid_vol_df.values[i],
            "down_vol": down_vol_df.values[i], "max5": max5,
            "adv21": adv21.values[i], "adj_close": C[i],
            "raw_close": raw.values[i],
        })
    return pd.concat(rows.values(), ignore_index=True)

def add_fundamentals(panel):
    panel = panel.sort_values("date")
    panel["date"] = pd.to_datetime(panel["date"]).astype("datetime64[ns]")
    merged = pd.merge_asof(panel, fund, on="date", by="ticker",
                           direction="backward", allow_exact_matches=True)
    return merged

def build_chars(df):
    df = df.copy()
    df["sector"] = df.ticker.map(sector_map)
    df["shares_for_mktcap"] = df.shares_out.fillna(df.shares_diluted_q)
    df["mktcap"] = df.shares_for_mktcap * df.raw_close
    df["log_mktcap"] = np.log(df.mktcap.where(df.mktcap > 0))
    df["log_adv"] = np.log(df.adv21.where(df.adv21 > 0))
    # sector momentum / residual momentum
    sec_mom = df.groupby(["date", "sector"])["mom12_1"].transform("mean")
    cnt = df.groupby(["date", "sector"])["mom12_1"].transform("count")
    df["sector_mom"] = sec_mom
    df["resid_mom"] = df.mom12_1 - (sec_mom*cnt - df.mom12_1)/(cnt-1)
    # value
    df["ey"] = df.net_income_ttm/df.mktcap
    df["cfy"] = df.ocf_ttm/df.mktcap
    df["bm"] = df.equity/df.mktcap
    df["sp"] = df.revenue_ttm/df.mktcap
    ev = df.mktcap + df.debt_total.fillna(0) - df.cash.fillna(0)
    df["ebitda_ev"] = (df.op_income_ttm + df.depr_ttm.fillna(0))/ev.where(ev > 0)
    # quality
    df["gp_assets"] = df.gross_profit_ttm/df.assets
    df["op_assets"] = df.op_income_ttm/df.assets
    df["roe"] = df.net_income_ttm/df.equity.where(df.equity > 0)
    df["fcf_margin"] = (df.ocf_ttm - df.capex_ttm)/df.revenue_ttm.where(df.revenue_ttm > 0)
    df["accruals"] = (df.net_income_ttm - df.ocf_ttm)/df.assets
    df["leverage"] = df.debt_total/df.assets
    # investment / issuance
    df["asset_growth"] = df.assets/df.assets_1y - 1
    share_ratio = df.shares_out/df.shares_1y
    df["share_issuance"] = (share_ratio - 1).where(share_ratio.between(0.55, 1.8))
    df["debt_issuance"] = (df.debt_total - df.debt_total_1y)/df.assets
    payout = df.dividends_ttm.fillna(0) + df.buybacks_ttm.fillna(0)
    df["payout_yield"] = payout/df.mktcap
    return df

FACTORS = {
    "momentum": [("resid_mom", 1), ("mom6_1", 1), ("dist52", 1)],
    "value": [("ey", 1), ("cfy", 1), ("bm", 1), ("sp", 1), ("ebitda_ev", 1)],
    "quality": [("gp_assets", 1), ("op_assets", 1), ("roe", 1), ("fcf_margin", 1),
                ("accruals", -1), ("leverage", -1)],
    "investment": [("asset_growth", -1), ("capex_dev", -1), ("share_issuance", -1),
                   ("debt_issuance", -1), ("payout_yield", 1)],
    "low_risk": [("resid_vol", -1), ("beta", -1), ("down_vol", -1), ("max5", -1)],
    "fund_momentum": [("sue", 1), ("rev_accel", 1), ("margin_change", 1)],
}
PRIOR_W = {"momentum": 0.25, "value": 0.20, "quality": 0.20,
           "investment": 0.10, "low_risk": 0.10, "fund_momentum": 0.15}
ALL_CHARS = sorted({c for v in FACTORS.values() for c, _ in v})

def rank_gauss(s):
    r = s.rank(pct=True)
    return pd.Series(stats.norm.ppf(r.clip(0.001, 0.999)), index=s.index)

def transform(df):
    """Winsorise 1/99, rank-gauss, sector-demean, residualise size
    (value chars also vs rev1m). Returns df with z_<char> and factor scores."""
    df = df.copy()
    for c in ALL_CHARS + ["rev1m", "log_mktcap"]:
        lo = df.groupby("date")[c].transform(lambda x: x.quantile(0.01))
        hi = df.groupby("date")[c].transform(lambda x: x.quantile(0.99))
        df[c+"_w"] = df[c].clip(lo, hi)
        df["z_"+c] = df.groupby("date")[c+"_w"].transform(rank_gauss)
        df.loc[df[c].isna(), "z_"+c] = np.nan
    # controls z
    for c in ["rev1m", "log_mktcap"]:
        df["z_"+c] = df.groupby("date")["z_"+c].transform(lambda x: x - x.mean())
    value_chars = {c for c, _ in FACTORS["value"]}
    for c in ALL_CHARS:
        z = df["z_"+c]
        z = z - df.groupby(["date", "sector"])["z_"+c].transform("mean")
        # residualise vs size (and rev1m for value), per date OLS
        controls = ["z_log_mktcap"] + (["z_rev1m"] if c in value_chars else [])
        out = pd.Series(np.nan, index=df.index)
        tmp = pd.DataFrame({"z": z, **{k: df[k] for k in controls}, "date": df.date})
        for d, g in tmp.groupby("date"):
            m = g["z"].notna() & g[controls].notna().all(axis=1)
            if m.sum() > 50:
                X = np.column_stack([np.ones(m.sum())] + [g.loc[m, k].values for k in controls])
                coef, *_ = np.linalg.lstsq(X, g.loc[m, "z"].values, rcond=None)
                out.loc[g.index[m]] = g.loc[m, "z"].values - X @ coef
        df["z_"+c] = out
        df["z_"+c] = df.groupby("date")["z_"+c].transform(
            lambda x: (x - x.mean())/x.std(ddof=0))
    for fname, chars in FACTORS.items():
        zs = pd.DataFrame({c: df["z_"+c]*sign for c, sign in chars})
        n_present = zs.notna().sum(axis=1)
        need = int(np.ceil(len(chars)/2))
        score = zs.mean(axis=1, skipna=True).where(n_present >= need)
        df["f_"+fname] = score
        df["f_"+fname] = df.groupby("date")["f_"+fname].transform(
            lambda x: (x - x.mean())/x.std(ddof=0))
    comp = sum(df["f_"+f].fillna(0)*w for f, w in PRIOR_W.items())
    wsum = sum(df["f_"+f].notna()*w for f, w in PRIOR_W.items())
    df["composite"] = (comp/wsum).where(wsum >= 0.6)
    df["composite"] = df.groupby("date")["composite"].transform(
        lambda x: (x - x.mean())/x.std(ddof=0))
    return df

# ---------- monthly panel ----------
print("building monthly panel...", flush=True)
monthly = transform(build_chars(add_fundamentals(price_chars(ME))))
monthly.to_parquet(STUDY/"data"/"panel_monthly_factors.parquet")
print("monthly", monthly.shape, monthly.date.min(), monthly.date.max())

# forward returns
fwd = {}
for d in ME:
    i = close.index.get_loc(d)
    nxt = ME[ME > d]
    if len(nxt):
        j = close.index.get_loc(nxt[0])
        fwd[d] = close.values[j]/close.values[i] - 1
fwd_df = pd.DataFrame(fwd, index=tickers).T
monthly["fwd_ret_1m"] = [fwd_df.loc[d, t] if d in fwd_df.index else np.nan
                         for d, t in zip(monthly.date, monthly.ticker)]

def hac_t(x, lag=3):
    x = np.asarray(x, dtype=float); x = x[~np.isnan(x)]
    n = len(x); mu = x.mean(); e = x - mu
    var = np.sum(e**2)/n
    for l in range(1, lag+1):
        var += 2*(1-l/(lag+1))*np.sum(e[l:]*e[:-l])/n
    se = np.sqrt(var/n)
    return mu, mu/se if se > 0 else np.nan, n

def ic_series(df, score_col, ret_col="fwd_ret_1m"):
    ics = {}
    for d, g in df.groupby("date"):
        m = g[score_col].notna() & g[ret_col].notna()
        if m.sum() > 100:
            ics[d] = stats.spearmanr(g.loc[m, score_col], g.loc[m, ret_col]).statistic
    return pd.Series(ics).sort_index()

ic_rows = []
for f in list(FACTORS) + ["composite"]:
    ics = ic_series(monthly, "f_"+f if f != "composite" else "composite")
    mu, t, n = hac_t(ics.values)
    ic_rows.append({"factor": f, "ic_mean": mu, "ic_t_hac": t, "n_months": n,
                    "hit_rate": (ics > 0).mean(), "ic_std": ics.std()})
    ics.to_csv(OUT/f"ic_{f}.csv")
ic_table = pd.DataFrame(ic_rows)
print(ic_table)
ic_table.to_csv(OUT/"ic_table.csv", index=False)

# characteristic ICs (descriptive)
char_ic = []
for c in ALL_CHARS:
    sign = [s for v in FACTORS.values() for cc, s in v if cc == c][0]
    ics = ic_series(monthly.assign(tmp=monthly["z_"+c]*sign), "tmp")
    mu, t, n = hac_t(ics.values)
    cov = monthly.groupby("date")["z_"+c].apply(lambda x: x.notna().mean()).mean()
    char_ic.append({"characteristic": c, "sign": sign, "ic_mean_signed": mu,
                    "ic_t_hac": t, "coverage": cov})
char_ic = pd.DataFrame(char_ic).sort_values("ic_mean_signed", ascending=False)
print(char_ic)
char_ic.to_csv(OUT/"characteristic_ic.csv", index=False)

# decay: incremental IC by horizon tranche from month-end signals
tranches = {"semana_1": (0, 5), "semana_2": (5, 10), "semanas_3_4": (10, 21),
            "semanas_5_8": (21, 42), "semanas_9_13": (42, 63)}
decay_rows = []
for f in list(FACTORS) + ["composite"]:
    col = "f_"+f if f != "composite" else "composite"
    for tname, (a, b) in tranches.items():
        ics = []
        for d, g in monthly.groupby("date"):
            i = close.index.get_loc(d)
            if i+b >= len(close):
                continue
            r = close.values[i+b]/close.values[i+a] - 1
            gg = g.set_index("ticker").reindex(tickers)
            m = gg[col].notna().values & ~np.isnan(r)
            if m.sum() > 100:
                ics.append(stats.spearmanr(gg[col].values[m], r[m]).statistic)
        mu, t, n = hac_t(np.array(ics), lag=2)
        # normalise per week: divide by sqrt(tranche weeks)
        weeks = (b-a)/5
        decay_rows.append({"factor": f, "tranche": tname, "ic_incremental": mu,
                           "ic_per_week": mu/np.sqrt(weeks), "t_hac": t, "n": n})
decay = pd.DataFrame(decay_rows)
print(decay.pivot(index="factor", columns="tranche", values="ic_per_week"))
decay.to_csv(OUT/"ic_decay.csv", index=False)

# factor score correlations (average monthly cross-sectional)
corr_mats = []
for d, g in monthly.groupby("date"):
    corr_mats.append(g[["f_"+f for f in FACTORS]].corr().values)
corr_avg = pd.DataFrame(np.nanmean(corr_mats, axis=0),
                        index=list(FACTORS), columns=list(FACTORS))
print(corr_avg.round(2))
corr_avg.to_csv(OUT/"factor_correlations.csv")

# ---------- weights ----------
def target_weights(scores, sectors_arr, betas=None, cap=0.02, gross=2.0):
    """Sector dollar-neutral + beta-neutral weights ∝ clipped score, capped.
    Beta projection uses sector-demeaned beta so sector neutrality is preserved."""
    w = np.clip(np.nan_to_num(scores, nan=0.0).astype(float), -2, 2)
    if betas is not None:
        b = np.array(betas, dtype=float)
        for s in np.unique(sectors_arr):
            m = sectors_arr == s
            med = np.nanmedian(b[m]) if np.isfinite(b[m]).any() else 1.0
            b[m] = np.where(np.isfinite(b[m]), b[m], med)
            b[m] -= b[m].mean()
    else:
        b = None
    for _ in range(100):
        for s in np.unique(sectors_arr):
            m = sectors_arr == s
            if m.sum() > 1:
                w[m] -= w[m].mean()
        if b is not None and np.dot(b, b) > 0:
            w = w - b*(np.dot(w, b)/np.dot(b, b))
        g = np.abs(w).sum()
        if g == 0:
            break
        w = w/g*gross
        w = np.clip(w, -cap, cap)
    for s in np.unique(sectors_arr):
        m = sectors_arr == s
        if m.sum() > 1:
            w[m] -= w[m].mean()
    if b is not None and np.dot(b, b) > 0:
        w = w - b*(np.dot(w, b)/np.dot(b, b))
    g = np.abs(w).sum()
    if g > 0:
        w = w/g*gross
    return w

sec_arr = np.array([sector_map[t] for t in tickers])

def weights_panel(df, score_col):
    out = {}
    for d, g in df.groupby("date"):
        gg = g.set_index("ticker").reindex(tickers)
        out[d] = target_weights(gg[score_col].values, sec_arr, betas=gg["beta"].values)
    return pd.DataFrame(out, index=tickers).T

# ---------- weekly panel for backtest with band ----------
print("building weekly panel...", flush=True)
weekly = transform(build_chars(add_fundamentals(price_chars(WE))))
weekly.to_parquet(STUDY/"data"/"panel_weekly_factors.parquet")
print("weekly", weekly.shape)

# cost per name (bps of traded notional): commission 0.02/share + 6bp spread/slippage
raw_cur = raw.loc[CUR].reindex(tickers)
cost_bps = (0.02/raw_cur*1e4 + 6).clip(upper=40)
print("cost bps median", cost_bps.median(), "mean", cost_bps.mean())

def backtest(target_w, band=0.0, financing_annual=0.015):
    """target_w: DataFrame dates x tickers. Trade at signal date close;
    hold to next signal date. Band: only trade names with |target-current|>band.
    Returns daily-ish period returns series and turnover."""
    dates = target_w.index
    w_cur = np.zeros(len(tickers))
    rets_p, turn, gross_hist = [], [], []
    for k, d in enumerate(dates[:-1]):
        i = close.index.get_loc(d); j = close.index.get_loc(dates[k+1])
        w_tgt = target_w.loc[d].values
        if band > 0:
            trade = np.abs(w_tgt - w_cur) > band
            w_new = np.where(trade, w_tgt, w_cur)
        else:
            w_new = w_tgt.copy()
        dw = w_new - w_cur
        cost = np.sum(np.abs(dw) * cost_bps.values/1e4)
        turn.append(np.abs(dw).sum()/2)
        r_assets = close.values[j]/close.values[i] - 1
        r_assets = np.nan_to_num(r_assets, nan=0.0)
        days = (dates[k+1]-d).days
        fin = financing_annual * days/365 * (np.abs(w_new).sum()/2)
        r_port = np.sum(w_new*r_assets) - cost - fin
        rets_p.append(r_port)
        gross_hist.append(np.abs(w_new).sum())
        # drift weights
        w_cur = w_new*(1+r_assets)/(1+r_port)
    idx = dates[1:]
    return pd.Series(rets_p, index=idx), pd.Series(turn, index=idx), np.mean(gross_hist)

def perf(r, freq_per_year):
    ann = r.mean()*freq_per_year
    vol = r.std(ddof=1)*np.sqrt(freq_per_year)
    sharpe = ann/vol if vol > 0 else np.nan
    eq = (1+r).cumprod()
    dd = (eq/eq.cummax()-1).min()
    return {"ann_return": ann, "ann_vol": vol, "sharpe": sharpe,
            "max_dd": dd, "hit_rate": (r > 0).mean(), "n_periods": len(r)}

trials = []
def log_trial(name, config, metrics):
    name = name + "_v2betaneutral"
    trials.append({"trial": name, "config": config, "metrics": metrics,
                   "date_run": "2026-12-14"})
    print(name, metrics)

results = {}
# sleeve monthly backtests
W_monthly = {f: weights_panel(monthly, "f_"+f) for f in FACTORS}
for f in FACTORS:
    r, turn, gross = backtest(W_monthly[f], band=0.0)
    m = perf(r, 12); m["turnover_monthly_1way"] = turn.mean(); m["gross"] = gross
    # beta vs SPY monthly
    spy_m = spy.reindex(ME).pct_change().reindex(r.index)
    m["beta_spy"] = np.polyfit(spy_m.fillna(0), r, 1)[0]
    results[f"sleeve_{f}"] = r
    log_trial(f"sleeve_{f}_monthly", {"rebalance": "monthly", "band": 0,
              "sector_neutral": "GICS1", "cap": 0.02, "gross": 2}, m)

# composite monthly
W_comp_m = weights_panel(monthly, "composite")
r, turn, gross = backtest(W_comp_m, band=0.0)
m = perf(r, 12); m["turnover_monthly_1way"] = turn.mean()
spy_m = spy.reindex(ME).pct_change().reindex(r.index)
m["beta_spy"] = np.polyfit(spy_m.fillna(0), r, 1)[0]
results["composite_monthly"] = r
log_trial("composite_monthly", {"rebalance": "monthly", "band": 0,
          "prior_weights": PRIOR_W}, m)

# composite weekly with band 0.25pp
W_comp_w = weights_panel(weekly, "composite")
r, turn, gross = backtest(W_comp_w, band=0.0025)
m = perf(r, 52); m["turnover_weekly_1way"] = turn.mean(); m["gross"] = gross
spy_w = spy.reindex(WE).pct_change().reindex(r.index)
m["beta_spy"] = np.polyfit(spy_w.fillna(0), r, 1)[0]
# monthly aggregation for DarwinIA-style stats
r_m = (1+r).groupby([r.index.year, r.index.month]).prod()-1
m["monthly_hit_rate"] = (r_m > 0).mean()
m["monthly_mean"] = r_m.mean(); m["monthly_std"] = r_m.std()
results["composite_weekly_band"] = r
log_trial("composite_weekly_band25bp", {"rebalance": "weekly", "band": 0.0025,
          "prior_weights": PRIOR_W}, m)

# price-only composite weekly band (momentum+low_risk renormalised)
weekly["price_only"] = (weekly.f_momentum.fillna(0)*0.25 + weekly.f_low_risk.fillna(0)*0.10)/0.35
W_po = weights_panel(weekly, "price_only")
r, turn, gross = backtest(W_po, band=0.0025)
m = perf(r, 52); m["turnover_weekly_1way"] = turn.mean()
results["price_only_weekly_band"] = r
log_trial("price_only_weekly_band25bp", {"rebalance": "weekly", "band": 0.0025,
          "factors": ["momentum", "low_risk"]}, m)

# gross (no costs/financing) composite weekly for attribution
r_gross, _, _ = backtest(W_comp_w, band=0.0025, financing_annual=0.0)
# note: cost still inside; recompute truly gross by zeroing cost_bps temporarily
saved = cost_bps.copy(); cost_bps[:] = 0
r_gross, _, _ = backtest(W_comp_w, band=0.0025, financing_annual=0.0)
cost_bps[:] = saved
results["composite_weekly_gross"] = r_gross
log_trial("composite_weekly_gross_nocost", {"note": "attribution only"}, perf(r_gross, 52))

with open(STUDY/"trials.jsonl", "a") as fh:
    for t in trials:
        fh.write(json.dumps(t, default=float)+"\n")
pd.DataFrame(results).to_parquet(OUT/"backtest_returns.parquet")
summary = pd.DataFrame([{"trial": t["trial"], **t["metrics"]} for t in trials])
summary.to_csv(OUT/"backtest_summary.csv", index=False)
print(summary)

# ---------- current proposal ----------
print("building current proposal...", flush=True)
cur_panel = transform(build_chars(add_fundamentals(price_chars(pd.DatetimeIndex([CUR])))))
cur = cur_panel.set_index("ticker").reindex(tickers)
w = target_weights(cur["composite"].values, sec_arr, betas=cur["beta"].values)
prop = pd.DataFrame({
    "ticker": tickers,
    "nombre": [name_map[t] for t in tickers],
    "sector_gics": sec_arr,
    "grupo_industrial_gics": [gics2_map.get(t) for t in tickers],
    "peso_objetivo": w,
    "score_composite": cur["composite"].values,
    **{f"score_{f}": cur["f_"+f].values for f in FACTORS},
    "beta": cur["beta"].values,
    "precio_raw_2026-12-11": raw_cur.values,
    "adv21_usd": cur["adv21"].values,
    "mktcap_usd": cur["mktcap"].values,
    "coste_implantacion_bps": cost_bps.values,
})
prop = prop.sort_values("peso_objetivo", ascending=False)
prop.to_csv(YF/"cartera_factorial_objetivo_2026-12-14.csv", index=False)
checks = {
    "sum_weights": float(prop.peso_objetivo.sum()),
    "gross": float(prop.peso_objetivo.abs().sum()),
    "long": float(prop.loc[prop.peso_objetivo > 0, "peso_objetivo"].sum()),
    "short": float(prop.loc[prop.peso_objetivo < 0, "peso_objetivo"].sum()),
    "n_long": int((prop.peso_objetivo > 0).sum()),
    "n_short": int((prop.peso_objetivo < 0).sum()),
    "max_abs_weight": float(prop.peso_objetivo.abs().max()),
    "sector_sums": prop.groupby("sector_gics").peso_objetivo.sum().to_dict(),
    "ex_ante_beta": float(np.nansum(prop.peso_objetivo*prop.beta.fillna(0))),
    "impl_cost_bps_nav": float(np.sum(np.abs(prop.peso_objetivo)*prop.coste_implantacion_bps)),
    "coverage_factors": {f: float(cur["f_"+f].notna().mean()) for f in FACTORS},
    "coverage_composite": float(cur["composite"].notna().mean()),
}
print(json.dumps(checks, indent=1, default=float))
(OUT/"proposal_checks.json").write_text(json.dumps(checks, indent=1, default=float))
cur_panel.to_parquet(STUDY/"data"/"panel_current_2026-12-11.parquet")
print("DONE")
