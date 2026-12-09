import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { comparar, resumir } from "../../herramientas/comparar_b6.mjs";
import { Segmentador } from "../../web/segmentador.js";
const { modelo } = JSON.parse(readFileSync(new URL("../../web/fixtures/paridad_palabras.json", import.meta.url)));
test("B6 reproduce el mismo clip y conserva las referencias sin modificarlo", () => {
  const cuadros = [1.5, 1.5, 1.5, 0.8, 0.4, 0.1, 0, 0.2, 0.7, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5].map((y, i) => {
    const cuerpo = Array.from({ length: 33 }, () => [0.5, 0.5, 0, 1]);
    cuerpo[11] = [0.6, 0.3, 0, 1]; cuerpo[12] = [0.4, 0.3, 0, 1];
    return { t: i * 33, cuerpo, manos: [null, Array.from({ length: 21 }, (_, j) => [0.4 + j * 0.001, 0.3 + y * 0.2 - j * 0.004, 0])] };
  });
  const sesion = { tipo: "captura_b6", version: 1, alias: "p1", intentos: [{ esperadas: ["COMER"], aspecto: 1, cuadros }] };
  const copia = structuredClone(sesion);
  const [r] = comparar(sesion, modelo);
  assert.equal(r.anterior.salidas.length, 1);
  assert.equal(r.actual.salidas.length, 1);
  assert.ok(r.actual.salidas[0].t > r.anterior.salidas[0].t, "el cierre nuevo espera un cuadro más");
  assert.deepEqual(sesion, copia);
  assert.deepEqual(comparar(sesion, modelo), [r]);
});
test("B6 rechaza una captura vacía y la persona reservada", () => {
  assert.throws(() => comparar({ tipo: "captura_b6", version: 1, intentos: [] }, modelo));
  assert.throws(() => comparar({ tipo: "captura_b6", version: 1, alias: "p4", intentos: [{}] }, modelo), /reservada/);
});

test("el comparador ejecuta la clase de la revisión elegida para ambas reglas", () => {
  const reglas = [];
  class Revision extends Segmentador {
    constructor(regla) { super(regla); reglas.push(regla); }
  }
  const sesion = { tipo: "captura_b6", version: 1, alias: "p1", intentos: [{
    esperadas: ["COMER"], aspecto: 1, cuadros: [{ t: 0, cuerpo: null, manos: [null, null] }],
  }] };
  const [r] = comparar(sesion, modelo, Revision);
  assert.equal(reglas.length, 2);
  assert.equal(reglas[0].cuadrosParaTerminar, 4);
  assert.deepEqual(reglas[1], {});
  assert.deepEqual(r.actual.salidas, []);
});

test("el resumen penaliza omisiones, extras y abiertas sin confundir cantidad con acierto", () => {
  const uno = { salidas: [{ glosa: "COMER" }], pendiente_al_terminar: false };
  const cero = { salidas: [], pendiente_al_terminar: true };
  const dos = { salidas: [{ glosa: "COMER" }, { glosa: null }], pendiente_al_terminar: false };
  const r = resumir([
    { esperadas: ["COMER"], anterior: uno, actual: cero },
    { esperadas: ["DORMIR"], anterior: uno, actual: dos },
    { esperadas: ["COMER", "DORMIR"], anterior: dos, actual: uno },
  ]);
  assert.equal(r.anterior.secuencias_exactas, 1);
  assert.equal(r.anterior.costo_conteos, 0);
  assert.equal(r.actual.secuencias_exactas, 0);
  assert.equal(r.actual.costo_conteos, 4);
  assert.equal(r.actual.salidas_totales, 3);
});
