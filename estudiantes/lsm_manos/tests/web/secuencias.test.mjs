// Las features de secuencias y la GRU en JavaScript deben dar lo mismo que Python.
// Correr: node --test tests/web/   (también lo lanza pytest)

import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import { ASIGNACION, extraccionesDeSena, manosFiltradas, secuencia } from "../../web/secuencias.js";
import { adelanteExtracciones, adelanteGRU } from "../../web/gru.js";

const TOL = 1e-5;
const paridad = JSON.parse(readFileSync(new URL("../../web/fixtures/paridad_palabras.json", import.meta.url)));

// Tolerancia relativa: los cuadros viajan redondeados a 8 decimales y la normalización
// puede amplificar ese redondeo en valores grandes (las manos al azar de la prueba).
function cerca(obtenido, esperado, que) {
  assert.equal(obtenido.length, esperado.length, `${que}: longitud`);
  obtenido.forEach((v, i) => assert.ok(Math.abs(v - esperado[i]) < TOL * Math.max(1, Math.abs(esperado[i])),
    `${que}[${i}]: ${v} contra ${esperado[i]}`));
}

test("secuencias: misma entrada que Python", () => {
  paridad.casos.forEach((caso, n) => {
    const x = secuencia(caso.cuadros, caso.aspecto, caso.dominante, undefined, caso.respaldo, caso.asignacion);
    assert.equal(x.length, caso.x.length);
    x.forEach((fila, t) => cerca(fila, caso.x[t], `caso ${n}, t=${t}`));
  });
});

test("asignación (N14): la paridad cubre la híbrida con hombros y sin ellos", () => {
  const hibridas = paridad.casos.filter((caso) => caso.asignacion === "hibrida");
  assert.equal(hibridas.length, 2);
  const [conHombros, sinHombros] = hibridas.map((caso) => secuencia(caso.cuadros, caso.aspecto, null, undefined, null, "continuidad"));
  // Con hombros la copia se quita y la entrada cambia; sin hombros la híbrida es la continuidad.
  assert.ok(conHombros.flat().some((v, i) => Math.abs(v - hibridas[0].x.flat()[i]) > 1e-3));
  sinHombros.forEach((fila, t) => cerca(fila, hibridas[1].x[t], `sin hombros, t=${t}`));
});

test("asignación (N14): por omisión la continuidad de siempre, y una desconocida falla", () => {
  assert.equal(ASIGNACION, "continuidad");
  const caso = paridad.casos.find((c) => c.asignacion === "hibrida");
  assert.deepEqual(secuencia(caso.cuadros, caso.aspecto), secuencia(caso.cuadros, caso.aspecto, null, undefined, null, "continuidad"));
  assert.throws(() => secuencia(caso.cuadros, caso.aspecto, null, undefined, null, "otra"), /asignación desconocida/);
});

test("gru: mismas probabilidades que Python", () => {
  paridad.casos.forEach((caso, n) => {
    const { probabilidades } = adelanteGRU(paridad.modelo, caso.x);
    cerca(probabilidades, caso.probabilidades, `caso ${n}`);
  });
});

test("gru: con varias extracciones promedia como Python", () => {
  const xs = paridad.extracciones.casos.map((k) => paridad.casos[k].x);
  const { probabilidades } = adelanteExtracciones(paridad.modelo, xs);
  cerca(probabilidades, paridad.extracciones.probabilidades, "tres extracciones");
});

test("filtrada: mismas manos que conjunto.filtrada en Python", () => {
  const { manos, manos_recortes: recortes, filtrada } = paridad.filtrada;
  const obtenidas = manosFiltradas(manos, recortes);
  obtenidas.forEach((cuadro, f) => cuadro.forEach((mano, i) => {
    if (filtrada[f][i] === null) assert.equal(mano, null, `cuadro ${f}, mano ${i}`);
    else cerca(mano.flat(), filtrada[f][i].flat(), `cuadro ${f}, mano ${i}`);
  }));
});

test("extracciones de una seña sin recortes: las tres son la normal", () => {
  const cuadros = paridad.casos[0].cuadros;
  const [normal, recortes, filtrada] = extraccionesDeSena(cuadros);
  assert.deepEqual(normal, cuadros.map(({ cuerpo, manos }) => ({ cuerpo, manos })));
  assert.deepEqual(recortes, normal);
  assert.deepEqual(filtrada, normal);
});
