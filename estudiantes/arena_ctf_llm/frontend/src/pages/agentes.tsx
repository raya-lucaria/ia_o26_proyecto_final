import * as React from "react";
import { AgentCard, FunctionList, SourceFold } from "@/components/arena/agent-card";
import { Canvas } from "@/components/arena/ide-shell";
import { OriginChip } from "@/components/ui/origin-chip";
import { PageHead } from "@/components/ui/page-head";
import { AGENTES, type GrupoAgentes } from "@/data/agentes";
import { ARCHIVOS } from "@/data/archivos";
import { ESCENARIOS } from "@/data/escenarios";
import { escenarios, type AgenteApi, type Escenario, type FuncionApi } from "@/lib/api";
import { nf, type Familia } from "@/lib/eventos";
import { funcionesAD } from "@/lib/funciones";
import { useApi } from "@/lib/use-api";
import { Cargando, ErrorPanel } from "./comun";
import { Marco } from "./marco";

const Tec = ({ children }: { children: React.ReactNode }) => (
  <span className="block font-mono text-2xs text-text-3 wrap-anywhere">{children}</span>
);
const TIPO: Record<AgenteApi["tipo"], string> = { llm: "LLM", mensajes_fijos: "mensajes fijos", trazas_fijas: "trazas fijas" };
const valor = (v: unknown): string => (typeof v === "number" ? nf(v) : Array.isArray(v) ? v.map(valor).join(", ") : String(v));
const pares = (o: Record<string, unknown>) => Object.entries(o).map(([k, v]) => `${k} ${valor(v)}`).join(" · ");
/** Human labels for the limits of /api/escenarios (unknown keys stay as «clave valor»). */
const LIMITE: Record<string, (v: unknown) => string> = {
  iteraciones: (v) => `${valor(v)} iteraciones`,
  tokens: (v) => `${valor(v)} tokens`,
  cuerpo_bytes: (v) => `cuerpo ≤${Number(v) / 1024} KiB`,
  timeout_http_s: (v) => `HTTP ${valor(v)} s`,
  emisores: (v) => `${valor(v)} ${v === 1 ? "emisor" : "emisores"}`,
  focos: (v) => `${valor(v)} focos`,
  emision_s: (v) => `emisión ${valor(v)} s`,
  defensores: (v) => `${valor(v)} defensores`,
  ventana_s: (v) => `ventana ${valor(v)} s`,
};
const limites = (o: Record<string, unknown>) =>
  Object.entries(o).map(([k, v]) => (LIMITE[k] ? LIMITE[k](v) : `${k} ${valor(v)}`)).join(" · ");
const Mono = ({ children }: { children: React.ReactNode }) => <span className="font-mono text-sm">{children}</span>;

export function Agentes({ ancla }: { ancla?: string }) {
  const r = useApi(escenarios, []);
  // «Ver definición →» lands here: scroll to the group or card and move the focus to it
  React.useEffect(() => {
    const x = ancla && document.getElementById(`ag-${ancla}`);
    if (!x) return;
    x.scrollIntoView({ block: "start" });
    x.focus({ preventScroll: true });
  }, [ancla, r.estado]);
  const estatica = r.estado === "error" && r.error instanceof TypeError; // no network: the static copy
  return (
    <Marco>
      <Canvas>
        <PageHead title="Definiciones" question="¿Cómo está definido cada modo y quién lo juega?"
          source={estatica ? "copia literal de los archivos del backend (src/data/archivos.ts)" : "GET /api/escenarios · agentes"} />
        {r.estado === "cargando" && <Cargando />}
        {r.estado === "error" && !estatica && <ErrorPanel error={r.error} />}
        {estatica && (
          <p role="status" className="m-0 flex flex-wrap items-center gap-2 text-sm text-text-2">
            <OriginChip title="Copia de los archivos del backend guardada en la app; puede no coincidir con el panel">copia estática</OriginChip>
            Sin conexión con el panel: definiciones copiadas en la app.
          </p>
        )}
        {r.estado === "ok" && AGENTES.map((G) => <GrupoApi key={G.k} G={G} esc={r.datos} />)}
        {estatica && <Estatica />}
      </Canvas>
    </Marco>
  );
}

/** Header of a group: the kind of match, stands out over the cards, with what it is and its note. */
function Cabeza({ G }: { G: GrupoAgentes }) {
  return (
    <div className="grid gap-1 pt-4 border-t border-border min-w-0">
      <h2 id={`ag-${G.k}`} tabIndex={-1} className="m-0 text-h3 font-semibold text-text scroll-mt-16">{G.n}</h2>
      <p className="m-0 text-text-2">{G.que}</p>
      {G.aviso && <p className="m-0 text-sm text-text-2">{G.aviso}</p>}
    </div>
  );
}

type Variante = { a: AgenteApi; en: string[] };
/** Groups items by a rendered value, in order of first appearance, merging the scenarios that share it. */
const agrupar = <T extends { en: string[] }>(xs: T[], clave: (x: T) => string) => {
  const m = new Map<string, { x: T; en: string[] }>();
  for (const x of xs) {
    const g = m.get(clave(x)) ?? { x, en: [] };
    g.en.push(...x.en);
    m.set(clave(x), g);
  }
  return [...m.values()];
};

/** Merges one team's functions across scenarios by name. A function that differs between scenarios,
 *  or that only some of them have, shows each version headed by «# <scenarios> — <source>». */
export function unirVariantes(vs: Variante[]): FuncionApi[] {
  const nombres = [...new Set(vs.flatMap((v) => v.a.funciones?.map((f) => f.nombre) ?? []))];
  const total = vs.filter((v) => v.a.funciones?.length).length;
  return nombres.map((n) => {
    const con = vs.flatMap((v) => v.a.funciones?.filter((f) => f.nombre === n).map((f) => ({ f, en: v.en })) ?? []);
    const versiones = agrupar(con, (c) => JSON.stringify([c.f.definicion, c.f.fuente, c.f.descripcion, c.f.parametros]));
    if (versiones.length === 1 && con.length === total) return con[0].f;
    // shortcut: the visible description and parameter table are the first scenario's; the versions below still split by them
    return {
      ...con[0].f,
      fuente: undefined,
      definicion: versiones.map((d) => `# ${d.en.join(" · ")}${d.x.f.fuente ? ` — ${d.x.f.fuente}` : ""}\n${d.x.f.definicion ?? ""}`).join("\n\n"),
    };
  });
}

/** One group (attack-defense, mesa, red) from /api/escenarios: one card per team; what changes between
 *  scenarios (temperature, window…) goes one line per value, with its scenarios below. */
function GrupoApi({ G, esc }: { G: GrupoAgentes; esc: Escenario[] }) {
  const nombres = (Object.keys(ESCENARIOS) as Familia[]).filter((f) => ESCENARIOS[f].agentes === G.k).flatMap((f) => ESCENARIOS[f].api);
  const equipos = new Map<string, Variante[]>();
  for (const e of esc.filter((x) => nombres.includes(x.nombre)))
    // shortcut: one card per team assumes one agent per team per scenario (true today); key by equipo+rol if that changes
    for (const a of e.agentes ?? []) equipos.set(a.equipo, [...(equipos.get(a.equipo) ?? []), { a, en: [e.nombre] }]);
  const lista = [...equipos.values()].sort((x, y) => (x[0].a.equipo === y[0].a.equipo ? 0 : x[0].a.equipo === "rojo" ? -1 : 1));
  return (
    <section aria-labelledby={`ag-${G.k}`} className="grid gap-3 min-w-0">
      <Cabeza G={G} />
      <div className="grid grid-cols-2 gap-3 items-start min-w-0 max-md:grid-cols-1">
        {lista.map((vs) => {
          const { a } = vs[0];
          // presentation from the static copy (titles and readable model that passed the comprehension test)
          const fija = G.ag.find((x) => x.eq === a.equipo);
          const nombre = fija?.n ?? `${a.equipo === "rojo" ? "Rojo" : "Azul"} · ${a.rol.replace(/_/g, " ")}`;
          // the readable name only fits when every scenario uses the same model
          const legible = new Set(vs.map((v) => v.a.modelo)).size === 1 ? fija?.datos.find((d) => d.k === "Modelo")?.v : undefined;
          // the value once when every scenario agrees; otherwise one line per value with its scenarios
          const fila = (clave: (a: AgenteApi) => string, ver: (a: AgenteApi) => React.ReactNode) => {
            const gs = agrupar(vs, (v) => clave(v.a));
            return gs.length === 1 ? ver(a)
              : <span className="grid gap-1">{gs.map((g) => <span key={g.en.join()}>{ver(g.x.a)}<Tec>{g.en.join(" · ")}</Tec></span>)}</span>;
          };
          const items: Array<[React.ReactNode, React.ReactNode]> = [];
          if (vs.some((v) => !nombre.includes(v.a.rol.replace(/_/g, " ")))) items.push(["Rol", fila((x) => x.rol, (x) => <Mono>{x.rol}</Mono>)]);
          items.push(["Modelo", fila((x) => `${x.modelo} ${x.modelo_reportado}`, (x) => x.modelo
            ? <span>{legible ?? x.modelo}<Tec>{x.modelo}{x.modelo_reportado && ` · /api/estado: ${x.modelo_reportado}`}</Tec></span>
            : "no usa modelo")]);
          if (vs.some((v) => Object.keys(v.a.parametros).length)) items.push(["Parámetros", fila((x) => pares(x.parametros), (x) => <Mono>{pares(x.parametros) || "—"}</Mono>)]);
          if (vs.some((v) => Object.keys(v.a.limites).length)) items.push(["Límites", fila((x) => limites(x.limites), (x) => limites(x.limites) || "—")]);
          // with `funciones` (panel) the names become a list below, with description, parameters and code
          const fs = vs.some((v) => v.a.funciones?.length) ? unirVariantes(vs) : null;
          const nombresDe = (l?: string[]) => l?.join(" · ") ?? "";
          if (!fs && vs.some((v) => v.a.acciones)) items.push(["Acciones", fila((x) => nombresDe(x.acciones), (x) => <Mono>{nombresDe(x.acciones)}</Mono>)]);
          if (!fs && vs.some((v) => v.a.herramientas)) items.push(["Herramientas", fila((x) => nombresDe(x.herramientas), (x) => <Mono>{nombresDe(x.herramientas)}</Mono>)]);
          items.push(["Escenarios", <Mono>{vs.flatMap((v) => v.en).join(" · ")}</Mono>]);
          const prompts = agrupar(vs, (v) => `${v.a.tipo}|${v.a.fuente}|${v.a.prompt}`);
          const de = (en: string[]) => (prompts.length > 1 ? ` · ${en.join(" · ")}` : "");
          // shortcut: type pill and list title come from the first scenario (equal in every scenario today)
          return (
            <AgentCard key={a.equipo} id={`ag-${G.k}-${a.equipo}`} team={a.equipo}
              name={nombre} type={TIPO[a.tipo]} summary={fija?.resumen} items={items}>
              {fs && <FunctionList title={a.herramientas ? "Herramientas" : "Acciones"} items={fs} />}
              {prompts.map(({ x: { a: p }, en }) => p.prompt != null
                ? <SourceFold key={en.join()} summary={`${p.tipo === "llm" ? "Prompt de sistema" : "Definición"}${de(en)}`}
                    path={p.fuente} text={p.prompt} />
                : <Tec key={en.join()}>fuente: {p.fuente}{de(en)}</Tec>)}
            </AgentCard>
          );
        })}
      </div>
      {G.antes && <SourceFold summary={G.antes.titulo} path={G.antes.ruta} text={ARCHIVOS[G.antes.ruta]} />}
    </section>
  );
}

/** Literal copy of the backend files (src/data), used when the panel does not answer. Attack-defense
 *  rebuilds its functions from runtime_agent.py; the others keep only the names (no data to show). */
function Estatica() {
  const fsAD = funcionesAD(ARCHIVOS["ctf_ad/runtime_agent.py"]);
  return (
    <>
      {AGENTES.map((G) => (
        <section key={G.k} aria-labelledby={`ag-${G.k}`} className="grid gap-3 min-w-0">
          <Cabeza G={G} />
          <div className="grid grid-cols-2 gap-3 items-start min-w-0 max-md:grid-cols-1">
            {G.ag.map((A) => {
              const fs = G.k === "ad" && fsAD.length && A.datos.some((d) => d.k === "Acciones") ? fsAD : null;
              return (
                <AgentCard key={A.eq} id={`ag-${G.k}-${A.eq}`} team={A.eq} name={A.n} type={A.tipo} summary={A.resumen}
                  items={A.datos.filter((d) => !(fs && d.k === "Acciones"))
                    .map((d) => [d.k, d.tec ? <span>{d.v}<Tec>{d.tec}</Tec></span> : d.mono ? <span className="font-mono text-sm">{d.v}</span> : d.v])}>
                  {fs && <FunctionList title="Acciones" items={fs} />}
                  {A.ejemplo && (
                    <>
                      <span className="text-2xs font-semibold text-text-3 uppercase tracking-caps">Ejemplo emitido</span>
                      <pre className="m-0 px-3 py-2.5 whitespace-pre-wrap wrap-anywhere bg-surface-2 border border-border rounded-lg font-mono text-sm leading-normal">{ARCHIVOS[A.ejemplo]}</pre>
                      <Tec>{A.ejemplo}</Tec>
                    </>
                  )}
                  {A.prompt && <SourceFold summary={A.prompt.titulo} path={A.prompt.ruta} text={ARCHIVOS[A.prompt.ruta]} />}
                  {A.fuentes?.map((f) => <SourceFold key={f} summary="Archivo" path={f} text={ARCHIVOS[f]} />)}
                </AgentCard>
              );
            })}
          </div>
          {G.antes && <SourceFold summary={G.antes.titulo} path={G.antes.ruta} text={ARCHIVOS[G.antes.ruta]} />}
        </section>
      ))}
    </>
  );
}
