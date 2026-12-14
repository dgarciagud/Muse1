# Clásicos frente a ML novedoso: diseño de contraste prerregistrable

Ficha preparada el 14 de diciembre de 2026 a partir de la objeción de David: los factores con mucho histórico y ampliamente documentados ya han perdido gran parte de su Sharpe por crowding, mientras que factores descubiertos con ML, con poco histórico, podrían conservar más alfa por novedosos o poco explotados.

## 1. Qué dice la literatura, con el estimando correcto

- **McLean y Pontiff (2016, JF)**, 97 predictores publicados: los retornos de cartera son un **26 % menores fuera de muestra** (antes de publicar) y un **58 % menores tras la publicación**, frente al retorno en muestra original. La diferencia, 32 puntos, es su estimación del efecto de la publicación. En la especificación agrupada (pooled) la caída pospublicación estimada es menor, en torno al **35 %**. No son cifras contradictorias: miden cosas distintas (retorno medio de cartera frente a coeficiente agrupado). Para fijar un prior hay que usar un rango de haircut, no un punto: **retener entre el 42 % y el 65 % del retorno en muestra** de un factor clásico publicado, antes de costes.
- **Harvey, Liu y Zhu (2016, RFS)**: con 316 factores publicados (y muchos más probados y no publicados), el umbral de credibilidad de un factor nuevo sube a **t ≈ 3,0**, no 2,0. Es el precio estadístico de la novedad buscada entre miles de candidatas.
- **Gu, Kelly y Xiu (2020, RFS)**: ML (árboles y redes) sobre 94 características conocidas logra R² fuera de muestra mensual del 0,40 % (0,70 % en las 1.000 mayores) y Sharpe bruto anualizado de 1,35 en deciles long-short ponderados por capitalización, 1987-2016. Matices de transferencia a nuestro caso: universo de ~6.200 acciones/mes (no 667 líquidas), retornos brutos sin costes de Darwinex, rebalanceo mensual sin banda, y características clásicas como entradas: la ganancia viene de interacciones no lineales, no de características secretas.

Conclusión: la objeción es correcta en dirección y el haircut clásico puede ser mayor que el «un tercio» citado en la conversación. Lo que no sigue es un Sharpe alto por defecto para lo novedoso: su descuento es de otro tipo (selección entre trials), y se paga con DSR/PBO y con el umbral t ≈ 3.

## 2. Hipótesis contrastable en nuestro universo

En el universo invertible Darwinex Zero (666 nombres identificados), con rotación semanal con banda de tolerancia y costes reales, una capa ML ortogonalizada contra el núcleo clásico aporta alfa incremental neto fuera de muestra; y ese aporte, si existe, se concentra donde el capital grande no llega (nombres tipo MidCap 400 del universo) más que en mega-caps.

## 3. Diseño de tres brazos, todo lo demás idéntico

- **A. Núcleo clásico integrado**: 4-6 premias (momentum 12-1, value compuesto, quality/profitability, inversión, baja volatilidad residual; reversión corta solo si su vida media supera la tenencia efectiva con banda), scores residualizados por sector GICS y tamaño, pesos proporcionales al IC con shrinkage hacia pesos iguales.
- **B. ML solo**: mismo conjunto de características, modelo regularizado (ridge/GBM/EBM, uno solo prerregistrado), sin scores clásicos como entradas separadas.
- **C. Clásico + ML residual**: el modelo predice el retorno residual tras el compuesto A, o entra con los scores A como características y se exige IC incremental sobre A. Es el brazo que la literatura respalda.

Idénticos en los tres: universo y filtros de liquidez, panel point-in-time con lags de publicación reales, optimizador cuadrático con costes (comisión 0,02 USD/acción, swaps, financiación de cortos), banda semanal, neutralidad de beta y sector, y ventana de evaluación.

## 4. Validación y contabilidad

- CPCV purgado con embargo; hiperparámetros elegidos en mesetas dentro de walk-forward anidado; holdout final intacto hasta fijar puertas.
- Cada configuración probada cuenta como trial en `trials.jsonl`, incluidos factores descartados, lookbacks y rejillas de hiperparámetros de los tres brazos. DSR y PBO se calculan sobre el total, no por brazo.
- Endpoint primario: **ΔSharpe neto fuera de muestra de C frente a A** (mediana CPCV), con ΔIC incremental como endpoint de señal. B frente a A es secundario: responde si lo novedoso sustituye, no solo si añade.
- Secundarios: turnover con banda, drawdown máximo a 6 meses (el término que premia DarwinIA), exposiciones factoriales de la cartera final y descomposición del aporte por segmento (S&P 500 frente a resto del universo) para contrastar la hipótesis de capacidad.
- Priors explícitos antes de ver resultados: A con haircut del 35-58 % sobre su Sharpe en muestra; B y C sin prima por novedad, con shrinkage por número de trials y puerta t ≈ 3 para cualquier característica nueva que se proponga como factor.

## 5. Puertas de decisión propuestas (a fijar antes de correr nada)

- Adoptar la capa ML solo si C supera a A en Sharpe neto mediano CPCV con PBO del conjunto por debajo del umbral que se fije, y el ΔIC incremental es positivo en la mayoría de folds, no solo en media.
- Si B gana a A pero C no añade sobre A, la lectura es que el ML reempaqueta los clásicos: no hay alfa novedoso, hay varianza de estimación extra.
- Si ningún brazo supera la puerta tras DSR, la conclusión prerregistrada es «evidencia insuficiente», no seguir buscando características hasta que algo pase.

## 6. Límites declarados

- Con la lista actual de 667 hacia atrás hay survivorship bias: válido para validar tubería y comparar brazos entre sí (el sesgo afecta a los tres), no para afirmar niveles absolutos de Sharpe defendibles. La comparación C-A es más robusta al sesgo que cada nivel por separado, pero no inmune si el sesgo interactúa con el segmento MidCap.
- Sin fundamentales point-in-time con lag real (Chen-Pelger-Zhu o EDGAR), la primera pasada solo puede usar factores de precio: eso recorta A y también las entradas de B/C, y debe declararse como versión reducida del contraste, no como el contraste completo.

## Referencias

- McLean, R. D. y Pontiff, J. (2016). Does Academic Research Destroy Stock Return Predictability? *Journal of Finance*, 71(1), 5-32. https://onlinelibrary.wiley.com/doi/10.1111/jofi.12365?cookieSet=1
- Harvey, C. R., Liu, Y. y Zhu, H. (2016). … and the Cross-Section of Expected Returns. *Review of Financial Studies*, 29(1), 5-68.
- Gu, S., Kelly, B. y Xiu, D. (2020). Empirical Asset Pricing via Machine Learning. *Review of Financial Studies*, 33(5), 2223-2273.
