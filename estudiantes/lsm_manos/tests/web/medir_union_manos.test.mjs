import { test } from "node:test";
import assert from "node:assert/strict";

import { medir } from "../../herramientas/medir_union_manos.mjs";

test("en un clip con una mano que gira, punto por punto se aplasta y girando no", () => {
  const mano = (g) => {
    const a = (g * Math.PI) / 180;
    const base = Array.from({ length: 21 }, (_, i) => [0.01 * ((i % 5) - 2), 0.02 * Math.floor(i / 4), 0.003 * (i % 3)]);
    base[0] = [0, 0, 0]; base[5] = [0.03, 0.08, 0]; base[9] = [0, 0.09, 0]; base[17] = [-0.03, 0.07, 0];
    return base.map((p) => [p[0] * Math.cos(a) - p[1] * Math.sin(a), p[0] * Math.sin(a) + p[1] * Math.cos(a), p[2]]);
  };
  const glosas = { GIRO: { cuadros: [0, 60, 120, 180].map((g) => ({ cuerpo: [], manos: [null, mano(g)] })) } };
  const r = medir(glosas);
  assert.equal(r.mezcla_recta.pares, 3);
  assert.ok(r.mezcla_recta.minimo < 0.9 && r.promedio_recto.minimo < 0.9);
  assert.ok(Math.abs(r.mezcla_girando.minimo - 1) < 1e-9 && Math.abs(r.promedio_girando.minimo - 1) < 1e-9);
});
