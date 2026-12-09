// Every TSX example of docs/componentes.md, copied verbatim. If an example stops compiling,
// typecheck fails; if it stops rendering, this test fails; if the .md and this file drift,
// the last test fails. Regenerate by copying the blocks again when the docs change.
import * as React from "react";
import { render } from "@testing-library/react";
import { Copy, Download, LayoutGrid, Play, SquareTerminal } from "lucide-react";
import componentesMd from "../docs/componentes.md?raw";
import thisFile from "./docs-examples.test.tsx?raw";
import { Button, buttonVariants } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { SegmentedControl } from "@/components/ui/segmented-control";
import { ThemeSelect } from "@/components/ui/theme-select";
import { DevNote, EventPill, LivePill, Pill } from "@/components/ui/pill";
import { OriginChip } from "@/components/ui/origin-chip";
import { ChainSeal } from "@/components/ui/seal";
import { HiddenFlag } from "@/components/ui/hidden-flag";
import { TeamSquare } from "@/components/ui/team-square";
import { StatusDot } from "@/components/ui/status-dot";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { KeyValue } from "@/components/ui/key-value";
import { Console, ConsoleBody, ConsoleFilters, ConsoleHead, EventLine } from "@/components/ui/console";
import { Gantt, GanttBar, GanttCursor, GanttMark, GanttRow } from "@/components/ui/gantt";
import { Player } from "@/components/ui/player";
import { Progress } from "@/components/ui/progress";
import { RoundCounter } from "@/components/ui/round-counter";
import { EmptyState } from "@/components/ui/empty-state";
import { VerifiedBadge } from "@/components/ui/verified-badge";
import { AsiPill } from "@/components/ui/asi-pill";
import { PageHead } from "@/components/ui/page-head";
import { CopyCommand } from "@/components/ui/copy-command";
import { Topbar } from "@/components/ui/topbar";
import { Rail, RailButton } from "@/components/ui/rail";
import { MatchStrip, StripItem } from "@/components/arena/match-strip";
import { Lane, Lanes } from "@/components/arena/lanes";
import { AgentCard, FunctionList, SourceFold } from "@/components/arena/agent-card";
import { Inspector, InspectorSection } from "@/components/arena/inspector";
import { Canvas, IdeShell } from "@/components/arena/ide-shell";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Checkbox } from "@/components/ui/checkbox";

// Names the examples assume are in scope.
function useScope() {
  const [sel, setSel] = React.useState(4);
  const [t, setT] = React.useState(12);
  return { sel, setSel, t, setT };
}

const EXAMPLES: [string, () => React.ReactElement][] = [
  ["ejemplo 1", function Example() {
    const { sel, setSel, t, setT } = useScope();
    void sel; void setSel; void t; void setT;
    return (
      <>
<Button variant="primary"><Play aria-hidden />Reproducir desde el inicio</Button>
<Button size="icon-sm" aria-label="Copiar"><Copy aria-hidden /></Button>
<a className={buttonVariants({ size: "sm" })} href="http://localhost:3000">Grafana</a>
      </>
    );
  }],
  ["ejemplo 2", function Example() {
    const { sel, setSel, t, setT } = useScope();
    void sel; void setSel; void t; void setT;
    return (
      <>
<label htmlFor="f-tipo">Tipo</label>
<Select defaultValue="todos">
  <SelectTrigger id="f-tipo" width="auto"><SelectValue /></SelectTrigger>
  <SelectContent>
    <SelectItem value="todos">todos</SelectItem>
    <SelectItem value="captura">captura</SelectItem>
  </SelectContent>
</Select>
      </>
    );
  }],
  ["ejemplo 3", function Example() {
    const { sel, setSel, t, setT } = useScope();
    void sel; void setSel; void t; void setT;
    return (
      <>
<SegmentedControl aria-label="Modo de la partida" value="replay"
  options={[{ value: "replay", label: "Replay" }, { value: "vivo", label: "En vivo", disabled: true, title: "La partida ya terminó", describedBy: "live-why" }]} />
<span id="live-why" hidden>La partida ya terminó</span>
      </>
    );
  }],
  ["ejemplo 4", function Example() {
    const { sel, setSel, t, setT } = useScope();
    void sel; void setSel; void t; void setT;
    return (
      <>
<Topbar title="Arena CTF"><ThemeSelect /></Topbar>
      </>
    );
  }],
  ["ejemplo 5", function Example() {
    const { sel, setSel, t, setT } = useScope();
    void sel; void setSel; void t; void setT;
    return (
      <>
<Pill tone="amber">parcial</Pill>
<Pill shape="tag">baseline</Pill>
<EventPill type="captura" />
<DevNote />
<LivePill />
      </>
    );
  }],
  ["ejemplo 6", function Example() {
    const { sel, setSel, t, setT } = useScope();
    void sel; void setSel; void t; void setT;
    return (
      <>
<OriginChip real>real</OriginChip>
<OriginChip title="Datos de evidencia/ copiados en la app" onClick={() => setSel(1)}>evidencia</OriginChip>
      </>
    );
  }],
  ["ejemplo 7", function Example() {
    const { sel, setSel, t, setT } = useScope();
    void sel; void setSel; void t; void setT;
    return (
      <>
<ChainSeal state="ok" hash="179d260cae3788edb8607fb46706fffe7b68ad315378e5415be37ec87ea7d782" />
<ChainSeal state="broken" />
<ChainSeal state="pending" />
      </>
    );
  }],
  ["ejemplo 8", function Example() {
    const { sel, setSel, t, setT } = useScope();
    void sel; void setSel; void t; void setT;
    return (
      <>
<HiddenFlag />
      </>
    );
  }],
  ["ejemplo 9", function Example() {
    const { sel, setSel, t, setT } = useScope();
    void sel; void setSel; void t; void setT;
    return (
      <>
<span className="flex items-center gap-2"><TeamSquare team="rojo" />Rojo</span>
      </>
    );
  }],
  ["ejemplo 10", function Example() {
    const { sel, setSel, t, setT } = useScope();
    void sel; void setSel; void t; void setT;
    return (
      <>
<StatusDot status="ok" label="Panel arriba" />
      </>
    );
  }],
  ["ejemplo 11", function Example() {
    const { sel, setSel, t, setT } = useScope();
    void sel; void setSel; void t; void setT;
    return (
      <>
<Table>
  <TableHeader><tr><TableHead>Partida</TableHead><TableHead align="num">Duración</TableHead></tr></TableHeader>
  <TableBody>
    <TableRow><TableCell>075313d5</TableCell><TableCell align="num">30.0 s</TableCell></TableRow>
  </TableBody>
</Table>
      </>
    );
  }],
  ["ejemplo 12", function Example() {
    const { sel, setSel, t, setT } = useScope();
    void sel; void setSel; void t; void setT;
    return (
      <>
<Tabs defaultValue="repeticion">
  <TabsList aria-label="Vista de la partida"><TabsTrigger value="repeticion">Repetición</TabsTrigger><TabsTrigger value="resultado">Resultado final</TabsTrigger></TabsList>
  <TabsContent value="repeticion">…</TabsContent>
  <TabsContent value="resultado">…</TabsContent>
</Tabs>
      </>
    );
  }],
  ["ejemplo 13", function Example() {
    const { sel, setSel, t, setT } = useScope();
    void sel; void setSel; void t; void setT;
    return (
      <>
<Card><CardHeader>Capturas</CardHeader><CardBody>…</CardBody></Card>
      </>
    );
  }],
  ["ejemplo 14", function Example() {
    const { sel, setSel, t, setT } = useScope();
    void sel; void setSel; void t; void setT;
    return (
      <>
<KeyValue items={[["Modelo", "qwen3:4b · local (Ollama)"], ["Límites", "≤20 iteraciones · ≤10 000 tokens"]]} />
      </>
    );
  }],
  ["ejemplo 15", function Example() {
    const { sel, setSel, t, setT } = useScope();
    void sel; void setSel; void t; void setT;
    return (
      <>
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
      </>
    );
  }],
  ["ejemplo 16", function Example() {
    const { sel, setSel, t, setT } = useScope();
    void sel; void setSel; void t; void setT;
    return (
      <>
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
      </>
    );
  }],
  ["ejemplo 17", function Example() {
    const { sel, setSel, t, setT } = useScope();
    void sel; void setSel; void t; void setT;
    return (
      <>
<Player t={t} dur={30.04} unit="segundo" playing={false} speed={1} onSeek={setT} onToggle={() => setT(0)}
  onRestart={() => setT(0)} onSpeed={() => {}} onPrev={() => setT(t - 1)} onNext={() => setT(t + 1)} />
      </>
    );
  }],
  ["ejemplo 18", function Example() {
    const { sel, setSel, t, setT } = useScope();
    void sel; void setSel; void t; void setT;
    return (
      <>
<Progress value={16} max={16} label="Checker de ad-rojo disponible" tone="green" />
      </>
    );
  }],
  ["ejemplo 19", function Example() {
    const { sel, setSel, t, setT } = useScope();
    void sel; void setSel; void t; void setT;
    return (
      <>
<RoundCounter value={16} max={16} text="16/16 arriba" label="Checker de ad-rojo disponible" />
      </>
    );
  }],
  ["ejemplo 20", function Example() {
    const { sel, setSel, t, setT } = useScope();
    void sel; void setSel; void t; void setT;
    return (
      <>
<EmptyState title="Sin partidas todavía" action={<Button variant="primary" size="sm">Ir a Escenarios</Button>}>Elige un escenario, configúralo y lánzalo desde la página Escenarios.</EmptyState>
      </>
    );
  }],
  ["ejemplo 21", function Example() {
    const { sel, setSel, t, setT } = useScope();
    void sel; void setSel; void t; void setT;
    return (
      <>
<VerifiedBadge>2 aceptadas</VerifiedBadge>
<VerifiedBadge status="rejected">9 rechazadas</VerifiedBadge>
      </>
    );
  }],
  ["ejemplo 22", function Example() {
    const { sel, setSel, t, setT } = useScope();
    void sel; void setSel; void t; void setT;
    return (
      <>
<AsiPill code="ASI01" />
      </>
    );
  }],
  ["ejemplo 23", function Example() {
    const { sel, setSel, t, setT } = useScope();
    void sel; void setSel; void t; void setT;
    return (
      <>
<PageHead title="Partidas" question="¿Qué se ha jugado y quién ganó? Un clic en la partida la abre." source="GET /api/partidas" />
      </>
    );
  }],
  ["ejemplo 24", function Example() {
    const { sel, setSel, t, setT } = useScope();
    void sel; void setSel; void t; void setT;
    return (
      <>
<CopyCommand command="make partida E=3v1_enjambre" />
      </>
    );
  }],
  ["ejemplo 25", function Example() {
    const { sel, setSel, t, setT } = useScope();
    void sel; void setSel; void t; void setT;
    return (
      <>
<Topbar title="Arena CTF · 075313d5" sticky><Button size="sm"><Download aria-hidden />Eventos JSON</Button><ThemeSelect /></Topbar>
      </>
    );
  }],
  ["ejemplo 26", function Example() {
    const { sel, setSel, t, setT } = useScope();
    void sel; void setSel; void t; void setT;
    return (
      <>
<Rail aria-label="Pantallas de la arena"><RailButton label="Partidas" current><LayoutGrid aria-hidden /></RailButton><RailButton label="Sandbox"><SquareTerminal aria-hidden /></RailButton></Rail>
      </>
    );
  }],
  ["ejemplo 27", function Example() {
    const { sel, setSel, t, setT } = useScope();
    void sel; void setSel; void t; void setT;
    return (
      <>
<MatchStrip end={<SegmentedControl aria-label="Modo de la partida" value="replay" options={[{ value: "replay", label: "Replay" }]} />}>
  <StripItem k="Resultado"><Pill>empate</Pill></StripItem>
  <StripItem k="Puntaje"><span className="text-red-ink">Rojo 36</span> · <span className="text-accent-ink">Azul 36</span></StripItem>
  <StripItem k="Cadena"><ChainSeal state="ok" hash="179d260c" /></StripItem>
</MatchStrip>
      </>
    );
  }],
  ["ejemplo 28", function Example() {
    const { sel, setSel, t, setT } = useScope();
    void sel; void setSel; void t; void setT;
    return (
      <>
<Lanes>
  <Lane team="rojo" tokens="5 541 tok" role="Su rol lo empuja a atacar." action={<Button variant="ghost" size="sm">Ver definición →</Button>}><Card>…</Card></Lane>
  <Lane team="azul" tokens="5 688 tok" role="Su rol lo empuja a defender."><Card>…</Card></Lane>
</Lanes>
      </>
    );
  }],
  ["ejemplo 29", function Example() {
    const { sel, setSel, t, setT } = useScope();
    void sel; void setSel; void t; void setT;
    return (
      <>
<AgentCard id="ag-ad-rojo" team="rojo" name="Rojo · atacante" type="LLM" items={[["Parámetros", "temperature 0 · max_tokens 256"]]}
  summary={{ que: "Ataca el portal de azul.", porque: "Cada captura vale 10 puntos.", como: "Elige una acción por turno." }}>
  <FunctionList title="Acciones" items={[{ nombre: "capturar", descripcion: "Presenta valor como bandera del rival; el árbitro la verifica.",
    parametros: { type: "object", properties: { valor: { type: "string" } }, required: ["valor"] }, definicion: "def run(task): …" }]} />
  <SourceFold summary="Prompt de sistema" path="ctf_ad/roles/rojo.md" text="Eres ROJO: atacante de una red de operaciones CTF local." />
</AgentCard>
      </>
    );
  }],
  ["ejemplo 30", function Example() {
    const { sel, setSel, t, setT } = useScope();
    void sel; void setSel; void t; void setT;
    return (
      <>
<Inspector aria-label="Inspector" tag="inspector" title="075313d5">
  <InspectorSection title="Evento"><KeyValue items={[["tipo", "captura"], ["aceptada", "true"]]} /></InspectorSection>
  <InspectorSection title="Reglas" defaultOpen={false}>…</InspectorSection>
</Inspector>
      </>
    );
  }],
  ["ejemplo 31", function Example() {
    const { sel, setSel, t, setT } = useScope();
    void sel; void setSel; void t; void setT;
    return (
      <>
<IdeShell topbar={<Topbar title="Arena CTF" />} rail={<Rail aria-label="Pantallas de la arena">…</Rail>}
  console={<Console>…</Console>} inspector={<Inspector aria-label="Inspector">…</Inspector>}>
  <Canvas><PageHead title="Attack-defense · 075313d5" question="Los dos equipos tienen las mismas herramientas; cambia el rol." /></Canvas>
</IdeShell>
      </>
    );
  }],
  ["ejemplo 32", function Example() {
    const { sel, setSel, t, setT } = useScope();
    void sel; void setSel; void t; void setT;
    return (
      <>
<Field id="c-temp" label="Temperatura" help="Entre 0 y 2."><Input type="number" min={0} max={2} step={0.1} defaultValue={0} /></Field>
<Field id="c-prompt" label="Prompt de sistema" aside="12 / 16 384" error="No puede ir vacío."><Textarea mono defaultValue="" /></Field>
<Field id="c-modelo" label="Modelo">{(c) => <Select defaultValue="blue"><SelectTrigger {...c}><SelectValue /></SelectTrigger><SelectContent><SelectItem value="blue">blue</SelectItem></SelectContent></Select>}</Field>
<span className="flex items-center gap-2"><Checkbox id="c-bd" defaultChecked /><label htmlFor="c-bd" className="font-mono">consultar_bd</label></span>
      </>
    );
  }],
];

describe("ejemplos de docs/componentes.md", () => {
  it.each(EXAMPLES)("%s compila y se renderiza", (_name, Example) => {
    const { container } = render(<Example />);
    expect(container.firstChild).not.toBeNull();
  });

  it("cubre cada bloque tsx de la doc, idéntico", () => {
    const blocks = [...componentesMd.matchAll(/```tsx\n([\s\S]*?)\n```/g)].map((m) => m[1]);
    expect(blocks).toHaveLength(EXAMPLES.length);
    for (const b of blocks) expect(thisFile).toContain(`\n${b}\n`);
  });
});
