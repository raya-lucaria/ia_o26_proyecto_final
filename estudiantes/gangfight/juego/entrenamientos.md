# Registro de entrenamiento de GangFight

Actualizado el 9 de diciembre de 2026.

| Línea | Base acordada | Última versión disponible | Presupuesto medido |
| --- | --- | --- | --- |
| **NN · PPO, 3×512 Swish** | Checkpoint denso de **8.860.119 decisiones** derivado de OZY_NN de 5 M | **NN 18,86 M** · [ONNX final](results/overnight-2026-11-30-10m-10m/nn/run/GangFightFighterV4.onnx) · [checkpoint final](results/overnight-2026-11-30-10m-10m/nn/run/GangFightFighterV4/checkpoint.pt) | **10.000.147 decisiones nuevas** en **2 h 53 min 52 s** de proceso durante la corrida nocturna |
| **NN + LSTM · PPO, 2×512 Swish + LSTM de 128** | Transferencia de las dos primeras capas de **OZY_NN de 5 M** al actor y al crítico recurrentes | **NN + LSTM 10 M** · [ONNX final](results/overnight-2026-11-30-10m-10m/nn-lstm/run/GangFightFighterV4.onnx) · [checkpoint final](results/overnight-2026-11-30-10m-10m/nn-lstm/run/GangFightFighterV4/checkpoint.pt) | **10.000.050 decisiones nuevas** en **2 h 58 min 35 s** de proceso durante la corrida nocturna |
| **LSTM · PPO de recompensas para duelos** | LSTM V5 de +30 M con una entrada adicional de reloj | **Recompensa completa**, semilla 41 · [ONNX jugable](Assets/GangFight/Resources/Policies/V6/RecompensaCompleta.onnx) | **25.001.387 decisiones nuevas** entre 12 ramas, **11 h 35 min** de proceso |
| **LSTM V6 · continuación con cargo por caída** | Recompensa completa, semilla 41, paso **2.083.386** | **Recompensa completa +30 M**, paso **32.083.461** · [ONNX jugable](Assets/GangFight/Resources/Policies/V6/RecompensaCompleta30M.onnx) | **30.000.075 decisiones nuevas**, **12 h 56 min** de proceso |
| **LSTM V6 · continuación contra Jaguar fase 10** | Recompensa completa, semilla 41, paso **85.940.148** | **NN recompensa completa 120 M+**, paso **130.473.926** · [ONNX jugable](Assets/GangFight/Resources/Policies/V6/RecompensaCompleta120MPlus.onnx) | **44.533.778 decisiones nuevas**, **10 h de reloj** |
| **MiniZero · familia AlphaZero adaptada** | Genealogía propia. La v3 continúa los pesos de MiniZero v2 | **MiniZero v3** en Unity, [V3Selected.txt](Assets/GangFight/Resources/Policies/MiniZero/V3Selected.txt). El [piloto de planificación](training/minizero/planning-cooperative-evaluated/RESULTADOS.md) es la iteración experimental posterior de esta rama | **4 min 13 s** de trabajo medido para v3, incluido entrenamiento, validación y prueba. Se entrenaron **3 × 768 episodios** y se publicó el checkpoint de 512 episodios de la semilla 43 |
| **AlphaTemp · red densa con temperatura** | Proxy congelado 347×64 y transferencia a respuesta 348×64 | **AlphaTemp**, checkpoint 32 seleccionado con validation · [Respuesta](Assets/GangFight/Resources/Policies/AlphaTemp/Response.txt) · [Proxy](Assets/GangFight/Resources/Policies/AlphaTemp/Proxy.txt) | **96 partidas**, **5,293 ejemplos**, **1 h 3 min 51 s** de ejecución con validación |
| **Algoritmo genético · reglas con genes y maniobras** | Semillas de `chase` y `edge`, más maniobras al azar. La próxima corrida parte de **Genético duelo** y **Genético grupo** | [Duelo.json](Assets/GangFight/Resources/Genomes/Duelo.json) y [Grupo.json](Assets/GangFight/Resources/Genomes/Grupo.json) en Unity. Cada genoma es el estado completo: no hay checkpoint aparte | **4 h 51 min** de evolución en dos corridas, **588.800 rondas** simuladas |

| **Jaguar · PPO con autojuego y LoRA, 3×512 Swish** | Pesos aleatorios, con entradas nuevas (343). Las redes anteriores entrenaron como rivales | **Jaguar** en Unity, [Jaguar.onnx](Assets/GangFight/Resources/Policies/Jaguar/Jaguar.onnx). Explicación y bitácora en [docs/Jaguar.md](docs/Jaguar.md) | **444.448.239 decisiones** en **7 h 24 min**, semilla 41 |

En PPO contamos **decisiones del entrenador**, una observación y una acción por muestra. Los tiempos de la corrida nocturna suman los procesos de entrenamiento, incluidos arranque, pausas y exportación. El trabajo de la noche sumó **5 h 52 min 27 s** para **20.000.197 decisiones nuevas**. Ambas corridas usaron el mismo jugador V4 del 25 de noviembre en un Mac ARM64 de 32 GB, semilla 41, dos simuladores con cuatro arenas cada uno y un hilo de PyTorch. Las configuraciones están guardadas con los modelos. [NN](results/overnight-2026-11-30-10m-10m/nn/config.yaml) · [NN + LSTM](results/overnight-2026-11-30-10m-10m/nn-lstm/config.yaml)

En MiniZero se registran **episodios** y el tipo de tiempo informado. Algunas cifras incluyen evaluación, por lo que se etiquetan por separado. Las versiones jugables son archivos de inferencia. Los checkpoints de entrenamiento conservan el estado necesario para continuar en su arquitectura.

## NN · OZY_NN

La línea principal arrancó con pesos aleatorios, 526 observaciones V4, ocho ramas discretas de acción y semilla 41. El simulador usó CPU, dos procesos y cuatro arenas por proceso. Las evaluaciones congeladas y las curvas hasta 5 M están en el [resumen de la corrida](results/v1-512x3-continuacion-68min-2026-11-25-s41/summary.json) y en el [CSV de TensorBoard](results/v1-512x3-continuacion-68min-2026-11-25-s41/training-curves.csv). El rival jugable sigue siendo [OZY_NN de 5 M](Assets/GangFight/Resources/Policies/V4/OZY_NN.onnx).

| Corrida | Punto de partida | Decisiones nuevas | Total del checkpoint | Tiempo medido |
| --- | --- | ---: | ---: | ---: |
| Primer tramo mixto | Inicialización aleatoria | 1.343.182 | 1.343.182 | 25 min 00 s |
| Continuación mixta | Primer tramo de 25 min | 3.656.829 | 5.000.011 | 1 h 06 min 06 s |
| Rama especializada contra el muñeco, arena pequeña | Primer tramo de 25 min | 956.817 | 2.299.999 | 15 min 41 s |
| Continuación mixta hasta 8,86 M | OZY_NN de 5.000.011 | 3.860.108 | 8.860.119 | 1 h 05 min 50 s de proceso |
| Continuación nocturna | Checkpoint de 8.860.119 | 10.000.147 | 18.860.266 | 2 h 53 min 52 s de proceso |

La rama especializada añadió **15 min 41 s** a la ruta que partió del checkpoint de 25 minutos. Su [checkpoint](results/v1-pasos-2-y-3-2026-11-26-s41/easy/v1-512x3/GangFightFighterV4/checkpoint.pt) ganó **84/100** contra el muñeco en su arena fácil y **56/100** contra `edge` en la arena normal. A igual presupuesto, la rama mixta ganó **27/100** y **26/100**, respectivamente. Es una comparación de una semilla. [Resultados por escenario](results/v1-pasos-2-y-3-2026-11-26-s41/easy-results.csv)

### Hitos por millón de decisiones

Los porcentajes son medias de los intervalos registrados durante cada millón en la corrida mixta. Sirven para describir cambios de rendimiento. Para atribuir una habilidad a un hito hace falta una evaluación congelada con eventos o vídeo. Los nombres de pesos corresponden al checkpoint más cercano que existe en esta máquina. [Checkpoint final de 5 M](results/v1-512x3-continuacion-68min-2026-11-25-s41/v1-512x3/GangFightFighterV4/checkpoint.pt)

| Hito | Qué se observó | Checkpoint de ese hito | Clip previsto en `trainig_record/nn/` |
| --- | --- | --- | --- |
| **1 M** | **32,7 %** de victorias en entrenamiento. En la evaluación intermedia de 666.978 decisiones ya había victorias contra `chase` y `edge`. Es una observación anterior al hito de 1 M. | `GangFightFighterV4-999907.pt` | `nn_01M_duelo.mp4` · pendiente |
| **2 M** | **35,0 %** de victorias. Las rondas fueron más largas y **19,2 %** llegaron al límite. En el checkpoint anterior de 1,34 M se observaron **2/100** rondas con agarre, levantamiento y lanzamiento contra `edge`. | `GangFightFighterV4-1999831.pt` | `nn_02M_duelo.mp4` · pendiente |
| **3 M** | **53,5 %** de victorias y **13,0 %** de rondas por tiempo. Es el primer bloque de 1 M con mayoría de victorias en la mezcla registrada. | `GangFightFighterV4-2999878.pt` | `nn_03M_duelo.mp4` · pendiente |
| **4 M** | **74,8 %** de victorias y **4,1 %** de rondas por tiempo. La duración media de los intervalos baja a **11,5 s** simulados por ronda. | `GangFightFighterV4-3999981.pt` | `nn_04M_duelo.mp4` · pendiente |
| **5 M** | **82,0 %** de victorias en el último bloque. En evaluación congelada, **84/100** contra el muñeco, **100/100** contra `random`, **88/100** contra `chase` y **53/100** contra `edge`. Contra `edge`, la secuencia de agarre, levantamiento y lanzamiento apareció en **8/100** rondas, con siete expulsiones atribuidas en los dos segundos siguientes. | `GangFightFighterV4-5000011.pt` · exportado como `OZY_NN.onnx` | `nn_05M_duelo.mp4` · pendiente |

La carpeta local ya contiene `nn_0000000-a-1343182_curva.png`, `nn_0000000-a-5000011_curva.png` y `nn_5000011_duelos.png`. Son gráficas de las corridas guardadas. El [reporte de 1.048 duelos](results/duelos-ozy-nn-2026-11-30/resumen-parcial.json) corresponde a otra prueba del modelo congelado con la compilación `45054ad` y sus mapas.

### Hitos de la continuación desde 8,86 M

La corrida nocturna reanudó pesos y optimizador, incluida una parada intermedia en 9.305.018 decisiones. Se usó PPO con tasa constante de `0,00005` y la misma mezcla de `chase`, `edge`, `random` y `passive`. Los porcentajes y segundos de la tabla son promedios de 100 resúmenes de TensorBoard por cada millón adicional. Los pesos locales están en `results/overnight-2026-11-30-10m-10m/nn/hitos/`, con nombres como `01M-9860359.pt` y `01M-9860359.onnx`.

| Millón adicional | Paso guardado | Victorias en entrenamiento | Duración media en entrenamiento | Victorias en Plataforma | Combos (con expulsión) | Clip previsto en `trainig_record/nn/` |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 9.860.359 | 91,89 % | 4,75 s | 21/40 | 1 (0) | `nn_cont_01M_duelo.mp4` |
| 2 | 10.860.126 | 92,59 % | 4,30 s | 16/40 | 0 (0) | `nn_cont_02M_duelo.mp4` |
| 3 | 11.860.171 | 93,24 % | 4,40 s | 28/40 | 2 (0) | `nn_cont_03M_duelo.mp4` |
| 4 | 12.860.218 | 94,53 % | 4,21 s | 18/40 | 3 (1) | `nn_cont_04M_duelo.mp4` |
| 5 | 13.860.302 | 94,82 % | 4,17 s | 24/40 | 1 (1) | `nn_cont_05M_duelo.mp4` |
| 6 | 14.860.188 | 95,41 % | 3,90 s | 17/40 | 0 (0) | `nn_cont_06M_duelo.mp4` |
| 7 | 15.860.127 | 95,71 % | 3,97 s | 20/40 | 0 (0) | `nn_cont_07M_duelo.mp4` |
| 8 | 16.860.129 | 96,10 % | 3,82 s | 29/40 | 2 (1) | `nn_cont_08M_duelo.mp4` |
| 9 | 17.860.154 | 96,48 % | 3,78 s | 22/40 | 1 (1) | `nn_cont_09M_duelo.mp4` |
| 10 | 18.860.266 | 96,47 % | 3,66 s | 25/40 | 0 (0) | `nn_cont_10M_duelo.mp4` |

La NN llegó al último bloque con **4,58 puntos porcentuales** más de victorias y rondas **1,09 s** más cortas que en el primero contra la mezcla de entrenamiento. En Plataforma, el máximo de esta muestra fue **29/40** a 16,86 M. El último checkpoint ganó **25/40**. Los clips de esta tabla están pendientes.

## NN + LSTM

El piloto existente **arrancó con pesos aleatorios**. Su red tiene dos capas densas de 512 unidades y una LSTM de 128. El historial se entrena en secuencias de 32 decisiones. La evaluación verificó la exportación ONNX, inferencia local en Unity y 12 reinicios de memoria al terminar episodios. Su control de las mismas capas densas entrenó **32.801 decisiones en 55 s**. El cómputo de ambas variantes sumó **2 min 00 s**. [Validación del piloto](results/v1-pasos-2-y-3-2026-11-26-s41/architecture-validation.json)

La corrida nocturna inició desde un checkpoint recurrente nuevo con las primeras dos capas densas de OZY_NN de 5.000.011 decisiones copiadas al actor y al crítico. Se inicializaron la memoria, las cabezas de acción y valor y el optimizador. El aprendizaje PPO empezó en el paso cero con tasa inicial de `0,0003` y descenso lineal. El rival jugable [Lstm128.onnx](Assets/GangFight/Resources/Policies/V4/Lstm128.onnx) corresponde al piloto de 32.834 decisiones.

### Hitos de la corrida recurrente

Las métricas usan el mismo criterio de bloques que la tabla de la NN. Los archivos siguen el mismo patrón en `results/overnight-2026-11-30-10m-10m/nn-lstm/hitos/` en local, por ejemplo `01M-1000038.onnx`.

| Millón adicional | Paso guardado | Victorias en entrenamiento | Duración media en entrenamiento | Victorias en Plataforma | Combos (con expulsión) | Clip previsto en `trainig_record/nn-lstm/` |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 1.000.038 | 31,55 % | 17,94 s | 14/40 | 0 (0) | `nn-lstm_01M_duelo.mp4` |
| 2 | 2.000.165 | 32,77 % | 21,33 s | 13/40 | 1 (0) | `nn-lstm_02M_duelo.mp4` |
| 3 | 3.000.051 | 33,41 % | 23,92 s | 13/40 | 0 (0) | `nn-lstm_03M_duelo.mp4` |
| 4 | 4.000.142 | 35,49 % | 23,11 s | 10/40 | 1 (0) | `nn-lstm_04M_duelo.mp4` |
| 5 | 5.000.115 | 38,99 % | 22,83 s | 14/40 | 1 (0) | `nn-lstm_05M_duelo.mp4` |
| 6 | 6.000.147 | 41,57 % | 23,00 s | 7/40 | 4 (0) | `nn-lstm_06M_duelo.mp4` |
| 7 | 7.000.155 | 51,48 % | 21,31 s | 13/40 | 7 (0) | `nn-lstm_07M_duelo.mp4` |
| 8 | 8.000.168 | 63,77 % | 16,36 s | 10/40 | 6 (1) | `nn-lstm_08M_duelo.mp4` |
| 9 | 9.000.123 | 69,96 % | 13,40 s | 9/40 | 7 (1) | `nn-lstm_09M_duelo.mp4` |
| 10 | 10.000.050 | 73,80 % | 11,69 s | 15/40 | 5 (0) | `nn-lstm_10M_duelo.mp4` |

El séptimo bloque fue el primero con mayoría de victorias en la mezcla. Del sexto al décimo bloque, los finales por tiempo bajaron de **21,78 % a 5,36 %** en entrenamiento. Contra la CPU difícil en Plataforma ganó **14/40** a 1 M y **15/40** a 10 M. La mejora más clara fuera del entrenamiento está en la frecuencia de las maniobras con agarre. Los clips están pendientes, incluida la evidencia del piloto `nn-lstm_0032834_prueba.mp4`.

## Duelos de los checkpoints finales · 1 de diciembre de 2026

Se jugaron **300 rondas** en el ejecutable nativo de Unity 6000.3.18f1 para macOS ARM64, compilado desde `fc3f909` con la física actual del juego. Las tres comparaciones usaron Plataforma en modo Brawl, ventilador apagado, multiplicador de lanzamiento `1,2` y límite de **45 s simulados** por ronda. Se reutilizaron las 50 semillas `94001` a `94050` en cada cruce, con una ronda desde cada lado por semilla. La CPU difícil es el bot integrado de nivel 3 (`brawler:3`). [Resumen y huellas SHA-256](results/overnight-2026-11-30-10m-10m/evaluacion-final/resumen.json) · [CSV de las 300 rondas](results/overnight-2026-11-30-10m-10m/evaluacion-final/rondas.csv)

| Primer rival | Segundo rival | Gana el primero | Gana el segundo | Por tiempo | Empates | Mediana de duración |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| NN 18.860.266 | NN + LSTM 10.000.050 | **33** | 27 | 40 | 0 | 37,18 s |
| NN 18.860.266 | CPU difícil | **59** | 40 | 1 | 0 | 6,58 s |
| NN + LSTM 10.000.050 | CPU difícil | 35 | **61** | 4 | 0 | 11,36 s |

La NN tuvo **24 puntos porcentuales** más de victorias que la LSTM contra la CPU difícil. Entre las dos redes hubo seis victorias de diferencia y 40 rondas llegaron al límite. Las políticas tuvieron distintos presupuestos acumulados, inicialización y ajustes de PPO. El resultado caracteriza a los dos checkpoints en este escenario.

Contra la CPU difícil, la LSTM lanzó en **63/100** rondas, levantó al rival en **28/100** y encadenó el combo de agarre, levantamiento y lanzamiento en **13/100**. La NN registró **43/100**, **5/100** y **3/100**, respectivamente. La NN logró **58** expulsiones atribuidas y **23** ocurrieron en los 3 s siguientes a un KO que ella provocó. La LSTM logró **34** expulsiones y **2** siguieron a uno de sus KO en ese intervalo. Las dos políticas peleaban de manera distinta incluso en el mismo mapa. [Eventos de los duelos finales](results/overnight-2026-11-30-10m-10m/evaluacion-final/resumen.json)

## Qué cambió durante la corrida nocturna

La evaluación por hitos suma **1.132 rondas** con los pesos congelados y la misma física Brawl de los duelos finales. En **Plataforma** se prueban los veinte hitos nocturnos, la OZY_NN jugable de 5 M y el checkpoint de 8,86 M que inició la continuación. Son 40 rondas por checkpoint contra la CPU difícil con las semillas `95001` a `95020` y ambos lados de salida. En **Cenote** se prueban inicialmente siete checkpoints con las semillas `95001` a `95018` y ambos lados. Ese mapa tiene una caja y dos cántaros agarrables. El modo de evaluación en Plataforma se ejecuta sin el bloque de práctica. [Resultados por checkpoint](results/overnight-2026-11-30-10m-10m/evaluacion-hitos/resumen.json) · [Rondas y segundos de los eventos](results/overnight-2026-11-30-10m-10m/evaluacion-hitos/rondas.csv)

Un **combo** requiere que la política agarre al rival, active el levantamiento con dos manos y lo lance dentro de los 2 s siguientes, manteniendo al menos un agarre entre el levantamiento y el lanzamiento. Se registra una **expulsión tras combo** si el juego atribuye la eliminación a la misma política en los 2 s siguientes al lanzamiento. Las tablas cuentan rondas con al menos un evento. La primera aparición es la más temprana entre los pesos muestreados para ese escenario y esos rivales.

Para los objetos se cuenta el levantamiento, el lanzamiento y el impacto por separado. La observación V4 incluye el estado de ambos luchadores, las extremidades y las fases de ataque, además de información de los bordes y el ventilador. Los objetos móviles carecen de coordenadas, velocidades e identidad propias en ese vector. Un contacto registrado permite documentar lo que hizo el bot en la ronda. Para probar que busca objetos, hace falta variar su posición y medir si vuelve a elegirlos. [Observaciones V4](Assets/GangFight/Runtime/FighterAgent.cs)

### Cambios de conducta observados en Plataforma

- **NN.** OZY_NN de 5 M ganó **9/40** y ya ejecutaba el combo completo en **5/40**. En la semilla `95020`, salida `0`, encadenó el lanzamiento a los **17,52 s** y la expulsión a los **19,10 s**. La continuación había subido a **19/40** antes de arrancar la noche. En el primer hito nocturno con expulsión tras combo, a **12,86 M**, la semilla `95003`, salida `1`, registró el lanzamiento a los **12,56 s** y la expulsión a los **13,54 s**. Las victorias de la NN pueden subir aunque baje la frecuencia del combo.
- **NN + LSTM.** La primera aparición de la secuencia fue a **2 M**, en **1/40** rondas. En la semilla `95016`, salida `0`, levantó a los **1,02 s**, lanzó a los **1,08 s** y acabó perdiendo. Entre **6 M y 10 M** apareció en **4 a 7 de cada 40** rondas por hito. La primera expulsión tras combo de la muestra llegó a **8 M**, en la semilla `95014`, salida `0`. Hubo levantamiento a los **21,04 s**, lanzamiento a los **21,72 s** y expulsión a los **23,32 s**. La frecuencia de la maniobra subió antes de que apareciera un remate.

### Rendimiento en Cenote y objetos

| Checkpoint | Victorias | Rondas con levantamiento de objeto | Rondas con lanzamiento de objeto | Rondas con impacto de objeto |
| --- | ---: | ---: | ---: | ---: |
| NN 5 M | 15/36 | 0 | 3 | 0 |
| NN 8,86 M | 18/36 | 1 | 4 | 0 |
| NN 13,86 M | 16/36 | 0 | 4 | 0 |
| NN 16,86 M | **25/36** | 0 | 0 | 0 |
| NN 18,86 M | 15/36 | 1 | 2 | 0 |
| NN + LSTM 6 M | 14/36 | 0 | 2 | 0 |
| NN + LSTM 8 M | 11/36 | 1 | 5 | 1 |
| NN + LSTM 10 M | 16/36 | 4 | 8 | 0 |

Los dos modelos finales quedaron cerca en Cenote, **15/36** para la NN y **16/36** para la LSTM. La NN de **16,86 M** se añadió al corte de Cenote en la confirmación y ganó **25/36**, con una expulsión atribuida en cada victoria. En las **288 rondas** de Cenote hubo **28** con un lanzamiento de objeto y **una** con impacto. El impacto lo registró la LSTM de **8 M** a los **4,44 s** en la semilla `95002`, salida `1`. El golpe no causó KO y la CPU ganó esa ronda. OZY_NN ya podía lanzar objetos a 5 M. La LSTM de 10 M los lanzó en ocho rondas y no registró impactos.

La gráfica local `trainig_record/duelos_hitos_plataforma_cenote_2026-12-01.png` reúne las victorias y los combos en Plataforma y las victorias en Cenote. Las rondas citadas se pueden localizar por mapa, modelo, semilla y lado en el CSV. Los vídeos están pendientes de grabación.

### Confirmación de la NN y decisión de entrenamiento

La NN de **16,86 M** lideró el primer corte de Plataforma con **29/40**. Para comprobar ese resultado frente al checkpoint inicial y al final, se usaron 50 semillas distintas del corte exploratorio (`94001` a `94050`) y ambos lados. Se repitieron los 100 duelos de la NN final con sus semillas originales. [Resumen de la confirmación](results/overnight-2026-11-30-10m-10m/evaluacion-hitos/validacion.json) · [Rondas de confirmación](results/overnight-2026-11-30-10m-10m/evaluacion-hitos/validacion.csv)

| Checkpoint de la NN | Plataforma, confirmación | Cenote, mismas 18 semillas para los tres |
| --- | ---: | ---: |
| 8,86 M, inicio nocturno | 50/100 | 18/36 |
| 16,86 M, seleccionado en el primer corte | 49/100 | **25/36** |
| 18,86 M, final | **59/100** | 15/36 |

En Plataforma la mejora del inicio al final fue de **9 puntos porcentuales**. El intervalo del 95 % por remuestreo de semillas completas fue **−5 a +23 puntos**. En Cenote, el intermedio aventajó al final en **27,8 puntos** en la muestra. La estabilidad cerca de **96,5 %** en la mezcla de entrenamiento y la incertidumbre ante la CPU difícil indican rendimientos decrecientes con la receta actual. El límite de la arquitectura sigue abierto.

1. **Seguir con la NN densa.** Usar **18.860.266** como referencia de Plataforma y conservar **16.860.129** como candidata de Cenote y control de generalización. Sus pesos intermedios están en `nn/hitos/08M-16860129.pt` y `nn/hitos/08M-16860129.onnx` dentro de la corrida local.
2. **Probar un bloque de dos millones de decisiones con la física actual.** Empezar desde la NN de 18,86 M y comparar la mezcla habitual con una variante que incluya a la CPU difícil, con presupuesto y ajustes iguales. Reservar semillas para evaluar ambos mapas. Usar **+5 puntos** como mejora mínima de interés y estimar el intervalo por semilla. Si dos bloques seguidos dejan el límite superior del intervalo debajo de ese margen y tampoco aparecen maniobras reproducibles, cambiar la mezcla o las observaciones. Evaluar el rendimiento en cada mapa antes de elegir un único modelo jugable.
3. **Conservar la LSTM para el estudio de maniobras.** Guardar los hitos de **2 M, 6 M, 8 M y 10 M** para ilustrar la primera secuencia, su repetición, su primer remate y el resultado final. Si se quiere medir qué aporta la memoria, comparar con una NN usando las mismas observaciones, rivales, presupuesto y semillas de entrenamiento. Medir combos que terminan en expulsión además de victorias.
4. **Dar a la política información de los objetos antes de invertir en ese comportamiento.** Una primera prueba puede añadir posición y velocidad relativas de los objetos cercanos, variar sus posiciones de inicio y medir por separado levantar, lanzar, impactar y ganar la ronda. Esto permite distinguir encuentros ocasionales del uso repetido de objetos en posiciones nuevas.

## NN_V4 frente a NN_V5 · Observación de objetos

Las dos ramas parten de **18.860.266 decisiones** de la NN densa del PR #9. Mantienen PPO, tres capas de 512 unidades y las ocho ramas discretas de acción. Se transfieren actor y crítico y se reinician el contador de la continuación y el optimizador en ambas ramas.

| Rama | Entradas | Diferencia | Decisiones nuevas | Tiempo de ejecución | Artefactos finales |
| --- | ---: | --- | ---: | ---: | --- |
| `NN_V4` | 526 | Observaciones originales en el mismo orden | 10.000.153 | 4 h 12 min 13 s | [Checkpoint](results/nn-v4-v5-objetos-2026-12-01/nn-v4/run/GangFightFighterV4/checkpoint.pt) · [ONNX](results/nn-v4-v5-objetos-2026-12-01/nn-v4/hitos/10M-10000153.onnx) |
| `NN_V5` | 565 | Las 526 originales más 13 valores por cada uno de los tres objetos cercanos | 10.000.242 | 4 h 11 min 33 s | [Checkpoint](results/nn-v4-v5-objetos-2026-12-01/nn-v5/run/GangFightFighterV5/checkpoint.pt) · [ONNX](results/nn-v4-v5-objetos-2026-12-01/nn-v5/hitos/10M-10000242.onnx) |

Cada bloque de objeto incluye presencia, posición y velocidad relativas en los ejes del luchador, tipo (`caja`, `cántaro`, `otro`) y agarre (`libre`, `propio`, `rival`). Un agarre compartido activa `propio` y `rival`. Los objetos se ordenan por distancia e identificador de registro para desempatar. Las entradas vacías se rellenan con ceros. Las columnas nuevas del actor y el crítico empiezan en cero. En la prueba previa de 128 observaciones, la diferencia máxima inicial en los logits, las probabilidades de acción y el valor fue **0**.

Cada rama alternó los rivales congelados de **18.860.266** y **16.860.129** en Plataforma y Cenote. Se usó un simulador por mapa, dos arenas por simulador y un hilo de PyTorch. Cenote varió las posiciones de sus objetos en cada ronda con una semilla propia. V4 y V5 completaron **20.000.395 decisiones nuevas** en **8 h 23 min 46 s** de ejecución registrada. La secuencia terminó el 2 de diciembre a las **07:40**, hora de Ciudad de México. El reloj de pared también incluyó la suspensión del Mac al cerrar la tapa. El mismo proceso retomó V5 al despertar. En V5 se registraron cinco pausas del supervisor y una muestra pico de CPU de 100 %. [Resumen de la corrida](results/nn-v4-v5-objetos-2026-12-01/resumen-entrenamiento.json) · [Supervisor](training/benchmarks/object_input_run.py)

Las cifras por bloque promedian 100 intervalos de TensorBoard contra los rivales de entrenamiento. El diagnóstico a 2 M se guardó sin cambiar la configuración de la corrida. [Curva de entrenamiento](results/nn-v4-v5-objetos-2026-12-01/curva-entrenamiento.csv) · [Diagnóstico V4](results/nn-v4-v5-objetos-2026-12-01/nn-v4/diagnostico-02M.json) · [Diagnóstico V5](results/nn-v4-v5-objetos-2026-12-01/nn-v5/diagnostico-02M.json)

| Millón nuevo | Hito V4 · decisiones | Victorias V4 | Hito V5 · decisiones | Victorias V5 |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 1.000.106 | 56,72 % | 1.000.239 | 55,06 % |
| 2 | 2.000.030 | 58,46 % | 2.000.099 | 59,92 % |
| 3 | 3.000.119 | 61,91 % | 3.000.070 | 61,78 % |
| 4 | 4.000.149 | 61,76 % | 4.000.239 | 62,35 % |
| 5 | 5.000.070 | 62,44 % | 5.000.094 | 64,97 % |
| 6 | 6.000.015 | 64,35 % | 6.000.064 | 65,85 % |
| 7 | 7.000.093 | 65,43 % | 7.000.015 | 64,76 % |
| 8 | 8.000.211 | 65,53 % | 8.000.007 | 66,04 % |
| 9 | 9.000.065 | 67,73 % | 9.000.228 | 67,50 % |
| 10 | 10.000.153 | 67,94 % | 10.000.242 | 66,43 % |

Durante el último millón, la duración media de ronda fue de **15,67 s** en V4 y **14,47 s** en V5. Los finales por tiempo promediaron **7,98 %** y **7,26 %**, respectivamente. En el diagnóstico de las últimas 100.000 decisiones del hito de 2 M, las victorias promediaron **66,22 %** en V4 y **64,70 %** en V5. Las dos ventanas describen la mezcla de rivales usada durante el aprendizaje.

La evaluación empareja los hitos 0, 2, 5 y 10 M con **50 semillas y dos lados** por comparación. Los rivales de evaluación son la CPU difícil y Genético duelo. En Cenote se incluye la NN de 16,86 M como referencia y una prueba que cambia la posición inicial de la caja. El protocolo fijó las colocaciones, la definición de oportunidad y la ronda del vídeo de 5 M antes de observar resultados. [Protocolo](results/nn-v4-v5-objetos-2026-12-01/evaluation/plan.json) · [Evaluador](training/evaluation/object_input.py)

Se completaron **3.600 rondas** en la compilación nativa de Unity ARM64, preparada desde `392545b` con los cambios del experimento. A 0 M, V4 y V5 coincidieron en desenlace y duración en **400 de 400** pares. La referencia de 16,86 M ganó **39 de 100** frente a la CPU difícil y **49 de 100** frente a Genético duelo en Cenote con estas colocaciones. La tabla muestra las políticas finales. Cada celda de resultado contiene victorias, derrotas, empates y finales por tiempo, en ese orden. [Resumen de los cuatro hitos](results/nn-v4-v5-objetos-2026-12-01/evaluation/resultados/resumen.json) · [Datos por ronda](results/nn-v4-v5-objetos-2026-12-01/evaluation/resultados/rondas.csv) · [Huellas de los modelos](results/nn-v4-v5-objetos-2026-12-01/evaluation/models.json)

| Mapa | Rival | V4 a 10 M | V5 a 10 M | Diferencia de victorias V5 − V4 | Intervalo del 95 % |
| --- | --- | ---: | ---: | ---: | ---: |
| Plataforma | CPU difícil | 72 / 24 / 2 / 2 | 59 / 41 / 0 / 0 | −13 pp | −25 a −1 pp |
| Plataforma | Genético duelo | 60 / 33 / 1 / 6 | 58 / 35 / 2 / 5 | −2 pp | −16 a +12 pp |
| Cenote | CPU difícil | 68 / 31 / 0 / 1 | 73 / 26 / 0 / 1 | +5 pp | −8 a +18 pp |
| Cenote | Genético duelo | 79 / 17 / 1 / 3 | 83 / 17 / 0 / 0 | +4 pp | −7 a +15 pp |

En Cenote, los intervalos incluyen tanto una pérdida como una ganancia superior a **5 puntos**. En Plataforma, ambos intervalos incluyen pérdidas superiores a 5 puntos y el de la CPU difícil queda por debajo de cero. Los intervalos se calcularon remuestreando semillas de evaluación completas. El experimento usó una semilla de entrenamiento por rama.

Frente a la CPU difícil en Cenote, a 2 M V5 aprovechó **61 de 143** oportunidades de agarre y V4 **36 de 119**. La diferencia fue **+12,4 puntos porcentuales** a favor de V5, con intervalo del 95 % de **+0,5 a +24,7**. A 10 M quedó en **60 de 124** frente a **64 de 137**, una diferencia de **+1,7 puntos** con intervalo de **−10,1 a +13,8**. En ese último hito se registraron **93 lanzamientos de V5** y **69 de V4**, con **0 y 1** impactos, respectivamente. La muestra quedó por debajo del mínimo previsto para juzgar puntería.

Contra Genético duelo en Cenote, al final V5 aprovechó **37 de 121** oportunidades de agarre frente a **35 de 120** de V4, con intervalo de **−8,9 a +12,1 puntos** para la diferencia. V5 lanzó **45** veces y V4 **32**. Ambas registraron cero impactos. Al reubicar solo la caja en Cenote frente a la CPU difícil, V5 desplazó su trayectoria **0,20 m** más que V4 hacia la nueva posición a los 2 s. El intervalo del 95 % fue de **−0,16 a +0,58 m**, sobre 100 pares observados. El intervalo deja abierta la pregunta de si V5 cambia de ruta para buscar el objeto.

Conviene conservar **V4 como referencia de combate**. V5 registró más lanzamientos en Cenote contra ambos rivales, con un efecto de agarre temprano que se redujo al final. Para decidir sobre la utilidad de las observaciones nuevas, se puede repetir con otra semilla de entrenamiento y medir si el aumento de agarres o lanzamientos se convierte en impactos y victorias.

La comparativa grabada en Unity está en `trainig_record/nn-v4-v5_05M_cenote_comparativa.mp4`. La captura reprodujo la colocación, el desenlace, la duración y los conteos de agarre, lanzamiento, impacto y KO de las rondas con la semilla reservada. El clip `trainig_record/nn-v5_02M_cenote_ejemplo_impacto.mp4` ilustra un impacto de caja de V5 a los **0,54 s**, en la semilla `265630` y el lado `1`. V5 perdió esa ronda. [Ficha de la comparativa](results/nn-v4-v5-objetos-2026-12-01/evaluation/video-captura.json) · [Ficha del impacto](results/nn-v4-v5-objetos-2026-12-01/evaluation/video-impacto.json)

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

## Jaguar

Red densa de 709.648 parámetros entrenada del 4 al 5 de diciembre de 2026 en una MacBook Air M4 de 16 GB, con la física completa de pelea: las fases 1 a 6 sobre el juego del commit `5018c07` y de la 7 en adelante sobre `affddde`, que trajo los luchadores de masa. Usa un simulador propio, `--gf-mode dojo`, que llega a unas 37.000 decisiones por segundo. La explicación, la bitácora con lo que salió mal y los límites están en [docs/Jaguar.md](docs/Jaguar.md).

| Fase | Punto de partida | Decisiones nuevas | Total | Tiempo | Qué buscaba |
| --- | --- | ---: | ---: | ---: | --- |
| 1 · Duelos | Pesos aleatorios | 26.277.581 | 26.277.581 | 27 min | Pelear en los nueve escenarios |
| 2 · Iniciativa y grupos | Fase 1, en 24,1 M | 62.235.242 | 86.348.225 | 60 min | Dejar de esperar quieta |
| 3 · Victorias limpias | Fase 2 | 70.747.395 | 157.095.620 | 70 min | No tirarse con el rival |
| 4 · Defensa | Fase 3 | 47.786.442 | 204.882.062 | 45 min | Cerrar los huecos que encontraron dos redes cazadoras |
| 5 · Estilo con LoRA | Fase 4 congelada, rango 32 | 20.173.279 | 225.055.341 | 22 min | Cadenas de golpes más largas |
| 6 · Defensa con estilo | Fase 5 fundida en los pesos, λ = 0,75 | 32.804.263 | 257.859.604 | 45 min | Cerrar el hueco que encontró el cuarto cazador |
| 7 · Luchadores de masa | Fase 6 | 44.672.338 | 302.531.942 | 40 min | Aprender la física nueva: brazos y cabeza sueltos |
| 8 · Golpes voladores con LoRA | Fase 7 congelada, rango 32 | 27.024.861 | 329.556.803 | 25 min | Patadas voladoras y malabares |
| 9 · Defensa con acrobacias | Fase 8 fundida en los pesos, λ = 1 | 54.401.223 | 383.958.026 | 50 min | Cerrar el hueco del cazador F |
| 10 · Fuerza y cuidado | Fase 9 | 60.490.213 | 444.448.239 | 60 min | Cerrar el hueco del cazador G y dejar de caerse sola |

**Prueba final.** 12.600 rondas con la semilla nueva 9601 contra 14 rivales en los nueve escenarios: **97,5 %** de victorias, 97,4 % contra la CPU difícil, 95,6 % contra NN V4 +10 M y 93,7 % contra NN V5 +10 M. Frente a frente le gana 62,7 % a la fase 7, que se publicó antes. Una capa de estilo más, la fase 11 (25.437.716 decisiones, 25 min), no se publicó porque la hacía más fácil de explotar. [Resultados](training/dojo/resultados/prueba-final.txt)

Los puntos de control quedan en esta computadora, en `results/jaguar-2026-12-03/fase10-final/punto.pt` (la publicada), `fase7-masa/punto.pt` (la anterior), `fase8-acrobacias/punto.pt` y `fase11-estilo/punto.pt` (adaptadores LoRA aparte) y `fase4/punto.pt` (sin estilo). El ONNX publicado tiene SHA-256 `c90c4e493bfca28ee42f31b089e6388ff61c329e83b4fa1a371a8862496c2913`.

## PPO · Recompensas en duelos Brawl · 5 y 6 de diciembre de 2026

Los cuatro perfiles parten de `30M-30000134.pt`, la LSTM V5 de objetos (`30.000.134` decisiones de esa continuación, tras su base recurrente de `10.000.050`). Se transfirieron actor y crítico a V6, con la misma red de dos capas de 512, LSTM de 128 y ocho ramas de acción. La única entrada nueva fue el reloj de 45 s. Su columna empezó en cero y reprodujo los logits, el valor y la memoria antes de entrenar. La V5 ya veía si el rival estaba en KO. La recompensa captura ese estado en el instante del lanzamiento. Todas las ramas empezaron con Adam nuevo. [Protocolo](docs/propuesta_entrenamiento_ppo.md#perfiles-orden-de-prueba-y-criterios-de-entrega)

La corrida usó la revisión `affddde` más los cambios del piloto, macOS ARM64, dos arenas por mapa y un hilo de PyTorch. Plataforma usó las semillas 41, 51 y 61. Cenote usó 42, 52 y 62. Los rivales de entrenamiento congelados fueron NN V4 +10 M y NN 16,86 M. Se alternaron ambos lados y rivales. El número de rondas quedó casi 50/50 por rival, mientras que el reparto de decisiones fue 57/43 por la distinta duración de las rondas. Los mapas quedaron aproximadamente 50/50 en decisiones.

| Perfil | Tiempo agotado | Potencial por lanzar | Bono por expulsión | Decisiones nuevas, s41 + s51 + s61 |
| --- | ---: | :---: | :---: | ---: |
| Control | 0 | — | — | 6.250.369 |
| Penalización por tiempo | −0,75 | — | — | 6.250.342 |
| Lanzamiento | −0,75 | Sí | — | 6.250.388 |
| Recompensa completa | −0,75 | Sí | Sí | 6.250.288 |

Los 25 M son el presupuesto total de doce ramas. Cada perfil reúne tres políticas independientes, entrenada cada una con unos 2,083 M. Primero se compararon Control y Penalización a 2 M por semilla. Después de la validación se ejecutaron las variantes con lanzamiento y se repartió el millón adicional entre las doce ramas. Se registraron **25.001.387 decisiones nuevas** al cerrar los cortes, **11 h 35 min** de proceso de entrenamiento y **16 h 43 min** hasta terminar la prueba.

### Validación y elección de checkpoints

En la validación inicial de 2.800 rondas, Penalización frente a Control dio **+1,08 pp** de victorias (IC 95 % de −2,33 a +4,50). En las 10.000 rondas de validación final, en el corte ampliado Lanzamiento frente a Penalización dio **+4,58 pp** (de +0,33 a +8,83) y Completa frente a Lanzamiento dio **−4,58 pp** (de −8,17 a −0,92). La selección fijó el mismo corte para los cuatro perfiles de cada semilla, con aproximadamente 2,083 M para 41 y 61, y 2 M para 51. La base congelada ganó **151/400 (37,75 %)** en validación. Lanzamiento igualó ese promedio con los cortes elegidos (**453/1.200**). La prueba reservada comparó las doce políticas entrenadas.

### Prueba reservada · datos para la presentación

Se jugaron 9.600 rondas en Plataforma y Cenote contra CPU difícil y Genético duelo, con las semillas de evaluación 326001–326100 y ambos lados. Cada celda por semilla tiene 800 rondas, 200 por cruce. Los totales cuentan como victorias únicamente los triunfos reglamentarios.

| Perfil | Semilla 41 | Semilla 51 | Semilla 61 | Total | Por tiempo | Caídas propias | Caídas propias sin crédito al rival | Expulsiones por lanzamiento |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Control | 259/800 | 275/800 | 281/800 | 815/2.400 (34,0 %) | 103 | 1.482 | 105 | 2/567 (0,35 %) |
| Penalización por tiempo | 277/800 | 281/800 | 256/800 | 814/2.400 (33,9 %) | 86 | 1.500 | 116 | 8/594 (1,35 %) |
| Lanzamiento | 279/800 | 269/800 | 261/800 | 809/2.400 (33,7 %) | 99 | 1.492 | 123 | 8/573 (1,40 %) |
| Recompensa completa | 260/800 | 274/800 | 280/800 | 814/2.400 (33,9 %) | 80 | 1.506 | 135 | 10/661 (1,51 %) |

| Cruce (600 rondas por perfil) | Control | Penalización | Lanzamiento | Completa |
| --- | ---: | ---: | ---: | ---: |
| Plataforma · CPU difícil | 95 | 104 | 99 | 112 |
| Plataforma · Genético duelo | 170 | 148 | 160 | 146 |
| Cenote · CPU difícil | 234 | 225 | 219 | 212 |
| Cenote · Genético duelo | 316 | 337 | 331 | 344 |

| Cambio entre perfiles | Diferencia de victorias | IC del 95 % |
| --- | ---: | ---: |
| Penalización frente a Control | −0,04 pp | −2,46 a +2,46 pp |
| Lanzamiento frente a Penalización | −0,21 pp | −2,79 a +2,25 pp |
| Completa frente a Lanzamiento | +0,21 pp | −2,29 a +2,79 pp |

**Conclusión.** Las diferencias de victoria en la prueba quedaron por debajo del margen de +5 pp. Completa lanzó más, agotó menos rondas y convirtió 10 lanzamientos en expulsiones frente a 2 de Control y 8 de Lanzamiento. Cuatro de sus conversiones fueron contra alguien en KO. Las conversiones fueron escasas. Completa registró 1.506 caídas propias frente a 1.482 de Control y 135 frente a 105 sin crédito al rival. En el recálculo exploratorio emparejado, esa última diferencia fue de +1,25 pp (IC del 95 % de +0,04 a +2,50). La categoría aplica la ventana de contacto del marcador. La causa física de cada caída requeriría revisar el estado, las acciones y los contactos previos. Plataforma contra CPU difícil fue el cruce más débil para los cuatro perfiles.

**Pesos iniciales, PPO y GAE.** El arranque común permitió medir recompensas sobre una política que ya sabía pelear y nos dio un control emparejado. El piloto deja abierta la comparación con V6 de pesos aleatorios a igual presupuesto. Todas las ramas usaron PPO y GAE con `γ = 0,995` y `λ = 0,95`. TensorBoard confirma actualizaciones del actor y el crítico. El efecto de actualizar pesos se puede medir con la base congelada y una continuación ante las mismas semillas reservadas. Para medir GAE, variar solo `λ` con PPO fijo y comparar ventajas, victorias y recuperación de borde. Para estudiar el recorte de PPO, mantener GAE fijo y variar el recorte en otro experimento. [PPO](https://arxiv.org/abs/1707.06347) · [GAE](https://arxiv.org/abs/1506.02438)

**Siguiente entrenamiento recomendado.** Priorizar recuperación de borde y regreso a suelo firme en Plataforma contra CPU difícil. Empezar con duelos emparejados que incluyan caídas bajo presión y caídas sin crédito. Comparar la base congelada y un piloto de recuperación con control a igual presupuesto, conservando victorias como criterio principal. Para decidir origen de pesos, hacer una prueba separada V6 desde +30 M frente a V6 aleatoria con la misma recompensa, semillas y presupuesto.

**Publicación jugable.** `model6:RecompensaCompleta` usa la semilla 41, elegida dentro de Completa por el mayor resultado de validación (145/400). El corte nominal es 2.083.334, con 2.083.386 decisiones guardadas. El reloj de la red llega a cero a los 45 s durante el juego interactivo, que conserva su reglamento normal. El ONNX tiene SHA-256 `4a989d612b774455372a5e412de95c3f27881a6c42f0cb2cdb74579608640e02`. [ONNX jugable](Assets/GangFight/Resources/Policies/V6/RecompensaCompleta.onnx)

Los pesos PyTorch, los 12 ONNX seleccionados, el CSV por ronda, la selección sellada y los resultados por cruce se guardaron localmente en `results/recompensas-duelo/20261205-ppo-25m/`. [Lanzador](training/benchmarks/duel_rewards_run.py) · [Evaluador](training/evaluation/duel_rewards.py)

## PPO · Continuación de Recompensa completa con cargo por caída · 6 y 7 de diciembre de 2026

Corrida continua de una rama, semilla 41, sobre el juego `9264f5f` con los cambios de este experimento. Se reanudaron actor, crítico, Adam y contador del paso **2.083.386**. La meta absoluta fue **32.083.386**, con horizonte PPO de **32.099.770**. Cerró en **32.083.461**, con **30.000.075 decisiones nuevas** y **12 h 56 min** de proceso en macOS ARM64. Los hitos de +2 M y +5 M se guardaron sin detener la corrida. [Protocolo](docs/prompt_entrenamiento_completa_caidas.md) · [Lanzador](training/benchmarks/continue_falls_run.py)

Se mantuvieron la LSTM V6 de 566 entradas, PPO con GAE (`γ = 0,995`, `λ = 0,95`), y el reloj de 45 s. Plataforma usó la semilla 41 y Cenote la 42, con dos arenas por mapa y la semilla 62041 para colocación. Los rivales congelados fueron NN V4 +10 M y NN 16,86 M. El cargo de **−0,25** se aplicó a **2.411 de 51.869 rondas** de entrenamiento. Solo lo recibió el aprendiz consciente al perder por una caída individual sin crédito al rival, agarre activo ni presión detectada en los últimos 200 ticks. Un impacto fuerte de un objeto libre sin dueño atribuible se registró como presión ambigua. La evaluación registró el cargo hipotético con el cobro desactivado.

### Validación de los hitos

Las 2.400 rondas de validación usaron las semillas 335001–335050, ambos lados y 100 rondas por cruce y modelo. Se eligió **+2 M** por tener más victorias en validación. El modelo que se añade al juego en esta entrega es el guardado al cierre de **+30 M**, para comparación desde el selector.

| Hito | Victorias / 400 | Caídas propias | Caídas elegibles | Derrotas en ≤10 s | Tiempo agotado | Expulsiones por lanzamiento |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Original | 135 | 246 | 10 | 143 | 19 | 4/96 |
| +2 M | 145 | 240 | 6 | 134 | 15 | 2/118 |
| +5 M | 141 | 242 | 12 | 133 | 17 | 1/73 |
| +10 M | 141 | 242 | 11 | 141 | 17 | 1/127 |
| +20 M | 141 | 227 | 5 | 119 | 32 | 0/116 |
| +30 M | 133 | 231 | 7 | 109 | 36 | 1/206 |

El hito de **+30 M** obtuvo **−0,50 pp de victorias** frente al original (IC pareado del 95 % de **−6,75 a +5,75 pp**). En Plataforma contra CPU difícil ambos ganaron **17/100**. El hito de cierre cayó menos y agotó más rondas. Los lanzamientos más frecuentes coincidieron con menos expulsiones confirmadas.

### Prueba reservada y confirmación de +2 M

Con las semillas 337001–337100, +2 M ganó **278/800** frente a **263/800** del original (+1,88 pp). La confirmación con las semillas 336001–336100 dio **265/800** frente a **286/800** (−2,63 pp). El consolidado dio **543/1.600 frente a 549/1.600**, una diferencia de **−0,38 pp** (IC del 95 % de −3,56 a +2,56). Las caídas propias pasaron de **1.017 a 990**. Las elegibles pasaron de **64 a 51**, una reducción puntual del **20,3 %** frente al objetivo del 25 %. Su diferencia absoluta fue de **−0,81 pp** (IC del 95 % de −2,06 a +0,44). En Plataforma contra CPU difícil, el cruce prioritario, el candidato ganó **74/400** frente a **84/400** del original.

### Recuperación de borde y publicación

En el banco reservado de Plataforma se usaron las semillas 338001–338025, ambos lados y dos condiciones. Los tres checkpoints completaron **0 recuperaciones de 100** dentro de cinco segundos. Las caídas fueron **9** en el original, **2** a +2 M y **11** a +30 M. El controlador de referencia había recuperado los 20 casos de desarrollo de cada condición.

La evaluación favorece conservar **Recompensa completa** como referencia. El selector también ofrece **Recompensa completa +30 M** con el rol `model6:RecompensaCompleta30M`. Este ONNX corresponde al checkpoint `30M-32083461.pt` y su SHA-256 es `b6e243a9203af030b18b3717fa4992f2e16d9e7ab715d429f959a0e490dd2d61`. El juego interactivo conserva su reglamento habitual. El cargo por caída se activa explícitamente en entrenamiento. El manifiesto, los pesos PyTorch, los ONNX de los hitos y las rondas se guardaron localmente en `results/recompensas-duelo/completa-caidas-30m-20261206/`. [ONNX de +30 M](Assets/GangFight/Resources/Policies/V6/RecompensaCompleta30M.onnx) · [Evaluador](training/evaluation/continue_falls.py)

## PPO · Recompensa completa contra Jaguar · 8 y 9 de diciembre de 2026

El experimento buscó medir si concentrar el entrenamiento en duelos contra **Jaguar fase 10** mejoraba el porcentaje de victorias frente a Jaguar y si la mejora se trasladaba a CPU difícil y Genético duelo. Una sola V6, semilla **41**, partió del paso **85.940.148**. Ese checkpoint venía de la continuación anterior desde **32.083.461**, que sumó **53.856.687** decisiones antes de su cierre. Se conservaron actor, crítico y momentos de Adam, las **566 observaciones**, dos capas de 512, la LSTM de 128 y la recompensa completa con cargo selectivo por caída.

La corrida usó el juego de `5947c8e` con la distribución de mapas de entrenamiento, Unity **6000.3.18f1** y un Mac Apple Silicon. Todos los duelos de aprendizaje fueron contra el ONNX congelado de Jaguar fase 10, SHA-256 `c90c4e493bfca28ee42f31b089e6388ff61c329e83b4fa1a371a8862496c2913`. Se jugaron duelos Brawl de **45 s** en Plataforma, Cenote, Azotea, Barranca, Coliseo, ITAM, Templo, Trajineras y Volcán, desde ambos lados. La primera actualización usó **3e−5** de tasa de aprendizaje, **0,0015** de entropía y **0,15** de recorte, con descenso lineal por reloj. Hubo guardados reanudables cada 250.000 decisiones y exportaciones cada millón.

El mayor ritmo medido fue de **1.384 decisiones/s** con **40 arenas en cinco procesos y dos hilos de PyTorch en CPU**, frente a **863/s** con ocho arenas. El tramo estable promedió **1.249/s** y la trayectoria completa guardó **44.533.778 decisiones nuevas** en **10 h de reloj**, hasta el paso absoluto **130.473.926**. La calibración empleó duelos contra el mismo Jaguar y sus decisiones válidas se conservaron. El ensayo MPS falló antes de actualizar los pesos.

### Validación y prueba reservada

La tasa es **victorias / todas las rondas**, incluidos empates y finales por tiempo. La validación usó **355001–355016**, los cuatro cruces del banco histórico y ambos lados. Los hitos **+0, +2, +5, +10, +20 M y el último** ganaron respectivamente **46, 33, 36, 40, 34 y 39 de 128 duelos**. El origen quedó seleccionado en validación. La prueba histórica usó **357001–357100** y la de Jaguar **359001–359100**. En ambos bancos se emparejaron semillas, lados y colocaciones entre modelos. La evaluación completó **6.768 duelos** en **1 h 31 min 45 s**, incluida la compilación.

| Banco y cruce | Origen de 85,94 M | Último checkpoint | Recompensa completa jugable |
| --- | ---: | ---: | ---: |
| Plataforma · CPU difícil | 34/200 | 36/200 | 31/200 |
| Plataforma · Genético duelo | 61/200 | 45/200 | 60/200 |
| Cenote · CPU difícil | 78/200 | 75/200 | 78/200 |
| Cenote · Genético duelo | 118/200 | 104/200 | 96/200 |
| **Banco histórico · total** | **291/800 (36,38 %)** | **260/800 (32,50 %)** | **265/800 (33,13 %)** |
| **Jaguar · nueve mapas** | **101/1.800 (5,61 %)** | **56/1.800 (3,11 %)** | — |

El último checkpoint quedó **−3,88 pp** respecto al origen en el banco histórico (IC del 95 % de **−8,13 a +0,38 pp**) y **−0,63 pp** respecto al jugable (IC de **−4,75 a +3,25 pp**). Las mayores pérdidas puntuales frente al origen fueron contra Genético duelo en Plataforma (**−8 pp**) y Cenote (**−7 pp**). Contra Jaguar la diferencia fue de **−2,50 pp** (IC de **−3,78 a −1,17 pp**). Trajineras pasó de **50 a 19 victorias de 200** y Cenote de **23 a 11**.

Frente a Jaguar bajaron las **caídas elegibles para el cargo** de **162 a 43**, con **100 de las 119 caídas menos** concentradas en Barranca. Las **caídas propias totales** subieron de **1.691 a 1.742**, y las atribuidas al rival pasaron de **1.438 a 1.603**. En el banco histórico la mediana de duración pasó de **9,90 a 13,35 s** y los finales por tiempo de **78 a 96**. La trayectoria contra Jaguar alcanzó **+10 M en 2,36 h**, frente a **3,66 h** en la anterior. El cambio de victorias a igual cantidad de decisiones fue desigual entre hitos, con distintas semillas y condiciones de entrenamiento.

### Incorporación al juego

**NN recompensa completa 120 M+** queda disponible como otro rival del selector con el rol `model6:RecompensaCompleta120MPlus`. El nombre identifica el ONNX del paso exacto **130.473.926**, con SHA-256 `b625229abaa7311085c1e12357bdd9ef8bbdc82ceeb1b810b287c677d9749fcf`. Los resultados favorecen conservar **Recompensa completa** para la presentación según el criterio de **+5 pp**. Los pesos entrenables, las configuraciones y las rondas se guardaron en `results/recompensas-duelo/v6-jaguar-10h-20261208/` en la máquina de entrenamiento. [ONNX incluido](Assets/GangFight/Resources/Policies/V6/RecompensaCompleta120MPlus.onnx) · [Evidencia de la evaluación](docs/evidencia/nn-recompensa-completa-120m.json)

## Rivales del selector de CPU

El selector de partidas ofrece **14 opciones**. Primero, después de los tres niveles de CPU, está **Jaguar**. A ellos se suman Genético duelo, Genético grupo, la NN densa de 18,86 M, la LSTM de 10 M, los dos modelos del experimento de objetos, las tres versiones de Recompensa completa y AlphaTemp. AlphaTemp se juega en duelos 1 contra 1 en Plataforma.

| Rival | Modelo incluido en la compilación |
| --- | --- |
| Jaguar | Red de 444 millones de decisiones con combos y golpes voladores, entrenada con los luchadores de masa. [ONNX jugable](Assets/GangFight/Resources/Policies/Jaguar/Jaguar.onnx) |
| NN 18,86 M | Política densa de **18.860.266 decisiones**. [ONNX jugable](Assets/GangFight/Resources/Policies/V4/NN18860266.onnx) |
| LSTM 10 M | Política recurrente de **10.000.050 decisiones** tras la transferencia de pesos. [ONNX jugable](Assets/GangFight/Resources/Policies/V4/LSTM10000050.onnx) |
| NN V4 +10 M | Control de **10.000.153 decisiones nuevas** con 526 entradas. [ONNX jugable](Assets/GangFight/Resources/Policies/V4/NN_V4_10M.onnx) |
| NN V5 +10 M | Candidata de **10.000.242 decisiones nuevas** con 565 entradas. [ONNX jugable](Assets/GangFight/Resources/Policies/V5/NN_V5_10M.onnx) |
| Recompensa completa | Política V6 del piloto, semilla 41. [ONNX jugable](Assets/GangFight/Resources/Policies/V6/RecompensaCompleta.onnx) |
| Recompensa completa +30 M | Continuación V6 de la semilla 41 con **30.000.075 decisiones nuevas**. [ONNX jugable](Assets/GangFight/Resources/Policies/V6/RecompensaCompleta30M.onnx) |
| NN recompensa completa 120 M+ | Continuación V6 contra Jaguar fase 10, semilla 41 y **130.473.926 decisiones acumuladas**. [ONNX jugable](Assets/GangFight/Resources/Policies/V6/RecompensaCompleta120MPlus.onnx) |
| AlphaTemp | Respuesta densa 348×64 y proxy 347×64. Checkpoint 32 seleccionado con validation. [Respuesta](Assets/GangFight/Resources/Policies/AlphaTemp/Response.txt) · [Proxy](Assets/GangFight/Resources/Policies/AlphaTemp/Proxy.txt) |

## Alpha histórico · Ajuste de seguridad en la orilla · 8 de diciembre de 2026

Esta versión fue reemplazada por AlphaTemp en el selector. Sus pesos originales se conservan en [el archivo histórico](training/minizero/alphatemp-v1/alpha-edge-20261208-original.txt); las rutas de Resources que siguen describen aquella publicación.

Se publica `Assets/GangFight/Resources/Policies/MiniZero/V3EdgeSafe.txt` como única opción **Alpha** de nuestra familia en el selector. Los CPU, genéticos, Jaguar y modelos de los compañeros se conservan. El padre fue `V3Selected.txt`, SHA-256 `07b1b8b6598d327aca12900b25d2d524ddca514fb57aa7e4a5f3f7487d7e9975`. Se mantuvo la red de **24 entradas, 16 unidades ocultas y 16 acciones**. El entrenamiento se ejecutó con Unity **6000.3.18f1**, Apple M3, sobre `31dec94` más ajustes locales de búsqueda física y carga; la integración del modelo en este PR parte de `60b7e90`.

**Presupuesto y método.** Se recopilaron **24 trayectorias de cuatro segundos**, **48 objetivos de búsqueda** a partir de **576 ramas físicas** y **160 ejemplos de retención** de la política padre. Hubo cuatro estados con caída propia y alternativa sin caída, cuatro ramas de caída sin crédito y cero fallos de reconstrucción. Se probaron tres tasas (`0.0003`, `0.001`, `0.003`), cada una con **16 épocas**, validando épocas 8 y 16. No es un presupuesto de decisiones PPO. La ejecución completa, incluyendo controles y validación y excluyendo arranque/importación, duró **120,3 s**. Se usa búsqueda simultánea de horizonte finito en PhysX y destilación con retención; no MCTS completo ni reentrenamiento de Albatross.

**Selección.** Train usó semillas **8900000–8900023**. Validation usó **9000000–9000071**, cruzadas con ambos asientos: **144 casos por variante**, mezclando partidas normales, KO iniciales y riesgo de borde en Plataforma, física completa y ventilador cero. Los rivales de evaluación fueron `passive`, `chase`, `edge` y v3 congelada; los riesgos aislados usaron rival pasivo. Se eligió únicamente con validation la **segunda corrida, época 16, tasa 0.001**: **0.7292 puntos por ronda** frente a **0.6701** del padre con macros históricas y **0.7153** con carga habilitada. Registró **0 caídas sin crédito**, frente a **1** en cada control. La utilidad de selección resta cuatro puntos por caída sin crédito por ronda y rechaza empeorar puntos globales, partidas normales o ese contador frente a los controles.

**Test posterior.** Con semillas **9100000–9100071** se evaluaron **432 rondas**, 144 por modelo, después de congelar el checkpoint. Alpha obtuvo **0.6667 puntos por ronda**, frente a **0.6736** del padre con macros históricas y **0.7014** con carga habilitada. No se demostró superioridad global ni se cambió de checkpoint al ver test. Alpha y el padre histórico tuvieron cero caídas sin crédito; las caídas propias totales fueron **28 frente a 26**. El crédito reciente es una aproximación del juego, no una prueba causal. Puntos: victoria 1, empate 0.5, derrota 0.

**Exportación.** SHA-256 de `V3EdgeSafe.txt`: `55fd5de6864b79b2bc8acda827faa2e3dc03f0f65335811338451f471a87094a`. El rol `minizero-edge-policy` usa la política sin búsqueda planar durante el juego y `FinishingControl` para cargar y soltar. Solo admite 1v1 en Plataforma. Esta entrega publica el modelo de borde anterior; los ensayos posteriores de seguridad ampliada no forman parte de ella. [Procedencia de la selección](training/minizero/edge-safety-selected.json) · [Documentación de Alpha](docs/Alpha.md).

## Cómo registrar el siguiente hito

- Añade la fecha, el commit del juego, el modelo base, la semilla, el hardware, las decisiones nuevas y acumuladas, el tiempo de aprendizaje y la ruta al checkpoint o exportación. Si se dispone del hash del modelo, inclúyelo junto a la ruta.
- En cada millón de decisiones PPO, congela el checkpoint para evaluar y registra rivales, mapa, física, semillas y resultados. Para una habilidad, anota la primera aparición observada y cuándo vuelve a aparecer. Incluye la frecuencia y el denominador, por ejemplo, ocho rondas de cien con la secuencia contra `edge`.
- Guarda el archivo de evidencia bajo `trainig_record/` con el nombre de la fila. Para combos, conserva la ronda completa o muestra suficiente contexto antes y después del evento. El documento conserva el nombre y el estado del archivo para que podamos encontrarlo al preparar una presentación.

### Comprobación en los PR

La comprobación `registro-entrenamientos` revisa el PR completo hacia `main`. Si añade, cambia, renombra o elimina pesos, exige líneas añadidas o actualizadas en este documento. Incluye formatos como ONNX y PyTorch, las políticas de Unity y los pesos de MiniZero guardados como texto. Al revisar el PR, comprueba que la entrada documenta el modelo afectado y su presupuesto.


## AlphaTemp · Respuesta condicionada por temperatura · 9 de diciembre de 2026

Se publica `Assets/GangFight/Resources/Policies/AlphaTemp/Response.txt` junto con `Assets/GangFight/Resources/Policies/AlphaTemp/Proxy.txt`, sustituyendo el Alpha anterior en el selector y conservando los modelos de los compañeros. Proxy denso **347→64→16+valor**, respuesta **348→64→16+valor**; la entrada adicional es temperatura/10. Se mantiene política de inferencia sin MCTS en tiempo real. El adaptador nativo usa solamente secuencias completas de comandos con una macro inequívoca y recurre a temperatura 5 si falta evidencia.

**Presupuesto:** 96 partidas y 5,293 ejemplos; 1 h 3 min 51 s de ejecución, incluidos controles y validación; cero reconstrucciones rechazadas. Proxy congelado procedente del piloto de ocho partidas; entrenamiento de respuesta con PUCT estocástico de 16 simulaciones y máximo seis niveles. No es PPO ni una reproducción completa de SBRLE. **Selección únicamente con validation:** checkpoint 32. Contra CPU pasó de 5/48 victorias, 18 empates y 25 derrotas a 11/48 victorias, 17 empates y 20 derrotas (0.2917→0.4063 puntos/ronda), sin caídas sin crédito. Contra proxy obtuvo 0.6771 frente a 0.6458 del padre; adaptar temperatura y fijarla dieron los mismos resultados. No se demostró ventaja de adaptación ni superioridad general.

Train: semillas desde 16000000; validation proxy desde 17000000 y CPU desde 17001000. El test de publicación queda separado desde 18001000 y evalúa el modelo ya elegido, sin usarlo para selección. [Método, límites y resultados](docs/AlphaTemp.md) · [Protocolo y hashes](training/minizero/alphatemp-v1/selection.json).

**Test final posterior a la selección:** semillas 18001000–18001005, ambos asientos, cuatro rivales, 48 casos por modelo. AlphaTemp obtuvo **9 victorias, 21 empates y 18 derrotas** (0.4063 puntos/ronda), frente a **9 victorias, 15 empates y 24 derrotas** (0.3438) del padre; cero caídas sin crédito en ambos. Se mantuvo el checkpoint 32. No se usa test para escoger otro modelo y no se atribuye la diferencia a la temperatura. [Datos y resumen](training/minizero/alphatemp-v1/release-test-summary.json).
