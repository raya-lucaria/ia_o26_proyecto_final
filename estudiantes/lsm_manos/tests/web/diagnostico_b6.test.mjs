import { test } from "node:test";
import assert from "node:assert/strict";
import { diagnosticar } from "../../herramientas/diagnosticar_b6.mjs";
import { Segmentador as Ausencia } from "../../web/segmentador_ausencia.js";

const cuerpo = Array.from({ length: 33 }, () => [0.5, 0.3, 0, 1]);
cuerpo[11] = [0.6, 0.3, 0, 1]; cuerpo[12] = [0.4, 0.3, 0, 1];
const mano = Array.from({ length: 21 }, (_, j) => [0.4 + 0.001 * j, 0.3 - 0.004 * j, 0]);

// manoArriba(i) dice si en el cuadro i se ve la mano levantada; si no, no hay manos.
function intento(cuadros, manoArriba) {
  return { aspecto: 1, cuadros: Array.from({ length: cuadros }, (_, i) => ({ t: i * 20, cuerpo,
    manos: [null, manoArriba(i) ? mano : null] })) };
}

test("distingue el límite de cuadros del cierre sin manos y no modifica la captura", () => {
  // Una seña larga que llega al máximo, una pausa sin manos y una seña nueva que cierra sin manos.
  const entrada = intento(260, (i) => i < 180 || (i >= 200 && i < 240));
  const copia = structuredClone(entrada);
  const r = diagnosticar(entrada);
  assert.equal(r.cortes.length, 2);
  assert.equal(r.cortes[0].motivo, "maximo_cuadros");
  assert.equal(r.cortes[0].cuadros_clip, 150);
  assert.equal(r.cortes[1].motivo, "reposo");
  assert.equal(r.cortes[1].cierre_sin_manos, true);
  assert.equal(r.pendiente_al_terminar, false);
  assert.deepEqual(entrada, copia);
});

test("tras el corte por máximo, la mano que sigue arriba no abre otra seña (B11)", () => {
  const r = diagnosticar(intento(190, (i) => i < 180));
  assert.equal(r.cortes.length, 1);
  assert.equal(r.cortes[0].motivo, "maximo_cuadros");
  assert.equal(r.pendiente_al_terminar, false);
});

test("el diagnóstico usa la clase elegida y cuenta el reposo vetado sin modificar puntos", () => {
  const entrada = intento(80, (i) => i < 20 || (i >= 28 && i < 55));
  const copia = structuredClone(entrada);
  assert.equal(diagnosticar(entrada).cortes.length, 2);
  const r = diagnosticar(entrada, {}, Ausencia);
  assert.equal(r.cortes.length, 1);
  assert.ok(r.cuadros_reposo_vetado >= 8);
  assert.equal(r.pendiente_al_terminar, false);
  assert.deepEqual(entrada, copia);
});
