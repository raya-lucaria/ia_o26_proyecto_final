// adaptarSalida hace el descenso sobre los logits; debe dar lo mismo que el descenso común sobre V y c.
import { test } from "node:test";
import assert from "node:assert/strict";

import { adaptarSalida } from "../../web/adaptar.js";
import { salida } from "../../web/gru.js";

function descensoComun({ V, c }, ejemplos, eta, pasos) {
  V = V.map((fila) => fila.slice());
  c = c.slice();
  const m = ejemplos.length;
  for (let paso = 0; paso < pasos; paso++) {
    const gV = V.map((fila) => fila.map(() => 0));
    const gc = c.map(() => 0);
    for (const { resumen, k } of ejemplos) {
      salida(V, c, resumen).forEach((p, i) => {
        const delta = (p - (i === k ? 1 : 0)) / m;
        gc[i] += delta;
        resumen.forEach((r, j) => { gV[i][j] += delta * r; });
      });
    }
    V = V.map((fila, i) => fila.map((v, j) => v - eta * gV[i][j]));
    c = c.map((v, i) => v - eta * gc[i]);
  }
  return { V, c };
}

test("adaptar sobre los logits da lo mismo que el descenso común", () => {
  const azar = (semilla) => Math.sin(semilla * 12.9898) * 43758.5453 % 1;
  const K = 6;
  const D = 9;
  const params = {
    V: Array.from({ length: K }, (_, i) => Array.from({ length: D }, (_, j) => azar(i * D + j + 1))),
    c: Array.from({ length: K }, (_, i) => azar(100 + i)),
  };
  const ejemplos = [0, 1, 2].map((e) => ({ resumen: Array.from({ length: D }, (_, j) => azar(200 + e * D + j)), k: e * 2 }));
  const rapido = adaptarSalida({ params }, ejemplos, { eta: 0.05, pasos: 100 });
  const comun = descensoComun(params, ejemplos, 0.05, 100);
  rapido.V.flat().forEach((v, i) => assert.ok(Math.abs(v - comun.V.flat()[i]) < 1e-10));
  rapido.c.forEach((v, i) => assert.ok(Math.abs(v - comun.c[i]) < 1e-10));
});
