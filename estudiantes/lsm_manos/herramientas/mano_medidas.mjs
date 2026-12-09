// N18 · Medidas de la mano dibujada respecto a su antebrazo, iguales para cualquier versión del avatar
// (no usan nada de web/limites.js, así miden igual el código de antes y el de ahora).
//
// - Giro del antebrazo (pronación–supinación): 0 = neutro (con el codo doblado, el pulgar hacia el
//   hombro, como al dar la mano), positivo = supinación (palma arriba). El brazo izquierdo se refleja,
//   así el signo es el mismo en los dos.
// - Doblez de la muñeca en dos partes: hacia la palma (+) o el dorso (−), sobre el eje meñique→índice;
//   y de lado, sobre la normal de la palma: hacia el meñique (+, cubital) o el pulgar (−, radial).
// Es la descomposición mano = antebrazo · Ry(giro) · Rx(palma) · Rz(lado), con el lado en (−90°, 90°].
// Con la mano doblada cerca de 90° hacia la palma o el dorso, ahí el giro y el lado casi no se distinguen
// (su reparto salta): para la velocidad y el recorrido del giro se usa además `giroST`, la parte de giro
// de la descomposición giro–balanceo (la del prototipo de giros), que solo falla con la mano doblada 180°.
// - Ángulos de los dedos tal como se dibujan (entre huesos vecinos), para medir su velocidad.
import { cruz, cuaternionDeMarco, espejo, marcoMano, punto, restar, escalar, sumar, unitario, norma } from "../web/cinematica.js";

export const G = 180 / Math.PI;
const acotar = (v, a, b) => Math.min(Math.max(v, a), b);
const envolver = (a) => Math.atan2(Math.sin(a), Math.cos(a));

/**
 * Marco del antebrazo de un brazo derecho: y del codo a la muñeca y x, la dirección neutra del pulgar
 * (del codo hacia el hombro, sin la parte a lo largo del antebrazo). Con el brazo casi recto se le suma
 * un poco de «adelante» para que no brinque (colgando, el pulgar neutro va adelante).
 */
export function marcoAntebrazo(hombro, codo, muneca) {
  const y = unitario(restar(muneca, codo));
  const quitarY = (v) => restar(v, escalar(y, punto(v, y)));
  const x = unitario(sumar(quitarY(restar(hombro, codo)), escalar(quitarY([0, 0, 1]), 0.005)));
  return [x, y, cruz(x, y)];
}

/** Cuánto se dobla el codo (0 = recto), en grados. */
export function flexionCodo(hombro, codo, muneca) {
  return G * Math.acos(acotar(punto(unitario(restar(codo, hombro)), unitario(restar(muneca, codo))), -1, 1));
}

/**
 * {giro, palma, lado} en grados de la mano (21 puntos) respecto a su antebrazo. `derecha`: brazo derecho.
 * Única con el lado en (−90°, 90°]; giro y palma en (−180°, 180°].
 */
export function anguloMano(puntos, hombro, codo, muneca, derecha) {
  if (!derecha) return anguloMano(puntos.map(espejo), espejo(hombro), espejo(codo), espejo(muneca), true);
  const F = marcoAntebrazo(hombro, codo, muneca);
  const H = marcoMano(puntos);
  const R = (i, j) => punto(F[i], H[j]);
  let palma = Math.asin(acotar(-R(1, 2), -1, 1));
  let giro = Math.atan2(R(0, 2), R(2, 2));
  let lado = Math.atan2(R(1, 0), R(1, 1));
  if (Math.abs(lado) > Math.PI / 2) [giro, palma, lado] = [envolver(giro + Math.PI), envolver(Math.PI - palma), envolver(lado + Math.PI)];
  const [w, , qy] = cuaternionDeMarco(H.map((h) => F.map((f) => punto(h, f))));
  return {
    giro: giro * G, palma: palma * G, lado: lado * G, doblez: G * Math.acos(acotar(punto(F[1], H[1]), -1, 1)),
    giroST: G * envolver(2 * Math.atan2(qy, w)),
  };
}

/** Serie de ángulos (grados) desenrollada: sin saltos de 360. null donde no hay dato. */
export function desenrollar(serie) {
  const salida = [];
  let previo;
  for (const v of serie) {
    if (v === null) { salida.push(null); continue; }
    if (previo === undefined) { salida.push(v); previo = v; continue; }
    previo += ((v - previo + 540) % 360) - 180;
    salida.push(previo);
  }
  return salida;
}

// Huesos de cada dedo (pulgar a meñique) en los 21 puntos: del metacarpiano a la punta.
const CADENAS = [[0, 1, 2, 3, 4], [0, 5, 6, 7, 8], [0, 9, 10, 11, 12], [0, 13, 14, 15, 16], [0, 17, 18, 19, 20]];

/**
 * Ángulos de los dedos dibujados (grados): por dedo, los tres ángulos entre huesos vecinos (para los
 * largos: nudillo, medio y punta; para el pulgar: base, nudillo y punta), más la separación entre
 * dedos largos vecinos (ángulo entre sus falanges proximales). 15 + 3 valores.
 */
export function angulosDedos(puntos) {
  const salida = [];
  for (const c of CADENAS) {
    for (let k = 0; k < 3; k++) {
      const a = unitario(restar(puntos[c[k + 1]], puntos[c[k]]));
      const b = unitario(restar(puntos[c[k + 2]], puntos[c[k + 1]]));
      salida.push(G * Math.acos(acotar(punto(a, b), -1, 1)));
    }
  }
  for (const [p, q] of [[5, 9], [9, 13], [13, 17]]) {
    const a = unitario(restar(puntos[p + 1], puntos[p]));
    const b = unitario(restar(puntos[q + 1], puntos[q]));
    salida.push(G * Math.acos(acotar(punto(a, b), -1, 1)));
  }
  return salida;
}

/** Ángulo (grados) entre dos marcos [x, y, z]. */
export function anguloEntreMarcos(A, B) {
  return G * Math.acos(acotar((punto(A[0], B[0]) + punto(A[1], B[1]) + punto(A[2], B[2]) - 1) / 2, -1, 1));
}

/** La forma de una mano en su propio marco (para ver si una letra cambia de forma). */
export function formaEnSuMarco(puntos) {
  const [x, y, z] = marcoMano(puntos);
  return puntos.map((q) => { const d = restar(q, puntos[0]); return [punto(d, x), punto(d, y), punto(d, z)]; });
}

export const distancia = (a, b) => norma(restar(a, b));
