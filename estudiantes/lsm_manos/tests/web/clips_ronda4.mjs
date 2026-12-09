// N18, ronda 4 · Clips sintéticos de las pruebas de forma y contacto (tests/web/forma_contacto.test.mjs) y de la huella de la
// ronda 3 (herramientas/huella_ronda3.mjs: lo que dibujaba el avatar de la ronda 3 con estos clips, para comprobar que con todo
// lo nuevo apagado se dibuja igual). Solo usa cinematica.js y sinteticos.mjs, así que sirve también con la versión de la ronda 3.
import { angulosDeMano, codoEnAlfa, manoConAngulos, restar, sumar } from "../../web/cinematica.js";
import { ESQ, INDICES, RELAJADA, UNO, colocar, ejes } from "./sinteticos.mjs";

const G = 180 / Math.PI;
const rad = (g) => g / G;

// ---------- Formas de mano (la derecha, en su marco con los dedos hacia arriba y la palma al frente) ----------

export const W = [-0.2, -0.2, 0.25];
export const BASE = colocar(RELAJADA, ejes([0, 1, 0], [0, 0, 1]), W);
const RELAJADOS = angulosDeMano(BASE, true);
/** La mano con el índice y los otros tres dedos con [nudillo, medio, punta] (grados) dados. */
export function forma(indice, otros, base = BASE) {
  const d = { angulos: { ...RELAJADOS.angulos }, pulgar: RELAJADOS.pulgar };
  d.angulos[5] = [rad(indice[0]), 0, rad(indice[1]), rad(indice[2])];
  for (const b of [9, 13, 17]) d.angulos[b] = [rad(otros[0]), 0, rad(otros[1]), rad(otros[2])];
  return manoConAngulos(base, { derecha: true, palma: 0.09 }, d).puntos;
}
export const L_FORMA = forma([0, 0, 0], [80, 95, 60]); // la L: el índice estirado, los demás doblados
export const ABIERTA = forma([0, 0, 0], [0, 0, 0]);
export const PUNO = forma([85, 95, 60], [85, 100, 65]);
// Una lectura rara de un cuadro (el índice doblado y los demás abiertos, entre cuadros que no la muestran): un pico, poco confiable.
export const RARA = forma([85, 95, 60], [0, 0, 0]);
export const espejo = (m) => m.map((q) => [-q[0], q[1], q[2]]);
/** Un clip de solo manos para planearDedos: la derecha con las formas dadas, la izquierda quieta. */
export const clipDeFormas = (formas) => formas.map((m) => ({ cuerpo: INDICES.map((mp) => ESQ[mp] ?? [0, 0, 0]), manos: [espejo(BASE), m] }));
/** Lo doblado del dedo medio (nudillo + medio + punta, grados) planeado en cada cuadro de la mano derecha. */
export const medio3 = (clip, campo = "dedos") => clip.map((c) => G * (c[campo][1].angulos[9][0] + c[campo][1].angulos[9][2] + c[campo][1].angulos[9][3]));
/** Lo doblado del medio de una forma (grados). */
export const medioDe = (mano) => { const a = angulosDeMano(mano, true).angulos[9]; return G * (a[0] + a[2] + a[3]); };

// ---------- El avatar entero, con brazos de largo fijo ----------

const [BRAZO, ANTEBRAZO] = [0.28, 0.25];
const POLO = { izq: [0.4, -1, -0.2], der: [-0.4, -1, -0.2] };
const HOMBRO = { izq: ESQ[11], der: ESQ[12] };
const REPOSO = { izq: [0.21, -0.52, 0.04], der: [-0.21, -0.52, 0.04] };
/** Un cuadro con las muñecas y las manos dadas (la que falte, colgando y sin mano). */
export function cuadro(muneca, manos) {
  const cuerpo = INDICES.map((mp) => ESQ[mp] ?? null);
  const poner = (mp, v) => { cuerpo[INDICES.indexOf(mp)] = v; };
  for (const [lado, codo, mu] of [["izq", 13, 15], ["der", 14, 16]]) {
    const w = muneca[lado] ?? REPOSO[lado];
    poner(codo, codoEnAlfa({ hombro: HOMBRO[lado], muneca: w, brazo: BRAZO, antebrazo: ANTEBRAZO, polo: POLO[lado] }, 0));
    poner(mu, w);
  }
  return { cuerpo, manos: [manos.izq ?? null, manos.der ?? null] };
}
export const espejoEn = (mano, w) => mano.map((q) => [-q[0], q[1], q[2]]).map((q, j, m) => sumar(w, restar(q, m[0])));
export const datosCon = (glosas) => ({
  fps: 15, cuerpo_indices: INDICES,
  glosas: Object.fromEntries(Object.entries(glosas).map(([g, cuadros]) => [g, { cuadros, origen: "canal-prueba/ronda4" }])),
  letras: { A: { mano: RELAJADA }, B: { mano: RELAJADA }, D: { mano: UNO } }, letras_con_movimiento: [],
});

/**
 * La mano izquierda con la palma hacia arriba, y la derecha (`forma`, con los ejes `orientacion`) encima, a la altura `y0`; en
 * los cuadros `bajan` baja `baja` (ahí se tocan, como en el clip); las dos suben juntas. `vaiven`: lo que la derecha va y viene
 * de lado (cortar o cepillar). `formas(f)` (opcional): la forma de la derecha en cada cuadro.
 */
export const apoyada = (forma, orientacion, { y0, baja, vaiven = 0, bajan = [11, 12], formas = null }) => Array.from({ length: 24 }, (_, f) => {
  const subir = [0, 0.004 * f, 0];
  const wi = sumar([0.1, -0.27, 0.3], subir);
  const izq = espejoEn(colocar(RELAJADA, ejes([-1, 0, 0.3], [0, 1, 0]), [0, 0, 0]), wi);
  const wd = sumar([0.05 + vaiven * Math.sin((2 * Math.PI * f) / 8), y0 - (bajan.includes(f) ? baja : 0), 0.27], subir);
  const fd = formas ? formas(f) : forma;
  return cuadro({ izq: wi, der: wd }, { izq, der: colocar(fd.map((q) => restar(q, fd[0])), orientacion, wd) });
});
// AYUDAR: el puño derecho sobre la palma izquierda, apoyado (en el clip, a 0–1.5 cm de ella y metido en dos cuadros), subiendo
// los dos juntos. CARPINTERO: la mano derecha de canto sobre la palma, cortando (va y viene ±8 mm).
export const ayudar = () => apoyada(PUNO, ejes([0, 0, 1], [0, -1, 0]), { y0: -0.175, baja: 0.04 });
export const cortar = (opciones = {}) => apoyada(ABIERTA, ejes([0, 0, 1], [1, 0, 0]), { y0: -0.195, baja: 0.035, vaiven: 0.008, ...opciones });

// METRO: la mano sostenida frente al pecho; en cinco cuadros MediaPipe la lee doblada 60–80° hacia la palma y hacia el dorso,
// de un cuadro al otro (no es el volteo de palma por dorso, que el plan ya resuelve).
export const W_METRO = [-0.12, -0.15, 0.28];
export const doblada = (a) => ejes([0, Math.cos(rad(a)), Math.sin(rad(a))], [0, -Math.sin(rad(a)), Math.cos(rad(a))]);
export const metro = () => Array.from({ length: 26 }, (_, f) => {
  const a = { 10: 70, 11: -60, 12: 80, 13: -60, 14: 70 }[f] ?? 0;
  return cuadro({ der: W_METRO }, { der: colocar(RELAJADA, doblada(a), W_METRO) });
});
/** Una seña de una mano sin lecturas malas ni manos que se apoyan (el índice arriba, quieto). */
export const quieta = () => Array.from({ length: 20 }, () => cuadro({ der: W_METRO }, { der: colocar(UNO.map((q) => restar(q, UNO[0])), doblada(0), W_METRO) }));
/** La L derecha sobre la palma izquierda; a media seña MediaPipe la lee abierta 0.6 s, con dos cuadros raros (como LIMPIAR). */
const LECTURA_LIMPIAR = [ABIERTA, ABIERTA, RARA, ABIERTA, ABIERTA, ABIERTA, RARA, ABIERTA, ABIERTA];
export const limpiar = () => apoyada(L_FORMA, ejes([0, 0, 1], [0, -1, 0]), {
  y0: -0.15, baja: 0, bajan: [], formas: (f) => (f >= 8 && f <= 16 ? LECTURA_LIMPIAR[f - 8] : L_FORMA),
});

/** Los clips de la huella de la ronda 3 (herramientas/huella_ronda3.mjs). */
export const CLIPS_HUELLA = () => ({ AYUDAR: ayudar(), CORTAR: cortar(), ROCE: cortar({ bajan: [11] }), METRO: metro(), QUIETA: quieta(), LIMPIAR: limpiar() });
