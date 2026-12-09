import { test } from "node:test";
import assert from "node:assert/strict";
import { Segmentador } from "../../web/segmentador_tiempo.js";
import { Segmentador as Produccion } from "../../web/segmentador.js";
const marco = { centro: [0.5, 0.3], escala: 0.2 };
const cuadro = (t, arriba = true) => ({ t, manos: [null,
  Array.from({ length: 21 }, () => [0.5, arriba ? 0.3 : 0.7, 0])] });

test("el límite temporal se mantiene a 15, 30 y 60 fps", () => {
  for (const fps of [15, 30, 60]) {
    const s = new Segmentador();
    const paso = 1000 / fps;
    const salidas = [];
    for (let i = 0; i <= fps * 6; i++) {
      if (s.agregar(cuadro(1000 + i * paso), marco)) salidas.push(i * paso);
    }
    assert.equal(salidas.length, 1);
    assert.ok(salidas[0] >= 5000 && salidas[0] <= 5000 + paso);
    assert.equal(s.esperarReposo, true);
    for (let i = 1; i <= 5; i++) s.agregar(cuadro(8000 + i * paso, false), marco);
    assert.equal(s.esperarReposo, false);
    s.agregar(cuadro(9000), marco);
    assert.equal(s.enSena, true);
  }
});

test("rechaza reloj ausente o repetido y conserva la regla de producción por omisión", () => {
  const s = new Segmentador();
  assert.throws(() => s.agregar(cuadro(undefined), marco), /tiempos/);
  s.agregar(cuadro(10), marco);
  assert.throws(() => s.agregar(cuadro(10), marco), /tiempos/);
  assert.throws(() => s.agregar(cuadro(9), marco), /tiempos/);
  const p = new Produccion();
  for (let i = 0; i < 149; i++) assert.equal(p.agregar(cuadro(undefined), marco), null);
  assert.ok(p.agregar(cuadro(undefined), marco));
});
