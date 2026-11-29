# MiniZero: por qué usamos un AlphaZero adaptado como benchmark

## Propósito y decisión

GangFight necesita una referencia reproducible para estudiar si planificar antes de actuar mejora las decisiones frente a una política que responde directamente al estado. MiniZero v1 combina una red pequeña de política y valor, búsqueda y aprendizaje mediante autojuego. El objetivo es medir la contribución de la búsqueda y su costo, y conservar un punto de comparación para futuras políticas PPO y otros agentes.

No es el programa ni los pesos de DeepMind. Es una implementación local inspirada en AlphaZero, adaptada a acciones simultáneas y a un entorno físico. No se espera ni se afirma rendimiento superhumano. Elegimos una red pequeña y un presupuesto explícito para poder repetir el experimento en CPU, también en un Mac Apple Silicon con memoria limitada.

**Estado de esta entrega:** integración comprobada dentro de PhysX y matriz de **480 rondas reales completada en Play del Editor**, con pesos congelados. Se conservan por separado las 480 rondas del modelo simplificado. El jugador macOS se compiló correctamente, pero su arranque desde esta sesión se abortó en el registro de pantalla de macOS; por eso los resultados reales se etiquetan `unity-editor-physx-v1`, no como ejecución del jugador independiente. Véase [el informe de física real](../training/minizero/measured-unity-editor-v1/RESULTADOS.md).

## Qué conserva de AlphaZero

La red recibe un estado y produce dos salidas: una distribución de acciones (política) y un valor entre −1 y +1 (resultado esperado desde la perspectiva del jugador). La búsqueda usa la política como prior y el valor para evaluar hojas. Las frecuencias de visita de la raíz son objetivos de entrenamiento de la política; el resultado final del episodio es el objetivo de valor.

El entrenamiento juega ambos lados contra la misma versión de la red. Durante cada episodio los pesos permanecen congelados y se añade ruido Dirichlet(0,3) a los priors de la raíz, mezclado al 25 %, para explorar. Al acabar se guardan muestras de ambos jugadores con resultados opuestos; se realizan 64 actualizaciones SGD sobre un buffer de las 8192 muestras más recientes. La pérdida suma entropía cruzada de política y error cuadrático de valor, con regularización L2 y recorte de gradiente. No se usan ejemplos humanos ni un bot como profesor.

El presupuesto de entrenamiento inicial es 256 episodios, semilla 41, 16 simulaciones por búsqueda y profundidad máxima 8. El archivo de pesos `Seed41.txt` contiene esquema, dimensiones, semilla y cantidad de episodios. No hay selección de un «mejor» checkpoint usando las semillas de evaluación: se congela el último modelo. No se conserva un optimizador ni se ofrece reanudación de entrenamiento en v1; una corrida nueva comienza desde su semilla.

## Adaptaciones y límites que debemos declarar

| Aspecto | Implementación v1 | Consecuencia para interpretar resultados |
|---|---|---|
| Acciones simultáneas | PUCT desacoplado: cada lado selecciona su acción desde el mismo nodo; el hijo representa la pareja de acciones | No hay turnos artificiales que permitan ver la acción actual del rival. Tampoco se garantiza equilibrio de Nash ni equivalencia con AlphaZero original. |
| Modelo del futuro | Modelo planar determinista escrito en C#, usado tanto al entrenar como al buscar | No copia PhysX. Sus parámetros son supuestos iniciales, no calibraciones medidas. |
| Estado reducido | 24 características: posiciones y velocidades planas, aturdimiento, KO, agarre, indicador aéreo, separación, bordes, tamaño y tiempo | Usa un subconjunto del estado disponible; no consulta movimientos futuros. No tiene las 526 observaciones V4 completas. |
| Acciones reducidas | 16 macros de 0,20 s: quieto, ocho direcciones, salto hacia el rival, puño, patada, agarre, llevar hacia fuera, retirada y giro/suelta | La intención cambia a 5 Hz; se traduce a los comandos existentes a 25 Hz. Los puños pulsan y sueltan; el agarre supera el umbral de 0,16 s. |
| Red | MLP 24 → 16 tanh → política softmax de 16 acciones y valor tanh | Es pequeña y entrenada desde cero. V1 no utiliza CNN, LSTM, PPO ni ONNX para MiniZero. |
| Victoria | En el modelo: salir del cuadrado pierde, doble salida empata, límite 30 s puntúa 0 | La eliminación real de Unity depende de la altura de caída; no es exactamente la misma dinámica. |
| Rivales de búsqueda | La búsqueda presupone una copia de la propia red para el otro jugador | No conoce la política real del bot ni anticipa los controles del humano. La discrepancia afecta a la transferencia. |

El modelo no reproduce articulaciones, orientación del tronco, contactos exactos, tiempos detallados de preparación/impacto/recuperación, ambas manos como restricciones físicas independientes, aumento progresivo de duración de KO, vuelo vertical, levantamiento completo ni la inercia real del lanzamiento. El indicador aéreo y el agarre son aproximaciones. Por ello una búsqueda más extensa puede explotar errores del modelo en vez de mejorar en Unity.

Los modos jugables permiten ver al rival en una arena con bloque o ventilador, pero están fuera del dominio base. La evaluación formal v1 exige **1v1 y ventilador 0**, sin bloque de práctica. No se admite FFA. La integración no cambia el contrato PPO V4, los ocho controles originales ni el formato V3 de repeticiones: las macros producen `FighterCommand` ordinarios.

## Qué comparamos y qué podemos concluir

La comparación principal es **la misma red congelada con y sin búsqueda**, contra los mismos rivales y posiciones iniciales. El tercer control es selección uniforme entre las mismas 16 macros, no pulsaciones arbitrarias a 25 Hz. Esto permite separar aprendizaje y planificación sin atribuir una ventaja a un repertorio de movimientos distinto.

| Rol de Unity | Decisión | Uso |
|---|---|---|
| `minizero-random` | Macro uniforme con semilla | Control de acciones/reloj de decisión |
| `minizero-policy` | Argmax de la política aprendida; cero simulaciones | Ablación sin búsqueda |
| `minizero` | Argmax de visitas PUCT; 32 simulaciones por defecto | Sistema con búsqueda |
| `passive`, `random`, `chase`, `edge` | Bots existentes de Unity | Rivales comunes de evaluación |
| `model:Champion` | Política PPO V4 exportada por otro experimento | Comparación futura de sistemas; requiere importar el modelo |

PPO ve 526 valores y decide a 25 Hz; MiniZero ve 24 y compromete macros a 5 Hz. Enfrentarlos produce una comparación práctica de sistemas, **no una conclusión aislada de superioridad del algoritmo**. Para una comparación causal entre algoritmos se necesitará igualar observaciones, repertorio, frecuencia y presupuesto de entrenamiento. El enfrentamiento directo es adicional a evaluar cada uno contra rivales comunes.

## Protocolo para comparaciones futuras

1. Congelar código, pesos y configuración antes de medir. Guardar hashes del modelo realmente embebido, fuentes y compilación. Usar identificadores nuevos para cada corrida; no sobrescribir resultados anteriores.
2. Reservar las semillas 9001 en adelante para evaluación. Entrenar con otras semillas; para informes sólidos repetir entrenamiento con al menos tres semillas y ampliar los 20 pares iniciales. Si se ajustan parámetros mirando este conjunto, pasa a ser validación y hay que reservar otro conjunto de prueba.
3. Medir 40 rondas **por celda**, 20 semillas con dos posiciones iniciales intercambiadas, cuatro rivales y tres métodos: 480 rondas por matriz. Todos usan la misma arena, ventilador 0, límite 30 s y un proceso por vez. El barrido futuro de presupuestos 16/32/64 debe mantener el mismo modelo.
4. Informar victorias, derrotas, empates y tiempos agotados por separado en Unity; nunca excluir los tiempos agotados para inflar la tasa de victoria. Registrar expulsiones propias sin crédito del rival y eventos de combate. En el modelo simplificado se agrupan doble salida y tiempo agotado; el CSV conserva resultado 0 y duración.
5. Medir costo medio y máximo por decisión macro y decisiones que superen 200 ms, además del tiempo total del experimento. El presupuesto fijo de nodos no garantiza un límite de latencia; v1 no implementa un corte de emergencia por reloj. Los 200 ms son el período de la macro, no el intervalo de controles de 40 ms.
6. Tratar los dos asientos de una semilla como un par, no como muestras independientes. El informe del modelo incluye bootstrap por semilla del score (victoria 1, empate/tiempo 0,5, derrota 0). Los intervalos Wilson existentes de Unity se conservan como descriptivos; para inferencia usar los archivos por ronda y un análisis pareado.
7. Separar los resultados `surrogate-v1`, `unity-editor-physx-v1` y `unity-physx-v1`. Una mejora dentro del modelo solo prueba mejora en ese modelo. Para demostrar transferencia hay que ejecutar la matriz en Unity.

## Resultados iniciales y limitaciones observadas

Se incluyen las 256 filas del entrenamiento y las 480 rondas de evaluación simplificada, con pesos congelados, semilla 9001 y 32 simulaciones. Véase [RESULTADOS.md](../training/minizero/measured-surrogate/RESULTADOS.md), los CSV y `summary.json` en esa carpeta.

En esa corrida, red y búsqueda vencen 29/40 veces al rival aleatorio simplificado. Ninguna vence al perseguidor ni al bot de borde. Contra borde, las derrotas pasan de 23/40 sin búsqueda a 15/40 con búsqueda, principalmente sustituidas por resultados sin victoria. Esto es una observación exploratoria del modelo, **no evidencia de superioridad en GangFight**. El entrenamiento inicial tiende a sobrevivir o agotar el tiempo y no aprende consistentemente a expulsar rivales. La búsqueda cuesta más tiempo de CPU; no se afirma que ese costo esté justificado por una mejor tasa de victoria.

Este checkpoint es una referencia inicial débil, útil para detectar regresiones y estudiar el costo de planificación, no un techo de rendimiento. Sus límites quedan versionados para que el benchmark no cambie silenciosamente con futuras mejoras.

## Medición completada dentro de Unity

La matriz real se ejecutó con Unity 6000.3.18f1 y CPU Apple M3, en una escena temporal vacía y **dentro de Play**, para que PhysX entregara los callbacks reales de colisión. El bucle utiliza `Arena`, `Fighter`, reglas y contactos del juego; avanza pasos de 0,02 s sin renderizar. No usa el modelo planar para resolver la partida: ese modelo solo se usa dentro de la búsqueda. Se conservó la escena original y se restauró al terminar. El lote de simulación tardó 24,7 segundos, excluyendo compilación y preparación del Editor; no es una medición de FPS.

Cada método jugó 160 rondas: 40 por rival, con semillas 9001–9020 y ambos asientos. Las macros aleatorias obtuvieron 54 victorias; la red sola, 50; la búsqueda, 49. En particular, ambas redes ganaron 40/40 contra random, pero contra chase la red sola ganó 10/40 y la búsqueda 6/40; contra edge ganaron 0/40 y 3/40 respectivamente. Contra passive ambas agotaron las 40 rondas.

La red sola eligió quedarse quieta el 99,5 % de las decisiones y la búsqueda el 98,0 %. Ninguna registró impactos de ataques propios. Por ello, ganar a random refleja en buena parte supervivencia frente a un rival que se cae, y no una política de combate aprendida satisfactoria. Los intervalos pareados del informe son exploratorios: el lote no demuestra una mejora consistente por añadir búsqueda.

**Conclusión para futuras comparaciones:** conservar v1 como referencia débil y reproducible, no como oponente fuerte. El siguiente entrenamiento debe mejorar la adquisición de conductas ofensivas y la correspondencia del modelo con PhysX, y evaluarse con semillas nuevas. No se reentrenó ni seleccionó otro checkpoint para mejorar este resultado después de medirlo.

Los resúmenes por ronda, latencias individuales, histogramas de acciones, configuración, pesos y hashes se guardan en `training/minizero/measured-unity-editor-v1/` para el commit. Los eventos crudos de 480 rondas (unos 7,7 MB) permanecen en `results/minizero-unity-editor-v1/`, excluido por el `.gitignore` del proyecto.

## Cómo jugar y cómo repetirlo

Después de que Unity importe los archivos, abre `Play.unity` y pulsa Play. Con dos luchadores aparecerán **MiniZero*** y **Red sola*** junto a Muñeco/Bot. El asterisco indica el carácter experimental. No necesitas volver a descargar el Editor ni instalar Python ML-Agents para este rival. Al seleccionar un rival se reinicia la ronda y se descartan las macros pendientes.

### Comprobar el núcleo sin arrancar Unity

Desde la raíz del repositorio:

```sh
python3 training/minizero/run.py check
python3 -m unittest discover -s tests
```

El lanzador usa .NET 8 si está instalado; en este Mac también puede usar el compilador y Mono incluidos en Unity. `UNITY_EDITOR`, si se necesita, debe apuntar al ejecutable `Unity.app/Contents/MacOS/Unity`. Las comprobaciones incluyen contrato del modelo, serialización exacta, gradiente, simetría de transición, doble caída, presupuesto de visitas, búsqueda determinista, pesos congelados y pulsar/soltar macros.

### Entrenar una referencia nueva y medirla en el modelo

```sh
python3 training/minizero/run.py train --games 256 --simulations 16 --seed 42 \
  --model training/minizero/Seed42.txt > training/minizero/training-seed42.csv
python3 training/minizero/run.py evaluate --model training/minizero/Seed42.txt \
  --rounds 40 --simulations 32 --seed 9001 --output training/minizero/medicion-seed42
python3 training/minizero/report.py training/minizero/medicion-seed42
```

La red desplegada se carga de `Assets/GangFight/Resources/Policies/MiniZero/Seed41.txt`. Para cambiar la referencia hay que copiar conscientemente los pesos elegidos a ese archivo, documentar el cambio y reconstruir el jugador. No se cambia automáticamente el modelo activo después de entrenar.

### Comprobar física y medir dentro de Unity

Con el Editor fuera de Play: **GangFight → Pruebas → MiniZero en fisica real**. Crea un duelo temporal, ejecuta dos segundos físicos y exige comandos y telemetría. Es una prueba de integración, no una evaluación de fuerza. El método para batch es `GangFight.Editor.MiniZeroChecks.Run`.

Compila un jugador actualizado con **GangFight → Compilar → macOS**. Después:

```sh
python3 training/minizero/benchmark_unity.py \
  --player builds/macOS/GangFight.app/Contents/MacOS/GangFight \
  --rounds 40 --simulations 32 --seed 9001 --output results/minizero-unity-v1
```

El evaluador se detiene si la compilación no genera eventos MiniZero o si su hash de pesos no coincide con el archivo indicado. Un `matrix.json` válido solo se escribe al completar las doce celdas. Los errores y resultados parciales permanecen en su carpeta para diagnóstico.

Como alternativa nativa, fuera de Play abre **GangFight → Pruebas → Medir MiniZero 480 rondas**. Entra en Play sobre una escena temporal sin el controlador de partida, procesa una ronda por actualización y vuelve a la escena original al finalizar. El menú **Detener medicion MiniZero** conserva resultados parciales. Se rechaza ejecutar el lote si hay luchadores activos o si ya existe la carpeta de resultados. Para iniciar otra corrida hay que conservar/mover conscientemente la anterior.

Después de ver `MINIZERO_EDITOR_BENCHMARK_OK`:

```sh
python3 training/minizero/collect_editor.py results/minizero-unity-editor-v1 \
  --archive training/minizero/otra-medicion-editor
python3 training/minizero/report_unity.py training/minizero/otra-medicion-editor
```

El colector exige las 480 terminaciones, los presupuestos correctos y el mismo hash de pesos en todas las rondas. El informe archivado se regenera con los resúmenes y la telemetría incluidos, sin necesitar los eventos crudos.

Para un solo enfrentamiento o compararlo con PPO:

```sh
python3 training/evaluation/evaluate.py \
  --player builds/macOS/GangFight.app/Contents/MacOS/GangFight \
  --roles minizero,edge --rounds 40 --seed 9001 --zero-simulations 32 \
  --fan 0 --timeout 30 --output results/minizero-vs-edge
```

Sustituir `edge` por `model:Champion` requiere un modelo V4 ya importado y una recompilación. La matriz automatizada de v1 solo incluye los cuatro bots comunes.

## Criterios para la siguiente versión

Antes de ampliar la red: medir transferencia real y verificar el tiempo de decisión. Después, calibrar el modelo con transiciones de entrenamiento de Unity, o sustituirlo por un sistema de snapshots/restauración **validado** que incluya cuerpos, articulaciones, contactos, agarres, fases de ataque y aleatoriedad. Una dinámica aprendida sería una línea diferente inspirada en MuZero, y debe nombrarse y evaluarse como tal. Cualquier cambio en estado, acciones o dinámica requiere nuevo identificador de modelo y una referencia congelada nueva; se conserva v1.

## Fuentes y autoría

- Silver et al., *A general reinforcement learning algorithm that masters chess, shogi, and Go through self-play*, Science (2018): [artículo original](https://doi.org/10.1126/science.aar6404)
- Google DeepMind, explicación de red, MCTS y autojuego: [explicación de DeepMind](https://deepmind.google/blog/alphazero-shedding-new-light-on-chess-shogi-and-go/)
- La dinámica reducida, las macros, el PUCT desacoplado y este protocolo son decisiones de este proyecto; no se atribuyen a DeepMind ni se presentan como una reproducción exacta del artículo.

## Extensión v2 con experiencia real

El calentamiento v2 aprende directamente de PhysX mediante Monte Carlo actor-critic, sin búsqueda durante el entrenamiento. Se conserva como una variante distinta del benchmark AlphaZero adaptado v1, no como prueba de que el método AlphaZero ya haya mejorado. Consulta [método y resultados](MiniZero_v2_entrenamiento.md). La futura comparación deberá separar mejoras de la red, del modelo de transición y de la búsqueda.

## Extensión v3 con rivales variados

La [v3](MiniZero_v3_rivales_variados.md) añade tres continuaciones de entrenamiento, rivales heurísticos e históricos congelados, selección de checkpoints por validación y una prueba final con semillas separadas. Incorpora métricas de agarres y caídas. Sigue siendo un control actor-critic sin búsqueda durante el aprendizaje; no debe presentarse como autojuego AlphaZero completo.
