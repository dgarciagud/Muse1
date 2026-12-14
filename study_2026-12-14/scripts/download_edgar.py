"""Download SEC EDGAR companyfacts for 666 tickers (cache JSON per CIK)."""
import json, os, time
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parents[2]
STUDY = Path(__file__).resolve().parents[1]
CACHE = STUDY/"data"/"edgar_companyfacts"; CACHE.mkdir(parents=True, exist_ok=True)
UA = {"User-Agent": f"MuseFactorResearch/1.0 (research; contact: {os.environ.get('SEC_CONTACT_EMAIL','contact@example.com')})",
      "Accept-Encoding": "gzip, deflate", "Host": "data.sec.gov"}
UA2 = {"User-Agent": f"MuseFactorResearch/1.0 (research; contact: {os.environ.get('SEC_CONTACT_EMAIL','contact@example.com')})"}

tickers = (ROOT/"data"/"darwinex_zero_stocks_2026-12-14.txt").read_text().split()
s = requests.Session()
r = s.get("https://www.sec.gov/files/company_tickers.json", headers=UA2, timeout=60)
r.raise_for_status()
sec = {v["ticker"].upper(): v["cik_str"] for v in r.json().values()}
# BRKb in SEC as BRK-B
sec["BRKB"] = sec.get("BRK-B")
mapping, missing = {}, []
for t in tickers:
    cik = sec.get(t.upper())
    if cik: mapping[t] = int(cik)
    else: missing.append(t)
print(f"mapped {len(mapping)}/{len(tickers)} missing={missing}", flush=True)
(STUDY/"data"/"ticker_cik.json").write_text(json.dumps({"mapping": mapping, "missing": missing}, indent=1))

ciks = sorted(set(mapping.values()))
print(f"{len(ciks)} unique CIK", flush=True)
fails = []
for i, cik in enumerate(ciks):
    out = CACHE/f"CIK{cik:010d}.json"
    if out.exists() and out.stat().st_size > 1000:
        continue
    for attempt in range(3):
        try:
            r = s.get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json",
                      headers=UA, timeout=60)
            if r.status_code == 404:
                fails.append((cik, 404)); break
            r.raise_for_status()
            out.write_bytes(r.content)
            break
        except Exception as e:
            print(cik, attempt, repr(e)[:150], flush=True); time.sleep(3*(attempt+1))
    else:
        fails.append((cik, "retry_exhausted"))
    if i % 100 == 0: print(i, "/", len(ciks), flush=True)
    time.sleep(0.13)  # ~7.7 req/s < SEC 10/s
print("fails", fails)
print("cached", len(list(CACHE.glob('*.json'))))
