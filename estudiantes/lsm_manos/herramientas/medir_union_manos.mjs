// N12: cuánto se aplasta la mano del avatar al unir cuadros, punto por punto (como antes) y
// girando (mezclarMano y promediarManos de web/cinematica.js), en todos los clips de
// animaciones.json. Mide el largo de la palma (muñeca → nudillo del medio) de la mano unida
// contra el promedio de las originales: una mano real no cambia de largo.
//
// Uso (desde estudiantes/lsm_manos):
//   node herramientas/medir_union_manos.mjs modelos/animaciones.json resultados/n12_union_manos.json

import { readFileSync, writeFileSync } from "node:fs";
import { mezclar, mezclarMano, promediarManos } from "../web/cinematica.js";

const largo = (m) => Math.hypot(...m[9].map((v, k) => v - m[0][k]));

export function resumen(razones) {
  const orden = [...razones].sort((a, b) => a - b);
  const q = (p) => orden[Math.min(orden.length - 1, Math.floor(p * orden.length))];
  return {
    pares: orden.length, mediana: q(0.5), p1: q(0.01), minimo: orden[0],
    menos_de_80: orden.filter((r) => r < 0.8).length / orden.length,
  };
}

export function medir(glosas) {
  const r = { mezcla_recta: [], mezcla_girando: [], promedio_recto: [], promedio_girando: [] };
  for (const { cuadros } of Object.values(glosas)) {
    for (const brazo of [0, 1]) {
      const manos = cuadros.map((c) => c.manos[brazo]);
      for (let i = 0; i + 1 < manos.length; i++) {
        const [a, b] = [manos[i], manos[i + 1]];
        if (!a || !b) continue;
        const ref = (largo(a) + largo(b)) / 2;
        r.mezcla_recta.push(largo(a.map((p, j) => mezclar(p, b[j], 0.5))) / ref);
        r.mezcla_girando.push(largo(mezclarMano(a, b, 0.5)) / ref);
      }
      for (let i = 1; i + 1 < manos.length; i++) {
        const tres = [manos[i - 1], manos[i], manos[i + 1]];
        if (tres.some((m) => !m)) continue;
        const ref = tres.reduce((s, m) => s + largo(m), 0) / 3;
        r.promedio_recto.push(largo(tres[0].map((_, j) => [0, 1, 2].map((k) => (tres[0][j][k] + tres[1][j][k] + tres[2][j][k]) / 3))) / ref);
        r.promedio_girando.push(largo(promediarManos(tres, [1, 1, 1])) / ref);
      }
    }
  }
  return Object.fromEntries(Object.entries(r).map(([k, v]) => [k, resumen(v)]));
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const [entrada, salida] = process.argv.slice(2);
  const resultado = { que_es: "Largo de la palma de la mano unida entre el de las originales (1 = no se aplasta).",
    animaciones: entrada, ...medir(JSON.parse(readFileSync(entrada, "utf8")).glosas) };
  console.log(JSON.stringify(resultado, null, 1));
  if (salida) writeFileSync(salida, JSON.stringify(resultado, null, 2) + "\n");
}
