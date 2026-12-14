# Especificación de 6 factores y 28 características con datos gratuitos

Universo: 666 acciones identificadas de Darwinex Zero (14-12-2026). Taxonomía y prior: temas Jensen-Kelly-Pedersen. Diccionario de variables: espíritu Chen-Pelger-Zhu. Construcción: precios ml4t-data/Yahoo + fundamentales SEC EDGAR XBRL point-in-time. Estado: propuesta para congelar antes de mirar ningún IC; no registrada aún en el cuaderno.

## Auditoría de viabilidad EDGAR (14-12-2026)

Cruce de las 666 con `company_tickers.json` de la SEC y cobertura de etiquetas XBRL en el frame 2026Q3 (flujos trimestrales / saldos instantáneos), salvo indicación anual:

- **665/666 tickers con CIK**; 663 CIK únicos. FOX/FOXA y GOOG/GOOGL comparten CIK (fundamentales una vez, capitalización sumando clases). Sin CIK: **K** — revisar si sigue siendo invertible en Zero o es un resto de la tabla.
- Cobertura sobre 663 CIK: Assets 94,6 %; NetIncomeLoss 83,1 %; EPS diluido 85,5 %; acciones en circulación (dei) 85,5 %; StockholdersEquity 89,1 %; ingresos (unión de `RevenueFromContractWithCustomerExcludingAssessedTax` y `Revenues`) 82,5 %; OperatingIncomeLoss 69,4 % trimestral y 79,3 % anual 2025.
- **GrossProfit solo 43,4 % anual**: beneficio bruto/activos no puede ser característica universal; muchas empresas (financieras, servicios) no lo reportan. Debe ser condicional por sector o sustituirse por rentabilidad operativa.
- Flujo de caja operativo: 8,1 % en frame trimestral pero **96,7 % anual 2025**; capex 71,6 % anual. No es falta de dato: el estado de flujos se reporta acumulado year-to-date, no por trimestre aislado. El TTM exige diferenciar acumulados de la misma vintage.
- LongTermDebtNoncurrent 45,6 %: la deuda exige jerarquía de etiquetas (corriente + no corriente, deuda total, arrendamientos) declarada ex ante.

Advertencia: los frames devuelven el último hecho presentado que mejor encaja con el periodo, sin fecha `filed`; sirven para auditar cobertura, **nunca para backtest**. El panel point-in-time se construye desde `companyfacts`/`companyconcept`, donde cada hecho trae `filed`, `form` y `accn`, y se toma la vintage conocida en la fecha de decisión.

## Reglas point-in-time (congelar antes del embudo)

1. Un hecho entra en el panel en `filed + 1 día de negociación` (embargo conservador frente a presentaciones tras el cierre). Nunca por fin de periodo fiscal.
2. Reexpresiones: solo desde su propio `filed`; prohibido sobrescribir historia con el valor final.
3. TTM de flujos de resultados: suma de 4 trimestres de ~90 días de la misma vintage; Q4 = ejercicio completo − acumulado 9M. Flujos de caja: diferenciar acumulados YTD dentro de la misma vintage.
4. Capitalización: acciones (dei, fecha de portada) × precio del día de decisión, ajustando splits de forma coherente con el precio ajustado; clases duales agregadas.
5. Ausente ≠ cero. Cada característica lleva puerta de cobertura (p. ej. ≥70 % del universo o ≥70 % dentro de su sector si es condicional) y el compuesto renormaliza pesos entre características presentes según regla pre-declarada, no según IC observado.
6. Transformación: winsorización 1/99 por fecha, rango gaussiano, residualización por sector GICS nivel 1 (nivel 2 donde haya masa) y tamaño; value además residualizado contra reversión de 1 mes, no contra momentum 12-1.
7. Toda jerarquía de etiquetas alternativas y todo cambio de definición tras ver IC cuenta como trial para DSR/PBO.

## Las 28 características

### 1. Momentum residual (precios diarios, actualización diaria, opera en rotación semanal)
1. Momentum 12-1 residual frente a mercado y sector (+)
2. Momentum 6-1 (+)
3. Distancia al máximo de 52 semanas (+)
4. Momentum sectorial GICS 12-1 (+)

### 2. Value compuesto (precio actual en el denominador; fundamentales TTM)
5. Earnings yield: beneficio neto TTM / capitalización (+)
6. Cash-flow yield: flujo operativo TTM / capitalización (+)
7. Book-to-market: patrimonio / capitalización (+)
8. Sales-to-price: ingresos TTM / capitalización (+)
9. EBITDA/EV: (operativo + D&A) TTM / (capitalización + deuda neta) (+)

### 3. Rentabilidad / calidad (EDGAR trimestral, TTM o último saldo)
10. Beneficio bruto / activos — condicional por sector, cobertura 43 % (+)
11. Beneficio operativo / activos (+)
12. ROE: beneficio neto TTM / patrimonio medio (+)
13. Margen FCF: (flujo operativo − capex) TTM / ingresos TTM (+)
14. Accruals: (beneficio neto − flujo operativo) TTM / activos (−)
15. Apalancamiento: deuda total / activos (−), con jerarquía de etiquetas

### 4. Inversión / emisión (EDGAR, variación interanual)
16. Crecimiento de activos (−)
17. Capex / activos, desviación frente a su media de 3 años (−)
18. Emisión neta de acciones: variación de acciones en circulación ajustada por splits (−)
19. Emisión neta de deuda: variación de deuda total / activos (−)
20. Payout yield: (dividendos + recompras) TTM / capitalización (+)

### 5. Bajo riesgo (precios diarios, ventana 1 año)
21. Volatilidad residual frente a mercado (−)
22. Beta de mercado (−)
23. Volatilidad a la baja (−)
24. MAX: media de los 5 mayores retornos diarios del mes (−)

### 6. Momentum fundamental (EDGAR + formularios 4, evento)
25. SUE: sorpresa de EPS frente al mismo trimestre del año anterior, escalada por su desviación histórica (+)
26. Aceleración de ingresos: crecimiento interanual del trimestre − media de los 4 anteriores (+)
27. Cambio de margen operativo interanual (+)
28. Compras netas de insiders (formularios 4, 6 meses) / capitalización (+)

Controles, no factores: tamaño, ADV/liquidez, beta (también en 5), sector GICS, reversión 1 semana/1 mes para limpieza y timing dentro de la banda de tolerancia.

## Limitaciones declaradas

- Yahoo + universo actual de 666 aplicado hacia atrás: sesgo de supervivencia; estudio de pipeline, no defendible final sin universo point-in-time.
- XBRL sólido desde 2009; heterogeneidad de etiquetas y contabilidad financiera/REIT distinta: definiciones sector-condicionales o neutralización intra-sector, nunca pooling ingenuo.
- Sin I/B/E/S no hay revisiones de analistas gratuitas fiables; el factor 6 es el sustituto (SUE + insiders), con decay probablemente más corto: su vida media debe pasar el embudo frente a la cadencia semanal con banda.
- OSAP/JKP validan mecanismo y definiciones en el mercado amplio; la selección final pasa el embudo sobre las 666 con costes Darwinex (0,02 USD/acción, swaps, financiación de cortos).

Fuentes: documentación de APIs EDGAR de la SEC (companyfacts/companyconcept/frames, semántica de `filed` y de frames como último hecho presentado); auditoría propia del 14-12-2026 sobre la lista de 666.
