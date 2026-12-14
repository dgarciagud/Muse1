# Cartera factorial S&P 500 — capa de datos ML4T

Entorno de trabajo para el estudio factorial vinculado al cuaderno
«Cartera factorial S&P 500 para Darwinex Zero».

## Stack

- Python 3.12.3
- `ml4t-data==0.4.1` con extra `yahoo` (Stefan Jansen, Machine Learning
  for Trading, 3rd edition)
- Proveedores previstos: YahooFinanceProvider (prototipo, sin clave),
  FamaFrenchProvider y AQRProvider (factores), Tiingo/EODHD/Massive/Alpaca
  y FRED (autenticados, claves solo por variables de entorno)
- Librerías compañeras previstas: ml4t-engineer, ml4t-diagnostic,
  ml4t-backtest

## Prueba de humo verificada (14 dic 2026)

`YahooFinanceProvider().fetch_ohlcv('AAPL', '2024-01-01', '2024-02-01')`
devolvió 22 filas diarias con esquema Polars:
`timestamp, symbol, open, high, low, close, volume`.
El `close` viene ajustado (sin columna adj_close separada).

Nota de entorno: en esta VM hay que simplificar `NO_PROXY` a
`localhost,127.0.0.1` al ejecutar, porque el valor por defecto con
direcciones IPv6 entre corchetes rompe el parsing de httpx en
ml4t-data 0.4.1. Yahoo además tardó y reintentó (timeouts de
cookie/crumb) antes de entregar los datos: para descargar ~500
nombres habrá que cachear en Parquet y asumir reintentos.

## Límites declarados

- Yahoo: survivorship bias y ajustes no auditables; válido para validar
  la tubería y factores de precio, no como dataset final defendible.
- ML4T no aporta constituyentes históricos point-in-time del S&P 500,
  ni mapeo/disponibilidad histórica de instrumentos en Darwinex Zero,
  ni fundamentales point-in-time (alternativa: Chen-Pelger-Zhu), ni
  costes/financiación de CFD en Darwinex.

## Panel de factores de precio (14 dic 2026)

`build_price_panel.py` descarga con `fetch_batch_ohlcv` de ml4t-data y
construye `data/panel_price_monthly.parquet` (señales a cierre de mes:
mom_12_1, mom_6_1, rev_1m, vol_21d/63d, adv_21d; etiqueta fwd_ret_1m).
Probado con 20 nombres líquidos, 2015-2024: 50.320 filas diarias,
2.400 filas de panel, 2.140 utilizables con mom_12_1. El script no
evalúa nada, así que no consume trial; cualquier IC/backtest sobre el
panel debe registrarse en trials.jsonl. Nota: hay que simplificar
también `no_proxy` en minúsculas, no solo `NO_PROXY`.
