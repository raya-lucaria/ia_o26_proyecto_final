import { test } from "node:test";
import assert from "node:assert/strict";

import { leerGlosas, normalizarGlosa } from "../../web/lista_glosas.js";

const vocabulario = new Set(["MAMA", "BAÑO", "DORMIR", "COMER", "BUENOS-DIAS"]);

test("tolera minúsculas, comas y acentos, pero conserva la Ñ", () => {
  assert.equal(normalizarGlosa("Mamá,"), "MAMA");
  assert.equal(normalizarGlosa("baño"), "BAÑO");
  const { validas, desconocidas } = leerGlosas("dormir, comer;mamá\nbaño  buenos-días", vocabulario);
  assert.deepEqual(validas, ["DORMIR", "COMER", "MAMA", "BAÑO", "BUENOS-DIAS"]);
  assert.deepEqual(desconocidas, []);
});

test("separa lo que no está en el vocabulario y no repite glosas", () => {
  const { validas, desconocidas } = leerGlosas("dormir buenos dias dormir gato", vocabulario);
  assert.deepEqual(validas, ["DORMIR"]);
  assert.deepEqual(desconocidas, ["BUENOS", "DIAS", "GATO"]);
});
