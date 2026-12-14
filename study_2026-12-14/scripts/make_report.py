import json
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[2]
STUDY = Path(__file__).resolve().parents[1]
OUT = STUDY/"output"
YF = Path.home()/"workspace"/"your_files"

ic = pd.read_csv(OUT/"ic_table.csv")
char_ic = pd.read_csv(OUT/"characteristic_ic.csv")
decay = pd.read_csv(OUT/"ic_decay.csv")
corr = pd.read_csv(OUT/"factor_correlations.csv", index_col=0)
summary = pd.read_csv(OUT/"backtest_summary.csv")
rets = pd.read_parquet(OUT/"backtest_returns.parquet")
checks = json.loads((OUT/"proposal_checks.json").read_text())
prop = pd.read_csv(YF/"cartera_factorial_objetivo_2026-12-14.csv")
prop["peso_escalado_gross100"] = prop.peso_objetivo/2
prop.to_csv(YF/"cartera_factorial_objetivo_2026-12-14.csv", index=False)
cov_year = pd.read_csv(STUDY/"data"/"prices_coverage_by_year.csv")
trials = [json.loads(l) for l in open(STUDY/"trials.jsonl")]

# --- charts ---
fig, axes = plt.subplots(2, 1, figsize=(10, 7), sharex=True,
                         gridspec_kw={"height_ratios": [3, 1]})
for col, lab in [("composite_weekly_gross", "Compuesto semanal bruto"),
                 ("composite_weekly_band", "Compuesto semanal neto (banda 25 pb)"),
                 ("composite_monthly", "Compuesto mensual neto")]:
    r = rets[col].dropna()
    eq = (1+r).cumprod()
    axes[0].plot(eq.index, eq.values, label=lab, lw=1.4)
    axes[1].plot(eq.index, (eq/eq.cummax()-1).values, lw=1.0)
axes[0].set_yscale("log"); axes[0].legend(); axes[0].grid(alpha=.3)
axes[0].set_title("Cartera factorial sector/beta-neutral, bruto 200% (2016-2026)")
axes[1].set_ylabel("Drawdown"); axes[1].grid(alpha=.3)
fig.tight_layout(); fig.savefig(YF/"factorial_equity_drawdown_2026-12-14.png", dpi=130)
plt.close(fig)

order = ["semana_1", "semana_2", "semanas_3_4", "semanas_5_8", "semanas_9_13"]
labels = ["Sem 1", "Sem 2", "Sem 3-4", "Sem 5-8", "Sem 9-13"]
fig, ax = plt.subplots(figsize=(10, 5))
piv = decay.pivot(index="factor", columns="tranche", values="ic_per_week")[order]
for f in piv.index:
    ax.plot(labels, piv.loc[f].values, marker="o", label=f, lw=1.6 if f == "composite" else 1.0)
ax.axhline(0, color="k", lw=.8); ax.grid(alpha=.3); ax.legend(ncol=4, fontsize=8)
ax.set_ylabel("IC incremental por semana (Spearman)")
ax.set_title("Decay del IC por tramo incremental")
fig.tight_layout(); fig.savefig(YF/"factorial_ic_decay_2026-12-14.png", dpi=130)
plt.close(fig)

fig, ax = plt.subplots(figsize=(9, 4.5))
d = ic.sort_values("ic_mean")
ax.barh(d.factor, d.ic_mean, color=["#b03a2e" if v < 0 else "#1a5276" for v in d.ic_mean])
for i, (v, t) in enumerate(zip(d.ic_mean, d.ic_t_hac)):
    ax.text(v + (0.0004 if v >= 0 else -0.0004), i, f"t={t:.2f}",
            va="center", ha="left" if v >= 0 else "right", fontsize=9)
ax.axvline(0, color="k", lw=.8); ax.grid(alpha=.3, axis="x")
ax.set_xlabel("IC Spearman medio mensual (2016-2026, 131 meses)")
ax.set_title("IC por factor (sector/tamaño residualizados)")
fig.tight_layout(); fig.savefig(YF/"factorial_ic_factores_2026-12-14.png", dpi=130)
plt.close(fig)

def pct(x, dec=1):
    return f"{100*x:.{dec}f} %"
def num(x, dec=3):
    return f"{x:.{dec}f}".replace(".", ",")

comp_w = summary[summary.trial.str.contains("composite_weekly_band")].iloc[0]
comp_g = summary[summary.trial.str.contains("composite_weekly_gross")].iloc[0]
comp_m = summary[summary.trial.str.contains("composite_monthly")].iloc[0]
ic_c = ic[ic.factor == "composite"].iloc[0]

def md_table(df, cols, fmt):
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|"*len(cols)]
    for _, r in df.iterrows():
        lines.append("| " + " | ".join(fmt(r, c) for c in cols) + " |")
    return "\n".join(lines)

ic_md = md_table(ic, ["Factor", "IC medio", "t HAC", "Hit rate", "Meses"],
    lambda r, c: {"Factor": r.factor, "IC medio": num(r.ic_mean, 4),
                  "t HAC": num(r.ic_t_hac, 2), "Hit rate": pct(r.hit_rate),
                  "Meses": str(int(r.n_months))}[c])
bt = summary[summary.trial.str.contains("v2betaneutral")].copy()
bt_md = md_table(bt, ["Trial", "Ret. anual", "Vol", "Sharpe", "Max DD", "Turnover", "Beta SPY"],
    lambda r, c: {"Trial": r.trial.replace("_v2betaneutral", ""),
                  "Ret. anual": pct(r.ann_return), "Vol": pct(r.ann_vol),
                  "Sharpe": num(r.sharpe, 2), "Max DD": pct(r.max_dd),
                  "Turnover": pct(r.turnover_weekly_1way) + "/sem" if pd.notna(r.get("turnover_weekly_1way")) else pct(r.turnover_monthly_1way) + "/mes",
                  "Beta SPY": num(r.beta_spy, 2) if pd.notna(r.get("beta_spy")) else "—"}[c])
decay_piv = decay.pivot(index="factor", columns="tranche", values="ic_per_week")[order]
decay_md = "| Factor | " + " | ".join(labels) + " |\n|---|---|---|---|---|---|\n" + \
    "\n".join(f"| {f} | " + " | ".join(num(decay_piv.loc[f, o], 4) for o in order) + " |"
              for f in decay_piv.index)
corr_md = "| | " + " | ".join(corr.columns) + " |\n|" + "---|"*(len(corr.columns)+1) + "\n" + \
    "\n".join(f"| {i} | " + " | ".join(num(corr.loc[i, c], 2) for c in corr.columns) + " |"
              for i in corr.index)
top = prop.head(20); bot = prop.tail(20).iloc[::-1]
def pos_md(d):
    return "\n".join(f"| {r.ticker} | {r.sector_gics} | {pct(r.peso_objetivo,2)} | {num(r.score_composite,2)} |"
                     for r in d.itertuples())
char_md = "\n".join(f"| {r.characteristic} | {'+' if r.sign>0 else '−'} | {num(r.ic_mean_signed,4)} | {num(r.ic_t_hac,2)} | {pct(r.coverage,0)} |"
                    for r in char_ic.itertuples())
sec_sums = checks["sector_sums"]
sec_md = "\n".join(f"| {s} | {v:.2e} | {pct(prop[prop.sector_gics==s].peso_objetivo.abs().sum(),1)} |"
                   for s, v in sec_sums.items())

report = f"""# Cartera factorial Darwinex Zero: análisis y propuesta sector-neutral
**Fecha:** 14-12-2026 · **Datos hasta:** cierre 11-12-2026 · **Universo:** 665 de 666 tickers (K sin datos: sin CIK en SEC y sin precio en Yahoo, compatible con exclusión de cotización; verificar si sigue invertible en Zero)

## Resumen ejecutivo (honesto)

- Se descargaron precios diarios ajustados 2014-2026 de **665 tickers + SPY** vía ml4t-data/Yahoo (2.103.659 filas) y fundamentales point-in-time de **662 CIK** de SEC EDGAR (companyfacts, regla filed+1, sin frames). Precio bruto adicional vía yfinance para capitalización histórica (desviación declarada).
- El compuesto de 6 factores con pesos prior (momentum 25 %, value 20 %, calidad 20 %, momentum fundamental 15 %, inversión 10 %, bajo riesgo 10 %), neutralizado por sector GICS nivel 1 y beta, bruto 200 %, rotación semanal con banda de 25 pb: **retorno neto {pct(comp_w.ann_return)} anual, volatilidad {pct(comp_w.ann_vol)}, Sharpe {num(comp_w.sharpe,2)}, drawdown máximo {pct(comp_w.max_dd)}** (2016-2026). Bruto de costes y financiación: {pct(comp_g.ann_return)} anual, Sharpe {num(comp_g.sharpe,2)}. El arrastre costes+financiación es ≈{pct(comp_g.ann_return-comp_w.ann_return)} anual, dominado por la financiación supuesta (1,5 %/año sobre NAV).
- **La evidencia estadística es débil**: IC mensual del compuesto {num(ic_c.ic_mean,4)} con t HAC {num(ic_c.ic_t_hac,2)} en 131 meses. Ningún factor supera t=1,5. Esto **no** es alfa validado; es una cartera prior razonable cuyo backtest en este universo y periodo apenas cubre costes. La propuesta de abajo debe tratarse como punto de partida para paper trading / tamaño reducido, no como estrategia demostrada.
- Trials registrados: **{len(trials)}** en `trials.jsonl` (10 v1 sin neutralización de beta, descartados por exposición beta −0,70 ex ante y bug de jerarquía de etiquetas de ingresos; 10 v2 beta-neutrales). Sin DSR/PBO calculado aún: con Sharpe neto {num(comp_w.sharpe,2)} y {len(trials)} trials, el DSR sería claramente no significativo.

![Equity y drawdown](factorial_equity_drawdown_2026-12-14.png)

## Datos y cobertura

- Precios: símbolos por año de {int(cov_year.n_symbols.iloc[0])} (2014) a {int(cov_year.n_symbols.iloc[-1])} (2026); el universo actual aplicado hacia atrás introduce **sesgo de supervivencia** y los nombres que aún no cotizaban entran tarde.
- EDGAR: 665/666 tickers con CIK (663 únicos; FOX/FOXA y GOOG/GOOGL comparten), 662 descargados (OZK devolvió 404). Cobertura actual: activos 100 %, SUE 99 %, flujo operativo TTM 96 %, ingresos TTM 90 %, beneficio bruto TTM **43 %** (condicional por sector, como se anticipó). TTM construido sumando trimestres, derivando el Q4 fiscal por diferencia de acumulados YTD de la misma vintage; flujos de caja diferenciando YTD.
- Desviaciones de la especificación: 27 características (sin compras de insiders, formularios 4 no procesados); momentum sectorial excluido del score neutral (la neutralización sectorial lo anula por construcción); precio bruto vía yfinance solo para capitalización; acciones diluidas como fallback de capitalización pre-2019.

## IC por factor

![IC por factor](factorial_ic_factores_2026-12-14.png)

{ic_md}

Momentum fundamental es el factor con mejor IC/t; momentum de precio y bajo riesgo tienen IC medio ≈0 con enorme varianza mensual (σ IC ≈0,17-0,18: meses de rotación con IC de ±0,4). Value e inversión, IC positivo pero hit rate <50 %: ganan en pocos meses grandes.

### Decay incremental (IC por semana, normalizado por √semanas)

![Decay IC](factorial_ic_decay_2026-12-14.png)

{decay_md}

Lectura: el IC se concentra en las semanas 2-4; la semana 1 es débil (reversión corta / ruido de ejecución) y a 5-13 semanas queda poco. Vida media efectiva corta: compatible con rotación semanal con banda, incompatible con rotación mensual lenta sin pérdida. Bajo riesgo tiene IC semana 1 muy negativo (−0,019): comprar baja volatilidad tras caídas sufre reversión inmediata.

### Correlaciones entre scores (media mensual cross-sectional)

{corr_md}

### IC por característica (descriptivo, sin selección ex post)

| Característica | Signo | IC medio | t HAC | Cobertura |
|---|---|---|---|---|
{char_md}

## Backtest sector/beta-neutral (bruto 200 %, cap ±2 %/nombre)

Costes: comisión 0,02 USD/acción + 6 pb spread/slippage por operación (mediana total ≈7,7 pb); financiación supuesta 1,5 %/año sobre NAV. Pesos ∝ score recortado a ±2, demean intra-sector y proyección beta-neutral iterativa.

{bt_md}

Notas: el sleeve de bajo riesgo sigue siendo el peor incluso beta-neutral (Sharpe −0,37, turnover mensual 55 %): en este universo/periodo, pagar por baja volatilidad residual no compensó. Momentum fundamental, el mejor sleeve (Sharpe 0,20, DD −11 %). El compuesto mensual (Sharpe {num(comp_m.sharpe,2)}) supera al semanal con banda ({num(comp_w.sharpe,2)}) en este backtest, pero con turnover mensual 36 % frente a 5,6 %/semana (≈24 %/mes equivalente): la banda cumple su función de contención de costes; la diferencia de Sharpe está dentro del ruido.

## Propuesta de inversión actual (11-12-2026)

Cartera objetivo en `cartera_factorial_objetivo_2026-12-14.csv`: {checks['n_long']} largos / {checks['n_short']} cortos, bruto {pct(checks['gross'],0)}, neto {checks['sum_weights']:.1e}, peso máximo {pct(checks['max_abs_weight'],2)}, beta ex ante {checks['ex_ante_beta']:.1e}, coste estimado de implantación desde cero ≈{num(checks['impl_cost_bps_nav'],1)} pb del NAV. Cobertura del compuesto: {pct(checks['coverage_composite'])} del universo.

**Recomendación de tamaño:** dado el Sharpe neto histórico y el DD de {pct(comp_w.max_dd)} a bruto 200 %, implantar a **bruto 100 %** (columna `peso_escalado_gross100`, vol esperada ≈4 % anual, DD histórico escalado ≈−18 %) o en paper hasta acumular evidencia en vivo. Banda de tolerancia: 25 pb por nombre en revisión semanal, como en el backtest.

### Neutralidad sectorial verificada

| Sector | Suma de pesos | Bruto sectorial |
|---|---|---|
{sec_md}

### Mayores largos

| Ticker | Sector | Peso | Score |
|---|---|---|---|
{pos_md(top)}

### Mayores cortos

| Ticker | Sector | Peso | Score |
|---|---|---|---|
{pos_md(bot)}

## Limitaciones

1. **Sesgo de supervivencia**: universo Zero actual aplicado a 2016-2026; los excluidos históricos no están. El Sharpe real ex ante habría sido menor.
2. Yahoo: ajustes de splits/dividendos no auditables; tickers reutilizados o cambiados pueden contaminar series concretas.
3. EDGAR: heterogeneidad de etiquetas, financieras/REIT con contabilidad distinta (mitigado por neutralización intra-sector, no eliminado), beneficio bruto 43 %, sin revisiones de analistas (momentum fundamental es sustituto vía SUE/aceleración/margen).
4. Financiación CFD supuesta, no observada: swaps reales de Darwinex por nombre pueden empeorar el neto, sobre todo en cortos ilíquidos. Verificar en MT5 antes de operar.
5. Sin CPCV/DSR/PBO ni holdout: 131 meses y {len(trials)} trials no sostienen una afirmación de alfa. El siguiente paso metodológico es CPCV sobre el compuesto congelado, no buscar variantes.

## Siguiente paso sugerido

Congelar esta especificación v2 en el cuaderno como hipótesis con sus {len(trials)} trials, correr CPCV + DSR/PBO, y en paralelo paper trading semanal con banda de 25 pb registrando slippage y swaps reales frente a los supuestos. Si el DSR no supera la puerta, la conclusión honesta es no asignar capital real a esta configuración.
"""
(YF/"informe_cartera_factorial_2026-12-14.md").write_text(report)
print("report bytes", len(report))
print(prop.shape, prop.peso_objetivo.sum(), prop.peso_objetivo.abs().sum())
