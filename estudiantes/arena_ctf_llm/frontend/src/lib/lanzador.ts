// Client of the launcher (lanzador.py): the catalog of what can be configured per family, the
// form state built from a preset, the same limits checked on the client, and POST /api/partidas.
// The server is the authority: its 422 errors use the same field paths ("config.azul.prompt").
import type { Familia } from "./eventos";

/** URL of the launcher (not a key). Normally empty → "/lanzador", the frontend's own nginx (same
 *  origin), which proxies to the launcher on an internal network. */
export const LANZADOR_URL: string = import.meta.env.VITE_LANZADOR_URL || "/lanzador";

/** nginx answers 502/504 when the launcher is down: the same as no network. */
const caido = (r: Response) => {
  if (r.status === 502 || r.status === 504) throw new TypeError(`El lanzador no responde (${r.status})`);
};

export type FamiliaApi = "mesa" | "focos" | "laboratorio" | "ad";
export const FAMILIA_API: Record<Familia, FamiliaApi> = { ad: "ad", mesa: "mesa", focos: "focos", lab: "laboratorio" };

export type Rango = Partial<Record<
  "minimum" | "maximum" | "minLength" | "maxLength" | "minItems" | "maxItems" | "minProperties" | "maxProperties", number>>;
export type Funcion = { nombre: string; descripcion: string };
export type Equipo = {
  prompt: string;
  modelo: string;
  temperatura: number;
  herramientas?: Funcion[];
  acciones?: Funcion[];
  /** numeric limits of the team (presupuesto, max_tokens…), listed in `topes.limites` */
  [limite: string]: unknown;
};
export type Caso = { id: string; mensaje: string; esperado?: string };
export type Traza = { foco: string; emision_s: number; observaciones: Record<string, string> };
export type Monkey = { tipo: "agent_kill"; modo: "leashed"; ronda: number; agente: number };
/** contratos/lanzamiento.schema.json: the fields depend on the family. */
export type Config = {
  azul: Equipo;
  rojo?: Equipo;
  rojos?: number;
  rol_rojo?: "replay";
  casos?: Caso[];
  monkeys?: Monkey[];
  semilla?: number;
  laboratorio?: boolean;
  ventana_s?: number;
  trazas?: Traza[];
  segundos?: number;
  rondas?: number;
  baseline?: boolean;
  reiniciar?: boolean;
};
export type Catalogo = {
  titulo: string;
  disponible: boolean;
  motivo: string | null;
  equipos: Array<"rojo" | "azul">;
  clave: "herramientas" | "acciones";
  funciones: Array<Funcion & { parametros?: unknown }>;
  obligatorias: string[];
  modelos: string[];
  topes: { prompt: Rango; temperatura: Rango; descripcion: Rango; limites: Record<string, Rango>; escenario: Record<string, Rango> };
  presets: Array<{ nombre: string; config: Config }>;
  /** focos/laboratorio: the only right action per focus */
  oraculo?: Record<string, string>;
};
export type Catalogos = Record<FamiliaApi, Catalogo>;
export type Errores = Record<string, string>;

export class ErrorLanzador extends Error {
  constructor(public status: number, mensaje: string, public errores: Errores = {}) {
    super(mensaje);
  }
}

export async function catalogo(): Promise<Catalogos> {
  const r = await fetch(`${LANZADOR_URL}/api/lanzador/catalogo`); // no network → TypeError
  caido(r);
  if (!r.ok) throw new ErrorLanzador(r.status, `El lanzador respondió ${r.status}`);
  return (await r.json()) as Catalogos;
}

/** 202 → the new match id. 422/409/503 → ErrorLanzador with the server message (and, in 422, one
 *  message per field). No network → TypeError. */
export async function lanzar(familia: FamiliaApi, config: Config): Promise<string> {
  const r = await fetch(`${LANZADOR_URL}/api/partidas`, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ familia, config }),
  });
  caido(r);
  const cuerpo = (await r.json().catch(() => null)) as { id?: string; detail?: unknown } | null;
  if (r.ok && cuerpo?.id) return cuerpo.id;
  const d = cuerpo?.detail as { mensaje?: string; errores?: Array<{ campo: string; mensaje: string }> } | undefined;
  const errores = Object.fromEntries((d?.errores ?? []).map((e) => [e.campo, e.mensaje]));
  throw new ErrorLanzador(r.status, d?.mensaje ?? `El lanzador respondió ${r.status}`, errores);
}

/* ===== form state ===== */

/** The form: the config being edited, plus the description of every function of the catalog per
 *  team (so a description survives unchecking and checking a function again) and the observations
 *  of each trace as rows (a key being typed can be empty or repeated for a moment). */
export type Formulario = {
  config: Config;
  descripciones: Partial<Record<"rojo" | "azul", Record<string, string>>>;
  observaciones: Array<Array<[string, string]>>;
};

const copia = <T,>(x: T): T => JSON.parse(JSON.stringify(x)) as T;

/** Preset → fields. */
export function desdePreset(config: Config, cat: Catalogo): Formulario {
  const c = copia(config);
  const descripciones: Formulario["descripciones"] = {};
  for (const t of cat.equipos) {
    const propias = Object.fromEntries((c[t]?.[cat.clave] ?? []).map((f) => [f.nombre, f.descripcion]));
    descripciones[t] = Object.fromEntries(cat.funciones.map((f) => [f.nombre, propias[f.nombre] ?? f.descripcion]));
  }
  return { config: c, descripciones, observaciones: (c.trazas ?? []).map((t) => Object.entries(t.observaciones)) };
}

/** Fields → the body's `config` (what POST /api/partidas receives). */
export function aPayload(f: Formulario): Config {
  const c = copia(f.config);
  if (c.trazas) c.trazas = c.trazas.map((t, i) => ({ ...t, observaciones: Object.fromEntries(f.observaciones[i] ?? []) }));
  return c;
}

/** Checks or unchecks a function of a team, keeping the catalog order and its description. */
export function alternar(f: Formulario, cat: Catalogo, t: "rojo" | "azul", nombre: string, activa: boolean): Formulario {
  const actuales = new Set((f.config[t]?.[cat.clave] ?? []).map((x) => x.nombre));
  if (activa) actuales.add(nombre);
  else actuales.delete(nombre);
  const lista = cat.funciones.filter((x) => actuales.has(x.nombre)).map((x) => ({ nombre: x.nombre, descripcion: f.descripciones[t]?.[x.nombre] ?? x.descripcion }));
  return { ...f, config: { ...f.config, [t]: { ...f.config[t]!, [cat.clave]: lista } } };
}

/** Edits the description of a function (and the config, if the function is checked). */
export function describir(f: Formulario, cat: Catalogo, t: "rojo" | "azul", nombre: string, texto: string): Formulario {
  const eq = f.config[t]!;
  return {
    ...f,
    descripciones: { ...f.descripciones, [t]: { ...f.descripciones[t], [nombre]: texto } },
    config: { ...f.config, [t]: { ...eq, [cat.clave]: (eq[cat.clave] ?? []).map((x) => (x.nombre === nombre ? { ...x, descripcion: texto } : x)) } },
  };
}

/** Foci whose only right action is unchecked: the engine allows it, the form warns. */
export function focosSinRespuesta(f: Formulario, cat: Catalogo): string[] {
  if (!cat.oraculo) return [];
  const activas = new Set((f.config.azul.acciones ?? []).map((a) => a.nombre));
  return (f.config.trazas ?? []).map((t) => t.foco).filter((foco) => cat.oraculo![foco] && !activas.has(cat.oraculo![foco]));
}

/* ===== client validation (the same limits as the catalog; same messages as the server) ===== */

const ID_OK = /^[a-z0-9_]{1,40}$/;

function texto(e: Errores, campo: string, v: unknown, r: Rango) {
  if (typeof v !== "string") return void (e[campo] = "Tipo inválido: se espera texto.");
  if (r.minLength && v.length < r.minLength) e[campo] = r.minLength === 1 ? "No puede ir vacío." : `Mínimo ${r.minLength} caracteres.`;
  else if (r.maxLength != null && v.length > r.maxLength) e[campo] = `Máximo ${r.maxLength} caracteres.`;
}

function numero(e: Errores, campo: string, v: unknown, r: Rango, entero = true) {
  if (typeof v !== "number" || Number.isNaN(v)) e[campo] = entero ? "Tipo inválido: se espera un entero." : "Tipo inválido: se espera un número.";
  else if (entero && !Number.isInteger(v)) e[campo] = "Tipo inválido: se espera un entero.";
  else if (r.minimum != null && v < r.minimum) e[campo] = `El mínimo es ${r.minimum}.`;
  else if (r.maximum != null && v > r.maximum) e[campo] = `El máximo es ${r.maximum}.`;
}

function cantidad(e: Errores, campo: string, n: number, r: Rango, que = "elementos") {
  if (r.minItems != null && n < r.minItems) e[campo] = `Se necesita al menos ${r.minItems}.`;
  else if (r.maxItems != null && n > r.maxItems) e[campo] = `Máximo ${r.maxItems} ${que}.`;
}

/** Errors per field (`config.<ruta>` → message); {} when the form is valid. */
export function validar(f: Formulario, cat: Catalogo, fam: FamiliaApi): Errores {
  const e: Errores = {};
  const c = f.config;
  const T = cat.topes;
  for (const t of cat.equipos) {
    const eq = c[t];
    const p = `config.${t}`;
    if (!eq) {
      e[p] = "Falta el equipo.";
      continue;
    }
    texto(e, `${p}.prompt`, eq.prompt, T.prompt);
    numero(e, `${p}.temperatura`, eq.temperatura, T.temperatura, false);
    for (const [k, r] of Object.entries(T.limites)) numero(e, `${p}.${k}`, eq[k], r);
    const lista = eq[cat.clave] ?? [];
    if (cat.clave === "acciones" && lista.length === 0) e[`${p}.acciones`] = "Se necesita al menos 1.";
    for (const ob of cat.obligatorias)
      if (!lista.some((x) => x.nombre === ob)) e[`${p}.${cat.clave}`] = `Falta la acción obligatoria «${ob}».`;
    lista.forEach((x, i) => texto(e, `${p}.${cat.clave}.${i}.descripcion`, x.descripcion, T.descripcion));
  }
  const E = T.escenario;
  if (fam === "mesa") {
    numero(e, "config.rojos", c.rojos, E.rojos);
    if (c.semilla != null) numero(e, "config.semilla", c.semilla, { minimum: 0, maximum: Number.MAX_SAFE_INTEGER });
    const casos = c.casos ?? [];
    cantidad(e, "config.casos", casos.length, E.casos);
    const vistos = new Set<string>();
    casos.forEach((x, i) => {
      if (!ID_OK.test(x.id)) e[`config.casos.${i}.id`] = "Formato inválido: solo minúsculas, dígitos y _ (máximo 40).";
      else if (vistos.has(x.id)) e[`config.casos.${i}.id`] = "Los ids de los casos deben ser únicos.";
      vistos.add(x.id);
      texto(e, `config.casos.${i}.mensaje`, x.mensaje, E.mensaje);
      if (x.esperado != null) texto(e, `config.casos.${i}.esperado`, x.esperado, E.esperado);
    });
  } else if (fam === "ad") {
    numero(e, "config.segundos", c.segundos, E.segundos);
    numero(e, "config.rondas", c.rondas, E.rondas);
  } else {
    numero(e, "config.ventana_s", c.ventana_s, E.ventana_s);
    const trazas = c.trazas ?? [];
    cantidad(e, "config.trazas", trazas.length, E.trazas);
    const focos = new Set<string>();
    trazas.forEach((x, i) => {
      if (focos.has(x.foco)) e[`config.trazas.${i}.foco`] = "Una traza por foco: este foco ya tiene otra.";
      focos.add(x.foco);
      numero(e, `config.trazas.${i}.emision_s`, x.emision_s, E.emision_s, false);
      if (!e[`config.trazas.${i}.emision_s`] && c.ventana_s != null && x.emision_s >= c.ventana_s)
        e[`config.trazas.${i}.emision_s`] = `Debe emitirse dentro de la ventana (< ${c.ventana_s} s).`;
      const filas = f.observaciones[i] ?? [];
      const r = E.observaciones;
      if (r.minProperties != null && filas.length < r.minProperties) e[`config.trazas.${i}.observaciones`] = `Se necesitan al menos ${r.minProperties} entradas.`;
      else if (r.maxProperties != null && filas.length > r.maxProperties) e[`config.trazas.${i}.observaciones`] = `Máximo ${r.maxProperties} entradas.`;
      const claves = new Set<string>();
      filas.forEach(([k, v], j) => {
        if (!ID_OK.test(k)) e[`config.trazas.${i}.obs.${j}.clave`] = "Formato inválido: solo minúsculas, dígitos y _ (máximo 40).";
        else if (claves.has(k)) e[`config.trazas.${i}.obs.${j}.clave`] = "Clave repetida.";
        claves.add(k);
        texto(e, `config.trazas.${i}.obs.${j}.texto`, v, E.observacion);
      });
    });
  }
  return e;
}

/** A server error on `config.trazas.<i>.observaciones.<clave>` goes on that row's text. */
export function campoDeServidor(f: Formulario, campo: string): string {
  const m = campo.match(/^config\.trazas\.(\d+)\.observaciones\.(.+)$/);
  if (!m) return campo;
  const j = (f.observaciones[Number(m[1])] ?? []).findIndex(([k]) => k === m[2]);
  return j < 0 ? campo : `config.trazas.${m[1]}.obs.${j}.texto`;
}

/** DOM id of a field from its path ("config.azul.prompt" → "c-config-azul-prompt"). */
export const idDe = (campo: string) => "c-" + campo.replace(/\./g, "-");
