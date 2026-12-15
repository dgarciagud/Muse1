# Réplica independiente de los estudios de Muse1

Encargo para Claude Code. Repositorio: `dgarciagud/Muse1` (público), rama `estudio-v3-v4`.

**Objetivo:** comprobar si los resultados son correctos, no mejorarlos. Son seis estudios.

| Orden | Estudio | Coste |
| --- | --- | --- |
| A | Tendencia con ETFs | Minutos, solo Yahoo |
| B | Agrupación de factores OSAP | Minutos, OSAP y Yahoo |
| C | Contraste de características con OSAP | Largo, necesita SEC (unos 2,4 GB) |
| D | Cartera de seis factores (v3) | Largo, mismos datos que C |
| E | Cribado unitario con BH y sombras circulares | Medio, tras D |
| F | Cartera bayesiana de 17 factores (v4) | Largo, tras D |

## 1. Reglas

1. Trabaja en una carpeta nueva. No modifiques los estudios existentes ni hagas push.
2. No añadas nada a `study_2026-12-14/trials.jsonl`: son réplicas, no pruebas nuevas.
3. Escribe tu propio código a partir de este documento. No leas `analysis.py`, `v3.py`, `factores_v4.py`, `cartera_v4.py`, `cribado_osap.py`, `contraste_osap.py` ni `tendencia.py` hasta tener tus resultados. Sí puedes usar los archivos de datos y el diccionario de etiquetas XBRL que se citan aquí.
4. Hasta tener tus resultados, no abras `resultados_referencia_muse1.md`, las carpetas `output`, los `README.md` de los estudios ni `reports/informe_v3_v4_2026-12-15.md`: contienen los del original. `trials.jsonl` también; léelo solo al final, para calcular el DSR.
5. No cambies parámetros para acercarte a las cifras ni para mejorar el resultado.
6. Si algo es ambiguo, elige la lectura más literal, anótala y sigue.
7. La SEC exige un email de contacto en el `User-Agent`. Pídeselo a David antes de descargar.

## 2. Convenciones comunes

- **Precios:** Yahoo con `yfinance`, `auto_adjust=False`. `Adj Close` para retornos; `Close` para capitalización y costes. Ojo: `Close` ya está ajustado por splits.
- **Precio real cotizado** en la fecha t: `Close(t)` × producto de los eventos de `Stock Splits` con fecha posterior a t.
- **Ejecución:** señal con datos hasta el cierre de t; operación al cierre de la sesión siguiente. Cada periodo va de ejecución a ejecución y el último acaba el 11-12-2026.
- **Deriva:** entre rebalanceos los pesos evolucionan con los retornos, divididos por (1 + retorno neto).
- **Costes por activo, en pb sobre lo negociado:** 0,02 / precio real × 10.000 + diferencial.
- **Retorno anual:** media por periodo × q. **Volatilidad:** desviación (ddof = 1) × √q. Sharpe = cociente, sin restar letras. q = 52 semanal, 12 mensual.
- **IC 95 % del Sharpe:** S ± 1,96 × √((1 + S²/(2q)) / (n/q)).
- **DSR:** Bailey y López de Prado, con asimetría y curtosis de los retornos. El Sharpe máximo esperado usa la desviación (ddof = 1) de los Sharpe de `trials.jsonl` anteriores a cada estudio, excluidos los que llevan `nocost` en el nombre, y N = ese número + 1. N es 19 en v3, 20 en v4 y 21 en ETFs.
- **Número efectivo de factores:** (Σλ)² / Σλ², con λ los autovalores de la matriz de correlaciones.

## 3. Estudio A. Tendencia con ETFs

**Universo y grupos**

- Bolsa e inmobiliario: SPY, EFA, EEM, IYR, XLE.
- Bonos: TLT, TIP, EMB.
- Metales: GLD, SLV.

**Reglas**

1. Precios desde 1998. Fechas de señal: última sesión de cada mes, del 30-12-2005 a la última con sesión posterior antes del 11-12-2026.
2. Un ETF está disponible si tiene precio en la señal y 12 cierres de mes antes, y al menos 55 de las 60 últimas rentabilidades diarias.
3. Señal: media de tres signos, uno por plazo (1, 3 y 12 meses). Cada signo es el de la rentabilidad total del ETF menos la de las letras. Las letras se acumulan a diario con `^IRX`/100 × días naturales/365.
4. Peso base: (1 / número de ETFs disponibles del grupo) / desviación de 60 sesiones. Se normaliza para que sume 100 %. Máximo del 20 % por ETF, repartiendo el exceso entre los demás en proporción a su peso.
5. Objetivo = peso base × señal.
6. Se negocia un ETF si el cambio supera el 1 % del patrimonio, si su peso actual pasa del 20 %, si el objetivo es 0 y hay posición, o en la primera fecha. Si el bruto supera el 100 %, se escala todo.
7. Costes: comisión común + 5 pb. Sin límite máximo. Financiación, préstamo y efectivo al 0 %.

**Referencia pasiva:** mismos pesos base con señal siempre igual a +1 y las mismas reglas.

**Salidas:** métricas comunes; regresión de la estrategia sobre la pasiva (alfa anual, t por MCO, beta); Sharpe con un 1 % anual sobre los cortos; resultado por año.

**Regla de decisión fijada antes:** Sharpe ≤ 0, se archiva; Sharpe > 0 sin DSR ≥ 0,95 y alfa con t ≥ 2, no demostrado.

## 4. Datos de acciones (estudios C a F)

### Universo

- `data/darwinex_zero_stocks_2026-12-14.txt`, sin el ticker K: 665 acciones. BRKb es BRK-B en Yahoo.
- Sector: columna `sector_gics` de `data/darwinex_zero_por_sector_2026-12-14.csv`.
- CIK: `study_2026-12-14/data/ticker_cik.json`, clave `mapping`.
- Es la lista actual aplicada hacia atrás: hay sesgo de supervivencia.

### Fundamentales de la SEC

- `https://data.sec.gov/api/xbrl/companyfacts/CIK##########.json`. Etiquetas: diccionario `TAG_GROUPS` de `study_2026-12-14/scripts/build_fundamentals.py`.
- **Fecha de conocimiento:** solo hechos con `filed` ≤ fecha de la foto − 1 día. Si hay varias versiones, la última presentada hasta entonces.
- **Trimestres:** hechos de 60 a 120 días. Los que falten se obtienen restando acumulados con el mismo inicio de ejercicio. En flujos de caja, capex, dividendos y recompras se usa siempre la resta de acumulados.
- **TTM:** suma de los 4 últimos trimestres, si el último tiene menos de 200 días, los extremos distan entre 240 y 400 días y ningún hueco supera los 150.
- **Hace un año:** saldo más cercano a 365 días antes, con ±60 días de tolerancia.
- **Fotos** a fin de mes natural. Cada señal usa la última foto con fecha igual o anterior.

### Acciones en circulación (versión corregida)

1. **Splits y escisiones.** Yahoo anota escisiones como splits. Se considera split real si el ratio o su inverso es múltiplo de 1, 1/2 o 1/4 con tolerancia del 0,1 %. El resto no cambia las acciones, salvo estas partes reales comprobadas: MSI 2011-01-04 1/7; LDOS 2013-09-30 1/4; DD 2019-06-03 1/3; HLT 2017-01-04 1/3; ENOV 2022-04-05 1/3; HON 2026-06-29 1/2; AA 2016-11-01 1/3; ITT 2011-11-01 1/2; JCI 2016-09-06 0,955; GOOGL 2014-04-03 2; ZG 2015-08-17 3; SNX 2020-12-01 1.
2. **Fuente principal:** acciones de portada (`dei:EntityCommonStockSharesOutstanding`), de menos de 400 días.
3. **Respaldo:** media diluida publicada directamente, de 80 a 100 días o de 350 o más. Nunca por resta. Sustituye también a la portada si es más de 120 días posterior, o si es posterior y la contradice en más de 3 veces.
4. **Depuración causal.** En orden de presentación, cada dato se compara en base común con la mediana de los 5 últimos aceptados:
   - si difiere en un factor de 1.000 o 1.000.000 (tolerancia 2×), de 10 (15 %) o en el ratio de un split cercano (15 %), se reescala;
   - si aun así difiere en más de 20 veces, o queda fuera de 1 millón a 30.000 millones de acciones, se descarta;
   - si dos informes seguidos coinciden en un nivel nuevo, se acepta, salvo que parezca un error de escala de 1.000 o 1.000.000 y ya haya 4 o más datos.
5. **Capitalización en t** = acciones en base real a t × precio real cotizado en t.
6. El BPA de cada hecho se divide por los splits reales posteriores a su presentación.
7. IBKR, VIRT y RRR se excluyen siempre.

### Características

| Grupo | Característica | Definición |
| --- | --- | --- |
| Precio | Momentum 12-1 | P(t−21)/P(t−273) − 1, en sesiones |
| Precio | Momentum 6-1 | P(t−21)/P(t−147) − 1 |
| Precio | Momentum residual | Momentum 12-1 menos la media del resto del sector |
| Precio | Máximo de 52 semanas | P / máximo de 252 sesiones |
| Precio | Beta, volatilidad residual | Regresión sobre SPY, 252 sesiones |
| Precio | Volatilidad a la baja | Raíz de la media de min(r, 0)², 252 sesiones |
| Precio | MAX | Media de los 5 mayores retornos de 21 sesiones |
| Value | Beneficio/precio | Beneficio TTM / capitalización, **solo si es positivo** |
| Value | Cash-flow yield, ventas/precio | Flujo operativo TTM, ingresos TTM / capitalización |
| Value | Book-to-market | Patrimonio / capitalización |
| Value | EBITDA/EV | (Resultado operativo + amortización) / (capitalización + deuda − caja) |
| Value | Payout yield | (Dividendos + recompras) / capitalización |
| Calidad | Beneficio bruto, operativo | TTM / activos |
| Calidad | ROE | Beneficio TTM / patrimonio positivo |
| Calidad | Margen de FCF | (Flujo operativo − capex) / ingresos |
| Calidad | Accruals | (Beneficio − flujo operativo) / activos |
| Calidad | Apalancamiento | Activos / patrimonio positivo |
| Inversión | Crecimiento de activos, emisión de acciones | Valor / valor de hace un año − 1 |
| Inversión | Emisión de deuda | Variación anual de deuda / activos |
| Inversión | Capex | (Capex TTM − media de los capex anuales previos, 2 o 3) / activos |
| Mom. fund. | SUE | Última diferencia interanual del BPA trimestral / desviación de las 7 anteriores; mínimo 9 trimestres |
| Mom. fund. | Aceleración de ingresos | Crecimiento interanual último − media de los 4 anteriores |
| Mom. fund. | Cambio de margen | Margen operativo trimestral − el de hace un año |

### Normalización de cada fecha

1. Recorte al 1/99 %.
2. Rango percentil, recortado a 0,001-0,999, y cuantil normal.
3. Restar la media del sector.
4. Residuo de una regresión con constante sobre el z de log(capitalización). En value, también sobre el z del retorno de 21 sesiones.
5. Estandarizar (ddof = 0).

## 5. Datos de OSAP

Publicación 2026.10, en `https://huggingface.co/datasets/OpenSourceAP/CrossSection/resolve/Data-Release-2026.10/Portfolios/`:

- `Full%20Sets%20OP/PredictorLSretWide.parquet`: carteras originales.
- `Full%20Sets%20Alt/PredictorAltPorts_LiqScreen_ME_gt_NYSE20pct.parquet`: sin empresas pequeñas; usar `port == 'LS'`.

Documentación y código: `https://github.com/OpenSourceAP/CrossSection` (`SignalDoc.csv` y `Signals/pyCode/Predictors`). Las carteras ya vienen con el signo de la literatura.

**Equivalencias:** beneficio/precio EP; cash-flow yield cfp; book-to-market BM; ventas/precio SP; EBITDA/EV EntMult; payout PayoutYield; beneficio bruto GP; ROE RoE; beneficio operativo OperProf; accruals Accruals; apalancamiento BookLeverage; activos AssetGrowth; emisión de acciones ShareIss1Y; emisión de deuda NetDebtFinance; capex grcapx3y; momentum 12-1 Mom12m; 6-1 Mom6m; máximo de 52 semanas High52; momentum residual ResidualMomentum; volatilidad residual IdioVolAHT; beta Beta; MAX MaxRet; SUE EarningsSurprise; aceleración de ingresos RevenueSurprise.

**Sin equivalente:** margen de FCF, volatilidad a la baja y cambio de margen.

## 6. Estudio B. Agrupación de factores OSAP

1. Carteras sin empresas pequeñas, de julio de 1972 a diciembre de 2011. Solo señales con `Cat.Data` igual a Accounting, Price o Trading y al menos 470 meses.
2. Descontar el mercado: regresión mensual sobre el retorno de `^GSPC`.
3. Distancia 1 − |correlación|, enlace medio, 30 grupos. El grupo mayor se subdivide en 12.
4. Elegir representantes por facilidad de cálculo y calidad de datos, sin mirar rentabilidades y sin pares con correlación de 0,80 o más.

**Nota:** en el original, la serie mensual de `^GSPC` empezaba en 1985, así que la agrupación usó 1985-2011. Repítela así y, además, con 1972-2011 a partir de datos diarios. El paso 4 incluye criterio humano: comprueba que la lista del estudio F cumple la regla, no que sea la única posible.

## 7. Estudio C. Contraste con OSAP

1. Señal a la última sesión de cada mes, de diciembre de 2015 a noviembre de 2026. Retorno de cierre de mes a cierre de mes siguiente.
2. Por característica: quintiles equiponderados, largo el 20 % mejor y corto el 20 % peor, sin neutralizar. Mínimo 100 valores.
3. Signos: positivos en momentum, máximo de 52 semanas, value, calidad, SUE e ingresos; negativos en accruals, apalancamiento, activos, emisiones, capex, volatilidad residual y MAX. Beta con signo positivo, el de OSAP.
4. Correlación mensual con la cartera de OSAP equivalente y su IC por Fisher. Umbrales previos: pasa ≥ 0,50; revisar 0,20-0,50; falla < 0,20.
5. Hacerlo con dos versiones:
   - **Con errores (v2):** acciones de portada sin ajustar × `Close`; si faltan, acciones diluidas del último trimestre, incluido el cuarto obtenido por resta. Beneficio/precio incluye negativos. Apalancamiento = deuda/activos. Emisión de acciones sin ajustar por splits, descartando ratios fuera de 0,55-1,8.
   - **Corregida:** igual, con las acciones llevadas a la base de splits actual y sin respaldo de diluidas. En este estudio aún no se aplicaba la depuración del punto 4 de la sección 4 ni la distinción entre splits y escisiones.
6. Medir el efecto de los splits en las seis señales de value sobre la misma muestra de empresas: retorno anual con error menos retorno corregido, y su t.

## 8. Estudio D. Cartera de seis factores (v3)

**Factores y pesos**

| Factor | Peso | Características |
| --- | --- | --- |
| Momentum | 25 % | Residual, 6-1, máximo de 52 semanas |
| Value | 20 % | Las seis de value |
| Calidad | 20 % | Beneficio bruto, operativo, ROE, margen de FCF, accruals (−), apalancamiento (−) |
| Momentum fundamental | 15 % | SUE, aceleración de ingresos, cambio de margen |
| Inversión | 10 % | Activos (−), capex (−), emisión de acciones (−), emisión de deuda (−) |
| Bajo riesgo | 10 % | Volatilidad residual (−), beta (−), volatilidad a la baja (−), MAX (−) |

**Score:** media de las características disponibles del factor, con un mínimo de la mitad, y se estandariza. El compuesto es la media ponderada de los factores disponibles, si suman al menos el 60 % del peso, y se estandariza.

**Cartera**

1. Señal al cierre de la última sesión de cada semana ISO, desde enero de 2012.
2. Activos: con score y con precio el día de la señal y el de ejecución. El resto pesa 0 y se cierra.
3. Objetivo: score recortado a ±2; iterar neutralidad en dólares por sector, neutralidad de beta, bruto del 200 % y máximo del 2 % por valor (100 iteraciones y una pasada final sin recorte). Beta ausente: mediana del sector.
4. Banda: se negocia si el cambio supera el 0,25 % del patrimonio. En la primera fecha se abre todo.
5. Tras la banda, corregir sector y beta con el ajuste de norma mínima sobre los valores que ya se negocian.
6. Costes: comisión común + 6 pb, con máximo de 40 pb. Financiación: 1,5 % anual × días/365 × bruto/2. Sensibilidad al 0 %, 2,6 % y 3,5 %.

**Controles previos:** capitalización nunca ≤ 0; al menos el 95 % dentro de ±10 % de Yahoo en la última fecha; saltos mensuales de más de 3 veces explicados; OSAP ≥ 0,50 en beneficio/precio y ≥ 0,20 en apalancamiento; peso 0 sin score; sector ≤ 0,5 % y beta ≤ 0,02 en el 95 % de las semanas; los scores no cambian al borrar datos posteriores en 12 fechas.

**Regla de decisión:** Sharpe neto ≤ 0, se archiva; > 0 con DSR < 0,95, no demostrado.

**Tramos:** 2012-2026, 2012-2015 y 2016-2026.

## 9. Estudio E. Cribado unitario

**En el universo propio (24 características con equivalente OSAP, datos corregidos de la v3)**

1. Señal mensual, de diciembre de 2011 a octubre de 2026. Retorno de ejecución a ejecución, menos beta × SPY y menos la media del sector.
2. IC: correlación de Spearman entre el rango de la señal, sin la media del sector, y ese retorno. Signo de OSAP; beta en positivo. Mínimo 100 valores.
3. Criterio 1: t de Newey-West con 3 retardos, una cola, y Benjamini-Hochberg al 5 % sobre las 24.
4. Criterio 2: el IC medio supera el percentil 95 de las sombras. Cada sombra usa la misma señal desplazada circularmente K meses, con todos los K de 12 a T − 12.
5. Pasa si cumple ambos. Comprobar el método con ruido persistente.

**En las carteras de OSAP:** t de Newey-West de la media, una cola, 2012-2025, mínimo 120 meses, BH al 5 %. Hacerlo con las carteras originales y con las que excluyen empresas pequeñas. Aquí no se pueden aplicar sombras, porque no hay señal por acción.

## 10. Estudio F. Cartera bayesiana (v4)

### Candidatos

**Ya definidos (11):** BM, EP, PayoutYield, RoE, IdioVolAHT, Mom12m, High52, EarningsSurprise, RevenueSurprise, AssetGrowth, grcapx3y.

**Nuevos o corregidos (18):** seguir el código de OSAP con datos de la SEC conocidos en cada fecha y precios desde 2005.

| Señal | Signo | Definición |
| --- | --- | --- |
| NOA | − | (Deuda a largo + minoritarios + patrimonio − caja) / activos de hace un año |
| ChAssetTurnover | + | Cambio anual de ventas / media de activos operativos netos |
| Investment | − | (Capex/ventas) / media de 3 años; ventas ≥ 10 M$ |
| GrSaleToGrOverhead | + | Crecimiento de ventas − crecimiento de gastos generales, frente a la media de 2 años |
| ChNWC | − | Cambio anual de capital circulante no financiero / activos |
| ChTax | + | Cambio interanual del impuesto trimestral / activos de hace un año |
| PctAcc | − | (Beneficio − flujo operativo) / valor absoluto del beneficio |
| PS | + | F-score de Piotroski, solo en el 20 % con mayor book-to-market |
| GP | + | (Ventas − coste de ventas) / activos, sin financieras ni inmobiliarias |
| Accruals | − | Sloan, por balance, entre activos medios |
| NetDebtFinance | − | (Emisión − amortización de deuda + variación de deuda a corto) / activos medios; descartar si su valor absoluto supera 1 |
| LRreversal | − | Retorno de los meses t−36 a t−13 |
| MomSeason | + | Media de los retornos del mismo mes natural que el predicho, 2 a 5 años atrás |
| Coskewness | − | 60 meses, mínimo 12 |
| ReturnSkew | − | Asimetría de retornos diarios del mes, mínimo 15 días |
| VolumeTrend | − | Pendiente del volumen mensual en 60 meses / media; mínimo 30; recorte 1/99 % |
| Illiquidity | + | Media de 12 meses de valor absoluto del retorno / volumen en dólares |
| PriceDelaySlope | + | Regresión diaria sobre el mercado y 4 retardos, 252 sesiones; Σ(n·bₙ)/Σb |

TTM y saldos a 0, 1 y 2 años del último balance. Si no hay 4 trimestres, usar el dato anual.

### Admisión

Correlación ≥ 0,50 entre la cartera de quintiles y la de OSAP **sin empresas pequeñas**, con al menos 60 meses comunes entre 2012 y 2025. Mínimo 100 valores, 60 en PS. Solo se mira la correlación. El mínimo de factores era 20 y se bajó a 17 tras ver cuántos pasaban, antes de mirar rentabilidades.

Admitidos en el original: BM, EP, PayoutYield, RoE, IdioVolAHT, Mom12m, High52, EarningsSurprise, RevenueSurprise, AssetGrowth, ChTax, LRreversal, MomSeason, Coskewness, ReturnSkew, VolumeTrend, Illiquidity. **Replica la cartera con estos 17** e informa aparte si tu admisión difiere.

### Prior

1. Carteras de OSAP sin empresas pequeñas, julio de 1972 a diciembre de 2011 (474 meses), menos beta × `^GSPC` mensual calculado con datos diarios.
2. Sharpe anual de los 29 candidatos. Error = √(12/474). Varianza entre factores τ² = varianza muestral − error². k = τ²/(τ² + error²).
3. Media del prior = 0,5 × [media del grupo + k × (Sharpe − media del grupo)], con el grupo de 29.
4. Desviación del prior = √((0,5 × error × √k)² + 0,15²), igual e independiente para todos.
5. R = 0,5 × correlación 1972-2011 + 0,5 × identidad.

### Actualización y pesos

1. Retornos propios: quintiles equiponderados, de ejecución a ejecución, menos beta previa × SPY. Un retorno solo se usa cuando su periodo ha terminado.
2. Cada 31 de diciembre, con T años de datos y Sharpe observado s: posterior = (Ω⁻¹ + T·R⁻¹)⁻¹ (Ω⁻¹·m + T·R⁻¹·s). El primer año solo hay prior; hacen falta 12 meses para actualizar. Los pesos nuevos se aplican desde la señal de ese diciembre.
3. Pesos = R⁻¹ × posterior, sin negativos, suman 1, máximo del 10 %.

### Cartera

1. Señal al cierre de la última sesión del mes, desde el 30-12-2011.
2. Normalización de la sección 4. Illiquidity no se limpia de tamaño. En value solo entran BM, EP y PayoutYield.
3. Score: suma ponderada entre el peso disponible, mínimo 60 %, y se estandariza.
4. Hasta 100 largos (score > 0) y 100 cortos (score < 0). Una posición se mantiene mientras siga entre los 150 mejores o peores; el resto se completa por orden.
5. Peso proporcional al score recortado a ±2. Iterar 200 veces: neutralidad de sector y beta por norma mínima, poner a 0 los que cambien de signo, bruto del 100 % y máximo del 1 %.
6. Banda del 0,125 %. Los no seleccionados se cierran. Neutralizar de nuevo sobre lo negociado y escalar si el bruto pasa del 100 %.
7. Costes: comisión común + 6 pb, máximo 40 pb. Financiación 0 %. Sensibilidad del 1 % anual sobre los cortos.

**Controles:** cobertura ≥ 80 %, neutralidad como en la v3, 12 fechas sin información futura, señales al azar sin ganancia media y señal con el futuro conocido ganadora.

**Regla de decisión:** la misma que en la v3. **Tramos:** 2012-2018 y 2019-2026.

## 11. Entrega

1. Por estudio, una tabla con tu resultado, el de referencia y la diferencia.
2. Explicación de toda diferencia de Sharpe superior a 0,05 o de correlación superior a 0,05.
3. Lista de errores del trabajo original, por gravedad, y si cambian la conclusión.
4. Lista de ambigüedades de este documento y cómo las resolviste.
5. Conclusión en una frase: ¿alguna estrategia demuestra alfa neto?

**Dónde buscar errores con más ganas:** limpieza de acciones, momento en que se conoce cada dato, splits frente a escisiones, desfase entre señal y retorno, y cálculo de costes y DSR.

## 12. Límites conocidos

- Coincidir no añade evidencia: son los mismos datos y el mismo periodo.
- Yahoo puede revisar precios, así que no esperes igualdad al decimal.
- El periodo 2012-2026 se ha mirado varias veces y el cribado es exploratorio.
- No se modela la disponibilidad de acciones para vender en corto.
