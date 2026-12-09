import { test } from "node:test";
import assert from "node:assert/strict";
import { Segmentador } from "../../web/segmentador_ausencia.js";
const marco = { centro: [0.5, 0.3], escala: 0.2 };
const c = (t, y) => ({ t, manos: [null, y === null ? null : Array.from({ length: 21 }, () => [0.5, 0.3 + 0.2 * y, 0])] });
test("un hueco de 150 ms no parte la seña y el reposo visible permite otra", () => {
  const seg = new Segmentador(), salidas = [];
  const pasar = (t, y) => { const r = seg.agregar(c(t, y), marco); if (r) salidas.push(r); };
  pasar(0, 0.2);
  for (let t = 20; t <= 160; t += 20) pasar(t, null);
  assert.equal(seg.enSena, true);
  pasar(180, 0.2);
  for (let t = 200; t <= 280; t += 20) pasar(t, 1.5);
  assert.equal(salidas.length, 1);
  pasar(300, 0.2);
  for (let t = 320; t <= 400; t += 20) pasar(t, 1.5);
  assert.equal(salidas.length, 2);
});
test("la ausencia sostenida sí cierra a distintas frecuencias y exige reloj válido", () => {
  for (const fps of [15, 30, 60]) {
    const seg = new Segmentador();
    seg.agregar(c(0, 0.2), marco);
    const salidas = Array.from({ length: fps }, (_, i) => seg.agregar(c((i + 1) * 1000 / fps, null), marco)).filter(Boolean);
    assert.equal(salidas.length, 1);
    assert.equal(seg.enSena, false);
  }
  const seg = new Segmentador();
  assert.throws(() => seg.agregar(c(NaN, null), marco), /tiempos/);
  seg.agregar(c(1, null), marco);
  assert.throws(() => seg.agregar(c(1, null), marco), /tiempos/);
});
