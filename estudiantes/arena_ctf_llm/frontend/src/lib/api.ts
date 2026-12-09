// Read-only client of the panel (panel.py). When the network fails (panel down, CORS), the match
// endpoints fall back to the two attack-defense matches saved in evidencia/, copied to src/data/
// because the Docker build only sees frontend/. HTTP errors are not hidden: only a failed fetch
// falls back.
import type { Evento, Reporte } from "./eventos";
import ev075 from "@/data/ad-075313d5-eventos.json";
import rep075 from "@/data/ad-075313d5.json";
import ev8d1 from "@/data/ad-8d19ec9c-eventos.json";
import rep8d1 from "@/data/ad-8d19ec9c.json";

/** Public URL of the panel (not a key). Set it at build time with VITE_API_URL. */
export const API_URL: string = import.meta.env.VITE_API_URL || "http://localhost:8000"; // empty (compose passes "") → default

export type Origen = "panel" | "evidencia";
export type Cadena = "integra" | "rota" | "sin_verificar";
export type Estado = { servicios: Record<string, boolean>; modelo: string; alias: string[]; version_reglas: string };
export type Metricas = Record<"tokens_por_segundo" | "cache_kv", number | null>;
/** One agent of /api/escenarios (panel.py `agentes()`): limits and prompts come from the engine. */
export type AgenteApi = {
  equipo: "rojo" | "azul";
  rol: string;
  tipo: "llm" | "mensajes_fijos" | "trazas_fijas";
  modelo: string | null;
  /** attack-defense: what /api/estado reports in AD mode */
  modelo_reportado?: string;
  parametros: Record<string, unknown>;
  limites: Record<string, unknown>;
  acciones?: string[];
  herramientas?: string[];
  /** what the model can call or choose: real JSON Schema and the code that runs it ([] without LLM) */
  funciones?: FuncionApi[];
  prompt: string | null;
  fuente: string;
};
export type FuncionApi = { nombre: string; descripcion: string; parametros?: unknown; definicion?: string; fuente?: string };
export type Escenario = { nombre: string; agentes: AgenteApi[] } & Record<string, unknown>;
/** A row of /api/partidas: a finished report, or a match still writing its events. */
export type EnCurso = { id: string; estado: "en_curso" };
export type FilaPartida = (Reporte & { estado?: undefined }) | EnCurso;

export const EVIDENCIA: Array<{ reporte: Reporte; eventos: Evento[]; archivo: string }> = [
  { reporte: rep075 as Reporte, eventos: ev075 as Evento[], archivo: "evidencia/2026-12-03-ad-075313d5c33542a08be79acb7319c7a1.json" },
  { reporte: rep8d1 as Reporte, eventos: ev8d1 as Evento[], archivo: "evidencia/2026-12-03-ad-8d19ec9c1836456ebe3e58d11f70fedd.json" },
];
export const AVISO_RESPALDO = "Sin conexión con el panel: mostrando evidencia guardada";

export class ErrorHttp extends Error {
  constructor(public status: number, public ruta: string) {
    super(`El panel respondió ${status} en ${ruta}`);
  }
}

// The help-desk seed is a 128-bit integer: JSON.parse would round it, so it is read as a string.
const semillaComoTexto = (t: string) => t.replace(/("semilla"\s*:\s*)(-?\d+)/g, '$1"$2"');

async function pedir<T>(ruta: string): Promise<T> {
  const r = await fetch(API_URL + ruta); // a network or CORS failure rejects here (TypeError)
  if (!r.ok) throw new ErrorHttp(r.status, ruta);
  return JSON.parse(semillaComoTexto(await r.text())) as T;
}
// fetch rejects with TypeError on network or CORS failure (a 500 without CORS headers looks like this too)
const sinRed = (e: unknown) => e instanceof TypeError;
const deEvidencia = (id: string) => EVIDENCIA.find((x) => x.reporte.id === id);

export const estado = () => pedir<Estado>("/api/estado");
export const metricas = () => pedir<Metricas>("/api/metricas");
export const escenarios = () => pedir<Escenario[]>("/api/escenarios");

export async function partidas(): Promise<{ datos: FilaPartida[]; origen: Origen }> {
  try {
    return { datos: await pedir<FilaPartida[]>("/api/partidas"), origen: "panel" };
  } catch (e) {
    if (sinRed(e)) return { datos: EVIDENCIA.map((x) => x.reporte), origen: "evidencia" };
    throw e;
  }
}

export async function partida(id: string): Promise<{ datos: Reporte; origen: Origen; archivo?: string }> {
  try {
    return { datos: await pedir<Reporte>(`/api/partidas/${id}`), origen: "panel" };
  } catch (e) {
    const x = sinRed(e) && deEvidencia(id);
    if (x) return { datos: x.reporte, origen: "evidencia", archivo: x.archivo };
    throw e;
  }
}

export type Eventos = { eventos: Evento[] | null; cadena: Cadena; origen: Origen; fallo?: boolean };

/** 200 → events with an intact chain (the panel checked it); 409 → broken chain (it does not match
 *  the report, a line was altered or the match has no `fin`), no events; no network → evidence
 *  events, unverified (the client does not recompute the chain).
 *  With `respaldo` false (the report came from the panel) any other failure (network, a 5xx) is
 *  `fallo`, never evidence: mixing origins would show evidence events under a panel report. */
export async function eventos(id: string, respaldo = true): Promise<Eventos> {
  try {
    return { eventos: await pedir<Evento[]>(`/api/partidas/${id}/eventos`), cadena: "integra", origen: "panel" };
  } catch (e) {
    if (e instanceof ErrorHttp && e.status === 409) return { eventos: null, cadena: "rota", origen: "panel" };
    if (!respaldo) return { eventos: null, cadena: "sin_verificar", origen: "panel", fallo: true };
    const x = sinRed(e) && deEvidencia(id);
    if (x) return { eventos: x.eventos, cadena: "sin_verificar", origen: "evidencia" };
    throw e;
  }
}

/** The report, then its events; evidence events only when the report also came from evidence. */
export async function partidaConEventos(id: string) {
  const p = await partida(id);
  return [p, await eventos(id, p.origen === "evidencia")] as const;
}

/** How a live stream ended: `fin` (the report exists), `abandonada` (the engine stopped writing
 *  without a report) or `error` (the stream failed or the server cut it). */
export type FinStream = "fin" | "abandonada" | "error";

/** Follows a match in progress over SSE (GET /api/partidas/{id}/eventos/stream): one event per
 *  message, then `onFin` once. The stream is always closed first (no automatic reconnection,
 *  which would replay from the start). Returns the function that closes it. */
export function seguirPartida(id: string, onEvento: (e: Evento) => void, onFin: (como: FinStream) => void): () => void {
  const es = new EventSource(`${API_URL}/api/partidas/${id}/eventos/stream`);
  const terminar = (como: FinStream) => () => {
    es.close();
    onFin(como);
  };
  es.onmessage = (m: MessageEvent<string>) => onEvento(JSON.parse(m.data) as Evento);
  es.addEventListener("fin", terminar("fin"));
  es.addEventListener("abandonada", terminar("abandonada"));
  es.onerror = terminar("error");
  return () => es.close();
}
