import { test } from "node:test";
import assert from "node:assert/strict";

import { Segmentador } from "../../web/segmentador.js";

const marco = { centro: [0.5, 0.3], escala: 0.2 };
// Una mano con la muñeca a la altura y (en anchos de hombro bajo los hombros).
const cuadro = (y) => ({ manos: [null, Array.from({ length: 21 }, () => [0.5, 0.3 + y * 0.2, 0])] });

test("corta una seña de reposo a reposo, con margen", () => {
  const seg = new Segmentador();
  const alturas = [1.5, 1.5, 1.5, 1.5, 0.9, 0.5, 0.2, 0.0, 0.3, 0.8, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5];
  const senas = alturas.map((y) => seg.agregar(cuadro(y), marco)).filter(Boolean);
  assert.equal(senas.length, 1);
  const ys = senas[0].map((c) => (c.manos[1][0][1] - 0.3) / 0.2);
  assert.ok(ys.includes(0), "incluye el punto más alto");
  assert.ok(Math.abs(ys[0] - 1.5) < 1e-9 && Math.abs(ys.at(-1) - 1.5) < 1e-9, "empieza y termina en reposo");
});

test("un temblor cerca del umbral no corta la seña", () => {
  const seg = new Segmentador();
  const alturas = [1.5, 1.5, 0.5, 0.4, 1.15, 1.2, 1.15, 0.3, 1.5, 1.5, 1.5, 1.5, 1.5];
  const senas = alturas.map((y) => seg.agregar(cuadro(y), marco)).filter(Boolean);
  assert.equal(senas.length, 1);
});

test("un gesto breve que sube claramente inicia en un cuadro", () => {
  const seg = new Segmentador();
  const senas = [1.5, 1.5, 0.1, 1.5, 1.5, 1.5, 1.5, 1.5].map((y) => seg.agregar(cuadro(y), marco)).filter(Boolean);
  assert.equal(senas.length, 1);
  assert.ok(senas[0].some((c) => Math.abs((c.manos[1][0][1] - 0.3) / 0.2 - 0.1) < 1e-9));
});

test("un cuadro aislado cerca de la línea de inicio sigue siendo reposo", () => {
  const seg = new Segmentador();
  for (const y of [1.5, 1.0, 1.5, 1.0, 1.5, 1.5, 1.5]) {
    assert.equal(seg.agregar(cuadro(y), marco), null);
  }
});

test("el inicio fuerte configurable filtra un cuadro espurio y acepta dos cercanos", () => {
  const regla = { cuadrosFuertes: 2 };
  const aislado = new Segmentador(regla);
  for (const y of [1.5, 0.1, 1.5, 1.5, 1.5]) assert.equal(aislado.agregar(cuadro(y), marco), null);
  const repetido = new Segmentador(regla);
  const salidas = [1.5, 0.1, 0.2, 1.5, 1.5, 1.5, 1.5, 1.5]
    .map((y) => repetido.agregar(cuadro(y), marco)).filter(Boolean);
  assert.equal(salidas.length, 1);
});

test("sin manos a la vista no hay seña", () => {
  const seg = new Segmentador();
  for (let i = 0; i < 20; i++) assert.equal(seg.agregar({ manos: [null, null] }, marco), null);
  assert.equal(seg.enSena, false);
});

test("distingue una seña cortada por tiempo de una que terminó en reposo", () => {
  const seg = new Segmentador();
  const bien = [1.5, 1.5, 0.5, 0.2, 1.5, 1.5, 1.5, 1.5, 1.5].map((y) => seg.agregar(cuadro(y), marco)).filter(Boolean);
  assert.equal(bien.length, 1);
  assert.equal(seg.cortadaPorTiempo, false);
  // Una mano que nunca baja del nivel de los hombros: solo el límite de 150 cuadros la corta.
  const cortadas = Array.from({ length: 200 }, () => seg.agregar(cuadro(0.2), marco)).filter(Boolean);
  assert.equal(cortadas.length, 1);
  assert.equal(cortadas[0].length, 150);
  assert.equal(seg.cortadaPorTiempo, true);
});

test("dos señas con reposo intermedio producen dos cortes", () => {
  const seg = new Segmentador();
  const alturas = [1.5, 1.5, 0.2, 0.3, 1.5, 1.5, 1.5, 1.5, 1.5,
    0.2, 0.3, 1.5, 1.5, 1.5, 1.5, 1.5];
  const senas = alturas.map((y) => seg.agregar(cuadro(y), marco)).filter(Boolean);
  assert.equal(senas.length, 2);
  assert.ok(senas.every((sena) => sena.some((c) => c.manos[1][0][1] < 0.4)));
});

test("tras MAXIMO la cola espera reposo completo antes de aceptar otra seña", () => {
  const seg = new Segmentador();
  const cortes = [];
  const pasar = (y) => { const sena = seg.agregar(cuadro(y), marco); if (sena) cortes.push(sena); };
  for (let i = 0; i < 300; i++) pasar(0.2);
  assert.equal(cortes.length, 1, "la mano todavía arriba no produce una segunda seña");
  assert.equal(seg.cortadaPorTiempo, true);
  assert.equal(seg.enSena, false);
  for (let i = 0; i < 4; i++) pasar(1.5);
  pasar(0.2); // un reposo incompleto no libera la espera
  for (let i = 0; i < 180; i++) pasar(0.2);
  assert.equal(cortes.length, 1);
  for (let i = 0; i < 5; i++) pasar(1.5);
  for (const y of [0.2, 0.3, 1.5, 1.5, 1.5, 1.5, 1.5]) pasar(y);
  assert.equal(cortes.length, 2, "una seña nueva sí entra después del reposo");
  assert.equal(seg.cortadaPorTiempo, false);
});
