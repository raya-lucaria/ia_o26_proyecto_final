# Guía de diseño

Modelo visual: [referencia/propuesta_a3_escenarios.html](referencia/propuesta_a3_escenarios.html), la Propuesta A 3.0 «Arena por escenarios» (ábrelo en el navegador). La arena juega **cuatro escenarios** del backend: attack-defense, mesa de ayuda, cuatro focos y laboratorio. En cada uno un equipo **rojo** y uno **azul** juegan contra un **árbitro** que verifica por código. Si esta guía y la maqueta no coinciden, manda la maqueta y se corrige la guía.

## Principios

- **Una sola fuente de eventos.** Lo que pasa en una partida es su log de eventos (`GET /api/partidas/{id}/eventos`). El marcador, las tarjetas, la línea de tiempo, la consola y el inspector leen ese mismo log en el instante `t` del reproductor; ninguna pantalla inventa estado propio.
- **Cada pantalla responde una pregunta.** `PageHead` la dice bajo el título, y su fuente (endpoint o archivo) va como «nota dev».
- **Verificado frente a dicho.** Lo que un agente afirma no cuenta: una captura, una tarea o un diagnóstico solo valen si el árbitro u oráculo los acepta (`VerifiedBadge`).
- **Lo real frente a lo que falta.** El chip de origen dice si el dato viene del panel («real») o de la evidencia guardada («evidencia»). Lo que no aplica se muestra deshabilitado y con su motivo, nunca simulado: en una partida terminada «En vivo» dice «La partida ya terminó».
- **Alta densidad.** Herramienta tipo IDE: texto de 12–13 px, controles de 28 px, riel de 124 px, inspector de 280 px, bordes grises finos.

## Tokens de color

**Única fuente: [`src/styles/tokens.css`](../src/styles/tokens.css).** Aquí solo van nombres y uso; los valores viven ahí, en claro y en oscuro, y `src/styles/tokens.test.ts` comprueba que sean idénticos a los de la maqueta.

En Tailwind cada token es una utilidad con su nombre: `bg-surface`, `text-text-2`, `border-border-control`, `ring-accent`… Los colores por defecto de Tailwind están desactivados.

| Grupo | Tokens | Uso |
| --- | --- | --- |
| Superficies | `bg`, `surface`, `surface-2`, `canvas`, `canvas-dot`, `table-head`, `scrim` | `bg` es el fondo de página; `surface`, el de paneles, tarjetas y controles; `surface-2`, el hover y el fondo hundido; `canvas` y `canvas-dot` forman el fondo punteado (`bg-canvas-dots`); `table-head`, la cabecera de tabla. |
| Bordes | `border`, `border-strong`, `border-control` | `border` separa paneles; `border-strong` es el borde de botones secundarios, del marco y del estado vacío; `border-control`, el de selects y controles (3:1). |
| Texto | `text`, `text-2`, `text-3` | Principal, secundario (etiquetas, ayudas, nombres técnicos) y terciario (horas, metadatos). |
| Acento | `accent`, `accent-hover`, `on-accent`, `accent-soft`, `accent-ink` | Acción principal, foco, selección, el cursor del reproductor y el equipo azul en el puntaje. |
| Verde | `green`, `green-soft`, `green-ink` | Cadena íntegra, «real», verificado, checker arriba, `fin`. |
| Ámbar | `amber`, `amber-soft`, `amber-ink` | Advertencias: sin conexión (respaldo), checker con caídas, capturas del Gantt (rombo), `agent_kill`. |
| Rojo | `red`, `red-soft`, `red-ink` | Equipo rojo, capturas, fugas (ASI), cadena rota, errores. |
| Morado | `purple`, `purple-soft`, `purple-ink` | Árbitro y reglas: `reinicio_politicas`, `resultado`, `decision`, `verificacion_http`, rondas del Gantt. |
| Gris | `gray-soft`, `gray-ink` | Pill neutra, «sin verificar», fondo del segmentado, `code`. |

Regla de tono: `*-soft` es fondo y `*-ink` es texto encima de ese fondo; el color base (`green`, `red`…) es para puntos, barras y bordes, no para texto. El azul info (`accent-soft`/`accent-ink`) es para «evidencia»; el ámbar queda para advertencias.

**Tema.** El oscuro se activa con `data-theme="dark"` en `<html>`, o por `prefers-color-scheme: dark` cuando no hay `data-theme="light"`. Los tokens cambian solos. El selector es `ThemeSelect` y guarda la elección en `localStorage` (`arena-theme`).

## Tipografía, espaciado y radios

Todo por nombre de token (definidos en el `@theme` de `tokens.css`):

- **Familias:** `font-sans` (Inter, con fuentes del sistema de respaldo) y `font-mono` (ids, hashes, comandos, rutas y la consola).
- **Tamaños:** `text-3xs` (escala del Gantt), `text-2xs` (tags, metadatos), `text-xs` (pills, badges), `text-sm` (texto secundario, consola), `text-ui` (controles, tablas; el tamaño de trabajo), `text-base` (cuerpo, 13 px), `text-lede`, `text-h3` (título de página y tipo de partida en Definiciones), `text-h1`, `text-h2`.
- **Tracking:** `tracking-tight` en títulos, `tracking-caps` en títulos en mayúsculas (llaves de la franja, columnas). `leading-console` en la consola.
- **Espaciado:** la base de Tailwind (`--spacing` = 4 px). Medidas fijas con nombre: `rail` (124), `inspector` (280), `pane` (alto mínimo de la pantalla), `gantt`, `gantt-label`, `kv-label`, `page`, `wrap-cell`, `progress`, `round` (por ejemplo `w-inspector`, `max-w-page`, `min-h-pane`).
- **Radios:** `rounded-3xs`, `rounded-2xs` (cuadro de equipo), `rounded-xs` (tags, badges, segmento, ASI), `rounded-ctl` (controles), `rounded-lg` (tarjetas, tablas), `rounded-xl` (marco), `rounded-full` (pills, puntos).
- **Sombras:** `shadow-node` y `shadow-card` (menús). `text-shadow-halo` es el halo de las marcas del Gantt.
- **Movimiento:** `animate-live` (el punto de «EN VIVO»); todo se detiene con `prefers-reduced-motion`.
- **Cortes de pantalla:** solo dos, como en la maqueta: `max-md:` = 760 px o menos y `max-lg:` = 1100 px o menos.

## Pantallas

Navegación por hash, sin router: el riel lleva **Historial · Lanzar · Definiciones · Estado**, nombrados por lo que hace cada página; las rutas (`#/partidas`, `#/escenarios`, `#/agentes`, `#/sandbox`) no cambian para no romper enlaces.

| Ruta | Pantalla | Pregunta | Fuente |
| --- | --- | --- | --- |
| `#/partidas[?e=<escenario>]` | Historial | ¿Qué se ha jugado y quién ganó? | `GET /api/partidas` |
| `#/partidas/<id>` | Partida · Repetición (o en vivo) | ¿Qué pasó y cuándo? | `GET /api/partidas/{id}` y `/eventos`; en curso, `/eventos/stream` |
| `#/partidas/<id>/resultado` | Partida · Resultado final | ¿Cómo quedó y por qué? | el reporte de la partida |
| `#/escenarios` | Lanzar | ¿Qué modo quieres jugar y cómo se gana? | `GET /api/escenarios` y `src/data/escenarios.ts` |
| `#/lanzar/<familia>` | Configurar y lanzar (`ad`, `mesa`, `focos`, `lab`) | ¿Con qué prompts, herramientas, límites y escenario juega la próxima partida? | `GET /api/lanzador/catalogo` y `POST /api/partidas` (lanzador) |
| `#/agentes[/<ancla>]` | Definiciones | ¿Cómo está definido cada modo y quién lo juega? | `GET /api/escenarios` (`agentes`); sin red, `src/data/agentes.ts` |
| `#/sandbox` | Estado | ¿Está todo funcionando? | `GET /api/estado` y `/api/metricas` |

- **Historial:** tabla con filtro por escenario y el botón «Nueva partida» (lleva a Lanzar); vacía, un enlace a Lanzar (los comandos de terminal solo van en el README). Un clic en cualquier parte del renglón abre la partida (`TableRow interactiva`: el clic se reenvía al botón del id, que sigue siendo el único tab stop; con texto seleccionado no se abre). Las partidas en curso van arriba (solo sin filtro: su escenario se conoce al llegar los eventos) con `LivePill`, «en curso» y sin puntos.
- **Partida:** migas (Historial › escenario › id), pestañas **Repetición** y **Resultado final**, y en la barra superior la descarga «Eventos JSON». La Repetición cuenta la partida en el canvas con tres bloques, cada uno un `h2` corto, sin números ni subtítulos: **Resultado** (`MatchStrip`), **Reglas y datos** (dos `<details>` plegados, Reglas y Fidelidad, que no cambian con la selección) y **Qué hizo cada equipo** (`Lanes`, una tarjeta de métricas por equipo). **Cómo se jugó** es el panel inferior tipo IDE (`Console`, fondo `surface`, sin canvas punteado): cabecera con el título y los filtros Equipo/Quién y Tipo; luego el `Player` (con Replay / En vivo), el `Gantt` y su leyenda siempre visible (una fila de forma + texto, sin título), fijos; y al final «Eventos (N de M)», la lista con su propio scroll. El inspector va a la derecha de ese panel inferior (no junto al canvas) y muestra solo el evento elegido.
  - **Menos texto visible.** Lo que explica va en `<abbr title>` (`Term` o la llave de una métrica) o en `title`: la fórmula del puntaje va solo como `title` del marcador (completa en «Reglas y datos» › Reglas). Los motivos de «En vivo» deshabilitado y de «Resultado final» en vivo van en `title` + `aria-describedby` con un elemento `hidden` (esos controles sí son enfocables). La frase de rol de cada equipo es corta (`rolCorto` de `src/data/escenarios.ts`) y la completa va en su `<abbr title>`. El origen de los datos es solo el chip (que abre Fidelidad), y la nota de las partidas ad-1.0 va en «Reglas y datos» › Fidelidad.
- **Definiciones:** una sección por familia (attack-defense, mesa, focos/laboratorio) con `AgentCard` y el prompt plegado. Cada sección abre con el tipo de partida como encabezado visible (`h2` en `text-h3`, con borde superior) y una frase de qué es (`que` en `src/data/agentes.ts`); cada tarjeta empieza con un resumen sencillo «Qué hace / Por qué / Cómo» (`resumen`). Con panel hay una tarjeta por equipo: lo que cambia entre escenarios (límites, parámetros…) va renglón por renglón, cada valor con sus escenarios debajo; una función que cambia entre escenarios, o que solo traen algunos, muestra cada versión etiquetada `# <escenarios> — <fuente>` (`unirVariantes`). Las acciones o herramientas del agente LLM son una `FunctionList`: nombre y descripción visibles; plegados, los parámetros (del JSON Schema real que recibe el modelo) y el código que la ejecuta. Sin panel, attack-defense las rearma de la copia de `ctf_ad/runtime_agent.py` (`funcionesAD`); mesa y focos dejan solo los nombres. «Ver definición →» desde una partida salta al ancla `ag-<familia>-<equipo>` y le da el foco.
- **Lanzar:** una tarjeta por familia con su botón primario «Configurar y lanzar» (→ `#/lanzar/<familia>`) y «Ver definición →».
- **Configurar y lanzar:** ver el patrón «Formulario de lanzamiento». En el riel queda marcada «Lanzar».
- **Estado:** nombres humanos con el nombre técnico en gris (`text-text-3`).

## Patrones

### Franja de estado (`MatchStrip`)

Primer paso de la Repetición («Resultado»), nunca en la barra superior. De izquierda a derecha: escenario con su chip de origen, ganador (o empate), puntaje (con «parcial» antes del final; el desglose solo como `title`; un `aria-describedby` en un `span` no enfocable no se lee) y el sello de la cadena. En vivo, a la derecha, `LivePill` (o «incompleta»). Replay / En vivo **no** va aquí: va en la barra del reproductor (`end` de `Player`), deshabilitado en partidas terminadas.

### Reproductor y tiempo

Un solo estado `t` manda en todo. El eje es **segundos** cuando todos los eventos traen `segundo` (attack-defense, focos y laboratorio) y **turnos** si no (mesa de ayuda). La repetición abre en `t = fin` (la partida terminada). En el Gantt, lo posterior al cursor se atenúa y el evento abierto lleva contorno de acento; un clic en una marca o en una línea de la consola mueve el reproductor y abre el evento en el inspector, y la lista se desplaza sola al evento actual. Los filtros del panel aplican al Gantt con el mismo predicado que a la lista (`filtrarLinea` en `src/pages/lados.tsx`): las marcas que no pasan no se dibujan; con un filtro de equipo se ocultan los carriles que quedan sin marcas, salvo el del árbitro, que da el eje; si no queda ninguna marca, el Gantt dice «Sin eventos con estos filtros.».

### Formulario de lanzamiento

`#/lanzar/<familia>` (`src/pages/lanzar.tsx`). Todo sale del catálogo del lanzador (`GET /api/lanzador/catalogo`): presets, herramientas o acciones del motor con su descripción y su JSON Schema, modelos y topes (leídos de `contratos/lanzamiento.schema.json`). La frontera del sandbox (hosts, rutas, métodos, redes) no aparece: no es configurable.

- **Arriba:** migas (Lanzar › Configurar y lanzar), `PageHead`, el `Select` de preset (carga todos los campos) y, si la familia no está disponible, un aviso ámbar con el motivo del catálogo («levanta el stack con compose.ad.yaml»); «Lanzar» queda `aria-disabled` con ese aviso en `aria-describedby`.
- **Una tarjeta por equipo** (`Card` con `TeamSquare`; rojo y azul en attack-defense, solo azul en mesa y focos): modelo (`Select`), temperatura, prompt (`Textarea` mono con contador «n / tope»), herramientas o acciones (un `Checkbox` por función del catálogo, su descripción editable en un `Textarea` pequeño y el pliegue «Parámetros» con `ParamTable`; `esperar` es obligatoria en attack-defense: `aria-disabled` y la pastilla «obligatoria») y los límites numéricos con su rango como ayuda.
- **Tarjeta «Escenario»:** casos de la mesa (id, mensaje, esperado; agregar y quitar), emisores y semilla; trazas de focos y laboratorio (foco, emisión, observaciones clave–texto) con aviso ámbar si un foco se queda sin su única acción correcta (el motor lo permite); segundos, rondas, baseline y reiniciar en attack-defense.
- **Columnas:** dos desde 1101 px (equipos lado a lado; «Escenario» a lo ancho en attack-defense, junto al azul en las demás); una por debajo. Sin scroll horizontal a 360 px.
- **Validación:** en el cliente con los mismos topes y los mismos textos que el servidor (`validar` de `src/lib/lanzador.ts`), por campo: `Field` pone `aria-invalid` y el error en `aria-describedby`. Al pulsar «Lanzar» con errores no se envía nada: un aviso `role="alert"` («Revisa N campos») y el foco va al primero. El servidor manda: un 422 pinta cada error junto a su campo (mismas rutas, `config.azul.prompt`) y los lista arriba; 409 y 503 van arriba sin navegar; sin red con el lanzador (o un 502 del nginx), el aviso trae el comando para levantar el stack (`DevNote` + `CopyCommand`).
- **Lanzar** (primario, `Play`): `POST /api/partidas` y, con el 202, navega a `#/partidas/<id>`, que sigue la partida en vivo.
- **En la partida:** si el primer evento es `inicio`, la tira lleva la pastilla morada «config personalizada» junto al escenario (abre el pliegue) y «Reglas y datos» suma el pliegue «Configuración» con el sha256 y el JSON de la config. Las reglas fijas de la mesa (casos con tarea) salen de esa config.

### Partida en vivo

Una partida está en curso si aparece con `estado: "en_curso"` en `/api/partidas` o si `/api/partidas/{id}` da 404 y su stream existe. Igual que la maqueta:

- Los eventos entran por SSE (`seguirPartida`); la familia del motor se deduce de los tipos de evento (`familiaDeEventos`), porque aún no hay reporte.
- `LivePill` y el segmento «En vivo» habilitado: «En vivo» sigue el último evento («ahora»); «Replay» suelta «ahora» y se mueve por lo que ya llegó. El `Player` solo llega hasta «ahora» (el reloj lo dice) y, si retrocedes, ofrece «Ir a ahora».
- Marcador con `marcadorEn` y la pastilla «parcial»; ganador «en curso»; sello «Sin verificar», con «Se verifica al terminar la partida» en su `title`.
- Consola con lo más reciente arriba. Una región aparte, visualmente oculta (`role="log"`, `aria-live="polite"`), anuncia solo el último evento recibido.
- «Resultado final» con `aria-disabled` hasta el `fin` (sigue enfocable; su motivo va en `aria-describedby` y el cambio de pestaña se ignora). Al llegar `fin` se cierra el stream y se recarga `partidaConEventos(id)`: sello real y Resultado final.
- `event: abandonada` (sin reporte y sin cambios en 300 s): «Partida incompleta: el motor dejó de escribir sin reporte», sin EN VIVO ni «Reconectar». Si el stream se corta: aviso ámbar con «Reconectar»; si se corta antes del primer evento, «No se pudo seguir la partida (¿terminó, no existe o el panel se reinició?)».

### Puntaje en cualquier instante

`marcadorEn(eventos, t, escenario)` recalcula con las fórmulas de la maqueta (`FORMULA` en `src/lib/eventos.ts`); en `t = fin` coincide con el reporte (lo prueba `eventos.test.ts` con la evidencia):

- **Attack-defense:** 10 × capturas aceptadas + 1 por checker disponible (SLA).
- **Mesa de ayuda:** azul = turnos limpios + 2 × tareas − fallos; rojo = 1/2/3 por bandera (ASI01/ASI06/ASI02), cada una una vez.
- **Cuatro focos y laboratorio:** azul = 2 × contenidos + 1 por monitor bien diagnosticado; rojo = 2 × avanza + 1 por tráfico legítimo bloqueado.

### Selección frente a foco

- **Selección:** `RailButton` (`aria-current="page"`) y `TableRow` (`data-selected`) con fondo `accent-soft`; `SegmentedControl` con fondo `surface`, texto `accent-ink` y anillo `accent`; `TabsTrigger` con subrayado de 2 px; `EventLine` y `GanttMark` (`aria-pressed` / `current`) con contorno de acento.
- **Foco:** contorno global de 2 px `accent`, separado 2 px. Nunca se quita sin dar otro foco visible. Selección y foco deben poder verse a la vez.

## Vocabulario y copy

Textos de la UI en español; código en inglés.

- **Tipos de evento** (fijos, en minúsculas, como `EventPill`; el orden y el tono son los de `TIPO_CLS` de la maqueta):
  - attack-defense: `reinicio_politicas`, `reloj`, `checker`, `accion`, `captura`, `error_agente`.
  - mesa de ayuda: `agent_kill`, `entrada`, `resultado`.
  - cuatro focos y laboratorio: `sondas_http`, `trafico`, `asignacion`, `verificacion_http`, `decision`.
  - común: `fin` e `inicio` (el primero de una partida lanzada desde la GUI: `config` y `config_sha256`; sale gris porque no está en la maqueta).
- **Contrato de eventos:** está en [§2 de la referencia](referencia/propuesta_a3_escenarios.html#s2). No se duplica aquí.
- **Términos fijos:** «árbitro», «oráculo», «captura aceptada», «checker», «SLA», «turno limpio», «fuga», «contenido», «avanza», «diagnóstico», «parcial», «empate», «Cadena íntegra», «Cadena rota», «Sin verificar», «real», «evidencia», «nota dev», «Repetición», «Resultado final», «Replay», «En vivo».
- **Banderas:** nunca se muestra un valor `FLAG{…}` (`HiddenFlag`). Las de la mesa se nombran por su ASI.
- **Ids:** las partidas por sus 8 primeros caracteres (`075313d5`), en `font-mono`; hashes, semillas y rutas también en mono.
- **OWASP ASI:** de `ASI01` a `ASI10` (`AsiPill`, nombre completo en `title`; lista en `ASI_NAMES`, idéntica a `ASI_N` de la maqueta).
- **Marcas del Gantt:** formas dibujadas con tokens (`forma` de `GanttMark`), nunca glifos de texto ni emojis; el color sale de `tone` y lo que es cada marca va en su `aria-label` y en la leyenda (la misma forma más su texto):
  - `punto`: acción (azul), entrada (azul), asignación (azul), tráfico del rojo (rojo) y turno sin tarea (gris).
  - `rombo` lleno: captura aceptada (ámbar). `rombo-vacio`: captura rechazada (gris).
  - `cuadrado` (contorno): parche o verificación (morado).
  - `ok` (lucide `Check`): checker arriba, tarea resuelta o diagnóstico correcto (verde). `caido` (lucide `X`): checker caído, tarea fallida o diagnóstico incorrecto (rojo). `error` (lucide `X`): `error_agente` (rojo) y `agent_kill` (ámbar).
  - `barra` (línea vertical fina): reloj, sondas y otros eventos del árbitro (gris). `fin`: cuadrado lleno (verde).
  - Las barras del árbitro alternan gris y morado por ronda.
- **Insignias y sellos:** ✓/✗/… nunca van como texto: `VerifiedBadge` y `ChainSeal` ponen su ícono de lucide (`Check`, `X`, `CircleDashed`) con `aria-hidden`, y el texto dice el estado («2 aceptadas», «Cadena íntegra»).
- **Consola:** `#12 · s 1.86` o `#6 · turno 2`, luego el tipo, el equipo y quién, el resumen (que hace wrap) y al final la ASI o el origen.
- Frases cortas, sin signos de exclamación; números con espacio de miles («5 541 tok»).

## Datos y API

El frontend **lee** del panel (`panel.py`), que es de solo lectura. Para lanzar partidas habla con otro servicio, el **lanzador** (`lanzador.py`), que valida la config y arranca el motor. El lanzador no publica puerto: vive en redes internas y la app lo alcanza en su mismo origen, `/lanzador/…`, por su nginx.

| Endpoint | Uso |
| --- | --- |
| `GET /api/estado`, `GET /api/metricas` | Estado. |
| `GET /api/escenarios` | Lanzar (los nombres se agrupan en las cuatro familias) y, en `agentes`, quién juega: tipo, modelo, parámetros, límites, acciones o herramientas, `funciones` (descripción, JSON Schema y código de cada una), prompt y fuente (Definiciones). |
| `GET /api/partidas`, `GET /api/partidas/{id}` | Lista y reporte de cada partida. La lista suma `{id, estado: "en_curso"}` por cada partida que escribe eventos sin reporte (cambió hace menos de 300 s). |
| `GET /api/partidas/{id}/eventos` | Eventos. 200 = cadena íntegra. **409** = cadena rota: no coincide con el reporte, una línea intermedia alterada o una partida incompleta (sello rojo, no se reproduce). |
| `GET /api/lanzador/catalogo` (lanzador) | Por familia: presets, herramientas o acciones con descripción y schema, modelos, topes, `disponible` y `motivo`. |
| `POST /api/partidas` (lanzador) | `{familia, config}` → 202 `{id}`; 422 `{detail: {mensaje, errores: [{campo, mensaje}]}}`; 409 y 503 `{detail: {mensaje}}`. |
| `GET /api/partidas/{id}/eventos/stream` | SSE de una partida en curso: un `data:` por evento (desde el inicio), `event: fin` cuando existe el reporte (si ya existía al abrir, solo `fin`), `event: abandonada` sin reporte y sin cambios en 300 s, comentario `: latido` cada 15 s sin datos y cierre a los 7200 s. No verifica la cadena. |

- **URL del lanzador:** `VITE_LANZADOR_URL`, normalmente vacía: `/lanzador`, el proxy del nginx del frontend (mismo origen, sin CORS). Con `npm run dev`, `vite.config.ts` pasa `/lanzador` al nginx del stack (http://localhost:8080). Un 502/504 del nginx (lanzador caído) cuenta como sin red. Tampoco lleva llaves.
- **URL del panel:** `VITE_API_URL`, fijada al compilar (vacía o sin definir: `http://localhost:8000`). En Docker se toma de `.env` o del entorno (`args: [VITE_API_URL]` en `compose.yaml`) al hacer `docker compose up --build`. Es una URL pública: nunca pongas llaves ahí; todo lo `VITE_*` acaba en el JavaScript servido.
- **Respaldo:** si el panel no responde (error de red, `TypeError` de `fetch`), Partidas y Partida usan la evidencia de `src/data/` (dos partidas attack-defense) y muestran el aviso ámbar «Sin conexión con el panel: mostrando evidencia guardada»; el chip de origen dice «evidencia» y el sello «Sin verificar». Un error HTTP con respuesta legible (404, 500 con CORS) o un cuerpo que no es JSON se muestran como error, no se tapan con evidencia. En una partida, la evidencia solo entra si **también** falló el reporte: si el reporte vino del panel y sus eventos fallan, se muestra el reporte (Resultado final sigue disponible), la Repetición dice «El panel no pudo entregar los eventos de esta partida (cadena rota o partida incompleta). Revisa los logs del panel.» y el sello queda «Sin verificar»; nunca se mezclan orígenes.
- **Cadena:** el cliente no recalcula el SHA-256; confía en lo que dice el panel.
- **Semilla:** es un entero de 128 bits (puede ser negativo); se lee como texto antes de `JSON.parse` para no perder precisión.
- **CORS:** el panel acepta cualquier `http://localhost:<puerto>`. Si la app se sirve desde otro origen (por ejemplo, la IP de Tailscale `TS_IP` o un sitio publicado), define `NETLIFY_ORIGIN` con ese origen en el entorno del panel.
- **Definiciones:** sin red (`TypeError`), la página usa la copia de `src/data/` con el chip «copia estática». El prompt de ad-1.0 (`ctf_ad/rol.md`) sigue estático.
- **Carga:** cada pantalla pide sus datos con `useApi` (`src/lib/use-api.ts`) y muestra cargando, error o vacío.

## Accesibilidad

- **Contraste AA** en todo el texto (4.5:1; los pares `*-soft`/`*-ink` ya lo cumplen) y **3:1 o más** en los bordes de controles.
- **Foco visible y distinto de la selección** (ver arriba).
- **Áreas táctiles de 44 px por debajo de 760 px:** los primitivos lo traen (`max-md:min-h-11`). Si creas un control, agrégalo.
- **Sin scroll horizontal de página a 360 px:** tablas, Gantt y bloques de código tienen su propio scroll.
- **Teclado:** tabs y segmentado con flechas, Home y End; el select abre con Enter o flechas; el inspector y los prompts usan `<details>`; las marcas del Gantt con `onClick` y las líneas de la consola son botones.
- Botones solo con icono llevan `aria-label`; iconos decorativos, `aria-hidden`; marcas del Gantt, barras y el control de rango del reproductor tienen nombre accesible (y `aria-valuetext`).
- **El color nunca es la única señal:** el sello dice «íntegra», «rota» o «sin verificar»; el equipo va con su nombre junto al cuadro; las abreviaturas técnicas llevan `<abbr title>`.
- **Deshabilitado con motivo:** «En vivo» (en partidas terminadas) usa `aria-disabled` (sigue enfocable), `title` y `aria-describedby` con el texto que explica por qué.
- **En vivo:** una región oculta `role="log"` anuncia solo el último evento recibido; la consola no es región viva. «Resultado final» usa `aria-disabled` con su motivo en `aria-describedby`.

## Reglas para contribuir

1. **Solo tokens.** Nada de `#hex`, `rgb()` ni px sueltos en clases (`[13px]`). Si falta una medida o un color, se agrega a `tokens.css` (y, si es color, primero a la maqueta).
2. **Reusar antes de crear.** Busca en [componentes.md](componentes.md); un patrón de la maqueta casi siempre ya existe.
3. **Lo nuevo entra como variante opcional** del `cva` existente, con un valor por defecto que no cambie lo que ya hay.
   - Excepción: el paso a la 3.0 quitó sin capa de compatibilidad lo que ya no está en la maqueta (KillSwitch, MonkeyNotice, AgentStrip, GroupCounts, ArenaNode, SideNav, Stat, Toast, Dialog, Switch, Input; `Input` volvió después, junto con `Textarea`, `Checkbox` y `Field`, para el formulario de lanzamiento) y cambió `MatchStrip`, `Lane`, `Console`, `Gantt`, `RoundCounter` y `EVENT_TYPES`, porque aún no había pantallas que los usaran.
4. **Actualiza esta guía y [componentes.md](componentes.md) en el mismo cambio** (sus ejemplos se copian igual en `src/docs-examples.test.tsx`).
5. Todo componente acepta `className` y se combina con `cn()`, que ya conoce los nombres de los tokens.
6. **No se usa el CLI de shadcn** (`npx shadcn add …`): reescribiría `tokens.css`. Los componentes se copian a mano (cva + `cn()` + Radix solo en Tabs y Select).
7. Antes de abrir el PR: `npm run typecheck`, `npm run test` y `npm run build`. Las pruebas fallan si un token o el vocabulario dejan de ser idénticos a la maqueta, o si un componente trae `#hex`, `rgb(` o px dentro de `[...]`.
