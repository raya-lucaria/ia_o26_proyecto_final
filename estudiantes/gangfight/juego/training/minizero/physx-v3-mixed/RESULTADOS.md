# MiniZero v3: rivales variados

Tres continuaciones de v2 (semillas [43, 44, 45]), 768 episodios cada una, 288 rondas de validación y 640 finales. Tiempo del trabajo: 252.8 s.

La validación eligió la corrida 0 (semilla 43), checkpoint 512. No se usó la prueba final para elegirla.

| Red | Rival | Victorias | Derrotas | Empates | Caídas propias | Agarres al rival | Segundos sujetándolo | Expulsiones tras agarre |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| v2 | chase | 8/40 | 16 | 16 | 16 | 6 | 1.9 | 0 |
| v2 | edge | 13/40 | 18 | 9 | 18 | 13 | 24.8 | 2 |
| v2 | minizero-v2-policy | 7/40 | 10 | 23 | 10 | 8 | 18.2 | 0 |
| v2 | passive | 35/40 | 1 | 4 | 2 | 15 | 50.1 | 2 |
| v3 seleccionada | chase | 18/40 | 8 | 14 | 8 | 14 | 7.5 | 1 |
| v3 seleccionada | edge | 11/40 | 16 | 13 | 16 | 36 | 7.7 | 1 |
| v3 seleccionada | minizero-v2-policy | 8/40 | 11 | 21 | 11 | 35 | 32.2 | 0 |
| v3 seleccionada | passive | 37/40 | 2 | 1 | 3 | 4 | 0.5 | 1 |

## Variación entre corridas

| Variante | Victorias / 160 | Derrotas | Empates | Caídas propias |
|---|---:|---:|---:|---:|
| v2 | 63 | 45 | 52 | 46 |
| corrida 0, seed 43 (seleccionada) | 74 | 37 | 49 | 38 |
| corrida 1, seed 44 | 61 | 29 | 70 | 29 |
| corrida 2, seed 45 | 77 | 35 | 48 | 38 |

La selección permanece fijada por validación aunque otra corrida consiga más victorias finales. No se cambia el modelo publicado tras mirar la prueba.

Diferencia de puntuación (victoria 1, empate 0.5): +0.059; intervalo bootstrap pareado por semilla del 95%: [-0.016, +0.134], 20 grupos. Describe incertidumbre en estas semillas, no variación entre entrenamientos.

Una expulsión tras agarre significa que el rival cayó mientras estaba sujeto o hasta dos segundos después del último agarre propio. Es asociación temporal, no prueba causal. Los agarres cuentan manos y adquisiciones; pueden repetirse en una ronda. Las caídas propias incluyen las provocadas por el adversario.

Todas las variantes usan el mismo arnés, rivales congelados, paso 0.02 s, límite 30 s, ventilador 0, 20 semillas nuevas y dos asientos por rival. Se conserva el resultado de las tres corridas en `analysis.json`. No son tres inicializaciones nuevas: comparten los pesos iniciales v2, con exploración y escenarios de entrenamiento distintos.

El método sigue siendo actor-critic sin MCTS. El rival histórico v2 está congelado: no equivale a autojuego con una liga que se actualiza. Rivales vistos en entrenamiento y semillas finales nuevas: mide transferencia entre escenarios, no entre familias de adversarios.

Semillas finales consumidas: 52001–52020. No reutilizarlas para elegir futuras versiones. Eventos crudos en `results/minizero-v3-mixed/eval-*.jsonl`.
