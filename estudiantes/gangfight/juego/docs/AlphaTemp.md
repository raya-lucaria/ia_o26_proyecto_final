# AlphaTemp

AlphaTemp reemplaza al Alpha anterior como única opción de nuestra familia en el selector. Los modelos de los compañeros, CPU y genéticos se conservan. Se ejecuta localmente, sin Python ni entrenamiento al jugar. Los pesos se entrenaron en duelos 1 contra 1 sobre Plataforma. La adaptación local de compatibilidad permite seleccionarlo en los demás escenarios y en partidas de dos a cuatro luchadores.

## Red y temperatura

Hay dos MLP tanh con política softmax de 16 acciones y valor tanh: un **proxy congelado de 347 entradas y 64 neuronas** (23,377 parámetros), y una **respuesta de 348 entradas y 64 neuronas** (23,441 parámetros). La entrada adicional es la temperatura dividida entre 10. Las observaciones incluyen la descripción original del duelo, cuerpos de ambos jugadores, orientación, velocidades lineales y angulares, fases de ataque, agarres por mano y tres objetos cercanos. No se usan imágenes.

La temperatura es inversa y va de 0 a 10; no es un porcentaje de habilidad. En la familia de rivales controlada, `softmax(log(p) × tau/5)` da una política uniforme a 0, conserva el proxy a 5 y concentra sus preferencias a 10. Una concentración mayor no garantiza mejores acciones.

Al jugar, AlphaTemp decide cada 0.2 segundos y usa su política, sin ejecutar MCTS en tiempo real. La temperatura empieza en 5. Un observador registra los comandos aplicados al rival durante cinco intervalos de control y solo interpreta la secuencia si coincide exactamente con una única macro conocida. Se estima con hasta 32 secuencias completas, en una rejilla 0–10 con paso 0.25. Requiere cuatro observaciones aceptadas; los controles ambiguos, incompletos o incompatibles se omiten. Tras ocho secuencias omitidas consecutivas se reinicia la estimación a 5. El observador recibe los comandos antes del paso físico, pero no los entrega al estimador hasta la siguiente decisión, después de ejecutarse el bloque: no consulta la próxima acción del rival.

Este adaptador conservador para controles nativos es distinto de la evaluación controlada, donde se conocía retrospectivamente la macro ejecutada. No se afirma que mida la habilidad humana ni que la adaptación aporte victorias. El historial se reinicia cada ronda y permanece separado por asiento.

## Entrenamiento y selección

Se reutilizó como proxy el checkpoint predeclarado del piloto de ocho partidas de autojuego. La respuesta copió sus pesos y añadió una entrada de temperatura con pesos iniciales cero. Se entrenó frente a variantes del proxy con temperaturas 0, 1, 3, 5 y 10. La búsqueda PUCT contra rival estocástico usó 16 simulaciones por decisión, hasta seis niveles, física aislada, 128 actualizaciones por partida, tasa 0.0003 y buffer de 4096 ejemplos. La pérdida suma entropía cruzada de visitas y error cuadrático de resultado, con regularización L2. Ganar vale +0.25, perder −0.25, empatar 0 y una caída sin crédito del rival −1.

Es una adaptación ligera inspirada en AlphaZero/Albatross; no reproduce MobileNetV3, el aprendizaje de equilibrio Logit ni SBRLE del artículo.

La corrida terminó tras **96 partidas**, **5,293 ejemplos** y **3831.11 segundos** (1 h 3 min 51 s), sin rechazos. Se eligió el **checkpoint 32 exclusivamente con validation**, no el último. Train usa semillas desde 16000000; validation controlada desde 17000000 y CPU desde 17001000. Cada grupo cruza seis semillas y ambos asientos.

| Validation, 48 casos por grupo | Victorias | Empates | Derrotas | Puntos/ronda | Caídas sin crédito |
|---|---:|---:|---:|---:|---:|
| Padre contra CPU | 5 | 18 | 25 | 0.2917 | 0 |
| Checkpoint 32 contra CPU, temperatura fija 5 | 11 | 17 | 20 | 0.4063 | 0 |
| Padre contra proxy | 30 | 2 | 16 | 0.6458 | 0 |
| Checkpoint 32 contra proxy, adaptativo | 30 | 5 | 13 | 0.6771 | 0 |
| Checkpoint 32 contra proxy, fijo 5 | 30 | 5 | 13 | 0.6771 | 0 |

La selección exige no empeorar puntos ni caídas frente al padre en CPU y proxy, adaptación al menos igual a fijo y mejora estricta del promedio de puntos penalizado por caídas frente al padre y al mejor candidato previo. Los empates conservan la elección anterior. Las evaluaciones controladas no mostraron ventaja de adaptar la temperatura frente a fijarla. Es una sola corrida y una muestra pequeña; no se afirma superioridad general.

## Artefactos y reproducción

- Inferencia: `Assets/GangFight/Resources/Policies/AlphaTemp/Response.txt` y `Proxy.txt`.
- Evidencia: `training/minizero/alphatemp-v1/selection.json`, protocolo, modelo padre congelado, respuesta seleccionada, datos comprimidos de train y validation y manifiesto original.
- `frozen-source.zip` conserva el código exacto del experimento y sus recursos de arranque. Para reproducirlo, usar una **copia separada** del proyecto, extraer el archivo encima de esa copia y ejecutar en Unity **GangFight → Entrenamiento → Alpha adaptativo - iniciar o reanudar 3 horas**. No restaurarlo sobre el juego que se presenta: incluye código y el recurso históricos. Los pesos de checkpoints intermedios no se incluyen; sus hashes y métricas se conservan en el manifiesto. El modelo seleccionado y el proxy sí se publican completos.
- El rol CLI es `alphatemp`. `minizero-edge-policy` queda como alias de compatibilidad hacia el mismo AlphaTemp, no como otro modelo. Los modelos históricos se conservan como evidencia fuera del selector.

La comprobación final de publicación usa el checkpoint 32 ya congelado frente a los mismos cuatro tipos de rival, con 48 semillas/asientos reservados por modelo desde 18001000. El test informa resultados; no cambia la elección ni ajusta pesos. Resultado final: el padre obtuvo **9 victorias, 15 empates y 24 derrotas** (0.3438 puntos/ronda); AlphaTemp obtuvo **9 victorias, 21 empates y 18 derrotas** (0.4063). Ambos registraron cero caídas sin crédito. La diferencia descriptiva fue +0.0625 puntos/ronda; no aumentaron las victorias y no se demuestra superioridad general. El intervalo bootstrap del cambio, agrupando por las seis semillas, fue aproximadamente [−0.0729, +0.1979] puntos/ronda e incluye cero. No se cambió el checkpoint al conocer test. Ver [resultados completos](../training/minizero/alphatemp-v1/release-test-summary.json).


## Compatibilidad local con escenarios y grupos

La política conserva sus pesos y sus 348 entradas. Cada AlphaTemp elige el rival vivo más cercano al comenzar un bloque de decisión; mantiene ese objetivo durante la macro y lo cambia antes si fue eliminado. El estado de dos unidades se construye con el luchador propio y ese rival, independientemente de sus asientos. La temperatura se reinicia al cambiar de objetivo para no mezclar evidencia de distintos jugadores. Cada asiento tiene su propio historial, acción y estimador, incluso si hay varios AlphaTemp en la partida. Sin rivales vivos devuelve un comando vacío.

Se retiraron los bloqueos del selector para otros escenarios y más de dos participantes. Los MiniZero históricos conservan su restricción 1v1. Los CPU, genéticos y demás modelos de los compañeros no se modificaron.

Esta es una adaptación de inferencia, sin reentrenamiento. No añade percepción completa de obstáculos ni de todos los rivales simultáneamente. Los mapas con alturas, huecos o peligros nuevos quedan fuera de la distribución original de entrenamiento. Las métricas de validation y test publicadas arriba corresponden exclusivamente al experimento original de Plataforma; no demuestran desempeño en estos escenarios.

Validación de esta adaptación: compilación C# completa del runtime con Roslyn y las referencias de Unity disponibles (sin importar el proyecto ni ejecutar generadores de Unity); prueba del parser con cuatro participantes y varios AlphaTemp; rechazo del uso multijugador de MiniZero histórico; contratos de pesos y auditoría de evidencia. La comprobación visual de partidas en Unity queda pendiente cuando haya espacio disponible para importar y ejecutar el proyecto.
