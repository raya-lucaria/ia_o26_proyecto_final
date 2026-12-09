import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import { curvaDeAdaptacion, transferencia } from "../../herramientas/adaptacion_propios.mjs";

/** Tres glosas con un resumen propio cada una (más ruido): la red al azar no las conoce. */
function ejemplosDe(modelo, glosas, desfase = 0) {
  const D = modelo.params.V[0].length;
  const ejemplos = [];
  for (const g of glosas) {
    const r = Array.from({ length: D }, (_, j) => Math.sin(7 * g + j));
    for (let n = 0; n < 6; n++) ejemplos.push({ resumen: r.map((v, j) => v + 0.05 * Math.cos(n * 13 + desfase + j)), k: g });
  }
  return ejemplos;
}

const paridad = JSON.parse(readFileSync(new URL("../../web/fixtures/paridad_palabras.json", import.meta.url)));

test("adaptar con repeticiones de la misma persona sube el top-1 en las demás", () => {
  const modelo = paridad.modelo;
  const ejemplos = ejemplosDe(modelo, [0, 1, 2]);
  const curva = curvaDeAdaptacion(modelo, ejemplos, { ks: [0, 2], semillas: 2 });
  assert.equal(curva[0].senas_evaluadas, 18);
  assert.equal(curva[2].senas_evaluadas, 12); // 2 de 6 por glosa se usan para adaptar
  assert.ok(curva[2].top1 > curva[0].top1);
  assert.equal(curva[2].top1, 1);
});

test("adaptar con una persona se evalúa en la otra solo en las glosas comunes", () => {
  const modelo = paridad.modelo;
  const t = transferencia(modelo, ejemplosDe(modelo, [0, 1, 2]), ejemplosDe(modelo, [1, 2, 3], 5));
  assert.equal(t.glosas_comunes, 2);
  assert.equal(t.senas_evaluadas, 12);
  assert.equal(t.top1_adaptado_solo_glosas_adaptadas, 1);
  assert.ok(t.top1_adaptado >= t.top1_sin_adaptar);
  assert.equal(transferencia(modelo, ejemplosDe(modelo, [0]), ejemplosDe(modelo, [4])), null);
});

test("sin repeticiones de sobra para evaluar, ese k queda sin dato y no en cero", () => {
  const modelo = paridad.modelo;
  const curva = curvaDeAdaptacion(modelo, ejemplosDe(modelo, [0, 1]), { ks: [0, 6], semillas: 1 });
  assert.equal(curva[6], null);
  assert.equal(curva[0].senas_evaluadas, 12);
});
