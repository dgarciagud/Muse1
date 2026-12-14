"""Build a monthly price-factor panel from ml4t-data (Yahoo prototype layer).

Design rules, mirroring the playbook in the notebook:
- Signals at month-end t use only data available at t.
- Momentum skips the most recent month (12-1, 6-1); reversal is the
  most recent month, kept as a separate signal.
- The forward return is a label column only (`fwd_ret_1m`); this script
  performs NO evaluation, so running it does not consume a trial.
  Any IC / backtest run on the panel must be logged in trials.jsonl.
- Yahoo data carries survivorship bias and unauditable adjustments:
  valid to validate the pipeline, not as the final defensible dataset.
  Point-in-time S&P 500 membership and Darwinex Zero availability must
  be joined in before any study that claims economic significance.

Usage:
    NO_PROXY=localhost,127.0.0.1 no_proxy=localhost,127.0.0.1 .venv/bin/python build_price_panel.py \
        --symbols AAPL MSFT NVDA --start 2015-01-01 --end 2024-12-31
"""
from __future__ import annotations

import argparse
from pathlib import Path

import polars as pl
from ml4t.data.providers import YahooFinanceProvider

ROOT = Path(__file__).parent
RAW = ROOT / "data" / "raw_ohlcv.parquet"
PANEL = ROOT / "data" / "panel_price_monthly.parquet"

DEFAULT_SYMBOLS = [
    "AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "BRK-B", "AVGO",
    "JPM", "LLY", "V", "UNH", "XOM", "MA", "COST", "HD", "PG", "JNJ",
    "WMT", "NFLX",
]


def fetch(symbols: list[str], start: str, end: str) -> pl.DataFrame:
    provider = YahooFinanceProvider()
    df = provider.fetch_batch_ohlcv(symbols, start, end)
    return df.sort(["symbol", "timestamp"])


def build_panel(daily: pl.DataFrame) -> pl.DataFrame:
    daily = daily.with_columns(
        (pl.col("close") / pl.col("close").shift(1).over("symbol") - 1)
        .alias("ret_1d"),
        (pl.col("close") * pl.col("volume")).alias("dollar_volume"),
    )
    # Trailing daily features, known at each close.
    daily = daily.with_columns(
        pl.col("ret_1d").rolling_std(21).over("symbol").alias("vol_21d"),
        pl.col("ret_1d").rolling_std(63).over("symbol").alias("vol_63d"),
        pl.col("dollar_volume").rolling_mean(21).over("symbol").alias("adv_21d"),
    )
    # Month-end snapshot: last trading day of each month per symbol.
    monthly = (
        daily.with_columns(pl.col("timestamp").dt.truncate("1mo").alias("month"))
        .group_by(["symbol", "month"], maintain_order=True)
        .last()
        .sort(["symbol", "month"])
        .rename({"timestamp": "date"})
    )
    close = pl.col("close")
    panel = monthly.with_columns(
        (close.shift(1).over("symbol") / close.shift(13).over("symbol") - 1)
        .alias("mom_12_1"),
        (close.shift(1).over("symbol") / close.shift(7).over("symbol") - 1)
        .alias("mom_6_1"),
        (close / close.shift(1).over("symbol") - 1).alias("rev_1m"),
        (close.shift(-1).over("symbol") / close - 1).alias("fwd_ret_1m"),
    )
    return panel.select(
        "date", "symbol", "close", "mom_12_1", "mom_6_1", "rev_1m",
        "vol_21d", "vol_63d", "adv_21d", "fwd_ret_1m",
    ).sort(["date", "symbol"])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--symbols", nargs="+", default=DEFAULT_SYMBOLS)
    ap.add_argument("--start", default="2015-01-01")
    ap.add_argument("--end", default="2024-12-31")
    args = ap.parse_args()

    daily = fetch(args.symbols, args.start, args.end)
    panel = build_panel(daily)

    RAW.parent.mkdir(parents=True, exist_ok=True)
    daily.write_parquet(RAW)
    panel.write_parquet(PANEL)

    usable = panel.filter(pl.col("mom_12_1").is_not_null())
    print(f"daily rows={daily.height} symbols={daily['symbol'].n_unique()}")
    print(f"panel rows={panel.height} usable(mom_12_1)={usable.height}")
    print(f"panel range={panel['date'].min()} .. {panel['date'].max()}")
    print(panel.tail(3))


if __name__ == "__main__":
    main()
