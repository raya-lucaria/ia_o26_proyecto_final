import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import { TraductorEnVivo } from "../../web/en_vivo.js";
import { asignarManos, buscarRecortes, decisionRecortes, decisionRecortesAnterior,
  enAlgunBrazo, faltaManoVisible, manosEnRecortes, sinManosFantasma } from "../../web/manos.js";

const paridad = JSON.parse(readFileSync(new URL("../../web/fixtures/paridad_palabras.json", import.meta.url)));
const mano = (x, y) => Array.from({ length: 21 }, (_, i) => [x + 0.001 * i, y - 0.004 * i, 0]);

function cuerpo(munecaIzq, munecaDer) {
  const c = Array.from({ length: 33 }, () => [0.5, 0.5, 0, 1]);
  c[11] = [0.6, 0.3, 0, 1]; // hombro izquierdo de la persona: a la derecha de la imagen
  c[12] = [0.4, 0.3, 0, 1];
  c[15] = [...munecaIzq, 0, 1];
  c[16] = [...munecaDer, 0, 1];
  return c;
}

test("cada mano va al brazo con la muñeca más cercana", () => {
  const c = cuerpo([0.65, 0.6], [0.35, 0.6]);
  const [izq, der] = asignarManos([mano(0.36, 0.6), mano(0.64, 0.6)], c);
  assert.equal(der[0][0], 0.36);
  assert.equal(izq[0][0], 0.64);
});

test("sin cuerpo, una mano a la izquierda de la imagen es del brazo derecho", () => {
  const [izq, der] = asignarManos([mano(0.3, 0.5)], null);
  assert.equal(izq, null);
  assert.equal(der[0][0], 0.3);
});

test("una seña completa produce una glosa o un «no sé» con 3 opciones", () => {
  const traductor = new TraductorEnVivo(paridad.modelo, null, { umbral: 0.99 });
  const alturas = [1.5, 1.5, 1.5, 0.8, 0.4, 0.1, 0.0, 0.2, 0.7, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5];
  const eventos = alturas
    .map((y) => {
      const m = mano(0.4, 0.3 + y * 0.2);
      return traductor.agregar({ cuerpo: cuerpo([0.6, 0.6], [0.4, 0.3 + y * 0.2]), manos: [null, m] }, 1);
    })
    .filter(Boolean);
  assert.equal(eventos.length, 1);
  assert.equal(eventos[0].tipo, "no_se"); // con umbral 0.99 y una red al azar
  assert.equal(eventos[0].opciones.length, 3);
  assert.equal(eventos[0].resumen.length, paridad.modelo.params.V[0].length);
});

test("el deletreo solo sale si la persona lo pide; si no, la seña quieta va a la red de palabras", () => {
  const { red, features } = JSON.parse(readFileSync(new URL("../../web/fixtures/paridad.json", import.meta.url)));
  // Una red de letras que siempre ve una «A» segura: la peor situación para una seña de palabra quieta.
  const letras = { ...red, features, anchos: [red.anchos[0], 2], activaciones: ["softmax"], letras: ["A", "B"],
    W: [[Array(red.anchos[0]).fill(0), Array(red.anchos[0]).fill(0)]], b: [[10, 0]] };
  const alturas = [1.5, 1.5, 1.5, 0.8, 0.4, ...Array(12).fill(0.1), 0.7, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5];
  const eventos = (pedido) => {
    const traductor = new TraductorEnVivo(paridad.modelo, letras, { umbral: 0.99 });
    traductor.deletreoPedido = pedido;
    return alturas.map((y) => traductor.agregar(
      { cuerpo: cuerpo([0.6, 0.6], [0.4, 0.3 + y * 0.2]), manos: [null, mano(0.4, 0.3 + y * 0.2)] }, 1)).filter(Boolean);
  };
  assert.deepEqual(eventos(false).map((e) => e.tipo), ["no_se"]);
  assert.deepEqual(eventos(true).map((e) => e.tipo), ["letra"]);
});

test("el umbral guardado en palabras.json llega al traductor y permite override explícito", () => {
  const modelo = { ...paridad.modelo, umbral: 0.3 };
  assert.equal(new TraductorEnVivo(modelo, null).umbral, 0.3);
  assert.equal(new TraductorEnVivo(modelo, null, { umbral: 0.7 }).umbral, 0.7);
});

test("recortes: las manos nuevas pasan a la imagen completa, sin repetir ni pasar de dos", () => {
  const llamadas = [];
  // Un detector falso que en cada recorte ve una mano en el centro del recorte.
  const detectar = (x0, y0, lado) => {
    llamadas.push([x0, y0, lado]);
    return [mano(0.5, 0.5)];
  };
  const ya = [mano(0.9, 0.9)];
  const nuevas = manosEnRecortes(detectar, 640, 480, ya);
  assert.deepEqual(llamadas.map(([x0, y0]) => [x0, y0]), [[0, 0], [0, 160], [160, 0], [160, 160], [320, 0], [320, 160]]);
  assert.ok(llamadas.every(([, , lado]) => lado === 320));
  assert.equal(nuevas.length, 1); // ya había una: solo cabe otra
  assert.deepEqual(nuevas[0][0], [(0.5 * 320) / 640, (0.5 * 320) / 480, 0]);
});

test("recortes: una mano a menos de 0.08 de otra ya hallada es la misma", () => {
  const ya = [mano(0.25, 160 / 480 + 0.01)];
  const nuevas = manosEnRecortes(() => [mano(0.5, 0.5)], 640, 480, ya);
  assert.equal(nuevas.length, 1);
  assert.notDeepEqual(nuevas[0][0].slice(0, 2), [0.25, 160 / 480]);
});

test("recortes: solo se buscan si falta una mano cuya muñeca se ve", () => {
  const c = cuerpo([0.65, 0.6], [0.35, 1.3]); // la muñeca derecha queda abajo, fuera de la imagen
  assert.equal(faltaManoVisible([mano(0.64, 0.6), null], c), false);
  assert.equal(faltaManoVisible([null, mano(0.36, 0.6)], c), true);
  assert.equal(faltaManoVisible([mano(0.64, 0.6), mano(0.36, 0.6)], c), false);
  assert.equal(faltaManoVisible([null, null], null), true);
});

test("recortes: evita búsquedas en reposo estable y las conserva al iniciar y durante la seña", () => {
  const c = cuerpo([0.65, 0.3], [0.35, 0.9]);
  assert.equal(buscarRecortes({ manos: [mano(0.64, 0.6), null], cuerpo: c }, false, 4 / 3), false);
  assert.equal(buscarRecortes({ manos: [null, mano(0.36, 0.6)], cuerpo: c }, false, 4 / 3), true);
  assert.equal(buscarRecortes({ manos: [mano(0.64, 0.6), null], cuerpo: c }, true, 4 / 3), true);
});

test("recortes: explica la decisión para medir ahorro y condiciones de seguridad", () => {
  const reposo = { manos: [mano(0.64, 0.6), null], cuerpo: cuerpo([0.65, 0.3], [0.35, 0.9]) };
  assert.deepEqual(decisionRecortes(reposo, false, 4 / 3), { buscar: false, motivo: "mano-en-reposo" });
  assert.deepEqual(decisionRecortes(reposo, true, 4 / 3), { buscar: true, motivo: "sena-activa" });
  assert.deepEqual(decisionRecortesAnterior(reposo), { buscar: true, motivo: "mano-visible-faltante" });
  assert.deepEqual(decisionRecortes({ ...reposo, cuerpo: null }, false, 4 / 3), { buscar: true, motivo: "sin-cuerpo" });
});

test("el centro de respaldo solo se toma de hombros creíbles, no de una ventana vacía", () => {
  const traductor = new TraductorEnVivo(paridad.modelo, null);
  traductor.agregar({ cuerpo: null, manos: [null, null] }, 1); // sin nadie: la estimación sería [0.5, 0.5]
  traductor.agregar({ cuerpo: null, manos: [null, mano(0.4, 0.8)] }, 1);
  assert.equal(traductor.centro, null);
  // Palma de 0.037 → escala 0.15: hombros a 0.2 (1.3 escalas) son creíbles (de 0.6 a 1.6).
  traductor.agregar({ cuerpo: cuerpo([0.6, 0.6], [0.4, 0.8]), manos: [null, mano(0.4, 0.8)] }, 1);
  assert.deepEqual(traductor.centro, [0.5, 0.3]);
});

test("avisa cuando no hay hombros creíbles, como al sentarse con la mano junto a la cámara", () => {
  const traductor = new TraductorEnVivo(paridad.modelo, null);
  // Solo la mano levantada: sin hombros, la página la tomaría por la mano en reposo.
  traductor.agregar({ cuerpo: null, manos: [null, mano(0.4, 0.5)] }, 1);
  assert.equal(traductor.faltanHombros, true);
  traductor.agregar({ cuerpo: cuerpo([0.6, 0.6], [0.4, 0.8]), manos: [null, mano(0.4, 0.8)] }, 1);
  assert.equal(traductor.faltanHombros, false);
});

test("sin manos a la vista o con un centro bueno ya guardado, no avisa", () => {
  const traductor = new TraductorEnVivo(paridad.modelo, null);
  // Manos fuera de cuadro: la escala no se mide y los hombros no son creíbles, pero es reposo normal.
  traductor.agregar({ cuerpo: cuerpo([0.6, 0.9], [0.4, 0.9]), manos: [null, null] }, 1);
  assert.equal(traductor.faltanHombros, false);
  traductor.agregar({ cuerpo: cuerpo([0.6, 0.6], [0.4, 0.8]), manos: [null, mano(0.4, 0.8)] }, 1);
  assert.deepEqual(traductor.centro, [0.5, 0.3]);
  for (let i = 0; i < 100; i++) traductor.agregar({ cuerpo: null, manos: [null, mano(0.4, 0.5)] }, 1);
  assert.equal(traductor.faltanHombros, false);
});

test("una «mano» lejos de las dos muñecas del cuerpo (la cara) se descarta", () => {
  const c = cuerpo([0.62, 0.75], [0.4, 0.45]); // brazo derecho arriba, izquierdo en reposo
  const real = mano(0.4, 0.45);
  const cara = mano(0.5, 0.15);
  assert.deepEqual(sinManosFantasma([real, cara], c), [real]);
  // Sin cuerpo, o con hombros poco visibles, no hay con qué comparar y no se toca.
  assert.equal(sinManosFantasma([real, cara], null).length, 2);
  const borroso = c.map((p, i) => (i === 11 ? [...p.slice(0, 3), 0.2] : p));
  assert.equal(sinManosFantasma([real, cara], borroso).length, 2);
});

test("una cara en el recorte de arriba no le quita el lugar a la mano real de otro recorte", () => {
  const c = cuerpo([0.62, 0.75], [0.3, 0.75]); // las dos muñecas abajo
  const ya = [mano(0.62, 0.75)];
  // Recortes de 320 px en una imagen de 640×480: el de arriba (y0 = 0) «ve» la cara primero.
  const detectar = (x0, y0) => (x0 === 0 && y0 === 0 ? [mano(0.78, 0.25)] : x0 === 0 ? [mano(0.47, 0.6)] : []);
  const nuevas = manosEnRecortes(detectar, 640, 480, ya, (m) => enAlgunBrazo(m, c, 640 / 480));
  assert.equal(nuevas.length, 1);
  assert.ok(nuevas[0][0][1] > 0.6); // la del recorte de abajo, junto a la muñeca derecha
});

test("sin muñecas del cuerpo visibles no se descarta ninguna mano", () => {
  const c = cuerpo([0.62, 0.75], [0.4, 0.75]).map((p, i) => (i === 15 || i === 16 ? [...p.slice(0, 3), 0.1] : p));
  assert.equal(sinManosFantasma([mano(0.5, 0.15)], c).length, 1);
});

test("una grabación reproducida da un evento por repetición, con reposo entre una y otra", async () => {
  const { cuadrosDeSesion } = await import("../../web/reproducir.js");
  const alturas = [1.5, 1.5, 1.5, 0.8, 0.4, 0.1, 0.0, 0.2, 0.7, 1.5, 1.5];
  const muestra = (glosa) => ({ glosa, cuadros: alturas.map((y) => ({
    cuerpo: cuerpo([0.6, 0.6], [0.4, 0.3 + y * 0.2]), manos: [null, y > 1 ? null : mano(0.4, 0.3 + y * 0.2)] })) });
  const sesion = { alias: "prueba", aspecto: 1, muestras: [muestra("YO"), muestra("TU"), muestra("CASA")] };
  const cuadros = cuadrosDeSesion(sesion);
  assert.equal(cuadros.length, 3 * (alturas.length + 8));
  assert.deepEqual([...new Set(cuadros.map((c) => c.glosa))], ["YO", "TU", "CASA"]);
  const traductor = new TraductorEnVivo(paridad.modelo, null, { umbral: 0.99 });
  const eventos = cuadros.map(({ cuadro }) => traductor.agregar(cuadro, sesion.aspecto)).filter(Boolean);
  assert.equal(eventos.length, 3);
});

test("la reproducción protege las sesiones p4 reservadas para la prueba final", async () => {
  const { sesionReservada } = await import("../../web/reproducir.js");
  assert.equal(sesionReservada({ alias: "p4" }, "sesion_renombrada.json"), true);
  assert.equal(sesionReservada({ alias: "p1" }, "sesion_p4_2026-12-03-19-02.json"), true);
  assert.equal(sesionReservada({ alias: "p1" }, "sesion_p1_2026-12-05-16-41.json"), false);
});
