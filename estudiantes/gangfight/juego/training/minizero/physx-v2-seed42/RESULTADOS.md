# MiniZero v2: primera corrida en PhysX

Calentamiento Monte Carlo actor-critic; no es todavía autojuego AlphaZero con objetivos de búsqueda.

512 episodios y 120 rondas de evaluación. Tiempo total: 35.3 s en Apple M3, Unity 6000.3.18f1.

Cada celda contiene diez semillas nuevas, con dos posiciones por semilla. Evaluación argmax sin actualizaciones. Ventilador desactivado.

| Red | Rival | Victorias | Derrotas | Empates | Cortes por tiempo | Impactos | Rondas con impactos | Idle |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| v1-policy | chase | 3/20 | 16 | 1 | 1 | 0 | 0 | 100.0% |
| v1-policy | passive | 0/20 | 0 | 20 | 20 | 0 | 0 | 100.0% |
| v1-policy | passive-near | 0/20 | 0 | 20 | 20 | 0 | 0 | 100.0% |
| v2-policy | chase | 8/20 | 7 | 5 | 5 | 358 | 20 | 0.1% |
| v2-policy | passive | 16/20 | 2 | 2 | 1 | 153 | 20 | 0.0% |
| v2-policy | passive-near | 16/20 | 3 | 1 | 1 | 342 | 20 | 0.0% |

Los cortes por tiempo son un subconjunto de los empates. Los impactos no equivalen a victorias. Son diez escenarios pareados por celda, una sola semilla de entrenamiento y un solo rival de entrenamiento; no demuestran generalización ni superioridad estadística.

Datos de entrenamiento completos, evaluación por ronda, cuatro checkpoints y pesos congelados incluidos. Los eventos crudos permanecen en `results/minizero-v2-physx-seed42/eval-*.jsonl`.

SHA-256 v1: `6adb5314fb102d50c303c685b125deb7fd660abd1a6d3ef79cecc6042d703759`

SHA-256 v2: `bccf4850194e80f4d868b5316494c16819905ae351367076c28e045bc08cd84a`
