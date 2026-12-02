# Registro de entrenamiento de GangFight

Actualizado el 30 de noviembre de 2026.

| Línea | Base acordada | Última versión disponible | Presupuesto medido |
| --- | --- | --- | --- |
| **NN · PPO, 3×512 Swish** | **OZY_NN**, checkpoint de 5.000.011 decisiones, para la próxima continuación | [OZY_NN.onnx](Assets/GangFight/Resources/Policies/V4/OZY_NN.onnx) en Unity y [checkpoint.pt](results/v1-512x3-continuacion-68min-2026-11-25-s41/v1-512x3/GangFightFighterV4/checkpoint.pt) para reanudar | **1 h 31 min 06 s** y **5.000.011 decisiones** en la línea principal |
| **NN + LSTM · PPO, 2×512 Swish + LSTM de 128** | **OZY_NN de 5 M** como referencia y maestro para la futura transferencia de comportamiento | [Lstm128.onnx](Assets/GangFight/Resources/Policies/V4/Lstm128.onnx) en Unity y [checkpoint.pt](results/v1-pasos-2-y-3-2026-11-26-s41/v1_512x2_lstm128/GangFightFighterV4/checkpoint.pt) del piloto | **1 min 05 s** y **32.834 decisiones** en la prueba técnica |
| **MiniZero · familia AlphaZero adaptada** | Genealogía propia. La v3 continúa los pesos de MiniZero v2 | **MiniZero v3** en Unity, [V3Selected.txt](Assets/GangFight/Resources/Policies/MiniZero/V3Selected.txt). El [piloto de planificación](training/minizero/planning-cooperative-evaluated/RESULTADOS.md) es la iteración experimental posterior de esta rama | **4 min 13 s** de trabajo medido para v3, incluido entrenamiento, validación y prueba. Se entrenaron **3 × 768 episodios** y se publicó el checkpoint de 512 episodios de la semilla 43 |
| **Algoritmo genético · reglas con genes y maniobras** | Semillas de `chase` y `edge`, más maniobras al azar. La próxima corrida parte de **Genético duelo** y **Genético grupo** | [Duelo.json](Assets/GangFight/Resources/Genomes/Duelo.json) y [Grupo.json](Assets/GangFight/Resources/Genomes/Grupo.json) en Unity. Cada genoma es el estado completo: no hay checkpoint aparte | **4 h 51 min** de evolución en dos corridas, **588.800 rondas** simuladas |

En PPO contamos **decisiones del entrenador**, una observación y una acción por muestra. Los tiempos PPO corresponden al bucle de aprendizaje. En MiniZero se registran **episodios** y el tipo de tiempo informado. Algunas cifras incluyen evaluación, por lo que se etiquetan por separado. Las versiones jugables son archivos de inferencia. Los checkpoints de entrenamiento conservan el estado necesario para continuar en su arquitectura.

## NN · OZY_NN

La línea principal arrancó con pesos aleatorios, 526 observaciones V4, ocho ramas discretas de acción y semilla 41. El simulador usó CPU, dos procesos y cuatro arenas por proceso. Las evaluaciones congeladas y las curvas están en el [resumen de la corrida](results/v1-512x3-continuacion-68min-2026-11-25-s41/summary.json) y en el [CSV de TensorBoard](results/v1-512x3-continuacion-68min-2026-11-25-s41/training-curves.csv).

| Corrida | Punto de partida | Decisiones nuevas | Total del checkpoint | Tiempo de aprendizaje |
| --- | --- | ---: | ---: | ---: |
| Primer tramo mixto | Inicialización aleatoria | 1.343.182 | 1.343.182 | 25 min 00 s |
| Continuación mixta | Primer tramo de 25 min | 3.656.829 | 5.000.011 | 1 h 06 min 06 s |
| Rama especializada contra el muñeco, arena pequeña | Primer tramo de 25 min | 956.817 | 2.299.999 | 15 min 41 s |

El cómputo adicional de la rama especializada lleva el tiempo invertido en estas corridas densas a **1 h 46 min 48 s**, contando el tramo que comparten una sola vez. Su [checkpoint](results/v1-pasos-2-y-3-2026-11-26-s41/easy/v1-512x3/GangFightFighterV4/checkpoint.pt) ganó **84/100** contra el muñeco en su arena fácil y **56/100** contra `edge` en la arena normal. A igual presupuesto, la rama mixta ganó **27/100** y **26/100**, respectivamente. Es una comparación de una semilla. [Resultados por escenario](results/v1-pasos-2-y-3-2026-11-26-s41/easy-results.csv)

### Hitos por millón de decisiones

Los porcentajes son medias de los intervalos registrados durante cada millón en la corrida mixta. Sirven para describir cambios de rendimiento. Para atribuir una habilidad a un hito hace falta una evaluación congelada con eventos o vídeo. Los nombres de pesos corresponden al checkpoint más cercano que existe en esta máquina. Para el hito de 5 M hay también un checkpoint final versionado, enlazado arriba.

| Hito | Qué se observó | Checkpoint de ese hito | Clip previsto en `trainig_record/nn/` |
| --- | --- | --- | --- |
| **1 M** | **32,7 %** de victorias en entrenamiento. En la evaluación intermedia de 666.978 decisiones ya había victorias contra `chase` y `edge`. Es una observación anterior al hito de 1 M. | `GangFightFighterV4-999907.pt` | `nn_01M_duelo.mp4` · pendiente |
| **2 M** | **35,0 %** de victorias. Las rondas fueron más largas y **19,2 %** llegaron al límite. En el checkpoint anterior de 1,34 M se observaron **2/100** rondas con agarre, levantamiento y lanzamiento contra `edge`. | `GangFightFighterV4-1999831.pt` | `nn_02M_duelo.mp4` · pendiente |
| **3 M** | **53,5 %** de victorias y **13,0 %** de rondas por tiempo. Es el primer bloque de 1 M con mayoría de victorias en la mezcla registrada. | `GangFightFighterV4-2999878.pt` | `nn_03M_duelo.mp4` · pendiente |
| **4 M** | **74,8 %** de victorias y **4,1 %** de rondas por tiempo. La duración media de los intervalos baja a **11,5 s** simulados por ronda. | `GangFightFighterV4-3999981.pt` | `nn_04M_duelo.mp4` · pendiente |
| **5 M** | **82,0 %** de victorias en el último bloque. En evaluación congelada, **84/100** contra el muñeco, **100/100** contra `random`, **88/100** contra `chase` y **53/100** contra `edge`. Contra `edge`, la secuencia de agarre, levantamiento y lanzamiento apareció en **8/100** rondas, con siete expulsiones atribuidas en los dos segundos siguientes. | `GangFightFighterV4-5000011.pt` · exportado como `OZY_NN.onnx` | `nn_05M_duelo.mp4` · pendiente |

La carpeta local ya contiene `nn_0000000-a-1343182_curva.png`, `nn_0000000-a-5000011_curva.png` y `nn_5000011_duelos.png`. Son gráficas de las corridas guardadas. El [reporte de 1.048 duelos](results/duelos-ozy-nn-2026-11-30/resumen-parcial.json) corresponde a otra prueba del modelo congelado con la compilación `45054ad` y sus mapas.

## NN + LSTM

El piloto existente **arrancó con pesos aleatorios**. Su red tiene dos capas densas de 512 unidades y una LSTM de 128. El historial se entrena en secuencias de 32 decisiones. La evaluación verificó la exportación ONNX, inferencia local en Unity y 12 reinicios de memoria al terminar episodios. Su control de las mismas capas densas entrenó **32.801 decisiones en 55 s**. El cómputo de ambas variantes sumó **2 min 00 s**. [Validación del piloto](results/v1-pasos-2-y-3-2026-11-26-s41/architecture-validation.json)

Para la próxima corrida, la base será **OZY_NN de 5 M**. La arquitectura recurrente requiere un checkpoint propio. La forma propuesta de partir de OZY_NN es usarlo como maestro para transferir su comportamiento y después continuar con PPO. El contador de decisiones de la nueva corrida se registrará aparte del entrenamiento del maestro.

| Hito | Estado | Peso y medio |
| --- | --- | --- |
| **32.834 decisiones** | Prueba técnica completada. El marcador de habilidad y su evolución quedan por medir. | `Lstm128.onnx`. Clip previsto `trainig_record/nn-lstm/nn-lstm_0032834_prueba.mp4` · pendiente |
| **1 M** | Pendiente. Primer corte previsto para la corrida recurrente basada en OZY_NN de 5 M. | Checkpoint por registrar. Clip previsto `trainig_record/nn-lstm/nn-lstm_01M_duelo.mp4` · pendiente |

## MiniZero · familia AlphaZero adaptada

| Versión | Método y modelo base | Trabajo registrado | Qué se observó | Pesos y clip previsto en `trainig_record/minizero/` |
| --- | --- | --- | --- | --- |
| **MiniZero v1** | Política y valor desde cero, autojuego con búsqueda conjunta en simulador planar | **256 episodios**, semilla 41. Tiempo de aprendizaje sin registro en el informe | En el benchmark de Unity ganó **50/160** con la red sola y **49/160** con búsqueda. La acción de quedarse quieto fue frecuente | [Seed41.txt](Assets/GangFight/Resources/Policies/MiniZero/Seed41.txt) · `minizero_v1_0256ep_duelo.mp4` · pendiente |
| **MiniZero v2** | Actor-critic en PhysX desde cero | **512 episodios** y 120 rondas de evaluación en **35,3 s** totales | Ganó **16/20** contra el muñeco y **8/20** contra `chase` en la evaluación de v2 | [V2Seed42.txt](Assets/GangFight/Resources/Policies/MiniZero/V2Seed42.txt) · `minizero_v2_0512ep_duelo.mp4` · pendiente |
| **MiniZero v3** | Actor-critic en PhysX desde v2, con rivales variados | **2.304 episodios** en tres corridas. **252,8 s** totales con 288 rondas de validación y 640 de prueba | La variante seleccionada ganó **18/40** a `chase` frente a **8/40** de v2 en la misma prueba. La validación eligió el checkpoint antes de medir la prueba final | [V3Selected.txt](Assets/GangFight/Resources/Policies/MiniZero/V3Selected.txt) · `minizero_v3_0512ep_duelo.mp4` · pendiente |
| **Piloto de planificación en PhysX** | Desde MiniZero v3. Búsqueda conjunta corta y ajuste de política y valor | **4 intentos**, **3 aceptados**, **240 ejemplos**. **60,5 s** de entrenamiento registrados en el piloto previo y **5,8 s** en su evaluación cooperativa posterior | Los tres episodios aceptados acabaron por tiempo. El candidato se conserva como experimento | [candidate-frozen.txt](training/minizero/planning-cooperative-evaluated/candidate-frozen.txt) · `minizero_plan_0003ep_duelo.mp4` · pendiente |

Los hitos de esta familia se registran por episodio o actualización del optimizador. Hasta ahora los informes usan esas unidades, así que un corte de un millón de decisiones PPO no tiene un equivalente directo aquí. [Protocolo inicial](docs/AlphaZero_adaptado_benchmark.md) · [Resultados de v2](training/minizero/physx-v2-seed42/RESULTADOS.md) · [Resultados de v3](training/minizero/physx-v3-mixed/RESULTADOS.md)

## Algoritmo genético

**Cómo funciona.** Cada individuo es un genoma JSON de 15 genes base y 8 maniobras. Los genes base ajustan reglas sembradas desde `chase` y `edge`. Las maniobras son secuencias de 1 a 10 pasos de controles, cada una con su condición de disparo. El bot usa los mismos 10 controles que una persona y decide a 25 Hz.

**Cómo se entrenó:**
- **Ronda:** se evalúa cada individuo con las mismas semillas y rivales que el resto de su generación.
- **Fitness por ronda:** victoria +1, más un bono por ganar rápido; derrota −1; tiempo agotado −0,3; caída sin contacto −0,5; golpes hasta +0,2. Contra el muñeco solo cuenta ganar.
- **Selección:** torneo de 3 con 2 élites, cruce uniforme (las maniobras se heredan completas) y mutación gaussiana. El reparto de aptitud por nichos de comportamiento mantiene estilos distintos.
- **Fases:** la fase 1 afina cerca de las semillas y la fase 2 explora rangos amplios.

**Dónde se entrenó.** El simulador es el jugador de Windows sin gráficos, con 8 arenas en paralelo, en un Ryzen 5 7535HS (solo CPU). La física es la de entrenamiento (sin `--gf-brawl`), en la plataforma, sobre el juego del commit `32f5884`.

| Corrida | Punto de partida | Generaciones | Rondas simuladas | Tiempo de evolución | Cambios de reglas |
| --- | --- | ---: | ---: | ---: | --- |
| `principal-s41` → **Genético duelo** | Semillas `chase`/`edge`, semilla 41 | 400 (fase 2 desde la 30) | 204.800 | 1 h 21 min | Solo duelos |
| `principal-s44` → **Genético grupo** | Semillas `chase`/`edge`, semilla 44 | 750 (fase 2 desde la 33) | 384.000 | 3 h 30 min | Caer cuesta −0,25 más, y −0,75 extra si queda algún rival arriba. Una de cada 8 rondas es de 3 luchadores y otra de 4 |

**Cómo se eligió a cada campeón.** De cada corrida se tomaron tres candidatos: el mejor de una generación (`best.json`) y las dos élites finales. Una criba de 50 rondas contra `chase` y `edge` (semilla 777001) eligió en ambas el `best.json`. Ganaron **92/100** (duelo) y **83/100** (grupo); las élites quedaron entre 65/100 y 88/100.

**Evaluación congelada.** 200 rondas por prueba, semilla 777001, sin ventilador, 60 s por ronda, con el jugador del bot genético:

| Prueba | Genético duelo | Genético grupo |
| --- | ---: | ---: |
| `chase` | 195/200 | 163/200 |
| `edge` | 174/200 | 159/200 |
| `random` | 177/200 | 187/200 |
| `passive` | 194/200 | 188/200 |
| 3 luchadores, `chase` + `edge` | 75/198 | 93/198 |
| 4 luchadores, `chase` + `edge` + `random` | 59/200 | 86/200 |
| Duelo directo | 147/200 | 51/200 |

**Siguiente corrida.** Partirá de ambos genomas: se conservan intactos y el resto de la población son variantes mutadas. El objetivo es combinar el ataque de **duelo** con la supervivencia en grupo de **grupo**.

| Hito | Qué se observó | Genoma | Clip previsto en `trainig_record/genetico/` |
| --- | --- | --- | --- |
| **Generación 400 de s41** | Embestida aprendida: avanzar mientras patea, da un cabezazo, alza los brazos y agarra, todo en una decisión, a 1,4–1,9 m del rival | `Duelo.json` | `genetico_s41_g400_embestida.mp4` · pendiente |
| **Generación 750 de s44** | Margen al borde de 0,92 m (1,91 m cuando carga a alguien) y suelta los agarres tras 8 decisiones. Gana 43 % en peleas de 4 | `Grupo.json` | `genetico_s44_g750_grupo.mp4` · pendiente |

## Cómo registrar el siguiente hito

- Añade la fecha, el commit del juego, el modelo base, la semilla, el hardware, las decisiones nuevas y acumuladas, el tiempo de aprendizaje y la ruta al checkpoint o exportación. Si se dispone del hash del modelo, inclúyelo junto a la ruta.
- En cada millón de decisiones PPO, congela el checkpoint para evaluar y registra rivales, mapa, física, semillas y resultados. Para una habilidad, anota la primera aparición observada y cuándo vuelve a aparecer. Incluye la frecuencia y el denominador, por ejemplo, ocho rondas de cien con la secuencia contra `edge`.
- Guarda el archivo de evidencia bajo `trainig_record/` con el nombre de la fila. Para combos, conserva la ronda completa o muestra suficiente contexto antes y después del evento. El documento conserva el nombre y el estado del archivo para que podamos encontrarlo al preparar una presentación.

### Comprobación en los PR

La comprobación `registro-entrenamientos` revisa el PR completo hacia `main`. Si añade, cambia, renombra o elimina pesos, exige líneas añadidas o actualizadas en este documento. Incluye formatos como ONNX y PyTorch, las políticas de Unity y los pesos de MiniZero guardados como texto. Al revisar el PR, comprueba que la entrada documenta el modelo afectado y su presupuesto.
