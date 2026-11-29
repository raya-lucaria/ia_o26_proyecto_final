# Selección por validación y test independiente de Albatross

Checkpoint elegido exclusivamente por validación: **0 actualizaciones**. Unity 6000.3.18f1, Apple M3; duración total 332.7 s.

## Separación de los datos

| Conjunto | Datos | Uso |
|---|---|---|
| Train | 21 estados anteriores + 28 ampliados; semillas 72001–72006 y 76001–76008 | Gradientes de política/valor y anclaje |
| Validation | Semillas 79001–79008, ambas posiciones y tres rivales; 48 condiciones por checkpoint | Elegir entre siete checkpoints |
| Test | Semillas 80001–80016, ambas posiciones y tres rivales; 96 condiciones por variante | Medir una vez el elegido y referencias congeladas |

Los ocho estados de validación 770xx y los duelos 750xx/780xx ya inspeccionados pertenecen al desarrollo anterior. No entran en los gradientes ni deciden esta selección. La validación de esta corrida consiste en duelos nuevos, porque el objetivo práctico es jugar mejor y la imitación de etiquetas no garantizó ese resultado.

El ajuste reutiliza los bancos de train, sin repetir recolección física: 8,192 actualizaciones a tasa 0.003, semilla SGD91, elección equiprobable de banco anterior/nuevo y estado uniforme dentro del banco. Cada cuarta actualización imita política y valor del padre a τ5; el resto aprende los objetivos de búsqueda τ0/τ10. Arquitectura de 705 parámetros y contador heredado24 sin cambios.

## Regla fijada antes de ejecutar

Compiten los checkpoints 0, 512, 1,024, 2,048, 4,096, 6,144 y 8,192, todos con inferencia adaptativa. Gana la mayor puntuación de validación: victoria=1, empate=0.5, derrota=0. En un empate de puntuación se escoge el de menos actualizaciones. El checkpoint0 es el padre sin ajustes y puede ganar. No se escoge por pérdida de train, por error de valor, ni por resultados de test.

| Actualizaciones | Duelos validation | Victorias | Derrotas | Empates | Puntuación media | Elegido |
|---|---:|---:|---:|---:|---:|---|
| 0 | 48 | 19 | 10 | 19 | 0.5938 | Sí |
| 512 | 48 | 14 | 18 | 16 | 0.4583 |  |
| 1024 | 48 | 19 | 14 | 15 | 0.5521 |  |
| 2048 | 48 | 14 | 15 | 19 | 0.4896 |  |
| 4096 | 48 | 17 | 13 | 18 | 0.5417 |  |
| 6144 | 48 | 17 | 15 | 16 | 0.5208 |  |
| 8192 | 48 | 13 | 18 | 17 | 0.4479 |  |

La puntuación ganadora de validación puede ser optimista: se compararon siete checkpoints en solo ocho semillas. No debe presentarse como rendimiento final.

## Sellado antes del test

El elegido se copió a `selected-response.txt`, SHA-256 `e1163dd8c17401a5da933d6887b5f8b9ba6a6740dc59b60daf64a8ed4c683882`. `selection.json` conserva la tabla de validación y el hash de su registro; `test-start.json` guarda el hash de esa selección y del modelo, con cero duelos de test realizados. El test comienza después del sellado y no puede cambiar el checkpoint elegido. Los archivos se crean sin sobrescribir selecciones existentes.

El recolector independiente recalcula el ganador usando únicamente las 336 filas de validación, comprueba el desempate, la identidad del archivo seleccionado y ambos sellos. Los datos de test no se pasan a la función de selección.

## Test final: 16 semillas nuevas

Todos juegan las mismas 96 condiciones contra proxy τ0, proxy τ10 y v3 congelado, con límite20 s y ambas posiciones. No hay búsqueda, aprendizaje, oracle ni nueva selección durante el test.

| Modelo | Duelos test | Victorias | Derrotas | Empates | Puntuación media |
|---|---:|---:|---:|---:|---:|
| selected | 96 | 34 | 31 | 31 | 0.5156 |
| parent | 96 | 34 | 31 | 31 | 0.5156 |
| v3 | 96 | 41 | 20 | 35 | 0.6094 |

El elegido y el padre tienen exactamente los mismos pesos porque ganó el checkpoint0. Sus dos filas son una repetición de control del mismo modelo, no dos modelos distintos ni192 observaciones independientes. Cualquier diferencia entre ambas repeticiones debe interpretarse como variación de la ejecución física.

| Modelo | Rival | V / D / E |
|---|---|---|
| parent | frozen-v3 | 4 / 6 / 22 |
| parent | proxy-tau0 | 17 / 12 / 3 |
| parent | proxy-tau10 | 13 / 13 / 6 |
| selected | frozen-v3 | 4 / 6 / 22 |
| selected | proxy-tau0 | 17 / 12 / 3 |
| selected | proxy-tau10 | 13 / 13 / 6 |
| v3 | frozen-v3 | 7 / 3 / 22 |
| v3 | proxy-tau0 | 22 / 6 / 4 |
| v3 | proxy-tau10 | 12 / 11 / 9 |

| Comparación test | Mejor / peor / igual | Diferencia media | Intervalo exploratorio95% |
|---|---|---:|---|
| selected vs parent | 0 / 0 / 96 | +0.0000 | [+0.0000, +0.0000] |
| selected vs v3 | 6 / 18 / 72 | -0.0938 | [-0.1615, -0.0260] |

Los intervalos remuestrean las 16 semillas de entorno como grupos, conservando dentro de cada grupo posiciones y rivales (10,000 remuestreos, Random95). Son exploratorios: hay pocos grupos, tres tipos de rival y una única semilla de ajuste. No incluyen variación entre entrenamientos.

## Decisión guardada y límites

La decisión permanece en el checkpoint 0, cualquiera que sea el resultado de test. No se reelige al padre o a v3 usando el test. La selección experimental no sustituye automáticamente el rival jugable ni sobrescribe pesos anteriores.

Reproducción del checkpoint8192 de la ampliación: coincidencia exacta de hash=True; diferencia máxima de pesos=0. Se conservan todos los checkpoints y las entradas para revisar la reproducción.

La validez del reparto no garantiza mejor fuerza. El crítico y las etiquetas de búsqueda siguen siendo aproximados, y solo se explora una receta de entrenamiento. Tras publicar e inspeccionar este test, cualquier mejora guiada por sus resultados necesitará otras semillas para una evaluación final independiente. Esta corrida conserva la elección por validación y no utiliza su test para orientar una segunda elección.
