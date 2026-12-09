import { test } from "node:test";
import assert from "node:assert/strict";
import { respuesta, resumen } from "../../web/evaluar_avatar.js";

const base = { alias: "a1", tipo: "glosa", esperada: "comer", entendida: "COMER",
  naturalidad: "4", comentario: "" };

test("calcula comprensión y naturalidad por tipo de clip", () => {
  const filas = [respuesta(base), respuesta({ ...base, entendida: "", naturalidad: "2" }),
    respuesta({ ...base, tipo: "deletreo", naturalidad: "5" })];
  assert.equal(filas[0].acierto, true);
  assert.equal(filas[1].entendida, null);
  assert.deepEqual(resumen(filas), {
    glosa: { respuestas: 2, comprension: 0.5, naturalidadMedia: 3 },
    deletreo: { respuestas: 1, comprension: 1, naturalidadMedia: 5 },
  });
});

test("exige naturalidad y una glosa esperada", () => {
  assert.throws(() => respuesta({ ...base, naturalidad: "" }), /naturalidad/);
  assert.throws(() => respuesta({ ...base, esperada: "" }), /esperada/);
});
