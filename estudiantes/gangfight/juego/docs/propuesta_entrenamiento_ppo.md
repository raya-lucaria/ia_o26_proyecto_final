# GangFight · Propuesta de entrenamiento PPO

**Versión 0.4 · 5 de diciembre de 2026**

## Objetivo actual

Mejorar de forma reproducible el combate del bot contra rivales fijos. Evaluar por separado si detecta un objeto, lo usa y obtiene una ventaja en la ronda. CPU difícil y Genético duelo son las referencias iniciales, en Plataforma y Cenote.

Se conserva el autojuego con dos agentes que evolucionan como propuesta futura. Se reconsiderará cuando la evaluación muestre una ventaja estable frente a los rivales de referencia.

## Entrega para implementación

Implementar primero los perfiles de recompensa y la evaluación de las [secciones 4](#4-asignación-de-crédito-y-recompensas-intermedias) y [5](#5-límite-de-ronda-y-penalización-por-tiempo). El piloto es un duelo Brawl contra rivales fijos en Plataforma y Cenote. Las secciones 1 a 3 conservan el plan de observaciones, atención y crítico para experimentos separados.

## 1. Comparar la LSTM con y sin observaciones de objetos

Esta es la primera prueba del bloque de observaciones. Ambas ramas parten de la LSTM de **10 000 050 decisiones**, con un optimizador nuevo en cada una.

| Rama | Entradas | Cambio experimental |
| --- | --- | --- |
| V4 | 526 | Estado de combate original. |
| V5 | 565 | Las mismas 526 entradas más 39 señales de los tres objetos cercanos. Las columnas nuevas del actor y del crítico empiezan en cero. |

Comprobar que ambas ramas producen los mismos logits, valor y estados de memoria antes de entrenar. La comparación mide el efecto de dar datos de objetos **tanto al actor como al crítico**.

Usar la misma revisión de Unity, física, recompensa terminal, configuración PPO, mezcla de rivales fijos y presupuesto en ambas ramas. Para el primer contraste, reutilizar la mezcla congelada de la corrida +30 M. Si después se quiere entrenar directamente contra CPU difícil o Genético duelo, usarlo como una prueba de mezcla separada.

Como punto de partida, propongo tres pares de semillas de entrenamiento y un primer corte a **2 M de decisiones nuevas**. Guardar los hitos de **0, 2 y 5 M** si se amplía el piloto. El corte temprano comprueba que el protocolo funciona y permite estimar qué presupuesto y cuántas rondas harán falta para una comparación concluyente.

[Corrida y evaluación de referencia](../entrenamientos.md#nn--lstm-con-objetos--2-y-3-de-diciembre-de-2026) · [Transferencia inicial verificada](../results/lstm-objetos-5018c07/nn-lstm-v5/transferencia.json)

## 2. Probar atención por entidades

Conservar los datos de objetos de V5. Codificar cada objeto con pesos compartidos y excluir las ranuras vacías mediante una máscara de presencia. Comparar dos actores con el mismo codificador y capacidad similar. Uno agrega por promedio y el otro incorpora autoatención antes de agregar. Mantener el crítico, las observaciones disponibles, la LSTM y la receta PPO iguales.

Antes de entrenar, comprobar que permutar los objetos conserva las salidas del actor, que las ranuras vacías quedan excluidas y que el ONNX conserva ese comportamiento en Unity. Medir después la elección y el uso de objetos en colocaciones reservadas y registrar las decisiones por segundo.

[Ablación de autoatención de OpenAI](https://arxiv.org/html/1909.07528v2#A1.SS4)

## 3. Probar un crítico con información adicional

Partir del mismo actor en ambas ramas. Comparar el crítico actual, que recibe las entradas del actor, con uno que reciba además información contemporánea del simulador disponible solo durante el entrenamiento. Primero identificar una señal concreta que el actor no tenga y que pueda explicar el resultado de un agarre o lanzamiento, como detalles adicionales del estado de contacto. Verificar que la señal existe, que corresponde al paso actual y que el ONNX del actor conserva su contrato de entrada.

Comparar el rendimiento del actor a igual número de decisiones. El error del crítico sirve como diagnóstico secundario. Ejecutar esta prueba aparte de la de atención para atribuir cualquier cambio al factor evaluado.

[Actor y crítico en el paper](https://arxiv.org/html/1909.07528v2#S4)

## 4. Asignación de crédito y recompensas intermedias

El crítico y GAE ya estiman si una acción obtuvo un resultado mejor o peor de lo esperado. Una victoria aislada aporta poca evidencia sobre cuál de las decisiones anteriores ayudó. Entrenar políticas con recompensas distintas permite comparar qué señales ayudan a aprender, conservando una referencia con la recompensa terminal original. Un cambio en la recompensa corre por separado de las comparaciones de observaciones, atención y crítico.

| Propuesta | Tratamiento experimental |
| --- | --- |
| Minimizar distancia al rival | Dejar la cercanía como diagnóstico inicial. Si falta contacto, probar progreso acotado hacia un rango útil y tener en cuenta el margen al borde. Pagar por estar cerca en cada paso puede premiar quedarse pegado o perseguir hacia una caída. |
| Premiar el KO | Si se prueba, usar un bono pequeño, atribuido y acotado por ronda. Medir cuántos KO llevan a una expulsión. Premiar cada KO puede favorecer dejar que el rival se recupere para volver a noquearlo. |
| Penalizar los pasos con un rival noqueado | Priorizar la conversión de KO en expulsión. Para dar una señal antes del desenlace, probar progreso neto hacia una salida mientras el agente tiene control físico del rival. Un cobro por permanecer un rival en KO puede reducir el incentivo a provocarlo. |
| Penalizar la caída | La eliminación propia ya da −1 en un duelo, salvo caída simultánea de ambos. Un cambio adicional alteraría el peso de perder. Registrar caídas propias por separado para evaluar el riesgo. |
| Premiar el lanzamiento | Dar una señal intermedia mayor al lanzar a un rival que ya está en KO. Confirmar la expulsión para pagar el bono de conversión. Para objetos, conservar el impacto atribuible como métrica en este piloto. |

Los registros justifican medir la conversión. En 160 duelos por hito, los KO provocados pasaron de **114 a 198** entre 0 M y +30 M. Las expulsiones acreditadas dentro de los **3 s** siguientes a uno de esos KO pasaron de **11 a 8**. La ventana describe una secuencia observada. El objetivo del piloto es cerrar más jugadas con expulsión y ganar más rondas.

### Lanzamiento de un rival activo o noqueado

El actor ya observa `rival.KoTime > 0` y el crítico estima el retorno con esa observación. Interpretar «más alta» como una señal de recompensa mayor y conservar el impulso y la física del lanzamiento. Una señal ligada al lanzamiento efectivo puede ayudar al crítico y a GAE a distinguir las dos jugadas.

| Señal o resultado | Rival activo al lanzamiento | Rival noqueado al lanzamiento |
| --- | ---: | ---: |
| Potencial durante el lanzamiento pendiente | 0.02 | 0.06 |
| Bono por expulsión acreditada tras ese lanzamiento | +0.04 | +0.08 |

Los importes son valores iniciales configurables. Aplicar durante la partida `γΦ(siguiente) − Φ(actual)` una vez por transición de decisión. `Φ` vale cero al iniciar la ronda y toma el valor de la tabla al quedar un lanzamiento válido pendiente. Con `γ = 0.995`, esto da una señal positiva inmediata al entrar en ese estado. Al expirar, invalidarse o terminar el episodio, devolver el potencial a cero mediante la misma fórmula. Así, lanzar y volver a agarrar repetidamente carece de ganancia neta descontada por esta señal. El bono de expulsión sí es neto y se paga solo en una victoria por expulsión que cumpla la atribución.

1. **Capturar el lanzamiento.** En `Fighter.AddThrowImpulse`, después de validar el impulso real y justo antes de aplicarlo a un rival, registrar ronda, tick, identificador del lanzamiento, lanzador, víctima, vector de impulso y `wasKo = rival.KoTime > 0`. La última mano que libera al rival produce el evento. Una mano que abre mientras la otra mantiene el agarre, una suelta sin impulso y un lanzamiento de objeto quedan fuera.
2. **Seguir la jugada.** Mantener un lanzamiento pendiente por víctima y arena. Un lanzamiento nuevo sustituye al anterior y se actualiza el potencial usando el valor previo, sin empezar de cero. La ventana inicial es de **2 s simulados**, equivalentes a 100 ticks. Cancelar al expirar o cuando se cumpla una de las condiciones de cierre de abajo. Usar la salida física de la arena, `Stage.IsOut`, como señal de eliminación en ambos mapas.
3. **Confirmar y pagar.** Unir el lanzamiento pendiente con la eliminación de la misma víctima dentro de la ventana y con crédito inequívoco al mismo lanzador. Reutilizar la regla de atribución de contactos y tratar el impulso real como contacto en el instante de lanzamiento para evitar partir de un tick de agarre anterior. Si hay doble caída, el lanzador pierde o el crédito es ambiguo, el bono de expulsión vale cero. Aplicar el bono como componente separado, una sola vez y **antes de `EndEpisode()`**. La recompensa por ganar se sigue abonando una sola vez.
4. **Registrar.** Guardar el lanzamiento aunque el bono esté desactivado. En los perfiles experimentales guardar cada componente de recompensa por separado, la razón de invalidación y el identificador de lanzamiento asociado a la expulsión, cuando exista. Reiniciar el seguimiento al cerrar la ronda.

#### Cuándo se cancela el lanzamiento pendiente

- **Apoyo estable.** Después del tick del lanzamiento, cancelar cuando haya contacto físico durante **cinco ticks consecutivos** (100 ms) con una superficie de `Arena.FloorLayer`, con normal de apoyo orientada hacia el luchador de componente vertical al menos **0.5** y velocidad del punto de contacto relativa a la superficie de como máximo **0.5 m/s**. Usar la velocidad del punto de una plataforma móvil, incluidos los columpios de Cenote. Usar contacto real también para el cuerpo noqueado, ya que `Grounded` queda sin actualizar durante el KO. Un roce lateral, un rebote o el fin del KO por sí solos mantienen el lanzamiento pendiente.
- **Reagarre.** Cancelar al crear un nuevo agarre sobre la víctima, incluso si es del mismo lanzador o usa una sola mano. Un botón pulsado sin agarre confirmado no cambia el estado. Un nuevo lanzamiento confirmado abre otro registro.
- **Golpes y objetos.** Cancelar ante cualquier golpe que llegue a `Fighter.ApplyHit`, incluso del lanzador. Para un objeto, cancelar ante un contacto con la víctima que supere los umbrales de velocidad relativa e impulso ya usados para objetos lanzados o sostenidos. Usar los umbrales de objeto lanzado si es un objeto dinámico libre sin dueño conocido. Registrar ese impacto de atribución también cuando la víctima está en KO, pues `CheckPropImpact` omite el daño en ese caso. Conservar intactas las reglas de daño y el crédito histórico del marcador. Los roces y el contacto normal con la arena se rigen por la regla de apoyo.
- **Expulsión.** Comparar el tick de salida con la ventana y con las intervenciones registradas. Si hubo un golpe, reagarre o impacto invalidante antes de resolver esa misma expulsión, cancelar primero el crédito del lanzamiento anterior. La victoria reglamentaria se conserva.

El potencial de posicionamiento mientras se carga al rival queda como variante separada. El existente en `passive` usa distancia rectangular al centro. Para duelos, validarlo primero con las superficies reales de cada mapa, en particular las zonas de apoyo de Cenote.

[Observación del KO](../Assets/GangFight/Runtime/FighterAgent.cs) · [Impulso y crédito de expulsión](../Assets/GangFight/Runtime/Fighter.cs) · [Resolución de ronda](../Assets/GangFight/Runtime/Arena.cs) · [Registros de evaluación](../results/lstm-objetos-5018c07/evaluation/rondas-revision.json) · [Ng et al. sobre recompensas basadas en potencial](https://people.eecs.berkeley.edu/~russell/papers/icml99-shaping.pdf)

## 5. Límite de ronda y penalización por tiempo

**Criterio acordado.** Ganar es la prioridad y la rapidez es secundaria. Dar señales durante la partida cuando haya un lanzamiento válido. Pagar el desenlace una sola vez. El límite de **45 s simulados** se usa en entrenamiento y evaluación. El juego interactivo conserva su reglamento.

| Desenlace del aprendiz | Recompensa terminal del perfil propuesto |
| --- | ---: |
| Victoria | +1 |
| Derrota por eliminación | −1 |
| Tiempo agotado con ambos luchadores en juego | **−0.75** |
| Doble caída en el mismo tick | 0 |

**−0.75** es el valor inicial propuesto para que el tiempo agotado sea un resultado claramente desfavorable sin equipararlo a una derrota. Registrar el tiempo agotado como resultado propio. Si en el último tick hay una expulsión o una doble caída, resolver primero ese desenlace. Usar `EndEpisode()` para el límite en los perfiles nuevos, con valor futuro cero. Mantener la opción histórica de `EpisodeInterrupted()` para reproducir +30 M o aplicar un corte meramente técnico.

Exponer la fracción de tiempo restante en actor y crítico de **todas** las ramas nuevas. Versionar el contrato de observación para preservar los modelos V4 y V5. Inicializar la columna nueva del actor y del crítico en cero al transferir pesos y verificar paridad inicial de logits, valor y memoria. Usar el mismo reloj de 45 s en el ejecutable de evaluación. En este piloto, el ONNX con reloj se evalúa con el mismo contrato y límite de entrenamiento.

Con `γ = 0.995` a 25 decisiones/s, el peso directo de un resultado a 45 s desde el inicio es aproximadamente **0.0036**. El crítico puede ajustar el valor de estados próximos al límite y propagar información a estados anteriores. Si el reloj y la penalización cambian la conducta solo cerca del final, probar por separado un descuento más alto, con **0.999** como punto de partida. Usar el mismo descuento para PPO y la diferencia de potencial en cada rama.

### Perfiles, orden de prueba y criterios de entrega

| Perfil | Recompensa por tiempo | Señal de lanzamiento | Bono de expulsión |
| --- | ---: | --- | --- |
| Control con reloj terminal | 0 | Apagada | Apagado |
| Penalización por tiempo | −0.75 | Apagada | Apagado |
| Penalización y lanzamiento | −0.75 | Activa | Apagado |
| Recompensa completa | −0.75 | Activa | Activo |

**Rivales y reparto.** Entrenar contra las dos redes congeladas de +30 M, `model:NN_V4_10M` y `model:NN16860129`. Reservar CPU difícil (`brawler:3`) y Genético duelo (`genetic:Duelo`) para evaluación. Usar un simulador por mapa con dos arenas cada uno, con la física Brawl de +30 M, multiplicador de lanzamiento 1.08, ventilador apagado y 45 s. En cada arena conservar el ciclo histórico de cuatro rondas que cubre cada rival desde ambos lados. El reparto esperado es **50/50 por mapa, rival y lado**. El balance de rivales y lados se fija por rondas, y el de mapas por capacidad paralela. Registrar la mezcla efectiva de rondas y decisiones porque sus duraciones y los cortes pueden producir proporciones distintas.

**Semillas y fases.** Usar **tres semillas de entrenamiento emparejadas por perfil**, `41`, `51` y `61`. Asignar la semilla base a Plataforma y base + 1 a Cenote. Usar `62000 + semilla base` como semilla de colocación. Comprobar técnicamente los cuatro perfiles. Entrenar primero **control frente a penalización** hasta **2 M de decisiones nuevas por semilla** y revisar validación antes de iniciar las dos ramas de lanzamiento. Si el castigo reduce victorias o adelanta derrotas, revisar el resultado antes de extenderlo a los bonos. En caso de duda, se puede ampliar el primer contraste a **5 M**. Hacer las comparaciones entre perfiles al mismo hito.

**Receta PPO del piloto.** Partir de los pesos de actor y crítico de `30M-30000134.pt`, con contador del piloto en cero, Adam nuevo y la entrada de reloj inicializada según la prueba de paridad. Reutilizar la receta original de +30 M: minilote 512, búfer 16 384, tres épocas, `time_horizon = 256`, `γ = 0.995`, `λ = 0.95`, LSTM de 128 con secuencias de 32 y crítico separado. Reiniciar los calendarios lineales de tasa de aprendizaje, entropía y recorte desde **0.0001**, **0.005** y **0.2**. Usar **`max_steps = 5_016_384`** en todos los perfiles para fijar el horizonte de 5 M con margen de búfer. El corte de ejecución a 2 M es independiente del calendario. Si se amplía o reanuda la misma corrida, conservar pesos, Adam y contador de esa rama, junto con su configuración sellada.

[Receta original de +30 M](../results/lstm-objetos-5018c07/revisiones/meta-10M-a-20M/anteriores/nn-lstm-v5/config.yaml) · [Calendarios de la reanudación histórica](../results/lstm-objetos-5018c07/revisiones/meta-20M-a-30M/cambio.json)

#### Evaluación y criterio de avance

- **Validación.** Semillas **325001 a 325050**, ambos lados. Son **100 rondas por cruce de mapa y rival** y **400 por modelo o hito**. Evaluar los cortes 0, 2 M y, si procede, 5 M. La validación elige el checkpoint antes de abrir la prueba.
- **Prueba final.** Semillas **326001 a 326100**, ambos lados. Son **200 rondas por cruce** y **800 por modelo**. Evaluar el checkpoint elegido y sus controles emparejados. Reservar colocaciones deterministas a partir de `10_000_000 + semilla`, iguales entre perfiles y lados de una misma semilla. Usar la colocación habitual de objetos en Cenote. La reubicación aislada de la caja queda para el experimento de objetos.
- **Métrica principal.** Victoria sobre todas las rondas, con el mismo peso para cada uno de los cuatro cruces. Aplicar el margen práctico de **+5 puntos porcentuales al promedio global**. Reportar por cruce y por semilla de entrenamiento. Para afirmar mejora, exigir un estimado al menos de +5 pp y un intervalo global del 95 % cuyo límite inferior sea superior a cero. Para afirmar que la mejora alcanza al menos +5 pp, exigir que el límite inferior alcance ese margen. Si el resultado queda abierto, declararlo así. Remuestrear por bloque emparejado de semilla de evaluación, conservando juntos lados y cruces. Mostrar la variación de las tres semillas de entrenamiento por separado.
- **Rapidez y conversión.** Definir derrota rápida como eliminación propia en **10 s o menos** desde el inicio del combate, sobre todas las rondas. Reportar tiempo agotado aparte, junto con la duración mediana por resultado. Medir lanzamientos a rivales activos y en KO, expulsiones acreditadas por lanzamiento y expulsiones acreditadas por 100 rondas.

#### Lanzador y artefactos

Crear un lanzador separado para el piloto de recompensas. Reutilizar las funciones del supervisor actual para preparación del entorno, procesos Unity, checkpoints, reanudación y verificación de integridad, y el evaluador existente para duelos emparejados. Parametrizar los ayudantes compartidos si hace falta. El supervisor de objetos conserva su contrato de ejecución.

El lanzador debe **preparar, ejecutar, reanudar y evaluar** con operaciones explícitas, y exponer el estado y la parada limpia que ya ofrece el supervisor. Preparar los cuatro perfiles, y dejar que la ejecución seleccione un perfil, semilla y corte según el orden acordado. Reanudar desde el último checkpoint válido, conservar los calendarios y registrar cualquier reinicio de simuladores. Distinguir alcanzar un hito de agotar el presupuesto máximo.

Guardar cada corrida en `results/recompensas-duelo/<id-corrida>/`. Incluir `plan.json` con revisión, hashes, perfiles, semillas, reparto y prueba reservada, YAML efectivo, estado de reanudación, logs y TensorBoard, checkpoints `.pt` y `.onnx`, resultados por ronda en CSV o JSONL y un informe `resumen.md` con victorias, conversiones, tiempos e incertidumbre.

[Supervisor de continuación LSTM](../training/benchmarks/object_lstm_run.py) · [Evaluador emparejado](../training/evaluation/object_input.py)

La entrega de implementación incluye los perfiles configurables, la integración Unity/ML-Agents y el informe del piloto. Verificar antes de entrenar que:

- El mismo lanzamiento se distingue correctamente en activo y en KO, incluido un KO que termina antes de soltar. La liberación en dos manos deja un solo evento.
- Sin lanzamiento, con un objeto, con suelta sin impulso, con atribución ambigua o fuera de ventana, la conversión vale cero. Una expulsión válida paga el bono correcto una sola vez y en el episodio que la produjo.
- Comprobar apoyo de un rival en KO sobre suelo y plataforma móvil, contacto lateral, rebote y caída sin perder el criterio de atribución. Un reagarre real del lanzador, un golpe efectivo y un impacto de objeto por encima de umbral cancelan el registro anterior.
- El potencial vuelve a cero en derrota, victoria, tiempo agotado y reinicio. Una secuencia controlada de lanzamientos y cancelaciones cumple la suma descontada esperada. Dos arenas simultáneas conservan sus registros por separado.
- Agotar el reloj entrega el pago configurado una sola vez. La resolución física tiene prioridad en el último tick. El reloj de actor y crítico coincide con el límite que usa Unity y el ONNX se evalúa con ese mismo contrato.
- Las pruebas reservadas reportan victorias sobre todas las rondas, derrotas rápidas, caídas propias, dobles caídas, tiempo agotado, lanzamientos activos y en KO, y expulsiones confirmadas por lanzamiento y por 100 rondas. La rapidez se mira como métrica secundaria. Una reducción del tiempo agotado a costa de perder más rápido cuenta como deterioro.

[Configuración histórica de +30 M](../results/lstm-objetos-5018c07/nn-lstm-v5/run/configuration.yaml) · [Pruebas de combate existentes](../Assets/GangFight/Runtime/BrawlSmoke.cs) · [Pardo et al. sobre límites de tiempo](https://proceedings.mlr.press/v80/pardo18a.html)

## Cómo se decide si una propuesta mejora el bot

- **Resultado de combate.** Priorizar victorias sobre todas las rondas. Registrar además derrotas, dobles caídas, finales por tiempo y rapidez como criterio secundario, desglosados por mapa y rival.
- **Uso táctico.** Registrar agarres por oportunidad, lanzamientos con impacto por lanzamiento, KO por objeto y expulsiones tras combo por ronda. La ruta ante una caja reubicada mide sensibilidad a su posición.
- **Evaluación.** Emparejar variantes con las mismas semillas, ambos lados y las mismas colocaciones. Usar validación para elegir el checkpoint y una prueba final con semillas nuevas. Estimar la incertidumbre por semilla, agrupando ambos lados y distinguiendo las semillas de entrenamiento de las de evaluación.
- **Criterios propuestos.** Retomar **5 puntos porcentuales** como margen inicial de interés al comparar victorias entre variantes. Para considerar superada la etapa de rivales fijos, una opción es exigir evidencia de una tasa de victorias superior al **50 %** frente a cada rival de referencia en los cruces prioritarios. Fijar los cruces y el criterio antes del test. Si los intervalos cruzan el umbral, la conclusión queda abierta.

[Medición de objetos](../training/evaluation/OBJECT_INPUT.md#medidas-de-objetos) · [Separación de entrenamiento, validación y prueba](Seleccion_Train_Validation_Test.md) · [Antecedente del margen de 5 puntos](../entrenamientos.md#qué-cambió-durante-la-corrida-nocturna)
