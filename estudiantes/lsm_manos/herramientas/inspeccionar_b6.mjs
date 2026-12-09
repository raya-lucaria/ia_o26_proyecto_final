// Traza de estados sobre puntos originales: no anota límites humanos ni vacía colas.
import { readFileSync } from "node:fs";
import { createHash } from "node:crypto";
import { Segmentador, alturas } from "../web/segmentador.js";
import { Segmentador as Ausencia } from "../web/segmentador_ausencia.js";
import { marcoEnVivo } from "../web/secuencias.js";

export function inspeccionar(intento, Clase = Segmentador) {
  if (!intento.cuadros?.length || !(intento.aspecto > 0)) throw Error("Intento vacío o aspecto inválido");
  const seg = new Clase();
  let recientes = [], centro = null, ultimo = null, desdeSinManos = null;
  const inicios = [], cortes = [], traza = [];
  const t0 = intento.cuadros[0].t;
  for (const [i, c] of intento.cuadros.entries()) {
    if (!Number.isFinite(c.t) || (ultimo !== null && c.t <= ultimo)) throw Error("Tiempos inválidos o no crecientes");
    recientes = [...recientes, c].slice(-90);
    const marco = marcoEnVivo(recientes, intento.aspecto, centro);
    centro = marco.hombros ?? centro;
    const ys = alturas(c, marco);
    const sinManos = c.manos.every((m) => !m);
    desdeSinManos = sinManos ? desdeSinManos ?? c.t : null;
    const antes = seg.enSena;
    const clip = seg.agregar(c, marco);
    if (!antes && seg.enSena) {
      let fin = i;
      while (fin + 1 < intento.cuadros.length && intento.cuadros[fin + 1].manos.some(Boolean)) fin++;
      inicios.push({ cuadro: i + 1, t_ms: c.t - t0,
        cuadros_con_mano_consecutivos_desde_inicio: fin - i + 1 });
    }
    if (clip) cortes.push({ cuadro: i + 1, t_ms: c.t - t0, cuadros_clip: clip.length,
      motivo: seg.cortadaPorTiempo ? "maximo_cuadros" : "reposo" });
    traza.push({ cuadro: i + 1, t_ms: c.t - t0, intervalo_ms: ultimo === null ? null : c.t - ultimo,
      manos_visibles: c.manos.map(Boolean), alturas: ys.map((y) => Number.isFinite(y) ? y : null),
      hombros_plausibles: Boolean(marco.hombros),
      ausencia_consecutiva_ms: desdeSinManos === null ? null : c.t - desdeSinManos,
      reposo_geometrico: ys.every((y) => y > seg.regla.bajar),
      reposo_admitido: seg.enReposo(c, marco, ys), reposo_contado: seg.abajo,
      en_sena: seg.enSena, esperando_reposo: seg.esperarReposo });
    ultimo = c.t;
  }
  const ultima = traza.at(-1);
  return { cuadros: traza.length, duracion_ms: ultima.t_ms, inicios, cortes,
    final: { pendiente: seg.enSena, ultimo_inicio: inicios.at(-1) ?? null,
      reposo_contado: seg.abajo, reposo_requerido: seg.regla.cuadrosParaTerminar,
      cuadros_de_reposo_faltantes_si_continua: seg.enSena ? Math.max(0, seg.regla.cuadrosParaTerminar - seg.abajo) : 0,
      ausencia_consecutiva_ms: ultima.ausencia_consecutiva_ms },
    ultimos_cuadros: traza.slice(-15) };
}

if (process.argv[1]?.endsWith("inspeccionar_b6.mjs")) {
  const bytes = readFileSync(process.argv[2]);
  const sesion = JSON.parse(bytes);
  if (sesion.tipo !== "captura_b6" || sesion.version !== 1 || !sesion.intentos?.length
      || /^(?:propio-)?p4/.test(sesion.alias ?? "")
      || ["uaemex-10", "uaemex-11"].includes(sesion.alias)) throw Error("Captura no admitida");
  const seleccion = process.argv.slice(3).map(Number);
  if (!seleccion.length || seleccion.some((n) => !Number.isInteger(n) || n < 1 || n > sesion.intentos.length)
      || new Set(seleccion).size !== seleccion.length) throw Error("Indica números de intento válidos sin repetir");
  const huella = (bytes) => createHash("sha256").update(bytes).digest("hex");
  console.log(JSON.stringify({ captura_sha256: huella(bytes),
    fuentes_sha256: Object.fromEntries([["inspector", new URL(import.meta.url)],
      ...["segmentador.js", "segmentador_ausencia.js", "secuencias.js"].map((n) => [n, new URL(`../web/${n}`, import.meta.url)])]
      .map(([n, p]) => [n, huella(readFileSync(p))])),
    nota: "Índices de cuadro desde 1; tiempos relativos al inicio de cada intento. Son eventos del algoritmo, no límites reales anotados. No se añaden cuadros ni se clasifica la cola pendiente.",
    intentos: seleccion.map((n) => ({ intento: n, esperadas: sesion.intentos[n - 1].esperadas,
      produccion: inspeccionar(sesion.intentos[n - 1]), ausencia_200ms: inspeccionar(sesion.intentos[n - 1], Ausencia) })) }, null, 2));
}
