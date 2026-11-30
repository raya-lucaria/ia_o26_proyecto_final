# Piloto de planificación simultánea

Corrida completada.

Unity 6000.3.18f1, Apple M3. Duración: 5.8 s. Horizonte: 0.4 s. Límite por duelo: 8 s.

| Fase | Modelo | Decisión | Rival | V / D / E | Fallos de reconstrucción | Media ms/decisión | Máximo ms |
|---|---|---|---|---|---:|---:|---:|
| benchmark | v3 | physx | chase | 1 / 0 / 5 | 0 | 393.24 | 790.63 |
| benchmark | v3 | physx | edge | 0 / 1 / 5 | 0 | 499.23 | 995.65 |
| benchmark | v3 | planar | chase | 0 / 0 / 6 | 0 | 0.14 | 1.68 |
| benchmark | v3 | planar | edge | 0 / 4 / 2 | 0 | 0.12 | 1.00 |
| benchmark | v3 | policy | chase | 0 / 0 / 6 | 0 | 0.01 | 1.03 |
| benchmark | v3 | policy | edge | 0 / 2 / 4 | 0 | 0.01 | 0.02 |
| evaluation | candidate | policy | chase | 0 / 0 / 6 | 0 | 0.01 | 0.03 |
| evaluation | candidate | policy | edge | 1 / 0 / 5 | 0 | 0.01 | 0.02 |
| evaluation | v3 | policy | chase | 0 / 0 / 6 | 0 | 0.02 | 1.48 |
| evaluation | v3 | policy | edge | 1 / 0 / 5 | 0 | 0.01 | 0.04 |
| selfplay | candidate | physx | selfplay | 0 / 0 / 4 | 8 | 364.93 | 680.90 |

Intentos de autojuego: 4; aceptados: 3; rechazados: 1. Ejemplos de búsqueda aceptados: 240. Evaluaciones finales: 24.

Ciclo piloto completado; resultados insuficientes para declarar una mejora de fuerza.

Cada decisión física compara hasta cuatro candidatos por jugador (16 pares), con 512 iteraciones baratas de regret matching sobre la matriz. La búsqueda planar usa 16 simulaciones y profundidad 2. Los costes de una simulación planar y un par físico son distintos: esta comparación no iguala tiempo de cómputo. El límite de 2 s se comprueba entre ramas completas, no garantiza tiempo real.

La evaluación física muestrea la estrategia mixta con semilla reproducible; red sola y búsqueda planar usan argmax. Si falla la reconstrucción, la versión corregida vuelve al argmax de la red. Un resultado con fallos no demuestra que la planificación funcione.

El piloto no es MCTS completo ni Gumbel AlphaZero. Implementa búsqueda conjunta corta y entrenamiento de política/valor con autojuego, condicionado a la fidelidad de reconstrucción. Solo tres semillas por celda; no extrapolar a duelos largos ni otras familias de rivales.


## Recuperación y episodios filtrados

La continuación cooperativa conserva el benchmark previo de 205.1 s. Sus tiempos se midieron con la ejecución síncrona anterior; no deben usarse como tiempos de la ejecución cooperativa. El trabajo de entrenamiento previo a esta evaluación duró 60.5 s.

Máximo tramo de trabajo del Editor registrado: 116.99 ms. Se cede control entre alternativas y pasos físicos y se espera a descargar las escenas. El límite de dos segundos usa trabajo activo, excluyendo la espera entre actualizaciones; la latencia de selección informada sí incluye esa espera.

Los episodios con reconstrucciones rechazadas no aportan gradientes. Se conservan los checkpoints de episodios previos válidos y se evalúa el último de ellos sin seleccionar por victorias. Los rechazos señalan límites de fidelidad todavía pendientes, especialmente en situaciones con agarres.

En este piloto los tres episodios aceptados terminaron por tiempo con resultado 0; el valor solo recibió objetivos de empate. Haber completado el ciclo no demuestra aprendizaje de victorias ni superioridad frente a v3.