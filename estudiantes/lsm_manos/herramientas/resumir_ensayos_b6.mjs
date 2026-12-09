// Compara conteos de reportes de la misma captura y modelo; no certifica límites.
import { readFileSync } from "node:fs";
import { createHash } from "node:crypto";

const medidas = ["individuales_sin_salida", "extras_individuales", "parejas_cantidad_incorrecta", "abiertas", "costo_conteos", "secuencias_exactas", "salidas_totales"];
export function evaluar(referencia, candidato) {
  for (const campo of ["captura_sha256", "modelo_sha256"]) {
    if (!/^[a-f0-9]{64}$/.test(referencia[campo] ?? "") || referencia[campo] !== candidato[campo]) {
      throw Error(`No comparar reportes con distinto ${campo}`);
    }
  }
  const a = referencia.resumen?.actual, b = candidato.resumen?.actual;
  for (const s of [a, b]) {
    if (!s || [...medidas, "intentos", "individuales", "parejas"].some((k) => !Number.isInteger(s[k]) || s[k] < 0)
        || s.costo_conteos !== s.individuales_sin_salida + s.extras_individuales + s.parejas_cantidad_incorrecta + s.abiertas) {
      throw Error("Conteos ausentes o incoherentes");
    }
  }
  if (["intentos", "individuales", "parejas"].some((k) => a[k] !== b[k])) throw Error("Distintos intentos en los reportes");
  const motivos = ["individuales_sin_salida", "parejas_cantidad_incorrecta", "abiertas"].filter((k) => b[k] > a[k]).map((k) => `Aumenta ${k}`);
  if (b.costo_conteos >= a.costo_conteos) motivos.push("No reduce costo_conteos");
  return { referencia: a, candidato: b, diferencia: Object.fromEntries(medidas.map((k) => [k, b[k] - a[k]])),
    pasa_regla_conteos: motivos.length === 0, motivos };
}
if (process.argv[1]?.endsWith("resumir_ensayos_b6.mjs")) {
  const rutas = process.argv.slice(2);
  if (rutas.length < 2) throw Error("Uso: referencia.json candidato.json [otro.json ...]");
  const leer = (ruta) => {
    const bytes = readFileSync(ruta);
    return { ruta, sha256: createHash("sha256").update(bytes).digest("hex"), datos: JSON.parse(bytes) };
  };
  const ref = leer(rutas[0]);
  const ensayos = rutas.slice(1).map((ruta) => {
    const c = leer(ruta);
    return { archivo: ruta, sha256: c.sha256, ...evaluar(ref.datos, c.datos) };
  });
  console.log(JSON.stringify({ referencia_archivo: ref.ruta, referencia_sha256: ref.sha256,
    captura_sha256: ref.datos.captura_sha256, modelo_sha256: ref.datos.modelo_sha256,
    nota: "Desarrollo exploratorio sobre la misma captura. Pasar conteos solo permite confirmar con límites anotados y otras personas; no autoriza adopción ni cierra B6.",
    ensayos }, null, 2));
}
