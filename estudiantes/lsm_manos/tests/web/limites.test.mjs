// N18 · web/limites.js: la mano en tres partes respecto al antebrazo (giro, doblez hacia la palma o el
// dorso, doblez de lado) con un tope humano para cada una, aplicado con una sola regla continua; el plan
// del giro por clip (programación dinámica, con el volteo de MediaPipe como opción); los dedos por clip
// (rangos, velocidad en °/s, cuadros poco confiables); y la mezcla de poses por números.
import { test } from "node:test";
import assert from "node:assert/strict";

import { anatomizar, angulosDeMano, codoNatural, cruz, escalar, manoConAngulos, manoRelajada, marcoMano, norma, restar, sumar, unitario } from "../../web/cinematica.js";
import * as L from "../../web/limites.js";
import { RELAJADA, UNO, DOBLADO, colocar, ejes } from "./sinteticos.mjs";

const G = 180 / Math.PI;
const rad = (g) => g / G;
const HOMBRO = [-0.18, 0, 0];
const CODO = [-0.22, -0.27, 0.02];
const MUNECA = [-0.2, -0.2, 0.25];
const REF = { hombro: HOMBRO, codo: CODO, muneca: MUNECA };
const F = L.marcoAntebrazo(HOMBRO, CODO, MUNECA);
// la mano relajada escrita en su propio marco, para colocarla con un marco exacto
const [fx, fy, fz] = marcoMano(RELAJADA);
const FORMA = RELAJADA.map((q) => [fx, fy, fz].map((e) => e[0] * q[0] + e[1] * q[1] + e[2] * q[2]));

/** Ry(giro)·Rx(palma)·Rz(lado) por filas. */
function matriz(g, p, l) {
  const [ca, sa, cb, sb, cc, sc] = [Math.cos(g), Math.sin(g), Math.cos(p), Math.sin(p), Math.cos(l), Math.sin(l)];
  return [[ca * cc + sa * sb * sc, -ca * sc + sa * sb * cc, sa * cb], [cb * sc, cb * cc, -sb], [-sa * cc + ca * sb * sc, sa * sc + ca * sb * cc, ca * cb]];
}
/** La mano derecha con giro, palma y lado dados (grados) respecto al antebrazo de prueba. */
function manoCon(g, p, l, marco = F, w = MUNECA) {
  const M = matriz(rad(g), rad(p), rad(l));
  const H = [0, 1, 2].map((j) => sumar(sumar(escalar(marco[0], M[0][j]), escalar(marco[1], M[1][j])), escalar(marco[2], M[2][j])));
  return FORMA.map((q) => sumar(w, sumar(sumar(escalar(H[0], q[0]), escalar(H[1], q[1])), escalar(H[2], q[2]))));
}
const angulos = (puntos, ref = REF) => {
  const a = L.angulosEnAntebrazo(puntos, ref, true);
  return { giro: a.giro * G, palma: a.palma * G, lado: a.lado * G };
};
const limitar = (puntos, extra = {}) => L.limitarMano({ puntos, palmares: [] }, { hombro: HOMBRO, codo: CODO, muneca: MUNECA, derecha: true, ...extra }).puntos;

test("la descomposición en giro, doblez hacia la palma y doblez de lado va y vuelve", () => {
  for (const [g, p, l] of [[0, 0, 0], [80, 30, -15], [-60, -50, 25], [150, 120, 40], [-170, -100, -80]]) {
    const a = angulos(manoCon(g, p, l));
    assert.ok(Math.abs(a.giro - g) < 1e-6 && Math.abs(a.palma - p) < 1e-6 && Math.abs(a.lado - l) < 1e-6, JSON.stringify(a));
  }
});

test("con la mano dentro de los topes, limitarMano no la toca; fuera, la deja en el tope de cada dirección", () => {
  const dentro = { puntos: manoCon(40, 30, -10), palmares: [] };
  assert.equal(L.limitarMano(dentro, { hombro: HOMBRO, codo: CODO, muneca: MUNECA, derecha: true }), dentro);
  const T = L.TOPES_MANO;
  const casos = [
    [[120, 0, 0], (a) => Math.abs(a.giro - T.supinacion * G) < 0.01, "supinación"],
    [[-140, 0, 0], (a) => Math.abs(a.giro + T.pronacion * G) < 0.01, "pronación"],
    [[0, 100, 0], (a) => Math.abs(a.palma - T.palma * G) < 0.01, "hacia la palma"],
    [[0, -85, 0], (a) => Math.abs(a.palma + T.dorso * G) < 0.01, "hacia el dorso"],
    [[0, -90, 0], (a) => Math.abs(a.palma + T.dorso * G) < 0.5 && Math.abs(a.lado) < 2 && Math.abs(a.giro) < 2, "hacia el dorso 90° (sin guía: sin doblar de lado)"],
    [[0, 0, 60], (a) => Math.abs(a.lado - T.menique * G) < 0.01, "hacia el meñique"],
    [[0, 0, -45], (a) => Math.abs(a.lado + T.pulgar * G) < 0.01, "hacia el pulgar"],
  ];
  for (const [[g, p, l], ok, nombre] of casos) {
    const a = angulos(limitar(manoCon(g, p, l)));
    assert.ok(ok(a), `${nombre}: ${JSON.stringify(a)}`);
  }
  // doblado en diagonal: dentro de la elipse de su cuadrante
  const a = angulos(limitar(manoCon(10, 70, 40)));
  assert.ok((a.palma / (T.palma * G)) ** 2 + (a.lado / (T.menique * G)) ** 2 <= 1 + 1e-6, JSON.stringify(a));
});

test("la forma de la mano no cambia al limitarla (solo gira sobre la muñeca)", () => {
  const mano = anatomizar(manoCon(150, 110, 50), { derecha: true, palma: 0.105 });
  const limitada = L.limitarMano(mano, { hombro: HOMBRO, codo: CODO, muneca: MUNECA, derecha: true });
  const distancias = (p) => p.map((q) => norma(restar(q, p[0])));
  distancias(limitada.puntos).forEach((d, i) => assert.ok(Math.abs(d - distancias(mano.puntos)[i]) < 1e-9));
  assert.deepEqual(limitada.puntos[0], mano.puntos[0]);
});

test("una sola regla continua: girar la mano poco a poco nunca hace brincar la limitada", () => {
  // El giro de los datos de −180° a 180° (con la guía del plan en 80°) y el doblez de 0° a 179° hacia la
  // palma (la mano de cabeza de TU, con la guía en 60°): la mano limitada cambia poco entre pasos vecinos.
  const marcoDe = (p) => marcoMano(p);
  const salto = (a, b) => {
    const [A, B] = [marcoDe(a), marcoDe(b)];
    return G * Math.acos(Math.min(1, Math.max(-1, (A[0][0] * B[0][0] + A[0][1] * B[0][1] + A[0][2] * B[0][2] + A[1][0] * B[1][0] + A[1][1] * B[1][1] + A[1][2] * B[1][2] + A[2][0] * B[2][0] + A[2][1] * B[2][1] + A[2][2] * B[2][2] - 1) / 2)));
  };
  // (Sin memoria, una vuelta entera no se puede: el único brinco queda justo enfrente de la guía, a 180°
  // del plan, que es donde la medida y el plan no dicen de qué lado está la mano.)
  let previa = null;
  for (let g = 80 - 179; g <= 80 + 179; g += 0.5) {
    const lim = limitar(manoCon(g, 20, 5), { guia: { giro: rad(80), palma: rad(20), lado: 0 } });
    if (previa) assert.ok(salto(previa, lim) < 2, `giro ${g}°: la mano limitada salta ${salto(previa, lim).toFixed(1)}°`);
    previa = lim;
  }
  previa = null;
  for (let p = 0; p <= 179; p += 0.5) {
    const lim = limitar(manoCon(20, p, 10), { guia: { giro: rad(20), palma: rad(60), lado: rad(10) } });
    if (previa) assert.ok(salto(previa, lim) < 2, `doblez ${p}°: la mano limitada salta ${salto(previa, lim).toFixed(1)}°`);
    previa = lim;
  }
});

test("con el codo casi recto el tope del giro se abre poco a poco (el giro neutro casi no existe)", () => {
  const [b0, a0] = L.topesDeGiro(rad(5));
  const [b1, a1] = L.topesDeGiro(rad(40));
  assert.ok(a0 - b0 >= 2 * Math.PI, "recto: sin tope");
  assert.ok(Math.abs(a1 - L.TOPES_MANO.supinacion) < 1e-12 && Math.abs(b1 + L.TOPES_MANO.pronacion) < 1e-12);
  let previo = null;
  for (let f = 0; f <= 40; f += 0.25) {
    const [, a] = L.topesDeGiro(rad(f));
    if (previo !== null) assert.ok(Math.abs(a - previo) < rad(8), `${f}°`);
    previo = a;
  }
});

test("con peso 0 (letras) limitarMano es el cono de antes, y entre 0 y 1 pasa poco a poco", () => {
  const mano = { puntos: manoCon(150, 20, 50), palmares: [] };
  const vieja = L.limitarMano(mano, { hombro: HOMBRO, codo: CODO, muneca: MUNECA, derecha: true, peso: 0, pesoGiro: 0 });
  const cono = (puntos) => G * Math.acos(Math.min(1, unitario(restar(MUNECA, CODO)).reduce((s, v, i) => s + v * unitario(restar(puntos[9], puntos[0]))[i], 0)));
  assert.ok(cono(vieja.puntos) <= 70 + 1e-6);
  assert.ok(Math.abs(angulos(vieja.puntos).giro - 150) < 15, "el cono no toca el giro");
  let previa = null;
  for (let w = 0; w <= 1.0001; w += 0.05) {
    const p = L.limitarMano(mano, { hombro: HOMBRO, codo: CODO, muneca: MUNECA, derecha: true, peso: w, pesoGiro: w }).puntos;
    if (previa) assert.ok(norma(restar(p[12], previa[12])) < 0.03, `peso ${w.toFixed(2)}`);
    previa = p;
  }
});

test("planearGiros: una vuelta entera de los datos queda dentro de los topes y sin pasarse de la velocidad", () => {
  const n = 40;
  const datos = Array.from({ length: n }, (_, f) => ((f * 15 + 180) % 360) - 180); // 15° por cuadro, una vuelta y media
  const costo = (f, s) => Math.min(((datos[f] - s + 540) % 360 - 180) ** 2, 1e9);
  const permitido = (f, s) => s >= -85 && s <= 90;
  const plan = L.planearGiros(n, costo, permitido, { paso: 48 });
  for (let f = 0; f < n; f++) {
    assert.ok(plan[f] >= -85 && plan[f] <= 90, `cuadro ${f}: ${plan[f]}`);
    if (f) assert.ok(Math.abs(plan[f] - plan[f - 1]) <= 48, `cuadro ${f}: cambia ${Math.abs(plan[f] - plan[f - 1])}°`);
  }
});

/** Un clip de una mano derecha: cuadros con cuerpo (solo hombro, codo, muñeca) y la mano dada. */
function clipDe(manos, w = MUNECA) {
  return manos.map((mano) => ({ cuerpo: [HOMBRO, CODO, w], manos: [null, mano] }));
}
const BRAZOS = { der: { hombro: 0, codo: 1, muneca: 2, mano: 1 } };
const OPC = { fps: 15, codo: { polo: { izq: [0.4, -1, -0.2], der: [-0.4, -1, -0.2] }, torso: { ancho: 0.15, frente: 0.1, abajo: -0.5 } } };

test("planearMano: con el volteo de MediaPipe en varios cuadros, la mano no da media vuelta", () => {
  // 20 cuadros con giro 30°; en los cuadros 6 a 11 los datos traen la palma volteada (giro 30° + 180°).
  const clip = clipDe(Array.from({ length: 20 }, (_, f) => manoCon(f >= 6 && f <= 11 ? -150 : 30, 10, 0)));
  const visto = [[], clip.map(() => true)];
  L.planearMano(clip, BRAZOS, visto, OPC);
  const g = clip.map((c) => c.guias[1].giro * G);
  assert.ok(Math.max(...g) - Math.min(...g) < 30, `el giro planeado va de ${Math.min(...g).toFixed(0)}° a ${Math.max(...g).toFixed(0)}°`);
});

test("planearMano: una mano doblada más de lo posible queda dentro de los topes y los dedos apuntan casi igual", () => {
  const datos = manoCon(20, 0, 55); // 55° hacia el meñique: 25° más que el tope
  const clip = clipDe(Array.from({ length: 10 }, () => datos));
  L.planearMano(clip, BRAZOS, [[], clip.map(() => true)], OPC);
  const dedos = (p) => unitario(restar(p[9], p[0]));
  for (const c of clip) {
    const { palma, lado } = c.guias[1];
    const [p, l] = L.acotarDoblez(palma, lado);
    assert.ok(Math.abs(p - palma) < 1e-9 && Math.abs(l - lado) < 1e-9, JSON.stringify(c.guias[1]));
    // el costo es el error después de los topes: el giro puede moverse para que los dedos se desvíen menos
    const desvio = G * Math.acos(Math.min(1, dedos(c.manos[1]).reduce((s, v, i) => s + v * dedos(datos)[i], 0)));
    assert.ok(desvio <= 25 + 1e-6, `los dedos se desvían ${desvio.toFixed(1)}°`);
  }
});

test("planearDedos: rangos, velocidad máxima en °/s y cuadros raros acercados a sus vecinos", () => {
  // El índice estirado; en cuadros sueltos, doblado (un cambio que va y regresa: no es confiable).
  const marco = ejes([0, 1, 0], [0, 0, 1]);
  const manos = Array.from({ length: 20 }, (_, f) => colocar([7, 12].includes(f) ? DOBLADO : UNO, marco, MUNECA));
  const clip = clipDe(manos);
  clip.forEach((c) => { c.manos[0] = c.manos[1].map((q) => [-q[0], q[1], q[2]]); }); // la izquierda, quieta
  const confianza = L.planearDedos(clip, { fps: 15 });
  assert.ok(confianza[1][7] < 0.5 && confianza[1][12] < 0.5, `confianza de los picos: ${confianza[1][7].toFixed(2)}, ${confianza[1][12].toFixed(2)}`);
  assert.ok(confianza[1][3] > 0.9);
  const recto = angulosDeMano(colocar(UNO, marco, MUNECA), true);
  const paso = L.VELOCIDAD_DEDOS / 15;
  for (let f = 0; f < 20; f++) {
    const d = clip[f].dedos[1];
    // el índice (dedo 5) en los cuadros raros queda casi como en los vecinos estirados
    assert.ok(Math.abs(d.angulos[5][2] - recto.angulos[5][2]) < rad(15), `cuadro ${f}: índice medio ${(d.angulos[5][2] * G).toFixed(0)}°`);
    if (f) for (const b of [5, 9, 13, 17]) d.angulos[b].forEach((v, j) => assert.ok(Math.abs(v - clip[f - 1].dedos[1].angulos[b][j]) <= paso + 1e-9));
  }
});

test("planearDedos: una forma bien vista no cambia, y en los cuadros fijos (los de la tabla) el índice no se toca", () => {
  const marco = ejes([0, 1, 0], [0, 0, 1]);
  const clip = clipDe(Array.from({ length: 12 }, (_, f) => colocar(f < 6 ? UNO : RELAJADA, marco, MUNECA)));
  clip.forEach((c) => { c.manos[0] = c.manos[1].map((q) => [-q[0], q[1], q[2]]); });
  const fijos = [[], clip.map((_, f) => f === 6)];
  L.planearDedos(clip, { fps: 15, fijos });
  const original = (f) => angulosDeMano(clip[f].manos[1], true);
  for (const f of [0, 1, 2, 3, 10, 11]) {
    const d = clip[f].dedos[1];
    for (const b of [5, 9, 13, 17]) d.angulos[b].forEach((v, j) => assert.ok(Math.abs(v - original(f).angulos[b][j]) < 1e-9, `cuadro ${f}`));
  }
  assert.deepEqual(clip[6].dedos[1].angulos[5], original(6).angulos[5]);
  // (los demás dedos sí tienen la velocidad máxima en los cuadros fijos: en medio de la ventana de la tabla, el medio
  // doblado de golpe en un cuadro, como el temblor de un video de 360p)
  const otro = clipDe(Array.from({ length: 12 }, () => colocar(UNO, marco, MUNECA)));
  otro.forEach((c) => { c.manos[0] = c.manos[1].map((q) => [-q[0], q[1], q[2]]); });
  const doblado = angulosDeMano(otro[6].manos[1], true);
  doblado.angulos[9] = doblado.angulos[9].map((v, j) => (j ? v + rad(80) : v));
  otro[6].manos[1] = manoConAngulos(otro[6].manos[1], { derecha: true, palma: norma(restar(otro[6].manos[1][9], otro[6].manos[1][0])) }, doblado).puntos;
  L.planearDedos(otro, { fps: 15, fijos: [[], otro.map((_, f) => f >= 4 && f <= 8)] }); // (toda una ventana de la tabla)
  const paso = (720 * Math.PI) / 180 / 15;
  for (const f of [6, 7]) otro[f].dedos[1].angulos[9].forEach((v, j) => assert.ok(Math.abs(v - otro[f - 1].dedos[1].angulos[9][j]) <= paso + 1e-6, `cuadro ${f}: el medio cambia ${((v - otro[f - 1].dedos[1].angulos[9][j]) * G).toFixed(0)}°`));
});

test("manoConAngulos con los ángulos de angulosDeMano es anatomizar", () => {
  for (const mano of [RELAJADA, UNO, DOBLADO, manoCon(70, 40, -10)]) {
    for (const derecha of [true, false]) {
      const datos = derecha ? mano : mano.map((q) => [-q[0], q[1], q[2]]);
      const [a, b] = [anatomizar(datos, { derecha, palma: 0.105 }), manoConAngulos(datos, { derecha, palma: 0.105 }, angulosDeMano(datos, derecha))];
      a.puntos.forEach((q, i) => assert.ok(norma(restar(q, b.puntos[i])) < 1e-12));
    }
  }
});

test("mezclarPlan: sale cada pose en los extremos y en medio el giro va por números, no por el camino corto del mundo", () => {
  // De giro +80° a −95° respecto al antebrazo: en el mundo el camino corto (175° por el otro lado) pasa
  // por media vuelta del antebrazo; por números pasa por el neutro.
  const pa = { cuerpo: [], manos: [null, manoCon(80, 10, 0)], antebrazos: [null, REF] };
  const pb = { cuerpo: [], manos: [null, manoCon(-95, 10, 0)], antebrazos: [null, REF] };
  for (let k = 0; k <= 10; k++) {
    const t = k / 10;
    const pose = L.mezclarPlan({ cuerpo: [], manos: [null, (t < 0.5 ? pa : pb).manos[1]] }, pa, pb, t);
    const a = angulos(pose.manos[1]);
    const esperado = 80 + (-95 - 80) * t;
    if (k === 0 || k === 10) continue; // en los extremos la mano de la pose (la que da mezclarPoses)
    assert.ok(Math.abs(a.giro - esperado) < 1e-6, `t=${t}: giro ${a.giro.toFixed(1)}° (esperado ${esperado.toFixed(1)}°)`);
    assert.ok(Math.abs(pose.guias[1].giro * G - esperado) < 1e-6);
  }
});

test("codoNatural sin excesoDeMano ni paso es el de antes", () => {
  const args = { hombro: HOMBRO, muneca: MUNECA, ejeMano: unitario([0.1, 0.3, 1]), brazo: 0.28, antebrazo: 0.25, polo: [-0.4, -1, -0.2], torso: { ancho: 0.15, frente: 0.1, abajo: -0.5 } };
  const a = codoNatural(args);
  const b = codoNatural({ ...args, excesoDeMano: null });
  assert.deepEqual(a, b);
  const c = codoNatural({ ...args, alfaAnterior: a.alfa + 0.3 });
  const d = codoNatural({ ...args, alfaAnterior: a.alfa + 0.3, paso: rad(6) });
  assert.deepEqual(c, d);
});

test("excesoDeMano: el codo se acomoda antes que torcer la mano", () => {
  // Una mano con mucha supinación respecto al codo natural: con el exceso, el codo elegido deja menos exceso.
  const mano = manoCon(150, 0, 0);
  const base = { hombro: HOMBRO, muneca: MUNECA, ejeMano: unitario(restar(mano[9], mano[0])), brazo: 0.28, antebrazo: 0.25, polo: [-0.4, -1, -0.2], torso: { ancho: 0.15, frente: 0.1, abajo: -0.5 } };
  const exceso = L.excesoDeMano(mano, HOMBRO, MUNECA, true);
  const [sin, con] = [codoNatural(base), codoNatural({ ...base, excesoDeMano: exceso })];
  assert.ok(exceso(con.codo) < exceso(sin.codo), `exceso con ${(exceso(con.codo) * G).toFixed(0)}° y sin ${(exceso(sin.codo) * G).toFixed(0)}°`);
});

test("acotarDoblez es continuo al cruzar de un cuadrante a otro", () => {
  for (let p = -100; p <= 100; p += 1) {
    for (const l of [-40, -1e-9, 0, 1e-9, 40]) {
      const [a, b] = L.acotarDoblez(rad(p), rad(l));
      const [c, d] = L.acotarDoblez(rad(p + 0.01), rad(l));
      assert.ok(Math.abs(a - c) < rad(0.05) && Math.abs(b - d) < rad(0.05));
    }
  }
});

test("manoRelajada sigue siendo la misma (el reposo no cambia con N18)", () => {
  const m = manoRelajada(0.105);
  assert.equal(m.length, 21);
  assert.ok(Math.abs(norma(restar(m[9], m[0])) - 0.105) < 1e-12);
  assert.ok(cruz(unitario(restar(m[5], m[17])), unitario(restar(m[9], m[0])))[2] > 0.9);
});
