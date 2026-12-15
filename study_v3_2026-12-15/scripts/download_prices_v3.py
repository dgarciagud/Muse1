"""Precios diarios Yahoo desde 2010: cierre ajustado, cierre (ajustado por splits), volumen y splits."""
import time
from pathlib import Path
import pandas as pd
import yfinance as yf
ROOT = Path(__file__).resolve().parents[2]; D = Path(__file__).resolve().parents[1]/"data"
tk = [t for t in (ROOT/"data"/"darwinex_zero_stocks_2026-12-14.txt").read_text().split() if t != "K"]
sim = {("BRK-B" if t == "BRKb" else t): t for t in tk + ["SPY"]}
parts, todo = [], list(sim)
for intento in range(4):
    nuevos = []
    for i in range(0, len(todo), 60):
        df = yf.download(todo[i:i+60], start="2010-01-01", end="2026-12-12", auto_adjust=False,
                         actions=True, progress=False, threads=True)
        ok = df["Close"].dropna(axis=1, how="all").columns
        nuevos += list(ok); parts.append(df.loc[:, df.columns.get_level_values(1).isin(ok)])
    todo = [t for t in todo if t not in set(nuevos)]
    if not todo: break
    time.sleep(20)
if todo: raise SystemExit(f"faltan {todo}")
df = pd.concat(parts, axis=1)
for campo, nombre in (("Adj Close", "adj"), ("Close", "close"), ("Volume", "volume"), ("Stock Splits", "splits")):
    x = df[campo].rename(columns=sim); x = x.loc[:, ~x.columns.duplicated()].sort_index()
    x.index = pd.to_datetime(x.index).tz_localize(None).normalize(); x.to_parquet(D/f"{nombre}.parquet")
    print(nombre, x.shape, x.index.min(), x.index.max())
