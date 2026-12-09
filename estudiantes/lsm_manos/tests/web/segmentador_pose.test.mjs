import { test } from "node:test";
import assert from "node:assert/strict";
import { Segmentador } from "../../web/segmentador_pose.js";

const marco = { centro: [0.5, 0.3], escala: 0.2 };
const cuadro = (manoY, poseY, vis = 1) => {
  const cuerpo = Array.from({ length: 33 }, () => [0.5, 0.7, 0, 1]);
  cuerpo[16] = [0.5, 0.3 + poseY * 0.2, 0, vis];
  return { cuerpo, manos: [null, manoY === null ? null : Array.from({ length: 21 }, () => [0.5, 0.3 + manoY * 0.2, 0])] };
};
test("perder la mano con la muñeca arriba no parte la seña ni inventa puntos", () => {
  const seg = new Segmentador(), salidas = [];
  const pasar = (c) => { const r = seg.agregar(c, marco); if (r) salidas.push(r); };
  pasar(cuadro(0.2, 0.2));
  const perdida = cuadro(null, 0.2), copia = structuredClone(perdida);
  for (let i = 0; i < 8; i++) pasar(perdida);
  assert.equal(seg.enSena, true);
  pasar(cuadro(0.3, 0.3));
  for (let i = 0; i < 5; i++) pasar(cuadro(null, 1.5));
  assert.equal(salidas.length, 1);
  assert.ok(salidas[0].some((c) => c.manos.every((m) => m === null)));
  assert.deepEqual(perdida, copia);
});
test("Pose sola no inicia y una muñeca poco fiable no veta el cierre", () => {
  const seg = new Segmentador();
  for (let i = 0; i < 12; i++) assert.equal(seg.agregar(cuadro(null, 0.2), marco), null);
  assert.equal(seg.enSena, false);
  seg.agregar(cuadro(0.2, 0.2), marco);
  const salidas = Array.from({ length: 5 }, () => seg.agregar(cuadro(null, 0.2, 0.49), marco)).filter(Boolean);
  assert.equal(salidas.length, 1);
});
test("B11 no se rearma por manos perdidas con Pose arriba y admite la siguiente seña", () => {
  const seg = new Segmentador();
  const cortes = Array.from({ length: 180 }, () => seg.agregar(cuadro(0.2, 0.2), marco)).filter(Boolean);
  assert.equal(cortes.length, 1);
  for (let i = 0; i < 8; i++) seg.agregar(cuadro(null, 0.2), marco);
  assert.equal(seg.esperarReposo, true);
  for (let i = 0; i < 5; i++) seg.agregar(cuadro(null, 1.5), marco);
  assert.equal(seg.esperarReposo, false);
  seg.agregar(cuadro(0.2, 0.2), marco);
  const nueva = Array.from({ length: 5 }, () => seg.agregar(cuadro(1.5, 1.5), marco)).filter(Boolean);
  assert.equal(nueva.length, 1);
});

test("el veto usa ambos brazos, descarta muñecas fuera de imagen y respeta una mano vista", () => {
  const seg = new Segmentador();
  const c = cuadro(null, 1.5);
  c.cuerpo[15] = [0.5, 0.3, 0, 1];
  assert.equal(seg.enReposo(c, marco, [Infinity, Infinity]), false);
  c.cuerpo[15][0] = 1.1;
  assert.equal(seg.enReposo(c, marco, [Infinity, Infinity]), true);
  c.cuerpo[15] = [0.5, 0.3, 0, NaN];
  assert.equal(seg.enReposo(c, marco, [Infinity, Infinity]), true);
  const vista = cuadro(1.5, 0.2);
  assert.equal(seg.enReposo(vista, marco, [Infinity, 1.5]), true);
});
