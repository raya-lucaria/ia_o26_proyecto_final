# Guía rápida de Dwarf Fortress — resumen operativo

Resumen de la **Quickstart guide** del Dwarf Fortress Wiki (versión **v53.17**, la misma que
usamos en el proyecto). Fuente: <https://www.dwarffortresswiki.org/Quickstart_guide>, copia
guardada en `benbenuto/Quickstart guide - Dwarf Fortress Wiki.html`.

Todo lo que está en las secciones 1–13 sale de la guía. Lo que **no** dice la guía está aislado
en la sección 14, para que no confundamos dato con suposición.

> La guía abre con su propia advertencia: *«losing is fun»*. Da por hecho que vas a perder varias
> fortalezas antes de terminar el tutorial. Para nosotros eso no es filosofía: es la tasa base
> contra la que hay que comparar al agente.

---

## 1. Notación de teclas

- Las teclas son **sensibles a mayúsculas**: `t` es la tecla sin shift, `T` es Shift+t. Hacen
  cosas distintas.
- Teclas en secuencia: `abC` = pulsa `a`, luego `b`, luego Shift+`c`. Los separadores `,` o `-`
  significan lo mismo que nada: en secuencia.
- `+` sí significa simultáneo: `Shift+Enter`.
- Se pueden ver y cambiar en **Settings → Keybindings**.
- `Esc` o clic derecho = volver atrás. En el nivel más alto, `Esc` abre el menú de opciones.
- Rueda del ratón = scroll de una línea; `Shift`+rueda = una página; `Ctrl`+rueda = zoom.

## 2. Generación del mundo

Los mundos son **siempre procedurales**: no existe un mundo «estándar». Hay que **esperar a que
termine de generarse**; cortar la historia antes limita los materiales disponibles para embark y
comercio.

Ajustes recomendados para la primera partida (*Create new world*):

| Opción | Valor |
|---|---|
| World map size | Medium |
| History length | 100 años |
| Number of Civilizations | Medium |
| Number of Sites | Medium |
| Number of Beasts | **Low** |
| Natural Savagery | **Very Low** |
| Real world extinct creatures | Untamed wilds |
| Mineral Occurrence | **Everywhere** |

Al terminar: *Play now* → el juego guarda el mundo, pide tipo de partida → **Fortress**. Simula
dos semanas de actividad y ofrece el tutorial.

**El tutorial dentro del juego es bueno y la guía recomienda fuertemente jugarlo al menos una
vez.** Elige sitio, enanos y suministros por ti. Se puede repetir cualquier parte con el botón
`?` junto al minimapa, que además da guías no interactivas de muchas partes del juego. Si una
ventana del tutorial tapa la interfaz, se enrolla con `^`.

## 3. Embark: elegir el sitio

> **Trampa importante:** el tooltip del mundo solo muestra la casilla bajo el cursor, pero el
> área de embark cubre varias casillas y puede contener **varios biomas**. Hay que inspeccionar
> **todas** las casillas: una puede tener acuífero o bioma maligno y no aparecer en el resumen.

Criterios para la primera fortaleza:

**Obligatorios**
- **SIN acuífero** (o a lo mucho ligero; uno *heavy* «garantiza Fun», o sea desastre).
- **Árboles**: Woodland o Heavily Forested; mínimo sparsely forested.
- **Surroundings**: Serene o calm; en todo caso **ningún bioma maligno ni salvaje**.
- **Río, arroyo o riachuelo.**
- La lista de metales **debe incluir hierro**; más metales, mejor.

**Deseables (no busques el sitio perfecto)**
- Temperatura Warm o Temperate.
- Clay / Sand / Soil: hace el cultivo mucho más fácil, y habilita cerámica o vidrio.
- Capa de **flux stone**: necesaria para industria de acero.
- **Vecinos**: evitar torres, goblins o grupos en guerra contigo. **Las torres no aparecen en la
  lista** — hay que revisar los iconos del mapa. (También se pueden desactivar los enemigos por
  completo, ver §4.)
- Mismo continente que una civilización enana activa.

**Herramienta de búsqueda**: botón *Find embark location* (con el mapa alejado). Al terminar,
`Esc` para ver resultados: rectángulo verde o X verdes = coincidencia; amarillo o X rojas =
parcial. *Choose origin civilization* lista las civilizaciones enanas. El área de embark se
redimensiona con las flechas arriba a la izquierda; **4×4 es el default y es razonable**, pero
conviene cambiarlo para esquivar un bioma malo.

Causas comunes de coincidencia parcial:
- «Calm» es raro — prueba «Wilderness».
- «≤ Deep» no incluye «very deep» soil (bug 12171); prueba «N/A» pero verifica que algo de suelo
  haya (clay y sand cuentan).
- «No aquifer» aplica a **toda** el área; aun si unas casillas tienen acuífero, otras no —
  recuerda cuáles para excavar ahí.

Si no encuentras nada aceptable, genera otro mundo.

## 4. Los 7 enanos y el equipo

La guía **recomienda explícitamente no complicarse**: en *Prepare for the Journey* elige
**Play Now!**, que da un set de equipo por defecto «razonablemente seguro». Dice que
*preparing carefully* «hace poca diferencia a largo plazo, especialmente sin experiencia sobre
qué cambiar».

**Pon `enemies` en `Off`** en los ajustes del panel derecho (para la primera partida).

Lo que trae el embark por defecto, según la guía:
- **3 picos** → hasta 3 mineros (2 son suficientes para casi cualquier fortaleza).
- **5 semillas de plump helmet** → al inicio solo se siembra medio campo de 3×3.
- Comida y alcohol sin preparar.
- Animales de tiro (son **pastadores**: necesitan pasto o mueren).
- El **carro** se puede desmontar y da **3 troncos**.
- Un yunque (revísalo: puede faltar, o un kea lo puede robar).

Labores mutuamente excluyentes: **Mining, Wood Cutting y Hunting** — un enano solo puede tener
una activa. No hagas minero a tu único leñador.

## 5. Primeras acciones al llegar

1. **`Space` para pausar de inmediato.** No despauses todavía.
2. Mira alrededor con `wasd`, sube y baja z-levels con la rueda, `Ctrl`+rueda para zoom. `F1`
   regresa al carro. Fíjate en terreno, vegetación, minerales visibles y **dónde está el agua**.
   «Cuanto más cuidadosamente examines el sitio antes de romper tierra, mejor te irá.»
3. Botón de ciudadanos `u` (abajo a la izquierda) → pestaña **Others** muestra animales salvajes
   cercanos. Botón **Stocks** arriba = inventario.
4. El **carro es la zona de reunión inicial**. Si el área resulta insegura, designa otra zona de
   reunión de inmediato.
5. **Menú de labores `y`**: pon **Hunters** y **Fisherdwarves** en *nobody does this* — si no,
   esos enanos andarán solos afuera donde los matan, y además no harán nada útil como acarrear.
   Activa **Miners** para **dos** enanos (hay 3 picos).

### Cómo se controla a los enanos

**No se controlan directamente.** Tú *designas* trabajo y los enanos con la labor adecuada
deciden qué hacer. Consecuencias prácticas:

- Hay prioridades implícitas: si un enano tiene hambre, va a comer y luego excava.
- **Puedes designar cosas que nadie puede hacer** (área a minar sin nadie con labor de minería,
  o sin pico) y **el juego no siempre te avisa por qué** no se hace nada.
- Muchos detalles del *cómo* los decide el enano (por ejemplo qué tipo de artesanía produce).

Las labores se agrupan en **work details**. Se pueden poner en *«everybody does this»*. Al
trabajar, los enanos ganan habilidad → más rápido y mejor calidad; pero **cualquier enano sin
habilidad puede hacer cualquier labor** si tiene equipo y material, solo peor.

Labores que **no** vienen en los work details por defecto y hay que crear a mano:
Wood Burning, Furnace Operating, Armoring, Weaponsmithing, Blacksmithing, Metalcrafting,
Gem Cutting.

Utilidad externa que menciona: **Dwarf Therapist** (agrupa y ordena enanos por atributos,
preferencias, ánimo). La guía admite que la UI de gestión de enanos «es algo difícil de usar».

## 6. Excavar: el fuerte mínimo

### Tipos de excavación
- **Mining (`m`)**: quita paredes naturales de piso a techo en el z-level actual. No hace nada
  donde no hay pared natural.
- **Channeling (`u`)**: quita el *piso* natural y crea una rampa (▲) en el nivel de abajo. En el
  nivel actual ves ▼, que indica rampa en el nivel inferior.

Designar: `m` → `m` (minar) o `u` (canalizar) → dibuja rectángulo → despausa con `Space`.

> **Peligro del channeling:** solo haz pozos de **1 z-level** de profundidad salvo que sepas lo
> que haces. Un pozo de varios niveles solo tiene rampa de subida en el nivel más bajo, y los
> enanos **no pueden salir**. No existen «rampas hacia abajo»: la ▼ es una rampa del nivel de
> abajo. Excavar la entrada desde la superficie es una de las pocas veces que necesitarás
> canalizar.

### Secuencia de excavación
1. **Entrada** cerca del carro (para acarrear suministros rápido).
   - Si hay acantilado o colina: solo mina (`m`) hacia dentro.
   - Si todo es plano: canaliza (`m`-`u`) un **3×3**, baja un z-level con `c` o la rueda, y mina
     hacia una pared del pozo.
   - Las escaleras también sirven de entrada, **pero los canales permiten entrar carros**.
2. **Pasillo de entrada** de 1 casilla de ancho y **al menos 10 de largo, idealmente 20**. Este
   pasillo define la frontera entre dentro y fuera: **quieres que sea la única entrada**, para
   defender un solo hueco.
3. A media altura del túnel, un cuarto **5×5** conectado con un paso de **3 casillas de ancho**
   (esto es para el depósito comercial). Ensancha el túnel principal a 3 casillas desde ese
   cuarto hasta la salida. **La curva también debe ser de 3 casillas** o los carros no pasan.
4. Al final del túnel, un cuarto pequeño para la **escalera principal**. Dos casillas más allá,
   un cuarto grande para el **almacén general**, conectado por un paso angosto.

### Dimensiones (lo único fijo)
| Cosa | Tamaño |
|---|---|
| Paso para carros | 3 de ancho (incluidas las curvas) |
| Trade depot | 5×5 |
| Talleres (casi todos) | 3×3 |
| Cuartos de almacén | 11×11 es razonable |
| Dormitorios comunes | lo que quepa el mueblaje |
| Pasillos | 2 de ancho basta; muchos aguantan 1 |
| Escaleras | más de 3 casillas por piso es rarísimo; 3×3 es exagerado salvo capital de 300 habitantes a 20 años |

El límite real es el tráfico y **cuánto tardan los mineros**: excavar en suelo es mucho más
rápido que en piedra.

### Seguridad al minar
- **No excaves hacia el agua.** Los enanos nadan mal y no sobreviven una inundación subterránea.
- Es seguro minar *junto* al agua subterránea dejando **al menos 1 casilla de pared**.
- Se puede minar un z-level bajo un río, pero hay que designar casilla por casilla porque DF
  cancela automáticamente la excavación de casillas «damp» recién reveladas (damp = adyacente a
  agua, incluso en otro z-level).
- **El agua fluye en diagonal** — una esquina mal hecha inunda.
- No excaves en piedra **damp** ni **warm**: pueden estar conteniendo agua o lava.

### Escaleras
Cada z-level es piso + pared. Las escaleras «down» perforan pisos; las «up» perforan paredes;
las «up/down» ambas. Al designar una escalera, el nivel superior queda down, los intermedios
up/down y el inferior up. Comando: `m`-`t`, clic en el piso, baja un nivel, clic otra vez.

### Cómo meter a los enanos
No los puedes mover directamente. Dos palancas:
- **Zona de reunión** (`z` → *Meeting Area* → rectángulo → Accept). **El área debe estar ya
  excavada** antes de designarla.
- **Almacenes**: dicen a los enanos dónde poner las cosas, y empiezan a acarrear.

Zona de reunión temporal: dos z-levels bajo la superficie, pasillo de 3 de ancho (1–2 de largo)
y un cuarto de **5×5 a 7×7**, dejando espacio para ampliar. No lo hagas muy chico o los animales
hacinados se pelean.

### Almacenes (`p`)
`p` → rectángulo → Accept → `+` junto a *Custom* para elegir qué acepta.

**Para el almacén general: activa todo EXCEPTO Corpses, Refuse, Stone, Gems y Wood.** (Primero
«All» arriba a la izquierda, luego por cada tipo a excluir, «None» arriba al centro.)

Esto es crítico: si no excluyes madera, piedra, basura y cadáveres, **el almacén se llena de
inmediato y los talleres se atascan** porque los enanos no tienen dónde guardar nada.

Cada casilla guarda **un** ítem (o una pila, o un contenedor: barril, bin, bolsa). Qué va en qué
contenedor solo se aprende por experiencia o leyendo el wiki, pero normalmente los enanos lo
resuelven solos si hay contenedores libres.

### Basura (refuse) vs. vertedero (garbage)
Son **cosas distintas**:
- **Refuse** = lo que se podre. Almacén `p` de **al menos 5×5**, **afuera y al aire libre**, o
  tendrás **miasma**. Si no desactivas *Refuse → Item types → Remains*, se llena rapidísimo de
  restos de bichos.
- **Garbage dump** = cualquier cosa que designes para que la lleven ahí, incluso cosas valiosas.
  Zona `z` → *Garbage Dump* de **1×1 — trátalo como obligatorio**: en una zona de vertedero caben
  infinitos ítems por casilla, y entre más casillas tenga, más difícil será encontrar algo
  después. Volcado masivo: `i`-`p`. Lo volcado queda **forbidden**; se libera con `i`-`F`.

Nota de eficiencia: los enanos cargando piedra se mueven **muy** lento. No designes 50 rocas de
golpe. **Las piedras en el suelo no estorban el movimiento**, así que no hace falta limpiar cada
cuarto nuevo.

## 7. Comida y bebida

Los enanos necesitan suministro **constante** de comida y bebida; la cantidad disponible sale en
la barra de estado arriba. Pueden **comer casi todo crudo**, incluidas las plantas.

### Cultivo
- Cuarto en **capa de suelo** (sand, clay, loam, silt, peat, ooze), accesible desde dentro.
  **5×5** para empezar, dejando espacio para ampliar.
- Necesita **lodo o suelo**. Si tu sitio no tiene capa de suelo, hay que **irrigar** para hacer
  lodo sobre piso de piedra.
- Parcela: `b`-`o`-`f`-`p`, de **3×3**, pegada a la pared para dejar sitio a más parcelas.
- **Al menos un enano con el work detail Planters** o la parcela ni se construye (por defecto
  está en *everybody does this*).
- **Configura plump helmets en las CUATRO estaciones.** Hay que entrar a cada pestaña de
  estación; si no, el campo queda ocioso 3/4 del año. ← error clásico.
- Símbolos ASCII: parcela vacía `≈`, sembrada `═`, lista para cosechar = el símbolo de la planta.

**Por qué plump helmet**: al fermentarla produce **2 semillas de 1 planta**, así que el ciclo se
autosostiene. Es «una excelente elección para una fortaleza principiante».

### Bebida
Más problemática que la comida porque requiere preparación. Puntos clave:
- Se puede designar una zona `z` de *water source* en un lago o río, **pero los enanos privados
  de alcohol se vuelven lentos e infelices**, y salir a beber afuera es peligroso (animales
  salvajes). **Un alambique es la solución.**
- Alambique: cava 3×3 junto a la parcela, `b`-`o`-`f`-`l`, elige material (un tronco).
- La labor de brewing está activa en todos los enanos por defecto.
- Tarea: clic en el alambique → *Add new task* → *Brew drink from plant*. **No funciona sin
  barriles o rock pots vacíos.**
- **Hay que empezar a fermentar en los primeros seis meses.**

**Números de bebida:**
- Cada bebida consume **1 barril + 1 planta comestible**.
- **Cada planta rinde 5 unidades (raciones) de alcohol.**
- **30 unidades alcanzan para un año** — «los enanos no beben tan seguido».
- 5 barriles son suficientes al inicio, pero después **necesitarás muchos más**; «casi no puedes
  tener de sobra» ni de barriles ni de bins.
- Alternativa a los barriles de madera: **rock pots** en un Craftsdwarf's workshop (labor
  Stonecrafting). Ahorra madera, que sí es indispensable para camas y carbón vegetal.

### Cocina
- Cocina 5×5 con `b`-`o`-`f`-`k`, almacenes de comida alrededor; desactiva Food en el almacén
  general para que la comida migre.
- En el menú `y` → **Kitchen**: **desactiva cocinar plantas** y activa fermentarlas (para que
  solo se usen en alcohol). **Desactiva cocinar bebidas alcohólicas** o los cocineros
  desperdiciarán el licor. (Única excepción: mucho alcohol y poca comida.)
- Comida preparada usa **2 ingredientes (easy), 3 (fine) o 4 (lavish)**. Cocinar easy entrena más
  rápido; lavish deja más contentos a los enanos. Estrategia: easy hasta subir habilidad, luego
  lavish.
- La comida cocinada y el alcohol **no se echan a perder** si están bien almacenados.

**Cuánto almacenar:** *«Diez veces el número de bebidas y comidas que enanos es más que
suficiente.»* No tiene sentido acumular 2000 unidades de vino.

**Segunda parcela recomendada** (3×3) para variedad, que evita que los enanos se queien:
sweet pods en primavera y verano, cave wheat o pig tails en otoño, plump helmets en invierno.

### Fuentes de emergencia
- **Recolección de plantas** (`g` sobre arbustos `"` en superficie): requiere work detail *Plant
  gatherers*, tarda, y **no siempre da algo comestible**.
- **Carnicería**: taller `b`-`o`-`f`-`b`; marca el animal con `u` → *Pets/Livestock* → icono de
  cuchilla.
- Activar pesca o caza — **pero antes revisa la pantalla `u` por bichos peligrosos**.

### Pasto
Los animales pastadores (incluidos los de tiro del carro) **mueren si los dejas sin pasto**.
Zona `z` *Pen/Pasture* sobre hierba, asignar animales con el icono arriba a la derecha. **Unos
10×10**, porque si no pisotean todo el pasto. Si piensas mantenerlos permanentemente necesitarás
pastos muchísimo más grandes; la alternativa es **sacrificar los animales grandes** por comida y
materiales.

## 8. Madera y materiales

- La madera es buen material inicial: ligera y fácil de conseguir.
- El **carro desmontado da 3 troncos** (clic en el carro → botón arriba a la derecha).
- Almacén de madera afuera, cerca de la entrada, chico (**5×3 ≈ 15 casillas**) porque es temporal.
- Designa talar con `l` **solo 3 a 5 árboles**: si designas muchos, los leñadores se pasan todo
  el tiempo talando y acarreando en vez de hacer otras cosas. Un árbol da varios troncos.
- Sin árboles: extiende la escalera a una capa de piedra (`m`-`t`) y mina un 5×5.
- **Regla de conservación: haz de piedra todo lo que puedas.** Solo unas pocas cosas exigen
  madera —**camas** y **carbón vegetal**—; para lo demás usa rock coffers y rock pots.
  (Las camas solo se hacen de madera, incluidos los hongos gigantes de las cavernas.)

## 9. Talleres

Casi todos son **3×3** y cuestan **1 unidad** de cualquier material. Primer nivel de talleres:
**mechanic's (`h`), stoneworker's (`t`), carpenter's (`p`), jeweler's (`j`)**, construidos con
`b`-`o`.

**Proximidad de almacenes importa**: entre más lejos esté el material, más tiempo pierden los
enanos caminando. Cava almacenes cerca (madera junto al carpintero, piedra junto al cantero y el
mecánico, gemas junto al joyero).

- Si una construcción queda *suspended*, clic → *Resume construction* (pasa cuando algo bloquea).
- Encola **2 mesas y 2 tronos/sillas** en el cantero desde temprano.
- Encola **2–3 carretillas (wheelbarrows)** en el carpintero (están al final de la lista) y
  sube *Max wheelbarrows* a 3 en el almacén de piedra. Hacen mucho más eficiente acarrear
  troncos y piedra.
- **Desactiva labores menores (como hauling) a los enanos con habilidades críticas**: minería,
  mampostería, arquitectura, carpintería, mecánica. Que hagan camas, puertas y componentes de
  trampas en vez de cargar piedra.
- Para encontrar lo que construiste: `P` (Places) → pestaña *Workshops* → lista de edificios con
  zoom.

### Órdenes de trabajo
Con un **manager** asignado, el menú `o` (*Work orders*) permite encolar por nombre. La guía
sugiere encolar: ~4 camas, **al menos 4 mesas, 8 tronos/sillas y 4 puertas**, más chests/coffers
y cabinets si quieres.

## 10. Enanos: migrantes, dormitorios, nobles

### Migrantes
**Entre 5 y 15 migrantes en las primeras 2 oleadas, que llegan durante la segunda y tercera
estación.**

### Dormitorios
Dormir en el suelo hace que los enanos se vuelvan **gradualmente menos felices**.

- **Ruido**: minería y tala molestan a quien duerme a menos de **8 casillas**. Soluciones: poner
  los dormitorios al final de un pasillo de **≥8 casillas**, o bajar varios z-levels (**9 niveles
  desde la superficie es seguro**). Cuidado también con trabajos ruidosos directamente arriba o
  abajo.
- **Dormitorio común (recomendado al inicio)**: `z` → *Dormitory* → rectángulo; `b`-`f`-`b` para
  las camas. **3 o 4 camas bastan** para un dormitorio inicial.
- **Cuartos individuales**: cuarto de 2–4 casillas por cama, **puerta obligatoria** (`b`-`p`-`r`),
  `z` → *Bedroom* → botón **Multi** para marcar varios de golpe. Los enanos los reclaman solos.

Comparación que da la guía:

| Cuartos individuales | Dormitorio común |
|---|---|
| Enanos más felices con cuarto y muebles propios | Más fácil de montar y ampliar |
| Sube la riqueza percibida del fuerte | Dormir acompañado es **mucho más seguro** ante ataques |
| 1 enano por cuarto; **nadie puede dormir en cuarto ajeno aunque esté vacío** | Varios enanos por cuarto |
| 50 enanos → **50 camas** | 50 enanos → **~5 duermen a la vez**, ~10 camas bastan |

### Nobles y administradores (`n`)
Los tres puestos importantes al inicio:
- **Manager** → habilita las órdenes de trabajo (menú `o`). Simplifica mucho la producción.
- **Bookkeeper** → mantiene los conteos de inventario en la pantalla de Stocks. **Ponlo en la
  precisión más alta.**
- **Broker** → necesario para comerciar cuando llega una caravana.

Con el grupo de *Play Now!*: el **expedition leader** sirve de manager y broker; el **planter**
de bookkeeper.

**Manager y bookkeeper necesitan oficina para funcionar.** Cava 2 cuartos (de 1×3 a 5×5), pon
silla (`b`-`f`-`r`) y mesa (`b`-`f`-`t`) en cada uno, márcalos como *office* en `z` y asígnalos.
Verifica en `n` que el icono ya no esté rojo.

El *chief medical dwarf* no urge todavía (va con el hospital).

## 11. Comercio

- **Trade depot**: `b`-`T` en el cuarto 5×5 junto a la entrada. Cuesta **≥3 troncos o rocas**.
- **Accesibilidad**: hace falta un paso de **3 de ancho** desde el depósito hasta el borde del
  mapa. Si sale *«Their wagons have bypassed your inaccessible site»*, revisa:
  - ¿El paso mide menos de 3 casillas? Ensánchalo.
  - ¿Árboles bloqueando afuera? Tálalos.
  - ¿Rocas (`∞`) bloqueando? Desígnalas para alisar con `v`; parpadean `┼`.
  - ¿El acceso es solo por escaleras, o pusiste trampas en el camino? **Los carros no pasan por
    trampas ni escaleras**, aunque midan 3×3.
  - Un **camino pavimentado** (`b`-`n`-`o`) evita que crezcan árboles en la ruta del carro.
- **Las primeras caravanas no traen carro**: solo lo traen cuando tu fortaleza es **baronía**.
  Sin carro cargan mucho menos y te pueden comprar mucho menos.
- **Qué exportar**: lo que te sobre. Gemas y *finished goods* son buenas para principiantes.
- **Qué comprar, en orden de prioridad**: **comida y alcohol**. Luego ganado, semillas (vienen con
  bolsa gratis), picos, barriles, madera, bolsas, y cuerda + cubeta (para un pozo). **Revisa si
  te falta el yunque.** Conviene tener siempre algo de los 3 tipos de tela, gemas, cuero y arena
  (bolsa gratis), que son difíciles de conseguir a corto plazo.
- Si te falta metal de armas: compra **todo bien metálico que puedas** y fúndelo en un smelter
  para aumentar el rendimiento.
- **No vendas objetos de madera a los elfos** — incluye los contenedores: un bin de madera lleno
  de artesanía de metal los enoja. Lo mismo con hueso y concha.
- Los mercaderes quieren ganancia. **Se contentan con ~200%**, pero entre más ganen contigo, más
  mercancía traerán la próxima vez: conviene darles buenos tratos.

## 12. Defensa

### Trampas
- Produce **10 mecanismos** en el taller del mecánico → **stone fall traps** con `b`-`t`-`t`.
- Luego **cages** y más mecanismos → **cage traps**, que son «increíblemente efectivas» contra
  emboscadas.
- **Las trampas NO protegen de ladrones ni secuestradores**, que casi siempre las esquivan. Para
  esos, animales de guardia.
- Llena el pasillo de entrada con filas alternadas de trampas de piedra y de jaula. Ideal: tener
  suficientes cage traps para que el ejército solo remate.
- **¡No bloquees el acceso al depósito!** Si el depósito queda detrás del pasillo con trampas,
  hay que dejar una ruta alterna para los carros (la guía da un diseño con un desvío: la mayoría
  de los invasores toma el camino más corto, que pasa por las trampas).
- Los **ciudadanos no activan las trampas**.
- Trampa mal puesta: clic → *Remove this building*.

### Animales de guardia
Pastura de **1×1** (`z`) en la casilla central al inicio del pasillo de entrada, con un perro u
otro animal no pastador. **Detecta ladrones y asaltantes antes de que entren.** Usa un animal
desechable: la primera emboscada lo mata. **No uses hembras** (resérvalas para criar, y conserva
al menos un macho).

### Puente levadizo
- `b`-`n`-`b`, entre el trade depot y el pasillo de trampas, para sellar el fuerte durante una
  emboscada o sitio mientras se forman los escuadrones.
- **Hay que fijar la dirección de izado.** Si la orientación está mal, el puente se *retrae*
  (desaparece) en vez de levantarse, y entonces los arqueros enemigos pueden disparar a través.
  Regla mnemotécnica: **la flecha apunta hacia la bisagra**. Para bloquear el acceso desde el
  norte, la flecha va al sur.
- Palanca `b`-`m`-`l` cerca de la zona de reunión → clic → *Link lever*. **El enlace consume 3
  mecanismos en total.**

### Militar
- Necesitas **al menos 5 enanos** que no estén haciendo algo importante.
- **No tardes**: «querrás soldados antes de llegar a una población de 80 enanos».
- Detalles en la *Military quickstart guide* (subpágina aparte, no cubierta aquí).

### Riqueza e invasión ← crítico
> **«Crear demasiada riqueza al inicio es una manera segura de atraer una emboscada de goblins
> para la que estás mal equipado. Los titanes también empezarán a atacarte si tu riqueza pasa de
> cierta cantidad.»**

Por eso:
- **No pierdas tiempo fundiendo oro, alisando ni grabando nada todavía.**
- «La mayor parte de la riqueza que crees al principio debe ser del tipo filoso y punzante.»
- Aunque encuentres oro, **no hagas artesanía valiosa** hasta tener la milicia armada y
  blindada. Los hornos deben estar fundiendo material barato (carbón, hierro, pig iron, acero) y
  haciendo armas y armadura. Hacer acero sí sube bastante la riqueza, «pero al menos con acero
  puedes apuñalar cosas; con oro no».

## 13. Industria metalúrgica

Bajo el primer nivel de talleres, cuatro cuartos **5×5** alrededor de la escalera: **3 smelters**
(`b`-`o`-`u`-`l`) y **1 metalsmith's forge** (`b`-`o`-`i`). Almacenes de barras alrededor
(guardan coke, carbón vegetal y barras de metal) y uno de mineral aparte (se hace como almacén de
piedra, prohibiendo todo lo que no sea ore). **Desactiva Bars en el almacén general.**

### Combustible
Dos formas de carbono, **totalmente intercambiables**:
- **Charcoal** (carbón vegetal, de quemar madera) — wood furnace `b`-`o`-`u`-`f`, cerca del
  almacén de madera. También produce ceniza (para jabón). Requiere labor **Wood Burning**, que no
  viene por defecto.
- **Coke** (de refinar carbón mineral: *lignite* o *bituminous coal*).

Siempre hay que quemar madera para **al menos 1 unidad de charcoal** que arranque el proceso: con
ella conviertes carbón en coke, y con el coke haces más coke. **Pon esos trabajos en repeat.**
Usa un solo smelter al inicio; los otros cuando lleguen inmigrantes.

Si no hay carbón mineral: o dependes de charcoal (y entonces necesitas **mucha** madera), o cavas
hasta el **mar de magma** para hornos de magma. Lo segundo «puede ser difícil por varias razones
que descubrirás»: prepárate para problemas.

### Minería de mineral
> **«En DF nunca encontrarás "mineral de hierro"; encontrarás magnetita o limonita, que son
> minerales de hierro.»** Si no sabes que lo son, no se te va a ocurrir fundir hierro.
> (Referencia: *The Non-Dwarf's Guide to Rock*.)

Cava túneles exploratorios desde la escalera en todas direcciones. **No excaves piedra damp ni
warm**: puede haber agua o lava detrás.

### Qué forjar primero
1. **Picos** — para tener más mineros. Copper basta al inicio; mejor hierro o acero después. Mejor
   material y calidad = minería más rápida.
2. **Armas** — los picos son buenas armas, pero equiparlos tiene problemas porque están atados a
   la labor de minería. Mejor **~5 hachas**: buenas armas contra enemigos poco blindados y además
   talan árboles.
3. **Armadura**, en este orden: **mail shirts, helms, leggings**, luego gauntlets y boots.
   **~3 de cada una** al inicio. Escudos **de madera** (el material del escudo no afecta la
   defensa). Los breastplates al final: cuestan **3 barras** y cubren menos torso y brazos que una
   mail shirt.
   - Dato útil: la **mail shirt protege también el muslo** y las **high boots la pierna baja**.
     Como los enanos «no tienen rodillas» en términos militares, mail shirt + high boots cubren
     la pierna completa.
   - Jerarquía de metales: **acero > hierro ≈ bronce > cobre**, y cobre es mejor que nada.

### Gemas y artesanía
Pon al joyero a cortar gemas (para comercio). La artesanía de piedra también sirve. Para producir
suficiente hace falta un craftsdwarf's workshop y un enano dedicado de tiempo completo — «es muy
improbable que te quedes sin piedra».

### No te distraigas
> Si un inmigrante resulta ser tejedor legendario, **no** montes un telar. «Pon su legendario
> trasero a fundir metal o algo que sea parte de tu industria actual, aunque no tenga habilidad.
> No dividas tus esfuerzos todavía.»

La metalurgia es la actividad económica principal; cortar gemas y hacer artesanía de piedra dan
riqueza de corto plazo mientras arranca. Eso implica **mineros, haulers, smiths y furnace
operators**: salvo que haga algo vital (entrenar, hacer trampas, cocinar), todo enano debe estar
en una de esas cuatro.

### Conciencia situacional
> «A estas alturas probablemente ya perdiste una o dos partidas. **Entender por qué pasó es la
> parte más importante** para mejorar y evitar frustración.»

Cuatro preguntas permanentes: ¿hay enemigos en el mapa? ¿hay comida suficiente? ¿cuántos enanos
tengo? ¿en qué estación estoy? Y cuatro pantallas para responderlas:
- `u` **Units** con sus pestañas — invasores, animales peligrosos.
- **Status panel** y **Stocks** (con bookkeeper en precisión máxima) — fecha y suministros.
- **Announcements** y reportes de combate (izquierda, o `N`).

### Checklist del fuerte mínimo
Entrada principal · parcela de cultivo · almacén general · almacén de refuse (afuera) · trade
depot · talleres de cantero, mecánico, carpintero y joyero con sus almacenes y zona de vertedero ·
comedor amueblado con cocina, alambique y almacén de comida · zona residencial amueblada ·
oficinas · administradores asignados. Opcionales: pesquería, carnicería, craftsdwarf's workshop.

### Después del fuerte mínimo
**Casi obligatorios**: ataúdes y tumbas; hospital; **pozo**; producir ropa para reemplazar la
gastada; **templo** (permite comunicarse con las deidades, lo cual **reduce el estrés**, y su
ausencia «te da malos pensamientos»); cárcel; **alertas civiles** para llevar a los civiles a
zona segura durante emboscadas y sitios.

**Después**: alisar y grabar; carne, huevos, leche y miel; ampliar el ejército; nuevas
industrias; bajar a las cavernas y hacer una entrada inferior defendida; **taberna** (atrae
visitantes); biblioteca y papel; gremios; animales de guerra; sistema de *mass pitting*;
construcciones en superficie; jardín de estatuas o zoológico; cultivo en superficie; forjas de
magma; bombas de magma y agua; trampas de magma o ahogamiento.

La guía cierra recordando que **no hay una forma «correcta» de jugar**: hay quien nunca se
defiende, quien nunca funde mineral, quien vive en las cavernas, quien se aísla por completo.

---

## 14. Lo que esta guía NO dice (y nos hace falta)

Importante para el proyecto: **ninguno de estos datos aparece en la Quickstart guide.** Si los
necesitamos hay que sacarlos de otras páginas del wiki o medirlos en el juego.

| Dato que falta | Dónde buscarlo |
|---|---|
| **Ticks por día / mes / año**, duración exacta de las estaciones | página *Calendar* |
| **Tasa de consumo** de comida y bebida por enano por unidad de tiempo | páginas *Food*, *Drink* |
| **Tiempos de crecimiento** de los cultivos por estación | página *Plants* / cada cultivo |
| **Tope de población** y su configuración (`PICKED_POPULATION`) | `d_init.txt`, página *Population* |
| **Umbrales numéricos de riqueza** que disparan emboscadas, sitios y titanes | páginas *Wealth*, *Siege*, *Titan* |
| Tamaño de las oleadas de migrantes **después** de las dos primeras | página *Migrants* |
| Mecánica de **estrés y tantrum spiral** en detalle (solo menciona que el templo reduce estrés y que dormir sin cama y la falta de alcohol dan infelicidad) | páginas *Stress*, *Thought*, *Tantrum* |
| **FPS** y su relación con población o tamaño del mapa | página *Maximizing framerate* |
| **DFHack** — la guía **no lo menciona nunca**; la única utilidad externa que cita es Dwarf Therapist | documentación de DFHack |

### Subpáginas y referencias que la guía enlaza

No son URLs completas en la copia guardada, pero los títulos de wiki son:
*Fortress Mode Reference Guide*, *Military quickstart guide*, *Preparing carefully*, *Starting
site*, *Embark*, *Play Now!*, *Installation*, *Tutorials*, *Labor*, *Stockpiles* (subpágina),
*Garbage dump*, *Zone*, *Noise*, *Stocks*, *Healthcare guide*, *Options menu*, *Saving*,
*Reclaim fortress mode*, *Settings*, *The Non-Dwarf's Guide to Rock*, *Miasma*, *Grazer*,
*Adventure mode quick start guide*.

---

## 15. Lectura del documento para nuestro proyecto

Esta sección **no** es de la guía: es mi lectura de ella para el agente. Lo útil es que la
Quickstart es, básicamente, una **política escrita a mano** — el baseline contra el que hay que
medir cualquier agente.

**Lo que la guía confirma sobre la estructura del problema:**

1. **El control es indirecto.** No se ordenan acciones a enanos individuales: se *designan*
   trabajos y zonas, y la asignación la hace el juego. El espacio de acciones natural del agente
   es por tanto **designaciones y asignación de labores**, no micro-control. Esto nos conviene.
2. **El paso de decisión natural es la estación**, no el tick: las parcelas se configuran por
   estación, los migrantes llegan por estación, las caravanas también.
3. **La guía da umbrales explícitos**, que son exactamente la forma de la *estrategia a* de
   inventarios por umbrales: 10× comida y bebida por enano, 30 unidades de alcohol por año,
   ~10 camas por 50 enanos, 2 mineros, 5 barriles iniciales, 3–5 árboles designados a la vez.
4. **Hay un trade-off real y documentado entre riqueza y supervivencia**: producir valor atrae
   emboscadas y titanes. Esto significa que «maximizar producción» **no** es la función objetivo
   correcta, y que un agente que solo optimiza acumulación se suicida. Es el punto más
   interesante del problema.
5. **Fallas catastróficas e irreversibles** que la guía advierte: inundar el fuerte al minar
   hacia agua, canalizar un pozo del que los enanos no pueden salir, atascar los almacenes
   mezclando piedra y basura, dejar morir a los pastadores, un puente levadizo con la orientación
   invertida. Un simulador que no modele al menos algunas de estas no representa el problema.
6. **La propia guía dice que vas a perder varias fortalezas.** Eso fija la vara: si una política
   escrita a mano por humanos expertos falla seguido, el porcentaje de supervivencia a N años es
   la métrica correcta, y una sola corrida no dice nada.
