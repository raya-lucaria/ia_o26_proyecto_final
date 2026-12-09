// Calidad descriptiva de puntos B6. No requiere pesos ni elimina registros.
import { readFileSync } from "node:fs";
import { createHash } from "node:crypto";
import { revisarMarcas } from "../web/observacion_b6.js";
import { inspeccionar } from "./inspeccionar_b6.mjs";
import { Segmentador as Ausencia } from "../web/segmentador_ausencia.js";

export function revisarCaptura(sesion) {
  if (sesion.tipo !== "captura_b6" || sesion.version !== 1 || !sesion.intentos?.length
      || /^(?:propio-)?p4/.test(sesion.alias ?? "") || ["uaemex-10", "uaemex-11"].includes(sesion.alias)) throw Error("Captura vacía, incompatible o reservada");
  return sesion.intentos.map((i, n) => {
    const errores = [], avisos = [];
    const cuadros = i.cuadros ?? [];
    if (!Array.isArray(i.esperadas) || !i.esperadas.length || i.esperadas.some((g) => typeof g !== "string" || !g)) errores.push("glosas_invalidas");
    if (!Array.isArray(cuadros) || !cuadros.length || !Number.isFinite(i.aspecto) || i.aspecto <= 0) errores.push("sin_cuadros_o_aspecto_invalido");
    if (errores.length) return { intento: n + 1, errores, avisos, reproducible: false };
    if (cuadros.some((c, k) => !Number.isFinite(c?.t) || (k && c.t <= cuadros[k - 1].t))) errores.push("reloj_invalido");
    if (cuadros.some((c) => !Array.isArray(c?.manos) || c.manos.length !== 2
        || c.manos.some((m) => m !== null && (!Array.isArray(m) || m.length !== 21
          || m.some((p) => !Array.isArray(p) || p.length < 3 || !p.slice(0, 3).every(Number.isFinite))))
        || (c.cuerpo != null && (!Array.isArray(c.cuerpo) || c.cuerpo.length !== 33
          || c.cuerpo.some((p) => !Array.isArray(p) || p.length < 4 || !p.slice(0, 4).every(Number.isFinite)))))) errores.push("puntos_invalidos");
    if (errores.length) return { intento: n + 1, errores, avisos, reproducible: false };
    const intervalos = cuadros.slice(1).map((c, k) => c.t - cuadros[k].t);
    const maximo = intervalos.length ? Math.max(...intervalos) : null;
    if (maximo > 250) avisos.push("huecos_mayores_250ms"); // aviso descriptivo, no regla de aprobación
    const marcas = revisarMarcas(i);
    avisos.push(...marcas.problemas);
    let margenes = null;
    if (marcas.completa) {
      margenes = { antes_ms: i.marcasObservador[0].t - cuadros[0].t,
        despues_ms: cuadros.at(-1).t - i.marcasObservador.at(-1).t };
      if (margenes.antes_ms < 2000) avisos.push("margen_inicial_menor_2s");
      if (margenes.despues_ms < 2000) avisos.push("margen_final_menor_2s");
    }
    const produccion = inspeccionar(i).final, ausencia = inspeccionar(i, Ausencia).final;
    if (produccion.pendiente) avisos.push("segmento_abierto_produccion");
    if (ausencia.pendiente) avisos.push("segmento_abierto_candidato_200ms");
    return { intento: n + 1, esperadas: i.esperadas, reproducible: true, errores, avisos,
      cuadros: cuadros.length, duracion_ms: cuadros.at(-1).t - cuadros[0].t,
      intervalo_maximo_ms: maximo, huecos_mayores_250ms: intervalos.filter((t) => t > 250).length,
      marcas_completas_declaradas: marcas.completa, margenes_observados: margenes,
      produccion, candidato_200ms: ausencia };
  });
}
if (process.argv[1]?.endsWith("revisar_captura_b6.mjs")) {
  const bytes = readFileSync(process.argv[2]), sesion = JSON.parse(bytes);
  const sha = (b) => createHash("sha256").update(b).digest("hex");
  const intentos = revisarCaptura(sesion);
  console.log(JSON.stringify({ captura_sha256: sha(bytes),
    fuentes_sha256: Object.fromEntries([["revisor", new URL(import.meta.url)], ["inspector", new URL("./inspeccionar_b6.mjs", import.meta.url)],
      ...["observacion_b6.js", "segmentador.js", "segmentador_ausencia.js", "secuencias.js"].map((n) => [n, new URL(`../web/${n}`, import.meta.url)])]
      .map(([n, p]) => [n, sha(readFileSync(p))])),
    nota: "No se descartan intentos. Los márgenes son tiempos, no prueba de reposo físico; las marcas son declaraciones humanas con latencia. Los huecos de 250 ms son avisos, no un criterio de B6. No se mide reconocimiento ni se cierra B6.",
    errores_captura: sesion.errores ?? [], intentos }, null, 2));
  if (intentos.some((i) => i.errores.length)) process.exitCode = 1;
}
