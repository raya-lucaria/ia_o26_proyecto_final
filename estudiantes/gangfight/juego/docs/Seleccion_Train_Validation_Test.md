# Selección de checkpoints: train, validation y test

La elección del modelo se hace con **validation**. Los gradientes usan **train** y el rendimiento final se informa con **test**, después de congelar la elección. No se cambia el elegido porque otro modelo tenga mejor resultado en test.

## Reparto fijado

| Conjunto | Contenido | Uso permitido |
|---|---|---|
| Train | 49 estados: 21 anteriores y 28 nuevos; semillas 72001–72006 y 76001–76008 | Actualizar pesos |
| Validation | Semillas 79001–79008, dos posiciones y tres rivales; 48 duelos por checkpoint | Seleccionar un checkpoint |
| Test | Semillas 80001–80016, dos posiciones y tres rivales; 96 duelos por modelo | Medir una vez el elegido y las referencias |

Los rivales son proxy τ0, proxy τ10 y MiniZero v3 congelado. Los duelos tienen límite de 20 segundos. Las dos posiciones y los distintos rivales de una misma semilla no cuentan como observaciones independientes: el remuestreo de incertidumbre agrupa por semilla.

Los ocho estados físicos de validación 770xx del ensayo anterior ya fueron inspeccionados y siguen siendo diagnóstico de desarrollo. No son los duelos de validación que seleccionan el modelo aquí. Las evaluaciones 750xx/780xx anteriores tampoco se reutilizan como test final de esta corrida.

## Cómo se entrena y se escoge

1. Se vuelve a iniciar la respuesta desde los pesos padre de `albatross-continuation-v2`.
2. Se entrenan 8,192 actualizaciones con los bancos de train: probabilidad 0.5 de elegir cada banco y estado uniforme dentro del banco, tasa 0.003 y semilla SGD91. Cada cuarta actualización imita política y valor del padre a τ5; las restantes aprenden objetivos de búsqueda τ0/τ10. No se cargan datos de validation o test en el optimizador.
3. Se guardan checkpoints en 0, 512, 1,024, 2,048, 4,096, 6,144 y 8,192 actualizaciones. Compiten con la misma inferencia adaptativa y las mismas 48 condiciones de validation.
4. Se escoge la mayor puntuación media de validation: victoria=1, empate=0.5 y derrota=0. El código suma puntos enteros equivalentes 2/1/0 para evitar ambigüedad numérica. En empate se elige el checkpoint con menos actualizaciones. El checkpoint0 puede ganar si conservar el padre es mejor.
5. Se guardan `selected-response.txt` y `selection.json`. La selección contiene todos los resultados de validation y sus hashes.
6. Antes del primer duelo de test, `test-start.json` registra los hashes del elegido, la selección y el registro de validation, con cero duelos de test realizados.
7. Se mide test solo con el elegido, el padre y v3. No se prueban todos los checkpoints en test ni se vuelve a seleccionar después.

Los checkpoints conservan 705 parámetros y el contador heredado de 24 episodios. Las actualizaciones offline se cuentan aparte. Se preservan los pesos anteriores y la selección no reemplaza automáticamente el rival jugable.

## Por qué esta selección usa duelos

El objetivo práctico es jugar mejor. En las corridas anteriores, reducir la KL frente a las etiquetas de búsqueda no garantizó más victorias y el error del valor empeoró. Por eso la regla de esta corrida usa puntuación de combate en validation, fijada antes de ejecutarse. No se cambia entre KL, victorias o error del valor después de ver qué favorece a un checkpoint.

Comparar siete checkpoints puede sobreajustar la elección a las ocho semillas de validation. Su mejor puntuación es optimista y no se presenta como rendimiento final. El test separado mide esa elección, aunque el resultado sea peor de lo esperado. Hay una sola semilla de ajuste, tres rivales congelados y 16 semillas de test; esto sigue siendo un benchmark pequeño y no una prueba de fuerza general.

Después de inspeccionar y publicar el test, si usamos sus resultados para decidir otra mejora, necesitaremos nuevas semillas para el siguiente test final independiente. Las corridas anteriores permanecen como evidencia de desarrollo.

## Reproducción y revisión para el commit

```sh
python3 training/minizero/prepare_selection.py
```

En Unity, con Play detenido: **GangFight → Entrenamiento → Escoger Albatross con validation y medir test**. El menú conserva una corrida existente y no la sobrescribe.

```sh
python3 training/minizero/collect_selection.py --source results/albatross-validation-selection-v1 --output training/minizero/albatross-validation-selection-v1
python3 -m unittest discover -s tests -p 'test_*.py'
```

El recolector recalcula la elección a partir únicamente de las 336 filas de validation; verifica reglas de desempate, reparto por semillas, modelos congelados, las 288 filas de test y los sellos que conectan el elegido con el comienzo del test. Se guardan todos los checkpoints, los dos bancos de train, el protocolo, los calendarios, los registros y el informe.

[Resultados de la selección y del test](../training/minizero/albatross-validation-selection-v1/RESULTADOS.md).

## Elección registrada en esta corrida

La validación eligió el **checkpoint0**, que conserva el modelo padre: 19 victorias, diez derrotas y 19 empates en 48 condiciones, puntuación media 0.59375. El mejor checkpoint con ajustes fue el de 1,024 actualizaciones, con 19 victorias, 14 derrotas y 15 empates, puntuación 0.55208. No hubo empate en la puntuación ganadora.

Esto constituye una elección válida: entrenar no obliga a sustituir una referencia que obtiene mejor validación. El archivo elegido conserva exactamente el hash del padre. La decisión queda fijada antes del test, y no se cambia por sus resultados. Si el elegido y el padre aparecen por separado en la tabla de test, son repeticiones de control del mismo modelo, no candidatos diferentes ni observaciones adicionales independientes.

## Test final registrado

El elegido obtuvo **34 victorias / 31 derrotas / 31 empates** en 96 condiciones nuevas, puntuación media 0.515625. La repetición del padre produjo los mismos 96 resultados, coherente con que sus pesos coinciden. MiniZero v3 obtuvo 41 / 20 / 35, puntuación 0.609375; se informa como referencia y no se usa para cambiar la selección.

La diferencia emparejada del elegido frente a v3 fue −0.09375, con intervalo bootstrap exploratorio por las 16 semillas [−0.16146, −0.02604]. Este resultado no modifica el checkpoint elegido con validation ni demuestra fuerza general. La puntuación de validation de 0.59375 no debe confundirse con el rendimiento de test de 0.515625.

La corrida completó 336 duelos de validation y 288 de test en 332.7 segundos. El checkpoint8192 reprodujo exactamente los pesos del ensayo ampliado. Se preservan todos los checkpoints, la selección y los sellos anteriores al test en el informe enlazado.
