"""Download daily adjusted OHLCV for 666 Darwinex Zero tickers via ml4t-data/Yahoo.
Batches with cache + retries. Also SPY for beta/market."""
import json, time, sys
from pathlib import Path
import polars as pl
from ml4t.data.providers import YahooFinanceProvider

ROOT = Path(__file__).resolve().parents[2]
STUDY = Path(__file__).resolve().parents[1]
CACHE = STUDY / "data" / "price_batches"
CACHE.mkdir(parents=True, exist_ok=True)
START, END = "2014-01-01", "2026-12-12"  # extra year for 12-1 momentum in 2015
# note: end exclusive-ish in yahoo; last complete close 2026-12-11 (Fri)

tickers = (ROOT/"data"/"darwinex_zero_stocks_2026-12-14.txt").read_text().split()
ymap = {"BRKb": "BRK-B"}
symbols = [ymap.get(t, t) for t in tickers] + ["SPY"]
print(f"{len(tickers)} tickers + SPY", flush=True)

provider = YahooFinanceProvider()
B = 40
failed = []
for i in range(0, len(symbols), B):
    batch = symbols[i:i+B]
    out = CACHE / f"batch_{i//B:02d}.parquet"
    if out.exists():
        print(i, "cached", flush=True); continue
    for attempt in range(4):
        try:
            df = provider.fetch_batch_ohlcv(batch, START, END)
            if df.height == 0:
                raise RuntimeError("empty")
            df.write_parquet(out)
            got = sorted(df["symbol"].unique().to_list())
            missing = [s for s in batch if s not in got]
            print(i, f"rows={df.height} symbols={len(got)}/{len(batch)} missing={missing}", flush=True)
            failed += missing
            break
        except Exception as e:
            print(i, "attempt", attempt, "err", repr(e)[:200], flush=True)
            time.sleep(15*(attempt+1))
    else:
        failed += batch
        print(i, "FAILED batch", batch, flush=True)
    time.sleep(3)

# individual retry for missing
missing_all = []
frames = []
for f in sorted(CACHE.glob("batch_*.parquet")):
    frames.append(pl.read_parquet(f))
all_df = pl.concat(frames).unique(subset=["symbol","timestamp"]).sort(["symbol","timestamp"])
have = set(all_df["symbol"].unique().to_list())
missing_all = [s for s in symbols if s not in have]
print("missing after batches:", missing_all, flush=True)
for s in missing_all:
    for attempt in range(3):
        try:
            df = provider.fetch_ohlcv(s, START, END)
            if df.height:
                df.write_parquet(CACHE/f"single_{s}.parquet")
                print("recovered", s, df.height, flush=True)
                break
        except Exception as e:
            print("single err", s, repr(e)[:150], flush=True); time.sleep(10)
    time.sleep(2)

frames = [pl.read_parquet(f) for f in sorted(CACHE.glob("*.parquet"))]
all_df = pl.concat(frames).unique(subset=["symbol","timestamp"]).sort(["symbol","timestamp"])
# map back BRK-B -> BRKb
all_df = all_df.with_columns(
    pl.when(pl.col("symbol")=="BRK-B").then(pl.lit("BRKb")).otherwise(pl.col("symbol")).alias("symbol"))
out = STUDY/"data"/"prices_daily_2014_2026-12-11.parquet"
all_df.write_parquet(out)
have = sorted(all_df["symbol"].unique().to_list())
meta = {"rows": all_df.height, "symbols": len(have),
        "missing": [t for t in tickers+["SPY"] if t not in have],
        "date_min": str(all_df["timestamp"].min()), "date_max": str(all_df["timestamp"].max())}
(STUDY/"data"/"prices_meta.json").write_text(json.dumps(meta, indent=1))
print(meta)
# coverage by year
cov = (all_df.with_columns(pl.col("timestamp").dt.year().alias("y"))
       .group_by("y").agg(pl.col("symbol").n_unique().alias("n_symbols"), pl.len().alias("rows")).sort("y"))
print(cov)
cov.write_csv(STUDY/"data"/"prices_coverage_by_year.csv")
