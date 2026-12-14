# Cartera factorial Darwinex Zero: análisis y propuesta sector-neutral
**Fecha:** 14-12-2026 · **Datos hasta:** cierre 11-12-2026 · **Universo:** 665 de 666 tickers (K sin datos: sin CIK en SEC y sin precio en Yahoo, compatible con exclusión de cotización; verificar si sigue invertible en Zero)

## Resumen ejecutivo (honesto)

- Se descargaron precios diarios ajustados 2014-2026 de **665 tickers + SPY** vía ml4t-data/Yahoo (2.103.659 filas) y fundamentales point-in-time de **662 CIK** de SEC EDGAR (companyfacts, regla filed+1, sin frames). Precio bruto adicional vía yfinance para capitalización histórica (desviación declarada).
- El compuesto de 6 factores con pesos prior (momentum 25 %, value 20 %, calidad 20 %, momentum fundamental 15 %, inversión 10 %, bajo riesgo 10 %), neutralizado por sector GICS nivel 1 y beta, bruto 200 %, rotación semanal con banda de 25 pb: **retorno neto 1.1 % anual, volatilidad 8.2 %, Sharpe 0,13, drawdown máximo -34.3 %** (2016-2026). Bruto de costes y financiación: 2.9 % anual, Sharpe 0,36. El arrastre costes+financiación es ≈1.9 % anual, dominado por la financiación supuesta (1,5 %/año sobre NAV).
- **La evidencia estadística es débil**: IC mensual del compuesto 0,0085 con t HAC 0,81 en 131 meses. Ningún factor supera t=1,5. Esto **no** es alfa validado; es una cartera prior razonable cuyo backtest en este universo y periodo apenas cubre costes. La propuesta de abajo debe tratarse como punto de partida para paper trading / tamaño reducido, no como estrategia demostrada.
- Trials registrados: **20** en `trials.jsonl` (10 v1 sin neutralización de beta, descartados por exposición beta −0,70 ex ante y bug de jerarquía de etiquetas de ingresos; 10 v2 beta-neutrales). Sin DSR/PBO calculado aún: con Sharpe neto 0,13 y 20 trials, el DSR sería claramente no significativo.

![Equity y drawdown](factorial_equity_drawdown_2026-12-14.png)

## Datos y cobertura

- Precios: símbolos por año de 599 (2014) a 666 (2026); el universo actual aplicado hacia atrás introduce **sesgo de supervivencia** y los nombres que aún no cotizaban entran tarde.
- EDGAR: 665/666 tickers con CIK (663 únicos; FOX/FOXA y GOOG/GOOGL comparten), 662 descargados (OZK devolvió 404). Cobertura actual: activos 100 %, SUE 99 %, flujo operativo TTM 96 %, ingresos TTM 90 %, beneficio bruto TTM **43 %** (condicional por sector, como se anticipó). TTM construido sumando trimestres, derivando el Q4 fiscal por diferencia de acumulados YTD de la misma vintage; flujos de caja diferenciando YTD.
- Desviaciones de la especificación: 27 características (sin compras de insiders, formularios 4 no procesados); momentum sectorial excluido del score neutral (la neutralización sectorial lo anula por construcción); precio bruto vía yfinance solo para capitalización; acciones diluidas como fallback de capitalización pre-2019.

## IC por factor

![IC por factor](factorial_ic_factores_2026-12-14.png)

| Factor | IC medio | t HAC | Hit rate | Meses |
|---|---|---|---|---|
| momentum | 0,0026 | 0,22 | 52.7 % | 131 |
| value | 0,0075 | 0,62 | 45.8 % | 131 |
| quality | 0,0042 | 0,53 | 54.2 % | 131 |
| investment | 0,0066 | 0,72 | 48.9 % | 131 |
| low_risk | -0,0014 | -0,09 | 50.4 % | 131 |
| fund_momentum | 0,0094 | 1,42 | 55.7 % | 131 |
| composite | 0,0085 | 0,81 | 58.8 % | 131 |

Momentum fundamental es el factor con mejor IC/t; momentum de precio y bajo riesgo tienen IC medio ≈0 con enorme varianza mensual (σ IC ≈0,17-0,18: meses de rotación con IC de ±0,4). Value e inversión, IC positivo pero hit rate <50 %: ganan en pocos meses grandes.

### Decay incremental (IC por semana, normalizado por √semanas)

![Decay IC](factorial_ic_decay_2026-12-14.png)

| Factor | Sem 1 | Sem 2 | Sem 3-4 | Sem 5-8 | Sem 9-13 |
|---|---|---|---|---|---|
| composite | 0,0050 | 0,0194 | 0,0054 | 0,0016 | 0,0053 |
| fund_momentum | 0,0122 | 0,0106 | 0,0043 | 0,0032 | 0,0034 |
| investment | 0,0035 | 0,0071 | -0,0036 | 0,0028 | 0,0019 |
| low_risk | -0,0185 | 0,0023 | 0,0114 | -0,0050 | 0,0001 |
| momentum | 0,0018 | 0,0146 | 0,0078 | 0,0007 | 0,0058 |
| quality | 0,0028 | 0,0121 | 0,0034 | -0,0011 | 0,0017 |
| value | 0,0032 | 0,0117 | -0,0040 | 0,0044 | 0,0024 |

Lectura: el IC se concentra en las semanas 2-4; la semana 1 es débil (reversión corta / ruido de ejecución) y a 5-13 semanas queda poco. Vida media efectiva corta: compatible con rotación semanal con banda, incompatible con rotación mensual lenta sin pérdida. Bajo riesgo tiene IC semana 1 muy negativo (−0,019): comprar baja volatilidad tras caídas sufre reversión inmediata.

### Correlaciones entre scores (media mensual cross-sectional)

| | momentum | value | quality | investment | low_risk | fund_momentum |
|---|---|---|---|---|---|---|
| momentum | 1,00 | -0,08 | 0,09 | -0,03 | 0,20 | 0,26 |
| value | -0,08 | 1,00 | 0,12 | 0,32 | 0,14 | -0,04 |
| quality | 0,09 | 0,12 | 1,00 | 0,16 | 0,19 | 0,08 |
| investment | -0,03 | 0,32 | 0,16 | 1,00 | 0,19 | -0,08 |
| low_risk | 0,20 | 0,14 | 0,19 | 0,19 | 1,00 | 0,05 |
| fund_momentum | 0,26 | -0,04 | 0,08 | -0,08 | 0,05 | 1,00 |

### IC por característica (descriptivo, sin selección ex post)

| Característica | Signo | IC medio | t HAC | Cobertura |
|---|---|---|---|---|
| payout_yield | + | 0,0138 | 1,46 | 94 % |
| cfy | + | 0,0122 | 1,13 | 93 % |
| share_issuance | − | 0,0099 | 1,27 | 85 % |
| ey | + | 0,0089 | 0,93 | 92 % |
| roe | + | 0,0086 | 1,22 | 87 % |
| sp | + | 0,0075 | 0,67 | 83 % |
| rev_accel | + | 0,0071 | 1,14 | 87 % |
| margin_change | + | 0,0066 | 1,27 | 72 % |
| gp_assets | + | 0,0058 | 0,57 | 42 % |
| op_assets | + | 0,0057 | 0,74 | 74 % |
| ebitda_ev | + | 0,0047 | 0,41 | 73 % |
| sue | + | 0,0045 | 0,75 | 91 % |
| resid_vol | − | 0,0044 | 0,39 | 93 % |
| fcf_margin | + | 0,0034 | 0,48 | 75 % |
| mom6_1 | + | 0,0032 | 0,30 | 94 % |
| max5 | − | 0,0025 | 0,23 | 94 % |
| accruals | − | 0,0015 | 0,28 | 91 % |
| resid_mom | + | 0,0009 | 0,07 | 93 % |
| dist52 | + | 0,0001 | 0,01 | 93 % |
| asset_growth | − | -0,0012 | -0,14 | 93 % |
| capex_dev | − | -0,0021 | -0,35 | 83 % |
| bm | + | -0,0034 | -0,33 | 94 % |
| down_vol | − | -0,0048 | -0,34 | 93 % |
| debt_issuance | − | -0,0064 | -1,42 | 73 % |
| leverage | − | -0,0065 | -1,17 | 75 % |
| beta | − | -0,0089 | -0,53 | 93 % |

## Backtest sector/beta-neutral (bruto 200 %, cap ±2 %/nombre)

Costes: comisión 0,02 USD/acción + 6 pb spread/slippage por operación (mediana total ≈7,7 pb); financiación supuesta 1,5 %/año sobre NAV. Pesos ∝ score recortado a ±2, demean intra-sector y proyección beta-neutral iterativa.

| Trial | Ret. anual | Vol | Sharpe | Max DD | Turnover | Beta SPY |
|---|---|---|---|---|---|---|
| sleeve_momentum_monthly | 0.7 % | 10.9 % | 0,07 | -19.5 % | 43.0 %/mes | -0,06 |
| sleeve_value_monthly | -0.2 % | 8.2 % | -0,02 | -45.7 % | 25.4 %/mes | 0,07 |
| sleeve_quality_monthly | -1.5 % | 5.9 % | -0,25 | -22.8 % | 19.0 %/mes | -0,08 |
| sleeve_investment_monthly | -1.2 % | 6.8 % | -0,18 | -37.0 % | 23.2 %/mes | -0,01 |
| sleeve_low_risk_monthly | -2.6 % | 7.0 % | -0,37 | -33.4 % | 55.1 %/mes | -0,10 |
| sleeve_fund_momentum_monthly | 1.0 % | 5.1 % | 0,20 | -10.9 % | 43.1 %/mes | -0,09 |
| composite_monthly | 1.5 % | 7.9 % | 0,19 | -34.1 % | 36.5 %/mes | -0,08 |
| composite_weekly_band25bp | 1.1 % | 8.2 % | 0,13 | -34.3 % | 5.6 %/sem | -0,04 |
| price_only_weekly_band25bp | 1.0 % | 12.0 % | 0,08 | -27.3 % | 8.3 %/sem | — |
| composite_weekly_gross_nocost | 2.9 % | 8.2 % | 0,36 | -27.5 % | nan %/mes | — |

Notas: el sleeve de bajo riesgo sigue siendo el peor incluso beta-neutral (Sharpe −0,37, turnover mensual 55 %): en este universo/periodo, pagar por baja volatilidad residual no compensó. Momentum fundamental, el mejor sleeve (Sharpe 0,20, DD −11 %). El compuesto mensual (Sharpe 0,19) supera al semanal con banda (0,13) en este backtest, pero con turnover mensual 36 % frente a 5,6 %/semana (≈24 %/mes equivalente): la banda cumple su función de contención de costes; la diferencia de Sharpe está dentro del ruido.

## Propuesta de inversión actual (11-12-2026)

Cartera objetivo en `cartera_factorial_objetivo_2026-12-14.csv`: 336 largos / 329 cortos, bruto 200 %, neto 0.0e+00, peso máximo 1.22 %, beta ex ante 1.1e-16, coste estimado de implantación desde cero ≈18,9 pb del NAV. Cobertura del compuesto: 98.5 % del universo.

**Recomendación de tamaño:** dado el Sharpe neto histórico y el DD de -34.3 % a bruto 200 %, implantar a **bruto 100 %** (columna `peso_escalado_gross100`, vol esperada ≈4 % anual, DD histórico escalado ≈−18 %) o en paper hasta acumular evidencia en vivo. Banda de tolerancia: 25 pb por nombre en revisión semanal, como en el backtest.

### Neutralidad sectorial verificada

| Sector | Suma de pesos | Bruto sectorial |
|---|---|---|
| Consumo básico | 0.00e+00 | 10.8 % |
| Consumo discrecional | -3.47e-18 | 29.0 % |
| Energía | 0.00e+00 | 7.3 % |
| Finanzas | 5.20e-18 | 27.5 % |
| Industriales | -3.47e-18 | 29.7 % |
| Inmobiliario | 0.00e+00 | 2.3 % |
| Materiales | 0.00e+00 | 13.1 % |
| Salud | -1.73e-18 | 29.5 % |
| Servicios de comunicación | 1.73e-18 | 10.4 % |
| Tecnología de la información | 0.00e+00 | 34.2 % |
| Utilities | 0.00e+00 | 6.2 % |

### Mayores largos

| Ticker | Sector | Peso | Score |
|---|---|---|---|
| MU | Tecnología de la información | 1.22 % | 1,32 |
| EQH | Finanzas | 0.96 % | 1,62 |
| MPC | Energía | 0.94 % | 2,15 |
| EXEL | Salud | 0.92 % | 2,59 |
| CROX | Consumo discrecional | 0.90 % | 2,30 |
| THC | Salud | 0.87 % | 2,58 |
| HELE | Consumo básico | 0.85 % | 1,32 |
| APA | Energía | 0.79 % | 2,29 |
| JLL | Inmobiliario | 0.78 % | 1,35 |
| SWK | Industriales | 0.77 % | 1,47 |
| RNG | Tecnología de la información | 0.74 % | 1,87 |
| TREX | Industriales | 0.71 % | 1,27 |
| LNC | Finanzas | 0.71 % | 1,21 |
| GM | Consumo discrecional | 0.69 % | 1,45 |
| PGNY | Salud | 0.69 % | 2,39 |
| TTC | Industriales | 0.68 % | 1,79 |
| CCK | Materiales | 0.68 % | 1,75 |
| NUE | Materiales | 0.67 % | 1,43 |
| ST | Tecnología de la información | 0.67 % | 1,28 |
| PFG | Finanzas | 0.66 % | 1,33 |

### Mayores cortos

| Ticker | Sector | Peso | Score |
|---|---|---|---|
| BFAM | Consumo discrecional | -1.15 % | -1,88 |
| CAR | Industriales | -0.99 % | -1,96 |
| IONS | Salud | -0.98 % | -3,49 |
| CABO | Servicios de comunicación | -0.94 % | -2,41 |
| FMC | Materiales | -0.92 % | -3,20 |
| ALNY | Salud | -0.90 % | -3,05 |
| WHR | Consumo discrecional | -0.84 % | -2,20 |
| SWKS | Tecnología de la información | -0.81 % | -1,63 |
| NOW | Tecnología de la información | -0.81 % | -1,38 |
| GIS | Consumo básico | -0.80 % | -1,47 |
| ZS | Tecnología de la información | -0.79 % | -1,69 |
| BSX | Salud | -0.79 % | -1,47 |
| TPL | Energía | -0.77 % | -2,01 |
| AXON | Industriales | -0.77 % | -2,95 |
| WYNN | Consumo discrecional | -0.77 % | -1,58 |
| NET | Tecnología de la información | -0.76 % | -1,85 |
| AON | Finanzas | -0.76 % | -1,21 |
| GPN | Finanzas | -0.76 % | -1,63 |
| TNDM | Salud | -0.76 % | -1,87 |
| TTWO | Servicios de comunicación | -0.76 % | -1,50 |

## Limitaciones

1. **Sesgo de supervivencia**: universo Zero actual aplicado a 2016-2026; los excluidos históricos no están. El Sharpe real ex ante habría sido menor.
2. Yahoo: ajustes de splits/dividendos no auditables; tickers reutilizados o cambiados pueden contaminar series concretas.
3. EDGAR: heterogeneidad de etiquetas, financieras/REIT con contabilidad distinta (mitigado por neutralización intra-sector, no eliminado), beneficio bruto 43 %, sin revisiones de analistas (momentum fundamental es sustituto vía SUE/aceleración/margen).
4. Financiación CFD supuesta, no observada: swaps reales de Darwinex por nombre pueden empeorar el neto, sobre todo en cortos ilíquidos. Verificar en MT5 antes de operar.
5. Sin CPCV/DSR/PBO ni holdout: 131 meses y 20 trials no sostienen una afirmación de alfa. El siguiente paso metodológico es CPCV sobre el compuesto congelado, no buscar variantes.

## Siguiente paso sugerido

Congelar esta especificación v2 en el cuaderno como hipótesis con sus 20 trials, correr CPCV + DSR/PBO, y en paralelo paper trading semanal con banda de 25 pb registrando slippage y swaps reales frente a los supuestos. Si el DSR no supera la puerta, la conclusión honesta es no asignar capital real a esta configuración.
