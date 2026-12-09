# GangFight

Combate físico en una plataforma para jugar con teclado o mando y entrenar agentes de IA. El juego resuelve la locomoción y las articulaciones. La política decide qué controles usar para quedar como última participante en la arena.

**Juégalo en el navegador:** [israsanchezfal.github.io/gangfight-web](https://israsanchezfal.github.io/gangfight-web/). Funciona en Chrome con teclado o mando y no hay que instalar nada. La primera carga tarda unos segundos.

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

El juego empieza en una pantalla de título con una pelea de CPUs de fondo. **Jugar** abre la preparación de la pelea: elige el escenario, quién ocupa cada uno de los cuatro lugares y cuántas rondas hacen falta para ganar. Cada lugar puede quedar vacío o ser una CPU fácil, normal o difícil (las CPU cargan y avientan rivales, saltan entre plataformas lanzándose con las manos por delante y trepan bordes cuando se atoran), el teclado completo, la mitad izquierda o derecha del teclado, o un mando. **Treashure hunter** (`model6:TreashureHunter`) es la red recurrente de 130.473.926 decisiones y se elige en los lugares de CPU. **AlphaTemp** está disponible para duelos 1 contra 1 en Plataforma. Hay ocho luchadores, muñecos de masa blandos y bamboleantes, cada uno con su traje: Chile (luchador enmascarado con cinturón de campeón), Marea (marinero de camiseta a rayas y pañoleta), Elote (elotero con gorra, bigote y mandil), Jacaranda (abuelita con chongo, lentes y rebozo), Nopal (futbolista con cinta en la frente y calcetas rojas), Pitaya (bailarina folclórica con trenzas, flor y falda amplia), Obsidiana (charro de sombrero ancho, moño y botonadura de plata) y Cempasúchil (catrina de cara pintada y sombrero con cempasúchiles). Tienen cabeza grande, cuerpo de pera, brazos y piernas que se doblan en codos y rodillas, manos de mitón y ojos sencillos que cambian con lo que pasa en la pelea. Los brazos cuelgan sueltos y se mecen al caminar, la cabeza se bambolea, el paso se contonea y en una caída larga levantan los brazos. Con un lugar seleccionado, **Enter** o **A**/**✕** (o un clic en el nombre) abre su vestidor: luchador (sin repetir), color del traje y tono de la masa, con la cámara de frente al luchador; **Enter** o **B**/**○** lo cierra. Si eliges **Jugar** con un mando, ese mando es J1; en la preparación, cualquier otro mando entra con **A**/**✕** en el primer lugar libre. Esc, Start u Options pausan la pelea; desde la pausa se reinicia la ronda o se vuelve al menú. Al final de la partida, la pantalla de campeón muestra los KO dados y los rivales que sacó cada luchador.

La interfaz se ve como un cartel de pelea impreso: papel crema, tinta casi negra y tres tintas planas (rosa, amarillo y azul), sombras duras en vez de brillos, tipografía condensada de cartel y movimientos de resorte. Todo se dibuja por código, sin imágenes importadas (`GameHud.Style.cs`). La portada escribe el nombre del juego en algo que ya pertenece a cada escenario, con su propia forma y tamaño (`TitleSigns.cs`): tallado en una lápida rota al fondo del cenote, en el arco de flores de una trajinera, en los ríos de lava que bajan por el volcán, en nubes sobre la azotea, impreso en la lona del ring, en velas encendidas dentro de los nichos de la pirámide, en las vigas del puente colgante, en banderines de fiesta en el ITAM y en globos sobre la plataforma. La preparación es un vestíbulo: los luchadores sentados esperan de pie en el escenario elegido, cada uno arriba de su tarjeta, y con su mando o su mitad del teclado pueden alzar los brazos, golpear y patear (no caminar ni saltar, que el menú usa esos controles). Las escenas cambian detrás de franjas de papel de colores en vez de un fundido a negro.

| Acción | Teclado | Teclado izq. | Teclado der. | Xbox | PlayStation |
|---|---|---|---|---|---|
| Moverse | W A S D | W A S D | Flechas | Stick izq. o cruceta | Stick izq. o cruceta |
| Saltar | Espacio | Espacio | Shift der. o Enter | A | ✕ |
| Mano izquierda | J | Q | J | LB | L1 |
| Mano derecha | L | E | L | RB | R1 |
| Alzar brazos · trepar | I | R | I | Y | △ |
| Cabezazo | K | F | K | B | ○ |
| Patada | , | C | , | X | □ |
| Girar para lanzar | E (mantener) | X (mantener) | . (mantener) | Stick izquierdo | Stick izquierdo |
| Pausa | Esc o P | Esc o P | Esc o P | Menú (Start) | Options |

**M** enciende o apaga la música y **Alt+Enter** o **Cmd+F** alterna la pantalla completa; ambas opciones también están en la pausa.

Toca una mano para golpear y mantenla para agarrar a un rival, un objeto o el escenario. Con las dos manos sobre el mismo rival lo levantas. Puedes caminar y cambiar de dirección durante el agarre. Suelta la última mano con los brazos arriba para lanzarlo hacia donde miras. El multiplicador de lanzamiento vale 1,2 por defecto y escala el impulso al soltar a un rival levantado. Si estás girando y la presa ya se mueve en la dirección del giro, también refuerza su impulso tangencial. Usa `--gf-throw-multiplier 1` para comparar con la fuerza base y el giro por inercia. Si te avientan, mantén las manos para colgarte del borde: mantén **I** para trepar o pulsa **Saltar** para impulsarte arriba. Los golpes llenan la barra de aturdimiento; al llenarse, el luchador queda KO unos segundos y otros pueden cargarlo hasta la orilla.

### Sonido

Cada golpe se oye según su fuerza, con qué se dio y dónde pasa en la pantalla. Los puñetazos, patadas, cabezazos y KO tienen varias tomas que nunca se repiten dos veces seguidas. Los objetos suenan a su material (caja, cántaro, silla, podio, bocina, hielera, tambo o piedra) y las pisadas y caídas, a su piso (lona, madera, piedra, concreto, hule o metal). Cada luchador tiene su propia voz: se queja, puja, grita al caer, saluda cuando lo eliges y festeja si gana. Cuando entra un golpe fuerte, la música, el público y el ambiente bajan un momento.

| Escenario | Música de la pelea | Ambiente | Al caer |
|---|---|---|---|
| Plataforma | Guaracha electrónica con flautas de barro | Viento de altura, ventilador, globos que echan fuego | Se lo traga la nube |
| Coliseo | Surf rock de lucha libre | Público que murmura, se emociona y reacciona; vendedores en las gradas | Foso, vallas y sillas |
| Azotea | Mambo | Ciudad, afilador, carrito de camotes, perros, campanas | Botes de basura en el callejón |
| Trajineras | Son de mariachi | Agua contra la madera, grillos, ranas, un vendedor de elotes | Al canal |
| Templo | Huéhuetl, teponaztli, flautas y caracoles | Selva de noche, braseros, búho, monos aulladores a lo lejos | Rodando por los escalones |
| Cenote | Zapateado de marimba | Goteo con eco, golondrinas, agua | Al agua |
| Volcán | Banda con tambora y tuba | Lava que burbujea, gases, la campana de la torre movida por el viento | A la lava |
| Barranca | Polka norteña con acordeón y saxofón | Viento, gavilanes, el Chepe a lo lejos, cuerdas que crujen | Un golpe lejano que repiten las paredes |
| Plaza Roja · ITAM | Ska estudiantil | Estudiantes, gorriones, zanates, goteo después de la lluvia | Adoquines mojados |

La portada y la preparación tienen una cumbia, y el campeón, una fanfarria que se vuelve vals. Cada ronda entra por una parte distinta de la música. En muerte súbita suena un silbato de la muerte y la música vuelve más rápida. Cada escenario responde con su propio eco: el de la pirámide imita el canto del quetzal, como pasa con las escalinatas mayas.

Todo el sonido es original y lo hace el sintetizador de [`sonido/`](sonido), escrito en C# sin bibliotecas: modelos de cuerdas, pieles, barras, lengüetas y metales, voces por formantes y público armado persona por persona. Los archivos ya vienen horneados en `Assets/GangFight/Resources/Sonidos`, así que el juego no sintetiza nada al arrancar. Para volver a hacerlos basta .NET 8 (con `ffmpeg` quedan comprimidos):

```sh
dotnet run -c Release --project sonido            # todo
dotnet run -c Release --project sonido golpes     # solo lo que contenga «golpes»
```

`sonido/ver.py`, `sonido/mide.py` y `sonido/balance.py` dibujan espectrogramas y miden balance, picos y duración de los WAV que deja `--wav --out CARPETA`. `sonido/resalta.py` mide cuánto sobresalen los golpes en una grabación del juego. En el juego, `Runtime/Audio` decide qué suena y `Runtime/Sfx.cs` hace la mezcla; `--gf-mix musica=.2,publico=.1` prueba otros niveles sin recompilar (las familias están en `Runtime/Audio/Mix.cs`). Los sonidos solo escuchan lo que pasa en la arena: nunca tocan la física y no existen en el entrenamiento.

### Jugar con mando

Funcionan los mandos de Xbox One y Series, de PS5 (DualSense y DualSense Edge) y de PS4 (DualShock 4), por USB o Bluetooth, en macOS y Windows; el Switch Pro y otros mandos que Unity reconoce como gamepad también sirven. Los botones van por posición, así que el mismo pulgar hace lo mismo en cualquier mando: A en Xbox es ✕ en PlayStation. La interfaz dibuja los botones del último mando que tocaste (A B X Y con sus colores en Xbox, ✕ ○ □ △ en PlayStation) y teclas si usas el teclado.

- **Quién juega:** si eliges **Jugar** con un mando, ese mando es J1 y toma el lugar del teclado. En la preparación, otro mando entra con **A**/**✕** en un lugar libre o en el de una CPU. Cada lugar queda ligado a su mando, aunque otros se conecten o desconecten.
- **Movimiento:** el stick y la cruceta mueven en ocho direcciones medidas respecto a la cámara, así que arriba en el stick es arriba en la pantalla aunque la cámara del escenario esté girada. Si sostienes el stick justo entre dos direcciones, el luchador no titubea entre ellas.
- **Distribución de combate estilo Gang Beasts:** **A** salta, **X** patea, **B** da un cabezazo y **Y** alza los brazos o levanta lo agarrado. En PlayStation corresponden a **✕**, **□**, **○** y **△**.
- **Manos:** **LB/RB** (**L1/R1**) controlan por separado la mano izquierda y derecha: toca para golpear y mantén para agarrar. Mantén ambas y **Y/△** para levantar. LT/RT no tienen acción de combate asignada.
- **Pausa:** Start/Options o Esc pausan; **B**/**○** o CONTINUAR regresan a la pelea. El botón con el que sales de la pausa no hace saltar ni dar un cabezazo al luchador.
- **Si se desconecta un mando** a media pelea, el juego se pausa y dice qué jugador se quedó sin mando. Al reconectarlo vuelve solo a su luchador; también puedes pulsar **A**/**✕** en otro mando libre para tomar su lugar. La preparación no deja empezar si un lugar de mando no tiene mando conectado. En una partida en red, la computadora que se une no pausa la pelea: ese luchador suelta todo hasta que su mando vuelve o se conecta otro, que lo toma solo.
- **Vibración y luces:** los mandos vibran con los golpes, las caídas y el volcán. En los de PlayStation, la barra de luz toma el color de tu luchador, y las luces de jugador del DualSense marcan J1 a J4. Unity solo envía la vibración y la luz del DualSense por USB; por Bluetooth el juego manda él mismo el reporte Bluetooth del DualSense (0x31 con CRC32). En Mac, los mandos de Xbox por Bluetooth vibran con su reporte HID; por cable usan la vibración de Unity, que en Mac puede no funcionar.
- **Diagnóstico:** la pantalla **Controles** lista los mandos que el juego detecta. Si un mando no aparece ahí, el problema está en la conexión (emparejamiento, cable o permisos del sistema), no en el juego.

Para lanzar, agarra al rival u objeto con **LB/RB**, alza los brazos con **Y** y suelta las manos para lanzarlo. Da impulso y gira cambiando la dirección del stick izquierdo mientras lo sujetas; **B** siempre es cabezazo y no activa un giro automático. En teclado se conserva el giro automático manteniendo **E**, **X** o **.** según la mitad. Esta distribución adapta los controles básicos de combate de Gang Beasts a las acciones que ya ofrece GangFight; no añade sus mecánicas de correr, agacharse ni cambio de cámara.

La zona muerta ignora pequeñas desviaciones del stick. Al reiniciar la ronda o sufrir un KO, suelta los botones antes de volver a usarlos. Los mandos HID genéricos que Unity identifica únicamente como joystick necesitan un mapeo específico. El proyecto usa **Input System 1.19** con ambos sistemas de entrada activos; Unity descarga el paquete al abrir el proyecto, y si estaba abierto durante el cambio hay que cerrarlo y volver a abrirlo.

La comprobación **GangFight → Pruebas → Controles de mando** usa mandos virtuales (genérico, DualSense, Xbox y Switch Pro) para revisar botones, toques rápidos, agarres independientes con LB/RB, zona muerta, las ocho direcciones con la cámara, el cabezazo con B sin giro automático, el botón que sale de la pausa, la desconexión y que cada mando siga con su luchador cuando otro se va. Desde un Editor también se ejecuta con `-batchmode -nographics -quit -projectPath "$PWD" -executeMethod GangFight.Editor.ControllerChecks.Run -logFile -`; debe imprimir `GANGFIGHT_CONTROLLER_OK`.

Para revisar el flujo completo sin hardware, `--gf-pad-script` (con `-batchmode`) juega con un DualSense y un Xbox virtuales: abre Controles, entra con ✕ como J1, se une el Xbox, camina, pausa y reanuda sin saltar, desconecta el Xbox y otro mando toma su lugar. Imprime `GANGFIGHT_PADS_OK`, y con `--gf-capture DIR --gf-capture-at 9999` guarda una captura de cada pantalla. `dotnet run --project tests/Rules.csproj` prueba además las direcciones del stick, la mezcla de vibración y los reportes HID (el CRC32 se compara con zlib). La vibración, la barra de luz y las luces de jugador solo se pueden comprobar con mandos físicos.

### Jugar en red

Dos computadoras en la misma red (el mismo Wi-Fi o el hotspot de un celular) pueden jugar la misma pelea. Una es la **anfitriona**: corre la física y la partida. La otra **se une**: manda los controles de sus jugadores y muestra la pelea de la anfitriona con todos los gráficos, pero no simula nada por su cuenta, así que las dos pantallas nunca se separan. Quien se une ve el efecto de sus controles con alrededor de una décima de segundo de retraso; en la anfitriona no hay retraso.

1. Compila la misma versión en las dos computadoras; si no coinciden, el juego lo dice al conectarse.
2. En la anfitriona: **EN RED → CREAR PARTIDA**. La pantalla muestra su IP.
3. En la otra: **EN RED** y elige la partida que aparece sola, o escribe la IP de la anfitriona en **UNIRME A LA IP** y pulsa Enter.
4. Al conectarse, la anfitriona le da el primer lugar de CPU o vacío. Los lugares **EN RED** de la preparación dicen qué usa la otra computadora: el teclado completo, una mitad o un mando, así que allá también pueden jugar dos o más personas.
5. La anfitriona elige escenario, rondas y luchadores, y empieza la pelea. La otra computadora la sigue sola; con Esc, Start u Options abre su propio menú (música, pantalla completa o salir de la partida). La pausa, la revancha y el regreso al menú los decide la anfitriona.

El juego usa UDP en el puerto 47777 (`--gf-port` lo cambia). Si la partida no aparece, revisa que las dos computadoras estén en la misma red: las redes de escuelas y oficinas suelen bloquear la conexión entre equipos, y el hotspot de un celular evita ese problema. La primera vez, macOS puede preguntar si GangFight puede buscar dispositivos en la red local o aceptar conexiones entrantes: acepta en las dos computadoras.

Para pruebas sin nadie en el teclado, `--gf-host --gf-seats keyboard,net,cpu --gf-play` espera a la otra computadora y empieza en cuanto se conecta; `--gf-join 127.0.0.1 --gf-net-script` se une desde la misma Mac con controles automáticos. Con `--gf-trace`, las dos copias escriben `GANGFIGHT_NET` cada segundo y `GANGFIGHT_NET_POSE` cada 50 pasos de física, para comparar posiciones.

### Escenarios

| Escenario | Qué tiene |
|---|---|
| Plataforma de Pruebas | La arena del entrenamiento de la IA (su física no cambia): cancha de hule vaciado con líneas gastadas y raspones, borde de acero con franjas de seguridad y paneles atornillados, ventilador industrial con rejilla, turbinas entubadas con haces de luz, un mar de nubes al atardecer con cumbres doradas y sombras lilas, islas flotantes de roca en capas con árboles, magueyes, nopales, cascadas y un aerogenerador, y globos aerostáticos de gajos en colores mexicanos con canastas de mimbre y quemadores que se encienden. |
| Coliseo de Lucha | Ring con lona gastada y escudo impreso sobre un foso oscuro, cuerdas tricolor encintadas que regresan al ring, faldón con patrocinadores y reflectores que atraviesan el humo; gradas en penumbra con miles de aficionados, flashes, vallas con mantas, carteles de lucha, pantallas LED y una rampa de entrada iluminada. En muerte súbita las cuerdas se aflojan y caen al delantal. |
| Azotea al Atardecer | Techo de la CDMX a la hora dorada con impermeabilizante gastado, grietas selladas y charcos, lavadero, tinacos acanalados, bugambilia y un letrero de tacos; abajo, una colonia de fachadas de colores, ladrillo y block con herrería, cuartos de azotea, tendederos, jacarandas en flor, un tianguis, espectaculares y una parroquia con cúpula de talavera entre la bruma, con los volcanes al fondo. Cada tanto llega una ráfaga de viento desde la calle. |
| Trajineras de Noche | Tres trajineras pintadas a mano, con su nombre en letras de flores en el arco, mesa larga con mantel de hule, sillas tejidas, farolitos de papel de china y guirnaldas de cempasúchil, que se mecen bajo la luna sobre el canal de Xochimilco. Enfrente hay un embarcadero con trajineras amarradas y mariachis, chinampas con ahuejotes que se reflejan en el agua, una canoa que vende quesadillas en el comal, lirios, luciérnagas y neblina. Caer al agua elimina. |
| Templo del Sol | Piedra del sol con relieve que gira sobre una pirámide de talud y tablero con nichos como los de El Tajín, musgo y raíces de matapalo; estelas de glifos con jade, braseros de barro con púas que alumbran la arena bajo la luna, escalinata con cabezas de serpiente emplumada, templos en ruinas y una selva de ceibas, palmas, helechos y lianas con neblina y luciérnagas. Sus pilares barren la arena y desde los escalones aún puedes trepar. |
| Cenote Sagrado | Muelle de tablas grises curtidas, con clavos, cuerdas y bordes mojados, sobre agua turquesa tan clara que se ve el fondo, dentro de un cenote de piedra caliza en capas con musgo, helechos, estalactitas y raíces que cuelgan hasta el agua. Un haz de sol entra por la boca entre enredaderas que salpican de sombras el muelle; hay cáusticas, peces, golondrinas y una ofrenda con copal en la repisa. Dos columpios de tablones se mecen a los lados y caer al agua elimina. |
| Volcán de Paricutín | Ruinas de San Juan Parangaricutiro: fachada de tezontle con pilastras, arco de dovelas, ventana coral y cruz de hierro, campanario con sillares de cantera, reloj detenido y campana de bronce, y un atrio de lajas con la base de la cruz atrial, en un mar de lava con costra de placas y ríos incandescentes entre bloques de malpaís y columnas de basalto, ceniza, humo y una boca que escupe lava. Cuando el volcán retumba aparecen círculos de aviso con la sombra de la piedra, brota lava y caen bombas de corteza agrietada que dejan quemaduras, se enfrían y se pueden aventar. Caer a la lava elimina. |
| Barranca del Cobre | Puente colgante de tablones y cables de acero entre dos peñones con miradores de piedra seca, sobre un cañón de paredes estratificadas al amanecer: bosque de pino y encino, magueyes y sotoles, el río Urique con rápidos y neblina al fondo, gavilanes, canastos rarámuri y el teleférico cruzando la barranca. El viento mece el puente, más fuerte en las ráfagas; puedes aventar a los rivales por debajo de la cuerda o por la orilla de los miradores. |
| Plaza Roja · ITAM | La Plaza Roja del campus Río Hondo una tarde nublada después del aguacero, medida sobre el recorrido oficial del campus y fotos. Al fondo está "el mural": el pórtico de losas de travertino dorado sobre un zócalo de cantera gris, con un volumen central rematado en lámina roja y un nicho cuadrado con las letras ITAM en aluminio, las cuatro de la misma altura y con la forma del logotipo. Por el vidrio de la entrada se ve el vestíbulo iluminado. Lo flanquean edificios rojos de dos pisos con ventanas cuadradas de marco grafito y escaparates; a los lados hay edificios rojos y amarillos de tres pisos, una torre de travertino, fresnos, cipreses, faroles con estandartes de aniversario y sombrillas verde azulado con sillas rojas. El adoquín de barro mojado brilla con charcos, y hay un círculo de piedra bola y cuatro escalones con rejilla de desagüe hacia la plaza baja. La pelea es en un templete de "ITAM 80 años", con estudiantes grabando y graduados de toga negra y estola verde posando frente al pórtico. Caer a los adoquines te saca; puedes colgarte del borde y volver a subir. |

### Físicas de pelea

Un toque de menos de 160 ms de **J** o **L** (o del gatillo correspondiente) solicita un puñetazo al soltar. Mantener el botón durante 160 ms activa el agarre. Si la mano se está recuperando de un golpe, puede guardar un toque para lanzar el siguiente. Mantén **J + L** con un rival u objeto sujeto y pulsa **I** para alzarlo por encima de la cabeza. Puedes orientar al luchador con **WASD** mientras carga. Suelta **J + L** con **I** pulsada para lanzar hacia delante. El lanzamiento aplica un multiplicador de 1,08 en las partidas y `--gf-throw-multiplier 1` quita ese extra.

Los objetos llenan la misma barra de aturdimiento que los golpes, tanto al lanzarlos como al golpear con ellos mientras los sostienes. El daño depende del impacto y del peso, con un multiplicador de 1,3 antes del límite de KO. Cada lanzamiento puede golpear una vez a cada rival. Los contactos leves del escenario carecen de daño.

Al jugar se activa la física completa de pelea: agarrar el escenario, colgarse, trepar e impulsarse, tambaleo al estar aturdido, reacciones físicas a los golpes, lanzamiento por encima de la cabeza, KO de 3 s y un límite de aturdimiento por golpe para que hagan falta varios impactos. Al agarrar a un rival, la mano se desliza hasta su cuerpo y ahí se fija, así que el agarre aguanta hasta que alguien jala con fuerza. Un golpe a quien está colgado le suelta una mano, así que dos golpes lo tiran. Si quedas atorado en el aire contra una orilla, **Saltar** te sube a ella. Los golpes fuertes congelan la acción una fracción de segundo y el último en caer se ve en cámara lenta. El entrenamiento y la evaluación conservan la física original salvo que se añada `--gf-brawl`; así los modelos ya entrenados y los registros anteriores siguen siendo comparables. La interfaz de la IA (526 observaciones, ocho ramas de acciones y 25 Hz) no cambia en ningún caso.

| Opción | Uso |
|---|---|
| `--gf-stage plataforma\|coliseo\|azotea\|trajineras\|templo\|cenote\|volcan\|barranca\|itam` | Escenario inicial al jugar; también sirve para entrenar o evaluar en otro escenario. |
| `--gf-brawl` | Activa la física de pelea fuera de las partidas jugables. |
| `--gf-opponents edge,brawler:3` | Empieza una partida directa: tú con el teclado contra esos rivales (bots de entrenamiento, `brawler[:1-3]`, `model:Nombre` o los roles MiniZero). |
| `--gf-seats keyboard,cpu,cpu3,pad` | Llena los cuatro lugares y empieza la partida con `--gf-play`. `pad` toma el primer mando libre. |
| `--gf-pad-script` | Recorre menús, pelea, pausa y desconexión con un DualSense y un Xbox virtuales; termina con `GANGFIGHT_PADS_OK`. |
| `--gf-host` | Crea una partida en red al abrir el juego. Los lugares `net`, `net-left`, `net-right` y `net-pad` de `--gf-seats` se juegan desde la otra computadora. |
| `--gf-join 192.168.1.8` | Se une a la partida en red de esa IP (también acepta `IP:puerto`). |
| `--gf-cast 4,5,6,7` | Luchador de cada lugar (0 a 7) para partidas directas o capturas. |
| `--gf-demo` | Partida solo de CPUs que se repite, útil para exhibir el juego. |
| `--gf-mode brawlsmoke` | Pruebas sin gráficos de la física de pelea; termina con `GANGFIGHT_BRAWL_OK`. |
| `--gf-bench 12` | Mide el rendimiento sostenido durante esos segundos, dibujando a 1080p con MSAA 4x y esperando a la GPU cada 30 cuadros (`GANGFIGHT_BENCH`). `--gf-bench-size 2560x1664` mide a otra resolución. `--gf-bench-off ssao,post,msaa,sunshadow,shadows,lights,particles,mist,crowd,shafts,transparent,casters,fog,mirror` apaga partes del cuadro para ver cuánto cuestan. En un MacBook con M4 a su resolución nativa (2560×1664) los ocho escenarios van de 89 fps (coliseo) a 142 fps (plataforma). |
| `--gf-perf` | Reporta cuadros por segundo (`GANGFIGHT_PERF`). En `-batchmode` dibuja cada cuadro a 1920×1080 con MSAA 4x y espera a la GPU. |
| `--gf-profile` | Reporta cuánto tarda cada textura procedural (`GANGFIGHT_BAKE`) y cada malla combinada; `GANGFIGHT_STAGE` siempre dice cuánto tardó el escenario. |
| `--gf-screen title\|setup\|controls\|network\|round\|results` | Abre esa pantalla. `round` y `results` empiezan una partida contra CPUs con marcador inventado y muestran el final de ronda o la pantalla de campeón. `--gf-dress 1` abre el vestidor del lugar J1. |
| `--gf-shot x,y,z,tx,ty,tz[,fov]` | Mueve la cámara de la portada (posición y punto al que mira, relativos al centro de la arena) para probar otra toma sin recompilar. |
| `--gf-capture DIR --gf-capture-at 2,5` | Guarda capturas en esos segundos de juego. En `-batchmode` dibuja sin abrir ventana. Con `--gf-capture-every 0.033 --gf-capture-count 210` produce secuencias para video. |
| `--gf-camera x,y,z,ox,oy,oz[,fov]` | Fija la cámara en un punto mirando a otro, ambos relativos al centro de la arena; sirve para comparar un escenario con fotos de referencia. Por ejemplo, `--gf-stage itam --gf-camera 0.6,1.65,3.6,-0.3,3.2,17,52` mira el pórtico del ITAM como en las fotos de la Plaza Roja. |
| `--gf-mix golpes=.8,musica=.2` | Prueba otros niveles de la mezcla sin recompilar; las familias y sus valores están en `Runtime/Audio/Mix.cs`. |
| `--gf-reel DIR` | Graba un clip para tráiler: el reloj avanza 1/60 s por cuadro (`--gf-reel-fps`), así el video sale fluido aunque cada cuadro tarde. Guarda `cuadro-00000.jpg…` a 2560×1440 con MSAA 4x (`--gf-reel-size`) y el sonido del juego en `sonido.wav`. `--gf-reel-from 0.4 --gf-reel-length 12.6` eligen el tramo; `--gf-reel-orbit 6` abre con una vuelta alrededor del escenario que baja a la cámara de juego; `--gf-reel-music off\|solo` quita la música o deja solo la música; `--gf-reel-audio-only` no dibuja cuadros y corre a velocidad normal. Junto con `--gf-capture DIR --gf-capture-at 999` incluye la interfaz (p. ej. la pantalla de título). |

Si una ronda pasa de 75 s empieza la **muerte súbita**: un viento creciente empuja a todos hacia afuera hasta que alguien cae.

La barra de cada luchador indica cuánto aturdimiento lleva acumulado. En el entrenamiento, el primer KO de cada luchador dura 2 s; al jugar dura 3 s. Cada KO siguiente suma 1 s y la cuenta vuelve a cero al empezar otra ronda. Caer por debajo del escenario, al agua o a la lava elimina al luchador. Gana quien quede en pie. Una caída simultánea de los últimos participantes produce un empate.

El menú **GangFight → Compilar** genera jugadores locales. Para macOS se configura ARM64. El destino Windows es x86-64. Instala el módulo de compilación correspondiente en Unity Hub.

Todo se genera por código: mallas, texturas de los escenarios, sonidos y música. Los luchadores son una sola malla suave con huesos (`DoughBody.cs`, modelada con las formas de `Clay.cs`) que sigue a los cuerpos físicos y dobla codos y rodillas cada cuadro (`DoughFigure.cs`). La ropa y el pelo (`Outfits.cs`) se cortan de esa misma forma, así que tienen volumen y se doblan con el cuerpo; faldas y capas se mecen con las piernas y la carrera. Ojos, máscaras y pintura de catrina son capas delgadas pegadas a la cabeza. Los retratos de la interfaz son fotos del mismo modelo tomadas en un estudio con luz propia (`Portraits.cs`), con fondo transparente. Usan el shader `Resources/Shaders/GangFightGummy.shader` ajustado como masa y tela mate: sobre la iluminación PBR de URP, la luz envuelve el lado en sombra con un tono más cálido y la tela tiene un brillo suave en la orilla. Los materiales de los escenarios son PBR procedurales (`Runtime/Stages/Surfaces.cs`): concreto, impermeabilizante, yeso pintado, madera con pintura descarapelada, cantera, tezontle, talavera, roca, metal oxidado, lava, corteza y suelo, cada uno con mapa de normales y rugosidad, generados en paralelo al cargar el escenario (menos de 1.3 s por escenario). El render usa URP con sombras suaves, oclusión ambiental, luz ambiental con rebote de color, una sonda de reflejos capturada al armar cada escenario, cielo con nubes iluminadas, luna y vía láctea, agua con reflejo plano en tiempo real y refracción, neblina, haces de luz con polvo, cáusticas, público animado por shader, bloom con suciedad de lente, tonemapping ACES, viraje de color, grano y aberración cromática por escenario. Los archivos del pipeline están en `Assets/GangFight/Settings` (incluye un renderizador sin oclusión ambiental para la cámara del reflejo del agua), los shaders en `Assets/GangFight/Resources/Shaders` y las plantillas de material en `Assets/GangFight/Resources/Materials`; `GangFight → Configurar gráficos y controles` las vuelve a crear.

## Jaguar: la red campeona

**Jaguar** es el rival más fuerte del juego. Es una red neuronal que aprendió sola a encadenar golpes, noquear, alzar y lanzar fuera del escenario. En 12.600 rondas de prueba ganó el 97,5 %, y el 97,4 % contra la CPU difícil. Le gana 63 de cada 100 rondas a la versión anterior y hace patadas voladoras. Sale en el selector después de las CPU y juega en todos los escenarios con 2, 3 o 4 luchadores. Para empezar directo contra ella:

```
--gf-play --gf-seats keyboard,jaguar
```

Se entrena con un simulador propio (`--gf-mode dojo`, sin ML-Agents) y PyTorch. La explicación completa, con la bitácora y las pruebas, está en [docs/Jaguar.md](docs/Jaguar.md). La lista de todas las redes del proyecto, en orden de fuerza, está en [docs/Redes.md](docs/Redes.md).

## Treashure hunter

**Treashure hunter** es la política recurrente V6 del paso **130.473.926**, entrenada en la última continuación contra Jaguar fase 10. Puedes iniciar una partida desde el ejecutable de macOS.

```sh
builds/macOS/GangFight.app/Contents/MacOS/GangFight --gf-play --gf-seats keyboard,model6:TreashureHunter --gf-stage plataforma
```

Las ocho políticas previas de esta línea se conservan para reproducir los experimentos. Las opciones **macOS para entrenamiento** y **Linux para entrenamiento** las incorporan al jugador de entrenamiento para que sus roles históricos sigan disponibles. [Registro de entrenamiento](entrenamientos.md#ppo--recompensa-completa-contra-jaguar--8-y-9-de-diciembre-de-2026)

## Bot genético: reglas con genes evolucionados

El selector de rivales incluye tres bots entrenados con un algoritmo genético: **Genético grupo** (`genetic:Grupo`), **Genético S46** (`genetic:S46g300`), el campeón, y **Genético S48** (`genetic:S48`), el que más noquea y lanza. No son redes neuronales. Cada uno es un genoma de 15 genes y 8 maniobras. **Genético duelo** (`genetic:Duelo`) y **Genético S45** (`genetic:S45g400`) salieron del selector, pero siguen disponibles por su rol, por ejemplo con `--gf-seats`.

- **Genes base:** ajustan reglas parecidas a las de `chase` y `edge`, como a qué distancia agarrar o atacar, cuánto margen dejar al borde, el ritmo de patadas, cabezazos y puñetazos, y cuánto sostener un agarre.
- **Maniobras:** cada una es una secuencia corta de controles con su condición de disparo (distancia, en el aire o en el suelo, rival en KO, cerca del borde, agarrando) y su probabilidad.

Las maniobras permiten que el bot descubra combinaciones propias. **Genético duelo**, por ejemplo, encontró una embestida que avanza mientras patea, da un cabezazo, alza los brazos y agarra, todo en la misma decisión, a 1,4–1,9 m del rival.

El bot juega con los mismos 10 controles que una persona y decide a 25 Hz. Para iniciar directamente contra ellos:

```
--gf-opponents genetic:S46g300
```

Para verlos pelear sin jugar, `--gf-seats` acepta roles además de `cpu1`, `cpu3` y demás. Por ejemplo, `--gf-play --gf-seats genetic:S46g300,genetic:Grupo,genetic:S48,cpu3` arma una pelea solo de CPUs con los tres bots genéticos del selector. También acepta `model6:TreashureHunter`.

Los genomas son JSON legibles en `Assets/GangFight/Resources/Genomes/`. Un archivo `Genomes/<Nombre>.json` junto al ejecutable tiene prioridad, y `genetic:<Nombre>` lo carga sin recompilar.

**Duelo** y **Grupo** se entrenaron en la plataforma con la física de entrenamiento (sin `--gf-brawl`). Usaron población 32, 16 rondas por individuo y generación, torneo con elitismo, cruce uniforme, mutación gaussiana y reparto de aptitud por nichos de comportamiento. El rival de cada ronda sale de un ciclo fijo de `chase`, `edge`, `random` y `passive`. **Grupo** además peleó rondas de 3 y 4 luchadores, y se le castigaba caer, mucho más si quedaban rivales arriba.

Evaluación congelada: 200 rondas por rival, semilla 777001, plataforma estándar, sin ventilador, 60 s por ronda. Entre paréntesis va el intervalo de Wilson del 95 %.

| Rival | Genético duelo | Genético grupo |
| --- | --- | --- |
| `chase` | **97,5 %** (94–99) | 81,5 % (76–86) |
| `edge` | **87,0 %** (82–91) | 79,5 % (73–85) |
| `random` | 88,5 % | **93,5 %** |
| `passive` | **97,0 %** | 94,0 % |
| `chase` + `edge` (3 luchadores; al azar 33 %) | 37,9 % (31–45) | **47,0 %** (40–54) |
| `chase` + `edge` + `random` (4; al azar 25 %) | 29,5 % (24–36) | **43,0 %** (36–50) |
| Duelo directo entre ambos | **73,5 %** | 25,5 % |

### Genético S45: física de pelea contra las redes del equipo

**Genético S45** es el campeón en peleas de 3 y 4 luchadores. Partió de **Duelo** y **Grupo** y evolucionó 400 generaciones con la física completa de pelea (`--gf-brawl`), la misma que al jugar. Tardó 9 h en una laptop con 8 arenas en paralelo y simuló 204.800 rondas.

Sus rivales salieron de un torneo con física de pelea entre todos los modelos y bots: 1 contra 1 y peleas de 4 balanceadas, 814 rondas. Quedaron los cuatro mejores que no son genéticos: `model:NN_V4_10M`, `brawler:2`, `brawler:3` y `model5:NN_V5_10M`. Cada generación pelea contra cada uno en duelo, contra dos parejas (3 luchadores) y contra dos tríos (4 luchadores). `brawler:1` y `model:NN18860266` quedaron fuera del entrenamiento para medir el sobreajuste.

Evaluación con física de pelea: 100 rondas por rival, semilla 777001, plataforma estándar, 60 s por ronda. Entre paréntesis va el intervalo de Wilson del 95 %.

| Rival | Genético duelo | Genético grupo | Genético S45 |
| --- | --- | --- | --- |
| `model:NN_V4_10M` | 26 % (18–35) | 28 % (20–37) | **51 %** (41–61) |
| `brawler:2` | 39 % (30–49) | 64 % (54–73) | **72 %** (63–80) |
| `brawler:3` | 43 % (34–53) | 68 % (58–76) | **70 %** (60–78) |
| `model5:NN_V5_10M` | 28 % (20–37) | 31 % (23–41) | **61 %** (51–70) |
| `brawler:1` (no visto) | 45 % (36–55) | **76 %** (67–83) | 69 % (59–77) |
| `model:NN18860266` (no visto) | 45 % (36–55) | 43 % (34–53) | **61 %** (51–70) |
| `NN_V4_10M` + `brawler:3` + `NN_V5_10M` (4; al azar 25 %) | 3 % (1–8) | 22 % (15–31) | **31 %** (23–41) |
| `brawler:1` + `NN18860266` + `brawler:2` (4, no vistos) | 9 % (5–16) | 34 % (25–44) | **51 %** (41–61) |

Contra los rivales que no vio rinde igual que contra los de entrenamiento, así que no hay señal de sobreajuste. Los cortes de las generaciones 100, 200 y 300 quedan cerca de S45 dentro del margen de error; S45 es el único que gana la mitad de los duelos contra `NN_V4_10M`.

### Genético S46: noquear, lanzar y sacar

**Genético S46** partió de S45 y evolucionó otras 400 generaciones con los mismos rivales y la física de pelea, pero con bonos nuevos en el *fitness* para que aprenda a rematar. Antes tiraba al rival al suelo y se quedaba esperando a que se levantara.

| Bono | Valor | Tope por ronda |
| --- | --- | --- |
| Lanzar a un rival (no a un objeto) | +0,03 | 0,09 |
| Noquear a un rival | +0,06 | 0,18 |
| Noquearlo y sacarlo de la plataforma en menos de 4 s | +0,25 | 0,5 (junto con el siguiente) |
| Noquearlo, lanzarlo en menos de 3 s y que ese lanzamiento lo saque | +0,5 en lugar del anterior | 0,5 |

Todos los bonos juntos, golpes incluidos, suman como máximo 0,97, menos que ganar (1), para que el bot no prefiera lucirse a ganar. `CombatTracker` (en `Runtime/Genetic/`) cuenta los eventos por luchador.

El mejor genoma de toda la corrida salió en la generación 71 con suerte (16 rondas por individuo dan mucho ruido), así que los cortes de 100 a 400 eran el mismo. Se evaluó además al mejor de las generaciones 200, 300 y 400, y ganó el de la 300. Misma evaluación que S45:

| Rival | Genético S45 | Genético S46 |
| --- | --- | --- |
| `model:NN_V4_10M` | 51 % (41–61) | **54 %** (44–63) |
| `brawler:2` | 72 % (63–80) | **89 %** (81–94) |
| `brawler:3` | 70 % (60–78) | **84 %** (76–90) |
| `model5:NN_V5_10M` | **61 %** (51–70) | 53 % (43–62) |
| `brawler:1` (no visto) | 69 % (59–77) | **80 %** (71–87) |
| `model:NN18860266` (no visto) | 61 % (51–70) | **63 %** (53–72) |
| `NN_V4_10M` + `brawler:3` + `NN_V5_10M` (4; al azar 25 %) | **31 %** (23–41) | 28 % (20–37) |
| `brawler:1` + `NN18860266` + `brawler:2` (4, no vistos) | **51 %** (41–61) | 34 % (25–44) |

S46 completa 0,59 combos de noqueo, lanzamiento y fuera por ronda, contra 0,41 de S45 (+44 %), y agota el tiempo en la mitad de rondas que S45 (13 contra 29 de 800). Noquea menos (1,2 contra 2,1 por ronda), pero aprovecha mejor cada noqueo. Gana más duelos y pierde en peleas de 4: la agresividad lo expone cuando hay varios rivales. Por eso quedan los dos.

### Genético S47 y S48: castigar que lo noqueen

S46 se exponía mucho: para buscar el combo dejaba que lo noquearan. Dos corridas más intentaron corregirlo. Ambas usaron la física de pelea y un *fitness* que castiga cada noqueo recibido. También bajaron los bonos de combate: lanzar +0,03, noquear +0,04, noquear y sacar +0,1, y noquear, lanzar y sacar +0,2. Las dos usaron la rutina de cargar y lanzar de la CPU difícil (`-CpuToss`): al cargar a un rival con las dos manos, el genético la usaba. V5, el rival más caro, solo aparecía en su duelo y en un trío (`-SparseLast`).

- **S47** partió de S45 y corrió 320 generaciones contra `brawler:1`, `brawler:2`, `brawler:3` y V5. Usó la versión 6 de las reglas: −0,1 por noqueo recibido, con un tope de −0,3 por ronda. Su mejor corte fue el de la generación 100.
- **S48** partió de cero, desde `chase` y `edge`, con el castigo doble de la versión 7: −0,2 por noqueo, con un tope de −0,6. Sus rivales fueron `brawler:2`, `brawler:3`, S46 y V5. Corrió 837 generaciones. Aprendió a lanzar hasta después de la 600. **Genético S48** es su corte de la generación 800 sin la rutina de la CPU: así lanza con sus propias maniobras. En 446 rondas ganó lo mismo con y sin la rutina.

**Análisis global.** Todos los genéticos pelearon contra los bots y redes del equipo, y todos contra todos, con 75 rondas por enfrentamiento: 7965 rondas, sin ventilador, semilla 777001 y física de pelea.

| Genético | Contra bots y redes | Todos contra todos | Noqueos por ronda | Lanzamientos por ronda |
| --- | --- | --- | --- | --- |
| **S46** (`S46g300`) | **56,7 %** | **66 %** | 1,30 | 4,30 |
| S47 (corte 100) | 54,8 % | 62 % | 1,59 | 1,75 |
| S47 (corte 25) | 52,5 % | 57 % | 1,26 | 2,39 |
| S45 (`S45g400`) | 44,7 % | 47 % | 1,84 | 3,70 |
| **S48** (corte 800, sin la rutina) | 43,5 % | 43 % | **2,27** | 3,23 |
| S48 (corte 230) | 42,6 % | 45 % | 1,63 | 0,32 |
| Grupo | 41,4 % | 40 % | 1,62 | 0,51 |
| S48 (corte 186) | 37,2 % | 44 % | 1,11 | 0,68 |
| Duelo | 25,0 % | 43 % | 1,13 | 0,43 |

S46 sigue siendo el campeón. Le gana a todos los genéticos, aunque contra S47 (corte 100) apenas: 53 a 47. La forma principal de perder es que lo lancen fuera, y S46 es el que mejor lo resiste. Nadie le gana a Jaguar (0–8 %).

![Victorias por rival](docs/genetico/victorias.png)
![Todos contra todos](docs/genetico/todos_contra_todos.png)
![Cómo pierde cada genético](docs/genetico/fallas.png)

Para repetir el análisis, copia los genomas de `training/evolution/genomas/` y de `Assets/GangFight/Resources/Genomes/` en `builds/Windows-training/Genomes/`. Al de S48 cópialo también como `S48g800sin.json`. Después corre:

```powershell
python training/evaluation/genetico_global.py --repo . --player builds/Windows-training/GangFight.exe --output results/analisis-global
python training/evaluation/plot_genetico_global.py results/analisis-global/analisis.json
```

### Entrenar el genético

El entrenamiento corre dentro del jugador de Unity con `--gf-mode evolve`. Primero se compila el jugador de entrenamiento con **GangFight > Compilar > Windows para entrenamiento**, que lo deja en `builds/Windows-training/`. Después:

```powershell
.\training\evolution\evolve.ps1 -RunId principal-s45 -Rounds 16 -Seed 45 -Generations 400 -Brawl `
    -SeedGenomes Duelo,Grupo -Rivals model:NN_V4_10M,brawler:2,brawler:3,model5:NN_V5_10M -Arenas 8
```

- `-Rivals` recibe cuatro roles: cualquier bot o modelo, salvo MiniZero, que solo juega 1 contra 1. Sin `-Rivals` usa `chase`, `edge`, `random` y `passive`.
- `-Brawl` entrena con la física completa de pelea.
- `-SeedGenomes` arranca desde genomas campeones en vez de desde cero.
- Cada una de las 8 arenas tiene fija una combinación de rivales, porque los modelos se cargan al crear la arena.

La corrida se guarda en `results/<RunId>/`:

- `generations.csv`: una fila por generación, con columnas `win_*` por combinación de rivales.
- `best.json`: el mejor genoma.
- `best_g0100.json`, `best_g0200.json` y así: el mejor cada 100 generaciones, para comparar cortes.

Se pausa con `evolve.ps1 -RunId <RunId> -Pause`, que termina la generación en curso, y se retoma con `evolve.ps1 -RunId <RunId>`, que lee los parámetros de `config.json`. Las gráficas salen con:

```powershell
python training/evaluation/plot_evolution.py results/principal-s45
```

`winrates.png` separa duelos, peleas de 3 y 4, y rondas con tiempo agotado, con media móvil de 25 generaciones. Para jugar contra un genoma nuevo, cópialo como `Genomes/<Nombre>.json` junto al ejecutable y usa `genetic:<Nombre>`.

En los escenarios distintos de la plataforma, el bot calcula la distancia al borde como si la arena fuera un cuadrado de `HalfSize`, así que sus reglas de borde son aproximadas. Al jugar, la física completa de pelea también es distinta de la que vio al entrenar. El detalle del entrenamiento está en [entrenamientos.md](entrenamientos.md#algoritmo-genético).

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

[Diseño y límites](docs/MiniZero_v3_rivales_variados.md) · [Resultados](training/minizero/physx-v3-mixed/RESULTADOS.md). Menú **GangFight → Entrenamiento → Entrenar MiniZero v3 con rivales variados**; en la preparación de la pelea es **MiniZero v3** (rol `minizero-v3-policy`). Los pesos anteriores se conservan. La selección se decide antes de la prueba final: publicar la candidata por separado no implica que sea superior a v2.

## MiniZero v2: primera red entrenada en PhysX

La candidata está disponible para duelos como **MiniZero v2** en la preparación de la pelea. Se entrenó desde cero durante 512 episodios con física real y se evaluó en 120 rondas separadas: ganó 16/20 contra el pasivo normal y 8/20 contra el perseguidor, frente a 0/20 y 3/20 de la v1 en las mismas condiciones. Es un calentamiento actor-critic con recompensa auxiliar; aún no entrena con MCTS ni autojuego AlphaZero.

[Entrenamiento, método y límites](docs/MiniZero_v2_entrenamiento.md) · [Resultados completos](training/minizero/physx-v2-seed42/RESULTADOS.md). El menú **GangFight → Entrenamiento → Entrenar MiniZero v2 en fisica real** ejecuta la corrida; conserva los archivos existentes. Los pesos y las opciones v1 permanecen disponibles. La candidata usa el rol `minizero-v2-policy`.


### AlphaTemp: modelo actual de nuestra familia

La única opción de esta familia en la preparación de la pelea es **AlphaTemp** (rol `alphatemp`), que reemplaza a Alpha de borde. Usa una respuesta densa de 348 entradas con temperatura y un proxy de 347 entradas; ambos modelos vienen incluidos. Solo admite duelos 1v1 en Plataforma. Los CPU, Jaguar, genéticos y modelos de los compañeros se conservan. [Arquitectura, selección y límites](docs/AlphaTemp.md). Las secciones de MiniZero/Albatross anteriores se conservan como historial de investigación; sus nombres no son opciones adicionales del selector actual.

## Minibenchmark AlphaZero adaptado (MiniZero v1)

Se incluye una red pequeña de política y valor entrenada en 256 episodios de autojuego, búsqueda PUCT para acciones simultáneas y un modelo planar simplificado del duelo. En la preparación de la pelea, para un duelo en la plataforma, **MiniZero** elige con búsqueda y **MiniZero red sola** usa la misma red sin búsqueda. Es una referencia experimental inicial; no es el AlphaZero de DeepMind ni una simulación exacta de PhysX.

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

Para practicar el duelo contra el muñeco en una arena de 7,6 m de lado, agrega `--gf-mode passive --gf-half-size 3.8 --gf-spawn-radius .75 --gf-fan 0` en los argumentos del juego. El radio indica la distancia al centro al iniciar la ronda. En un duelo, `.75` deja 1,5 m entre los dos luchadores. En el evaluador de checkpoints, usa `--half-size 3.8 --spawn-radius .75` para reproducir la misma geometría.

Los perfiles `training/config/v1_512x2_control.yaml` y `training/config/v1_512x2_lstm128.yaml` comparan dos capas densas de 512 unidades con y sin memoria. La variante recurrente añade una LSTM de 128 unidades y entrena con secuencias de 32 decisiones. Para evaluar cualquiera, pasa `--units 512 --layers 2` a `training/evaluation/evaluate_policy.py`. El evaluador lee la memoria del checkpoint y la reinicia cuando termina la ronda de cada agente.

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
| Todos contra todos | `duelo.yaml` | `--gf-mode ffa --gf-opponents edge,model:OZY_NN,random` |
| Tamaño y ventilador variables | `arena_variable.yaml` | `--gf-mode ffa --gf-opponents edge,chase` |

`--env-args` va al final. Añade `--gf-arenas 2` a los argumentos del simulador para probar dos arenas por proceso. En un todos contra todos puedes alternar oponentes cada ronda con `--gf-opponent-pool edge,chase,model:OZY_NN`. El entrenador inicia sus propios procesos con `--num-envs`. Pon `--resume` antes de `--env-args` con el mismo identificador para retomar un punto de control. Para cambiar de etapa, usa un identificador nuevo e indica `--initialize-from ID_ANTERIOR`. Las ramas, dimensiones y frecuencia de la interfaz deben coincidir. Para comprobar la reanudación, revisa que el contador supere el último paso guardado.

El ONNX final queda en `results/ID/GangFightFighterV4.onnx`. Copia los modelos de esta versión a `Assets/GangFight/Resources/Policies/V4/`. Reconstruye el ejecutable para usarlos en Docker como `model:Nombre`. Inicia una corrida nueva para observaciones V4: los checkpoints V3 de 86 entradas no se pueden reanudar con 526 entradas. Los controles y las repeticiones de combate conservan la versión 3.

En este Mac con Apple Silicon se compiló el simulador Linux x86-64, pero Mono falló al arrancarlo bajo emulación. La prueba de integración de combate V2 completó una corrida corta y exportó ONNX con el jugador macOS ARM64 sin gráficos y el entrenador en Docker, comunicados por un puerto publicado solo en `127.0.0.1`. [Incidencia de arranque de Mono en Docker AMD64 sobre Apple Silicon](https://github.com/mono/mono/issues/21423)

## Medir y comparar

El evaluador enfrenta bots y políticas congeladas. El primer rol es el evaluado. Para cada semilla, rota las posiciones iniciales. Guarda eventos, registros del jugador, resultados por ronda y un resumen con tasa de victorias e intervalo de Wilson. Usa rivales y semillas diferentes para seleccionar e informar resultados.

```sh
docker run --rm --platform linux/amd64 \
  --mount "type=bind,source=$PWD/results,target=/results" \
  --entrypoint python gangfight:local /opt/gangfight/evaluation/evaluate.py \
  --player /opt/gangfight/build/GangFight.x86_64 \
  --roles model:OZY_NN,edge --rounds 200 --seed 9001 \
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

## Equipo

| Integrante | Qué hizo |
| --- | --- |
| [israSanchezFal](https://github.com/israSanchezFal) | El juego jugable: luchadores, físicas de pelea, escenarios, interfaz, sonido, mandos, juego en red y versión web. También la red Jaguar y el Dojo. |
| [ozycepeda](https://github.com/ozycepeda) | El repositorio base, las redes PPO con ML-Agents y los experimentos con objetos y recompensas. |
| [parisschool](https://github.com/parisschool) | MiniZero y Albatross: planificación con búsqueda y modelado del rival. También el primer soporte para mandos. |
| [Samirsigno](https://github.com/Samirsigno) | El bot genético: reglas con genes evolucionados, en duelo y en grupo. |

## Uso de inteligencia artificial

Todo el equipo usó asistentes de IA para programar y documentar. Israel trabajó con Claude Code; Claude aparece como coautor en sus commits del 28 de noviembre al 7 de diciembre de 2026. Los demás integrantes usaron ChatGPT, que no deja huella en el historial de git. Cada integrante revisó, probó y decidió qué entraba al repositorio.

## Licencia

El código y los recursos propios del equipo se distribuyen bajo la [licencia MIT](LICENSE). Los paquetes de Unity y de terceros que usa el proyecto conservan sus propias licencias.
