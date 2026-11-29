# Repetición de continuaciones Albatross

Cuatro continuaciones por temperatura y combinación inicial, sobre la cohorte del piloto. 12/12 episodios aceptados, 21 estados físicos. Duración: 1149.3 s. Sin entrenamiento ni promoción de modelos.

Ramas físicas: 48384. Comprobaciones del prefijo: 43008. La macro inicial común dura 0.2 s y el horizonte 1.2 s; después se consulta de nuevo a las políticas congeladas cada 0.2 s.

Las temperaturas 0/10 comparten la misma semilla por combinación y réplica; cada réplica añade 104729 a la semilla anterior. Se guardan las cuatro matrices muestreadas por temperatura. Primero se promedian utilidades y después se calcula la respuesta softmax: no se promedian las políticas objetivo.

## Qué persiste al repetir

| Cohorte | Estados | Macro fija: cambia acción | Muestra 0 repetida | Media de 4 | Margen confirmado en media 1–3 | Respaldado por cada muestra 1–3 | Banco A: cambios robustos | Confirmados en banco B |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| train | 14 | 2 | 8 | 9 | 4 / 7 | 1 | 7 | 3 |
| validation | 7 | 0 | 3 | 2 | 2 / 3 | 1 | 5 | 1 |

Se eligen dos acciones en la muestra 0 o en el banco A (muestras 0–1). Se evalúa la misma pareja en muestras que no participaron en elegirla: 1–3 o banco B (2–3). Se confirma utilidad si cambia la acción y el margen cruzado alcanza 0.005 tanto en selección como en comprobación. La confirmación de utilidad no exige que la pareja siga siendo el argmax exacto.

## Alineación con el piloto

Mismas claves de estados: True. Máximo cambio en características: 0.0. Máxima diferencia de utilidad entre la muestra 0 repetida y el piloto: 0.005434572696685791.

train: se alinearon 14 estados; de 8 cambios de acción originales, 4 conservan margen de utilidad ≥0.005 en la media de las tres muestras nuevas y 1 reciben ese respaldo en cada muestra nueva por separado.
validation: se alinearon 7 estados; de 3 cambios de acción originales, 2 conservan margen de utilidad ≥0.005 en la media de las tres muestras nuevas y 1 reciben ese respaldo en cada muestra nueva por separado.

## Variabilidad de Monte Carlo

train: desviación estándar media por celda 0.05643244040160876; error estándar medio de la media de cuatro 0.02821622020080438; coincidencia media de argmax individual con argmax promedio 0.5267857142857143.
validation: desviación estándar media por celda 0.09112315546770108; error estándar medio de la media de cuatro 0.04556157773385054; coincidencia media de argmax individual con argmax promedio 0.5535714285714286.

## Interpretación de la repetición

En los 7 estados de la cohorte originalmente retenida, el promedio de cuatro conserva cambios de mejor acción en 2 casos. De los 3 cambios del piloto, 2 mantienen ventaja en la media de las tres muestras nuevas y 1 en cada muestra nueva por separado.

La selección con el banco A produjo 5 cambios con margen; 1 conservaron ese margen en el banco B. El recuento de cambios de argmax por sí solo no mide estabilidad.

Hay señal parcial de adaptación y variabilidad importante. La pasada de una muestra no bastaba para justificar un entrenamiento automático. Esta repetición conserva evidencia útil y una estimación de ruido; no acredita mejora de victorias ni elimina la necesidad de más precisión y de datos de validación nuevos antes de seleccionar una política.

Estos resúmenes son descriptivos y no corrigen la selección entre 16 acciones. Cuatro muestras siguen siendo pocas; no constituyen una prueba estadística de superioridad.

## Alcance

Se repiten los mismos estados para estudiar ruido; la cohorte anteriormente retenida ya fue inspeccionada y no es una nueva evaluación de generalización. Las muestras 1–3 y el banco B sí aportan nuevas semillas de continuación para comprobar decisiones seleccionadas sin ellas. Los cambios físicos numéricos entre corridas se muestran en la alineación.

No se entrenó otra red, no se midieron victorias finales y no se sustituyó el rival jugable. La comparación modifica la continuación de ambos agentes y sigue usando un crítico aproximado. Los pesos, el control de replay y la separación original de cohortes se conservan. Antes de seleccionar una nueva política se necesitan validación y evaluación con semillas de entorno nuevas.

Fallos de reconstrucción/prefijo: 0; presupuestos agotados: 0. El presupuesto activo por estado es 360 segundos y el Editor cede control después de cada rama. Las muestras individuales y los detalles por estado están en `roots.jsonl` y `analysis.json`.
