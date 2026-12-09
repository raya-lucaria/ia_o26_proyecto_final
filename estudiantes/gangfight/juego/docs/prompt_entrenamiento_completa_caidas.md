# GangFight · Plan de implementación para Recompensa completa y caídas propias

**Entrega para el agente de implementación · Revisión de corrida continua · 6 de diciembre de 2026**

## Objetivo y alcance

Implementar y ejecutar **una sola continuación de Recompensa completa, semilla 41, hasta completar 30.000.000 de decisiones nuevas**. La hipótesis es que un cargo selectivo reducirá las caídas propias sin presión rival detectada. **La tasa de victorias es la métrica principal.** Lanzar desde el inicio con la meta completa. Los hitos de +2 M y +5 M son guardados de seguimiento en la misma corrida. La evaluación comparativa y la selección de política ocurren al completar +30 M.

En el piloto, Recompensa completa ganó 814/2.400 rondas frente a 815/2.400 del control y logró 10 expulsiones por lanzamiento frente a 2. La semilla 41, que es la política jugable, ganó 36/200 contra CPU difícil en Plataforma y cayó 163 veces, con 158 caídas acreditadas al rival. Una criba retrospectiva de sus 800 duelos deja unas 33 caídas candidatas al cargo propuesto, solo dos en ese cruce. Es un recuento provisional a partir de eventos. Por eso el plan mide por separado la recuperación bajo presión.

[Resultados del piloto](../entrenamientos.md#ppo--recompensas-en-duelos-brawl--5-y-6-de-diciembre-de-2026) · [Rondas reservadas del piloto](../results/recompensas-duelo/20261205-ppo-25m/prueba/rondas.csv)

## 1. Punto de partida y configuración fija

- Reanudar **Recompensa completa, semilla 41**, desde el checkpoint entrenable guardado en **2.083.386 decisiones**. Cargar actor, crítico, estado de Adam y contador. Usar el ONNX jugable de ese hito como referencia congelada en evaluación.
- Conservar LSTM V6 de **566 entradas**, incluido el reloj de 45 s, dos capas de 512 unidades, LSTM de 128 y las mismas acciones. Mantener PPO y GAE del piloto, con `gamma=0.995`, `lambda=0.95`, minilote 512, búfer 16.384, tres épocas, `time_horizon=256` y secuencias recurrentes de 32.
- Usar Plataforma y Cenote, dos arenas por mapa, Brawl, ventilador apagado, multiplicador de lanzamiento **1,08** y límite de **45 s**. Entrenar contra las redes congeladas `model:NN_V4_10M` y `model:NN16860129` con ambos lados de salida. Conservar las semillas de simulador **41 y 42** y la semilla de colocación **62041**. Registrar el reparto real de decisiones y rondas por mapa, rival y lado.
- Sellar revisión, ejecutables, checkpoint inicial, ONNX, hashes de rivales y YAML efectivo. La misma compilación nativa de evaluación debe ejecutar el modelo inicial y los hitos.

[Checkpoint de partida](../results/recompensas-duelo/20261205-ppo-25m/completa-s41/run/GangFightFighterV6/GangFightFighterV6-2083386.pt) · [ONNX congelado](../Assets/GangFight/Editor/ArchivedPolicies/V6/RecompensaCompleta.onnx) · [YAML efectivo del piloto](../results/recompensas-duelo/20261205-ppo-25m/completa-s41/run/configuration.yaml)

## 2. Implementar el cargo terminal

Aplicar **−0,25 adicional** una sola vez al aprendiz, de modo que una derrota elegible pague **−1,25**. Mantener +1 por victoria, −1 por otras derrotas, −0,75 por tiempo agotado y 0 por doble caída. Conservar el potencial de lanzamiento de Completa y sus bonos de expulsión de +0,04 para un rival activo y +0,08 para un rival noqueado.

Una caída es elegible cuando se cumplen todas estas condiciones:

1. Solo cae el aprendiz y el rival gana el duelo.
2. El crédito ordinario del marcador para la caída es `EjectionCredit(Tick) == -1`. Registrar el crédito ambiguo por separado.
3. Durante los **últimos 200 ticks simulados (4 s)** no hubo un evento efectivo de presión del rival hacia el aprendiz. Cuentan golpe aplicado, impacto válido de un objeto atribuible al rival, agarre físico y lanzamiento con impulso real. Actualizar la presión mientras el rival mantiene un agarre, incluso si lo suelta poco antes de la caída. Un evento a 200 ticks todavía cuenta y uno a 201 queda fuera.
4. Al resolver la caída, el aprendiz está consciente y libre de agarres del rival. Durante la misma ventana de 200 ticks, un objeto libre que golpee al aprendiz por encima de los umbrales físicos vigentes de impulso y velocidad relativa para objetos lanzados, sin dueño atribuible, cuenta como **presión ambigua**. Registrar el impacto y excluir el cargo adicional. Detectar el contacto físico aunque el estado del aprendiz impida que se aplique daño. El roce por debajo de los umbrales no excluye el cargo por sí mismo.

Mantener el último evento de presión por arena, separado del crédito de expulsión de dos segundos y del seguimiento de lanzamientos. Reiniciarlo al iniciar cada ronda. Clasificar inmediatamente después de `rules.Resolve` y antes de liberar agarres, sumar recompensa o llamar a `EndEpisode()`. Dar prioridad al desenlace físico si coincide con el último paso del reloj. Habilitar el cobro con una opción explícita y limitarlo al asiento aprendiz durante entrenamiento.

**Evaluación en modo de registro.** La referencia congelada y cada hito usan el mismo clasificador, con el perfil Completa y cargo aplicado igual a cero. Emitir en el evento `duel_round` la elegibilidad, motivo de exclusión, crédito del marcador, último evento de presión y su antigüedad, recompensa terminal base, cargo hipotético, cargo aplicado y resultado. Usar el directorio de ejecución, proceso, arena y ronda para identificar registros.

[Resolución de ronda](../Assets/GangFight/Runtime/Arena.cs) · [Recompensas de duelo](../Assets/GangFight/Runtime/DuelRewards.cs) · [Contactos y crédito de expulsión](../Assets/GangFight/Runtime/Fighter.cs)

## 3. Pruebas antes de entrenar

- Extender las pruebas de recompensa de duelo con una caída individual sin presión, golpes y lanzamiento recientes, impacto válido de objeto, agarre activo y recién liberado, KO al caer, crédito ambiguo, doble caída, tiempo agotado y caída en el último tick. Comprobar las fronteras de 200 y 201 ticks y un impacto efectivo en el mismo paso de la caída. Para un objeto sin dueño, comprobar por separado un impacto por encima de ambos umbrales y un roce por debajo de ellos.
- Verificar que la victoria, el potencial y los bonos de expulsión de Completa se conservan. Comprobar que el cargo se aplica una vez antes del cierre y que los registros se reinician entre rondas y arenas.
- Probar la clasificación con cobro desactivado para el ONNX inicial y para un ONNX posterior. En una repetición con el mismo modelo y semilla, verificar que registrar el cargo hipotético conserva los comandos y desenlaces.
- Revisar repeticiones de ambos mapas con casos elegibles, excluidos y ambiguos. Contrastar especialmente las caídas que el marcador deja sin crédito después de un lanzamiento rival. La clasificación representa presión detectada mediante el estado y los eventos.

[Prueba existente de recompensa de duelo](../Assets/GangFight/Runtime/DuelRewardSmoke.cs) · [Ejemplo de una caída sin crédito tras un lanzamiento rival](../results/recompensas-duelo/20261205-ppo-25m/prueba/rondas/plataforma/brawler-3/completa/41/2083334/326006-0/run-qfmx7d64/events.jsonl)

## 4. Continuación y operación

Reutilizar el supervisor y los ayudantes del lanzador del piloto. Preparar un manifiesto propio con una sola etapa y la meta de +30 M. Cargar el estado completo del checkpoint V6 de origen. Parametrizar el trabajador para guardar cada hito por decisiones adicionales sobre el origen y registrar por separado el contador absoluto. La selección de los perfiles del piloto anterior corresponde a su protocolo histórico.

| Hito | Decisiones nuevas | Paso nominal absoluto |
| --- | ---: | ---: |
| Inicio congelado | 0 | 2.083.386 |
| Guardado intermedio | 2.000.000 | 4.083.386 |
| Guardado intermedio | 5.000.000 | 7.083.386 |
| Guardado intermedio | 10.000.000 | 12.083.386 |
| Guardado intermedio | 20.000.000 | 22.083.386 |
| Cierre y guardado final | 30.000.000 | 32.083.386 |

Fijar al preparar la corrida el **objetivo del trabajador en el paso absoluto 32.083.386** (`--target 32083386` si se usa el trabajador existente) y `max_steps=32_099_770` como horizonte del entrenador con margen de un búfer. Comprobar que el manifiesto y el supervisor de esta continuación usan esa misma meta, incluidos sus límites de parada. Reanclar los calendarios lineales de tasa de aprendizaje, entropía y recorte a los valores efectivos en el checkpoint de origen. Verificar la primera actualización y registrar valores anteriores y recalculados. Registrar el paso guardado si un lote rebasa el umbral y calcular los hitos a partir del origen.

Usar el jugador macOS ARM64 sin gráficos y fuera del Editor, un simulador por mapa, dos arenas por simulador y un hilo de PyTorch. Reutilizar `caffeinate -i` y la protección automática de CPU y memoria del supervisor (≥85 % para suspender el proceso, ≤70 % para retomarlo). Esas suspensiones técnicas conservan el mismo proceso y se retoman automáticamente en condiciones normales. Guardar un checkpoint reanudable cada **250.000 decisiones** y archivar `.pt` y ONNX cada **1 M adicional**. Preservar los hitos sin finalizar el entrenamiento ni cerrar Unity.

Tras las pruebas, lanzar la corrida completa a +30 M. Confirmar la carga del paso 2.083.386, la conexión de ambos simuladores, actualizaciones PPO finitas y avance en decisiones nuevas. Informar PID, archivo de estado, checkpoint, ritmo y ETA. Mantener el cargo de −0,25 y la configuración sellada durante la corrida. PPO actualiza los pesos del actor y del crítico durante ese entrenamiento. Registrar el progreso a +2 M y +5 M sin iniciar evaluaciones ni esperar una decisión. Al completar **+30 M**, guardar el checkpoint final y cerrar los simuladores para evaluar. A la tasa del piloto, estimar **13 h 35 min a 14 h 20 min** de entrenamiento, más pausas técnicas y evaluación.

[Trabajador de recompensas](../training/benchmarks/duel_rewards_worker.py) · [Lanzador del piloto](../training/benchmarks/duel_rewards_run.py) · [Supervisor](../training/benchmarks/object_input_run.py) · [Estado y tiempos del piloto](../results/recompensas-duelo/20261205-ppo-25m/estado.json)

## 5. Evaluación al completar +30 M

Una vez completado el presupuesto, comparar el modelo inicial congelado y los hitos archivados en Plataforma y Cenote, contra **CPU difícil** (`brawler:3`) y **Genético duelo** (`genetic:Duelo`). Emparejar semilla, lado, colocación, versión de física y rival. Mantener el mismo peso para cada cruce. Usar la tasa de victorias para elegir el checkpoint candidato en validación y registrar el resultado de +30 M aunque se elija un hito anterior.

| Conjunto | Semillas nuevas | Uso |
| --- | --- | --- |
| Validación posterior a la corrida | 335001–335050, dos lados | Comparar 0, +2 M, +5 M, +10 M, +20 M y +30 M. 100 rondas por cruce y modelo. |
| Prueba final reservada | 337001–337100, dos lados | Comparar el checkpoint elegido en validación con el modelo inicial congelado. 200 rondas por cruce y modelo. |
| Confirmación adicional si hace falta | 336001–336100, dos lados | Ampliar la evaluación si persiste una duda relevante con el candidato ya elegido. |

Congelar semillas y colocaciones en el manifiesto. Usar las mismas colocaciones entre modelos y conservar las colocaciones habituales de Cenote. El banco de recuperación se mide aparte de los duelos ordinarios. Calcular intervalos pareados del 95 % por bloque de semilla, manteniendo juntos lados y cruces.

- **Victorias.** Contar victorias sobre todas las rondas, globalmente y por cruce. Buscar que la tasa observada se sostenga o suba y que el límite inferior del intervalo de la diferencia global sea superior a **−5 puntos porcentuales**. En **Plataforma contra CPU difícil**, una regresión clara bloquea la promoción del candidato, aunque el promedio global cumpla. Considerar clara la regresión si el intervalo pareado del 95 % de la diferencia de victorias queda enteramente por debajo de cero. Si la caída puntual en ese cruce es de **5 puntos porcentuales o más** y el intervalo incluye cero, ampliar primero ese cruce con semillas nuevas. Informar también Cenote contra CPU difícil por separado.
- **Caídas.** Usar la estimación puntual de la reducción relativa `1 − (elegibles_candidato / rondas_candidato) / (elegibles_base / rondas_base)`. Cada denominador incluye **todas las rondas** correspondientes. Buscar **al menos 25 %** de reducción puntual y una reducción de las caídas totales. Informar numeradores, denominadores, diferencia absoluta e intervalo pareado. Ampliar con semillas nuevas si hay pocos casos o el intervalo todavía admite que la incidencia se haya mantenido o subido. Si la referencia registra cero casos elegibles, marcar la reducción relativa como indeterminada. El 25 % se aplica a la estimación puntual.
- **Conducta y cierre.** Reportar caídas bajo presión, dobles caídas, finales por tiempo y derrotas individuales en **10 s o menos**. Medir lanzamientos activos y en KO, expulsiones acreditadas por 100 rondas y conversiones por lanzamiento. Señalar si el bot reduce las caídas elegibles a costa de más derrotas tempranas, espera o pérdida de las expulsiones.

### Diagnóstico de recuperación de borde

Después de la corrida, comparar en el banco reservado de Plataforma el modelo inicial, el hito de +30 M y el candidato si se eligió otro hito. Usar dos casos: **salida cerca del borde sin presión** y **salida cerca del borde seguida de un impulso exterior reproducible**. Usar estados espejo, la misma preparación para cada modelo y memoria LSTM reiniciada o el mismo prefijo determinista.

Preparar los casos con las pruebas de agarre y retorno de Brawl como referencia y calibrar la distancia al borde y el impulso con un controlador scriptado en semillas de desarrollo **339001–339010**. Verificar que el controlador de referencia puede recuperarse y que, en los casos que requieren acción, un controlador pasivo falla. Sellar en el manifiesto posición, orientación, velocidad inicial, impulso, tick de inicio y regla de éxito antes de tocar las 25 semillas reservadas. La repetición del lanzamiento seguido de una caída sin crédito sirve para verificar la atribución, mientras que las pruebas Brawl sirven de base para construir el banco.

Usar 25 semillas reservadas (338001–338025), ambos lados y dos condiciones, para **100 casos por modelo**. Como criterio inicial, contar recuperación si el luchador vuelve en hasta **5 s** al piso principal, al menos **0,75 m** dentro del borde, con apoyo estable durante **0,5 s**. Registrar caídas, casos que siguen en el aire o colgados y preparaciones inválidas.

### Decisión posterior al entrenamiento

Entregar una recomendación de **promover el candidato, conservar el modelo actual o ampliar la evaluación**. Usar primero la tasa de victorias de la prueba reservada y la revisión del cruce Plataforma contra CPU difícil. Usar la reducción de caídas y la recuperación de borde para explicar la conducta del candidato. Si mejoran las caídas elegibles pero persisten las caídas bajo presión, plantear una prueba de recuperación de borde. Cualquier ajuste del peso de la penalización se decide con los resultados finales y se prueba en otra corrida.

El contraste con la política inicial congelada mide el efecto de esta continuación completa. La contribución específica del cargo queda abierta con una sola rama entrenada.

[Evaluador de duelos](../training/evaluation/duel_rewards.py) · [Separación de conjuntos](Seleccion_Train_Validation_Test.md) · [Pruebas de recuperación](../Assets/GangFight/Runtime/BrawlSmoke.cs)

## 6. Entregables

Guardar todo en un directorio nuevo bajo `results/recompensas-duelo/`. Incluir código y pruebas del cargo, `plan.json`, `estado.json`, YAML, logs, TensorBoard, hashes, checkpoints `.pt` y ONNX, duelos y diagnóstico por ronda, resultados por cruce e intervalos. Entregar `resumen.md` con las decisiones adicionales completadas, el resultado de +30 M, la selección del candidato, las comprobaciones de clasificación y la comparación contra el ONNX jugable actual. Incluir el comando de recuperación de la misma corrida para fallos operativos.
