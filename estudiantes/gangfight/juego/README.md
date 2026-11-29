# GangFight

Combate físico en una plataforma para jugar con teclado o mando y entrenar agentes de IA. El juego resuelve la locomoción y las articulaciones. La política decide qué controles usar para quedar como última participante en la arena.

## Preparar una máquina nueva

```sh
git clone https://github.com/ozycepeda/GangFight.git
cd GangFight
```

Instala Unity Hub y el Editor **6000.3.18f1**, añade esta carpeta como proyecto y espera a que Unity restaure los paquetes. Para entrenar en Apple Silicon, instala `uv` y reconstruye el entorno Python con las versiones probadas:

```sh
uv venv --python 3.10 .venv
uv pip sync --python .venv/bin/python training/benchmarks/native-lock.txt
```

Compila el jugador de entrenamiento desde el menú de Unity antes de ejecutar los comandos de entrenamiento. El repositorio incluye el código, escenas, configuración, pruebas y una copia de los resultados de IA guardados al 25 de noviembre de 2026; consulta [el inventario de resultados](results/README.md). Las compilaciones, cachés de Unity y entornos locales se generan en cada máquina.

## Jugar

Añade esta carpeta como proyecto en Unity Hub con Unity **6000.3.18f1** y abre **GangFight → Abrir arena jugable**. También puedes abrir directamente [Play.unity](Assets/GangFight/Scenes/Play.unity). Pulsa **▶ Play** en la barra superior y haz clic dentro de la pestaña **Game**. La plataforma y los luchadores aparecen al iniciar la partida. La escena comparte el mismo generador de arena y luchadores que el simulador de entrenamiento.

| Teclas | Acción |
|---|---|
| W / A / S / D | Arriba / izquierda / abajo / derecha |
| Espacio | Saltar |
| J / L | Tocar y soltar para golpear con la izquierda / derecha. Mantener para agarrar. |
| I | Alzar los brazos por encima de la cabeza mientras mantienes la tecla |
| K | Lanzar el cuerpo hacia delante para dar un cabezazo |
| , | Patear |
| R | Reiniciar la ronda |

### Jugar con mando

Conecta el mando por Bluetooth o USB antes de pulsar Play y enfoca la pestaña **Game**. Los botones se indican según la distribución Xbox:

| Mando | Acción |
|---|---|
| Joystick izquierdo | Moverse por la arena en ocho direcciones |
| A | Saltar |
| X | Patada |
| LT / RT | Mano izquierda / derecha: tocar y soltar para pegar; mantener para agarrar |
| B (mantener) | Giro continuo para lanzar |
| Y | Alzar los brazos |
| RB | Cabezazo |
| Start / Menú | Reiniciar la ronda |

Para lanzar, mantén uno o ambos gatillos, mantén **B** y suelta los gatillos durante el giro. B recorre las ocho direcciones de movimiento en sentido horario; produce un pequeño recorrido circular con el mismo giro físico que se usa al cambiar de dirección. Al soltar B recuperas el movimiento con el joystick. En teclado también puedes mantener **E** para girar.

El mando y el teclado controlan al mismo luchador. La zona muerta evita movimiento por pequeñas desviaciones del joystick. Al reiniciar la ronda o sufrir un KO, suelta los botones y gatillos antes de volver a usarlos. La franja inferior muestra los controles del mando cuando Unity lo detecta. Los mandos HID genéricos que Unity identifica únicamente como joystick necesitan un mapeo específico.

El proyecto incorpora **Input System 1.17.0** y mantiene ambos sistemas de entrada activos. Unity descargará el paquete al abrir el proyecto; si estaba abierto durante el cambio, ciérralo y vuelve a abrirlo. Los controles conservan las ocho ramas de acciones de IA y las grabaciones V3: el giro se transforma en la misma secuencia de direcciones que puede ejecutar un agente.

La comprobación **GangFight → Pruebas → Controles de mando** usa un mando virtual para revisar botones, toques rápidos, agarres independientes, zona muerta, giro, reinicio y desconexión. Desde un Editor funcional también se ejecuta con `-batchmode -nographics -quit -projectPath "$PWD" -executeMethod GangFight.Editor.ControllerChecks.Run -logFile -`; debe imprimir `GANGFIGHT_CONTROLLER_OK`. Después comprueba el movimiento, los ataques y los lanzamientos con tu mando físico en Play.

El selector del primer rival permite jugar contra el muñeco o contra un bot. Para jugar con hasta tres rivales, inicia el ejecutable con `--gf-opponents edge,chase,passive`. Si importas una política de observaciones V4 como `Assets/GangFight/Resources/Policies/V4/Champion.onnx`, aparece la opción **Modelo**.

Mantén J y L para elevar al rival o al bloque de la arena tomándolo con ambas manos. WASD también orienta al luchador mientras lleva una presa. Para lanzarla, cambia de dirección con rapidez y suelta la última mano durante el giro. El multiplicador inicial es **1,2** sobre la velocidad que la presa lleva en la dirección tangencial del giro. Inicia el ejecutable con `--gf-throw-multiplier 1` para usar la suelta por inercia natural. En el Editor, el valor inicial se ajusta en `RunOptions.DefaultThrowMultiplier`.

La arena cuadrada mide aproximadamente **12,25 m por lado**. Cada luchador pesa 8,6 kg y sus piernas son un 30 % más cortas que en la revisión anterior. El giro responde más rápido y la carrera tiene un objetivo de 5,2 m/s. K da un cabezazo con más alcance e inclinación. En el aire, WASD orienta los ataques y la primera acción aérea aporta un impulso horizontal. Prueba una patada voladora con **D + Espacio + coma**.

La barra de cada luchador indica cuánto aturdimiento lleva acumulado. El primer KO de cada luchador dura 2 s. Cada KO siguiente suma 1 s y la cuenta vuelve a cero al empezar otra ronda. Cruzar el límite inferior elimina al luchador. Gana quien quede en la plataforma. Una caída simultánea de los últimos participantes produce un empate.

El menú **GangFight → Compilar** genera jugadores locales. Para macOS se configura ARM64. El destino Windows es x86-64. Instala el módulo de compilación correspondiente en Unity Hub.

## Albatross adaptado: aprender cómo juega el rival

Piloto de dos redes pequeñas: un proxy condicionado por temperatura inversa y una respuesta entrenada contra ese proxy congelado. Durante la evaluación, la variante adaptativa estima la temperatura a partir de las últimas acciones completas del rival. Se compara con la misma respuesta a temperatura fija y con MiniZero v3; los pesos originales se conservan.

[Método y diferencias con el artículo](docs/Albatross_adaptado.md) · [Resultados medidos](training/minizero/albatross-pilot-v1/RESULTADOS.md). Menú **GangFight → Entrenamiento → Entrenar y medir Albatross adaptado**. Es un benchmark experimental fuera de tiempo real; sus redes todavía no se añaden al rival jugable.

Para ampliar ese entrenamiento desde sus pesos congelados: **GangFight → Entrenamiento → Continuar Albatross 32 episodios**. Añade 16 intentos para cada red y evalúa 72 duelos con cuatro semillas nuevas por rival y ambas posiciones. Conserva el piloto anterior y la arquitectura; guarda la continuación en `results/albatross-continuation-v2`. El protocolo distingue los episodios heredados, los nuevos y los objetivos antiguos que se reutilizan.

La [continuación medida](training/minizero/albatross-continuation-v2/RESULTADOS.md) aceptó los 32 episodios y guardó 2,058 objetivos nuevos; cada red llegó a 24 episodios contando los ocho heredados. En esta matriz, v3 obtuvo 10 victorias, 8 derrotas y 6 empates; respuesta fija y adaptativa, 7/10/7 cada una. No se demostró mejora ni beneficio global de la adaptación, y estas redes no sustituyen al rival actual.

El [diagnóstico con temperatura verdadera](training/minizero/albatross-oracle-v1/RESULTADOS.md) evaluó los mismos pesos congelados en 96 duelos nuevos: fija 17/10/5, adaptativa 17/10/5 y oracle 18/10/4. Oracle cambió de acción frente a fija en 7/1,954 estados revisados; el resultado no respalda corregir solo el estimador. Menú **GangFight → Entrenamiento → Diagnosticar Albatross con temperatura verdadera**. Oracle es exclusivamente diagnóstico y no se incorpora al juego.

El [estudio corregido de objetivos completos](training/minizero/albatross-response-study-v2/RESULTADOS.md) reemplaza el subconjunto de cuatro acciones por 16×16 y enseña seis temperaturas en el mismo estado. Excluye raíces que alcanzan el corte temporal; la [primera corrida](training/minizero/albatross-response-study-v1/RESULTADOS.md) se conserva porque ocho de sus matrices estaban contaminadas por ese corte. La repetición guardó 24 matrices, 4,096 actualizaciones y 64 duelos nuevos. Mejoró KL, MSE de valor y utilidad argmax en validación, pero los objetivos siguieron recomendando la misma acción para τ1/τ8. Con temperatura verdadera la candidata obtuvo 9/5/2 frente a 7/4/5 de la anterior; con fija, 5/10/1 frente a 7/4/5. No se promueve. Menú **GangFight → Entrenamiento → Revisar objetivos y entrenar respuesta Albatross**, que ahora ejecuta la versión corregida.

La [auditoría de interacción y horizontes](training/minizero/albatross-contact-horizons-v1/RESULTADOS.md) recogió 22 estados cercanos, incluidos agarres, borde y recuperación, y comparó 0.4/1.2 s en las mismas 256 ramas por estado. Ambos horizontes aportaron solo un cambio robusto de acción en una semilla de entrenamiento; el criterio exigía dos semillas. Se guardaron 44 matrices y 5,632 pares simulados sin entrenar otra candidata. Menú **GangFight → Entrenamiento → Medir interacciones y horizontes Albatross**. Los guiones solo generan datos; no se incorporan al rival del juego.

La [comparación de continuaciones](training/minizero/albatross-replanning-v1/RESULTADOS.md) conserva la primera macro y permite que las redes congeladas vuelvan a decidir cada 0.2 s hasta 1.2 s. En los mismos siete estados de validación, los objetivos cambiaron de acción según el rival en 3/7 casos frente a 0/7 al sostener la macro. Se verificó el prefijo común en 10,752 ocasiones sin rechazos. Es una medición con una continuación muestreada por temperatura/par: requiere replicación antes de entrenar, no demuestra mayor fuerza. Menú **GangFight → Entrenamiento → Comparar continuaciones Albatross**.

La [repetición con cuatro muestras](training/minizero/albatross-replanning-replicated-v1/RESULTADOS.md) ejecutó 48,384 ramas en 19.2 minutos y conservó todas las muestras. De los tres cambios originales en la cohorte retenida, dos mantuvieron ventaja en el promedio de tres muestras nuevas y uno recibió respaldo en cada muestra por separado. La señal es parcial y todavía ruidosa; no se entrenó ni promovió una red. Menú **GangFight → Entrenamiento → Repetir continuaciones Albatross 4 muestras**. La cohorte reutilizada comprueba repetición, no nueva generalización.


La [destilación con refinamiento focalizado](training/minizero/albatross-focused-training-v1/RESULTADOS.md) reforzó 93 de 336 filas propias, conservó las 16 acciones en cada objetivo y entrenó una candidata con 8,192 actualizaciones y anclaje a la respuesta anterior. Se verificaron 21,120 ramas nuevas sin fallos y se midieron 304 duelos con ocho semillas nuevas. En las 48 condiciones comunes, la candidata adaptativa obtuvo 15 victorias / 16 derrotas / 17 empates; la anterior, 19 / 11 / 18; MiniZero v3, 20 / 9 / 19. Aunque la KL de política en cuatro estados nuevos bajó de 0.31881 a 0.07063, empeoró el MSE del valor y no mejoró el regret del argmax. Se conserva como experimento y no se promueve. Menú **GangFight → Entrenamiento → Refinar y entrenar respuesta Albatross**. El protocolo, los pesos, las muestras y la evaluación emparejada están guardados para revisión.


La [ampliación de situaciones](training/minizero/albatross-expanded-training-v1/RESULTADOS.md) añadió 28 estados nuevos con cuatro perfiles (atacar, agarrar/cargar, retirada/regreso al centro y política v3), para un total de 49 de entrenamiento, y reservó ocho nuevos de validación en cuatro semillas. Completó 82,944 ramas físicas y 352 duelos en 32 minutos, sin fallos. Con arquitectura y receta de ajuste conservadas, la candidata adaptativa obtuvo 18 victorias / 17 derrotas / 13 empates; el padre, 19 / 16 / 13; la candidata focalizada anterior, 20 / 15 / 13; v3, 22 / 12 / 14, todos sobre las mismas 48 condiciones nuevas. La KL y el regret del argmax mejoraron respecto al padre, pero empeoró el error del valor y no apareció adaptación de argmax en los ocho estados nuevos. No se promueve. Menú **GangFight → Entrenamiento → Ampliar situaciones y entrenar Albatross**. Se guardan ambos bancos, muestras, pesos y protocolo; comparar estos modelos dentro de esta corrida, pues las semillas cambian entre experimentos.


La [selección con train/validation/test separados](docs/Seleccion_Train_Validation_Test.md) guarda siete checkpoints y los compara solo en 336 duelos de validation (ocho semillas nuevas, 48 condiciones por checkpoint). Ganó el **checkpoint0**, conservando el padre: puntuación 0.59375 frente a 0.55208 del mejor actualizado (1,024 ajustes). Los pesos y la elección se sellan antes de los 288 duelos de test en otras 16 semillas; el test no cambia el ganador ni actualiza pesos. Se guardan todos los checkpoints, registros, calendarios y hashes. Menú **GangFight → Entrenamiento → Escoger Albatross con validation y medir test**. [Informe de selección y test](training/minizero/albatross-validation-selection-v1/RESULTADOS.md). En test, el elegido obtuvo 34 victorias / 31 derrotas / 31 empates en 96 condiciones; v3, 41 / 20 / 35. Esto se informa sin cambiar la elección. Las evaluaciones anteriores permanecen como desarrollo; un nuevo ajuste guiado por este test requerirá otras semillas para su evaluación final.

## MiniZero: red neuronal y planificación simultánea

El nuevo piloto conecta una red de política/valor (24 entradas, 16 neuronas ocultas, 689 parámetros) con búsqueda conjunta de corto alcance. Reconstruye el historial de controles en escenas PhysX aisladas, comprueba fidelidad y compara 16 pares de acciones. Una copia de v3 puede aprender las políticas recomendadas por esa búsqueda y los resultados de cuatro episodios de autojuego. Es un piloto de integración, con búsqueda matricial en la raíz; no es todavía MCTS completo ni Gumbel AlphaZero.

La ejecución cooperativa completó cuatro intentos de autojuego: tres válidos, un rechazo y 240 ejemplos usados. Se congeló el último checkpoint válido y se evaluó en 24 rondas: la candidata y v3 obtuvieron una victoria y once empates cada una. El ciclo funciona, pero no hay mejora de fuerza demostrada y siguen pendientes algunas reconstrucciones con agarres.

[Cómo funcionan la red, la búsqueda y el entrenamiento](docs/MiniZero_busqueda_y_red.md). [Resultados del piloto](training/minizero/planning-cooperative-evaluated/RESULTADOS.md). Menú **GangFight → Entrenamiento → Medir busqueda simultanea y piloto AlphaZero**. La búsqueda física es una referencia de entrenamiento fuera de tiempo real; no se añadió al rival interactivo ni se reemplazaron los pesos v3.

## MiniZero v3: rivales variados y selección por validación

La v3 continúa los pesos v2 en tres corridas de 768 episodios, alternando pasivo, perseguidor, bot de borde y v2 congelada. Se eligen checkpoints con validación separada y después se comparan las tres candidatas con v2 en 640 rondas finales. Registra caídas, agarres al rival, tiempo de sujeción y expulsiones posteriores, además de victorias e impactos. El método sigue siendo actor-critic; no usa objetivos MCTS ni una liga de autojuego dinámica.

En la prueba final, la seleccionada ganó 74/160 frente a 63/160 de v2 y cayó 38 frente a 46 veces. Frente al perseguidor mejoró de 8/40 a 18/40 victorias; frente al bot de borde retrocedió de 13/40 a 11/40. El intervalo de la diferencia global incluye cero y no mejoraron las expulsiones asociadas a agarres: sigue siendo una candidata experimental.

[Diseño y límites](docs/MiniZero_v3_rivales_variados.md) · [Resultados](training/minizero/physx-v3-mixed/RESULTADOS.md). Menú **GangFight → Entrenamiento → Entrenar MiniZero v3 con rivales variados**; botón de juego **V3 (red)***, rol `minizero-v3-policy`. Los pesos anteriores se conservan. La selección se decide antes de la prueba final: publicar la candidata por separado no implica que sea superior a v2.

## MiniZero v2: primera red entrenada en PhysX

La candidata **V2 (red)*** ya está disponible en Play para duelos. Se entrenó desde cero durante 512 episodios con física real y se evaluó en 120 rondas separadas: ganó 16/20 contra el pasivo normal y 8/20 contra el perseguidor, frente a 0/20 y 3/20 de la v1 en las mismas condiciones. Es un calentamiento actor-critic con recompensa auxiliar; aún no entrena con MCTS ni autojuego AlphaZero.

[Entrenamiento, método y límites](docs/MiniZero_v2_entrenamiento.md) · [Resultados completos](training/minizero/physx-v2-seed42/RESULTADOS.md). El menú **GangFight → Entrenamiento → Entrenar MiniZero v2 en fisica real** ejecuta la corrida; conserva los archivos existentes. Los pesos y botones v1 permanecen disponibles. La candidata usa el rol `minizero-v2-policy`.

## Minibenchmark AlphaZero adaptado (MiniZero v1)

Se incluye una red pequeña de política y valor entrenada en 256 episodios de autojuego, búsqueda PUCT para acciones simultáneas y un modelo planar simplificado del duelo. En Play, con dos luchadores, **MiniZero*** selecciona el rival con búsqueda y **Red sola*** la misma red sin búsqueda. Es una referencia experimental inicial; no es el AlphaZero de DeepMind ni una simulación exacta de PhysX.

El [documento de justificación y protocolo](docs/AlphaZero_adaptado_benchmark.md) explica por qué usamos esta referencia, las adaptaciones, los límites y los comandos para entrenar y evaluar. Se conservan por separado los [resultados del modelo simplificado](training/minizero/measured-surrogate/RESULTADOS.md) y las [480 rondas medidas con física real en Play del Editor](training/minizero/measured-unity-editor-v1/RESULTADOS.md). En la matriz real la red sola ganó 50/160 rondas, la búsqueda 49/160 y las macros aleatorias 54/160. Las redes eligieron principalmente quedarse quietas; esta versión es una referencia débil, no un campeón.

```sh
python3 training/minizero/run.py check
python3 training/minizero/benchmark_unity.py \
  --player builds/macOS/GangFight.app/Contents/MacOS/GangFight \
  --rounds 40 --simulations 32 --seed 9001 --output results/minizero-unity-v1
```

La matriz requiere compilar un jugador actualizado. Compara macros aleatorias, red sola y red con búsqueda contra los mismos cuatro bots; conserva semillas, asientos, latencias y hash de los pesos embebidos. Para la prueba de integración usa **GangFight → Pruebas → MiniZero en fisica real**, fuera de Play. También puedes lanzar la matriz nativa desde **GangFight → Pruebas → Medir MiniZero 480 rondas**: usa una escena temporal en Play, restaura la original al terminar y guarda los eventos en `results/minizero-unity-editor-v1/`. El presupuesto del jugador se configura con `--gf-zero-simulations 32`. Los roles nuevos son `minizero`, `minizero-policy` y `minizero-random`, restringidos a 1v1. La evaluación formal requiere ventilador 0.

## Observaciones físicas V4

Unity entrega directamente a la política el estado presente de los cuerpos y ataques. La interfaz `GangFightFighterV4` contiene **526 valores**, sin imágenes y sin necesitar una LSTM para reconstruir estos datos.

| Bloque | Valores |
| --- | ---: |
| Resumen del luchador, rivales, bordes y ventilador | 86 |
| Estado detallado del propio luchador | 110 |
| Estado detallado de hasta tres rivales | 330 |
| Total | 526 |

Cada bloque detallado tiene seis cuerpos en orden fijo: tronco, cabeza, brazo izquierdo, pierna izquierda, brazo derecho y pierna derecha. Cada cuerpo aporta posición relativa a su tronco (3), orientación como ejes frontal y superior (6), velocidad lineal (3) y angular (3). Los vectores se expresan en los ejes del observador. Posiciones se dividen entre 2 metros, velocidades lineales entre 16 m/s y angulares entre 24 rad/s; las componentes se acotan a [-1, 1]. No se modifican los cuerpos ni los cálculos físicos.

Los otros 20 valores corresponden a cuatro ataques: puño izquierdo, puño derecho, cabezazo y patada. Para cada uno se entrega una fase como cuatro indicadores (inactivo, preparación, impacto, recuperación) y el avance normalizado dentro de su duración. Los datos reflejan ataques ya iniciados, no controles pendientes ni decisiones futuras del rival. Los bloques de rivales inexistentes o eliminados se llenan con ceros.

Se mantienen las ocho ramas de controles y las decisiones a 25 Hz. Las entradas nuevas están disponibles tanto durante entrenamiento como al ejecutar un modelo en el juego. Usa modelos V4 en `Resources/Policies/V4/`; los modelos anteriores y sus resultados se conservan, pero sus 86 entradas no son compatibles. La comprobación `GANGFIGHT_OBSERVATIONS_V4_OK` valida normalización, ausencia de rivales, cambios de fase y reinicio por KO.

## Entrenamiento nativo en Apple Silicon

En un Mac con Apple Silicon usa el entrenador Python ARM64 y el jugador macOS ARM64. Prepara `.venv` con los pasos anteriores. `GangFight → Compilar → macOS para entrenamiento` genera la compilación sin cambiar la jugable. Desde línea de comandos utiliza `GangFight.Editor.BuildGangFight.MacTraining`.

```sh
GF_TORCH_THREADS=1 .venv/bin/python training/benchmarks/train_native.py \
  training/config/rapido.yaml --env=builds/macOS-training/GangFight.app \
  --num-envs=2 --no-graphics --seed=41 --run-id=passive-nativo-s41 \
  --results-dir=results --env-args --gf-mode passive --gf-arenas 4
```

Este perfil usa observaciones del estado, CPU y simulación acelerada. Mantiene la física a 50 Hz y las decisiones a 25 Hz por agente; no necesita imágenes. Para autojuego utiliza `autojuego.yaml` y `--gf-mode selfplay`. Guarda corridas distintas para cada arquitectura y semilla.

Consulta el [procedimiento reproducible](training/benchmarks/PROCEDIMIENTO.md) y el [análisis del primer experimento](training/benchmarks/informe.md). La [prueba de 1000 segundos](training/benchmarks/comparacion_1000s.md) compara las victorias y la supervivencia después de ampliar el entrenamiento. Los checkpoints y modelos quedan en `results/`; las redes del barrido son pruebas de rendimiento, no campeonas listas para jugar.

## Compilar y entrenar en Docker

En Unity Hub instala el módulo **Linux Build Support (Mono)** para Unity 6000.3.18f1. En el Editor elige **GangFight → Compilar → Linux para entrenamiento**. La salida es `builds/Linux/`, con el ejecutable y todos sus archivos de datos. Para automatizar la compilación en un Editor activado puedes invocar el método `GangFight.Editor.BuildGangFight.Linux`:

```sh
"$UNITY_EDITOR" -batchmode -nographics -quit -projectPath "$PWD" \
  -buildTarget Linux64 -executeMethod GangFight.Editor.BuildGangFight.Linux \
  -logFile -
```

Desde la raíz de GangFight, construye la imagen para Linux AMD64. Docker Desktop en Apple Silicon ejecuta esa imagen bajo emulación. En Windows x86-64 se puede usar Docker Desktop con WSL2. Mantén instalado el Editor en el host y monta el directorio de resultados en el contenedor.

```sh
docker build --platform linux/amd64 -f training/docker/Dockerfile -t gangfight:local .
mkdir -p results
docker run --rm --platform linux/amd64 \
  --mount "type=bind,source=$PWD/results,target=/results" \
  --entrypoint /opt/gangfight/build/GangFight.x86_64 gangfight:local \
  -batchmode -nographics -logFile - --gf-mode smoke
```

La prueba del simulador debe terminar con `GANGFIGHT_SMOKE_OK`. Comprueba el espacio de acciones, las 526 observaciones, los impactos de cada ataque, los agarres, el combate aéreo, la recuperación tras un KO y el reglamento con dos arenas aisladas. El entrenador se arranca después con una sola instancia y el perfil de 100.000 decisiones.

```sh
docker run --rm --platform linux/amd64 \
  --mount "type=bind,source=$PWD/results,target=/results" \
  gangfight:local /opt/gangfight/config/prueba.yaml \
  --env=/opt/gangfight/build/GangFight.x86_64 --num-envs=1 --no-graphics \
  --seed=41 --run-id=prueba-s41 --results-dir=/results \
  --env-args --gf-mode passive
```

Los comandos están escritos para una shell POSIX. En PowerShell usa `New-Item -Force -ItemType Directory results`, sustituye las barras de continuación por el acento grave o pon cada orden en una sola línea. El directorio de resultados se puede mover entre equipos con la corrida detenida.

| Etapa | Archivo de entrenamiento | Argumentos del simulador |
|---|---|---|
| Expulsar al muñeco | `duelo.yaml` | `--gf-mode passive` |
| Experimentar con recompensa auxiliar | `duelo.yaml` | `--gf-mode passive --gf-shaping` |
| Duelo contra bot | `duelo.yaml` | `--gf-mode chase` o `--gf-mode edge` |
| Autojuego 1v1 | `autojuego.yaml` | `--gf-mode selfplay` |
| Todos contra todos | `duelo.yaml` | `--gf-mode ffa --gf-opponents edge,model:Champion,random` |
| Tamaño y ventilador variables | `arena_variable.yaml` | `--gf-mode ffa --gf-opponents edge,chase` |

`--env-args` va al final. Añade `--gf-arenas 2` a los argumentos del simulador para probar dos arenas por proceso. En un todos contra todos puedes alternar oponentes cada ronda con `--gf-opponent-pool edge,chase,model:Champion`. El entrenador inicia sus propios procesos con `--num-envs`. Pon `--resume` antes de `--env-args` con el mismo identificador para retomar un punto de control. Para cambiar de etapa, usa un identificador nuevo e indica `--initialize-from ID_ANTERIOR`. Las ramas, dimensiones y frecuencia de la interfaz deben coincidir. Para comprobar la reanudación, revisa que el contador supere el último paso guardado.

El ONNX final queda en `results/ID/GangFightFighterV4.onnx`. Copia los modelos de esta versión a `Assets/GangFight/Resources/Policies/V4/`. Reconstruye el ejecutable para usarlos en Docker como `model:Nombre`. Inicia una corrida nueva para observaciones V4: los checkpoints V3 de 86 entradas no se pueden reanudar con 526 entradas. Los controles y las repeticiones de combate conservan la versión 3.

En este Mac con Apple Silicon se compiló el simulador Linux x86-64, pero Mono falló al arrancarlo bajo emulación. La prueba de integración de combate V2 completó una corrida corta y exportó ONNX con el jugador macOS ARM64 sin gráficos y el entrenador en Docker, comunicados por un puerto publicado solo en `127.0.0.1`. [Incidencia de arranque de Mono en Docker AMD64 sobre Apple Silicon](https://github.com/mono/mono/issues/21423)

## Medir y comparar

El evaluador enfrenta bots y políticas congeladas. El primer rol es el evaluado. Para cada semilla, rota las posiciones iniciales. Guarda eventos, registros del jugador, resultados por ronda y un resumen con tasa de victorias e intervalo de Wilson. Usa rivales y semillas diferentes para seleccionar e informar resultados.

```sh
docker run --rm --platform linux/amd64 \
  --mount "type=bind,source=$PWD/results,target=/results" \
  --entrypoint python gangfight:local /opt/gangfight/evaluation/evaluate.py \
  --player /opt/gangfight/build/GangFight.x86_64 \
  --roles model:Champion,edge --rounds 200 --seed 9001 \
  --jobs 2 --output /results/eval-duelo
```

Repite las mediciones con 1, 2, 4 y 8 procesos usando la misma escena y hardware. Las métricas de TensorBoard incluyen decisiones por segundo de cada proceso, pasos físicos, duración de las rondas y cortes por tiempo. En autojuego el simulador cuenta las decisiones de ambos lados, incluida la política histórica. Para comparar la velocidad efectiva del aprendizaje usa el incremento de pasos del entrenador y el tiempo de reloj. Consulta TensorBoard desde el host con `tensorboard --logdir results`.

Para reproducir controles, inicia el jugador interactivo con `--gf-events ruta.jsonl --gf-record-commands`. Termina una ronda. Pasa esa grabación al jugador con `--gf-mode evaluate --gf-events replay.jsonl --gf-replay ruta.jsonl`. Repite con `--gf-replay-agent` y otra salida para aplicar la misma secuencia a través del decodificador de acciones de IA. Usa la misma compilación, semilla, tamaño y ventilador. Puedes elegir otra ronda grabada mediante `--gf-replay-round N`. Añade `--gf-record-commands` también al generar las dos repeticiones y compáralas con:

```sh
python3 training/evaluation/compare_replays.py replay.jsonl replay-agente.jsonl
```

## Pruebas sin Unity

Las pruebas de reglas y comandos compilan el mismo código que usa el juego. Solo requieren .NET 8.

```sh
dotnet run --project tests/Rules.csproj
python3 -m unittest discover -s tests
```

Consulta el [plan de implementación](plan_implementacion.md) para los objetivos del prototipo y los experimentos de entrenamiento.
