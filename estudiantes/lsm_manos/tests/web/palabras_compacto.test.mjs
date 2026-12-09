// palabras.json con los pesos en float16 (docs/FORMATOS.md): la página lo decodifica a los
// mismos números que Python (lsm/palabras/pagina.py) y da las mismas probabilidades.
// Correr: node --test tests/web/   (también lo lanza pytest)

import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";

import { adelanteGRU, descompactar } from "../../web/gru.js";

const TOL = 1e-5;
const paridad = JSON.parse(readFileSync(new URL("../../web/fixtures/paridad_palabras.json", import.meta.url)));
const REAL = new URL("../../modelos/palabras.json", import.meta.url);
const REAL_EN_LISTAS = new URL("../../modelos/palabras_listas.json", import.meta.url);

test("compacto: mismas probabilidades que Python", () => {
  const modelo = descompactar(paridad.compacto.modelo);
  paridad.casos.forEach((caso, n) => {
    const { probabilidades } = adelanteGRU(modelo, caso.x);
    probabilidades.forEach((p, k) => assert.ok(Math.abs(p - paridad.compacto.probabilidades[n][k]) < TOL,
      `caso ${n}, glosa ${k}: ${p} contra ${paridad.compacto.probabilidades[n][k]}`));
  });
});

test("compacto: cada peso queda a menos de un paso de float16 del original", () => {
  const compacto = descompactar(paridad.compacto.modelo);
  const pares = [[compacto.params.V, paridad.modelo.params.V], [compacto.grus[0].params.U_h, paridad.modelo.grus[0].params.U_h]];
  for (const [obtenida, original] of pares) {
    assert.equal(obtenida.length, original.length);
    obtenida.forEach((fila, i) => fila.forEach((w, j) =>
      assert.ok(Math.abs(w - original[i][j]) <= 2 ** -11 * Math.abs(original[i][j]) + 2 ** -24, `[${i}][${j}]`)));
  }
  assert.deepEqual(compacto.params.c, paridad.modelo.params.c);
  assert.equal(compacto.pesos, undefined);
});

test("descompactar deja igual un modelo con los pesos en listas", () => {
  assert.equal(descompactar(paridad.modelo), paridad.modelo);
});

test("descompactar rechaza un formato que no conoce", () => {
  assert.throws(() => descompactar({ ...paridad.compacto.modelo, pesos: "int4" }), /formato de pesos desconocido/);
});

const sinModeloReal = !existsSync(REAL) && "no hay modelos/palabras.json";

test("el palabras.json real se decodifica y predice como el de listas", { skip: sinModeloReal }, () => {
  const modelo = descompactar(JSON.parse(readFileSync(REAL)));
  assert.equal(modelo.params.V.length, modelo.glosas.length);
  const { probabilidades } = adelanteGRU(modelo, paridad.casos[0].x);
  assert.ok(Math.abs(probabilidades.reduce((a, b) => a + b, 0) - 1) < 1e-9);
  if (!existsSync(REAL_EN_LISTAS)) return;
  const enListas = adelanteGRU(JSON.parse(readFileSync(REAL_EN_LISTAS)), paridad.casos[0].x).probabilidades;
  const mejor = (p) => p.indexOf(Math.max(...p));
  assert.equal(mejor(probabilidades), mejor(enListas));
  probabilidades.forEach((p, k) => assert.ok(Math.abs(p - enListas[k]) < 1e-3, `glosa ${k}`));
});

test("decodifica float16 y deja intacto un modelo en listas", () => {
  const bytes = new Uint8Array([0x00, 0x3c, 0x00, 0xc0]); // 1, -2 en little endian
  const matriz = { forma: [1, 2], float16: Buffer.from(bytes).toString("base64") };
  const modelo = { pesos: "float16", grus: [{ params: { W_z: matriz } }], tcns: [],
    params: { V: matriz, c: [0, 1] } };
  const abierto = descompactar(modelo);
  assert.deepEqual(abierto.params.V, [[1, -2]]);
  assert.deepEqual(abierto.grus[0].params.W_z, [[1, -2]]);
  assert.deepEqual(abierto.params.c, [0, 1]);
  assert.equal(descompactar(abierto), abierto);
});

test("rechaza una matriz incompleta", () => {
  assert.throws(() => descompactar({ pesos: "float16", grus: [], tcns: [],
    params: { V: { forma: [2, 2], float16: "AA==" } } }), /truncada/);
});
