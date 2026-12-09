// N18, Parte 8: cuánto tarda preparar las señas en node (lo que en la página hace el worker): planear el clip de cada
// glosa, por partes (el plan de la mano, la tabla para señalar, los dedos, las referencias, la regla del cuerpo y la
// orientación sin ruido), y cada segmento de una frase (sus transiciones y corridas de letras).
//
// Uso (desde estudiantes/lsm_manos): node herramientas/medir_preparacion.mjs <animaciones.json> [GLOSA …]
// Mide sobre una copia de web/ con cronómetros en planearClip (preparar.js); el código de web/ no se toca.
import { cpSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { cargarAvatar } from "./avatar_sin_navegador.mjs";

const [ruta, ...frase] = process.argv.slice(2);
if (!ruta) throw new Error("uso: node herramientas/medir_preparacion.mjs <animaciones.json> [GLOSA …]");
const datos = JSON.parse(readFileSync(ruta, "utf8"));

// La copia con cronómetros: cada parte de planearClip suma su tiempo en globalThis.TIEMPOS.
const copia = mkdtempSync(join(tmpdir(), "medir-preparacion-"));
cpSync(new URL("../web", import.meta.url), join(copia, "web"), { recursive: true });
const archivo = join(copia, "web", "preparar.js");
let fuente = readFileSync(archivo, "utf8");
const cronometrar = (nombre, expr) => `(() => { const __t = performance.now(); const __r = ${expr}; (globalThis.TIEMPOS[${JSON.stringify(nombre)}] ??= []).push(performance.now() - __t); return __r; })()`;
const cambiar = (a, b) => {
  if (!fuente.includes(a)) throw new Error(`preparar.js cambió: no encuentro «${a.slice(0, 60)}»`);
  fuente = fuente.replace(a, b);
};
cambiar("clip.giros = planearMano(clip, esqueleto.brazos, visto, { fps, codo });", `clip.giros = ${cronometrar("planearMano", "planearMano(clip, esqueleto.brazos, visto, { fps, codo })")};`);
cambiar("  corregir();\n  const plan = clip.plan;", `  ${cronometrar("tabla", "corregir()")};\n  const plan = clip.plan;`);
cambiar("clip.confianzaDedos = planearDedos(clip, { fps, fijos, vistos: visto, estable: OPCIONES_MANO.formaEstable !== false, inicial: OPCIONES_MANO.formaInicial !== false, regla: true });",
  `clip.confianzaDedos = ${cronometrar("dedos", "planearDedos(clip, { fps, fijos, vistos: visto, estable: OPCIONES_MANO.formaEstable !== false, inicial: OPCIONES_MANO.formaInicial !== false, regla: true })")};`);
cambiar("referenciasDelClip(clip, esqueleto.brazos, { fps, codo });", `${cronometrar("referencias", "referenciasDelClip(clip, esqueleto.brazos, { fps, codo })")};`);
cambiar("resolverClip(clip, esqueleto, fps, { visto, fijos });\n  orientarSinRuido(clip, esqueleto, visto, fps, fijos);",
  `${cronometrar("reglaDelCuerpo", "resolverClip(clip, esqueleto, fps, { visto, fijos })")};\n  ${cronometrar("sinRuido", "orientarSinRuido(clip, esqueleto, visto, fps, fijos)")};`);
writeFileSync(archivo, fuente);
globalThis.TIEMPOS = {};

try {
  const { M } = await cargarAvatar(copia);
  let t0 = performance.now();
  const prep = M.crear(datos);
  console.log(`armar el esqueleto, el reposo y ${prep.clips.size} clips sin planear: ${(performance.now() - t0).toFixed(0)} ms`);

  // 1. Una frase desde el reposo: cada segmento la primera vez (lo que antes trababa el dibujo)
  const glosas = frase.length ? frase : ["DEPORTE", "CONSTRUIR", "AYUDAR", "BRAZO"].filter((g) => datos.glosas[g]);
  const linea = prep.construirLinea(glosas.map((glosa) => ({ tipo: "glosa", glosa })));
  const segmentos = linea.map((s, k) => {
    t0 = performance.now();
    s.preparar?.();
    const nombre = s.glosa ? `clip ${s.glosa}` : `transición → ${linea[k + 1]?.glosa ?? "reposo"}${s.escalon ? " (escalonada)" : ""}`;
    return `${nombre} ${(performance.now() - t0).toFixed(0)} ms`;
  });
  console.log(`frase ${glosas.join(" ")}:\n  ${segmentos.join("\n  ")}`);

  // 2. Cada glosa, por partes
  const filas = [];
  for (const g of Object.keys(datos.glosas)) {
    const antes = Object.fromEntries(Object.entries(TIEMPOS).map(([k, v]) => [k, v.length]));
    t0 = performance.now();
    prep.clips.get(g);
    const ms = performance.now() - t0;
    if (ms < 0.5) continue; // (ya planeada en la frase)
    const partes = Object.fromEntries(Object.entries(TIEMPOS).map(([k, v]) => [k, v.slice(antes[k] ?? 0).reduce((s, x) => s + x, 0)]));
    filas.push({ g, ms, partes });
  }
  filas.sort((a, b) => b.ms - a.ms);
  const orden = filas.map((f) => f.ms).sort((a, b) => a - b);
  const cuantil = (p) => orden[Math.floor(p * (orden.length - 1))];
  const total = orden.reduce((s, x) => s + x, 0);
  console.log(`planear ${filas.length} clips: ${(total / 1000).toFixed(1)} s en total; mediana ${cuantil(0.5).toFixed(0)} ms, p90 ${cuantil(0.9).toFixed(0)} ms, la más lenta ${orden.at(-1).toFixed(0)} ms`);
  for (const f of filas.slice(0, 10)) console.log(`  ${f.g.padEnd(14)} ${f.ms.toFixed(0).padStart(5)} ms  (regla del cuerpo ${(f.partes.reglaDelCuerpo ?? 0).toFixed(0)} ms)`);
  const porParte = {};
  for (const f of filas) for (const [k, v] of Object.entries(f.partes)) porParte[k] = (porParte[k] ?? 0) + v;
  console.log(`por partes: ${Object.entries(porParte).map(([k, v]) => `${k} ${((100 * v) / total).toFixed(0)} %`).join(", ")}`);
} finally {
  rmSync(copia, { recursive: true, force: true });
}
