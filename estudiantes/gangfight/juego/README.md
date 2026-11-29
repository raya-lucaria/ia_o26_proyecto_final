# GangFight

Combate físico en una plataforma para jugar con teclado y entrenar agentes de IA. El juego resuelve la locomoción y las articulaciones. La política decide qué controles usar para quedar como última participante en la arena.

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

Añade esta carpeta como proyecto en Unity Hub con Unity **6000.3.18f1** y abre **GangFight → Abrir arena jugable**, o abre directamente [Play.unity](Assets/GangFight/Scenes/Play.unity). Pulsa **▶ Play** y haz clic dentro de la pestaña **Game**. También puedes compilar el juego con **GangFight → Compilar → macOS** y abrir `builds/macOS/GangFight.app`. La primera vez que abras el proyecto ejecuta **GangFight → Configurar gráficos y controles** si Unity no encuentra el pipeline URP.

El juego empieza en una pantalla de título con una pelea de CPUs de fondo. **Jugar** abre la preparación de la pelea: elige el escenario, quién ocupa cada uno de los cuatro lugares y cuántas rondas hacen falta para ganar. Cada lugar puede quedar vacío o ser una CPU fácil, normal o difícil (las CPU cargan y avientan rivales, saltan entre plataformas lanzándose con las manos por delante y trepan bordes cuando se atoran), el teclado completo, la mitad izquierda o derecha del teclado, o un mando. Si existe `Assets/GangFight/Resources/Policies/V4/Champion.onnx`, aparece además **IA entrenada**, que juega con la red del equipo. Hay ocho luchadores: Chile, Marea, Elote, Jacaranda, Nopal, Pitaya, Obsidiana y Cempasúchil, cada uno con su máscara y expresiones. Con un lugar seleccionado, **Enter** o **A** (o un clic en el retrato) cambia de luchador sin repetir. En la preparación, pulsa **A** en cualquier mando para tomar el primer lugar libre; los mandos vibran con los golpes y las caídas. Esc pausa la pelea; desde la pausa se reinicia la ronda o se vuelve al menú. Al final de la partida, la pantalla de campeón muestra los KO dados y los rivales que sacó cada luchador.

| Acción | Teclado | Teclado izq. | Teclado der. | Mando |
|---|---|---|---|---|
| Moverse | W A S D | W A S D | Flechas | Stick o cruceta |
| Saltar | Espacio | Espacio | Shift der. o Enter | A |
| Mano izquierda | J | Q | J | LT o LB |
| Mano derecha | L | E | L | RT o RB |
| Alzar brazos · trepar | I | R | I | Y |
| Cabezazo | K | F | K | X |
| Patada | , | C | , | B |

**M** enciende o apaga la música y **Alt+Enter** o **Cmd+F** alterna la pantalla completa; ambas opciones también están en la pausa. Cada escenario tiene su propio sonido ambiente: viento, ciudad, canal con grillos, selva, cueva con goteras, lava que truena y un cañón con halcones.

Toca una mano para golpear y mantenla para agarrar a un rival, un objeto o el escenario. Con las dos manos sobre el mismo rival lo levantas; con los brazos arriba, suelta para lanzarlo lejos. Si te avientan, mantén las manos para colgarte del borde: mantén **I** para trepar o pulsa **Saltar** para impulsarte arriba. Los golpes llenan la barra de aturdimiento; al llenarse, el luchador queda KO unos segundos y otros pueden cargarlo hasta la orilla.

### Escenarios

| Escenario | Qué tiene |
|---|---|
| Plataforma de Pruebas | La arena del entrenamiento de la IA (su física no cambia): cancha de hule con relieve y desgaste, turbinas con haces de luz, un mar de nubes al atardecer, islas flotantes y globos aerostáticos. |
| Coliseo de Lucha | Ring sobre un foso rojo con humo, cuerdas a la altura del pecho que regresan al ring, gradas con miles de aficionados animados, pantallas LED, armazón de reflectores con haces y cabezas móviles. En muerte súbita las cuerdas se aflojan y caen al delantal. |
| Azotea al Atardecer | Techo en la CDMX con impermeabilizante y charcos, varillas en los castillos, tinacos acanalados, tanque de gas, macetas, bugambilia, cables enredados, una iglesia con cúpula de talavera y espectaculares. Cada tanto llega una ráfaga de viento desde la calle. |
| Trajineras de Noche | Tres trajineras con pintura desgastada, guirnaldas de cempasúchil y velas, que se mecen sobre el canal de Xochimilco. El agua refleja todo en tiempo real; hay lirios, neblina, trajineras amarradas y una de mariachis a lo lejos. Caer al agua elimina. |
| Templo del Sol | Piedra del sol con relieve que gira sobre una pirámide cubierta de helechos, escalinata con cabezas de serpiente emplumada, braseros con brasas y una selva nocturna con ceibas, palmas, lianas y neblina. Sus pilares barren la arena y desde los escalones aún puedes trepar. |
| Cenote Sagrado | Muelle de madera sobre agua turquesa transparente dentro de una caverna de Yucatán, con un rayo de sol por el hueco del techo, cáusticas, raíces colgantes, estalactitas, peces y golondrinas. Dos columpios de tablones se mecen a los lados y una repisa de piedra queda a un salto. Caer al agua elimina. |
| Volcán de Paricutín | Ruinas de una iglesia de tezontle con su campanario en medio de un mar de lava que fluye. Cuando el volcán retumba (se oye, tiembla la cámara y vibran los mandos) aparecen círculos de aviso, brota lava alrededor y caen piedras ardientes que luego se enfrían y se pueden aventar. Caer a la lava elimina. |
| Barranca del Cobre | Puente colgante de tablones entre dos riscos sobre un cañón profundo al amanecer. El viento mece el puente, más fuerte en las ráfagas; puedes aventar a los rivales por debajo de la cuerda o por la orilla de los riscos. |

### Físicas de pelea

Al jugar se activa la física completa de pelea: agarrar el escenario, colgarse, trepar e impulsarse, tambaleo al estar aturdido, reacciones físicas a los golpes, lanzamiento por encima de la cabeza, KO de 3 s y un límite de aturdimiento por golpe para que hagan falta varios impactos. Al agarrar a un rival, la mano se desliza hasta su cuerpo y ahí se fija, así que el agarre aguanta hasta que alguien jala con fuerza. Un golpe a quien está colgado le suelta una mano, así que dos golpes lo tiran. Si quedas atorado en el aire contra una orilla, **Saltar** te sube a ella. Los golpes fuertes congelan la acción una fracción de segundo y el último en caer se ve en cámara lenta. El entrenamiento y la evaluación conservan la física original salvo que se añada `--gf-brawl`; así los modelos ya entrenados y los registros anteriores siguen siendo comparables. La interfaz de la IA (526 observaciones, ocho ramas de acciones y 25 Hz) no cambia en ningún caso.

| Opción | Uso |
|---|---|
| `--gf-stage plataforma\|coliseo\|azotea\|trajineras\|templo\|cenote\|volcan\|barranca` | Escenario inicial al jugar; también sirve para entrenar o evaluar en otro escenario. |
| `--gf-brawl` | Activa la física de pelea fuera de las partidas jugables. |
| `--gf-opponents edge,brawler:3` | Empieza una partida directa: tú con el teclado contra esos rivales (bots de entrenamiento, `brawler[:1-3]` o `model:Nombre`). |
| `--gf-seats keyboard,cpu,cpu3,pad` | Llena los cuatro lugares y empieza la partida con `--gf-play`. |
| `--gf-cast 4,5,6,7` | Luchador de cada lugar (0 a 7) para partidas directas o capturas. |
| `--gf-demo` | Partida solo de CPUs que se repite, útil para exhibir el juego. |
| `--gf-mode brawlsmoke` | Pruebas sin gráficos de la física de pelea; termina con `GANGFIGHT_BRAWL_OK`. |
| `--gf-bench 12` | Mide el rendimiento sostenido durante esos segundos, dibujando a 1080p con MSAA 4x y esperando a la GPU cada 30 cuadros (`GANGFIGHT_BENCH`). `--gf-bench-size 2560x1664` mide a otra resolución. `--gf-bench-off ssao,post,msaa,sunshadow,shadows,lights,particles,mist,crowd,shafts,transparent,casters,fog,mirror` apaga partes del cuadro para ver cuánto cuestan. En un MacBook con M4 a su resolución nativa (2560×1664) los ocho escenarios van de 89 fps (coliseo) a 142 fps (plataforma). |
| `--gf-perf` | Reporta cuadros por segundo (`GANGFIGHT_PERF`). En `-batchmode` dibuja cada cuadro a 1920×1080 con MSAA 4x y espera a la GPU. |
| `--gf-profile` | Reporta cuánto tarda cada textura procedural (`GANGFIGHT_BAKE`) y cada malla combinada; `GANGFIGHT_STAGE` siempre dice cuánto tardó el escenario. |
| `--gf-capture DIR --gf-capture-at 2,5` | Guarda capturas en esos segundos de juego. En `-batchmode` dibuja sin abrir ventana. Con `--gf-capture-every 0.033 --gf-capture-count 210` produce secuencias para video. |
| `--gf-reel DIR` | Graba un clip para tráiler: el reloj avanza 1/60 s por cuadro (`--gf-reel-fps`), así el video sale fluido aunque cada cuadro tarde. Guarda `cuadro-00000.jpg…` a 2560×1440 con MSAA 4x (`--gf-reel-size`) y el sonido del juego en `sonido.wav`. `--gf-reel-from 0.4 --gf-reel-length 12.6` eligen el tramo; `--gf-reel-orbit 6` abre con una vuelta alrededor del escenario que baja a la cámara de juego; `--gf-reel-music off\|solo` quita la música o deja solo la música; `--gf-reel-audio-only` no dibuja cuadros. Junto con `--gf-capture DIR --gf-capture-at 999` incluye la interfaz (p. ej. la pantalla de título). |

Si una ronda pasa de 75 s empieza la **muerte súbita**: un viento creciente empuja a todos hacia afuera hasta que alguien cae.

La barra de cada luchador indica cuánto aturdimiento lleva acumulado. En el entrenamiento, el primer KO de cada luchador dura 2 s; al jugar dura 3 s. Cada KO siguiente suma 1 s y la cuenta vuelve a cero al empezar otra ronda. Caer por debajo del escenario, al agua o a la lava elimina al luchador. Gana quien quede en pie. Una caída simultánea de los últimos participantes produce un empate.

El menú **GangFight → Compilar** genera jugadores locales. Para macOS se configura ARM64. El destino Windows es x86-64. Instala el módulo de compilación correspondiente en Unity Hub.

Todo lo visible se genera por código: mallas, texturas de las máscaras y escenarios, sonidos y música. Los materiales de los escenarios son PBR procedurales (`Runtime/Stages/Surfaces.cs`): concreto, impermeabilizante, yeso pintado, madera con pintura descarapelada, cantera, tezontle, talavera, roca, metal oxidado, lava, corteza y suelo, cada uno con mapa de normales y rugosidad, generados en paralelo al cargar el escenario (menos de 1.3 s por escenario). El render usa URP con sombras suaves, oclusión ambiental, luz ambiental con rebote de color, una sonda de reflejos capturada al armar cada escenario, cielo con nubes iluminadas, luna y vía láctea, agua con reflejo plano en tiempo real y refracción, neblina, haces de luz con polvo, cáusticas, público animado por shader, bloom con suciedad de lente, tonemapping ACES, viraje de color, grano y aberración cromática por escenario. Los archivos del pipeline están en `Assets/GangFight/Settings` (incluye un renderizador sin oclusión ambiental para la cámara del reflejo del agua), los shaders en `Assets/GangFight/Resources/Shaders` y las plantillas de material en `Assets/GangFight/Resources/Materials`; `GangFight → Configurar gráficos y controles` las vuelve a crear.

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
