# Estudio v3 (2026-12-15)
Resultado: Sharpe neto -0,19 (2012-2026). Segun la regla fijada de antemano, el compuesto se archiva.

Orden: `download_prices_v3.py`, `v3.py fund`, `v3.py panel`, `v3.py controles`, `backtest_v3.py`.
- Requiere `study_2026-12-14/data/edgar_companyfacts` (descargar con `download_edgar.py`).
- Los controles leen `/tmp/v/caps.csv` (copia: `data/yahoo_marketcap_2026-12-15.csv`) y `/home/claude/contraste_osap.py` (copia en la raiz). Ajustar esas dos rutas si se repiten.
- `output/congelado.sha256` fija el codigo y el panel usados. `backtest_v3.py` no se ejecuta dos veces.
