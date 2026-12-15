"""Contraste de las caracteristicas del estudio 2026-12-14 con Open Source Asset Pricing.

Uso (desde la raiz del repositorio Muse1, con los Parquet del estudio ya generados):
    pip install pandas polars pyarrow scipy yfinance
    python contraste_osap.py

Que hace
  1. Ejecuta las definiciones ORIGINALES de analysis.py (solo hasta el panel mensual:
     no lanza backtests ni escribe en trials.jsonl).
  2. Construye por caracteristica una cartera long-short simple: quintiles,
     equiponderada, mensual, sin neutralizar por sector, beta ni tamano.
  3. La correlaciona con la cartera long-short de OSAP en los meses comunes.
  4. Lo hace dos veces: "v2" (tal cual) y "corregida" (acciones ajustadas por splits
     y sin el respaldo de acciones diluidas, que da 0 en el cuarto trimestre).

Las carteras de OSAP ya vienen con el signo de la literatura. Las del estudio llevan el
signo del estudio. Una correlacion negativa es, por tanto, informativa. Excepcion: OSAP va largo
en beta alta y el estudio en beta baja; ahi se usa el signo de OSAP, porque aqui se
contrasta la definicion, no la apuesta.

Umbrales (juicio previo, fijados antes de ver resultados):
    PASA >= 0,50 | REVISAR 0,20-0,50 | FALLA < 0,20
"""
import argparse
import importlib.util
import sys
import urllib.request
from datetime import timedelta
from pathlib import Path

import numpy as np
import pandas as pd

PASA, REVISAR = 0.50, 0.20
MIN_MESES, MIN_NOMBRES = 36, 100
HF = ("https://huggingface.co/datasets/OpenSourceAP/CrossSection/resolve/"
      "Data-Release-2026.10/Portfolios/")
URLS = {"osap_ls.parquet": HF + "Full%20Sets%20OP/PredictorLSretWide.parquet",
        "osap_grandes.parquet": HF + "Full%20Sets%20Alt/"
                                "PredictorAltPorts_LiqScreen_ME_gt_NYSE20pct.parquet"}

# caracteristica del estudio -> (senal OSAP, cercania de la definicion)
MAPA = {
    "ey": ("EP", "alta"), "cfy": ("cfp", "alta"), "bm": ("BM", "alta"),
    "sp": ("SP", "alta"), "ebitda_ev": ("EntMult", "alta"),
    "payout_yield": ("PayoutYield", "alta"),
    "gp_assets": ("GP", "alta"), "roe": ("RoE", "alta"),
    "op_assets": ("OperProf", "media"), "accruals": ("Accruals", "media"),
    "leverage": ("BookLeverage", "media"),
    "asset_growth": ("AssetGrowth", "alta"), "share_issuance": ("ShareIss1Y", "alta"),
    "debt_issuance": ("NetDebtFinance", "media"), "capex_dev": ("grcapx3y", "media"),
    "mom12_1": ("Mom12m", "alta"), "mom6_1": ("Mom6m", "alta"),
    "dist52": ("High52", "alta"), "resid_mom": ("ResidualMomentum", "baja"),
    "resid_vol": ("IdioVolAHT", "alta"), "beta": ("Beta", "media"),
    "max5": ("MaxRet", "media"),
    "sue": ("EarningsSurprise", "alta"), "rev_accel": ("RevenueSurprise", "baja"),
}
SIN_EQUIVALENTE = ["fcf_margin", "down_vol", "margin_change"]
USAN_CAPITALIZACION = {"ey", "cfy", "bm", "sp", "ebitda_ev", "payout_yield"}


def carga_estudio(study):
    """Ejecuta analysis.py solo hasta la seccion del panel mensual."""
    ruta = study/"scripts"/"analysis.py"
    codigo = ruta.read_text(encoding="utf-8")
    marca = "# ---------- monthly panel ----------"
    if codigo.count(marca) != 1:
        sys.exit("analysis.py ha cambiado: no encuentro la marca del panel mensual.")
    ns = {"__file__": str(ruta), "__name__": "estudio"}
    exec(compile(codigo.split(marca)[0], str(ruta), "exec"), ns)
    return ns


def descarga_osap(cache):
    for nombre, url in URLS.items():
        destino = cache/nombre
        if not destino.exists():
            print("Descargando", nombre, flush=True)
            tmp = destino.with_suffix(".tmp")
            urllib.request.urlretrieve(url, tmp)
            tmp.replace(destino)
    ls = pd.read_parquet(cache/"osap_ls.parquet")
    if "date" not in ls.columns:
        ls = ls.reset_index()
    ls.index = pd.PeriodIndex(pd.to_datetime(ls.pop("date")), freq="M")
    g = pd.read_parquet(cache/"osap_grandes.parquet")
    g = g[g["port"].astype(str) == "LS"]
    g = g.assign(m=pd.PeriodIndex(pd.to_datetime(g["date"]), freq="M"))
    return ls, g.pivot_table(index="m", columns="signalname", values="ret")


def descarga_splits(tickers, cache):
    destino = cache/"splits.parquet"
    if destino.exists():
        return pd.read_parquet(destino)
    import yfinance as yf
    filas, vistos = [], set()
    simb = {t: ("BRK-B" if t == "BRKb" else t) for t in tickers}
    inv = {v: k for k, v in simb.items()}
    lista = list(simb.values())
    for i in range(0, len(lista), 100):
        print("Splits", i, "de", len(lista), flush=True)
        df = yf.download(lista[i:i+100], start="2014-01-01", auto_adjust=False,
                         actions=True, progress=False, threads=True)
        vistos |= set(df["Close"].dropna(axis=1, how="all").columns)
        s = df["Stock Splits"].stack()
        for (f, t), v in s[s > 0].items():
            filas.append((inv[t], pd.Timestamp(f).tz_localize(None).normalize(), float(v)))
    faltan = sorted(set(lista) - vistos)
    if len(faltan) > 0.02*len(lista):
        sys.exit(f"Yahoo no devolvio {len(faltan)} tickers; repite mas tarde. "
                 "No guardo splits incompletos.")
    if faltan:
        print("AVISO, sin datos de splits:", faltan)
    out = pd.DataFrame(filas, columns=["ticker", "fecha", "ratio"])
    out.to_parquet(destino)
    return out


def factor_splits(splits, ticker, desde):
    """Producto de los splits posteriores a 'desde' (lleva acciones a base actual)."""
    s = splits.get(ticker)
    return 1.0 if s is None else float(np.prod([r for f, r in s if f > desde]))


def acciones_corregidas(ns, study, splits_df, fechas_fund):
    """Acciones de portada con su fecha, llevadas a la base de splits del precio Yahoo."""
    import json
    spec = importlib.util.spec_from_file_location(
        "bf", study/"scripts"/"build_fundamentals.py")
    bf = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bf)
    if not bf.CACHE.exists():
        sys.exit(f"Falta {bf.CACHE}. Ejecuta antes download_edgar.py.")
    cik = json.loads((study/"data"/"ticker_cik.json").read_text())["mapping"]
    splits = {t: list(zip(g.fecha, g.ratio)) for t, g in splits_df.groupby("ticker")}
    filas = []
    for n, t in enumerate(ns["tickers"]):
        if n % 100 == 0:
            print("Acciones EDGAR", n, flush=True)
        if t not in cik:
            continue
        f = bf.load_facts(cik[t]).get("shares_out", [])
        for d in fechas_fund:
            corte = d.date() - timedelta(days=1)
            v, fin = bf.latest_instant(f, corte)
            if fin is None or not v > 0:
                continue
            # misma seleccion que instant_1y_ago, conservando la fecha
            obj = fin - timedelta(days=365)
            el = [x for x in f if x[1] <= corte and abs((x[0]-obj).days) <= 60]
            v1 = np.nan
            if el:
                m = max(x[0] for x in el)
                v1 = max((x for x in el if x[0] == m), key=lambda x: x[1])[4]
                v1 *= factor_splits(splits, t, pd.Timestamp(m))
            filas.append((t, d, v*factor_splits(splits, t, pd.Timestamp(fin)), v1))
    return pd.DataFrame(filas, columns=["ticker", "fecha_fund", "acc", "acc_1y"])


def panel_corregido(ns, base, acc):
    df = base.merge(acc, on=["ticker", "fecha_fund"], how="left", validate="m:1")
    df["shares_out"], df["shares_1y"] = df.acc, df.acc_1y
    df["shares_diluted_q"] = np.nan          # elimina el respaldo defectuoso
    out = ns["build_chars"](df)
    # ya ajustadas por splits: no hace falta el recorte 0,55-1,8
    out["share_issuance"] = out.acc/out.acc_1y.where(out.acc_1y > 0) - 1
    return out


def long_short(panel, col, signo, fwd):
    """Quintiles equiponderados. Indice: mes en que se obtiene el retorno."""
    r = {}
    for d, g in panel.groupby("date"):
        if d not in fwd:
            continue
        mes, ret = fwd[d]
        x = pd.DataFrame({"s": signo*g.set_index("ticker")[col], "r": ret})
        x = x.replace([np.inf, -np.inf], np.nan).dropna()
        if len(x) < MIN_NOMBRES:
            continue
        q = x.s.rank(pct=True, method="average")
        if not (q > .8).any() or not (q <= .2).any():
            continue
        r[mes] = x.r[q > .8].mean() - x.r[q <= .2].mean()
    return pd.Series(r, dtype=float)


def correlacion(a, b):
    x = pd.concat([a, b], axis=1, join="inner").dropna()
    n = len(x)
    if n < MIN_MESES:
        return np.nan, np.nan, np.nan, n
    c = float(np.clip(x.corr().iloc[0, 1], -0.999999, 0.999999))
    z, e = np.arctanh(c), 1.96/np.sqrt(n-3)
    return c, np.tanh(z-e), np.tanh(z+e), n


def veredicto(c):
    if np.isnan(c):
        return "SIN DATOS"
    return "PASA" if c >= PASA else "REVISAR" if c >= REVISAR else "FALLA"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", type=Path, default=Path.cwd())
    a = ap.parse_args()
    study = a.repo.resolve()/"study_2026-12-14"
    necesarios = [study/"data"/n for n in (
        "prices_daily_2014_2026-12-11.parquet", "raw_close_daily.parquet",
        "fundamentals_snapshots_monthly.parquet")]
    faltan = [str(p) for p in necesarios if not p.exists()]
    if faltan:
        sys.exit("Faltan datos del estudio:\n  " + "\n  ".join(faltan) +
                 "\nGeneralos con download_prices.py, download_raw_close.py, "
                 "download_edgar.py y build_fundamentals.py.")
    cache = study/"data"/"osap"
    cache.mkdir(exist_ok=True)
    osap, osap_g = descarga_osap(cache)
    ns = carga_estudio(study)
    close, ME = ns["close"], ns["ME"]

    fund = ns["fund"]
    fund["fecha_fund"] = fund["date"]        # recuerda que foto se uso en cada mes
    base = ns["add_fundamentals"](ns["price_chars"](ME))
    v2 = ns["build_chars"](base)
    splits = descarga_splits(ns["tickers"], cache)
    acc = acciones_corregidas(ns, study, splits, sorted(fund["date"].unique()))
    corr = panel_corregido(ns, base, acc)

    fwd = {}
    for d, s in zip(ME[:-1], ME[1:]):
        fwd[d] = (s.to_period("M"), close.loc[s]/close.loc[d] - 1)

    signos = {c: s for v in ns["FACTORS"].values() for c, s in v}
    signos["mom12_1"] = 1                    # control: no entra en el compuesto
    signos["beta"] = 1                       # signo de OSAP, opuesto al del estudio
    filas, series = [], {}
    for c, (senal, cercania) in MAPA.items():
        f = {"caracteristica": c, "osap": senal, "definicion": cercania,
             "usa_capitalizacion": c in USAN_CAPITALIZACION}
        for nombre, panel in (("v2", v2), ("corregida", corr)):
            ls = long_short(panel, c, signos[c], fwd)
            series[f"{c}_{nombre}"] = ls
            ref = osap[senal] if senal in osap else pd.Series(dtype=float)
            k, lo, hi, n = correlacion(ls, ref)
            f.update({f"corr_{nombre}": k, f"ic95_inf_{nombre}": lo,
                      f"ic95_sup_{nombre}": hi, "meses": n,
                      f"veredicto_{nombre}": veredicto(k)})
            refg = osap_g[senal] if senal in osap_g else pd.Series(dtype=float)
            f[f"corr_grandes_{nombre}"] = correlacion(ls, refg)[0]
        filas.append(f)
    res = pd.DataFrame(filas)
    out = study/"output"
    res.to_csv(out/"contraste_osap.csv", index=False)
    pd.DataFrame(series).rename_axis("mes").to_csv(out/"contraste_osap_retornos.csv")

    print("\n" + res[["caracteristica", "osap", "definicion", "meses", "corr_v2",
                      "corr_corregida", "corr_grandes_corregida",
                      "veredicto_corregida"]].round(2).to_string(index=False))
    print("\nSin equivalente fiable en OSAP:", ", ".join(SIN_EQUIVALENTE))
    m = v2.mktcap
    print(f"Capitalizacion v2 <= 0: {(m <= 0).sum()} observaciones; "
          f"difiere mas de 1,5x de la corregida: "
          f"{(np.abs(np.log(m.where(m > 0)/corr.mktcap)) > np.log(1.5)).sum()} "
          f"de {len(m)}")
    print("Guardado en", out/"contraste_osap.csv")


if __name__ == "__main__":
    main()
