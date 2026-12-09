import * as React from "react";
import { Download } from "lucide-react";
import { Canvas } from "@/components/arena/ide-shell";
import { Inspector, InspectorSection } from "@/components/arena/inspector";
import { Lane, Lanes } from "@/components/arena/lanes";
import { MatchStrip, StripItem } from "@/components/arena/match-strip";
import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { Console, ConsoleBody, ConsoleFilters, ConsoleHead, EventLine } from "@/components/ui/console";
import { EmptyState } from "@/components/ui/empty-state";
import { Gantt, GanttBar, GanttCursor, GanttGlyph, GanttMark, GanttRow } from "@/components/ui/gantt";
import { KeyValue } from "@/components/ui/key-value";
import { OriginChip } from "@/components/ui/origin-chip";
import { PageHead } from "@/components/ui/page-head";
import { LivePill, Pill } from "@/components/ui/pill";
import { Player, usePlayback } from "@/components/ui/player";
import { ChainSeal, SEAL_TEXT, type SealState } from "@/components/ui/seal";
import { SegmentedControl } from "@/components/ui/segmented-control";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { TeamSquare } from "@/components/ui/team-square";
import { AsiPill } from "@/components/ui/asi-pill";
import { ESCENARIOS } from "@/data/escenarios";
import { ErrorHttp, partidaConEventos, seguirPartida, type Cadena, type FinStream, type Origen } from "@/lib/api";
import {
  ASI_BANDERA, componentesEn, desgloseTexto, eje, EPS, familia, familiaDeEventos, casosDe, inicioDe, marcadorEn, nf, resumen, type Evento,
  type Familia, type Reporte,
} from "@/lib/eventos";
import { useApi } from "@/lib/use-api";
import { AVISO, AvisoRespaldo, Cargando, corto, ErrorPanel, Ganador, ir, Marcador, Term } from "./comun";
import { filtrarLinea, ladoAD, ladoMesa, ladoRed, lineaAD, lineaMesa, lineaRed, reglas, type Linea } from "./lados";
import { Marco } from "./marco";

type Tab = "repeticion" | "resultado";
const SELLO: Record<Cadena, SealState> = { integra: "ok", rota: "broken", sin_verificar: "pending" };
const FALLO_EVENTOS = "El panel no pudo entregar los eventos de esta partida (fallo de red o error del panel distinto de 409). Revisa los logs del panel.";
const LIVE_TXT = "La partida ya terminó: «En vivo» solo aplica a partidas en curso.";
const RESULTADO_TXT = "«Resultado final» necesita el reporte, que se escribe al terminar la partida";
const VERIFICA_AL_FINAL = "Se verifica al terminar la partida";
const SIN_FILTRO = "Sin eventos con estos filtros.";
const INCOMPLETA = "Partida incompleta: el motor dejó de escribir sin reporte.";
const SIN_SEGUIR = "No se pudo seguir la partida (¿terminó, no existe o el panel se reinició?)";

function descargar(id: string, ev: Evento[]) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([JSON.stringify(ev, null, 2)], { type: "application/json" }));
  a.download = `${id}-eventos.json`;
  document.body.append(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(a.href);
}

/** Opens «Fidelidad» in «Reglas y datos» (target of the origin chip). */
function abrirFidelidad() {
  const d = document.getElementById("fid")?.closest("details");
  if (!d) return;
  d.open = true;
  d.scrollIntoView({ block: "nearest" });
  d.querySelector("summary")?.focus();
}

/** Opens «Configuración» in «Reglas y datos» (target of the «config personalizada» chip). */
function abrirConfig() {
  const d = document.getElementById("config-partida")?.closest("details");
  if (!d) return;
  d.open = true;
  d.scrollIntoView({ block: "nearest" });
  d.querySelector("summary")?.focus();
}

export function Partida({ id, tab }: { id: string; tab: Tab }) {
  const [carga, setCarga] = React.useState(0);
  const r = useApi(() => partidaConEventos(id), [id, carga]);
  // no report yet: the match may be in progress; EnVivo tries its event stream
  if (r.estado === "error" && r.error instanceof ErrorHttp && r.error.status === 404)
    return <EnVivo id={id} recargar={() => setCarga((n) => n + 1)} />;
  if (r.estado !== "ok")
    return (
      <Marco titulo={`Arena CTF · ${corto(id)}`}>
        <Canvas>
          <Migas id={id} />
          {r.estado === "cargando" ? <Cargando /> : <ErrorPanel error={r.error} />}
        </Canvas>
      </Marco>
    );
  const [{ datos: rep, origen, archivo }, { eventos: ev, cadena, fallo }] = r.datos;
  return <Vista rep={rep} origen={origen} archivo={archivo} ev={ev} cadena={cadena} fallo={fallo} tab={tab} />;
}

/** Report stand-in while the match runs: the stream brings only events. `escenario` is one of the
 *  family (the scoring only depends on the family); tokens add up the events received. */
function reporteParcial(id: string, fam: Familia, ev: Evento[]): Reporte {
  const tokens = { rojo: 0, azul: 0 };
  for (const e of ev)
    if ((e.equipo === "rojo" || e.equipo === "azul") && "tokens" in e && typeof e.tokens === "number") tokens[e.equipo] += e.tokens;
  const escenario = ESCENARIOS[fam].api[0];
  const { fin } = eje(ev);
  return {
    id, escenario, tokens, ganador: "", puntajes: marcadorEn(ev, fin, escenario), duracion_s: fin,
    modelo: "—", version_reglas: "—", rol_rojo: "—", hash_final: "", capturas: null,
  };
}

/** A match in progress: its events arrive over SSE; at `fin` the stream closes and `recargar`
 *  reads the report and the verified events (sello real, Resultado final). `abandonada`: the
 *  engine stopped writing without a report; `error`: the stream failed (offers «Reconectar»). */
function EnVivo({ id, recargar }: { id: string; recargar: () => void }) {
  const [ev, setEv] = React.useState<Evento[]>([]);
  const [estado, setEstado] = React.useState<Vivo["estado"]>("vivo");
  React.useEffect(
    () => seguirPartida(id, (e) => setEv((x) => [...x, e]), (como: FinStream) => (como === "fin" ? recargar() : setEstado(como))),
    // eslint-disable-next-line react-hooks/exhaustive-deps -- one stream per id
    [id],
  );
  const fam = familiaDeEventos(ev);
  const rep = React.useMemo(() => fam && reporteParcial(id, fam, ev), [id, fam, ev]);
  if (!rep)
    return (
      <Marco titulo={`Arena CTF · ${corto(id)}`}>
        <Canvas>
          <Migas id={id} />
          {estado === "abandonada" ? (
            <EmptyState title="Partida incompleta">{INCOMPLETA}</EmptyState>
          ) : estado === "error" ? (
            <EmptyState title="No se pudo seguir la partida">
              <span className="grid gap-2 justify-items-center">
                {SIN_SEGUIR}
                <Button size="sm" onClick={recargar}>Reconectar</Button>
              </span>
            </EmptyState>
          ) : (
            <p role="status" className="m-0 flex flex-wrap items-center gap-2 text-sm text-text-2"><LivePill />Esperando los primeros eventos…</p>
          )}
        </Canvas>
      </Marco>
    );
  return <Vista rep={rep} origen="panel" ev={ev} cadena="sin_verificar" tab="repeticion" vivo={{ estado, recargar }} />;
}

type Vivo = { estado: "vivo" | "error" | "abandonada"; recargar: () => void };

function Migas({ id, rep }: { id: string; rep?: Reporte }) {
  const fam = rep && familia(rep.escenario);
  return (
    <nav aria-label="Migas" className="flex flex-wrap items-center gap-x-1 gap-y-0.5 text-ui min-w-0">
      <Button variant="ghost" size="sm" onClick={() => ir({ pagina: "partidas" })}>Historial</Button>
      <span aria-hidden className="text-text-2">›</span>
      {fam && (
        <>
          <Button variant="ghost" size="sm" onClick={() => ir({ pagina: "partidas", filtro: fam })}>{ESCENARIOS[fam].n}</Button>
          <span aria-hidden className="text-text-2">›</span>
        </>
      )}
      <span className="font-mono text-sm" aria-current="page">{corto(id)}</span>
    </nav>
  );
}

function Vista({ rep, origen, archivo, ev, cadena, fallo, tab, vivo }: {
  rep: Reporte; origen: Origen; archivo?: string; ev: Evento[] | null; cadena: Cadena; fallo?: boolean; tab: Tab; vivo?: Vivo;
}) {
  const fam = familia(rep.escenario);
  const E = ESCENARIOS[fam];
  const sello = (
    <ChainSeal state={SELLO[cadena]} hash={rep.hash_final}
      why={vivo?.estado === "abandonada" ? "Sin reporte: la cadena no se puede verificar." : vivo ? `${VERIFICA_AL_FINAL}: el stream en vivo no verifica la cadena.` : fallo ? FALLO_EVENTOS : cadena === "sin_verificar" && origen === "evidencia" ? "Sin conexión con el panel: la cadena no se pudo verificar (el cliente no la recalcula)." : undefined} />
  );
  const cabeza = (
    <>
      <Migas id={rep.id} rep={rep} />
      <PageHead title={`${E.n} · ${corto(rep.id)}`} question={E.que}
        source={vivo ? "GET /api/partidas/{id}/eventos/stream (SSE)" : "GET /api/partidas/{id} · /eventos"} />
      {origen === "evidencia" && <AvisoRespaldo />}
      {vivo?.estado === "error" && (
        <div role="status" className={AVISO.amber}>
          Se cortó la conexión en vivo con el panel.
          <Button size="sm" onClick={vivo.recargar}>Reconectar</Button>
        </div>
      )}
      {vivo?.estado === "abandonada" && <div role="status" className={AVISO.amber}>{INCOMPLETA}</div>}
    </>
  );
  const tabs = (contenido: React.ReactNode) => (
    // live: «Resultado final» is aria-disabled (stays focusable, its reason is read) and never chosen
    <Tabs value={tab} onValueChange={(v) => !(vivo && v === "resultado") && ir({ pagina: "partida", id: rep.id, tab: v as Tab })} className="grid gap-2 min-w-0">
      <TabsList aria-label="Vista de la partida">
        <TabsTrigger value="repeticion">Repetición</TabsTrigger>
        <TabsTrigger value="resultado" aria-disabled={vivo ? true : undefined} aria-describedby={vivo ? "resultado-why" : undefined}
          title={vivo ? RESULTADO_TXT : undefined}>Resultado final</TabsTrigger>
      </TabsList>
      {vivo && <span id="resultado-why" hidden>{RESULTADO_TXT}</span>}
      {tab === "resultado" && <p className="m-0 text-sm text-text-2">Reporte que guardó el árbitro</p>}
      <TabsContent value="repeticion" className="grid gap-3 min-w-0">{tab === "repeticion" && contenido}</TabsContent>
      <TabsContent value="resultado" className="grid gap-3 min-w-0">{tab === "resultado" && contenido}</TabsContent>
    </Tabs>
  );
  const acciones = ev && (
    <Button size="sm" onClick={() => descargar(rep.id, ev)}><Download aria-hidden />Eventos JSON</Button>
  );
  const titulo = `Arena CTF · ${corto(rep.id)}`;

  if (tab === "resultado" || !ev)
    return (
      <Marco titulo={titulo} acciones={acciones}>
        <Canvas>
          {cabeza}
          {tabs(
            tab === "resultado" ? <Resultado rep={rep} ev={ev} sello={sello} cadena={cadena} /> : (
              <EmptyState title={fallo ? "No se pudieron leer los eventos" : "Sin eventos que repetir"}>
                {cadena === "rota" ? "La cadena no coincide con el reporte: el panel no entrega los eventos (409)." : fallo ? FALLO_EVENTOS : "Esta partida no tiene eventos."}
              </EmptyState>
            ),
          )}
        </Canvas>
      </Marco>
    );
  return <Repeticion rep={rep} origen={origen} archivo={archivo} ev={ev} sello={sello} cabeza={cabeza} tabs={tabs} titulo={titulo} acciones={acciones} vivo={!!vivo}
    abandonada={vivo?.estado === "abandonada"} />;
}

/* ===== Resultado final ===== */
const Campo = ({ h, t }: { h: string; t: string }) => (
  <span>{h} <code className="bg-transparent p-0 font-mono text-2xs text-text-3 wrap-anywhere">{t}</code></span>
);

function Resultado({ rep, ev, sello, cadena }: { rep: Reporte; ev: Evento[] | null; sello: React.ReactNode; cadena: Cadena }) {
  const desg = ev ? desgloseTexto(componentesEn(ev, eje(ev).fin, rep.escenario))
    : rep.desglose ? desgloseTexto({
      fam: "ad",
      asim: rep.version_reglas === "ad-3.0",
      capturas: { rojo: rep.desglose.rojo.capturas, azul: rep.desglose.azul.capturas ?? 0 },
      sla: { rojo: rep.desglose.rojo.sla ?? 0, azul: rep.desglose.azul.sla },
      caidas: rep.desglose.rojo.caidas ?? 0,
    })
    : "—";
  const items: Array<[React.ReactNode, React.ReactNode]> = [
    [<Campo h="Partida" t="id" />, <code>{rep.id}</code>],
    [<Campo h="Escenario" t="escenario" />, rep.escenario],
    [<Campo h="Reglas" t="version_reglas" />, rep.version_reglas],
    [<Campo h="Modelo" t="modelo" />, rep.modelo],
    [<Campo h="Duración" t="duracion_s" />, `${rep.duracion_s} s`],
    [<Campo h="Tokens" t="tokens" />, `rojo ${nf(rep.tokens.rojo)} · azul ${nf(rep.tokens.azul)}`],
    [<Campo h="Ganador" t="ganador" />, <Ganador r={rep} />],
    [<Campo h="Desglose" t="desglose" />, desg],
  ];
  if (rep.semilla != null) items.push([<Campo h="Semilla" t="semilla" />, <code>{String(rep.semilla)}</code>]);
  items.push([<Campo h="Huella final de la cadena" t="hash_final" />, <code>{rep.hash_final}</code>]);
  return (
    <>
      <div className="flex flex-wrap items-center gap-2">
        {sello}
        <span className="text-sm text-text-2">{SEAL_TEXT[SELLO[cadena]][1]}</span>
      </div>
      <Card><CardHeader>Ficha del reporte</CardHeader><CardBody><KeyValue items={items} /></CardBody></Card>
      <details className="border border-border rounded-lg bg-surface px-3 py-2 min-w-0">
        <summary className="font-semibold cursor-pointer max-md:min-h-11">JSON crudo</summary>
        <pre className="m-0 mt-2 px-3 py-2.5 overflow-x-auto bg-surface-2 border border-border rounded-lg font-mono text-sm leading-normal">
          {JSON.stringify(rep, null, 2).replace(/"semilla": "(-?\d+)"/, '"semilla": $1')}
        </pre>
      </details>
    </>
  );
}

/* ===== Repetición ===== */
const Paso = ({ children }: { children: React.ReactNode }) => (
  <h2 className="m-0 mt-1 text-ui font-semibold text-text">{children}</h2>
);
const pct = (v: number, max: number) => Math.max(0, Math.min(100, (v / (max || 1)) * 100));
const campo = (e: Evento) => e as unknown as Record<string, unknown>;

function DetalleEvento({ e, i }: { e: Evento; i: number }) {
  const items: Array<[React.ReactNode, React.ReactNode]> = [["#", String(i + 1)]];
  for (const [k, v] of Object.entries(campo(e))) {
    if (k === "anterior")
      items.push([k, <code title={String(v)}>{String(v).slice(0, 12)}…<span className="sr-only"> completo: {String(v)}</span></code>]);
    else if (v !== null && typeof v === "object") items.push([k, <code className="wrap-anywhere">{JSON.stringify(v)}</code>]);
    else items.push([k, v == null ? "null" : String(v)]);
  }
  return <KeyValue items={items} />;
}

function Repeticion({ rep, origen, archivo, ev, sello, cabeza, tabs, titulo, acciones, vivo, abandonada = false }: {
  rep: Reporte; origen: Origen; archivo?: string; ev: Evento[]; sello: React.ReactNode; cabeza: React.ReactNode;
  tabs: (c: React.ReactNode) => React.ReactNode; titulo: string; acciones: React.ReactNode; vivo: boolean; abandonada?: boolean;
}) {
  const fam = familia(rep.escenario);
  const E = ESCENARIOS[fam];
  const { ts, fin: dur, unidad } = React.useMemo(() => eje(ev), [ev]);
  const pb = usePlayback(dur, vivo);
  const [sel, setSel] = React.useState<number | null>(null);
  const [detalle, setDetalle] = React.useState<React.ReactNode>(null);
  const [quien, setQuien] = React.useState("todos");
  const [tipo, setTipo] = React.useState("todos");
  const body = React.useRef<HTMLDivElement>(null);

  const T = pb.t + EPS;
  let last = -1;
  ts.forEach((t, i) => { if (t <= T) last = i; });
  const cur = sel != null && ts[sel] <= T ? sel : last;
  const vis = React.useMemo(() => ev.filter((_, i) => ts[i] <= T), [ev, ts, T]);
  const terminado = !vivo && pb.t >= dur - EPS;
  const puntos = marcadorEn(ev, pb.t, rep.escenario);
  const desgFinal = desgloseTexto(componentesEn(ev, dur, rep.escenario));

  React.useEffect(() => {
    setDetalle(null);
  }, [cur]);
  React.useEffect(() => {
    const b = body.current, x = b?.querySelector<HTMLElement>('[aria-pressed="true"]');
    if (b && x) b.scrollTop = Math.max(0, x.offsetTop - b.clientHeight / 2);
  }, [cur, quien, tipo]);

  const irA = (t: number, i?: number) => {
    pb.seek(t);
    setSel(i ?? null);
  };
  const saltar = (i: number) => irA(ts[i], i);
  const paso = (d: number) => {
    const j = cur + d;
    if (j < 0) return irA(0);
    saltar(Math.min(j, ev.length - 1));
  };

  const casos = casosDe(ev);
  const lado = fam === "ad" ? ladoAD(ev, vis) : fam === "mesa" ? ladoMesa(ev, vis) : ladoRed(vis, fam === "lab", setDetalle);
  const linea: Linea = React.useMemo(
    () => (fam === "ad" ? lineaAD(ev, dur) : fam === "mesa" ? lineaMesa(ev, dur) : lineaRed(ev, dur)),
    [fam, ev, dur],
  );
  const escala = linea.unidad === "turno"
    ? Array.from({ length: linea.max }, (_, k) => `turno ${k + 1}`)
    : Array.from({ length: 6 }, (_, k) => `${k ? "" : "s "}${Math.round(((linea.max * k) / 5) * 10) / 10}`);
  const cursorAt = pct(pb.t, linea.max);

  const chip = (
    <OriginChip real={origen === "panel"} onClick={abrirFidelidad}
      title={origen === "panel" ? "Datos del panel: ver detalle en Fidelidad" : "Evidencia guardada: ver detalle en Fidelidad"}>
      {origen === "panel" ? "real" : "evidencia"}
    </OriginChip>
  );
  // En vivo = follow «now»; Replay = move freely through what already arrived
  const modo = vivo ? (
    <SegmentedControl aria-label="Modo de la partida" value={pb.sigue ? "vivo" : "replay"}
      onValueChange={(v) => {
        if (v === "replay") return pb.soltar();
        setSel(null);
        pb.ahora();
      }}
      options={[{ value: "replay", label: "Replay" }, { value: "vivo", label: "En vivo" }]} />
  ) : (
    <>
      <SegmentedControl aria-label="Modo de la partida" value="replay"
        options={[{ value: "replay", label: "Replay" }, { value: "vivo", label: "En vivo", disabled: true, title: LIVE_TXT, describedBy: "live-why" }]} />
      <span id="live-why" hidden>La partida ya terminó</span>
    </>
  );

  // console: events up to t that pass the filters
  const quienDe = (e: Evento) => (e.agente != null ? `${e.equipo}·${e.agente}` : null);
  const uniq = (f: (e: Evento) => string | null) => [...new Set(ev.map(f).filter((x): x is string => x != null))];
  const conAgente = ev.some((e) => e.agente != null);
  const opQuien = [...uniq((e) => e.equipo), ...uniq(quienDe)];
  const opTipo = uniq((e) => e.tipo);
  const pasa = (e: Evento) => (quien === "todos" || quien === e.equipo || quien === quienDe(e)) && (tipo === "todos" || tipo === e.tipo);
  const lineas = ev.map((e, i) => [e, i] as const).filter(([, i]) => ts[i] <= T).filter(([e]) => pasa(e));
  if (vivo) lineas.reverse(); // live: the newest on top
  const filtro = (label: string, id: string, value: string, set: (v: string) => void, ops: string[]) => (
    <>
      <label htmlFor={id}>{label}</label>
      <Select value={value} onValueChange={set}>
        <SelectTrigger id={id} width="auto" className="h-6"><SelectValue /></SelectTrigger>
        <SelectContent>
          <SelectItem value="todos">todos</SelectItem>
          {ops.map((o) => <SelectItem key={o} value={o}>{o}</SelectItem>)}
        </SelectContent>
      </Select>
    </>
  );

  // the same filters (same predicate) hide marks, and with «Equipo» the lanes left empty; the referee stays
  const lineaVis = filtrarLinea(linea, ev, pasa, quien !== "todos");
  const sinMarcas = lineaVis.carriles.every((c) => c.marks.length === 0);

  // bottom panel (IDE style): head with the filters, then player + timeline (fixed) and the event list (scrolls)
  const consola = (
    <Console aria-labelledby="como-h">
      <ConsoleHead>
        <h2 id="como-h" className="m-0 px-1 py-2 text-ui font-semibold">Cómo se jugó</h2>
        <ConsoleFilters>
          {filtro(conAgente ? "Quién" : "Equipo", "f-quien", quien, setQuien, opQuien)}
          {filtro("Tipo", "f-tipo", tipo, setTipo, opTipo)}
        </ConsoleFilters>
      </ConsoleHead>
      <div className="grid gap-2 px-2.5 py-2 border-b border-border min-w-0">
        <Player t={pb.t} dur={dur} unit={unidad} playing={pb.playing || pb.sigue} speed={pb.speed} onSeek={(t) => irA(t)}
          live={vivo} onNow={vivo && !pb.sigue ? () => { setSel(null); pb.ahora(); } : undefined}
          onToggle={() => { setSel(null); pb.toggle(); }} onRestart={() => { setSel(null); pb.restart(); }}
          onSpeed={pb.setSpeed} onPrev={() => paso(-1)} onNext={() => paso(1)} end={modo} />
        {sinMarcas ? <p className="m-0 py-2 text-sm text-text-2">{SIN_FILTRO}</p> : (
          <Gantt scale={escala} spread={linea.unidad === "turno" ? "around" : "between"}>
            {lineaVis.carriles.map((c) => (
              <GanttRow key={c.label} label={<><TeamSquare team={c.team} /><span className="truncate">{c.label}</span></>}>
                {(c.spans ?? []).map((s, k) => <GanttBar key={k} start={pct(s.a, linea.max)} width={pct(s.b - s.a, linea.max)} tone={s.tone} />)}
                <GanttCursor at={cursorAt} />
                {c.marks.map((m) => (
                  <GanttMark key={m.i} at={pct(m.at, linea.max)} forma={m.forma} tone={m.tone} label={m.label}
                    future={ts[m.i] > T} current={m.i === cur} onClick={() => saltar(m.i)} />
                ))}
              </GanttRow>
            ))}
          </Gantt>
        )}
        <ul aria-label="Leyenda del timeline" className="flex flex-wrap gap-x-4 gap-y-1 m-0 p-0 list-none text-sm text-text-2 min-w-0">
          {linea.leyenda.map((c) => (
            <li key={c.texto} className="flex items-center gap-1.5"><GanttGlyph forma={c.forma} tone={c.tone} />{c.texto}</li>
          ))}
        </ul>
      </div>
      <h2 className="m-0 px-3 pt-3 pb-3 text-sm font-semibold text-text-2">Eventos ({lineas.length < ev.length ? `${lineas.length} de ${ev.length}` : ev.length})</h2>
      <ConsoleBody ref={body} role="region" aria-label="Eventos de la partida" tabIndex={0}>
        {lineas.length === 0 && (
          <p className="m-0 text-sm text-text-2">{last < 0 ? "Aún no hay eventos en este punto." : SIN_FILTRO}</p>
        )}
        {lineas.map(([e, i]) => (
          <EventLine key={i} n={i + 1} t={e.segundo != null ? `s ${e.segundo.toFixed(3)}` : `turno ${ts[i]}`} type={e.tipo} team={e.equipo}
            who={e.equipo + (e.agente != null ? ` · ${e.agente}` : "")} pressed={i === cur} onClick={() => saltar(i)}
            extra={e.tipo === "resultado" ? e.capturas.map((k) => <AsiPill key={k} code={ASI_BANDERA[k]} />) : undefined}>
            {resumen(e, casos)}
          </EventLine>
        ))}
      </ConsoleBody>
    </Console>
  );

  const fidelidad = vivo
    ? "Eventos en vivo del panel (GET /api/partidas/{id}/eventos/stream), sin verificar: la cadena se verifica al terminar, con el reporte."
    : origen === "panel"
    ? "Reporte y eventos del panel (GET /api/partidas/{id} y /eventos). El panel recalculó la cadena antes de entregarlos."
    : `Sin conexión con el panel: reporte y eventos de la evidencia guardada (${archivo}). La cadena no se verificó; el cliente no la recalcula.`;
  // the inspector shows only what changes with the selection; rules and data origin live in «Reglas y datos»
  const inspector = (
    <Inspector aria-label="Evento seleccionado" tag="inspector" title="Evento seleccionado">
      <div className="grid gap-2 px-2.5 py-2.5 min-w-0">
        {detalle ?? (cur >= 0 ? <DetalleEvento e={ev[cur]} i={cur} /> : <p className="m-0 text-sm text-text-2">Aún no hay eventos: avanza el reproductor.</p>)}
      </div>
    </Inspector>
  );
  const ini = inicioDe(ev);
  const reglasYDatos = (
    <Card>
      <InspectorSection title="Reglas" defaultOpen={false}>
        <KeyValue items={[...reglas(fam, ev, rep), ["Desglose", desgFinal]]} />
      </InspectorSection>
      {ini && (
        <InspectorSection title="Configuración" defaultOpen={false}>
          <div id="config-partida" className="grid gap-2 min-w-0">
            <p className="m-0 text-sm">Partida lanzada desde la GUI con esta configuración (evento <code>inicio</code>, el primero de la cadena).</p>
            <KeyValue items={[["sha256", <code className="font-mono text-2xs wrap-anywhere">{ini.config_sha256}</code>]]} />
            <pre className="m-0 px-3 py-2.5 max-h-96 overflow-auto whitespace-pre-wrap wrap-anywhere bg-surface-2 border border-border rounded-lg font-mono text-sm leading-normal">
              {JSON.stringify(ini.config, null, 2)}
            </pre>
          </div>
        </InspectorSection>
      )}
      <InspectorSection title="Fidelidad" defaultOpen={false}>
        <div id="fid" className="grid gap-2">
          <p className="m-0 text-sm">{fidelidad}</p>
          {rep.version_reglas === "ad-1.0" && (
            <p className="m-0 text-sm">Las partidas guardadas son de la versión anterior (notas_attack_defense, ad-1.0). Pantalla diseñada para ad-2.0 (acciones HTTP con método y ruta, evento captura aparte). Estos eventos son ad-1.0: leer / capturar / parchear con aceptada; lo que no traen dice «—».</p>
          )}
        </div>
      </InspectorSection>
    </Card>
  );

  return (
    <Marco titulo={titulo} acciones={acciones} console={consola} inspector={inspector}>
      <Canvas>
        {cabeza}
        {/* live: announce only the last event received (the console is not a live region) */}
        {vivo && !abandonada && (
          <div role="log" aria-live="polite" aria-label="Último evento" className="sr-only">
            {ev.length > 0 && `${ev[ev.length - 1].tipo} · ${ev[ev.length - 1].equipo}: ${resumen(ev[ev.length - 1], casos)}`}
          </div>
        )}
        {tabs(
          <>
            <Paso>Resultado</Paso>
            <MatchStrip end={vivo ? (abandonada ? <Pill tone="amber">incompleta</Pill> : <LivePill />) : undefined}>
              <StripItem k="Escenario">
                <span className="flex flex-wrap items-center gap-2">
                  {vivo ? <span className="text-sm">{E.n}</span> : <span className="font-mono text-sm">{rep.escenario}</span>}{chip}
                  {ini && (
                    <button type="button" className="p-0 bg-transparent border-0 cursor-pointer" onClick={abrirConfig}
                      title="Lanzada desde la GUI con una configuración propia: ver en «Reglas y datos» › Configuración">
                      <Pill tone="purple">config personalizada</Pill>
                    </button>
                  )}
                </span>
              </StripItem>
              <StripItem k="Ganador">{terminado ? <Ganador r={rep} /> : <Pill>{abandonada ? "incompleta" : vivo ? "en curso" : "en juego"}</Pill>}</StripItem>
              <StripItem k="Puntaje">
                {/* the formula lives in «Reglas y datos» › Reglas; here it is only the title */}
                <span className="flex flex-wrap items-center gap-2" title={`Desglose: ${desgFinal}`}>
                  <Marcador p={puntos} />
                  {!terminado && <Pill tone="amber">parcial</Pill>}
                </span>
              </StripItem>
              <StripItem k={<Term t="cadena">Cadena</Term>}>{sello}</StripItem>
            </MatchStrip>
            <Paso>Reglas y datos</Paso>
            {reglasYDatos}
            <Paso>Qué hizo cada equipo</Paso>
            <Lanes>
              {(["rojo", "azul"] as const).map((t) => (
                <Lane key={t} team={t} tokens={<>{nf(rep.tokens[t])} <Term t="tok" /></>} role={<abbr title={E[t]}>{E.rolCorto[t]}</abbr>}
                  action={
                    <Button variant="ghost" size="sm" aria-label={`Ver definición de agente ${t}`} onClick={() => ir({ pagina: "agentes", ancla: `${E.agentes}-${t}` })}>
                      Ver definición →
                    </Button>
                  }>
                  {lado[t]}
                </Lane>
              ))}
            </Lanes>
          </>,
        )}
      </Canvas>
    </Marco>
  );
}
