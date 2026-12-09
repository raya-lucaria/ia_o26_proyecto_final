// Las probabilidades completas de una seña ya cortada, como las calcula la página al cerrarla
// (TraductorEnVivo.cerrarSena): el evento de la página solo trae 3 opciones y aquí hacen falta
// todas para el top-5. Lo comparten la simulación en el navegador y evaluar_senas.mjs.

import { adelanteExtracciones } from "../web/gru.js";
import { extraccionesDeSena, secuencia } from "../web/secuencias.js";

/**
 * cuadros: [{ cuerpo, manos, manosRecortes? }] como en la página, o `extracciones`: las de
 * Python ya hechas, [{ cuadros, dominante, respaldo }] (Python calcula la mano dominante y el
 * centro de respaldo de la persona en cada extracción por separado). respaldo: centro de los
 * hombros que se usa si la seña no trae hombros creíbles.
 */
export function probabilidadesDeSena(modelo, { aspecto, dominante, respaldo, cuadros, extracciones }) {
  const vistas = extracciones
    ?? ((modelo.extracciones?.length ?? 1) > 1 ? extraccionesDeSena(cuadros) : [cuadros]).map((c) => ({ cuadros: c }));
  const xs = vistas.map((v) => secuencia(v.cuadros, aspecto, v.dominante ?? dominante, undefined, v.respaldo ?? respaldo));
  return adelanteExtracciones(modelo, xs).probabilidades;
}
