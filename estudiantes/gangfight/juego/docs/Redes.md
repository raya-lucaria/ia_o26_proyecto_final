# Las redes neuronales de GangFight, en orden

El repositorio tenía **248 archivos de redes** y solo **145 son distintos**. Los otros 103 son copias exactas. Ninguna red se editó, movió ni borró al hacer esta lista.

- La lista completa, archivo por archivo, está en [Redes.csv](Redes.csv). Incluye a Jaguar y las tres versiones de Recompensa completa, así que son 252. La columna `copia_exacta_de` dice cuáles sobran.
- Se vuelve a generar con `python3 training/inventario_redes.py`.

## Resultados históricos de las redes

Un torneo de todos contra todos en los nueve escenarios, con la física real de las partidas: 8,640 rondas, 1,080 por rival. Se jugó antes de los luchadores de masa, con `main` en `5018c07`. Los porcentajes son victorias contra los otros 15 rivales, donde están también las CPU, los bots genéticos y los bots simples. Las dos LSTM tienen memoria y se midieron aparte, contra la CPU difícil. [Resultados completos](../training/dojo/resultados/torneo-base.txt)

| Red | Archivo | Entrenó | Entradas y parámetros | Victorias | ¿En el menú? |
| --- | --- | --- | --- | ---: | :---: |
| **Jaguar** | `Jaguar/Jaguar.onnx` | Esta entrega | 343 · 709,648 | **97.5 %** en su propia prueba | Sí |
| **NN V5 +10 M** | `V5/NN_V5_10M.onnx` | Ozy | 565 · 824,348 | 69.2 % | No |
| **NN V4 +10 M** | `V4/NN_V4_10M.onnx` | Ozy | 526 · 804,380 | 65.7 % | No |
| MiniZero v3 | `MiniZero/V3Selected.txt` | Paris | 24 · 689 | 47.0 % | No |
| MiniZero v2 | `MiniZero/V2Seed42.txt` | Paris | 24 · 689 | 46.6 % | No |
| NN 18.86 M | `V4/NN18860266.onnx` | Ozy | 526 · 804,380 | 36.7 % | No |
| OZY_NN 5 M | `V4/OZY_NN.onnx` | Ozy | 526 · 804,380 | 36.5 % | No |
| MiniZero v1 | `MiniZero/Seed41.txt` | Paris | 24 · 689 | 32.6 % | No |
| LSTM 10 M | `V4/LSTM10000050.onnx` | Ozy | 526 · 863,516 | 15 de 72 | No |
| LSTM piloto | `V4/Lstm128.onnx` | Ozy | 526 · 863,516 | 3 de 72 | No |

**Recompensa completa** usó la LSTM V6 de 566 entradas y la semilla 41. En su prueba reservada de 800 duelos ganó 260 rondas. Se evaluó en un protocolo de duelos diferente del torneo de esta tabla. [Registro del piloto](../entrenamientos.md#ppo--recompensas-en-duelos-brawl--5-y-6-de-diciembre-de-2026)

**Recompensa completa +30 M** corresponde al hito final de la continuación con cargo por caída. Ganó 133 de 400 rondas en su validación. [Registro de la continuación](../entrenamientos.md#ppo--continuación-de-recompensa-completa-con-cargo-por-caída--6-y-7-de-diciembre-de-2026)

**Treashure hunter** es la red de 130.473.926 decisiones que quedó en el selector tras la continuación contra Jaguar fase 10. Ganó **260 de 800** rondas en el banco histórico y **56 de 1.800** contra Jaguar en la prueba reservada. [Registro de la continuación contra Jaguar](../entrenamientos.md#ppo--recompensa-completa-contra-jaguar--8-y-9-de-diciembre-de-2026)

Las ocho exportaciones anteriores de Ozy están en [el archivo de entrenamiento](../Assets/GangFight/Editor/ArchivedPolicies). En el selector también están Jaguar y [AlphaTemp](AlphaTemp.md).

Para comparar, en el mismo torneo la CPU del juego ganó entre 68 % y 69 %, Genético grupo 64.1 %, `chase` 46.3 %, `edge` 46.5 % y los controles al azar 12.6 %.

## Lo que conviene cambiar

Son recomendaciones. Las redes las entrenaron tus compañeros, así que confírmalo con quien la hizo antes de borrar.

### Pesos archivados

| Red | Resultado | Uso |
| --- | --- | --- |
| `V4/Lstm128.onnx` · 3.5 MB | Piloto de 32,834 decisiones. Ganó 3 de 72 rondas a la CPU difícil | Referencia de entrenamiento |
| `V4/OZY_NN.onnx` · 3.2 MB | Versión de 5 M anterior a NN 18.86 M | Referencia de entrenamiento |
| `V4/NN18860266.onnx` · 3.2 MB | Perdió contra sus dos hijas, NN V4 y V5 +10 M, 72 % y 74 % de las veces, y también contra los bots simples | Referencia de entrenamiento |
| `V4/LSTM10000050.onnx` · 3.5 MB | Ganó 15 de 72 rondas a la CPU difícil | Referencia de entrenamiento |

### Se repiten

- **NN V4 +10 M y NN V5 +10 M** quedaron 35 a 36 en 72 rondas directas. La V5 incluye observaciones de objetos. Ambas se conservan como referencias del experimento.

### Copias exactas

| Dónde | Archivos | ¿Se pueden borrar? |
| --- | ---: | --- |
| `results/benchmark-*`, redes V3 | 68 · 62.6 MB | **Sí, todas.** Tienen 86 entradas y el juego actual ya no las puede cargar. Los informes de velocidad solo usan los resúmenes que están junto a ellas |
| `results/pilot-*`, redes V3 | 14 · 6.0 MB | Se puede, pero `compare_timed.py` ya no podría rehacer su informe |
| `results/`, copias de redes V4, V5 y LSTM | 6 · 16.9 MB | Mejor no: cuatro las leen los scripts del experimento de objetos |
| `training/minizero/`, MiniZero y Albatross | 60 copias · 0.5 MB | **No.** Las pruebas automáticas las comparan con las del juego |

### Un detalle que encontré de paso

La CPU **fácil** gana lo mismo que la difícil cuando pelean entre ellas: en 72 rondas directas quedaron 35 a 37. Los tres niveles casi no se distinguen en fuerza.
