# Albatross: ampliar situaciones y comprobar generalización

Unity 6000.3.18f1, Apple M3. Duración: 1920.8 s. Se aceptaron 16/16 episodios de entrenamiento y 8/8 de validación. Estados: 21 anteriores + 28 nuevos de entrenamiento; 8 nuevos de validación. Actualizaciones: 8,192. Duelos finales: 352.

## Qué cambia

La candidata vuelve a comenzar desde la respuesta anterior de albatross-continuation-v2. Mantiene 705 parámetros, 8,192 actualizaciones a tasa 0.003, y anclaje a política y valor del padre a τ5 una de cada cuatro actualizaciones. La candidata rechazada del ensayo focalizado se evalúa congelada como diagnóstico, pero no inicializa este ajuste. El contador heredado permanece en 24 episodios; los ajustes offline se cuentan aparte.

Cada ajuste elige con igual probabilidad el banco anterior o el nuevo, y luego un estado uniforme de ese banco. Esta ponderación cambia junto con los datos; no se aísla causalmente cada componente. Los objetivos de búsqueda abarcan las 16×16 acciones, temperaturas 0/10, horizonte 1.2 s y primera macro común 0.2 s. Después deciden las políticas padre/proxy congeladas cada 0.2 s. Se conserva un control de macro sostenida por estado. Las cuatro muestras por celda nueva se promedian antes del softmax; el banco anterior conserva su precisión mixta de cuatro/ocho.

## Cobertura observada

| Cohorte nueva | Estados | Semillas | Perfil 1 atacar | Perfil 2 agarrar/cargar | Perfil 3 retirarse/volver al centro | Perfil 4 v3 | Cerca | Borde | Agarre | Recuperación |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| new_training | 28 | 76001, 76002, 76003, 76004, 76005, 76006, 76007, 76008 | 6 | 7 | 7 | 8 | 25 | 11 | 7 | 10 |
| fresh_validation | 8 | 77001, 77002, 77003, 77004 | 2 | 2 | 2 | 2 | 7 | 1 | 2 | 4 |

Las categorías físicas se superponen. Los guiones solo generan estados para el experimento; no se incorporan al jugador ni al rival desplegado. Perfil 3 deja recuperar un KO, vuelve al centro al acercarse al borde y alterna retirada, salto, golpe, agarre y giro. Perfil 4 usa la política v3 congelada. No se garantiza conseguir todas las situaciones deseadas: se informa la cobertura realmente observada.

Ramas físicas nuevas: 82,944. Comprobaciones del prefijo común: 73,728. Fallos: 0; presupuestos agotados: 0. Se excluyen episodios completos si fallan. Las tolerancias físicas y el corte temporal no se relajan.

## Ajuste a objetivos aproximados

| Datos | Modelo | KL política ↓ | MSE valor ↓ | Regret argmax ↓ | Cambia acción τ0/τ10 |
|---|---|---:|---:|---:|---:|
| old-train | initial-response.txt | 0.263171 | 0.073040 | 0.050175 | 0 / 21 |
| old-train | previous-candidate.txt | 0.066126 | 0.024537 | 0.027894 | 0 / 21 |
| old-train | candidate-frozen.txt | 0.075717 | 0.037917 | 0.032143 | 0 / 21 |
| new-train | initial-response.txt | 0.358301 | 0.219924 | 0.179656 | 1 / 28 |
| new-train | previous-candidate.txt | 0.202350 | 0.212894 | 0.072038 | 1 / 28 |
| new-train | candidate-frozen.txt | 0.174454 | 0.085910 | 0.071679 | 0 / 28 |
| fresh-validation | initial-response.txt | 0.269589 | 0.007605 | 0.041754 | 0 / 8 |
| fresh-validation | previous-candidate.txt | 0.076753 | 0.017445 | 0.035836 | 0 / 8 |
| fresh-validation | candidate-frozen.txt | 0.073231 | 0.029415 | 0.035836 | 0 / 8 |

| Objetivos de búsqueda | Estados | Cambia acción τ0/τ10 | Cambios con margen ≥0.005 | Variación total media |
|---|---:|---:|---:|---:|
| old-train | 21 | 11 | 11 | 0.053227 |
| new-train | 28 | 12 | 12 | 0.067138 |
| fresh-validation | 8 | 3 | 3 | 0.044366 |

Los cambios del objetivo describen sensibilidad de las etiquetas, no fuerza de la red. El margen es exploratorio y las cuatro muestras por celda no dan una garantía de estabilidad del argmax.

| Perfil de validación | Modelo | Estados | KL política ↓ | Regret argmax ↓ |
|---|---|---:|---:|---:|
| 1 | initial-response.txt | 2 | 0.333413 | 0.032117 |
| 1 | candidate-frozen.txt | 2 | 0.073720 | 0.032117 |
| 2 | initial-response.txt | 2 | 0.226812 | 0.064527 |
| 2 | candidate-frozen.txt | 2 | 0.097417 | 0.040794 |
| 3 | initial-response.txt | 2 | 0.224699 | 0.021364 |
| 3 | candidate-frozen.txt | 2 | 0.049400 | 0.021428 |
| 4 | initial-response.txt | 2 | 0.293433 | 0.049006 |
| 4 | candidate-frozen.txt | 2 | 0.072386 | 0.049006 |

El desglose por perfil contiene muy pocos estados por fila y es exclusivamente descriptivo. No se usa para elegir modelos ni demuestra generalización por tipo de conducta.

Las métricas anteriores comparan contra utilidades aproximadas del crítico, no probabilidades reales de victoria. Las semillas de validación 77001–77004 no se utilizan para entrenar ni seleccionar checkpoints. Se evalúa el ajuste final fijado previamente. Los estados del mismo episodio y las dos posiciones comparten semilla y no son observaciones independientes.

## Duelos con semillas nuevas

Semillas 78001–78008, ambas posiciones y límite 20 s. Rivales proxy τ0, proxy τ10 y MiniZero v3. No hay búsqueda ni aprendizaje durante estos duelos. Cada variante ordinaria juega las mismas 48 condiciones; oracle solo juega 32 contra los proxies de temperatura conocida y no es directamente comparable a los totales de 48.

| Variante | Duelos | Victorias | Derrotas | Empates | Puntuación media |
|---|---:|---:|---:|---:|---:|
| v3 | 48 | 22 | 12 | 14 | 0.6042 |
| parent-fixed | 48 | 19 | 16 | 13 | 0.5312 |
| parent-adaptive | 48 | 19 | 16 | 13 | 0.5312 |
| parent-oracle | 32 | 20 | 11 | 1 | 0.6406 |
| previous-adaptive | 48 | 20 | 15 | 13 | 0.5521 |
| candidate-fixed | 48 | 18 | 17 | 13 | 0.5104 |
| candidate-adaptive | 48 | 18 | 17 | 13 | 0.5104 |
| candidate-oracle | 32 | 18 | 12 | 2 | 0.5938 |

| Variante | Rival | V / D / E |
|---|---|---|
| candidate-adaptive | frozen-v3 | 0 / 6 / 10 |
| candidate-adaptive | proxy-tau0 | 8 / 8 / 0 |
| candidate-adaptive | proxy-tau10 | 10 / 3 / 3 |
| candidate-fixed | frozen-v3 | 3 / 4 / 9 |
| candidate-fixed | proxy-tau0 | 7 / 8 / 1 |
| candidate-fixed | proxy-tau10 | 8 / 5 / 3 |
| candidate-oracle | proxy-tau0 | 9 / 7 / 0 |
| candidate-oracle | proxy-tau10 | 9 / 5 / 2 |
| parent-adaptive | frozen-v3 | 0 / 4 / 12 |
| parent-adaptive | proxy-tau0 | 11 / 5 / 0 |
| parent-adaptive | proxy-tau10 | 8 / 7 / 1 |
| parent-fixed | frozen-v3 | 0 / 4 / 12 |
| parent-fixed | proxy-tau0 | 11 / 5 / 0 |
| parent-fixed | proxy-tau10 | 8 / 7 / 1 |
| parent-oracle | proxy-tau0 | 11 / 5 / 0 |
| parent-oracle | proxy-tau10 | 9 / 6 / 1 |
| previous-adaptive | frozen-v3 | 0 / 6 / 10 |
| previous-adaptive | proxy-tau0 | 10 / 6 / 0 |
| previous-adaptive | proxy-tau10 | 10 / 3 / 3 |
| v3 | frozen-v3 | 0 / 4 / 12 |
| v3 | proxy-tau0 | 11 / 4 / 1 |
| v3 | proxy-tau10 | 11 / 4 / 1 |

## Comparación emparejada

Victoria=1, empate=0.5, derrota=0. Intervalos percentiles exploratorios: 10,000 remuestreos por semilla de entorno (Random95), manteniendo juntos rivales y posiciones. Solo hay ocho grupos y se realizan varias comparaciones; no son una prueba concluyente de superioridad general. Hay una única semilla de ajuste (91): estos intervalos no incluyen variación entre entrenamientos.

| Comparación | Condiciones | Mejor / peor / igual | Diferencia media | Intervalo exploratorio 95% |
|---|---:|---|---:|---|
| candidate-adaptive vs parent-adaptive | 48 | 6 / 7 / 35 | -0.0208 | [-0.1146, +0.0833] |
| candidate-adaptive vs v3 | 48 | 5 / 9 / 34 | -0.0938 | [-0.1771, -0.0104] |
| candidate-adaptive vs previous-adaptive | 48 | 5 / 7 / 36 | -0.0417 | [-0.1146, +0.0208] |
| candidate-fixed vs parent-fixed | 48 | 8 / 7 / 33 | -0.0208 | [-0.1354, +0.1042] |
| candidate-oracle vs parent-oracle | 32 | 2 / 3 / 27 | -0.0469 | [-0.1562, +0.0625] |
| candidate-adaptive vs candidate-fixed | 48 | 4 / 4 / 40 | +0.0000 | [-0.0938, +0.1042] |

## Lectura y límites

En los 8 estados nuevos de validación, la KL de política pasa de 0.269589 a 0.073231, el regret del argmax de 0.041754 a 0.035836, pero el MSE del valor sube de 0.007605 a 0.029415. La búsqueda cambia la acción objetivo entre temperaturas en 3/8 estados; la candidata lo hace en 0/8. Ajustar mejor las probabilidades no equivale a aprender esas decisiones condicionales.

Frente al padre adaptativo, la nueva candidata mejora en 6 duelos, empeora en 7 e iguala en 35; diferencia de puntuación -0.0208. Se debe valorar junto con las regresiones por rival, el error de valor y la incertidumbre de estas ocho semillas.

Se conservan los pesos anteriores y la candidata separada. Esta corrida no promueve automáticamente un rival. Ampliar estados no corrige por sí solo la aproximación del crítico ni la limitada observación de 24 características. El proxy y el estimador de temperatura siguen congelados. Conviene estudiar por separado el ajuste de política y valor; el aumento del error del valor señala una regresión, pero este ensayo no identifica su causa. Las etiquetas nuevas proceden de trayectorias diversas, pero las continuaciones todavía usan la respuesta padre; no se implementó un árbol MCTS completo ni se cambió a otra arquitectura.

Las victorias de esta corrida solo deben compararse entre variantes sobre sus condiciones comunes. Comparar directamente con totales de corridas anteriores mezclaría semillas diferentes. El protocolo y los calendarios se fijaron antes de recoger los datos. Se verifican hashes de pesos, banco anterior, protocolo y calendarios, muestras crudas, promedios, controles, cobertura y todos los emparejamientos antes de generar este informe.
