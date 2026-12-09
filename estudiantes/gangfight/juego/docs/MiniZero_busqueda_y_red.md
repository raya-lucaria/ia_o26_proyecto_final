# MiniZero: cómo colaboran la red y la búsqueda

MiniZero sí utiliza una red neuronal. La red actual es un MLP pequeño: 24 entradas, 16 unidades ocultas tanh y dos cabezas, una política con 16 acciones y un valor escalar tanh. Son 689 parámetros entrenables. Los pesos v1, v2 y v3 se conservan por separado.

La política propone qué acciones merecen atención. El valor estima qué tan favorable es una situación; no es una garantía de victoria ni una probabilidad calibrada. La búsqueda usa estas propuestas para comparar consecuencias antes de actuar. Después, el resultado real del duelo enseña al valor y las recomendaciones de la búsqueda enseñan a la política. Así recuperamos el ciclo de aprendizaje de AlphaZero adaptado al combate, conservando las diferencias del método.

## Qué implementa este piloto

1. La red v3 queda congelada como referencia. Una copia independiente es la única que puede aprender.
2. Para cada jugador se conserva su acción más probable y se muestrean otras tres sin reemplazo, con una pequeña mezcla exploratoria. No se observa la acción actual elegida por el contrario.
3. Se evalúan los 16 pares en física real, durante 20 pasos de 0.02 s: horizonte de 0.4 s. Cada acción macro se repite durante dos macros de 0.2 s, recalculando su comando según el estado y la fase.
4. Cada par produce un valor: resultado terminal si el duelo terminó, o diferencia antisimetizada de las dos estimaciones de la red. Una matriz de pagos de suma cero representa estas alternativas.
5. Se aplican 512 iteraciones de regret matching sobre esa matriz para obtener dos estrategias mixtas. En este combate conviene permitir distribuciones de acciones: elegir siempre lo mismo puede volverse explotable.
6. Durante autojuego ambos jugadores muestrean sus acciones de esas distribuciones. La red permanece congelada durante cada episodio.
7. Al terminar se entrena con las características, la política objetivo de la búsqueda y el resultado real desde la perspectiva de cada jugador: +1 victoria, −1 derrota o 0 empate/corte temporal. Se hace una pasada SGD con tasa 0.003 sobre los ejemplos de ese episodio, sin recompensa auxiliar actor-critic.

La búsqueda implementada es una **búsqueda conjunta corta en la raíz**, no MCTS profundo ni Gumbel AlphaZero. La selección de cuatro candidatos es una heurística y puede omitir acciones importantes. Tampoco se demuestra una garantía de equilibrio para todo el juego: regret matching se aplica a una matriz pequeña cuyos valores dependen del horizonte y del crítico aprendido. Este es un piloto para validar el ciclo de búsqueda y aprendizaje antes de ampliar profundidad y presupuesto.

## Por qué reconstruimos el historial

Copiar solo posiciones perdería velocidades, orientación, articulaciones, contactos, fases de ataque y estado de agarres. Para este prototipo de referencia se reconstruye el historial completo de solicitudes de comandos en una escena PhysX separada; después se ensayan allí las alternativas. El historial incluye solicitudes que pudieron ser rechazadas por KO, para reproducir también el estado del decodificador de controles.

Las consultas de suelo y agarres usan la escena física de cada arena, evitando consultar por accidente la partida real. Los empates de distancia entre objetivos de agarre se resuelven mediante orden estable de luchador y extremidad, en vez de identificadores de instancia dependientes de las asignaciones de memoria. Este cambio afecta solo esos empates; las mediciones anteriores son referencias de una revisión previa del simulador y no se recalculan silenciosamente.

Antes de aceptar un par se comparan los 12 cuerpos: error máximo de posición 0.02 m, velocidad lineal 0.10 m/s, orientación 2 grados y velocidad angular 0.50 rad/s. Se comprueban también KO, stagger, fases de ataque, agarres, tick y finalización. No constituyen una prueba de identidad de todo el estado oculto del motor. Se permite repetir hasta tres reconstrucciones en escenas nuevas; una reconstrucción rechazada no aporta ningún valor a la matriz. Los reintentos y errores se registran.

Se comprueba además que la búsqueda no cambie posiciones, velocidades ni orientaciones de la partida real. Si falla el control de reconstrucción o el límite de selección, la decisión vuelve al argmax de la red. El piloto bloquea el entrenamiento si el benchmark registró esos fallos y rechaza cualquier episodio de autojuego que los presente.

## Medición fijada

La corrida corregida usa tres semillas nuevas (58001–58003), dos posiciones y dos rivales, perseguidor y bot de borde. Son 36 duelos: red v3 sola, búsqueda planar v3 y búsqueda física conjunta. Límite de duelo 8 s, ventilador 0. La búsqueda planar tiene profundidad 2 y 16 simulaciones; la búsqueda física evalúa 16 pares. **No equivalen en tiempo de cómputo**. Se informan tiempos medios y máximos de selección, incluyendo reconstrucción física. El límite nominal de dos segundos se comprueba entre ramas completas; no es un plazo estricto para juego en tiempo real.

Si el benchmark pasa los controles, se intentan cuatro episodios de autojuego con semillas 270001–270004. Solo los episodios que pasan la validación aportan objetivos y checkpoint. Se compara red v3 sola contra la copia del último episodio válido, ambas sin búsqueda, en 24 rondas (semillas nuevas 59001–59003, ambos asientos y ambos rivales). La elección del último checkpoint válido ocurre antes de mirar esa evaluación, y no depende de victorias. Son muestras pequeñas para comprobar funcionamiento, insuficientes para declarar una mejora de fuerza.

El modelo experimental se guarda en resultados, no sustituye v3 ni añade automáticamente otro rival en la interfaz. No se cambió el tamaño de la red: el coste nuevo procede principalmente de reconstruir y simular alternativas.

## Ejecución y archivos

Desde Unity, fuera de Play: **GangFight → Entrenamiento → Medir busqueda simultanea y piloto AlphaZero**. La versión actual continúa desde el benchmark completo guardado, verifica sus 36 filas y hash y crea una corrida cooperativa nueva. Rechaza sobrescribir una corrida y comprueba al menos 200 MiB libres antes de comenzar. **Detener piloto de busqueda** conserva archivos parciales, sin reanudación automática de un episodio a medias. Los resultados del benchmark original se conservan y se copian con un manifiesto de procedencia.

Se conservan también intentos de diagnóstico: reutilizar escenas produjo divergencias; usar escenas nuevas mejoró la fidelidad, pero una corrida se interrumpió por un error de disco lleno. Esos intentos no son evaluaciones finales ni fuentes válidas de mejora demostrada. La revisión corregida usa semillas distintas.

Para preparar el archivo compacto de una corrida completada:

```sh
python3 training/minizero/collect_planning.py \
  --source results/minizero-planning-cooperative-evaluated \
  --output training/minizero/planning-cooperative-evaluated
```

El colector valida hashes y distribuciones objetivo, y conserva métricas, manifiesto, pesos y ejemplos. Los registros crudos de eventos permanecen en `results/`. El diseño prioriza comprobar la física y el aprendizaje; una versión para uso interactivo necesitaría reducir drásticamente el coste de reconstrucción y volver a medir latencia y calidad.

## Recuperación y resultado medido

La ejecución síncrona anterior completó el benchmark en 205.1 s, pero el Editor dejó de responder al comenzar el autojuego. La recuperación compiló los scripts y salió de modo seguro tras actualizar el proyecto. No fue necesario reemplazar la instalación de Unity ni borrar modelos.

Se cambió la ejecución a una alternativa física o un paso real por actualización del Editor. Entre alternativas se espera a que termine la descarga de escenas, con un límite de espera de 15 s. Los manifiestos se escriben mediante reemplazo de un archivo temporal; el menú de parada puede intervenir entre pasos. El máximo número de escenas cargadas registrado durante cada episodio fue cuatro. Esto acota la acumulación observada en el diseño anterior, sin afirmar que fuera la única causa del bloqueo.

La continuación de entrenamiento tardó 60.5 s. El máximo tramo de trabajo registrado del Editor fue de 117.0 ms. El límite de selección de 2 s se aplica ahora al trabajo activo de las ramas, excluyendo las esperas entre actualizaciones. La latencia `selection_ms` sigue incluyendo las esperas; `selection_compute_ms` informa trabajo activo. Los tiempos del benchmark síncrono conservado no son tiempos medidos con el planificador cooperativo.

| Episodio | Resultado | Validación | Ejemplos usados |
|---|---|---|---:|
| 1, semilla 270001 | Empate por tiempo | Aceptado | 80 |
| 2, semilla 270002 | Empate por tiempo | Aceptado | 80 |
| 3, semilla 270003 | Empate por tiempo | Aceptado | 80 |
| 4, semilla 270004 | Empate por tiempo | Rechazado: 8 decisiones no se reconstruyeron correctamente | 0 |

Los tres episodios válidos actualizaron pesos numéricos, no solo el contador del modelo, y produjeron **240 ejemplos** de política y valor. El cuarto se rechazó entero; sus controles de reconstrucción fallaron a partir del tick 320, en una trayectoria con agarres. No se relajaron tolerancias para aceptarlo. Se conservan sus métricas como evidencia de que la reconstrucción física todavía tiene límites. No se ha demostrado cuál es la causa exacta de esa divergencia.

El menú adicional **Evaluar ultimo checkpoint valido de busqueda** audita los episodios guardados y congela el checkpoint 03, con tres actualizaciones aceptadas. La evaluación terminó en 5.8 s. Los pesos de ambas redes permanecieron congelados:

| Rival, límite 8 s | v3 sola | Candidata tras 3 episodios válidos |
|---|---|---|
| Perseguidor, 6 rondas por red | 0 victorias, 0 derrotas, 6 empates | 0 victorias, 0 derrotas, 6 empates |
| Bot de borde, 6 rondas por red | 1 victoria, 0 derrotas, 5 empates | 1 victoria, 0 derrotas, 5 empates |

El piloto valida que la búsqueda genera objetivos, la red aprende de ellos y luego se evalúa por separado. **No demuestra una mejora de juego:** ambas redes obtuvieron el mismo resultado. Además, todos los objetivos de valor aceptados fueron 0 por los empates; todavía no hay experiencia aceptada de victorias y derrotas en este pequeño entrenamiento.

El [archivo de resultados](../training/minizero/planning-cooperative-evaluated/RESULTADOS.md) incluye métricas de las 36 rondas originales, los cuatro intentos de autojuego, 240 objetivos, tres checkpoints y 24 rondas finales, junto con sus manifiestos de procedencia. La v3 permanece intacta; la candidata se guarda separada y no se asigna automáticamente al rival interactivo. Los resultados anteriores de v3 con límite de 30 s no son comparables directamente con estos duelos de 8 s.

Antes de entrenar a mayor escala hay que resolver la divergencia de trayectorias con agarres y reunir episodios válidos que terminen en victoria o derrota. Aumentar el tiempo por duelo y el presupuesto solo tendría sentido después de comprobar esa fidelidad y el coste. Las semillas finales 59001–59003 se consideran consumidas y no deben reutilizarse para seleccionar una futura versión.

## Referencias que orientaron la adaptación

- [AlphaZero, Silver et al.](https://arxiv.org/pdf/1712.01815): política y valor entrenados con autojuego guiado por búsqueda.
- [Búsqueda para movimientos simultáneos, Lisý et al.](https://proceedings.neurips.cc/paper_files/paper/2013/file/1579779b98ce9edb98dd85606f2c119d-Paper.pdf): selección y actualización específicas para juegos simultáneos; no trasladar garantías sin comprobar sus supuestos.
- [Gumbel AlphaZero, Danihelka et al.](https://davidstarsilver.wordpress.com/wp-content/uploads/2025/04/gumbel-alphazero.pdf): referencia para investigar presupuestos pequeños. Este piloto no implementa ese algoritmo completo.
- [MuZero, Schrittwieser et al.](https://arxiv.org/html/1911.08265v2): posible extensión futura con modelo aprendido para planificar, cuando tengamos una referencia física fiable.
