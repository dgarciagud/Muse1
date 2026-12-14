# Value con precio actual: corrección de signo según el horizonte

Contexto: universo de 666 nombres identificados de Darwinex Zero, rotación semanal con banda de tolerancia, modelo integrado con momentum como factor separado.

## La distinción que faltaba

«Mezcla value con momentum» es cierto o falso según el horizonte del momentum:

- **Frente a momentum 12-1, el precio actual purifica, no contamina.** Es el resultado de Asness y Frazzini (2013), *The Devil in HML's Details* (Journal of Portfolio Management): el HML clásico de Fama-French usa libro y precio de diciembre anterior, con 6-18 meses de antigüedad. Ese precio rancio deja dentro de value a ganadores recientes que ya no son baratos: un tilt accidental *positivo* hacia momentum. Dividir el último libro legítimamente disponible por el precio de hoy elimina ese tilt y hace la correlación value-momentum mucho más negativa, que es la economía correcta del factor.
- **Frente a reversión de un mes, sí hay mezcla.** Una caída del último mes abarata mecánicamente el ratio, y la reversión compra caídas: value con precio de hoy carga positivamente sobre reversión corta. Por eso el momentum estándar excluye el último mes.

## Consecuencias para la recomendación anterior

1. Suavizar el denominador con precio medio de 1-3 meses apenas reintroduce el problema de HML (la ranciedad clásica era de 6-18 meses), pero tampoco es gratis: cada mes de suavizado devuelve parte del tilt accidental hacia momentum. La banda de tolerancia ya controla el churn por ruido de precio en la ejecución; suavizar además la señal duplica el freno.
2. Residualizar value contra momentum 12-1 completo destruiría justo la correlación negativa que hace valiosa la combinación. Residualizar solo contra reversión de un mes y sector sigue siendo defendible.
3. El criterio de evaluación no puede ser el IC standalone de value: en Asness-Frazzini, el precio actual empeora value en solitario y mejora la combinación con momentum (305-378 pb anuales de alfa en su contexto de modelo de cinco factores, histórico y bruto; autores de AQR, que vende esa combinación: prior útil, no transferencia automática a 666 nombres con costes semanales).

## Contraste prerregistrable (tres brazos, mismos costes y banda)

- **A. Precio actual** en el denominador, libro con lag de publicación real.
- **B. Precio suavizado** (media de 21 sesiones).
- **C. Precio actual residualizado** contra reversión de un mes y sector GICS nivel 2.

Endpoint primario: Sharpe neto incremental de la cartera integrada (value + momentum + resto del núcleo) de cada brazo frente a A, en CPCV, con turnover realizado bajo la banda. Secundarios: correlación de retornos value-momentum, IC standalone, exposición a reversión. Los tres brazos cuentan como trials para DSR/PBO; elegir el ganador sin penalizar sería repetir el error que el registro existe para evitar.

Fuentes: Asness y Frazzini (2013), resumen en Practical Applications de AQR; Asness, Moskowitz y Pedersen (2013), *Value and Momentum Everywhere*, nota sobre precio contemporáneo frente a precio con lag.
