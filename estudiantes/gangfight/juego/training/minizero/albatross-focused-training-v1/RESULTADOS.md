# Albatross: refinamiento focalizado, entrenamiento y evaluación nueva

Unity 6000.3.18f1, Apple M3. Duración: 552.4 s. Refinamiento aceptado: 12/12 episodios, 21 estados. Validación nueva: 4/4 episodios, 4 estados. Actualizaciones: 8,192. Duelos finales: 304.

Se ejecutaron 21,120 ramas físicas nuevas y 18,608 comprobaciones del prefijo común. El refinamiento usó 11,904 ramas frente a 43,008 que requeriría reforzar uniformemente todas las filas. Error máximo de características frente al caché: 0.00000000.

## Objetivos y entrenamiento

Se selecciona la unión de las tres mejores acciones por temperatura (0/10) según las utilidades promediadas de la exploración anterior. Solo esas filas reciben cuatro continuaciones nuevas, réplicas 4–7. Se promedian con las cuatro previas: ocho muestras en filas reforzadas y cuatro en el resto. Las 16 acciones permanecen en el objetivo softmax. La asignación es adaptativa y reutiliza observaciones para decidir qué muestrear; no produce estimadores con límites de confianza formales.

Se reforzaron 93/336 filas propias. El argmax objetivo quedó fuera de la asignación en 4/42 objetivos; esas filas conservan la precisión menor de cuatro muestras.

Toda la cohorte anterior, incluida la parte antes retenida, se utiliza ahora como entrenamiento. La validación usa semillas nuevas 74001–74002 y ambas posiciones, como máximo un estado de interacción por episodio y matrices completas con cuatro continuaciones por temperatura. No se seleccionan checkpoints por la validación ni por victorias finales.

La candidata comienza desde la respuesta anterior, mantiene 705 parámetros y recibe 8,192 actualizaciones a tasa 0.003. Una de cada cuatro actualizaciones imita política y valor de la respuesta anterior a τ=5 en un estado de entrenamiento; las demás aprenden los objetivos de búsqueda a τ=0 o τ=10. Este anclaje intenta conservar conducta, no garantiza ausencia de regresión. Los 24 episodios heredados del archivo de pesos no se incrementan por actualizaciones offline.

| Datos | Modelo | KL política ↓ | MSE valor ↓ | Regret argmax ↓ | KL respecto a anterior a τ5 ↓ | Cambia acción τ0/τ10 |
|---|---|---:|---:|---:|---:|---:|
| train | initial-response.txt | 0.263171 | 0.073040 | 0.050175 | 0.000000 | 0 / 21 |
| train | candidate-frozen.txt | 0.066126 | 0.024537 | 0.027894 | 0.114006 | 0 / 21 |
| fresh-validation | initial-response.txt | 0.318811 | 0.002125 | 0.027840 | 0.000000 | 0 / 4 |
| fresh-validation | candidate-frozen.txt | 0.070631 | 0.006345 | 0.027840 | 0.133503 | 0 / 4 |

La KL y el regret anteriores comparan contra utilidades aproximadas de la búsqueda, no contra probabilidades reales de victoria. La validación tiene solo dos semillas y cuatro estados como máximo. Las filas reforzadas y las no reforzadas tienen distinta precisión de Monte Carlo.

## Evaluación con ocho semillas nuevas

Semillas 75001–75008, ambas posiciones, límite de 20 s. No hay búsqueda ni entrenamiento durante estos duelos. Se comparan las mismas condiciones iniciales y rivales entre variantes. El proxy y el estimador de temperatura no se entrenaron en esta etapa.

| Variante | Duelos | Victorias | Derrotas | Empates | Puntuación media |
|---|---:|---:|---:|---:|---:|
| v3 | 48 | 20 | 9 | 19 | 0.6146 |
| parent-fixed | 48 | 19 | 11 | 18 | 0.5833 |
| parent-adaptive | 48 | 19 | 11 | 18 | 0.5833 |
| parent-oracle | 32 | 17 | 11 | 4 | 0.5938 |
| candidate-fixed | 48 | 15 | 22 | 11 | 0.4271 |
| candidate-adaptive | 48 | 15 | 16 | 17 | 0.4896 |
| candidate-oracle | 32 | 17 | 12 | 3 | 0.5781 |

Las variantes oracle solo juegan contra proxy τ0/τ10 porque frozen-v3 no tiene temperatura verdadera definida. Sus 32 duelos no son el mismo conjunto que los 48 de las demás variantes. Oracle usa información privilegiada y es exclusivamente diagnóstico.

| Variante | Rival | V / D / E |
|---|---|---|
| candidate-adaptive | frozen-v3 | 1 / 3 / 12 |
| candidate-adaptive | proxy-tau0 | 9 / 6 / 1 |
| candidate-adaptive | proxy-tau10 | 5 / 7 / 4 |
| candidate-fixed | frozen-v3 | 1 / 6 / 9 |
| candidate-fixed | proxy-tau0 | 7 / 8 / 1 |
| candidate-fixed | proxy-tau10 | 7 / 8 / 1 |
| candidate-oracle | proxy-tau0 | 9 / 6 / 1 |
| candidate-oracle | proxy-tau10 | 8 / 6 / 2 |
| parent-adaptive | frozen-v3 | 1 / 0 / 15 |
| parent-adaptive | proxy-tau0 | 11 / 4 / 1 |
| parent-adaptive | proxy-tau10 | 7 / 7 / 2 |
| parent-fixed | frozen-v3 | 1 / 0 / 15 |
| parent-fixed | proxy-tau0 | 11 / 4 / 1 |
| parent-fixed | proxy-tau10 | 7 / 7 / 2 |
| parent-oracle | proxy-tau0 | 11 / 4 / 1 |
| parent-oracle | proxy-tau10 | 6 / 7 / 3 |
| v3 | frozen-v3 | 1 / 0 / 15 |
| v3 | proxy-tau0 | 14 / 1 / 1 |
| v3 | proxy-tau10 | 5 / 8 / 3 |

## Diferencias emparejadas

Puntuación por duelo: victoria 1, empate 0.5 y derrota 0. Los intervalos son bootstrap percentil exploratorio con 10,000 remuestreos de las ocho semillas como grupos, conservando dentro de cada grupo posiciones y rivales. Con tan pocos grupos no demuestran superioridad general.

| Comparación | Duelos comunes | Mejor / peor / igual | Diferencia de puntuación | Intervalo exploratorio 95% |
|---|---:|---|---:|---|
| candidate-adaptive vs parent-adaptive | 48 | 7 / 13 / 28 | -0.0938 | [-0.2188, +0.0417] |
| candidate-adaptive vs v3 | 48 | 7 / 14 / 27 | -0.1250 | [-0.2292, -0.0312] |
| candidate-fixed vs parent-fixed | 48 | 6 / 17 / 25 | -0.1562 | [-0.3333, +0.0208] |
| candidate-oracle vs parent-oracle | 32 | 7 / 7 / 18 | -0.0156 | [-0.2344, +0.2031] |
| candidate-adaptive vs candidate-fixed | 48 | 9 / 3 / 36 | +0.0625 | [-0.0208, +0.1771] |

## Lectura del resultado

En los cuatro estados nuevos, la KL de política pasa de 0.318811 a 0.070631, el MSE del valor de 0.002125 a 0.006345 y el regret argmax de 0.027840 a 0.027840. Estos indicadores se deben valorar por separado.

En los 48 duelos comunes, la candidata adaptativa mejora el resultado en 7, empeora en 13 e iguala en 28 frente a la anterior adaptativa. La diferencia media es -0.0938.

Se conserva el modelo anterior como referencia. Mejorar el ajuste a objetivos de búsqueda no basta para justificar sustituirlo: importan las regresiones por rival y la incertidumbre de esta muestra pequeña. Una nueva intervención debe ampliar los estados y volver a reservar semillas diferentes.


## Procedencia y límites

Fallos de replay/prefijo: 0; presupuestos agotados: 0. Los episodios con fallos no aportan objetivos. Se comprueba alineación de las 24 características al reutilizar estimaciones, pero eso no garantiza identidad de toda la pose ni elimina las diferencias numéricas de PhysX.

El refinamiento incorpora datos cacheados de otra ejecución: se conserva el plan, su hash, las estimaciones iniciales y las muestras nuevas. Se guardan todos los pesos y el calendario de evaluación. La candidata se mantiene separada y no se promueve automáticamente.

Este ensayo cambia conjuntamente asignación de muestras, mezcla de datos, anclaje, tasa y número de actualizaciones. No permite atribuir causalmente una diferencia a un único componente. El crítico y el modelo de rival siguen siendo aproximados; una temperatura mayor no garantiza mayor habilidad real.
