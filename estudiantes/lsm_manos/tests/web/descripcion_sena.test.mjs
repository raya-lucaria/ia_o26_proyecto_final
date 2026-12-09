import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import { creditoDeOrigen, dedosExtendidos, describirSena, letraParecida } from "../../web/descripcion_sena.js";

const prueba = JSON.parse(readFileSync(new URL("../../web/fixtures/animaciones_prueba.json", import.meta.url)));
const CUERPO = [0, 2, 5, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 23, 24];

/** Mano de 21 puntos con la muñeca en `muneca`; `estirados[i]` para índice…meñique. */
function mano(muneca, estirados) {
  const puntos = [[0, 0, 0], [-0.03, 0.02, 0], [-0.05, 0.04, 0], [-0.06, 0.06, 0], [-0.065, 0.08, 0]];
  estirados.forEach((estirado, i) => {
    const x = -0.03 + 0.02 * i;
    puntos.push([x, 0.09, 0], ...(estirado
      ? [[x, 0.13, 0], [x, 0.16, 0], [x, 0.19, 0]]
      : [[x, 0.11, 0.02], [x, 0.09, 0.04], [x, 0.07, 0.03]]));
  });
  return puntos.map((p) => p.map((v, k) => v + muneca[k]));
}

/** Clip con la muñeca derecha en cada posición de `ruta` y la izquierda colgando. */
function clip(ruta, estirados, origen = "uaemex-04/04023") {
  const cuerpo = (muneca) => CUERPO.map((mp) => ({
    0: [0, 0.21, 0.1], 9: [0.02, 0.16, 0.08], 10: [-0.02, 0.16, 0.08],
    11: [0.18, 0, 0], 12: [-0.18, 0, 0], 15: [0.2, -0.5, 0], 16: muneca,
  })[mp] ?? [0, 0, 0]);
  return { origen, cuadros: ruta.map((m) => ({ cuerpo: cuerpo(m), manos: [null, mano(m, estirados)] })) };
}

const reposo = [-0.2, -0.5, 0];
const subir = (destino) => [0.25, 0.5, 0.75].map((t) => destino.map((v, k) => reposo[k] + t * (v - reposo[k])));

test("cuenta los dedos estirados", () => {
  assert.deepEqual(dedosExtendidos(mano([0, 0, 0], [true, true, false, false])), ["índice", "medio"]);
  assert.deepEqual(dedosExtendidos(mano([0, 0, 0], [false, false, false, false])), []);
});

test("nombra la letra parecida solo si de verdad se parece", () => {
  const letras = { A: prueba.letras.A, B: prueba.letras.B };
  assert.equal(letraParecida(prueba.letras.A.mano, letras), "A");
  assert.equal(letraParecida(prueba.letras.B.mano, letras), "B");
  const [muneca] = prueba.letras.B.mano;
  const dedosLarguisimos = prueba.letras.B.mano.map((p, i) => (i % 4 === 0 && i > 0 ? p.map((v, k) => muneca[k] + 3 * (v - muneca[k])) : p));
  assert.equal(letraParecida(dedosLarguisimos, letras), null);
});

test("una mano quieta frente a la cara: lugar, forma y sin movimiento propio", () => {
  const cara = [-0.05, 0.12, 0.2];
  const d = describirSena(clip([reposo, ...subir(cara), ...Array(8).fill(cara), ...subir(cara).reverse(), reposo],
    [true, false, false, false]), { cuerpoIndices: CUERPO });
  assert.equal(d.manos, "Con una sola mano: la dominante.");
  assert.equal(d.forma, "Solo el índice estirado.");
  assert.equal(d.lugar, "Frente a la cara.");
  assert.match(d.movimiento, /^Casi sin movimiento/);
  assert.equal(d.letra, null);
});

test("un movimiento de lado a lado repetido y hacia el costado", () => {
  const lados = [-0.3, -0.12, -0.3, -0.12, -0.3, -0.12, -0.3].map((x) => [x, -0.2, 0.2]);
  const d = describirSena(clip(lados, [true, true, true, true]), { cuerpoIndices: CUERPO });
  assert.equal(d.forma, "Mano extendida, con los dedos estirados.");
  assert.match(d.movimiento, /repetido, de ida y vuelta \(hacia afuera y hacia adentro\)/);
  assert.equal(d.lugar, "Frente al pecho, hacia el costado.");
});

test("un movimiento hacia arriba dice de dónde a dónde va (solo cerca de la altura máxima)", () => {
  const ruta = [-0.2, -0.15, -0.1, -0.05, 0, 0.05, 0.1].map((y) => [-0.05, y, 0.2]);
  const d = describirSena(clip(ruta, [false, false, false, false]), { cuerpoIndices: CUERPO });
  assert.equal(d.movimiento, "Movimiento corto hacia arriba.");
  assert.equal(d.lugar, "Empieza frente al cuello y termina frente a la cara.");
  assert.equal(d.forma, "Dedos cerrados.");
});

test("el crédito nombra el dataset y su licencia", () => {
  assert.match(creditoDeOrigen("uaemex-03/03181"), /UAEMex.*CC BY 4\.0.*persona 03/);
  assert.match(creditoDeOrigen("iteso-0/Abrir/1"), /ITESO-MX-100.*CC BY 4\.0\)\.$/);
});

test("los clips sintéticos de prueba se pueden describir sin errores", () => {
  for (const c of Object.values(prueba.glosas)) {
    const d = describirSena(c, { cuerpoIndices: prueba.cuerpo_indices, letras: prueba.letras });
    for (const campo of ["manos", "forma", "lugar", "movimiento", "credito"]) assert.ok(d[campo].length > 0);
  }
});
