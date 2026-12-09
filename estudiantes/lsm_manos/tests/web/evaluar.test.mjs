import { test } from "node:test";
import assert from "node:assert/strict";
import { intento, resumen } from "../../web/evaluar.js";

const base = { alias: "p3", fase: "antes", luz: "buena", encuadre: "manos_y_torso",
  esperada: "comer", predicha: "dormir", noSe: false, opciones: "COMER, DORMIR",
  latencia: "350", nota: "" };

test("cuenta top-1, top-3 y abstenciones por intento", () => {
  const error = intento(base);
  const abstencion = intento({ ...base, noSe: true, predicha: "" });
  const acierto = intento({ ...base, predicha: "COMER" });
  assert.equal(error.top1, false);
  assert.equal(error.top3, true);
  assert.equal(abstencion.predicha, null);
  assert.equal(abstencion.top1, false);
  assert.deepEqual(resumen([error, abstencion, acierto]),
    { intentos: 3, top1: 1 / 3, top3: 1, noSe: 1 / 3 });
});

test("no admite intentos sin glosa o sin resultado", () => {
  assert.throws(() => intento({ ...base, esperada: "" }), /esperada/);
  assert.throws(() => intento({ ...base, predicha: "", opciones: "" }), /predicción/);
  assert.throws(() => intento({ ...base, latencia: "-2" }), /latencia/);
});

test("conserva desconocidos y valida la versión declarada sin confundir umbral cero con vacío", () => {
  assert.equal(intento(base).modelo, null);
  assert.equal(intento(base).adaptacionPrevia, null);
  assert.throws(() => intento({ ...base, modeloSha: "a".repeat(64) }), /SHA-256/);
  assert.throws(() => intento({ ...base, modeloSha: "a".repeat(64), modeloUmbral: "2" }), /umbral/);
  const r = intento({ ...base, modeloSha: "A".repeat(64), modeloUmbral: "0", adaptacionPrevia: "si" });
  assert.deepEqual(r.modelo, { sha256: "a".repeat(64), umbral_efectivo: 0 });
  assert.equal(r.adaptacionPrevia, true);
  assert.ok(Number.isFinite(Date.parse(r.registradoUtc)));
});
