import { test } from "node:test";
import assert from "node:assert/strict";
import { inspeccionar } from "../../herramientas/inspeccionar_b6.mjs";
import { Segmentador as Ausencia } from "../../web/segmentador_ausencia.js";

const cuerpo = Array.from({ length: 33 }, () => [0.5, 0.3, 0, 1]);
cuerpo[11] = [0.6, 0.3, 0, 1]; cuerpo[12] = [0.4, 0.3, 0, 1];
const mano = Array.from({ length: 21 }, (_, j) => [0.4 + 0.001 * j, 0.3 - 0.004 * j, 0]);
const entrada = () => ({ aspecto: 1, cuadros: Array.from({ length: 14 }, (_, i) => ({
  t: 1000 + i * 25, cuerpo, manos: [null, i === 0 || i === 2 ? mano : null] })) });

test("explica la cola abierta sin convertir la detección aislada en una verdad anotada", () => {
  const i = entrada(), copia = structuredClone(i);
  const r = inspeccionar(i, Ausencia);
  assert.equal(r.inicios[0].cuadro, 1);
  assert.equal(r.inicios[0].cuadros_con_mano_consecutivos_desde_inicio, 1);
  assert.equal(r.final.pendiente, true);
  assert.equal(r.final.ausencia_consecutiva_ms, 250);
  assert.equal(r.final.reposo_contado, 3);
  assert.equal(r.final.cuadros_de_reposo_faltantes_si_continua, 2);
  assert.equal(r.cortes.length, 0, "no añade cuadros ni vacía la cola al terminar");
  assert.equal(inspeccionar(i).final.pendiente, false);
  assert.deepEqual(i, copia);
});
test("rechaza una captura sin cuadros y relojes ausentes o repetidos", () => {
  assert.throws(() => inspeccionar({ aspecto: 1, cuadros: [] }), /vacío/);
  for (const valor of [NaN, 1000]) {
    const i = entrada(); i.cuadros[1].t = valor;
    assert.throws(() => inspeccionar(i), /Tiempos/);
  }
});
