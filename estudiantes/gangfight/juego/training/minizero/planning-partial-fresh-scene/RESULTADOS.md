# Piloto de planificación simultánea

CORRIDA INCOMPLETA: archivo de diagnóstico, no evaluación final.

Unity 6000.3.18f1, Apple M3. Duración: 72.8 s. Horizonte: 0.4 s. Límite por duelo: 8 s.

| Fase | Modelo | Decisión | Rival | V / D / E | Fallos de reconstrucción | Media ms/decisión | Máximo ms |
|---|---|---|---|---|---:|---:|---:|
| benchmark | v3 | physx | chase | 1 / 0 / 4 | 1 | 354.93 | 751.58 |
| benchmark | v3 | planar | chase | 0 / 0 / 6 | 0 | 0.15 | 1.86 |
| benchmark | v3 | planar | edge | 1 / 1 / 4 | 0 | 0.13 | 0.37 |
| benchmark | v3 | policy | chase | 0 / 0 / 6 | 0 | 0.02 | 2.31 |
| benchmark | v3 | policy | edge | 0 / 1 / 5 | 0 | 0.01 | 0.13 |

Episodios de autojuego completados: 0. Ejemplos de búsqueda aceptados: 0. Evaluaciones finales: 0.

Ciclo piloto completado; resultados insuficientes para declarar una mejora de fuerza.

Cada decisión física compara hasta cuatro candidatos por jugador (16 pares), con 512 iteraciones baratas de regret matching sobre la matriz. La búsqueda planar usa 16 simulaciones y profundidad 2. Los costes de una simulación planar y un par físico son distintos: esta comparación no iguala tiempo de cómputo. El límite de 2 s se comprueba entre ramas completas, no garantiza tiempo real.

La evaluación física muestrea la estrategia mixta con semilla reproducible; red sola y búsqueda planar usan argmax. Si falla la reconstrucción, la versión corregida vuelve al argmax de la red. Un resultado con fallos no demuestra que la planificación funcione.

El piloto no es MCTS completo ni Gumbel AlphaZero. Implementa búsqueda conjunta corta y entrenamiento de política/valor con autojuego, condicionado a la fidelidad de reconstrucción. Solo tres semillas por celda; no extrapolar a duelos largos ni otras familias de rivales.
