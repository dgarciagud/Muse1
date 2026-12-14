# Cartera factorial — Darwinex Zero

Investigación de estrategias factoriales sobre el universo de acciones USA de
Darwinex Zero (667 nombres en la tabla oficial consultada el 2026-12-14;
666 identificados), para crear un Darwin invertible. Rotación semanal con
banda de tolerancia.

## Qué hay aquí

- `docs/especificacion-6-factores-datos-gratuitos.md` — especificación de los
  6 factores y sus características (precios + EDGAR point-in-time).
- `study_2026-12-14/scripts/` — descarga (ml4t-data/Yahoo, EDGAR), construcción
  de fundamentales, análisis y generación del informe.
- `study_2026-12-14/trials.jsonl` — registro honesto de trials (20 en el
  primer estudio, incluidos los descartados). Todo lo que se pruebe cuenta
  para DSR/PBO.
- `study_2026-12-14/output/` — tablas pequeñas de resultados (IC, decay,
  correlaciones, resumen de backtest, checks de la propuesta).
- `reports/` — informe del 2026-12-14, cartera objetivo a 2026-12-11,
  gráficos y CSV de sectores GICS (aproximación corregida a mano, no la
  clasificación oficial licenciada de MSCI/S&P).
- `data/` — listas del universo Darwinex Zero e índices S&P a 2026-12-14 y
  mapeo sectorial.

## Qué NO hay (a propósito)

Los Parquet de precios/fundamentales (~2,8 GB) y el entorno virtual quedan
fuera (`.gitignore`): se regeneran con los scripts de descarga. Las claves
de API, si se usan proveedores autenticados, van por variables de entorno,
nunca en el repo.

## Resultado del primer estudio (2026-12-14)

Evidencia débil: compuesto beta y sector neutral, bruto 200 %, banda semanal
de 25 pb, neto de costes y financiación supuesta: +1,1 % anual, Sharpe 0,13,
drawdown máximo −34,3 %, IC mensual 0,0085 (t HAC 0,81). No es alfa
validado. Limitaciones: sesgo de supervivencia (universo actual aplicado
hacia atrás), ajustes de Yahoo no auditables, heterogeneidad XBRL,
financiación CFD supuesta y no observada, sin CPCV/DSR/PBO ni holdout aún.

Siguiente puerta: congelar la especificación, correr CPCV + DSR/PBO y paper
trading registrando swaps y slippage reales antes de asignar capital.

## Entorno

Python 3.12, `ml4t-data==0.4.1` (extra `yahoo`) como capa de acceso a datos.
Detalle y caveats en `docs/ml4t-entorno.md`.
