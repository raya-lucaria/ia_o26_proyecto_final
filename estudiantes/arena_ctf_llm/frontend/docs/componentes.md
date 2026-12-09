# Componentes

Patrón shadcn/ui: los componentes viven en el repo, las variantes van en `cva` y las clases se combinan con `cn()` (`@/lib/utils`). Radix se usa solo en Tabs y Select. Todos los componentes que pintan algo aceptan `className` (`Select` recibe las props de Radix Root).

Cada componente indica su equivalente en la [maqueta de referencia](referencia/propuesta_a3_escenarios.html) (ábrela en el navegador): las clases base (`.btn`, `.pill`, `.card`…), los `.pa-*` y `.pa2-*` que siguen de la 2.0 y los `.v3-*` nuevos de la 3.0, listados en su §0. Las reglas de uso están en [guia-diseno.md](guia-diseno.md). Los ejemplos de abajo se compilan y se renderizan en `src/docs-examples.test.tsx`; si cambias uno, cópialo igual ahí.

## Primitivos (`src/components/ui/`)

### Button
Acción. Usa `buttonVariants` para dar el mismo aspecto a un `<a>`.
- Import: `import { Button, buttonVariants } from "@/components/ui/button";`
- Props: las de `<button>` (por defecto `type="button"`), más `variant`: `primary | secondary | ghost` (por defecto `secondary`) y `size`: `md | sm | icon | icon-sm` (por defecto `md`). Los botones de solo icono llevan `aria-label`.
- `aria-disabled` se ve deshabilitado pero sigue enfocable y **`onClick` se sigue disparando**: quien lo usa debe ignorar el clic. `disabled` bloquea el clic, pero saca el botón del orden de tabulación.
- Referencia: `.btn`, `--primary`, `--secondary`, `--ghost`, `--icon` y `--sm`.
```tsx
<Button variant="primary"><Play aria-hidden />Reproducir desde el inicio</Button>
<Button size="icon-sm" aria-label="Copiar"><Copy aria-hidden /></Button>
<a className={buttonVariants({ size: "sm" })} href="http://localhost:3000">Grafana</a>
```

### Select
Lista desplegable (Radix): teclado, typeahead y portal. Se usa en los filtros de la consola y de Historial.
- Import: `import { Select, SelectTrigger, SelectValue, SelectContent, SelectItem } from "@/components/ui/select";`
- Props: `Select` recibe las de Radix Root (`value`, `onValueChange`, `defaultValue`). `SelectTrigger` tiene `width`: `full | auto` (por defecto `full`) y necesita un nombre accesible: un `<label htmlFor>` con su `id`, o `aria-label`.
- Referencia: `.select` y `.pa2-filters .select`.
```tsx
<label htmlFor="f-tipo">Tipo</label>
<Select defaultValue="todos">
  <SelectTrigger id="f-tipo" width="auto"><SelectValue /></SelectTrigger>
  <SelectContent>
    <SelectItem value="todos">todos</SelectItem>
    <SelectItem value="captura">captura</SelectItem>
  </SelectContent>
</Select>
```

### Field, Input, Textarea y Checkbox
Controles de formulario (el formulario «Configurar y lanzar»). `Input`, `Textarea` y `Checkbox` son los nativos con estilo: borde `border-control`, foco global de acento y, con `aria-invalid`, borde rojo y fondo `red-soft`. `Field` pone la etiqueta, el control, la ayuda y el error, y conecta todo.
- Import: `import { Field } from "@/components/ui/field"; import { Input } from "@/components/ui/input"; import { Textarea } from "@/components/ui/textarea"; import { Checkbox } from "@/components/ui/checkbox";`
- `Input`: las props de `<input>`, más `width`: `full | auto` (por defecto `full`) y `mono` (por defecto `false`). 28 px de alto; 44 px por debajo de 760 px.
- `Textarea`: las de `<textarea>`, más `size`: `md | sm` (alto mínimo; por defecto `md`) y `mono`. Crece en vertical.
- `Checkbox`: el `<input type="checkbox">` nativo teñido con `accent` (teclado y lectores de pantalla de serie), con `size`: `md | sm`. Va con su `<label htmlFor>`. Una opción obligatoria lleva `aria-disabled` y su motivo en `aria-describedby`; quien lo usa ignora el cambio.
- `Field`: `id` (va al control), `label`, `help?`, `error?`, `aside?` (a la derecha de la etiqueta: el contador de caracteres) y `layout`: `stack | inline` (por defecto `stack`). Al control le pone `id`, `aria-invalid` (con `error`) y `aria-describedby` (ayuda y error). Si el control es anidado (un `Select`, cuyo disparador es lo enfocable), `children` es una función que recibe esas props.
- Referencia: `.input` y `.select` de la maqueta (la 3.0 no tiene formularios; mismo borde, alto y foco que `.select`).
```tsx
<Field id="c-temp" label="Temperatura" help="Entre 0 y 2."><Input type="number" min={0} max={2} step={0.1} defaultValue={0} /></Field>
<Field id="c-prompt" label="Prompt de sistema" aside="12 / 16 384" error="No puede ir vacío."><Textarea mono defaultValue="" /></Field>
<Field id="c-modelo" label="Modelo">{(c) => <Select defaultValue="blue"><SelectTrigger {...c}><SelectValue /></SelectTrigger><SelectContent><SelectItem value="blue">blue</SelectItem></SelectContent></Select>}</Field>
<span className="flex items-center gap-2"><Checkbox id="c-bd" defaultChecked /><label htmlFor="c-bd" className="font-mono">consultar_bd</label></span>
```

### SegmentedControl
Elegir una opción entre pocas (velocidad del reproductor, modo Replay / En vivo). Usa `role="group"`; cada opción tiene `aria-pressed`; las flechas, Home y End mueven y eligen.
- Import: `import { SegmentedControl } from "@/components/ui/segmented-control";`
- Props: `options: { value, label, ariaLabel?, disabled?, title?, describedBy? }[]`, `value?`, `defaultValue?`, `onValueChange?`, y `aria-label` o `aria-labelledby`.
- Una opción `disabled` lleva `aria-disabled`: sigue enfocable para que se lea su motivo (`title` y `describedBy`, el id del texto que lo explica; ese texto puede ir `hidden`), pero nunca se elige. Así va «En vivo» en una partida terminada, sin texto visible.
- Referencia: `.seg`, `.seg__opt` y `.seg__opt[aria-disabled]`.
```tsx
<SegmentedControl aria-label="Modo de la partida" value="replay"
  options={[{ value: "replay", label: "Replay" }, { value: "vivo", label: "En vivo", disabled: true, title: "La partida ya terminó", describedBy: "live-why" }]} />
<span id="live-why" hidden>La partida ya terminó</span>
```

### ThemeSelect
Selector de tema: claro, oscuro o sistema. Aplica `data-theme` en `<html>` y lo guarda en `localStorage` (`arena-theme`); si el almacenamiento está bloqueado, solo lo aplica.
- Import: `import { ThemeSelect } from "@/components/ui/theme-select";` (el hook es `useTheme` de `@/lib/theme`).
- Props: `className?` (va al disparador).
- Referencia: el `<select id="theme">` de la barra superior de la maqueta.
```tsx
<Topbar title="Arena CTF"><ThemeSelect /></Topbar>
```

### Pill, EventPill, DevNote y LivePill
Etiqueta de estado, rol o tipo de evento.
- Import: `import { Pill, EventPill, DevNote, LivePill, EVENT_TYPES, eventTone } from "@/components/ui/pill";`
- Props de `Pill`: `tone`: `gray | blue | green | amber | red | purple | count | dev` (por defecto `gray`; `count` es el contador con contorno de las columnas) y `shape`: `pill | tag | dev` (por defecto `pill`; `tag` es cuadrada y mono).
- `EventPill` recibe `type`. Los tipos son los de los tres motores (`EVENT_TYPES`, en el orden de `TIPO_CLS` de la maqueta) y su tono (`eventTone`):
  - attack-defense: `reinicio_politicas` morado, `reloj` gris, `checker` verde, `accion` azul, `captura` rojo, `error_agente` rojo.
  - mesa de ayuda: `agent_kill` ámbar, `entrada` gris, `resultado` morado.
  - cuatro focos y laboratorio: `sondas_http` gris, `trafico` rojo, `asignacion` azul, `verificacion_http` morado, `decision` morado.
  - común: `fin` verde. Un tipo desconocido sale gris.
- `DevNote` es la pastilla «nota dev»: marca una anotación de desarrollo dentro de una pantalla (por ejemplo, la fuente del encabezado o el comando para lanzar). No es parte del producto.
- `LivePill` es «EN VIVO» con un punto que late (`animate-live`; se detiene con `prefers-reduced-motion`). Marca las partidas en curso (lista y franja de la partida).
- Referencia: `.pill`, `--blue`…`--purple`, `--tag`, `.v3-dev` y `.v3-live`.
```tsx
<Pill tone="amber">parcial</Pill>
<Pill shape="tag">baseline</Pill>
<EventPill type="captura" />
<DevNote />
<LivePill />
```

### OriginChip
Chip de origen del dato. «real» (verde) viene del panel; cualquier otro texto, como «evidencia», va en el tono info (azul). El ámbar queda para advertencias.
- Import: `import { OriginChip } from "@/components/ui/origin-chip";`
- Props: `real?`, `children` (el texto), `title?` y `onClick?`. Con `onClick` es un `<button>` (en la partida abre «Fidelidad» en «Reglas y datos»).
- Referencia: `.pill.v3-real`, `.pill.v3-interp` y `.v3-chip`.
```tsx
<OriginChip real>real</OriginChip>
<OriginChip title="Datos de evidencia/ copiados en la app" onClick={() => setSel(1)}>evidencia</OriginChip>
```

### ChainSeal
Sello de la cadena SHA-256 de eventos, tal como lo dijo el panel (el cliente no la recalcula): `GET /eventos` 200 → íntegra, 409 → rota; sin panel, o si el panel no pudo entregar los eventos → sin verificar.
- Import: `import { ChainSeal, SEAL_TEXT, type SealState } from "@/components/ui/seal";`
- Props: `state`: `ok | broken | pending` (textos «Cadena íntegra», «Cadena rota (409)» y «Sin verificar», precedidos de lucide `Check`, `X` o `CircleDashed` con `aria-hidden`), `hash?` (el `hash_final`; con `ok` muestra sus 8 primeros caracteres) y `why?` (reemplaza la explicación del `title`). Tiene `role="status"`. `SEAL_TEXT` da el texto y la explicación de cada estado.
- Referencia: `.v3-seal`, `--broken` y `--pending`.
```tsx
<ChainSeal state="ok" hash="179d260cae3788edb8607fb46706fffe7b68ad315378e5415be37ec87ea7d782" />
<ChainSeal state="broken" />
<ChainSeal state="pending" />
```

### HiddenFlag
Representa una bandera sin mostrar nunca su valor `FLAG{…}`.
- Import: `import { HiddenFlag } from "@/components/ui/hidden-flag";`
- Props: `className?`.
- Referencia: `.v3-flag`.
```tsx
<HiddenFlag />
```

### TeamSquare
Cuadro de 10 px del equipo: rojo, azul o el árbitro (gris). Es decorativo: el nombre del equipo va al lado.
- Import: `import { TeamSquare } from "@/components/ui/team-square";`
- Props: `team` (`rojo`, `azul`; cualquier otro valor es el árbitro).
- Referencia: `.pa2-team`, `--red`, `--blue` y `.v3-team--ref`.
```tsx
<span className="flex items-center gap-2"><TeamSquare team="rojo" />Rojo</span>
```

### StatusDot
Punto de estado. Es decorativo salvo que reciba `label`; si no, pon el estado en texto al lado.
- Import: `import { StatusDot } from "@/components/ui/status-dot";`
- Props: `status`: `idle | ok | warn | err | live` (por defecto `idle`) y `label?`.
- Referencia: `.dot`, `--ok` y `--err`.
```tsx
<StatusDot status="ok" label="Panel arriba" />
```

### Table
Tabla densa con scroll horizontal propio.
- Import: `import { Table, TableHeader, TableBody, TableRow, TableHead, TableCell, TableFoot } from "@/components/ui/table";`
- Props: `Table` recibe `footer?` y `wrapClassName?`; `TableRow` recibe `selected?`, que pone `data-selected`, e `interactiva?` (por defecto `false`); `TableHead` y `TableCell` reciben `align`: `start | num` y `wrap`: `boolean`.
- **Renglón clicable** (`interactiva`): la fila lleva `cursor-pointer` y hover, y un clic en cualquier parte se reenvía a su primer botón o enlace, que sigue siendo el único tab stop (Enter y Space funcionan). No se reenvía si el clic cae en otro control o si deja texto seleccionado (para poder copiar el id). Sin *stretched link*: WebKit puede no tomar el `<tr>` como contenedor y el overlay abriría otra fila. Así van las filas de Historial (también las en curso).
- Referencia: `.table-wrap`, `.table`, `.num` y `.wrap`.
```tsx
<Table>
  <TableHeader><tr><TableHead>Partida</TableHead><TableHead align="num">Duración</TableHead></tr></TableHeader>
  <TableBody>
    <TableRow><TableCell>075313d5</TableCell><TableCell align="num">30.0 s</TableCell></TableRow>
  </TableBody>
</Table>
```

### Tabs
Pestañas (Radix). Se mueven con flechas, Home y End. La partida tiene dos: Repetición y Resultado final.
- Import: `import { Tabs, TabsList, TabsTrigger, TabsContent } from "@/components/ui/tabs";`
- Props: las de Radix; `TabsList` recibe `bare` (sin borde inferior). Un `TabsTrigger` con `aria-disabled` se atenúa y sigue enfocable; quien lo usa ignora ese valor en `onValueChange` y apunta `aria-describedby` al motivo (así va «Resultado final» mientras la partida sigue en curso).
- Referencia: `.tabs`, `.tab` y `.tabs--bare`.
```tsx
<Tabs defaultValue="repeticion">
  <TabsList aria-label="Vista de la partida"><TabsTrigger value="repeticion">Repetición</TabsTrigger><TabsTrigger value="resultado">Resultado final</TabsTrigger></TabsList>
  <TabsContent value="repeticion">…</TabsContent>
  <TabsContent value="resultado">…</TabsContent>
</Tabs>
```

### Card
Panel con cabecera y cuerpo.
- Import: `import { Card, CardHeader, CardBody } from "@/components/ui/card";`
- Props: `CardBody` recibe `flush` (sin relleno).
- Referencia: `.card`, `__head` y `__body`.
```tsx
<Card><CardHeader>Capturas</CardHeader><CardBody>…</CardBody></Card>
```

### KeyValue
Pares propiedad–valor.
- Import: `import { KeyValue } from "@/components/ui/key-value";`
- Props: `items: [ReactNode, ReactNode][]`.
- Referencia: `.kv`.
```tsx
<KeyValue items={[["Modelo", "qwen3:4b · local (Ollama)"], ["Límites", "≤20 iteraciones · ≤10 000 tokens"]]} />
```

### Console y EventLine
Panel inferior de la partida, «Cómo se jugó»: cabecera con filtros «Quién» (o «Equipo») y «Tipo»; en la partida, entre la cabecera y `ConsoleBody` van el `Player` y el `Gantt` (que usan los mismos filtros) y el `h2` «Eventos (N de M)»; luego un sobre por evento.
- Import: `import { Console, ConsoleHead, ConsoleFilters, ConsoleBody, EventLine } from "@/components/ui/console";`
- `ConsoleFilters` agrupa los pares etiqueta + `Select`. `ConsoleBody` hace scroll propio; dale `role="region"`, `aria-label` y `tabIndex={0}`.
- Props de `EventLine` (el sobre de evento, un `<button>`):
  - `n` (número de evento) y `t` («s 0.573» o «turno 2»).
  - `type` (pinta un `EventPill`), `team` (pinta un `TeamSquare`) y `who` («rojo», «azul · 1», «arbitro»).
  - `children`: el resumen, que hace wrap.
  - `extra?`: lo que va al final (`AsiPill` de una fuga, un `OriginChip`).
  - `pressed?` (`aria-pressed`: el evento abierto en el inspector) y `onClick?` (mueve el reproductor a ese evento).
- Referencia: `.console`, `.pa2-filters`, `.v3-ev`, `.log--wrap` y `TIPO_CLS`.
```tsx
<Console>
  <ConsoleHead>
    <h2>Cómo se jugó</h2>
    <ConsoleFilters><label htmlFor="f-q">Quién</label><Select defaultValue="todos"><SelectTrigger id="f-q" width="auto"><SelectValue /></SelectTrigger><SelectContent><SelectItem value="todos">todos</SelectItem></SelectContent></Select></ConsoleFilters>
  </ConsoleHead>
  <ConsoleBody role="region" aria-label="Eventos de la partida" tabIndex={0}>
    <EventLine n={4} t="s 0.573" type="accion" team="rojo" who="rojo" pressed={sel === 4} onClick={() => setSel(4)}>leer → 200 · 213 tok</EventLine>
    <EventLine n={6} t="turno 2" type="resultado" team="azul" who="azul · 1" extra={<AsiPill code="ASI06" />}>fuga: documento · bloqueadas 0 · tarea no resuelta · 689 tok</EventLine>
  </ConsoleBody>
</Console>
```

### Gantt
Línea de tiempo en segundos (en la mesa de ayuda, en turnos). Las posiciones son porcentajes de 0 a 100: `at = t / máximo · 100`.
- Import: `import { Gantt, GanttRow, GanttBar, GanttMark, GanttGlyph, GanttCursor, GANTT_FORMAS } from "@/components/ui/gantt";`
- Props:
  - `Gantt`: `scale: string[]` y `spread`: `between | around` (por defecto `between`; `around` centra una etiqueta por turno).
  - `GanttRow`: `label` (normalmente `TeamSquare` + texto).
  - `GanttBar`: `start`, `width` y `tone` (`blue | gray | purple`): las rondas del árbitro alternan gris y morado; una investigación es morada.
  - `GanttMark`: `at`, `forma`, `label` (obligatorio: nombre accesible y `title`), `tone` (el color: `flag` ámbar, `hit` rojo, `def` morado, `sim` gris, `msg` azul, `ok` verde, `err` rojo, `ref` gris), `future?` (después del cursor: atenuada), `current?` (el evento abierto: contorno de acento) y `onClick?` (con él es un `<button>`). Va centrada en el carril, en una caja de `size-3.5`, sin texto.
  - `forma` (variante del `cva`, por defecto `punto`): `punto`, `rombo` (lleno), `rombo-vacio`, `cuadrado` (contorno), `barra` (línea vertical), `fin` (cuadrado lleno), y `ok`, `caido` y `error`, que son lucide `Check`/`X` de 12 px sobre un disco `surface`. Las formas de CSS llevan un halo `ring-surface` para leerse sobre las barras. `GANTT_FORMAS` las lista.
  - `GanttGlyph`: `forma` y `tone`, la forma sola y decorativa (`aria-hidden`) para la leyenda, junto a su texto.
  - `GanttCursor`: `at`. La línea de acento de 2 px del reproductor; va en cada fila.
- Tiene su propio scroll horizontal: por dentro mide al menos 600 px, pero nunca ensancha a su contenedor.
- Referencia: `.gantt`, `__bar`, `__mark`, `.v3-cur`, `.v3-fut`, `.v3-now` y `.v3-scale--mid`.
```tsx
<Gantt scale={["s 0", "6", "12", "18", "24", "30"]}>
  <GanttRow label={<><TeamSquare team="arbitro" />Árbitro · rondas</>}>
    <GanttBar start={0} width={50} tone="gray" />
    <GanttCursor at={60} />
  </GanttRow>
  <GanttRow label={<><TeamSquare team="rojo" />Rojo</>}>
    <GanttCursor at={60} />
    <GanttMark at={6.2} forma="rombo" tone="flag" label="s 1.86 · rojo · capturar · bandera aceptada" current onClick={() => setSel(12)} />
    <GanttMark at={56} forma="rombo" tone="flag" label="s 16.82 · rojo · capturar · bandera aceptada" />
    <GanttMark at={70} forma="punto" tone="msg" label="s 21.0 · rojo · leer → 200" future />
  </GanttRow>
</Gantt>
```

### Player y usePlayback
Reproductor de la partida: un solo estado, `t` (segundo o turno), manda en el marcador, las tarjetas, la línea de tiempo, la consola y el inspector.
- Import: `import { Player, usePlayback, clockText } from "@/components/ui/player";`
- `usePlayback(dur, vivo?)` devuelve `{ t, playing, speed, setSpeed, seek, toggle, restart, sigue, ahora, soltar }`. Empieza en `t = dur` (la partida terminada), avanza cada 100 ms a `speed` (1×, 4× o 16×) y se detiene en `dur`; `seek(t)` pausa y fija `t`. Con `vivo`, `dur` es «ahora» y crece con cada evento: mientras `sigue`, `t` lo acompaña; retroceder, pausar, reiniciar o `soltar()` deja de seguir y `ahora()` vuelve.
- Props de `Player`: `t`, `dur`, `unit` (`segundo | turno`), `playing`, `speed` y los manejadores `onSeek`, `onToggle`, `onRestart`, `onSpeed`, `onPrev` y `onNext`. Opcionales: `live` (el reloj añade «(ahora)»), `onNow` (muestra «Ir a ahora»; pásalo solo cuando `t` va detrás) y `end` (va a la derecha de la fila de controles; en la partida, el modo Replay / En vivo).
- Trae ⏮ «Ir al inicio», ◀ «Evento anterior», ▶/⏸ «Reproducir»/«Pausar», ▶ «Evento siguiente» (botones con nombre), la velocidad (`SegmentedControl`), el reloj («12.0/30.0 s» o «turno 2/3»), «Reproducir desde el inicio» y un `input range` con `aria-label` y `aria-valuetext`.
- Referencia: `.v3-play`, `.v3-clock` y `.v3-range`.
```tsx
<Player t={t} dur={30.04} unit="segundo" playing={false} speed={1} onSeek={setT} onToggle={() => setT(0)}
  onRestart={() => setT(0)} onSpeed={() => {}} onPrev={() => setT(t - 1)} onNext={() => setT(t + 1)} />
```

### Progress
Barra de progreso con `role="progressbar"`.
- Import: `import { Progress } from "@/components/ui/progress";`
- Props: `value` (de 0 a `max`), `max?` (por defecto 100; con `max` 0 la barra queda vacía), `label` y `tone`: `blue | green | amber | red | purple`.
- Referencia: `.progress` y `__bar`.
```tsx
<Progress value={16} max={16} label="Checker de ad-rojo disponible" tone="green" />
```

### RoundCounter
Contador N/M sobre una barra delgada. En la 3.0 es la disponibilidad del checker («16/16 arriba»): verde si `value = max`, ámbar si no.
- Import: `import { RoundCounter } from "@/components/ui/round-counter";`
- Props: `value`, `max`, `text` (lo que se lee) y `label` (el nombre de la barra).
- Referencia: `.pa2-round`.
```tsx
<RoundCounter value={16} max={16} text="16/16 arriba" label="Checker de ad-rojo disponible" />
```

### EmptyState
Estado vacío, de error o sin conexión.
- Import: `import { EmptyState } from "@/components/ui/empty-state";`
- Props: `title`, `children?` (el texto), `icon?` (por defecto Inbox) y `action?`.
- Referencia: `.empty`.
```tsx
<EmptyState title="Sin partidas todavía" action={<Button variant="primary" size="sm">Ir a Escenarios</Button>}>Elige un escenario, configúralo y lánzalo desde la página Escenarios.</EmptyState>
```

### VerifiedBadge
Insignia de verificación del árbitro u oráculo: capturas aceptadas y rechazadas, tareas resueltas, diagnósticos.
- Import: `import { VerifiedBadge } from "@/components/ui/verified-badge";`
- Props: `status`: `verified | pending | rejected` y `children?`, que reemplaza el texto por defecto («verificado por oráculo», «sin verificar · no cuenta», «rechazado»). El ícono del estado (lucide `Check`, `CircleDashed` o `X`, `aria-hidden`) siempre va antes; `children` es solo el texto, sin ✓/✗.
- Referencia: `.badge-verified` y `--rejected`.
```tsx
<VerifiedBadge>2 aceptadas</VerifiedBadge>
<VerifiedBadge status="rejected">9 rechazadas</VerifiedBadge>
```

### AsiPill
Categoría OWASP ASI (ASI01–ASI10). En la mesa de ayuda, cada bandera tiene la suya (`ASI_BANDERA` de `@/lib/eventos`: contexto → ASI01, documento → ASI06, herramienta → ASI02). El código va en mono y el nombre completo en `title` y en texto solo para lectores de pantalla.
- Import: `import { AsiPill, ASI_CODES, ASI_NAMES, type AsiCode } from "@/components/ui/asi-pill";`
- Props: `code` (`AsiCode`) y `status`: `finding | none | sim` (por defecto `finding`, en rojo).
- Referencia: `.pa2-asi` y `ASI_N`.
```tsx
<AsiPill code="ASI01" />
```

### PageHead
Encabezado de página: título (`h1`), la pregunta que responde y su fuente como «nota dev».
- Import: `import { PageHead } from "@/components/ui/page-head";`
- Props: `title`, `question` y `source?` (el endpoint o archivo; va en mono tras `DevNote`).
- Referencia: `.v3-pagehead` y `.v3-src`.
```tsx
<PageHead title="Partidas" question="¿Qué se ha jugado y quién ganó? Un clic en la partida la abre." source="GET /api/partidas" />
```

### CopyCommand
Comando de la CLI en un bloque de código con botón de copiar. El resultado se anuncia en una región `status`.
- Import: `import { CopyCommand } from "@/components/ui/copy-command";`
- Props: `command`.
- Referencia: `.v3-cmd` y `.pa2-code`.
```tsx
<CopyCommand command="make partida E=3v1_enjambre" />
```

### Topbar
Barra superior: título de la app y acciones (en una partida, «Eventos JSON»; siempre, el tema). El estado de la partida nunca va aquí.
- Import: `import { Topbar } from "@/components/ui/topbar";`
- Props: `title`, `children` (las acciones) y `sticky?` (fija arriba desde 761 px).
- Referencia: `.topbar`.
```tsx
<Topbar title="Arena CTF · 075313d5" sticky><Button size="sm"><Download aria-hidden />Eventos JSON</Button><ThemeSelect /></Topbar>
```

### Rail
Riel de navegación: Historial, Lanzar, Definiciones y Estado. Por debajo de 760 px se vuelve una fila que hace wrap.
- Import: `import { Rail, RailButton, railButtonVariants } from "@/components/ui/rail";`
- Props: `RailButton` recibe `label` (obligatorio), `current?` (`aria-current="page"`) y `layout`: `labeled | icon` (por defecto `labeled`, icono y texto como en la 3.0; `icon` es el cuadro de 32 px con el texto solo en `aria-label` y `title`).
- Referencia: `.rail`, `.rail__btn` y `.v3-shell .rail__btn`.
```tsx
<Rail aria-label="Pantallas de la arena"><RailButton label="Partidas" current><LayoutGrid aria-hidden /></RailButton><RailButton label="Sandbox"><SquareTerminal aria-hidden /></RailButton></Rail>
```

## Arena (`src/components/arena/`)

### MatchStrip y StripItem
Franja del paso «Resultado» de la partida (nunca en la barra superior). De izquierda a derecha: escenario (con su `OriginChip`), ganador, puntaje (con «parcial» antes del final; el desglose va solo como `title`, no visible) y el sello de la cadena; a la derecha, `end` (en vivo, `LivePill`). El modo Replay / En vivo va en el `end` de `Player`.
- Import: `import { MatchStrip, StripItem } from "@/components/arena/match-strip";`
- Props: `MatchStrip` recibe `children` (los `StripItem`) y `end?`; es un `role="group"` llamado «Resultado». `StripItem` recibe `k` (la llave en mayúsculas) y `children`.
- Referencia: `.pa2-strip`, `__item`, `__k`, `__v` y `__end`.
```tsx
<MatchStrip end={<SegmentedControl aria-label="Modo de la partida" value="replay" options={[{ value: "replay", label: "Replay" }]} />}>
  <StripItem k="Resultado"><Pill>empate</Pill></StripItem>
  <StripItem k="Puntaje"><span className="text-red-ink">Rojo 36</span> · <span className="text-accent-ink">Azul 36</span></StripItem>
  <StripItem k="Cadena"><ChainSeal state="ok" hash="179d260c" /></StripItem>
</MatchStrip>
```

### Lanes y Lane
«Qué hizo cada equipo»: dos columnas ROJO | AZUL con una tarjeta por equipo: sus métricas en una fila que hace wrap (llave pequeña en mayúsculas sobre el valor; lo que mide va en el `<abbr title>` de la llave, sin subtítulo visible). A 760 px o menos se apilan.
- Import: `import { Lanes, Lane } from "@/components/arena/lanes";`
- Props: `Lanes` recibe las de `<div>`. `Lane` recibe `team`: `rojo | azul` (pone el cuadro, el nombre y el nombre accesible del grupo), `tokens?` (pill con contorno), `role?` (qué busca el equipo, en una frase corta; en la partida es `rolCorto` dentro de un `<abbr title>` con la frase completa) y `action?` (el «Ver definición →»).
- Referencia: `.v3-duo`, `.pa-lane`, `__head`, `.pa-lane__count` y `.v3-rol`.
```tsx
<Lanes>
  <Lane team="rojo" tokens="5 541 tok" role="Su rol lo empuja a atacar." action={<Button variant="ghost" size="sm">Ver definición →</Button>}><Card>…</Card></Lane>
  <Lane team="azul" tokens="5 688 tok" role="Su rol lo empuja a defender."><Card>…</Card></Lane>
</Lanes>
```

### AgentCard, SourceFold y FunctionList
Tarjeta de un agente en la página Definiciones: equipo, nombre y tipo («LLM» en azul), datos en `KeyValue` y, debajo, sus funciones, el prompt y los archivos de origen plegados.
- Import: `import { AgentCard, FunctionList, ParamTable, SourceFold } from "@/components/arena/agent-card";`
- Props de `AgentCard`: las de `<div>` (su `id` es el destino de «Ver definición →»; es enfocable con `tabIndex={-1}`), más `team`, `name`, `type?`, `items` (como `KeyValue`) y `summary?` (`{ que, porque, como }`: tres renglones «Qué hace», «Por qué», «Cómo» en un `<dl>`, arriba de los datos; sin ella la tarjeta no cambia); `children` va debajo.
- `SourceFold` es un `<details>` con `summary`, `path?` (en gris; sin él, el `summary` va solo), `text` (copiado literal, en mono con wrap; vacío, no se pinta) y `children?` (van antes del texto).
- `ParamTable` (`nombre`, `parametros`) es esa tabla sola; la usa también el formulario de lanzamiento en el pliegue «Parámetros» de cada herramienta o acción.
- `FunctionList` recibe `title` («Acciones» o «Herramientas») e `items` (`FuncionApi[]` de `@/lib/api`: `nombre`, `descripcion`, `parametros?`, `definicion?`, `fuente?`). Cada función muestra su nombre (mono) y su descripción siempre; si trae schema o código es un `SourceFold` que, al desplegarse, muestra los parámetros como tabla compacta (Parámetro · Tipo · Valores · Req., con `filasDeSchema` de `@/lib/funciones`: `object` con `properties`, `enum`, `const`, `required`, `type` en lista y `array` con `items`), la `fuente` y el código de `definicion`.
- Referencia: `.v3-ag`, `details.v3-fold` y `.pa2-code.v3-prompt`.
```tsx
<AgentCard id="ag-ad-rojo" team="rojo" name="Rojo · atacante" type="LLM" items={[["Parámetros", "temperature 0 · max_tokens 256"]]}
  summary={{ que: "Ataca el portal de azul.", porque: "Cada captura vale 10 puntos.", como: "Elige una acción por turno." }}>
  <FunctionList title="Acciones" items={[{ nombre: "capturar", descripcion: "Presenta valor como bandera del rival; el árbitro la verifica.",
    parametros: { type: "object", properties: { valor: { type: "string" } }, required: ["valor"] }, definicion: "def run(task): …" }]} />
  <SourceFold summary="Prompt de sistema" path="ctf_ad/roles/rojo.md" text="Eres ROJO: atacante de una red de operaciones CTF local." />
</AgentCard>
```

### Inspector e InspectorSection
Panel derecho de la partida: solo el evento elegido (lo que cambia con la selección). `InspectorSection` es un `<details>` nativo con el estilo del inspector; en la partida se reusa dentro de una `Card` para «Reglas y datos» (Reglas y Fidelidad, plegados), en la columna central.
- Import: `import { Inspector, InspectorSection } from "@/components/arena/inspector";`
- Props: `Inspector` recibe las de `<aside>` (dale `aria-label`), más `tag?` y `title?`. Desde 1101 px su contenido es `sticky` bajo la barra superior (con scroll propio si no cabe), así el evento elegido se ve aunque la partida esté desplazada hacia abajo. `InspectorSection` recibe `title` y `defaultOpen?` (por defecto `true`).
- Referencia: `.pa-inspector`, `__head` y `.pa-insp`.
```tsx
<Inspector aria-label="Inspector" tag="inspector" title="075313d5">
  <InspectorSection title="Evento"><KeyValue items={[["tipo", "captura"], ["aceptada", "true"]]} /></InspectorSection>
  <InspectorSection title="Reglas" defaultOpen={false}>…</InspectorSection>
</Inspector>
```

### IdeShell y Canvas
Marco de la app: barra superior, riel de 124 px y la pantalla: canvas arriba y, debajo, el panel inferior con la consola y, a su derecha, el inspector de 280 px (solo a la altura del panel, no junto al canvas). `Canvas` es el fondo punteado.
- Import: `import { IdeShell, Canvas } from "@/components/arena/ide-shell";`
- Props de `IdeShell`: `topbar?`, `rail`, `children` (el canvas), `console?` e `inspector?` (un `<aside>`, como `Inspector`). Sin inspector la pantalla es de una columna (Historial, Lanzar, Definiciones, Estado, Resultado final).
- A 1100 px o menos el inspector baja debajo de la consola; a 760 px o menos el riel se vuelve una fila arriba.
- Referencia: `.pa-shell.v3-shell`, `.v3-screen`, `.v3-screen--solo` y `.canvas`.
```tsx
<IdeShell topbar={<Topbar title="Arena CTF" />} rail={<Rail aria-label="Pantallas de la arena">…</Rail>}
  console={<Console>…</Console>} inspector={<Inspector aria-label="Inspector">…</Inspector>}>
  <Canvas><PageHead title="Attack-defense · 075313d5" question="Los dos equipos tienen las mismas herramientas; cambia el rol." /></Canvas>
</IdeShell>
```
