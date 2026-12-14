# Protocolo de estimación de la vida media de un factor

Universo: 666 nombres identificados de Darwinex Zero. Cadencia: rotación semanal con banda de tolerancia. Objetivo: decidir si el decay de la señal es compatible con la edad efectiva de las posiciones, sin consumir trials de forma encubierta.

## 1. Qué se estima: IC incremental, no acumulado

Sea el score cross-sectional en t, residualizado por sector GICS nivel 2 y tamaño (y beta si el factor no es de riesgo). La vida media se estima sobre retornos **incrementales** por tramo:

- tramo 1: semana 1
- tramo 2: semana 2
- tramo 3: semanas 3-4
- tramo 4: semanas 5-8
- tramo 5: semanas 9-13

Para cada tramo k: IC_k = Spearman(score_t, retorno del tramo k), normalizado por semana (dividir por la raíz de la longitud del tramo si se comparan IC entre tramos de distinta duración). Ajuste: IC_k ≈ IC_0 · exp(-λ · edad_k), con edad_k = punto medio del tramo; vida media = ln 2 / λ.

Por qué no el IC acumulado a horizonte h: si el alfa instantáneo decae como exp(-λt), el IC frente al retorno acumulado es proporcional a (1 - exp(-λh)) / √h, que primero sube y luego cae como 1/√h. Con vida media real de 2 semanas, el IC acumulado a 8 semanas es todavía mayor que a 1 semana. Ajustar una exponencial al IC acumulado sobreestima sistemáticamente la vida media.

## 2. Inferencia

- Observaciones semanales con tramos solapados: errores HAC (Newey-West con lag ≥ longitud del tramo) o bootstrap por bloques de fechas. Nunca t de OLS sin corregir.
- Reportar IC medio, t HAC, fracción de IC positivos y la curva completa por tramo, no solo la vida media puntual: la forma (monótona, con joroba, con cambio de signo tipo crash de momentum) informa más que el escalar.
- Separar decay del IC de autocorrelación del score: el primero determina cuánto se gana; la segunda, cuánto se rota. Reportar ambas curvas.

## 3. Puerta de operabilidad

La comparación relevante no es vida media frente a cadencia nominal, sino frente a la **edad efectiva** de la señal en cartera: lag de ejecución (señal a cierre, ejecución posterior) más la distribución de edad de las posiciones bajo la banda de tolerancia (una posición típica puede vivir 2-6 semanas aunque se revise cada semana).

Criterio: el alfa integrado sobre la vida esperada de la posición, ∫ IC(t) dt ponderado por la probabilidad de seguir en cartera a cada edad, debe superar el coste completo de ida y vuelta (comisión, spread, swap/financiación de cortos) con margen. Una vida media cómodamente superior a la edad mediana es condición práctica suficiente; una vida media inferior a la cadencia semanal descarta el factor por inoperable, no por falso.

## 4. Contabilidad de trials

- El conjunto de factores candidatos y los tramos se fijan antes de mirar los datos (prior de literatura).
- Si la curva de decay se usa como puerta de selección, cada factor evaluado cuenta como trial en el registro, igual que un backtest. Los tramos no son trials independientes si no se optimiza sobre ellos; elegir el tramo que mejor se ve sí lo sería.
- Nada de reestimar la vida media sobre los últimos 6 meses para ajustar pesos: eso es factor timing con muestra mínima.
