// Diagnóstico de cortes sobre puntos ya capturados. No entrena ni cambia umbrales.
import { readFileSync } from "node:fs";
import { createHash } from "node:crypto";
import { Segmentador, alturas } from "../web/segmentador.js";
import { marcoEnVivo } from "../web/secuencias.js";
import { pathToFileURL } from "node:url";
import { resolve } from "node:path";

export function diagnosticar(intento, regla = {}, ClaseSegmentador = Segmentador) {
  const seg = new ClaseSegmentador(regla);
  let recientes = [], centro = null, inicio = null;
  const cortes = [];
  const traza = [];
  for (const [i, c] of intento.cuadros.entries()) {
    recientes = [...recientes, c].slice(-90);
    const marco = marcoEnVivo(recientes, intento.aspecto, centro);
    centro = marco.hombros ?? centro;
    const ys = alturas(c, marco);
    const antes = seg.enSena;
    const clip = seg.agregar(c, marco);
    if (!antes && seg.enSena) inicio = i;
    traza.push({ sin_manos: c.manos.every((m) => !m), hombros: !!marco.hombros,
      reposo_vetado: ys.every((y) => y > seg.regla.bajar) && !seg.enReposo(c, marco, ys),
      escala: marco.escala, todas_abajo: ys.every((y) => y > seg.regla.bajar) });
    if (clip) {
      const ventana = traza.slice(Math.max(0, inicio), i + 1);
      const cierre = ventana.slice(-seg.regla.cuadrosParaTerminar);
      const escalas = ventana.map((f) => f.escala);
      cortes.push({ inicio_s: (intento.cuadros[inicio].t - intento.cuadros[0].t) / 1000,
        fin_s: (c.t - intento.cuadros[0].t) / 1000, cuadros_clip: clip.length,
        motivo: seg.cortadaPorTiempo ? "maximo_cuadros" : "reposo",
        cierre_sin_manos: cierre.every((f) => f.sin_manos),
        cierre_todas_abajo_con_manos: cierre.every((f) => f.todas_abajo && !f.sin_manos),
        fraccion_sin_manos: ventana.filter((f) => f.sin_manos).length / ventana.length,
        escala_min: Math.min(...escalas), escala_max: Math.max(...escalas) });
      inicio = null;
    }
  }
  return { cuadros: traza.length, duracion_s: (intento.cuadros.at(-1).t - intento.cuadros[0].t) / 1000,
    cuadros_reposo_vetado: traza.filter((f) => f.reposo_vetado).length,
    fraccion_sin_manos: traza.filter((f) => f.sin_manos).length / traza.length,
    fraccion_sin_hombros_plausibles: traza.filter((f) => !f.hombros).length / traza.length,
    cortes, pendiente_al_terminar: seg.enSena };
}

if (process.argv[1]?.endsWith("diagnosticar_b6.mjs")) {
  const bytes = readFileSync(process.argv[2]);
  const sesion = JSON.parse(bytes);
  if (sesion.tipo !== "captura_b6" || sesion.version !== 1 || sesion.alias === "p4") throw Error("Captura no admitida");
  const ruta = process.argv[3] ? pathToFileURL(resolve(process.argv[3])) : new URL("../web/segmentador.js", import.meta.url);
  const { Segmentador: ClaseSegmentador } = await import(ruta.href);
  console.log(JSON.stringify({ captura_sha256: createHash("sha256").update(bytes).digest("hex"),
    fuentes_sha256: Object.fromEntries([["candidato", ruta], ["base", new URL("../web/segmentador.js", import.meta.url)],
      ["diagnostico", new URL(import.meta.url)], ["marco", new URL("../web/secuencias.js", import.meta.url)]].map(([n, p]) =>
      [n, createHash("sha256").update(readFileSync(p)).digest("hex")])),
    nota: "Sin video ni límites anotados: ausencia de puntos no demuestra ausencia física de manos; el reposo es el criterio del algoritmo.",
    intentos: sesion.intentos.map((intento, i) => ({ intento: i + 1, esperadas: intento.esperadas,
      anterior: diagnosticar(intento, { subirEnUnCuadro: 0.5, bajar: 1.25, cuadrosParaTerminar: 4 }, ClaseSegmentador),
      actual: diagnosticar(intento, {}, ClaseSegmentador) })) }, null, 2));
}
