# Genevieve — identidad y sistema de diseño

Guía viva de cómo se ve, cómo suena y cómo se comporta Genevieve. Traduce el brief de identidad de la autora en decisiones que ya están en el código. Si algo aquí cambia, cambia también donde se indica.

## 1. La idea central

> **Tú creas. Genevieve se encarga de lo de alrededor, y la última palabra siempre es tuya.**

Genevieve no es la protagonista: la protagonista es la artista. Por eso la interfaz es tranquila, la obra de la artista es lo único que pide atención y cada acción de la IA se explica y se deja en sus manos.

Personalidad de la marca (del brief):
- artística y analítica;
- femenina sin ser cursi;
- juguetona y sofisticada;
- personal sin ser egocéntrica;
- cálida y capaz.

Tiene carácter sin esforzarse demasiado.

## 2. El símbolo: "la musa"

Un solo trazo dibuja una **G** suelta, como un **mechón de cabello en movimiento**: el remate superior se levanta. Termina en un **punto** que es a la vez una **nota musical** y un **destello**.

- **Origen personal, abstraído.** Están el cabello rubio, la música desde la infancia y la "otra identidad" de escenario (la estrella pop que una lleva dentro). Nada de eso aparece de forma literal: no es un retrato ni un personaje.
- **Colores.**
  - Trazo en **champaña** `#C9A15E`: rubio, luz de sol.
  - Punto en **rosa arena**.
  - Fondo del ícono en **rosa bebé** `#F6DCE5`.
- **Funciona en pequeño.** Trazo grueso, sin detalles finos: se reconoce a 32 px (favicon) y recortado en círculo (ícono adaptable de Android).
- **Archivos.** El símbolo y los íconos los genera `tools/make_icons.py`, una sola fuente: `static/logo-mark.svg`, `icon-192.png`, `icon-512.png`, `icon-maskable-512.png`, `apple-touch-icon.png` y `favicon-32.png`.

**El wordmark.** "Genevieve" en la serif del sistema, en cursiva, como una **firma**: New York en iPhone, Georgia en otros. Va siempre con el símbolo delante, en la navegación y en las pantallas de entrada.

**Direcciones a explorar con un diseñador** (sin cerrar):
1. **Wordmark propio dibujado**, con la G del símbolo como inicial.
2. **Tipografía editorial autoalojada** con licencia OFL, servida desde `/static/` para respetar la CSP. Necesita la autorización de la autora para descargarla.
3. **Variante del símbolo** en una línea continua que dibuje también una silueta.

## 3. Color

Los valores viven en `src/genevieve/design_tokens.py`. De ahí sale `/tema.css`, y las pruebas (`tests/test_design.py`) comprueban **todas** las combinaciones con WCAG 2.1 AA: 4.5 para el texto y 3 para los bordes de los controles.

| Rol | Claro | Oscuro | Uso |
|---|---|---|---|
| Fondo | `#FAF7F4` marfil cálido | `#1E1B1F` carbón con un toque ciruela | Pantalla |
| Superficie | `#FFFDFB` | `#28232A` | Bloques, campos |
| Tinta | `#29262B` carbón | `#F3EAEC` | Texto |
| Tenue | `#6E5C62` taupe | `#BCADB2` | Texto secundario |
| Control | `#8F7B7D` taupe suave | `#7E6F76` | Bordes de los campos |
| Marca | `#C68F9D` rosa arena | `#D9A3B1` | Detalles: navegación activa, pasos, puntos |
| Champaña | `#C9A15E` | `#D9B97C` | Símbolo; "tus límites la frenaron" |
| Acento (rosa) | `#8E4A5D` | `#E3A9B8` | Botones, enlaces, selección |
| Suave (rosa) | `#F6DCE5` rosa bebé | `#3D2B33` | Fondos de selección, etiquetas |

**El rosa no domina.** Aparece en la acción principal, en la selección, en los pasos y en los momentos de marca. Todo lo demás son neutros cálidos.

**El modo oscuro está diseñado aparte**, no invertido: carbón (nunca negro puro) y rosa apagado (nunca saturado).

**Semánticos.** Éxito, aviso y error, cada uno con su fondo, en ambos temas.

**Personalización (Ajustes → Apariencia).**
- **Tema:** "como mi teléfono", claro u oscuro.
- **Acento:** Rosa Genevieve (por defecto), Champaña, Salvia, Océano o Grafito.
- Se guarda en la cuenta (tabla `preferences`) y sigue a la artista a cualquier dispositivo.
- Cada acento tiene su versión clara y oscura, también probada.

## 4. Tipografía

- **Marca y títulos:** **Fraunces** (OFL), peso 400 y grande; cursiva para la firma y la palabra que importa. Es editorial, con carácter y sin ser de boda.
- **La voz de Genevieve:** **IBM Plex Mono** (OFL), pequeña, en las notas al margen (`.nota`). Así se ve quién habla: la artista en grande, la IA en voz baja.
- Las dos se sirven desde `static/fonts/` (~88 KB, solo latín). Sin Google Fonts: nada de terceros.
- **Interfaz:** la sans del sistema (`system-ui`), a 17 px con interlineado de 1.55. Es la más legible en cada teléfono y no descarga nada.
- Se evitan las tipografías de boda, belleza o *lifestyle*, y la caligrafía excesiva.

## 5. Forma, espacio y movimiento

- Esquinas casi rectas: **4 px** en los bloques y **3 px** en campos y miniaturas, como una foto impresa. Los botones siguen en **píldora**.
- **Dirección "Margen"** (Paso 34): la obra al centro; Genevieve anota al margen con una línea rosa arena. En pantallas anchas las notas van en una columna a la derecha (`.con-margen`). Filete doble bajo la barra.
- **Lo que se recuerda** (Pasos 38–40):
  - **El rizo como clave del pentagrama** en la cabecera de cada sección ("TU ESTUDIO · Nº 07 · NOV"). En las pantallas sin obra (entrar, conoce, lista de espera, sin conexión), el rizo va grande y tenue de fondo.
  - **El color de firma en banda** (`.banda`, con el acento de la artista y su texto de contraste): llena la pantalla solo cuando le toca a ella decidir o empezar, en "Tu decisión", "Todo en calma" y los estados vacíos.
  - **La obra como muro** en la biblioteca y al centro del inicio, entera y sin recortarla.
  - **Íconos propios** de línea suave, con el punto rosa como firma.
  - **Antes y después** en cada propuesta, para que se vea lo que hizo la IA.
- Una columna de 42 rem como máximo, márgenes de 16 px y controles de **46 px** de alto como mínimo.
- **Sin** degradados, vidrio esmerilado, sombras de adorno, elementos flotantes ni animaciones. El único "movimiento" es el cambio de color al tocar. `prefers-reduced-motion` lo apaga todo.
- Pocas tarjetas: el contenido respira con espacio, no con cajas.

**Revisión "menos hecha en serie"** (Paso 23). Lo que hace que una app se vea generada en automático, y cómo lo evitamos:

| Señal de app genérica | Lo que hace Genevieve |
|---|---|
| Tarjetas de color apiladas, cada una con su botón píldora | Pasos numerados con la serif y separados por líneas finas. Solo el **siguiente** paso lleva botón; los demás son enlaces |
| Cajas dentro de cajas (formulario en tarjeta, opciones en tarjeta) | Las casillas son filas separadas por líneas. La caja (`.bloque`) queda para formularios sueltos y avisos |
| Fila de botones para todo ("Ajustes", "Salir", "Privacidad"…) | Lista de filas con una flecha discreta, como en los ajustes del teléfono |
| Listas de tarjetas idénticas | Filas con línea inferior; al pasar el cursor, el título toma el color de acento |
| Títulos sueltos | Antetítulo en versalitas espaciadas sobre el título ("LEGAL", "ANTES DE EMPEZAR") |

Regla práctica: **una acción principal por pantalla**. Si hay dos botones rosas, uno sobra.

## 6. Voz (microcopy)

Una colaboradora atenta: clara, cálida y con un poco de personalidad. Respeta el criterio de la artista.

| Sí | No |
|---|---|
| "Tú creas. Genevieve se encarga de lo de alrededor." | "¡Potencia tu marca con IA! 🚀" |
| "Tienes cosas esperando tu mirada." | "Tienes 1 notificación pendiente." |
| "Usar una pieza no la gasta: sigue aquí." | "Asset reutilizable." |
| "Genevieve no puede comprobar esto sola." | "Validación no disponible." |
| "Los puntos dorados son momentos en que tus límites la frenaron." | "Eventos de guardrail: 2." |

Reglas: tutear; frases cortas; explicar lo que hizo la IA; no prometer ni exagerar; no infantilizar; sin signos de exclamación de relleno. Los mensajes de error son oraciones claras ("Escribe qué quieres que prepare.").

## 7. Experiencia

**Biblioteca (archivo creativo).**
- Subida múltiple, con cuadrícula de miniaturas.
- Estado de cada pieza: *disponible*, *editada* o *en una propuesta*. Usar una pieza no la gasta.
- Filtros por tipo (a la vista) y por estado y proyecto (plegados).
- Cada pieza se vincula a su ficha para que los límites la protejan.

**Material elegido → trabajo → para revisar.**
- La artista marca piezas (hasta 10) y dice qué quiere.
- El harness hace que Genevieve **solo pueda usar esas piezas**: es una regla en código, no una sugerencia.
- La página del trabajo muestra las etapas: *lo pediste / elegiste N → Genevieve trabaja → para que lo revises*.

**Genevieve como asistente integrada**, no un chat pegado.
- "Prepárame algo" (edita copias y deja propuestas) o "Solo pregúntale" (no crea nada).
- **"Qué hizo"**: una lista de pasos leída de la traza, no de lo que dice el modelo. Los puntos dorados marcan cuándo un límite la frenó.
- **"Pedir cambios"** con sus palabras desde una propuesta: es un trabajo nuevo con el mismo material, y la propuesta anterior queda hasta que ella decida.

**Revisión.** La propuesta muestra la obra editada real, el texto, el sonido y por qué, el porqué de la propuesta, qué tan segura está Genevieve y una sección **"Revisa tú"** con los límites que no puede comprobar sola. Nada se publica solo.

## 8. Componentes (en `static/app.css`)

`.marca` · `.nav` · `.pie` (pie con los documentos legales) · `.antetitulo` · `.primeros-pasos` · `.lista-enlaces` / `.fila-boton` · `.casillas` · `.puntos` · `.legal` / `.tabla` / `.datos-negocio` · `button` / `.boton` (principal, `.secundario`, `.discreto`) · campos con `.ayuda` · `.opciones` / `.opcion` (tarjetas que se tocan enteras) · `.bloque` (`.destacado`) · `.resumen` (cifras del inicio) · `.archivo` / `.pieza` (biblioteca, con casilla de selección) · `.filtros` · `.etiqueta` (`.neutra`, `.exito`, `.aviso`, `.error`) · `.pasos` · `.actividad` · `.obra` / `.miniatura` · avisos `role="alert"` y `role="status"`.

Todo funciona **sin JavaScript** y sin estilos en línea (CSP estricta).

## 9. Pendiente

- ~~Unir varios clips en un solo reel~~: hecho (`montage.py`, herramienta `assemble_reel`; ver la bitácora, Paso 22).
- ~~Aprobar, editar o rechazar y descargar~~: hecho (Día 11).
- ~~Páginas legales y pie~~: hechas (Paso 23; ver `docs/GENEVIEVE_TERCEROS.md`).
- **Estilo propio por artista:** cómo quiere su texto sobre la imagen, sus tipografías y su ritmo, con un detector de clichés de IA.
- La exploración de logo con un diseñador (sección 2), aplicada después a estas mismas pantallas.
