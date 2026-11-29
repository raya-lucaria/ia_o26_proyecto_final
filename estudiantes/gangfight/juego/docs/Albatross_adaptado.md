# Albatross adaptado a GangFight

Queremos medir si un agente mejora al ajustar su respuesta a la conducta del rival. Elegimos la idea de Albatross porque incorpora rivales con racionalidad limitada: no presupone que todos elijan siempre su mejor acción. Esto complementa el benchmark MiniZero y conserva el ciclo de búsqueda, generación de objetivos y entrenamiento de redes.

Referencia primaria: Mahlau, Schubert y Rosenhahn, [Mastering Zero-Shot Interactions in Cooperative and Competitive Simultaneous Games, ICML 2024](https://arxiv.org/html/2402.03136v2). Este proyecto es una adaptación pequeña y experimental; sus resultados no reproducen los del artículo.

## Cómo funciona aquí

1. Entrenamos una **red proxy**: dadas las 24 observaciones del combate y una temperatura inversa τ, predice acciones y valor del rival. τ=0 significa acciones uniformes; τ mayor concentra las decisiones en acciones con mayor utilidad.
2. Congelamos esa red y entrenamos una **red de respuesta** contra sus distintas temperaturas. La respuesta usa una temperatura propia fija de 10 para favorecer acciones útiles contra la distribución del rival.
3. Durante la evaluación estimamos τ a partir de las últimas 32 acciones completas del rival. Buscamos el valor de máxima verosimilitud entre 0 y 10, en pasos de 0.25. Si no hay evidencia suficiente, usamos 5. La respuesta recibe esa estimación y decide sin búsqueda física adicional.

Ambas redes tienen 25 entradas, 16 neuronas ocultas y salidas de política sobre 16 macros más un valor: **705 parámetros por red, 1,410 en total**. Se inicializan con los pesos v3 existentes, añadiendo una conexión inicial cero para la temperatura. La respuesta comienza desde el proxy congelado. Los pesos originales permanecen intactos.

## Qué aporta la búsqueda

Cada decisión de entrenamiento examina cuatro candidatos por participante, 16 pares en escenas PhysX aisladas y 0.4 segundos de futuro. El crítico estima lo que sigue. Para el proxy resolvemos una aproximación de equilibrio logit de la matriz; para la respuesta usamos una mejor respuesta suavizada a las probabilidades del proxy. Esas distribuciones y utilidades esperadas constituyen los objetivos supervisados.

El valor objetivo es continuo y procede de búsqueda con bootstrap; no es una victoria o derrota terminal. Las trayectorias con fallos de reconstrucción, presupuesto o convergencia del solucionador no actualizan ninguna red. Cada episodio aceptado aporta 128 actualizaciones SGD, con tasa 0.005 y memoria de hasta 4,096 ejemplos.

## Diferencias y límites

| Artículo / objetivo | Adaptación del piloto |
|---|---|
| Búsqueda de profundidad fija con respaldos | Una matriz en la raíz y crítico al final del horizonte |
| Políticas condicionadas por temperatura | Dos MLP pequeñas inicializadas desde MiniZero v3 |
| Inferencia de racionalidad del oponente | MLE en rejilla sobre el proxy aprendido; sin garantía analítica de convergencia |
| Amplia evaluación de agentes | 16 episodios de entrenamiento y 36 duelos finales cortos |
| Observaciones del juego | Etiquetas de macros completadas disponibles en el simulador; no lector de acciones humanas |

La matriz solo cubre cuatro de las 16 macros por lado. Se renormaliza la masa de probabilidad del rival dentro de esos candidatos y se registra su cobertura mínima. No corregimos mediante muestreo de importancia. En τ=0 se fuerza la política proxy uniforme sobre las 16 macros, pero la utilidad sigue aproximada por la submatriz; la inclusión determinista del candidato principal puede sesgar esa utilidad. No es MCTS completo ni una reproducción exacta de Albatross.

Los rivales proxy de evaluación pertenecen al propio modelo empleado para estimar temperatura: son una prueba controlada. El rival v3 congelado prueba una familia distinta, pero no demuestra adaptación a humanos. Las acciones del rival solo se incorporan al estimador después de completarse; la temperatura verdadera genera al rival y no se entrega al actor evaluado.

## Física de los agarres

Las escenas aisladas usan el perfil `isolated-physx-synchronous-grip-lifetime-v1`: las articulaciones de agarre rotas se limpian al finalizar cada paso físico y las liberaciones se destruyen inmediatamente. Esto evita que su ciclo de vida dependa del siguiente fotograma del Editor. El juego interactivo conserva su configuración predeterminada.

Antes de entrenar se repite el caso que falló anteriormente: semilla 270004, posición 1, checkpoint 03 del piloto previo, ocho segundos. Completó 640 pares simulados, cuatro agarres del rival y cero fallos de reconstrucción. Valida este caso bajo el perfil nuevo; no prueba equivalencia con todos los casos del perfil antiguo ni ausencia universal de errores.

## Reproducir y comparar

En Unity 6000.3.18f1: **GangFight → Entrenamiento → Entrenar y medir Albatross adaptado**. El proceso cede control entre ramas y espera la descarga de escenas. **Detener Albatross** detiene el trabajo. Una carpeta de resultados existente bloquea sobrescrituras: conservarla antes de otra corrida.

El protocolo completo está en `training/minizero/albatross-protocol.json`. Proxy: ocho episodios con τ=0,2,5,10, dos posiciones cada uno; después se congela. Respuesta: otros ocho, mismo reparto. Cada temperatura debe tener al menos un episodio válido en ambas fases para continuar. Evaluación: v3, respuesta fija τ=5 y respuesta adaptativa, contra proxy τ=1, proxy τ=8 y v3 congelado; dos semillas nuevas con ambas posiciones por celda. No se selecciona el mejor checkpoint por resultados finales.

```sh
python3 training/minizero/collect_albatross.py --source results/albatross-pilot-v1 --output training/minizero/albatross-pilot-v1
python3 training/minizero/run.py check
python3 -m unittest discover -s tests
```

La comparación principal es **adaptativa frente a fija**, pues comparten pesos y coste de inferencia. Guardamos victorias, derrotas, empates, caídas, golpes, latencia, temperatura estimada y log-verosimilitud negativa por acción predicha. Con solo dos semillas por celda, las diferencias son descriptivas. El siguiente experimento debe ampliar entrenamiento y evaluación con nuevas semillas y rivales, después de revisar cobertura y calibración; no conviene añadir capacidad sin comprobar primero qué falla.

[Resultados medidos](../training/minizero/albatross-pilot-v1/RESULTADOS.md). Las redes quedan como artefactos experimentales; no sustituyen al oponente jugable ni al benchmark v3.

## Continuación v2: más entrenamiento con la misma arquitectura

Se añade **GangFight → Entrenamiento → Continuar Albatross 32 episodios**. Inicia desde las dos redes del piloto medido, con ocho episodios previos cada una, y añade 16 intentos por etapa. Conserva el original en su carpeta y escribe en `results/albatross-continuation-v2`; no sobrescribe una corrida existente.

El proxy recupera sus pesos y 718 objetivos anteriores. Entrena con semillas 320001–320016, alternando posiciones y repitiendo dos veces la secuencia de temperaturas 0,0,2,2,5,5,10,10. Después se congela. La respuesta recupera sus propios pesos previos y entrena con semillas 420001–420016 contra el proxy actualizado. Sus objetivos anteriores no se reutilizan porque describían otro modelo de rival. Se mantienen arquitectura, tasa, número de actualizaciones y límites de fidelidad del piloto; no se seleccionan checkpoints por victorias.

La prueba final comprende 72 duelos: tres variantes, tres rivales, cuatro semillas nuevas 63001–63004 y dos posiciones. El control v3 se vuelve a medir contra los mismos rivales de esta corrida. Los porcentajes del piloto previo no son una comparación directa del efecto del entrenamiento: también cambian semillas y pesos del rival proxy.

Además del balance y la NLL, se guardan temperaturas finales y error absoluto frente a los proxies de temperatura conocida. Un diagnóstico separado compara las distribuciones y acciones argmax entre τ=1 y τ=8 en los mismos estados. Ese diagnóstico usa estados de entrenamiento y solo mide sensibilidad; no constituye calibración ni validación independiente. El protocolo se fija antes de ejecutar: `training/minizero/albatross-continuation-protocol.json`.

```sh
python3 training/minizero/collect_albatross.py --source results/albatross-continuation-v2 --output training/minizero/albatross-continuation-v2
```

Los contadores de los pesos exportados incluyen los ocho episodios heredados; el manifiesto y los objetivos de esta corrida distinguen los nuevos. Los archivos `initial-proxy.txt`, `initial-response.txt` y `initial-proxy-targets.jsonl` documentan exactamente el punto de partida.

### Resultado de la continuación

Se aceptaron los 32 episodios adicionales sin fallos de reconstrucción, presupuesto o solucionador. Se guardaron 2,058 objetivos nuevos; cada red cuenta ahora 24 episodios entrenados. La corrida completa, incluida regresión y evaluación, duró 676.7 segundos en este Apple M3.

| Variante | Victorias | Derrotas | Empates |
|---|---:|---:|---:|
| MiniZero v3 | 10 | 8 | 6 |
| Respuesta fija | 7 | 10 | 7 |
| Respuesta adaptativa | 7 | 10 | 7 |

La candidata queda por debajo del control v3 en esta pequeña matriz y no se promueve. La adaptación redistribuyó resultados entre los dos proxies, pero no mejoró el balance global. El error absoluto final de temperatura fue 3.91 frente a τ=1 y 5.25 frente a τ=8; la NLL adaptativa fue peor que la fija contra ambos proxies. La estimación sigue sin calibrarse adecuadamente.

La sensibilidad del proxy a τ=1 frente a τ=8 aumentó (variación total media de 0.00528 a 0.02041 en los mismos 128 estados de entrenamiento), pero la respuesta eligió distintas acciones argmax en solo 2/128 estados. Cambiar las probabilidades no garantiza cambiar la conducta del actor, que usa argmax durante la evaluación. Estas cifras son diagnósticos del entrenamiento, no una evaluación independiente de predicción.

Antes de añadir capas o prolongar otra corrida, conviene revisar los objetivos de la búsqueda truncada, la cobertura de acciones y el aprendizaje de la condición de temperatura con validación independiente. Estos resultados no identifican por sí solos la causa del problema. La siguiente prueba debe reservar nuevas semillas; las 63001–63004 ya se consumieron aquí.

[Resultados, diagnósticos y procedencia completos](../training/minizero/albatross-continuation-v2/RESULTADOS.md).

## Diagnóstico con temperatura verdadera

Menú **GangFight → Entrenamiento → Diagnosticar Albatross con temperatura verdadera**. Usa los pesos de la continuación v2 sin entrenar: fija (τ=5), adaptativa (MLE) y oracle (τ verdadero del proxy). Solo se incluyen proxy τ=1 y τ=8, con ocho semillas nuevas 65001–65008 y ambas posiciones: 96 duelos. Frozen-v3 no tiene temperatura verdadera definida y se excluye.

El objetivo es comprobar cuánto podría ayudar corregir el estimador con la respuesta actual. Oracle es una intervención con información privilegiada y no se incorpora al oponente jugable. Tampoco constituye una cota superior garantizada: una red imperfecta puede aprovechar mal la información correcta. Ninguna otra variante usa la temperatura verdadera para elegir acciones; los registros sí la emplean para medir error.

| Variante | Victorias | Derrotas | Empates |
|---|---:|---:|---:|
| Temperatura fija | 17 | 10 | 5 |
| Temperatura estimada | 17 | 10 | 5 |
| Temperatura verdadera | 18 | 10 | 4 |

La ejecución duró 40.1 segundos en este Apple M3. Frente a fija, oracle mejoró un duelo, empeoró otro y mantuvo el resultado en 30; la ganancia media de puntuación fue 0.015625, asignando 1 a victoria y 0.5 a empate. No es una evidencia convincente de ventaja. La variante estimada tuvo diferencia media cero.

Incluso con τ correcto, la respuesta eligió un argmax diferente al de τ=5 en solo 7 de 1,954 estados visitados (0.36%). Este diagnóstico utiliza estados de evaluación y compara dos políticas en el mismo estado; no alinea estados entre trayectorias diferentes. Apunta a una dependencia débil de la acción respecto a la temperatura, además de los errores del estimador. No identifica por sí solo si el origen está en los objetivos de búsqueda, la representación, la optimización o la elección argmax.

El siguiente ensayo debería revisar la calidad y cobertura de los objetivos condicionados y medir si acciones alternativas aportan ventaja, antes de aumentar capas o acumular más entrenamiento. Las ocho semillas ya usadas quedan reservadas como evidencia consumida; una nueva selección requiere validación y evaluación nuevas.

```sh
python3 training/minizero/collect_albatross.py --oracle --source results/albatross-oracle-v1 --output training/minizero/albatross-oracle-v1
```

[Resultados y métricas completas del diagnóstico](../training/minizero/albatross-oracle-v1/RESULTADOS.md). Se conservan pesos iniciales y finales idénticos, protocolo, rondas y comparaciones emparejadas. No hubo búsqueda ni una nueva prueba de reconstrucción física en esta corrida.

## Revisar cómo aprende la respuesta: objetivos completos (primera corrida)

Se añade **GangFight → Entrenamiento → Revisar objetivos y entrenar respuesta Albatross**. El cambio conserva la arquitectura y el proxy, pero modifica los objetivos: se comparan las 16 acciones de cada lado (256 pares por estado) y se generan seis respuestas para exactamente el mismo estado, con temperaturas 0,1,2,5,8,10. Se usa un único crítico congelado a τ=5 para todas ellas. Así, la temperatura cambia la distribución del rival y no el evaluador de las hojas.

El procedimiento anterior elegía cuatro candidatos por lado y renormalizaba la masa del rival sobre ese subconjunto; podía omitir acciones relevantes. Esta prueba elimina esa aproximación en sus estados recolectados. Sigue siendo una búsqueda en la raíz con horizonte 0.4 segundos y bootstrap, no MCTS completo ni aprendizaje del modelo del mundo.

Se recolectaron ocho duelos de cinco segundos: semillas 66001–66004 y ambas posiciones, con raíces en los ticks 0,80,160,240. Se aceptaron todos, sin rechazos físicos ni agotamientos de presupuesto. Resultaron 24 estados de entrenamiento y ocho de validación, esta última separada por semilla completa (66004). Cada estado aporta seis objetivos: 144 de entrenamiento y 48 de validación. Se simularon 8,192 pares físicos.

La candidata comienza desde la respuesta de 24 episodios previos y recibe 4,096 actualizaciones SGD a tasa 0.005, muestreando primero un estado de entrenamiento y luego una temperatura. No se usa validación para seleccionar el checkpoint. El contador de episodios jugados permanece en 24; el manifiesto registra las actualizaciones de destilación por separado. Los modelos anteriores permanecen intactos.

### Qué aprendimos

La divergencia KL de política en validación bajó de 0.190896 a 0.039870: la candidata imita mejor las nuevas distribuciones objetivo. Sin embargo, el error cuadrático de valor aumentó de 0.007116 a 0.008049. El regret de utilidad argmax de validación apenas cambió: 0.011568 a 0.011297. Son métricas relativas al crítico, no tasas de victoria.

**Los propios objetivos recomendaron la misma acción para τ=1 y τ=8 en los 32 estados revisados.** Su distribución también cambia poco: variación total media 0.000891 en entrenamiento y 0.000587 en validación. En esos casos no sería correcto obligar a la red a elegir acciones diferentes solo para aparentar adaptación. Una prueba sintética separada del núcleo confirma que la arquitectura actual puede aprender acciones diferentes para el mismo estado cuando recibe objetivos condicionados distintos; eso no garantiza aprenderlos con los datos reales.

La prueba final usó semillas nuevas 67001–67004, ambos rivales proxy, ambas posiciones y cuatro variantes, 64 duelos en total:

| Respuesta | Temperatura | Victorias | Derrotas | Empates |
|---|---|---:|---:|---:|
| Anterior | Fija | 10 | 5 | 1 |
| Nueva | Fija | 7 | 9 | 0 |
| Anterior | Verdadera | 9 | 5 | 2 |
| Nueva | Verdadera | 11 | 4 | 1 |

La comparación primaria con temperatura verdadera mejoró modestamente (diferencia media de puntuación +0.09375), pero la fija empeoró (-0.21875). Hay pocas semillas y el ensayo cambia varios componentes a la vez; no se promueve la candidata ni se atribuye una mejora general. El siguiente foco debe ser comprobar señal útil con estados/rivales más diversos y un horizonte/crítico que permita distinguir consecuencias relevantes. Este ensayo no identifica cuál de esos factores domina.

La ejecución duró 155.3 segundos en el Apple M3. Se mantiene una rama física por actualización del Editor, espera de descarga de escenas y presupuesto activo de 16 segundos por matriz completa. Este coste no es comparable directamente con el presupuesto previo de dos segundos para 16 pares.

```sh
python3 training/minizero/collect_response_study.py --source results/albatross-response-study-v1 --output training/minizero/albatross-response-study-v1
```

[Resultados completos](../training/minizero/albatross-response-study-v1/RESULTADOS.md). El archivo incluye matrices, probabilidades del proxy, objetivos, pesos, protocolo, validación y duelos. El colector verifica que cada objetivo corresponde a las 256 utilidades y a la distribución congelada del rival.

### Corrección del límite temporal

Después de la primera ejecución se detectó una contaminación de objetivos: las ocho matrices del tick 240 eran enteramente cero. Sus ramas alcanzaban el límite de cinco segundos del duelo antes de completar los 0.4 segundos de horizonte; eso convertía el corte temporal en un empate y producía objetivos uniformes artificiales. La primera corrida se conserva como evidencia y no se usa para promover una candidata.

Se añadió una condición que exige que la raíz más su horizonte quede estrictamente antes del límite temporal. La repetición v2 parte de los mismos pesos anteriores (no de la candidata v1), emplea semillas nuevas 68001–68004 para datos y 69001–69004 para evaluación, y solo recoge ticks 0,80,160. Mantiene los seis objetivos por estado, 4,096 actualizaciones y el resto del protocolo; valida con 68004 y no elige checkpoints por victorias finales.

El menú **Revisar objetivos y entrenar respuesta Albatross** ejecuta ahora esta versión corregida en `results/albatross-response-study-v2`. El protocolo anterior y el de la corrección se conservan por separado.

```sh
python3 training/minizero/collect_response_study.py --source results/albatross-response-study-v2 --output training/minizero/albatross-response-study-v2
```

### Resultado de la versión corregida

Se aceptaron los ocho duelos de recolección. Quedaron 18 estados de entrenamiento y seis de validación, sin raíces que crucen el corte temporal: 6,144 pares físicos y 144 objetivos en total (108 de entrenamiento, 36 de validación). Se realizaron las 4,096 actualizaciones previstas; la corrida completa duró 107.9 segundos en este Apple M3.

En validación, la KL de política bajó de 0.218969 a 0.029817, el MSE de valor de 0.000666 a 0.000452 y el regret de utilidad argmax de 0.015609 a 0.006748. La candidata imita mejor los objetivos retenidos y elige acciones de mayor utilidad según esta búsqueda; solo se valida una semilla y esos objetivos siguen dependiendo de un crítico aproximado.

Los objetivos todavía recomiendan la misma acción para τ1/τ8 en los 24 estados revisados. La corrección del corte elimina una contaminación, pero no crea una señal de adaptación fuerte. Este resultado se limita a estados tempranos del combate (ticks 0,80,160); no caracteriza situaciones de contacto y agarres más tardías.

| Respuesta | Temperatura | Victorias | Derrotas | Empates |
|---|---|---:|---:|---:|
| Anterior | Fija | 7 | 4 | 5 |
| Nueva | Fija | 5 | 10 | 1 |
| Anterior | Verdadera | 7 | 4 | 5 |
| Nueva | Verdadera | 9 | 5 | 2 |

La comparación emparejada con temperatura verdadera tiene diferencia media de puntuación +0.03125, y la fija -0.25. El aumento de victorias con información verdadera no equivale a una mejora general: también cambian derrotas y empates. No se promueve la candidata. Son cuatro semillas finales nuevas y no se seleccionó el checkpoint por esos resultados.

La siguiente comprobación debe buscar señal útil en estados de interacción más diversos y contrastar el crítico/horizonte, conservando semillas nuevas. Añadir capas no garantiza resolver objetivos que apenas difieren entre tipos de rival.

[Resultados corregidos y datos completos](../training/minizero/albatross-response-study-v2/RESULTADOS.md).

## Estados de interacción y comparación de horizontes

Menú **GangFight → Entrenamiento → Medir interacciones y horizontes Albatross**. Este estudio recoge contacto y borde antes de decidir si hay señal suficiente para entrenar otra respuesta. Reutiliza el proxy y la respuesta anterior de 24 episodios, sin promover ninguna de las candidatas previas.

Dos guiones generan trayectorias: golpe/patada/salto y agarre con desplazamiento hacia fuera cuando sostiene al rival. Se ejecutan 12 duelos de diez segundos, semillas 70001–70006 y ambas posiciones. Se reservan 70005–70006 para validar. Los rivales son el proxy uniforme τ=0 y el proxy τ=10; el segundo no tiene garantizada mayor habilidad real. Es una pregunta diferente a distinguir únicamente τ=1 y τ=8.

Se buscan como máximo dos estados por duelo después de dos segundos, separados por al menos dos segundos. Deben mostrar cercanía (distancia ≤2.2 m), borde (margen ≤1.2 m), agarre al rival o recuperación (KO o stagger normalizado >0.15). Se aceptaron los 12 episodios sin fallos de replay ni presupuesto. Se obtuvieron 22 estados físicos: todos cercanos, seis de borde, seis con agarres y ocho de recuperación; las categorías se superponen.

Cada uno produce dos matrices completas, a 0.4 y 1.2 segundos. Ambas parten del mismo replay y comparten cada trayectoria física hasta el primer horizonte; se mide el segundo continuando esa rama. Son 44 matrices y 5,632 pares simulados, con las seis temperaturas objetivo habituales. Se conserva el crítico congelado a τ=5 y la protección contra cortes temporales. La macro conjunta se mantiene durante toda la rama: el horizonte largo no es una búsqueda más profunda con replanteamiento.

### Criterio fijado antes de entrenar

Un estado aporta señal robusta si la acción óptima cambia entre τ=0 y τ=10 y la suma de las pérdidas de utilidad al intercambiar esas acciones entre los dos rivales alcanza 0.005. Para entrenar se exigen dos estados robustos en dos semillas distintas de entrenamiento. Si ambos horizontes cumplen, se elige el que tenga más estados robustos; se prefiere el corto en empate. La validación no participa en esa selección.

| Horizonte | Datos | Estados | Cambios de acción τ0/τ10 | Cambios robustos | Semillas robustas |
|---|---|---:|---:|---:|---:|
| 0.4 s | Entrenamiento | 14 | 1 | 1 | 1 |
| 1.2 s | Entrenamiento | 14 | 1 | 1 | 1 |
| 0.4 s | Validación | 8 | 0 | 0 | 0 |
| 1.2 s | Validación | 8 | 1 | 1 | 1 |

No se superó el criterio. Se completó la auditoría sin nuevas actualizaciones ni evaluación final: no se fuerza una adaptación que los objetivos apenas justifican. El caso robusto de validación no se trasladó a entrenamiento ni se usó para rebajar el umbral. Los pesos se conservan intactos y las semillas finales previstas 71001–71004 no se ejecutaron.

El horizonte largo sí aumenta la diferencia entre distribuciones objetivo: variación total media de 0.01039 a 0.04032 en entrenamiento y de 0.01749 a 0.03310 en validación para τ0/τ10. Sin embargo, eso no produjo suficientes cambios robustos de mejor acción. La comparación secundaria τ1/τ8 tampoco aportó cambios robustos en entrenamiento. La ejecución duró 135.5 segundos en este Apple M3.

Este resultado no prueba que sea imposible adaptarse. Se limita a dos guiones, pocas semillas, un crítico pequeño y continuaciones que sostienen la misma macro. Una siguiente comparación útil sería mantener la primera macro y replantear las acciones siguientes con políticas congeladas, frente a sostenerla durante toda la rama; habría que fijar datos, coste y criterio antes de ejecutarla. También debe revisarse si el proxy representa diferencias conductuales relevantes, sin asumir que mayor temperatura equivale automáticamente a mayor habilidad real.

```sh
python3 training/minizero/collect_contact_study.py --source results/albatross-contact-horizons-v1 --output training/minizero/albatross-contact-horizons-v1
```

[Auditoría, matrices, criterio y resultados completos](../training/minizero/albatross-contact-horizons-v1/RESULTADOS.md). El colector verifica horizontes emparejados, procedencia física, objetivos completos, división por semillas y que el criterio sin señal impida entrenar. El presupuesto activo de esta prueba es 30 segundos por estado y el Editor sigue cediendo control entre ramas.

## Continuaciones que vuelven a decidir

Menú **GangFight → Entrenamiento → Comparar continuaciones Albatross**. Se compara mantener la macro con volver a decidir después de los primeros 0.2 segundos, conservando el mismo horizonte total de 1.2 segundos y los mismos pesos congelados.

En cada una de las 256 combinaciones iniciales se ejecuta una rama de control, una con continuación a τ=0 y otra a τ=10. Las tres aplican la misma primera macro. Después, la variante nueva consulta la respuesta mediante argmax y muestrea al rival desde el proxy cada 0.2 segundos; ambas políticas reciben la temperatura de su rama. Las dos temperaturas usan la misma semilla de continuación para cada par de acciones. El crítico final permanece a τ=5 en todos los casos, para que los cambios procedan de la continuación y no de cambiar el evaluador.

La matriz del control se usa para ambas temperaturas; las matrices de continuación son específicas de cada temperatura. Se verifican cuerpos y agarres después del prefijo común. Si falla esa comprobación o el replay inicial, se descarta todo el episodio.

### Resultado de la primera medición

Se aceptaron los 12 episodios, con semillas nuevas 72001–72006 y dos posiciones, manteniendo los guiones de contacto. Se recolectaron 21 estados: 18 cercanos, seis de borde, cinco con agarres y 11 de recuperación. Son categorías superpuestas. Las semillas 72005–72006 aportan siete estados de validación; las cuatro primeras aportan 14 de entrenamiento.

| Continuación | Datos | Estados | Cambia mejor acción entre rivales | Cambios con margen ≥0.005 |
|---|---|---:|---:|---:|
| Macro sostenida | Entrenamiento | 14 | 2 | 2 |
| Vuelve a decidir | Entrenamiento | 14 | 8 | 7 |
| Macro sostenida | Validación | 7 | 0 | 0 |
| Vuelve a decidir | Validación | 7 | 3 | 3 |

La variación total media de los objetivos en validación aumentó de 0.02421 a 0.16472. El replanteamiento también cambió la mejor acción respecto al control en 18/21 estados para cada temperatura. Son señales prometedoras de que la continuación modifica sustancialmente el objetivo, pero no acreditan mayor fuerza ni una ventaja estable de adaptación.

Se simularon 16,128 ramas físicas y se realizaron 10,752 comprobaciones del primer prefijo. El máximo error de posición del prefijo fue 0.0000137 m, dentro de las tolerancias existentes; no hubo rechazos ni agotamientos de presupuesto. La corrida duró 370.2 segundos en el Apple M3. El presupuesto activo por estado fue 90 segundos, cediendo control entre ramas.

### Por qué todavía no se entrena con estas etiquetas

Cada combinación inicial usa una sola continuación aleatoria por temperatura. Aunque compartir la semilla reduce parte de la variación, las utilidades y cambios de argmax pueden contener ruido de muestreo. El margen de 0.005 se informa como diagnóstico exploratorio, no como aprobación automática para entrenar. Esta prueba modifica las decisiones futuras de ambos agentes y no separa sus contribuciones.

La siguiente comprobación debe repetir las continuaciones con varias semillas aleatorias por estado/acción y promediar las utilidades. Después se debe comprobar si los cambios de mejor acción y los márgenes permanecen, manteniendo la validación separada por semilla. Solo entonces conviene destilar una nueva respuesta y medirla en duelos nuevos. En esta corrida no hubo actualizaciones, candidata nueva ni cambios al rival jugable; los pesos y contadores anteriores permanecen intactos. El nuevo procedimiento consulta políticas congeladas, pero todavía no construye un árbol MCTS.

```sh
python3 training/minizero/collect_replanning.py --source results/albatross-replanning-v1 --output training/minizero/albatross-replanning-v1
```

[Resultados completos de las continuaciones](../training/minizero/albatross-replanning-v1/RESULTADOS.md). Se guardan las matrices específicas de temperatura, los objetivos, las sumas de comprobación de los pesos y el protocolo fijado antes de medir.

## Repetición con cuatro continuaciones por temperatura

Menú **GangFight → Entrenamiento → Repetir continuaciones Albatross 4 muestras**. Repite la cohorte del piloto, usando los mismos pesos, semillas de entorno y guiones. Cada combinación inicial ejecuta un control de macro sostenida y cuatro continuaciones para cada temperatura (0 y 10): nueve ramas físicas por combinación, frente a tres en el piloto.

Las réplicas usan la semilla `seed*31 + tick*7919 + acciónPropia*101 + acciónRival*997 + réplica*104729`, con aritmética entera sin comprobación de desbordamiento. La réplica 0 conserva la fórmula original; las temperaturas comparten la semilla dentro de cada réplica. Se guardan las muestras sin promediar y el promedio de las cuatro matrices. La política objetivo se calcula después de promediar las utilidades, no promediando las políticas softmax.

La comprobación principal elige acciones con la muestra 0 y evalúa esa misma pareja en el promedio de las muestras nuevas 1–3. Otra comprobación elige con el banco A (0–1) y evalúa en el banco B (2–3). Un margen positivo confirma utilidad relativa de esa pareja; no implica que siga siendo el argmax exacto. Se informa también la coincidencia de acciones y la dispersión de Monte Carlo.

La cohorte originalmente retenida ya se inspeccionó en el piloto: se usa para estudiar repetición, no como nueva validación de generalización. Las semillas de continuación nuevas sí quedan separadas de las usadas para elegir las acciones comprobadas. Se repiten semillas de entorno, guiones y momentos de captura, reejecutando la física; no se promete identidad física bit a bit entre corridas. Se comparan características y utilidades con el piloto porque PhysX puede introducir diferencias numéricas incluso con la misma semilla. Las 24 características no describen por sí solas toda la pose articulada.

El protocolo se conserva en `training/minizero/albatross-replication-protocol.json`. Se mantienen horizonte 1.2 s, primera macro 0.2 s, políticas y crítico congelados. El presupuesto activo por estado es 360 segundos y se sigue cediendo control después de cada rama. No se entrena ni se promueve otra red durante esta repetición.

```sh
python3 training/minizero/collect_replication.py --source results/albatross-replanning-replicated-v1 --output training/minizero/albatross-replanning-replicated-v1
```

### Resultado de la repetición

Se aceptaron los 12 episodios, con las mismas claves y características de los 21 estados del piloto. Se ejecutaron 48,384 ramas físicas y 43,008 comprobaciones del prefijo común, sin rechazos ni agotamientos de presupuesto. La ejecución duró 1,149.3 segundos (19.2 minutos) en el Apple M3. Se guardaron los controles y las cuatro muestras por temperatura, no solo sus promedios.

| Cohorte | Estados | Cambios de acción del piloto | Cambios con el promedio de cuatro | Cambios originales con ventaja en la media de tres muestras nuevas | Respaldados en cada muestra nueva |
|---|---:|---:|---:|---:|---:|
| Desarrollo | 14 | 8 | 9 | 4 | 1 |
| Originalmente retenida | 7 | 3 | 2 | 2 | 1 |

Confirmar una ventaja de utilidad de la pareja elegida no equivale a reproducir exactamente los mismos argmax. El banco A (dos muestras) eligió cinco cambios con margen en la cohorte retenida, pero solo uno mantuvo ese margen en el banco B (las otras dos). Los conteos de cambios no son, por sí solos, evidencia de estabilidad ni fuerza.

Las características exportadas coincidieron exactamente con el piloto, pero las utilidades de la muestra 0 presentaron diferencias numéricas: máximo 0.005435 frente al piloto, y máximo 0.000062 en el control sostenido. Por eso no se atribuye toda la variación únicamente a las semillas aleatorias. La verificación del prefijo y del replay usa las tolerancias físicas declaradas y no garantiza identidad bit a bit.

La coincidencia media entre el argmax de una muestra individual y el del promedio fue 52.7% en desarrollo y 55.4% en la cohorte retenida. La desviación estándar media por celda fue 0.05643 y 0.09112, respectivamente. Estas métricas describen variación de las utilidades; no son error de predicción de victoria ni intervalos de confianza corregidos por selección entre acciones.

La señal de adaptación es parcial y necesita más precisión: la pasada inicial de una muestra era insuficiente para justificar entrenar automáticamente. Esta repetición no hizo actualizaciones ni promoción de modelos. Una siguiente etapa puede concentrar muestras adicionales en las acciones competidoras para verificar márgenes con menor coste, fijando ese protocolo y reservando nuevos estados para selección y evaluación.

[Resultados, muestras y detalles de confirmación](../training/minizero/albatross-replanning-replicated-v1/RESULTADOS.md).

## Refinamiento focalizado y destilación con anclaje

Menú **GangFight → Entrenamiento → Refinar y entrenar respuesta Albatross**. La nueva etapa usa las 21 matrices promediadas de la repetición como datos de entrenamiento. La cohorte antes retenida deja de ser validación: ya fue inspeccionada y ahora se incorpora explícitamente al ajuste.

Antes de simular, se fija por estado la unión de las tres mejores acciones propias a cada temperatura (0 y 10), como máximo seis de las 16. Esas filas reciben cuatro continuaciones nuevas por acción rival y temperatura, con identificadores de réplica 4–7. Cada fila seleccionada promedia ocho muestras; las demás conservan cuatro. Todas las acciones siguen presentes en el softmax objetivo. Esto ahorra simulaciones, pero introduce distinta precisión entre acciones y reutiliza muestras para asignar esfuerzo y estimar utilidades. No equivale a una cota de confianza corregida por selección.

El plan conserva las matrices originales y sus características. El recolector reproduce la clave semilla/posición/tick y rechaza estados cuya diferencia máxima de características supere 0.0001. Se mantienen las comprobaciones físicas de replay y prefijo común, y se excluye todo episodio con fallos o presupuestos agotados. La alineación de características no prueba igualdad de la pose articulada completa; las diferencias numéricas entre ejecuciones siguen siendo una limitación.

La candidata parte de la respuesta de `albatross-continuation-v2`, mantiene la red de 705 parámetros y recibe exactamente 8,192 actualizaciones SGD a tasa 0.003. Tres de cada cuatro ajustes muestrean un estado de entrenamiento y uno de sus objetivos de búsqueda (τ=0/10); el cuarto imita la política y el valor de la respuesta anterior a τ=5. El anclaje intenta conservar comportamiento intermedio; su eficacia debe medirse. El contador heredado de 24 episodios no aumenta por estos ajustes offline.

Se reservan cuatro episodios nuevos, semillas 74001–74002 y ambas posiciones, con como máximo un estado de interacción por episodio y matrices completas con cuatro continuaciones por temperatura. Se reportan KL, error del valor y pérdida de utilidad del argmax frente a ese crítico aproximado. No se eligen checkpoints con esos resultados: se evalúa el último ajuste fijado de antemano.

La evaluación final fija 304 duelos, semillas 75001–75008, ambas posiciones y rivales proxy τ0, proxy τ10 y MiniZero v3 congelado. Cada variante ordinaria juega 48 condiciones comunes: v3, respuesta anterior fija/adaptativa y candidata fija/adaptativa. Los dos diagnósticos oracle juegan 32 condiciones cada uno, solo contra proxies con temperatura verdadera definida. Se prohíbe búsqueda y entrenamiento durante la evaluación. Se mantiene la candidata separada del rival jugable.

La comparación principal empareja condiciones de candidata adaptativa frente a respuesta anterior adaptativa y frente a v3. La puntuación es victoria=1, empate=0.5 y derrota=0. Los intervalos exploratorios remuestrean las ocho semillas como grupos (10,000 repeticiones, semilla de análisis 95), manteniendo dentro de cada grupo posiciones y rivales. Ocho grupos son pocos para sostener una conclusión general. La variante fija ayuda a detectar regresiones y oracle aporta un diagnóstico con información privilegiada.

El ensayo cambia asignación, mezcla de datos, anclaje, tasa y cantidad de ajustes conjuntamente; no aísla causalmente cada componente. El proxy, la inferencia de temperatura y el crítico continúan siendo aproximados. El algoritmo consulta políticas durante continuaciones físicas; todavía no es el MCTS completo de AlphaZero ni una reproducción de Albatross.

```sh
python3 training/minizero/collect_focused.py --source results/albatross-focused-training-v1 --output training/minizero/albatross-focused-training-v1
```

El recolector verifica las matrices de precisión mixta, el softmax completo, los pesos congelados, la separación por semillas y los 304 duelos emparejados antes de generar el informe.

### Resultado del refinamiento y entrenamiento

La corrida terminó en 552.4 segundos (9.2 minutos), con los 12 episodios de refinamiento y cuatro de validación aceptados. Se reforzaron 93 de 336 filas propias de 21 estados. Las características coincidieron con el caché; hubo 21,120 ramas nuevas y 18,608 comprobaciones del prefijo común, sin fallos ni presupuestos agotados. Las filas reforzadas usaron 11,904 ramas nuevas frente a 43,008 para reforzar todas uniformemente.

En los cuatro estados nuevos, la KL de política bajó de 0.318811 a 0.070631, pero el MSE del valor subió de 0.002125 a 0.006345. El regret del argmax permaneció en 0.027840 y ambas redes eligieron la misma acción entre temperaturas en estos cuatro estados. Aprender mejor la distribución objetivo no produjo una mejora en esas decisiones preferidas.

En 48 condiciones comunes, la candidata adaptativa obtuvo 15 victorias / 16 derrotas / 17 empates, frente a 19 / 11 / 18 de la respuesta anterior adaptativa y 20 / 9 / 19 de MiniZero v3. Mejoró frente a la anterior en siete duelos, empeoró en 13 e igualó en 28. La diferencia media de puntuación fue −0.09375, con intervalo bootstrap exploratorio por semilla [−0.21875, +0.04167]. La muestra es pequeña y no respalda promover la candidata. La configuración fija también retrocedió: 15 / 22 / 11 frente a 19 / 11 / 18.

La adaptación de la candidata superó su propia configuración fija en esta muestra, pero el intervalo exploratorio incluye cero y ambas quedaron por debajo de la referencia anterior. Oracle no aportó una mejora sobre la respuesta anterior oracle. El resultado sugiere ampliar la diversidad de estados, revisar la relación entre utilidad aproximada y resultado de combate, y separar el aprendizaje de política y valor en una intervención posterior controlada. Añadir ajustes o capas no queda justificado por esta corrida.

[Informe completo, comparaciones emparejadas y pesos congelados](../training/minizero/albatross-focused-training-v1/RESULTADOS.md). La candidata permanece separada del modelo jugable; no se modificaron los pesos de referencia.

## Ampliación de situaciones con receta de entrenamiento fija

Menú **GangFight → Entrenamiento → Ampliar situaciones y entrenar Albatross**. Después de la regresión de la candidata focalizada, la siguiente intervención amplía el banco de estados manteniendo arquitectura, número de actualizaciones, tasa y anclaje. El punto inicial vuelve a ser la respuesta de `albatross-continuation-v2`; la candidata rechazada se conserva únicamente como comparador congelado.

Se fijan 16 episodios nuevos de entrenamiento, semillas 76001–76008 y ambas posiciones. Cuatro perfiles generan trayectorias: ataque/salto, agarre/carga, retirada/recuperación/regreso al centro, y política congelada MiniZero v3. Cada perfil de entrenamiento aparece contra proxy τ0 y τ10 en ambas posiciones, sobre semillas distintas. El recolector conserva como máximo dos estados por episodio, separados al menos dos segundos y con señales de proximidad, borde, agarre o recuperación. No modifica poses artificialmente ni relaja comprobaciones de replay.

El tercer perfil permite recuperar el KO sin ordenar ataques, se dirige al centro cuando se encuentra a menos de 1.5 m del borde y alterna retirada, salto, golpe, agarre y giro cuando está más alejado. El cuarto usa la política v3 para generar estados de una conducta aprendida. Los perfiles se activan exclusivamente en la recolección diagnóstica; no se sustituyen los controles humanos ni el rival del juego.

Cada estado nuevo aporta un control de macro sostenida y matrices de continuación completas 16×16 para τ0 y τ10, con cuatro muestras por temperatura/celda y horizonte 1.2 s. Se conservan las muestras individuales; se promedian utilidades antes de resolver el objetivo softmax. Cada estado requiere 2,304 ramas físicas y 2,048 comprobaciones del prefijo. Un episodio con cualquier fallo o presupuesto agotado no exporta objetivos. Se exige al menos 16 estados nuevos de entrenamiento, tres perfiles representados y seis de validación para iniciar el ajuste.

Los 21 estados anteriores forman un banco separado. Cada actualización elige banco anterior/nuevo con probabilidad 0.5 y un estado uniforme dentro de ese banco. Una de cada cuatro actualizaciones imita al padre a τ5; el resto aprende los objetivos de búsqueda a τ0/τ10. Se mantienen 8,192 actualizaciones a tasa 0.003 y 705 parámetros; el contador de episodios jugados permanece en 24. La ponderación por banco cambia junto con los datos y no se atribuye causalmente un resultado solo a la cantidad de estados. El banco anterior conserva su precisión mixta de cuatro/ocho muestras y el nuevo tiene cuatro en todas las filas.

Ocho episodios de validación, semillas 77001–77004 y ambas posiciones, reservan hasta ocho estados físicos con los cuatro perfiles. La validación tiene una temperatura real por perfil y no cubre todo el cruce perfil/temperatura, a diferencia del entrenamiento. No se usa para elegir checkpoints ni retocar hiperparámetros. Sus dos posiciones comparten semilla, y varios estados de un episodio tampoco son observaciones independientes.

La evaluación fija 352 duelos, semillas 78001–78008, ambas posiciones y rivales proxy τ0/τ10 y v3 congelado. Añade la candidata focalizada en modo adaptativo a las variantes anteriores, padre fijo/adaptativo/oracle y candidata nueva fija/adaptativa/oracle. Cada variante ordinaria juega las mismas 48 condiciones; oracle juega 32, excluyendo el rival v3 de temperatura desconocida. Los modelos permanecen congelados durante los duelos y no se realiza búsqueda. Las comparaciones principales son candidata adaptativa frente al padre adaptativo y a v3; los intervalos exploratorios remuestrean por semilla, conservando juntos posiciones y rivales.

Se reporta la cobertura física real por perfil y tipo de estado, además de KL, MSE del valor, regret del argmax y resultados emparejados. Más perfiles no garantizan más agarres o recuperaciones; las etiquetas siguen dependiendo de un crítico aproximado y de continuaciones con padre/proxy congelados. La ampliación no implementa un árbol MCTS completo ni aumenta capas. No se promueven pesos automáticamente.

```sh
python3 training/minizero/prepare_expanded.py
python3 training/minizero/collect_expanded.py --source results/albatross-expanded-training-v1 --output training/minizero/albatross-expanded-training-v1
```

Los calendarios y el protocolo se fijan antes de iniciar la recolección y se conservan con sus hashes. El recolector comprueba procedencia, precisión uniforme de las matrices nuevas, controles pareados, separación de semillas y los 352 duelos antes de generar el informe.

### Resultado de la ampliación

Se aceptaron los 16 episodios de recolección de entrenamiento y los ocho de validación, sin fallos ni agotamientos de presupuesto. Se obtuvieron 28 estados nuevos de entrenamiento sobre las ocho semillas previstas y ambas posiciones: seis del perfil de ataque, siete de agarre/carga, siete de retirada/regreso al centro y ocho de v3. Las categorías físicas superpuestas incluyen 25 estados cercanos, 11 de borde, siete con agarres y diez con señal de recuperación. El banco de entrenamiento pasó de 21 a 49 estados.

Los ocho estados nuevos de validación representan los cuatro perfiles (dos por perfil) y cuatro semillas. Incluyen siete estados cercanos, uno de borde, dos con agarres y cuatro con señal de recuperación. Se ejecutaron 82,944 ramas físicas nuevas y 73,728 comprobaciones del prefijo. La corrida completa, con entrenamiento y 352 duelos, duró 1,920.8 segundos (32 minutos) en el M3.

La candidata conserva la arquitectura y recibe las mismas 8,192 actualizaciones a tasa 0.003, con anclaje al padre cada cuarta actualización. En validación, la KL de política mejora de 0.269589 a 0.073231 y el regret del argmax de 0.041754 a 0.035836; el MSE del valor empeora de 0.007605 a 0.029415. Los objetivos de búsqueda cambian de mejor acción entre temperaturas en tres de los ocho estados; la candidata no lo hace en ninguno. Es una mejora del ajuste de probabilidades con límites claros en decisiones condicionales y predicción del valor.

| Variante adaptativa o referencia | Victorias | Derrotas | Empates |
|---|---:|---:|---:|
| Padre | 19 | 16 | 13 |
| Candidata focalizada anterior | 20 | 15 | 13 |
| Candidata con datos ampliados | 18 | 17 | 13 |
| MiniZero v3 | 22 | 12 | 14 |

Todos los modelos de la tabla jugaron las mismas 48 condiciones nuevas. La diferencia emparejada de puntuación de la nueva candidata frente al padre fue −0.02083, con intervalo bootstrap exploratorio por semilla [−0.11458, +0.08333]. Frente a v3 fue −0.09375, intervalo [−0.17708, −0.01042]. Hay solo ocho grupos de entorno, múltiples comparaciones y una única semilla de ajuste; no se demuestra superioridad general ni se promueve la candidata.

La ampliación aporta estados diversos, pero no resuelve por sí sola el rendimiento. El deterioro del valor merece una intervención controlada que estudie por separado el ajuste de política y valor. Estos resultados no identifican una causa única: cambiaron los datos y la ponderación entre bancos, mientras las etiquetas siguen usando un crítico aproximado y continuaciones del padre. Los totales de otras corridas no son comparables directamente porque usaron otras semillas.

[Informe completo, cobertura, muestras y pesos](../training/minizero/albatross-expanded-training-v1/RESULTADOS.md).

## Selección explícita por validation y test reservado

La siguiente corrida conserva los 49 estados de train y la receta de ajuste, pero guarda checkpoints en 0, 512, 1,024, 2,048, 4,096, 6,144 y 8,192 actualizaciones. Se escoge por puntuación de combate en validation, con semillas nuevas 79001–79008 y 48 condiciones comunes por checkpoint; el desempate favorece menos actualizaciones. Los ocho estados físicos de validación 770xx siguen siendo diagnóstico anterior y no seleccionan aquí.

Ganó el checkpoint0 con 19 victorias / diez derrotas / 19 empates, puntuación 0.59375. El mejor actualizado fue el de 1,024 ajustes, con puntuación 0.55208. Conservar el padre es una salida válida del procedimiento: se incluye antes de evaluar, no como una sustitución decidida después de ver test.

La elección y los pesos se guardan con hashes antes del primer duelo de test. El test fija semillas 80001–80016, ambas posiciones y los mismos tres rivales, y evalúa exclusivamente el elegido, el padre y v3. No se prueban todos los checkpoints en test ni se cambia el ganador por ese resultado. Como ganó checkpoint0, elegido y padre son el mismo modelo; sus filas separadas constituyen una repetición de control.

El checkpoint final8192 reproduce exactamente el hash del ensayo ampliado; la nueva selección no cambia la receta de entrenamiento. Los registros anteriores ya inspeccionados cuentan como desarrollo, y las semillas de test de esta nueva corrida deben reemplazarse si sus resultados orientan otra mejora.

[Protocolo para el commit](Seleccion_Train_Validation_Test.md) · [Resultados de validación y test independiente](../training/minizero/albatross-validation-selection-v1/RESULTADOS.md).

El test final del elegido dio 34 victorias / 31 derrotas / 31 empates en 96 condiciones, puntuación 0.515625. La repetición del padre coincidió en todos los resultados. v3 obtuvo 41 / 20 / 35, puntuación 0.609375, pero no participa en una nueva elección basada en test. El criterio de validation conserva checkpoint0; todos los pesos y las referencias anteriores se mantienen.
