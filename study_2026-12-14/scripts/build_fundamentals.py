"""Point-in-time fundamental snapshots from EDGAR companyfacts.

Snapshot dates: month-ends 2015-12 .. 2026-11 plus 2026-12-11 (current).
Rule: fact usable if filed <= snapshot - 1 day (filed+1 embargo).
TTM flows: sum of 4 most recent ~quarter facts (duration 60-120d), latest
vintage per period-end. Cash-flow items reported YTD: derive quarters by
differencing cumulative facts sharing the same start date, then TTM.
Instant items: most recent period-end, latest vintage.
No frames used.
"""
import json
from datetime import date, timedelta
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
STUDY = Path(__file__).resolve().parents[1]
CACHE = STUDY/"data"/"edgar_companyfacts"

TAG_GROUPS = {  # logical name -> ordered tag alternatives (us-gaap unless dei:)
    "assets": ["Assets"],
    "equity": ["StockholdersEquity",
               "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"],
    "cash": ["CashAndCashEquivalentsAtCarryingValue",
             "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents"],
    "debt_lt": ["LongTermDebtNoncurrent", "LongTermDebt"],
    "debt_curr": ["LongTermDebtCurrent", "DebtCurrent", "ShortTermBorrowings"],
    "net_income": ["NetIncomeLoss", "ProfitLoss"],
    "revenue": ["RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues",
                "SalesRevenueNet"],
    "op_income": ["OperatingIncomeLoss"],
    "gross_profit": ["GrossProfit"],
    "ocf": ["NetCashProvidedByUsedInOperatingActivities",
            "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations"],
    "capex": ["PaymentsToAcquirePropertyPlantAndEquipment",
              "PaymentsToAcquireProductiveAssets"],
    "depr": ["DepreciationDepletionAndAmortization", "DepreciationAmortizationAndAccretionNet",
             "Depreciation"],
    "dividends": ["PaymentsOfDividendsCommonStock", "PaymentsOfDividends"],
    "buybacks": ["PaymentsForRepurchaseOfCommonStock"],
    "eps_diluted": ["EarningsPerShareDiluted"],
    "shares_out": ["dei:EntityCommonStockSharesOutstanding"],
    "shares_diluted": ["WeightedAverageNumberOfDilutedSharesOutstanding"],
}
INSTANT = {"assets", "equity", "cash", "debt_lt", "debt_curr", "shares_out"}
YTD_FLOW = {"ocf", "capex", "dividends", "buybacks"}  # cash-flow statement items


def load_facts(cik):
    p = CACHE/f"CIK{cik:010d}.json"
    if not p.exists():
        return {}
    raw = json.loads(p.read_text())
    out = {}
    for name, tags in TAG_GROUPS.items():
        facts = []
        for tag in tags:
            tax, t = ("dei", tag[4:]) if tag.startswith("dei:") else ("us-gaap", tag)
            node = raw.get("facts", {}).get(tax, {}).get(t)
            if not node:
                continue
            for unit, lst in node.get("units", {}).items():
                if name == "eps_diluted" and "USD" not in unit:
                    continue
                if name in ("shares_out", "shares_diluted") and unit != "shares":
                    continue
                if name not in ("eps_diluted", "shares_out", "shares_diluted") and unit != "USD":
                    continue
                for f in lst:
                    if "end" not in f or "filed" not in f or "val" not in f:
                        continue
                    end = date.fromisoformat(f["end"]); filed = date.fromisoformat(f["filed"])
                    start = date.fromisoformat(f["start"]) if "start" in f else None
                    dur = (end - start).days if start else None
                    facts.append((end, filed, start, dur, float(f["val"])))
            # merge alternative tags (e.g. revenue pre/post ASC 606);
            # quarters()/latest_instant pick latest vintage per period
        out[name] = facts
    return out


def latest_instant(facts, cutoff, max_age_days=400):
    elig = [f for f in facts if f[1] <= cutoff and f[0] <= cutoff + timedelta(days=1)]
    if not elig:
        return np.nan, None
    max_end = max(f[0] for f in elig)
    if (cutoff - max_end).days > max_age_days:
        return np.nan, None
    cand = [f for f in elig if f[0] == max_end]
    best = max(cand, key=lambda f: f[1])
    return best[4], max_end


def instant_1y_ago(facts, cutoff, ref_end):
    if ref_end is None:
        return np.nan
    target = ref_end - timedelta(days=365)
    elig = [f for f in facts if f[1] <= cutoff and abs((f[0]-target).days) <= 60]
    if not elig:
        return np.nan
    max_end = max(f[0] for f in elig)
    cand = [f for f in elig if f[0] == max_end]
    return max(cand, key=lambda f: f[1])[4]


def quarters(facts, cutoff, ytd=False):
    """Quarterly flows known at cutoff. Direct ~90d facts preferred;
    missing quarters (typically fiscal Q4, reported only as annual)
    derived by differencing cumulative YTD facts sharing a fiscal start."""
    elig = [f for f in facts if f[1] <= cutoff and f[3] is not None]
    direct = {}
    if not ytd:
        for end, filed, start, dur, val in elig:
            if 60 <= dur <= 120:
                if end not in direct or filed > direct[end][0]:
                    direct[end] = (filed, val)
    derived = _quarters_ytd(elig)
    merged = dict(derived)
    for e, (fl, v) in direct.items():
        merged[e] = v
    return sorted(merged.items())


def _quarters_ytd(elig):
    # cumulative facts grouped by start; quarter = diff of successive ends
    by_start = {}
    for end, filed, start, dur, val in elig:
        if dur >= 60:
            key = (start, end)
            if key not in by_start or filed > by_start[key][0]:
                by_start[key] = (filed, val)
    groups = {}
    for (start, end), (filed, val) in by_start.items():
        groups.setdefault(start, []).append((end, val))
    q = {}
    for start, lst in groups.items():
        lst.sort()
        prev_end, prev_val = start, 0.0
        for end, val in lst:
            dur_q = (end - prev_end).days
            if 60 <= dur_q <= 120:
                # prefer quarter derived from the most recent fiscal-year start
                if end not in q or start > q[end][0]:
                    q[end] = (start, val - prev_val)
            prev_end, prev_val = end, val
    return {e: v for e, (s, v) in q.items()}


def ttm(facts, cutoff, ytd=False):
    qs = quarters(facts, cutoff, ytd=ytd)
    qs = [(e, v) for e, v in qs if e <= cutoff]
    if len(qs) < 4:
        return np.nan, None, qs
    last4 = qs[-4:]
    if (cutoff - last4[-1][0]).days > 200:
        return np.nan, None, qs
    # quarters should span ~9-15 months
    if not (240 <= (last4[-1][0] - last4[0][0]).days <= 400):
        return np.nan, None, qs
    gaps = [(last4[i+1][0]-last4[i][0]).days for i in range(3)]
    if max(gaps) > 150:
        return np.nan, None, qs
    return sum(v for _, v in last4), last4[-1][0], qs


def snapshot(facts_by_name, asof):
    cutoff = asof - timedelta(days=1)  # filed+1 embargo
    r = {}
    ends = {}
    for name in INSTANT:
        r[name], ends[name] = latest_instant(facts_by_name.get(name, []), cutoff)
    r["assets_1y"] = instant_1y_ago(facts_by_name.get("assets", []), cutoff, ends["assets"])
    r["shares_1y"] = instant_1y_ago(facts_by_name.get("shares_out", []), cutoff, ends["shares_out"])
    # total debt = lt + curr (curr may be missing -> lt only, flagged by coverage)
    lt, cu = r["debt_lt"], r["debt_curr"]
    r["debt_total"] = (0 if np.isnan(lt) else lt) + (0 if np.isnan(cu) else cu) \
        if not (np.isnan(lt) and np.isnan(cu)) else np.nan
    debt_1y_lt = instant_1y_ago(facts_by_name.get("debt_lt", []), cutoff, ends["debt_lt"])
    debt_1y_cu = instant_1y_ago(facts_by_name.get("debt_curr", []), cutoff, ends["debt_curr"])
    r["debt_total_1y"] = (0 if np.isnan(debt_1y_lt) else debt_1y_lt) + \
        (0 if np.isnan(debt_1y_cu) else debt_1y_cu) \
        if not (np.isnan(debt_1y_lt) and np.isnan(debt_1y_cu)) else np.nan
    # diluted shares, latest quarter (fallback for market cap pre-2019 dei coverage)
    sq = quarters(facts_by_name.get("shares_diluted", []), cutoff)
    sq = [(e, v) for e, v in sq if e <= cutoff]
    r["shares_diluted_q"] = sq[-1][1] if sq and (cutoff-sq[-1][0]).days <= 200 else np.nan
    for name in ["net_income", "revenue", "op_income", "gross_profit", "depr"]:
        r[name+"_ttm"], _, _ = ttm(facts_by_name.get(name, []), cutoff, ytd=False)
    for name in ["ocf", "capex", "dividends", "buybacks"]:
        r[name+"_ttm"], _, _ = ttm(facts_by_name.get(name, []), cutoff, ytd=True)
    # capex history: TTM capex/assets now vs mean of prior years approx via annual facts
    # SUE + revenue acceleration + margin change from quarterly series
    eps_q = quarters(facts_by_name.get("eps_diluted", []), cutoff)
    eps_q = [(e, v) for e, v in eps_q if e <= cutoff]
    r["sue"] = np.nan
    if len(eps_q) >= 9:
        diffs = []
        vals = [v for _, v in eps_q]
        for i in range(4, len(vals)):
            diffs.append(vals[i] - vals[i-4])
        if len(diffs) >= 5 and np.std(diffs[-8:-1], ddof=1) > 0:
            r["sue"] = diffs[-1] / np.std(diffs[-8:-1], ddof=1)
    rev_q = quarters(facts_by_name.get("revenue", []), cutoff)
    rev_q = [(e, v) for e, v in rev_q if e <= cutoff]
    r["rev_accel"] = np.nan; r["rev_growth_yoy"] = np.nan
    if len(rev_q) >= 9:
        vals = [v for _, v in rev_q]
        growth = [vals[i]/vals[i-4]-1 for i in range(4, len(vals)) if vals[i-4] > 0]
        if len(growth) >= 5:
            r["rev_growth_yoy"] = growth[-1]
            r["rev_accel"] = growth[-1] - np.mean(growth[-5:-1])
    op_q = quarters(facts_by_name.get("op_income", []), cutoff)
    op_q = dict((e, v) for e, v in op_q if e <= cutoff)
    r["margin_change"] = np.nan
    rev_d = dict(rev_q)
    common = sorted(set(op_q) & set(rev_d))
    if len(common) >= 5:
        e_now, e_prev = common[-1], common[-5]
        if rev_d[e_now] > 0 and rev_d[e_prev] > 0 and 300 <= (e_now-e_prev).days <= 430:
            r["margin_change"] = op_q[e_now]/rev_d[e_now] - op_q[e_prev]/rev_d[e_prev]
    # capex intensity deviation: capex TTM/assets vs capex annual 2-4y ago avg/assets
    r["capex_dev"] = np.nan
    if not np.isnan(r["capex_ttm"]) and r["assets"] and not np.isnan(r["assets"]):
        ann = [f for f in facts_by_name.get("capex", [])
               if f[1] <= cutoff and f[3] and 330 <= f[3] <= 400]
        ann_by_end = {}
        for end, filed, start, dur, val in ann:
            if end not in ann_by_end or filed > ann_by_end[end][0]:
                ann_by_end[end] = (filed, val)
        past = [v for e, (fl, v) in sorted(ann_by_end.items())][-4:-1]
        if len(past) >= 2:
            r["capex_dev"] = r["capex_ttm"]/r["assets"] - np.mean(past)/r["assets"]
    return r


def main():
    mapping = json.loads((STUDY/"data"/"ticker_cik.json").read_text())["mapping"]
    month_ends = pd.date_range("2015-12-31", "2026-11-30", freq="ME").date.tolist()
    snap_dates = month_ends + [date(2026, 12, 11)]
    rows = []
    cik_facts = {}
    for ticker, cik in sorted(mapping.items()):
        if cik not in cik_facts:
            cik_facts[cik] = load_facts(cik)
        facts = cik_facts[cik]
        if not facts:
            continue
        for asof in snap_dates:
            r = snapshot(facts, asof)
            r["ticker"] = ticker; r["date"] = asof
            rows.append(r)
        print(ticker, "done", flush=True)
    df = pd.DataFrame(rows)
    out = STUDY/"data"/"fundamentals_snapshots_monthly.parquet"
    df.to_parquet(out)
    print(df.shape)
    cur = df[df["date"] == date(2026, 12, 11)]
    cov = cur.notna().mean().sort_values(ascending=False)
    print(cov)
    cov.to_csv(STUDY/"data"/"fundamentals_coverage_current.csv")


if __name__ == "__main__":
    main()
