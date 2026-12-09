import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { evaluar } from "../../herramientas/resumir_ensayos_b6.mjs";
const leer = (n) => JSON.parse(readFileSync(new URL(`../../resultados/${n}_20261209.json`, import.meta.url)));
const base = leer("b6_p1_p9_actual"), ausencia = leer("b6_p1_ausencia_experimental");
test("la mejora de costo real no oculta el empeoramiento de los intentos abiertos", () => {
  const r = evaluar(base, ausencia);
  assert.equal(r.diferencia.costo_conteos, -12);
  assert.equal(r.diferencia.extras_individuales, -11);
  assert.equal(r.pasa_regla_conteos, false);
  assert.deepEqual(r.motivos, ["Aumenta abiertas"]);
  assert.equal(evaluar(base, leer("b6_p1_pose_experimental")).pasa_regla_conteos, false);
});
test("no mezcla otra captura ni modelo y rechaza conteos incompletos o adulterados", () => {
  for (const k of ["modelo_sha256", "captura_sha256"]) {
    const otro = structuredClone(ausencia); otro[k] = "0".repeat(64);
    assert.throws(() => evaluar(base, otro), /No comparar/);
  }
  const otro = structuredClone(ausencia); otro.resumen.actual.costo_conteos = 0;
  assert.throws(() => evaluar(base, otro), /incoherentes/);
  delete otro.resumen.actual.abiertas;
  assert.throws(() => evaluar(base, otro), /ausentes/);
});
