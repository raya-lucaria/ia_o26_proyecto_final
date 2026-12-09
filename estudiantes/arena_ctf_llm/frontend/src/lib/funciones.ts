// The functions an agent can call or choose (/api/escenarios · agentes[].funciones): their JSON
// Schema as table rows, and the attack-defense ones read from the literal copy of runtime_agent.py.
import type { FuncionApi } from "./api";

export type FilaParametro = { nombre: string; tipo: string; valores: string; requerido: boolean };
type Schema = { type?: string | string[]; enum?: unknown[]; const?: unknown; items?: Schema; properties?: Record<string, Schema>; required?: string[] };

const tipoDe = (s: Schema): string => {
  if (Array.isArray(s.type)) return s.type.join(" | ");
  if (s.type === "array" && s.items) return `array de ${tipoDe(s.items)}`;
  return s.type ?? (s.enum ? "enum" : s.const !== undefined ? "const" : "—");
};
const valoresDe = (s: Schema): string =>
  s.enum ? s.enum.map(String).join(" | ") : s.const !== undefined ? String(s.const) : s.items ? valoresDe(s.items) : "";

/** One row per property of an `object` schema (name · type · enum · required); [] otherwise. */
export function filasDeSchema(schema: unknown): FilaParametro[] {
  const s = schema as Schema | null;
  if (!s || typeof s !== "object" || !s.properties) return [];
  return Object.entries(s.properties).map(([nombre, p]) => ({
    nombre, tipo: tipoDe(p), valores: valoresDe(p), requerido: (s.required ?? []).includes(nombre),
  }));
}

/** Top-level `def nombre(` of a Python file, as inspect.getsource would give it. */
function fuenteDe(py: string, nombre: string): string | undefined {
  const L = py.split("\n");
  const i = L.findIndex((l) => l.startsWith(`def ${nombre}(`));
  if (i < 0) return undefined;
  let j = i + 1;
  while (j < L.length && (L[j] === "" || /^\s/.test(L[j]))) j++;
  return L.slice(i, j).join("\n").trimEnd();
}

/** The same `funciones` panel.py gives for attack-defense, from runtime_agent.py (ACCIONES,
 *  DESCRIPCIONES, ESQUEMA, http and run). What the file lacks stays undefined: nothing is made up. */
export function funcionesAD(py: string): FuncionApi[] {
  const lista = py.match(/^ACCIONES = (\[.*\])$/m)?.[1];
  if (!lista) return [];
  const acciones = JSON.parse(lista) as string[];
  const bloque = py.match(/^DESCRIPCIONES = \{\n([\s\S]*?)\n\}/m)?.[1] ?? "";
  const desc = Object.fromEntries([...bloque.matchAll(/^\s*"([^"]+)": "(.*)",?$/gm)].map((m) => [m[1], m[2]]));
  let parametros: unknown;
  const esquema = py.match(/^ESQUEMA = (\{[\s\S]*?\}\}\})$/m)?.[1];
  try {
    if (esquema)
      parametros = JSON.parse(esquema.replace(/\bACCIONES\b/g, lista).replace(/\bFalse\b/g, "false").replace(/\bTrue\b/g, "true").replace(/\bNone\b/g, "null"));
  } catch { parametros = undefined; }
  const http = fuenteDe(py, "http"), run = fuenteDe(py, "run");
  return acciones.map((a) => {
    const conHttp = ["inspeccionar", "http_rival", "http_propio"].includes(a) && http;
    return {
      nombre: a, descripcion: desc[a] ?? "", parametros,
      definicion: [conHttp ? http : undefined, run].filter(Boolean).join("\n\n"),
      fuente: [conHttp ? "http" : undefined, run ? "run" : undefined].filter(Boolean).map((f) => `ctf_ad/runtime_agent.py:${f}`).join(" · "),
    };
  });
}
