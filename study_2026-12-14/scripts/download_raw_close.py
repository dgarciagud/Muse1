"""Raw (unadjusted) close via yfinance auto_adjust=False.
Needed for historical market cap = shares_out(t) * raw price(t);
ml4t/Yahoo adjusted close would distort value ratios after splits/dividends.
Declared deviation: raw price layer only; returns/signals use ml4t adjusted."""
import time
from pathlib import Path
import pandas as pd
import yfinance as yf

ROOT = Path(__file__).resolve().parents[2]
STUDY = Path(__file__).resolve().parents[1]
tickers = (ROOT/"data"/"darwinex_zero_stocks_2026-12-14.txt").read_text().split()
ymap = {"BRKb": "BRK-B"}
symbols = [ymap.get(t, t) for t in tickers if t != "K"]
frames = []
for i in range(0, len(symbols), 100):
    batch = symbols[i:i+100]
    for attempt in range(3):
        try:
            df = yf.download(batch, start="2014-01-01", end="2026-12-12",
                             auto_adjust=False, progress=False, threads=True)
            close = df["Close"]
            if isinstance(close, pd.Series):
                close = close.to_frame(batch[0])
            frames.append(close)
            print(i, close.shape, flush=True)
            break
        except Exception as e:
            print(i, attempt, repr(e)[:150], flush=True); time.sleep(10)
    time.sleep(2)
raw = pd.concat(frames, axis=1)
raw = raw.loc[:, ~raw.columns.duplicated()]
raw.columns = ["BRKb" if c == "BRK-B" else c for c in raw.columns]
raw.to_parquet(STUDY/"data"/"raw_close_daily.parquet")
print(raw.shape, raw.index.min(), raw.index.max())
print("all-nan cols:", [c for c in raw.columns if raw[c].notna().sum() == 0])
