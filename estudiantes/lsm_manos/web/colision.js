// N18 · Que nada se atraviese: un solo modelo de choques con las piezas como las dibuja avatar.js (las
// medidas salen de cuerpo.js), sin three.js. Lo usan el avatar, para separar las piezas al preparar cada
// clip y cada transición, y herramientas/medir_cruces.mjs, para medir lo dibujado.
//
// Cada pieza que se mueve (brazo, antebrazo, mano) es una lista de «primitivas»: segmentos con radio que
// cambia en línea recta de un extremo al otro {a, b, ra, rb} (una esfera es a = b). Así son los cilindros
// con esferas en las uniones de avatar.js y las falanges que se afinan. Los volúmenes de la palma son
// elipsoides: se rellenan con esferas inscritas (quedan por dentro, así que la profundidad que se mide es
// un poco menor que la real, nunca mayor; con `paso` más chico, más exacta).
//
// Las piezas fijas grandes (torso, pantalón, cuello y cabeza) se miden con su distancia con signo
// (negativa adentro). Profundidad de un par = cuánto habría que separar las dos piezas para que solo se
// toquen (r1 + r2 − distancia entre ejes, lo más que da entre todas sus primitivas). ≤ 0: no se tocan.
import { codoCercano, codoEnAlfa, cruz, escalar, espejo, marcoMano, mezclar, norma, perpendicular, punto, restar, sumar, unitario, DEDOS } from "./cinematica.js";
import {
  APLANADO_TORSO, BRAZO, CUELLO, FINO, PERFIL_PANTALON, PERFIL_TORSO, PIEZAS_CABEZA, RADIO_DEDO, RADIO_NUDILLOS, VOLUMENES_PALMA,
} from "./cuerpo.js";

const acotar = (v, a, b) => Math.min(Math.max(v, a), b);

// ---------- Distancias entre segmentos ----------

/** Parámetros (s, t) ∈ [0,1]² de los puntos más cercanos entre los segmentos p1q1 y p2q2. */
export function cercanosEntreSegmentos(p1, q1, p2, q2) {
  const d1 = restar(q1, p1);
  const d2 = restar(q2, p2);
  const r = restar(p1, p2);
  const a = punto(d1, d1);
  const e = punto(d2, d2);
  const f = punto(d2, r);
  const EPS = 1e-12;
  if (a <= EPS && e <= EPS) return [0, 0];
  if (a <= EPS) return [0, acotar(f / e, 0, 1)];
  const c = punto(d1, r);
  if (e <= EPS) return [acotar(-c / a, 0, 1), 0];
  const b = punto(d1, d2);
  const den = a * e - b * b;
  let s = den > EPS ? acotar((b * f - c * e) / den, 0, 1) : 0;
  let t = (b * s + f) / e;
  if (t < 0) { t = 0; s = acotar(-c / a, 0, 1); } else if (t > 1) { t = 1; s = acotar((b - c) / a, 0, 1); }
  return [s, t];
}

export const prim = (a, b, ra, rb = ra) => ({ a, b, ra, rb });
export const esfera = (c, r) => ({ a: c, b: c, ra: r, rb: r });

/** Profundidad entre dos primitivas {a, b, ra, rb} (positiva si se hunden). */
export function profundidadPrimitivas(P, Q) {
  const [s, t] = cercanosEntreSegmentos(P.a, P.b, Q.a, Q.b);
  const d = norma(restar(mezclar(P.a, P.b, s), mezclar(Q.a, Q.b, t)));
  return P.ra + (P.rb - P.ra) * s + Q.ra + (Q.rb - Q.ra) * t - d;
}

/** Esfera que envuelve una lista de primitivas: {c, r}. */
function envolvente(prims) {
  const centros = prims.map((p) => mezclar(p.a, p.b, 0.5));
  const c = escalar(centros.reduce(sumar, [0, 0, 0]), 1 / centros.length);
  let r = 0;
  prims.forEach((p, i) => { r = Math.max(r, norma(restar(centros[i], c)) + norma(restar(p.b, p.a)) / 2 + Math.max(p.ra, p.rb)); });
  return { c, r };
}

/** La esfera que envuelve una primitiva. */
function envolventeDe(p) {
  const c = [(p.a[0] + p.b[0]) / 2, (p.a[1] + p.b[1]) / 2, (p.a[2] + p.b[2]) / 2];
  return { c, r: Math.hypot(p.b[0] - p.a[0], p.b[1] - p.a[1], p.b[2] - p.a[2]) / 2 + Math.max(p.ra, p.rb) };
}

/** Una pieza: sus primitivas, cada una con su esfera envolvente, y la envolvente de todas. */
export function pieza(nombre, prims) {
  if (!prims.length) return { nombre, prims, env: { c: [0, 0, 0], r: -Infinity } };
  let c = [0, 0, 0];
  for (const p of prims) {
    p.env = envolventeDe(p);
    c = [c[0] + p.env.c[0], c[1] + p.env.c[1], c[2] + p.env.c[2]];
  }
  c = escalar(c, 1 / prims.length);
  let r = 0;
  for (const p of prims) r = Math.max(r, norma(restar(p.env.c, c)) + p.env.r);
  return { nombre, prims, env: { c, r } };
}

/** La pieza movida `d` (sin volver a calcular sus primitivas). */
export function trasladarPieza(pz, d) {
  if (!pz) return pz;
  const mover = (q) => [q[0] + d[0], q[1] + d[1], q[2] + d[2]];
  return {
    nombre: pz.nombre, env: { c: mover(pz.env.c), r: pz.env.r },
    prims: pz.prims.map((p) => ({ a: mover(p.a), b: p.a === p.b ? null : mover(p.b), ra: p.ra, rb: p.rb, env: { c: mover(p.env.c), r: p.env.r } })).map((p) => (p.b ? p : { ...p, b: p.a })),
  };
}

/** Profundidad máxima entre dos piezas (−Infinity si ni sus envolventes se tocan). */
export function profundidadPiezas(A, B) {
  return contactoPiezas(A, B).prof;
}

/**
 * El contacto más hondo entre dos piezas: {prof, normal, punto, s} con `normal` unitaria de B hacia A
 * (hacia donde hay que mover A para separarlas) y `s`, en qué fracción de su primitiva queda el punto de
 * A (para saber cuánto lo mueve la muñeca). Si los ejes se cruzan (distancia ~0), la normal es la
 * perpendicular a los dos ejes, del lado de A respecto al centro de B.
 */
export function contactoPiezas(A, B) {
  const salida = { prof: -Infinity, normal: null, punto: null, s: 0, t: 0, primA: null, primB: null, puntoA: null, puntoB: null };
  const lejos = (a, b) => {
    const [dx, dy, dz] = [a.c[0] - b.c[0], a.c[1] - b.c[1], a.c[2] - b.c[2]];
    return dx * dx + dy * dy + dz * dz > (a.r + b.r) * (a.r + b.r);
  };
  if (lejos(A.env, B.env)) return salida;
  for (const P of A.prims) {
    if (lejos(P.env, B.env)) continue;
    for (const Q of B.prims) {
      if (lejos(P.env, Q.env)) continue;
      const [s, t] = cercanosEntreSegmentos(P.a, P.b, Q.a, Q.b);
      const pa = mezclar(P.a, P.b, s);
      const qb = mezclar(Q.a, Q.b, t);
      const entre = restar(pa, qb);
      const d = norma(entre);
      const prof = P.ra + (P.rb - P.ra) * s + Q.ra + (Q.rb - Q.ra) * t - d;
      if (prof <= salida.prof) continue;
      let normal;
      if (d > 1e-4) normal = escalar(entre, 1 / d);
      else {
        const perp = cruz(restar(P.b, P.a), restar(Q.b, Q.a));
        normal = norma(perp) > 1e-9 ? unitario(perp) : unitario(restar(A.env.c, B.env.c));
        if (punto(normal, restar(A.env.c, B.env.c)) < 0) normal = escalar(normal, -1);
      }
      Object.assign(salida, { prof, normal, punto: mezclar(pa, qb, 0.5), s, t, primA: P, primB: Q, puntoA: pa, puntoB: qb });
    }
  }
  return salida;
}

// ---------- Distancia con signo a un elipsoide ----------

/**
 * Distancia con signo de q (en el marco del elipsoide, centrado en el origen) a la superficie del
 * elipsoide de semiejes e. Negativa adentro. Exacta, por bisección (Eberly, «Distance from a point to an
 * ellipsoid»): para medir.
 */
export function sdElipsoide(q, e) {
  const orden = [0, 1, 2].sort((i, j) => e[j] - e[i]);
  const E = orden.map((i) => e[i]);
  const Y = orden.map((i) => Math.max(Math.abs(q[i]), 1e-10));
  const z = Y.map((y, i) => y / E[i]);
  const g = z[0] ** 2 + z[1] ** 2 + z[2] ** 2 - 1;
  if (Math.abs(g) < 1e-12) return 0;
  const r0 = (E[0] / E[2]) ** 2;
  const r1 = (E[1] / E[2]) ** 2;
  const n0 = r0 * z[0];
  const n1 = r1 * z[1];
  let s0 = z[2] - 1;
  let s1 = g < 0 ? 0 : Math.hypot(n0, n1, z[2]) - 1;
  let s = 0;
  for (let it = 0; it < 120; it++) {
    s = (s0 + s1) / 2;
    if (s === s0 || s === s1) break;
    const h = (n0 / (s + r0)) ** 2 + (n1 / (s + r1)) ** 2 + (z[2] / (s + 1)) ** 2 - 1;
    if (h > 0) s0 = s; else if (h < 0) s1 = s; else break;
  }
  const x = [(r0 * Y[0]) / (s + r0), (r1 * Y[1]) / (s + r1), Y[2] / (s + 1)];
  const d = Math.hypot(x[0] - Y[0], x[1] - Y[1], x[2] - Y[2]);
  return g < 0 ? -d : d;
}

/** Distancia con signo aproximada a un elipsoide (|u| − 1 entre su gradiente): exacta en la superficie, rápida. */
export function sdElipsoideRapida(q, e) {
  const u0 = q[0] / e[0];
  const u1 = q[1] / e[1];
  const u2 = q[2] / e[2];
  const alcance = Math.hypot(u0, u1, u2);
  if (alcance < 1e-9) return -Math.min(...e);
  const gradiente = Math.hypot(u0 / e[0], u1 / e[1], u2 / e[2]) / alcance;
  return (alcance - 1) / gradiente;
}

/** Esferas inscritas que rellenan un elipsoide de semiejes e (en su marco), en una rejilla de `paso`: [{c, r}]. */
export function esferasInscritas(e, paso) {
  const orden = [0, 1, 2].sort((i, j) => e[j] - e[i]);
  const [i0, i1] = orden; // el plano de los dos ejes mayores
  const salida = [];
  const n0 = Math.max(1, Math.round((2 * e[i0]) / paso));
  const n1 = Math.max(1, Math.round((2 * e[i1]) / paso));
  for (let a = 0; a <= n0; a++) {
    for (let b = 0; b <= n1; b++) {
      const c = [0, 0, 0];
      c[i0] = -e[i0] + (2 * e[i0] * a) / n0;
      c[i1] = -e[i1] + (2 * e[i1] * b) / n1;
      const d = -sdElipsoide(c, e);
      if (d > 0.15 * Math.min(...e)) salida.push({ c, r: d });
    }
  }
  return salida;
}

// ---------- Torso y pantalón: sólidos de revolución aplanados de frente a atrás ----------

/** Radio del perfil a la altura v (el perfil sube de abajo hacia arriba), o null fuera de él. */
function radioDelPerfil(v, perfil) {
  for (let i = 1; i + 1 < perfil.length; i++) {
    const [a0, a1] = perfil[i];
    const [b0, b1] = perfil[i + 1];
    if (v >= a1 && v <= b1 && b1 > a1) return a0 + ((b0 - a0) * (v - a1)) / (b1 - a1);
  }
  return null;
}

/**
 * Distancia con signo en 2D de (ρ, v) a un perfil de revolución [[r, y], ...] cerrado por el eje.
 * Devuelve {d, dir}: dir = (dρ, dv) unitario hacia afuera desde el punto más cercano del perfil.
 */
function sdPerfil(rho, v, perfil) {
  let mejor = Infinity;
  let dir = [1, 0];
  for (let i = 0; i + 1 < perfil.length; i++) {
    const [a0, a1] = perfil[i];
    const [b0, b1] = perfil[i + 1];
    const e0 = b0 - a0;
    const e1 = b1 - a1;
    const t = acotar(((rho - a0) * e0 + (v - a1) * e1) / Math.max(e0 * e0 + e1 * e1, 1e-12), 0, 1);
    const w0 = rho - (a0 + e0 * t);
    const w1 = v - (a1 + e1 * t);
    const d = Math.hypot(w0, w1);
    if (d < mejor) { mejor = d; dir = d > 1e-12 ? [w0 / d, w1 / d] : [1, 0]; }
  }
  // adentro: entre la altura de abajo y la de arriba, y más cerca del eje que el perfil a esa altura (el
  // perfil sube de abajo hacia arriba sin regresar)
  const r = v >= perfil[0][1] && v <= perfil.at(-1)[1] ? radioDelPerfil(v, perfil) : null;
  const dentro = r !== null && rho < r;
  return dentro ? { d: -mejor, dir: [-dir[0], -dir[1]] } : { d: mejor, dir };
}

/**
 * Distancia con signo (aproximada a primer orden, exacta de frente y de lado) de p al torso o al
 * pantalón: el perfil gira alrededor de y en el marco {centro, x, y, z} y se escala (k, k, kz).
 */
export function sdRevolucion(p, { centro, x, y, z, k, kz }, perfil) {
  const q = restar(p, centro);
  const u = punto(q, x) / k;
  const v = punto(q, y) / k;
  const w = punto(q, z) / kz;
  const rho = Math.hypot(u, w);
  const { d, dir } = sdPerfil(rho, v, perfil);
  const gu = rho > 1e-9 ? (dir[0] * u) / rho : dir[0];
  const gw = rho > 1e-9 ? (dir[0] * w) / rho : 0;
  const gv = dir[1];
  const primerOrden = d / Math.hypot(gu / k, gv / k, gw / kz);
  if (d >= 0) return primerOrden;
  // Adentro y lejos de la superficie el primer orden falla (en el eje elige salir de lado, a escala k,
  // cuando de frente, a escala kz, está más cerca): la salida más corta entre de frente, de lado y él.
  const r = radioDelPerfil(v, perfil);
  let salida = -primerOrden;
  if (r !== null && Math.abs(u) < r) salida = Math.min(salida, (Math.sqrt(r * r - u * u) - Math.abs(w)) * kz);
  if (r !== null && Math.abs(w) < r) salida = Math.min(salida, (Math.sqrt(r * r - w * w) - Math.abs(u)) * k);
  return -Math.max(salida, 0);
}

/** Distancia con signo de p a un cilindro con tapas de a a b y radio r (Quilez). */
export function sdCilindro(p, a, b, r) {
  const ba = restar(b, a);
  const pa = restar(p, a);
  const baba = punto(ba, ba);
  const paba = punto(pa, ba);
  const x = norma(restar(escalar(pa, baba), escalar(ba, paba))) - r * baba;
  const y = Math.abs(paba - baba * 0.5) - baba * 0.5;
  const x2 = x * x;
  const y2 = y * y * baba;
  const d = Math.max(x, y) < 0 ? -Math.min(x2, y2) : (x > 0 ? x2 : 0) + (y > 0 ? y2 : 0);
  return (Math.sign(d) * Math.sqrt(Math.abs(d))) / baba;
}

// ---------- Cabeza (crearCabeza de avatar.js, en radios de la cabeza) ----------

const ejesX = (angulo) => [[1, 0, 0], [0, Math.cos(angulo), Math.sin(angulo)], [0, -Math.sin(angulo), Math.cos(angulo)]]; // columnas
const PARTES_CABEZA = Object.entries(PIEZAS_CABEZA).filter(([n]) => n !== "cabello").map(([, pz]) => pz);
const CABELLO = { ...PIEZAS_CABEZA.cabello, ejes: ejesX(PIEZAS_CABEZA.cabello.giroX), borde: Math.cos(PIEZAS_CABEZA.cabello.casquete * Math.PI) };

/**
 * Distancia con signo (metros) de p a la cabeza dibujada (cráneo, mentón, nariz, orejas y el casquete
 * del cabello, tomado como sólido). `cab`: el marco de la cabeza (marcoCabeza de senalar.js).
 * `exacta`: con la distancia exacta a cada elipsoide (para medir); si no, la aproximada.
 */
export function sdCabeza(p, cab, exacta = false) {
  const sd = exacta ? sdElipsoide : sdElipsoideRapida;
  const q0 = restar(p, cab.centro);
  const q = [punto(q0, cab.x) / cab.radio, punto(q0, cab.arriba) / cab.radio, punto(q0, cab.adelante) / cab.radio];
  let d = Infinity;
  for (const parte of PARTES_CABEZA) d = Math.min(d, sd(restar(q, parte.centro), parte.radios));
  const h = restar(q, CABELLO.centro);
  const R = CABELLO.ejes;
  const hl = [punto(h, R[0]), punto(h, R[1]), punto(h, R[2])];
  const dEl = sd(hl, CABELLO.radios);
  const dPlano = CABELLO.borde * CABELLO.radios[1] - hl[1]; // el borde del casquete
  d = Math.min(d, Math.max(dEl, dPlano));
  return d * cab.radio;
}

// ---------- El cuerpo fijo: torso, pantalón, cuello y cabeza ----------

/**
 * Las piezas fijas del cuerpo como las dibuja actualizarCuerpo, a partir de `p(mp)` (puntos del cuerpo de
 * la pose) y del marco de la cabeza `cab` (marcoCabeza de senalar.js). Cada una: {sdf(p), env: {c, r}}.
 */
export function cuerpoFijo(p, cab, exacta = false) {
  const hombros = mezclar(p(11), p(12), 0.5);
  const k = norma(restar(p(11), p(12))) / 0.36;
  const x = unitario(restar(p(11), p(12)));
  const y = perpendicular(restar(hombros, mezclar(p(23), p(24), 0.5)), x, [0, 1, 0]);
  const marco = { centro: hombros, x, y, z: cruz(x, y), k, kz: k * APLANADO_TORSO };
  const baseCuello = sumar(hombros, [CUELLO.base[0] * k, CUELLO.base[1] * k, CUELLO.base[2]]);
  const arribaCuello = sumar(cab.centro, escalar(cab.arriba, -CUELLO.arriba * cab.radio));
  const radioCuello = CUELLO.radio * k;
  return {
    k, marco,
    torso: { sdf: (q) => sdRevolucion(q, marco, PERFIL_TORSO), env: { c: sumar(hombros, escalar(y, -0.22 * k)), r: 0.36 * k } },
    pantalon: { sdf: (q) => sdRevolucion(q, marco, PERFIL_PANTALON), env: { c: sumar(hombros, escalar(y, -0.73 * k)), r: 0.32 * k } },
    cuello: {
      sdf: (q) => sdCilindro(q, baseCuello, arribaCuello, radioCuello),
      env: { c: mezclar(baseCuello, arribaCuello, 0.5), r: norma(restar(arribaCuello, baseCuello)) / 2 + radioCuello },
      a: baseCuello, b: arribaCuello, radio: radioCuello,
    },
    cabeza: { sdf: (q) => sdCabeza(q, cab, exacta), env: { c: cab.centro, r: 1.25 * cab.radio } },
  };
}

/** Lo más que se hunde una pieza en un cuerpo con distancia con signo: max(r − sdf), muestreando cada primitiva cada `paso` m. */
export function profundidadEnSdf(A, fijo, paso = 0.004) {
  return contactoEnSdf(A, fijo, paso).prof;
}

/**
 * Como profundidadEnSdf, más dónde: {prof, punto, s, primA} (s: fracción de la primitiva de A). Si el cuerpo
 * trae `rapida` (una distancia aproximada), solo se mide con la exacta donde la rápida dice que está cerca.
 */
export function contactoEnSdf(A, { sdf, env, rapida = null }, paso = 0.004) {
  const salida = { prof: -Infinity, punto: null, s: 0, primA: null };
  if (env && norma(restar(A.env.c, env.c)) > A.env.r + env.r) return salida;
  if (rapida && rapida(A.env.c) > A.env.r + 0.03) return salida;
  for (const P of A.prims) {
    if (env && norma(restar(P.env.c, env.c)) > P.env.r + env.r) continue;
    if (rapida && rapida(P.env.c) > P.env.r + 0.03) continue;
    const largo = norma(restar(P.b, P.a));
    const n = Math.max(1, Math.ceil(largo / paso));
    for (let i = 0; i <= n; i++) {
      const t = largo > 0 ? i / n : 0;
      const r = P.ra + (P.rb - P.ra) * t;
      const c = mezclar(P.a, P.b, t);
      if (env && norma(restar(c, env.c)) > env.r + r) continue;
      if (rapida && rapida(c) > r + 0.02) continue;
      const prof = r - sdf(c);
      if (prof > salida.prof) Object.assign(salida, { prof, punto: c, s: t, primA: P });
      if (largo === 0) break;
    }
  }
  return salida;
}

/** Normal hacia afuera de un cuerpo con distancia con signo en q (diferencias centrales). */
export function normalDeSdf(sdf, q, h = 0.002) {
  const g = [0, 1, 2].map((i) => {
    const mas = [...q];
    const menos = [...q];
    mas[i] += h;
    menos[i] -= h;
    return sdf(mas) - sdf(menos);
  });
  return norma(g) > 1e-12 ? unitario(g) : [0, 0, 1];
}

// ---------- Las piezas que se mueven ----------

/**
 * Las piezas de un brazo como las dibuja actualizarCuerpo: `hombro` (el punto del hombro de la pose),
 * `hombros` (el centro de los dos), `codo`, `muneca` y la escala `k`. Devuelve {brazo (con la esfera del
 * hombro), brazoBajo (su cuarto de abajo y el codo: contra el torso, porque el hombro se mete en él a
 * propósito), antebrazo (con el puño de la manga y la esfera de la muñeca)}. `radioMuneca` (m, con hombros de
 * 0.36 m): el de la versión que se mide, si dibuja otra muñeca (herramientas/medir_cruces.mjs).
 */
export function piezasDelBrazo({ hombro, hombros, codo, muneca, k, radioMuneca = BRAZO.muneca }) {
  const hacia = unitario(restar(hombro, hombros));
  const articulacion = sumar(hombro, escalar(hacia, -BRAZO.adentroHombro * k));
  const esferaCodo = esfera(codo, BRAZO.codo * k);
  const rb = BRAZO.brazo * k;
  const ra = BRAZO.antebrazo * k;
  const rm = radioMuneca * k;
  return {
    articulacion,
    brazo: pieza("brazo", [esfera(sumar(articulacion, [0, -BRAZO.bajaHombro * k, 0]), BRAZO.hombro * k), prim(articulacion, codo, rb), { ...esferaCodo }]),
    brazoBajo: pieza("brazoBajo", [prim(mezclar(articulacion, codo, 0.75), codo, rb), { ...esferaCodo }]),
    antebrazo: pieza("antebrazo", [
      prim(codo, muneca, ra, rm), esfera(muneca, rm), prim(codo, mezclar(codo, muneca, BRAZO.largoPuno), BRAZO.puno * k),
    ]),
  };
}

const INSCRITAS = new Map();
/** Las esferas inscritas de cada volumen de la palma con la rejilla `paso` (en largos de palma), guardadas. */
function inscritasDePalma(paso) {
  if (!INSCRITAS.has(paso)) INSCRITAS.set(paso, VOLUMENES_PALMA.map(({ radios }) => esferasInscritas(radios, paso)));
  return INSCRITAS.get(paso);
}

/**
 * Las primitivas de una mano dibujada (actualizarMano de avatar.js): los volúmenes de la palma rellenos de
 * esferas inscritas (rejilla de `paso` largos de palma: 0.06 para medir, más gruesa para resolver), los
 * nudillos y las falanges que se afinan. `anatomica`: {puntos} de 21 puntos; `palma`: el largo de palma.
 */
export function primitivasMano(anatomica, esIzquierda, palma, paso = 0.06) {
  const { puntos } = anatomica;
  const L = palma;
  const marco = marcoMano(esIzquierda ? puntos.map(espejo) : puntos);
  const [x, y, z] = esIzquierda ? marco.map(espejo) : marco;
  const enMano = (v) => sumar(puntos[0], escalar(sumar(sumar(escalar(x, v[0]), escalar(y, v[1])), escalar(z, v[2])), L));
  const prims = [];
  const ejes = [cruz(y, z), y, z]; // como orientarObjeto en actualizarMano
  const inscritas = inscritasDePalma(paso);
  VOLUMENES_PALMA.forEach(({ centro }, i) => {
    const c0 = enMano(centro);
    for (const { c, r } of inscritas[i]) {
      const w = sumar(c0, escalar(sumar(sumar(escalar(ejes[0], c[0]), escalar(ejes[1], c[1])), escalar(ejes[2], c[2])), L));
      prims.push(esfera(w, r * L));
    }
  });
  for (const [a, b] of [[5, 9], [9, 13], [13, 17]]) prims.push(prim(puntos[a], puntos[b], RADIO_NUDILLOS * L));
  DEDOS.forEach((base, d) => {
    const radios = [0, 1, 2, 3].map((k) => RADIO_DEDO[d][0] * FINO ** k * L);
    for (let k = 0; k < 3; k++) prims.push(prim(puntos[base + k], puntos[base + k + 1], radios[k], radios[k] * FINO));
  });
  return prims;
}

/** La pieza de una mano dibujada (ver primitivasMano). */
export const piezaDeMano = (anatomica, esIzquierda, palma, paso = 0.06) => pieza("mano", primitivasMano(anatomica, esIzquierda, palma, paso));

// La palma para resolver (más rápida que las esferas inscritas): cada volumen de la palma como cápsulas por
// dentro de él, en el mismo marco (x, y, z de VOLUMENES_PALMA): [centro del volumen + desde, + hasta, radio].
const PALMA_GRUESA = [
  [0, [0, -0.29, 0], [0, 0.29, 0], 0.13], [0, [0.17, -0.22, 0], [0.17, 0.22, 0], 0.13], [0, [-0.17, -0.22, 0], [-0.17, 0.22, 0], 0.13],
  [1, [-0.11, 0, 0], [0.11, 0, 0], 0.13], [2, [0, -0.12, 0], [0, 0.12, 0], 0.12], [3, [0, -0.22, 0], [0, 0.22, 0], 0.1],
];

/**
 * La mano dibujada con menos primitivas, para resolver: la palma como 6 cápsulas dentro de sus volúmenes
 * (no sale de ellos más de lo que se dibuja), los nudillos y las falanges como al medir.
 */
export function primitivasManoGruesa(anatomica, esIzquierda, palma) {
  const { puntos } = anatomica;
  const L = palma;
  const marco = marcoMano(esIzquierda ? puntos.map(espejo) : puntos);
  const [x, y, z] = esIzquierda ? marco.map(espejo) : marco;
  const ejes = [cruz(y, z), y, z];
  const enMano = (v) => sumar(puntos[0], escalar(sumar(sumar(escalar(x, v[0]), escalar(y, v[1])), escalar(z, v[2])), L));
  const enVolumen = (i, v) => sumar(enMano(VOLUMENES_PALMA[i].centro), escalar(sumar(sumar(escalar(ejes[0], v[0]), escalar(ejes[1], v[1])), escalar(ejes[2], v[2])), L));
  const prims = PALMA_GRUESA.map(([i, a, b, r]) => prim(enVolumen(i, a), enVolumen(i, b), r * L));
  for (const [a, b] of [[5, 9], [9, 13], [13, 17]]) prims.push(prim(puntos[a], puntos[b], RADIO_NUDILLOS * L));
  DEDOS.forEach((base, d) => {
    const radios = [0, 1, 2, 3].map((k) => RADIO_DEDO[d][0] * FINO ** k * L);
    for (let k = 0; k < 3; k++) prims.push(prim(puntos[base + k], puntos[base + k + 1], radios[k], radios[k] * FINO));
  });
  return prims;
}


// ---------- La regla del cuerpo: un límite dentro del movimiento (N18, rondas 2 y 3) ----------
//
// Ninguna pieza de un brazo (mano, antebrazo, brazo) entra en el torso, el pantalón, el cuello, la cabeza ni en el
// otro brazo. Es parte de cómo se ELIGE cada brazo en cada instante (resolverCruces), una vez por clip (la primera vez
// que se usa la glosa) y una vez por transición (al armar la línea). Al dibujar solo se interpola lo que se guardó:
// `correcciones[m]` (cuánto se mueve la muñeca de la mano m respecto a donde la pone la seña) y `codos[m]` (el codo, en el
// círculo de los largos fijos).
//
// Cómo se elige un brazo en una secuencia (resolverSerie), en este orden:
//   1. La pose que pide el clip (la muñeca donde la pone la seña, más la tabla para señalar, y el codo del plan). Si así
//      nada choca, se queda tal cual: la seña no cambia.
//   2. La mano: si el clip la pide dentro del cuerpo o del otro brazo, se queda en la superficie, tocando.
//   3. El codo: el más cercano al del plan con el que el brazo y el antebrazo quedan fuera, elegido para toda la secuencia
//      de una vez (programación dinámica): no cambia de lado de golpe y no tuerce la mano si hay otro.
//   4. (Ronda 3) Donde ni así, el brazo se empuja EN ORDEN EN EL TIEMPO: cada instante sale de lo que tenía el anterior
//      (que se va quitando a lo más VELOCIDAD_CORRECCION) y, si algo entra, se empuja lo justo desde ahí (proyectar): el
//      antebrazo entero, la muñeca y el codo juntos; el brazo de arriba, primero solo el codo. Se prueban pocas
//      direcciones y se queda la que deja menos dentro por lo que cuesta, con la profundidad barata (de frente casi no se
//      ve: PESO_PROFUNDIDAD). Luego, de atrás hacia adelante, lo que pide un instante se empieza a poner antes, también
//      a lo más esa velocidad, y el codo a lo más VELOCIDAD_CODO_LINEAL.
// Entre los dos brazos: los instantes seguidos en que se tocan o casi forman un grupo y por grupo se decide UNA vez cuál
// va adelante: la profundidad del clip donde se cruzan los antebrazos (si no, donde se tocan; si no es clara, la de las
// muñecas); si el cuerpo ya empujó un brazo claramente hacia adelante, ese. El de atrás se elige solo con el cuerpo y el
// de adelante, con el cuerpo y el de atrás como obstáculos. Dos manos que se tocan de lado (palma con palma) se acomodan
// las dos, la mitad cada una, si así basta con poco (LATERAL_MAXIMO). La mano de la tabla o de una letra no se mueve.
// Después se revisa lo que de verdad se dibuja (la mano vuelta a limitar con el codo nuevo) y, entre cada par de muestras,
// lo que se interpola (afinar); lo que todavía entra se arregla con un arreglo chico (arregloChico) o, en el clip, se
// resuelve otra vez con más instantes. Al dibujar, solo una red de milímetros (ARREGLO_AL_DIBUJAR).
// (Parte 5, ronda 3 de la integrante) Dos cambios: el que se mueve es el que se aparta (CEDE: donde el de adelante está quieto en
// el clip y se movería mucho, se aparta el de atrás, que es el que se mueve); y dos manos que se tocan entre sí se separan en la
// dirección que en todo el grupo pide menos (LATERAL: un puño sobre la palma, hacia arriba), la que se mueve más que la otra.
// (Revisión de la ronda 3) Los dos se quedan solo si no empeoran (peorEnClip), en cada grupo y en toda la seña; si no, la seña
// queda exactamente como antes. La dirección nueva no se usa en grupos que llegan al primer o al último cuadro del clip.

// `activo: false`: como antes de N18 (largos de los datos y empujes por cuadro dibujado). `soloLargos: true`: largos
// fijos pero sin la regla (para medir qué hace cada parte). `escalonar: false`: sin escalonar los brazos en las
// transiciones con cruce (avatar.js, construirLinea).
// (ronda 4: `acercar`, la regla que acerca las manos que en el clip se apoyan una en otra; `delante`, que donde CEDE no puede
// pasar por detrás, el que se mueve pase por delante. Con las dos en false, y OPCIONES_MANO.formaEstable y
// orientacionCoherente en false, el avatar dibuja exactamente como en la ronda 3: tests/web/fixtures/huella_ronda3.json.
// `delante` está hecho pero APAGADO (revisión de la ronda 4): no ayuda en METRO (ahí sí se puede pasar por detrás) y su único
// efecto medido es AYUDAR de la animación publicada, que estaba aprobada y cambiaba 18 cm; ver NOTAS_ESTUDIO, N18, Parte 6)
export const OPCIONES_CRUCES = { activo: true, codos: true, soloLargos: false, escalonar: true, alDibujar: true, replanear: true, acercar: true, delante: false };
/**
 * (Ronda 4) Las manos que en el clip se apoyan una en otra se tocan también en lo dibujado (acercarManos). `casi` y `toca`:
 * un episodio del clip son las poses seguidas en que las manos (o una mano y el otro antebrazo) quedan a `casi` o menos, con
 * `tocaMinimo` segundos o más a `toca` o menos (a 15 cuadros/s, dos cuadros: así nunca se pegan manos que en el clip no llegan a
 * tocarse, ni las que solo se rozan un instante); `relativa`: solo donde en el clip una mano casi no se mueve respecto a la otra
 * (se apoyan, cepillan o cortan despacio; dos manos que pasan una junto a la otra, como en ACTOR, no); `maximo`: lo más que se
 * acerca una muñeca por esto.
 */
export const ACERCAR = { casi: 0.02, toca: 0.003, tocaMinimo: 0.1, relativa: 0.3, maximo: 0.04 };
export const HOLGURA_CRUCES = 0.0015; // m entre dos piezas al acomodarlas: se tocan sin atravesarse
export const TOLERANCIA_CRUCES = 0.003; // m: lo que se acepta al medir (las piezas para resolver son más gruesas)
export const VELOCIDAD_CORRECCION = 0.6; // m/s: lo más rápido que aparece o se quita lo que la regla mueve la muñeca
export const VELOCIDAD_CORRECCION_TRANSICION = 0.8; // m/s: en una transición (el brazo ya va rápido y sus extremos no cambian; ronda 3: antes 1.5, y con 2 cm de un cuadro al siguiente la mano daba giros)
export const VELOCIDAD_CODO = 2 * Math.PI; // rad/s: lo mismo para lo que se aparta el codo (360°/s)
const VELOCIDAD_CODO_LINEAL = 0.9; // m/s: lo más rápido que aparece o se quita lo que la regla aparta el codo (ronda 3)
const FACTIBLE = -0.0005; // m: con las piezas a más de esto, ya no chocan
const PASO_SDF = 0.012; // m entre muestras de una pieza contra el cuerpo (lo que se pierde entre dos, < 0.3 mm)
const BANDA_SDF = 0.005; // m: lo que queda más afuera que esto no se mide con detalle
const PASO_DESVIO = (12 * Math.PI) / 180; // rejilla de los codos que se prueban (y luego se afina a 1.5°)
const DESVIOS = [0, ...Array.from({ length: 8 }, (_, k) => [(k + 1) * PASO_DESVIO, -(k + 1) * PASO_DESVIO]).flat()]; // hasta ±96°
const DESVIOS_GRUESOS = DESVIOS.filter((_, j) => j === 0 || Math.ceil(j / 2) % 2 === 0); // (cada 24°, para buscar la muñeca)
const DESVIO_MAXIMO = 8 * PASO_DESVIO; // lo más que se aparta el codo del plan; más, se mueve la muñeca
const DESVIO_SUELTO = 2 * PASO_DESVIO; // lo más que se aparta en una pose suelta (al revisar, al afinar y al dibujar)
const CODO_AFUERA = 0.12; // m (como codoNatural: más cerca del centro del pecho, el codo se ve encogido)
const EMPUJES = [0.01, 0.02, 0.04, 0.08, 0.16, 0.32, 0.5]; // m: cuánto se prueba mover la muñeca si ningún codo alcanza (sin tope)
export const ARREGLO_CHICO = 0.03; // m: lo más que el arreglo de una pose suelta mueve una muñeca (arregloChico)
export const ARREGLO_AL_AFINAR = 0.08; // m: entre dos muestras guardadas, al afinar (desde lo interpolado, que ya casi cumple)
const ARREGLO_GRANDE = 0.25; // m: si con eso no, desde lo interpolado todavía (antes que la regla de una pose suelta)
export const ARREGLO_AL_DIBUJAR = 0.005; // m: y al dibujar
const ATRAS_MAXIMO = 0.5; // la muñeca nunca se mueve más hacia atrás que esto (componente −z de la dirección)
const CERCA_GRUPO = 0.01; // m: piezas de los dos brazos a menos de esto forman un grupo de contacto
// Ronda 3: mover la muñeca hacia adelante o hacia atrás casi no se ve de frente (y la profundidad es lo que MediaPipe
// mide peor); de lado o arriba y abajo cambia la seña. Al elegir hacia dónde moverla, un cm de profundidad cuenta esto.
const PESO_PROFUNDIDAD = 0.4;
const ZONA_PROFUNDIDAD = 0.015; // m: con menos diferencia de profundidad en el clip, no se sabe cuál va adelante
const LATERAL_MAXIMO = 0.08; // m: lo más que se separan dos manos lado a lado (la mitad cada una)
// Parte 5: dos manos que se tocan entre sí se separan en la dirección que en todo el grupo pide menos (direccionLateral, en
// resolverCruces): otra que la de antes solo si pide menos que `mejor` veces lo de antes; con ella, a lo más `alcance` (m);
// se prueba en hasta `muestras` poses del grupo (con menos de `muestrasMin`, como antes), y nunca una que vaya sobre todo
// hacia adelante o atrás (|z| > `profundidad`: una mano quedaría detrás de la otra), salvo que en el clip una pase junto a la
// otra (se mueven una respecto a la otra a más de `pasan`, m/s) y así pida menos de `frente` veces lo que pide de lado.
const LATERAL = { mejor: 0.75, alcance: 0.16, muestras: 10, muestrasMin: 3, profundidad: 0.7, pasan: 0.2, frente: 0.5 };
const CUERPO_DECIDE_ORDEN = 0.05; // m: con los brazos fuera del cuerpo, esta diferencia de profundidad decide el orden
const PESO_BRAZO_AL_ORDENAR = 0.05; // m que suma al orden adelante/atrás tocar el brazo del otro (ver ordenDe)
// Parte 5: el que se mueve es el que se aparta. Donde, si se aparta el de adelante, ese brazo se movería más de `desde` (m) con
// su muñeca casi quieta en el clip (menos de `quieto`, m/s) y el de atrás va al menos `razon` veces más rápido más `margen`
// (m/s), se aparta el de atrás (en esos instantes y `alrededor` s antes y después). Ver resolverCruces.
export const CEDE = { razon: 2, margen: 0.1, quieto: 0.15, desde: 0.05, alrededor: 0.2, ganancia: 0.6, parte: 0.85 };
// (Revisión de la ronda 3) CEDE y la dirección nueva de las manos se quedan solo si no empeoran el grupo ni la seña (peorQue y
// peorEnClip): lo que se nota que se apartan los brazos (costoDe) no crece más de SUMA_NUEVA (m), y entre dos poses seguidas
// el codo o lo que la regla mueve la muñeca no van más de SALTO_NUEVO (m/s) más rápido que antes (o que lo permitido:
// CODO_PERMITIDO y VELOCIDAD_CORRECCION).
const SUMA_NUEVA = 0.005;
const SALTO_NUEVO = 0.3;
const CODO_PERMITIDO = 1.5; // m/s: el codo puede ir así de rápido de más (lo que deja VELOCIDAD_CODO con el antebrazo de 25 cm)
const QUITA_BRINCO = 3; // lo nuevo «quita un brinco» si antes algo iba a más de 3 veces lo permitido y ahora a la mitad o menos
const GIRO_MANO_NUEVO = 360; // °/s: lo mismo para el giro de la mano (de más de lo que gira en el clip), en toda la seña
/** Lo más que se aparta una muñeca ({quieto, mueve} de comoQueda o de la calidad de una seña). */
const maximoDe = (x) => Math.max(...x.quieto, ...x.mueve);
/** Lo que se nota que la regla aparta los brazos: por brazo, lo que se aparta quieto, o la mitad de lo que se aparta moviéndose. */
const costoDe = (x) => [0, 1].reduce((t, i) => t + Math.max(x.quieto[i], x.mueve[i] / 2), 0);
const JUNTAR_GRUPOS = 0.3; // s: grupos más cerca que esto son uno solo (el mismo orden adelante/atrás)
const EXTENDER_GRUPO = 0.35; // s: el orden de un grupo vale también esto antes y después (ver gruposDeContacto)
const JUNTAR_EPISODIOS = 0.2; // s: episodios del codo más cerca que esto, con el mismo lado
const PESO_EXCESO = 1.5; // por rad² de mano fuera de sus topes (como en codoNatural)
const PENA_CHOQUE = 2; // lo que cuesta un codo con el que algo choca (habrá que mover la muñeca)...
const SUAVIZAR_CODO = 0.07; // s: ventana con que se promedia el codo elegido
const PENA_HONDO = 300; // ...más esto por metro de lo hondo
const MOVIMIENTO_PARA_MEDIO = 0.02; // m: entre dos cuadros del clip que se mueven más, se revisa el de en medio
const CERCA_MEDIO = 0.006; // m: o si en alguno de los dos algo queda a menos de esto del cuerpo
const CERCA_AFINAR = 0.025; // m: a menos de esto de algo, entre esa muestra y sus vecinas se revisa al interpolar
const CAMBIO_PARA_REPLANEAR = 0.03; // m: si la regla cambia más que esto después de planear las manos, se planean otra vez
const NIVELES_AFINAR = 3; // entre dos muestras, hasta 2³ = 8 veces más fino donde al interpolar algo entra
const CERO = [0, 0, 0];
const PIEZAS_BRAZO = ["brazo", "antebrazo", "mano"];
const RADIO_TORSO = Math.max(...PERFIL_TORSO.map(([r]) => r)); // (los radios más grandes de los perfiles, para la cota)
const RADIO_PANTALON = Math.max(...PERFIL_PANTALON.map(([r]) => r));
// Entre los dos brazos, de qué se encarga cada uno. El de adelante: que su mano y su antebrazo no entren en nada del
// otro, y su brazo no entre en el otro brazo. El de atrás: que su mano y su antebrazo no entren en el BRAZO del de
// adelante (el hombro no se mueve: lo que toca el brazo de arriba es lo que se aparta).
const PARES_ADELANTE = { mano: PIEZAS_BRAZO, antebrazo: PIEZAS_BRAZO, brazo: ["brazo"] };
const PARES_ATRAS = { mano: ["brazo"], antebrazo: ["brazo"], brazo: [] };

/** Distancia con signo rápida al torso o al pantalón: la sección horizontal como elipse (para filtrar). */
export function sdRevolucionRapida(q, { centro, x, y, z, k, kz }, perfil) {
  const d = restar(q, centro);
  const u = punto(d, x) / k;
  const v = punto(d, y) / k;
  const w = punto(d, z) / kz;
  const [abajo, arriba] = [perfil[1][1], perfil.at(-2)[1]];
  if (v < abajo) return (abajo - v) * k;
  if (v > arriba) return (v - arriba) * k;
  const r = radioDelPerfil(v, perfil) ?? 0;
  const rho = Math.hypot(u, w);
  if (rho < 1e-9) return -r * kz;
  return (rho - r) / Math.hypot(u / (rho * k), w / (rho * kz));
}

/**
 * El cuerpo fijo como una sola pieza con distancia con signo (la menor de torso, pantalón, cuello y cabeza; con
 * `torso: false`, sin el torso: para el brazo entero, cuyo hombro entra en el torso a propósito). En la juntura del
 * torso con el pantalón o del cuello con la cabeza la normal sale hacia afuera y no hacia la otra pieza. `rapida`
 * sirve de filtro (contactoEnSdf) y `salida(q)`, hacia dónde salir desde q.
 */
export function cuerpoUnido(fijo, { torso = true, cabeza = true } = {}) {
  const partes = ["torso", "pantalon", "cuello", "cabeza"].filter((nm) => (nm !== "torso" || torso) && (nm !== "cabeza" || cabeza)).map((nm) => fijo[nm]);
  const lejos = (q, env) => norma(restar(q, env.c)) - env.r;
  // (lejos, una cota por debajo: la distancia al cilindro que envuelve la pieza, que nunca dice más de lo que hay; la
  // sección horizontal como elipse sí exageraba, hasta el doble, junto a los hombros, donde el torso se curva)
  const { marco } = fijo;
  const cota = (q, perfil, rmax) => {
    const d = restar(q, marco.centro);
    const v = punto(d, marco.y) / marco.k;
    const rho = Math.hypot(punto(d, marco.x) / marco.k, punto(d, marco.z) / marco.kz);
    const fuera = Math.max(perfil[0][1] - v, v - perfil.at(-1)[1], 0) * marco.k;
    return Math.hypot(fuera, Math.max(0, rho - rmax) * Math.min(marco.k, marco.kz));
  };
  const tronco = (q, exacta) => {
    const cp = cota(q, PERFIL_PANTALON, RADIO_PANTALON);
    if (!torso) return !exacta || cp > 0.06 ? cp : fijo.pantalon.sdf(q);
    const ct = cota(q, PERFIL_TORSO, RADIO_TORSO);
    if (!exacta) return Math.min(ct, cp);
    return Math.min(ct > 0.06 ? ct : fijo.torso.sdf(q), cp > 0.06 ? cp : fijo.pantalon.sdf(q));
  };
  const cabezaYCuello = (q) => {
    let d = Infinity;
    for (const pz of cabeza ? [fijo.cuello, fijo.cabeza] : [fijo.cuello]) {
      const l = lejos(q, pz.env);
      d = Math.min(d, l > 0.05 ? l : pz.sdf(q));
    }
    return d;
  };
  const sdf = (q) => Math.min(tronco(q, true), cabezaYCuello(q));
  const rapida = (q) => Math.min(tronco(q, false), cabezaYCuello(q));
  // Hacia dónde salir desde q: cerca de la superficie, su normal; muy adentro (la normal de la superficie más
  // cercana puede apuntar hacia atrás, a cruzar todo el cuerpo), hacia afuera desde el eje: en el torso y el
  // pantalón, de lado y al frente (sin subir ni bajar); en el cuello, desde su eje; en la cabeza, desde su centro.
  const salida = (q) => {
    if (sdf(q) > -0.008) return normalDeSdf(sdf, q);
    const d = restar(q, marco.centro);
    const [lx, lz] = [punto(d, marco.x) / marco.k, punto(d, marco.z) / marco.kz];
    const cu = fijo.cuello;
    const ejeCuello = unitario(restar(cu.b, cu.a));
    const desdeCuello = restar(restar(q, cu.a), escalar(ejeCuello, punto(restar(q, cu.a), ejeCuello)));
    const opciones = [
      [Math.min(sdRevolucionRapida(q, marco, PERFIL_TORSO), sdRevolucionRapida(q, marco, PERFIL_PANTALON)), () => unitario(sumar(escalar(marco.x, lx / marco.k), escalar(marco.z, lz / marco.kz)))],
      [fijo.cuello.sdf(q), () => unitario(desdeCuello)],
      [cabeza ? fijo.cabeza.sdf(q) : Infinity, () => unitario(restar(q, fijo.cabeza.env.c))],
    ];
    const [, dir] = opciones.reduce((a, b) => (b[0] < a[0] ? b : a));
    const v = dir();
    return norma(v) > 1e-9 ? v : [0, 0, 1];
  };
  const c = escalar(partes.map((pz) => pz.env.c).reduce(sumar, [0, 0, 0]), 1 / partes.length);
  return { sdf, rapida, salida, env: { c, r: Math.max(...partes.map((pz) => norma(restar(pz.env.c, c)) + pz.env.r)) } };
}

/** Las piezas de un brazo en un estado {hombro, hombros, k, codo, muneca, mano, izquierda} (la mano con la rejilla gruesa). */
function piezasDeEstado(b, palma) {
  const pz = piezasDelBrazo(b);
  pz.mano = b.mano ? pieza("mano", primitivasManoGruesa(b.mano, b.izquierda, palma)) : null;
  return pz;
}

/** La muñeca `w` sin pasar del alcance del brazo (como calcularBrazo de avatar.js: 2 mm antes de estirarlo). */
function alAlcance(hombro, w, { brazo, antebrazo }) {
  const d = restar(w, hombro);
  const largo = norma(d);
  const alcance = brazo + antebrazo - 0.002;
  return largo > alcance ? sumar(hombro, escalar(d, alcance / largo)) : w;
}

/** Lo que «cuesta» mover la muñeca en la dirección unitaria `d` (ver PESO_PROFUNDIDAD). */
const costoDireccion = (d) => Math.hypot(d[0], d[1], PESO_PROFUNDIDAD * d[2]);

/**
 * Ronda 3: el ángulo del codo si el antebrazo entero se mueve con la muñeca (y no solo la muñeca): el codo de `alfa` con
 * la muñeca del clip, movido lo mismo que la muñeca hasta `w0`, en el círculo de los largos fijos. Así un antebrazo que
 * entra en algo a la mitad sale moviéndose lo que entra, y no el doble (lo que pide la palanca si solo se mueve la muñeca).
 */
function alfaArrastrado(ref, w0, alfa) {
  const circulo = (muneca) => ({ hombro: ref.hombro, muneca, brazo: ref.largos.brazo, antebrazo: ref.largos.antebrazo, polo: ref.polo });
  const m0 = alAlcance(ref.hombro, ref.muneca, ref.largos);
  const m1 = alAlcance(ref.hombro, w0, ref.largos);
  const codo0 = alfa != null ? codoEnAlfa(circulo(m0), alfa) : ref.codo;
  return codoCercano(circulo(m1), sumar(codo0, restar(m1, m0))).alfa;
}

/**
 * El brazo de referencia `ref` (de ctx.brazo, con sus piezas) con la muñeca en `w0` (sin pasar del alcance) y el codo
 * en el ángulo `alfa` de su círculo (largos fijos); la mano se traslada con la muñeca (la mano dibujada se vuelve a
 * poner al final con ctx.brazo).
 */
function ponerBrazo(ref, w0, alfa, manoPz = null) {
  const muneca = alAlcance(ref.hombro, w0, ref.largos);
  const circulo = { hombro: ref.hombro, muneca, brazo: ref.largos.brazo, antebrazo: ref.largos.antebrazo, polo: ref.polo };
  let codo;
  let a = alfa;
  if (a != null) codo = codoEnAlfa(circulo, a);
  else ({ codo, alfa: a } = codoCercano(circulo, ref.codo));
  const pz = piezasDelBrazo({ hombro: ref.hombro, hombros: ref.hombros, codo, muneca, k: ref.k });
  pz.mano = manoPz ?? trasladarPieza(ref.piezas?.mano ?? null, restar(muneca, ref.muneca));
  return { ref, hombro: ref.hombro, muneca, codo, alfa: a, piezas: pz };
}

/**
 * Lo más hondo que las `partes` del brazo `est` entran en el cuerpo o en las piezas `otro` del otro brazo:
 * {prof, parte, contra ("cuerpo", "sinTorso" o la pieza del otro), punto, normal (desde el otro brazo)}. El brazo
 * contra el torso, solo su cuarto de abajo y el codo (el hombro entra en el torso a propósito); contra lo demás, entero.
 */
function violacion(est, cuerpos, otro, partes, hasta = Infinity) {
  const piezasOtro = otro?.piezas ?? null;
  const pares = otro?.pares ?? PARES_ADELANTE;
  let peor = { prof: -Infinity, parte: null, contra: null, punto: null, normal: null };
  // (primero contra el otro brazo, que es barato; con `hasta`, se para en el primer choque más hondo que eso)
  if (piezasOtro) {
    for (const parte of partes) {
      const propia = est.piezas[parte];
      if (!propia) continue;
      for (const q of pares[parte] ?? []) {
        if (!piezasOtro[q]) continue;
        const c3 = contactoPiezas(propia, piezasOtro[q]);
        if (c3.prof > peor.prof) peor = { prof: c3.prof, parte, contra: q, punto: c3.puntoA, normal: c3.normal };
        if (peor.prof > hasta) return peor;
      }
    }
  }
  for (const parte of partes) {
    const pz = parte === "brazo" ? est.piezas.brazoBajo : est.piezas[parte];
    if (!pz) continue;
    // (la mano contra la cabeza la cuida la red de la cabeza de avatar.js con las piezas finas de la mano, la misma con
    // que la tabla para señalar toca: con la mano gruesa de aquí, una mano que toca la oreja se apartaba unos mm)
    const c = contactoCuerpo(pz, parte === "mano" ? cuerpos.sinCabeza : cuerpos.unido);
    if (c.prof > peor.prof) peor = { prof: c.prof, parte, contra: "cuerpo", punto: c.punto, normal: null };
    if (peor.prof > hasta) return peor;
    if (parte === "brazo") {
      const c2 = contactoCuerpo(est.piezas.brazo, cuerpos.sinTorso);
      if (c2.prof > peor.prof) peor = { prof: c2.prof, parte, contra: "sinTorso", punto: c2.punto, normal: null };
      if (peor.prof > hasta) return peor;
    }
  }
  return peor;
}

/**
 * Como contactoEnSdf, pero avanzando por cada primitiva a saltos donde está lejos del cuerpo (lo que la distancia
 * permite saltar sin que nada quede a menos de `banda`): lo que no se mide de cerca queda a más de `banda` afuera.
 */
function contactoCuerpo(A, { sdf }, paso = PASO_SDF, banda = BANDA_SDF) {
  const salida = { prof: -Infinity, punto: null, s: 0, primA: null };
  const dc = sdf(A.env.c);
  if (dc > A.env.r + banda) return { ...salida, prof: -(dc - A.env.r) };
  for (const P of A.prims) {
    const largo = Math.hypot(P.b[0] - P.a[0], P.b[1] - P.a[1], P.b[2] - P.a[2]);
    const rmax = Math.max(P.ra, P.rb);
    let t = 0;
    for (;;) {
      const u = largo > 0 ? t / largo : 0;
      const c = [P.a[0] + (P.b[0] - P.a[0]) * u, P.a[1] + (P.b[1] - P.a[1]) * u, P.a[2] + (P.b[2] - P.a[2]) * u];
      const d = sdf(c);
      const prof = P.ra + (P.rb - P.ra) * u - d;
      if (prof > salida.prof) { salida.prof = prof; salida.punto = c; salida.s = u; salida.primA = P; }
      if (largo === 0 || t >= largo) break;
      t = Math.min(largo, t + Math.max(paso, d - rmax - banda));
    }
  }
  return salida;
}

/**
 * Hacia dónde sacar el contacto `v` (de violacion): del cuerpo, su salida; del otro brazo, el lado por el que esa pareja de
 * piezas se toca en el clip (`otro.dirs`); si no, la normal del contacto (lo mínimo, y la pieza se queda de su lado: palma
 * con palma, de lado; un puño sobre la palma, arriba), salvo que la normal apunte hacia atrás (se cruzan: entonces por
 * delante, `u`). (Ronda 3: en la ronda 2 siempre por delante, y dos manos que se tocaban de lado 1 cm se apartaban 17 cm
 * hacia adelante.)
 */
function direccionDe(v, cuerpos, u, otro = null) {
  if (v.contra === "cuerpo") return cuerpos.unido.salida(v.punto);
  if (v.contra === "sinTorso") return cuerpos.sinTorso.salida(v.punto);
  const lado = otro?.dirs?.[`${v.parte}-${v.contra}`];
  if (lado) return lado;
  if (v.normal && v.normal[2] >= -0.3) return v.normal;
  return u ?? v.normal ?? [0, 0, 1];
}

/** El t más chico en (0, max] con g(t) ≤ −HOLGURA_CRUCES (avanzando a pasos y luego afinando); null si no hay. */
function avanzar(g, max = 0.4) {
  let bajo = 0;
  let alto = null;
  for (let t = 0.005; t <= max + 1e-9; t = t < 0.01 ? 0.01 : t + 0.01) {
    if (g(t) <= -HOLGURA_CRUCES) { alto = t; break; }
    bajo = t;
  }
  if (alto === null) return null;
  for (let k = 0; k < 6; k++) {
    const m = (bajo + alto) / 2;
    if (g(m) <= -HOLGURA_CRUCES) alto = m; else bajo = m;
  }
  return alto;
}

/**
 * Paso 2: la mano fuera del cuerpo y del otro brazo, moviendo la muñeca lo mínimo (del cuerpo, por su normal; del
 * otro brazo, en la dirección `u` del grupo, o por la normal del contacto). Con `fija` (la tabla, una letra), no se mueve.
 */
function despejarMano(ref, w0, alfa, cuerpos, otro, u, fija) {
  let est = ponerBrazo(ref, w0, alfa);
  if (!est.piezas.mano) return est;
  for (let it = 0; it < 12; it++) {
    const v = violacion(est, cuerpos, otro, ["mano"]);
    est.vMano = v;
    // (la mano de la tabla o de una letra no se mueve, salvo que de verdad esté adentro: la regla siempre gana)
    if (v.prof <= FACTIBLE || (fija && v.prof <= TOLERANCIA_CRUCES)) break;
    let w;
    // (del cuerpo: por la normal donde más se hunde; si se hunde mucho, desde el centro de la mano, que no cambia de
    // lado de un cuadro a otro ni saca la mano de lado cuando lo que se hunde son las puntas de los dedos)
    if (v.contra === "cuerpo") w = sumar(est.muneca, escalar(cuerpos.sinCabeza.salida(v.prof < 0.02 ? v.punto : est.piezas.mano.env.c), v.prof + HOLGURA_CRUCES));
    else {
      const dir = direccionDe(v, cuerpos, u, otro);
      const desde = est.muneca;
      const t = avanzar((s) => violacion(ponerBrazo(ref, sumar(desde, escalar(dir, s)), alfa), cuerpos, otro, ["mano"]).prof);
      w = sumar(desde, escalar(dir, t ?? Math.max(v.prof + HOLGURA_CRUCES, 0.01)));
    }
    const nuevo = ponerBrazo(ref, w, alfa);
    if (norma(restar(nuevo.muneca, est.muneca)) < 1e-5) break; // (en el alcance del brazo: ya no se puede)
    est = nuevo;
  }
  return est;
}

/**
 * Paso 3: con la muñeca puesta, el codo más cercano al de partida `alfa0` (y a `previo`) con el que el antebrazo y el
 * brazo quedan fuera, solo del lado `lado` (+1, −1; 0: cualquiera); a igualdad, el que no tuerce la mano (`exceso`) ni
 * sube el codo sobre el hombro. Devuelve {delta (lo que se aparta de alfa0), e (el estado), v (lo más hondo), imposible}.
 */
function elegirCodo(ref, est, alfa0, previo, cuerpos, otro, exceso, { lado = 0, soloMuneca = false, grueso = false, desvioMax = DESVIO_MAXIMO, ventana = Infinity } = {}) {
  const partes = ["antebrazo", "brazo"];
  const probar = (delta) => {
    const e = ponerBrazo(ref, est.muneca, alfa0 + delta, est.piezas.mano);
    e.vMano = est.vMano;
    return { delta, e, v: violacion(e, cuerpos, otro, partes, grueso ? FACTIBLE : Infinity) };
  };
  const r0 = probar(previo);
  if (r0.v.prof <= FACTIBLE && Math.abs(previo) < 1e-9) return r0;
  if (soloMuneca) return r0.v.prof <= FACTIBLE ? r0 : { ...r0, imposible: true };
  const geo = (d) => d * d + 2 * (d - previo) ** 2;
  const lista = (grueso ? DESVIOS_GRUESOS : DESVIOS).filter((d) => (!lado || d === 0 || Math.sign(d) === lado) && Math.abs(d) <= desvioMax + 1e-9 && Math.abs(d - previo) <= ventana + 1e-9);
  const orden = [...new Set([previo, ...lista])].sort((a, b) => geo(a) - geo(b));
  let mejor = null;
  let menosMalo = r0;
  for (const d of orden) {
    if (mejor && geo(d) >= mejor.costo) break;
    const r = d === previo ? r0 : probar(d);
    if (r.v.prof < menosMalo.v.prof) menosMalo = r;
    if (r.v.prof > FACTIBLE) continue;
    const costo = geo(d) + costoNatural(ref, r.e, exceso);
    if (!mejor || costo < mejor.costo) mejor = { ...r, costo };
  }
  return mejor ?? { ...menosMalo, imposible: true };
}

/** Lo que cuesta un codo además de apartarse: la mano torcida fuera de sus topes y, como codoNatural, el codo sobre el hombro o junto al centro del pecho. */
function costoNatural(ref, e, exceso) {
  const x = exceso ? exceso(e.muneca, e.codo) : 0;
  return PESO_EXCESO * x * x + 4000 * Math.max(0, e.codo[1] - ref.hombro[1]) ** 2 + 60 * Math.max(0, CODO_AFUERA - e.codo[0] * Math.sign(ref.polo[0])) ** 2;
}

/**
 * Los codos que sirven con la muñeca de `est`: si el del plan sirve, {cero}; si no, el más cercano de cada lado
 * ({mas, menos}: {delta, e, costo} o, si en ese lado ninguno sirve hasta ±96°, el menos malo con `malo: true}).
 */
function codosQueSirven(ref, est, alfa0, cuerpos, otro, exceso) {
  const probar = (delta) => {
    const e = ponerBrazo(ref, est.muneca, alfa0 + delta, est.piezas.mano);
    e.vMano = est.vMano;
    return { delta, e, v: violacion(e, cuerpos, otro, ["antebrazo", "brazo"]) };
  };
  const r0 = probar(0);
  if (r0.v.prof <= FACTIBLE) return { cero: r0 };
  const deUnLado = (s) => {
    let malo = r0;
    let menosMalo = r0;
    for (let k = 1; k * PASO_DESVIO <= DESVIO_MAXIMO + 1e-9; k++) {
      const r = probar(s * k * PASO_DESVIO);
      if (r.v.prof <= FACTIBLE) {
        let [ok, mal] = [r, malo];
        for (let j = 0; j < 3; j++) { const m = probar((ok.delta + mal.delta) / 2); if (m.v.prof <= FACTIBLE) ok = m; else mal = m; }
        return { ...ok, costo: ok.delta ** 2 + costoNatural(ref, ok.e, exceso) };
      }
      if (r.v.prof < menosMalo.v.prof) menosMalo = r;
      malo = r;
    }
    return { ...menosMalo, malo: true, costo: 10 };
  };
  return { r0, mas: deUnLado(1), menos: deUnLado(-1) };
}

/**
 * Paso 4: ningún codo alcanza: la muñeca se mueve lo mínimo hasta que alguno (del lado `lado`) sí. Se prueban pocas
 * direcciones (hacia afuera del contacto que queda, la del grupo, arriba, adelante, y primero la del cuadro anterior,
 * que se queda si no es mucho peor) y se queda la que menos tiene que moverse. Devuelve lo de elegirCodo y `dir`.
 */
function empujarMuneca(ref, est, r, alfa0, previo, cuerpos, otro, u, exceso, { lado = 0, dirPrevia = null, soloMuneca = false, desvioMax = DESVIO_MAXIMO, ventana = Infinity } = {}) {
  const dirs = [];
  for (const d of [dirPrevia, direccionDe(r.v, cuerpos, u, otro), u, r.v.normal, [0, 1, 0], [0, 0, 1]]) {
    if (!d || norma(d) < 1e-9) continue;
    const du = unitario(d);
    if (du[2] < -ATRAS_MAXIMO && !otro?.atras) continue; // (nunca hacia atrás: ahí está el cuerpo; salvo el de atrás que se aparta, Parte 5)
    if (!dirs.some((x) => punto(x, du) > 0.94)) dirs.push(du);
  }
  // (ronda 3: cada dirección también con el antebrazo entero movido con la muñeca, `arrastre`; y se queda la que menos
  // cuesta, con la profundidad barata: costoDireccion)
  const probar = (dir, t, grueso = true, arrastre = false) => {
    const w = sumar(est.muneca, escalar(dir, t));
    const a = arrastre ? alfaArrastrado(ref, w, r.e.alfa) : r.e.alfa;
    const e = despejarMano(ref, w, a, cuerpos, otro, u, false);
    if (!arrastre) return elegirCodo(ref, e, alfa0, previo, cuerpos, otro, exceso, { lado, grueso, soloMuneca, desvioMax, ventana });
    const x = elegirCodo(ref, e, a, 0, cuerpos, otro, exceso, { lado, grueso, soloMuneca: true });
    return { ...x, delta: envolverAngulo(x.e.alfa - alfa0) };
  };
  let mejor = null; // {dir, arrastre, peso, bajo, alto, x}
  let menosMalo = r;
  dirs.forEach((dir, j) => {
    const peso = costoDireccion(dir);
    for (const arrastre of [false, true]) {
      let bajo = 0;
      for (const t of EMPUJES) {
        // (la del cuadro anterior se queda salvo que otra necesite bastante menos)
        if (mejor && t * peso >= (j > 0 && dirPrevia && mejor.dir === dirs[0] ? 0.7 : 1) * mejor.alto * mejor.peso) break;
        const x = probar(dir, t, true, arrastre);
        if (!x.imposible) { mejor = { dir, arrastre, peso, bajo, alto: t, x }; break; }
        if (x.v.prof < menosMalo.v.prof) menosMalo = x;
        bajo = t;
      }
    }
  });
  if (!mejor) return { ...menosMalo, imposible: true, dir: null };
  for (let k = 0; k < 4; k++) {
    const m = (mejor.bajo + mejor.alto) / 2;
    const x = probar(mejor.dir, m, true, mejor.arrastre);
    if (!x.imposible) Object.assign(mejor, { alto: m, x }); else mejor.bajo = m;
  }
  const fino = probar(mejor.dir, mejor.alto, false, mejor.arrastre);
  return { ...(fino.imposible ? mejor.x : fino), dir: mejor.dir, arrastre: mejor.arrastre };
}

/**
 * Un brazo con la regla en toda una secuencia. `refs[f]`: el brazo como lo pide el clip; `obst[f]`: null o {piezas, pares, u}
 * (el otro brazo, si este va por delante de él o si debe apartarse de su brazo); `fijas[f]`: la mano no se mueve salvo que
 * no haya de otra; `extremo(f)`: no cambia (los extremos de una transición).
 *   1. En cada pose, la mano fuera y si el codo del plan sirve.
 *   2–3. El codo en toda la serie, de una vez (programación dinámica), a lo más VELOCIDAD_CODO.
 *   4–5. (Ronda 3) La muñeca y el codo, en orden en el tiempo desde la pose anterior (proyectar), y luego de atrás hacia
 *        adelante, para que nada aparezca de golpe; sin zigzag (1-2-1) donde así nada entra.
 * Devuelve por pose {est, delta, v, imposible} (o null sin mano).
 */
function resolverSerie(refs, alfa0, obst, cuerpos, fijas, exceso, tiempos, extremo, vmax = VELOCIDAD_CORRECCION, cache = null) {
  const n = refs.length;
  const a0 = refs.map((r, f) => (r?.mano ? alfa0[f] ?? r.alfa : null));
  const ponerCon = (f, d) => {
    const e = ponerBrazo(refs[f], info[f].est.muneca, a0[f] + d, info[f].est.piezas.mano);
    e.vMano = info[f].est.vMano;
    return e;
  };
  // (donde la tabla para señalar o una letra deciden el brazo, se acepta lo que se acepta al medir: TOLERANCIA_CRUCES)
  const umbral = (f) => (fijas[f] ? TOLERANCIA_CRUCES - 0.0005 : FACTIBLE);
  // 1. En cada pose, la mano fuera; y si el codo del plan sirve. (Lo de una serie anterior del mismo brazo, donde no hay
  //    otro brazo de por medio y el brazo es el mismo, se reusa: `cache`.)
  const info = refs.map((r, f) => {
    if (!r?.mano) return null;
    if (cache && !obst[f] && cache.refs[f] === r && !cache.obst[f]) return cache.info[f];
    if (extremo(f)) return { fijo: true, est: ponerBrazo(r, r.muneca, a0[f]) };
    const o = obst[f];
    const est = despejarMano(r, r.muneca, a0[f], cuerpos[f], o, o?.u ?? null, fijas[f]);
    const e0 = ponerBrazo(r, est.muneca, a0[f], est.piezas.mano);
    e0.vMano = est.vMano;
    const v0 = violacion(e0, cuerpos[f], o, ["antebrazo", "brazo"]);
    return { est, e0, v0, libre: v0.prof <= umbral(f) };
  });
  // 2–3. El codo en toda la serie, de una vez (programación dinámica sobre la rejilla de DESVIOS): en cada pose cuesta
  //    apartarse del plan, torcer la mano, subir el codo y, mucho más, que algo choque (ahí tendrá que moverse la
  //    muñeca); de una pose a la siguiente el codo cambia a lo más VELOCIDAD_CODO. Así no brinca de un lado a otro y
  //    empieza a apartarse antes de que haga falta. La rejilla solo se revisa cerca de donde el del plan no sirve.
  const delta = new Array(n).fill(0);
  const empujar = new Array(n).fill(false);
  const problema = info.map((x) => Boolean(x && !x.fijo && !x.libre));
  if (problema.some(Boolean)) {
    const J = [...DESVIOS].sort((a, b) => a - b);
    const cero = J.indexOf(0);
    // (las poses donde el del plan sirve se toman como libres: si en la rampa algún codo chocara, ahí se revisa al final)
    const conRejilla = problema;
    const malo = [];
    const costo = info.map((x, f) => {
      malo[f] = J.map(() => false);
      if (!x) return J.map(() => 0);
      if (x.rejilla) { malo[f] = x.rejilla.malo; return x.rejilla.costo; } // (de la serie anterior)
      if (x.fijo) return J.map((_, j) => (j === cero ? 0 : Infinity));
      if (!conRejilla[f]) return J.map((d) => d * d);
      return J.map((d, j) => {
        if (d === 0 && x.libre) return costoNatural(refs[f], x.e0, exceso[f]);
        const e = d === 0 ? x.e0 : ponerCon(f, d);
        const v = d === 0 ? x.v0 : violacion(e, cuerpos[f], obst[f], ["antebrazo", "brazo"], umbral(f)); // (basta saber si choca)
        const choca = v.prof > umbral(f);
        malo[f][j] = choca;
        return d * d + costoNatural(refs[f], e, exceso[f]) + (choca ? PENA_CHOQUE + PENA_HONDO * v.prof : 0);
      });
    });
    costo.forEach((c, f) => { if (conRejilla[f] && info[f] && !info[f].rejilla) info[f].rejilla = { costo: c, malo: malo[f] }; });
    const V = costo.map((c) => [...c]);
    const de = costo.map(() => J.map(() => 0));
    for (let f = 1; f < n; f++) {
      // (ronda 3: con muestras muy juntas, un paso de la rejilla por muestra dejaba al codo ir más rápido que VELOCIDAD_CODO:
      // lo que pasa de ella cuesta mucho)
      const permitido = (VELOCIDAD_CODO * (tiempos[f] - tiempos[f - 1])) / PASO_DESVIO;
      const pasos = Math.max(1, Math.floor(permitido + 1e-6));
      for (let j = 0; j < J.length; j++) {
        let mejor = Infinity;
        for (let k = Math.max(0, j - pasos); k <= Math.min(J.length - 1, j + pasos); k++) {
          const c = V[f - 1][k] + 0.05 * (J[j] - J[k]) ** 2 + 20 * Math.max(0, Math.abs(j - k) - permitido) ** 2;
          if (c < mejor) { mejor = c; de[f][j] = k; }
        }
        V[f][j] = costo[f][j] + mejor;
      }
    }
    let j = V[n - 1].indexOf(Math.min(...V[n - 1]));
    for (let f = n - 1; f >= 0; f--) {
      delta[f] = J[j];
      empujar[f] = Boolean(info[f] && !info[f].fijo && (malo[f][j] || (J[j] === 0 && !info[f].libre)));
      if (f > 0) j = de[f][j];
    }
  }
  // (y suave: promedio con las poses vecinas, así el codo no arranca ni frena de golpe; donde así algún codo ya no
  // sirve, la muñeca lo cubre, paso 4)
  const suave = delta.map((d, f) => {
    if (!info[f] || info[f].fijo) return d;
    let [suma, peso] = [0, 0];
    for (let g = 0; g < n; g++) {
      const dt = Math.abs(tiempos[g] - tiempos[f]);
      if (dt > SUAVIZAR_CODO || !info[g]) continue;
      const w = 1 - dt / SUAVIZAR_CODO;
      suma += w * delta[g];
      peso += w;
    }
    return peso > 0 ? suma / peso : d;
  });
  // 4–5 (ronda 3). La muñeca y el codo, EN ORDEN EN EL TIEMPO, desde lo de la pose anterior (como se mueve un brazo de
  // verdad): cada pose sale de lo que tenía la anterior, que se va quitando a lo más vmax, y si así algo entra, se
  // empuja lo justo desde ahí (proyectar). Así una pose nunca elige otra dirección que su vecina (en la ronda 2 cada pose
  // se resolvía sola y luego se suavizaba: entre dos que empujaban en direcciones distintas había brincos de 25 cm, y
  // acercarlas las metía en otra cosa). Luego, de atrás hacia adelante, lo que pide una pose se empieza a poner antes (a
  // lo más vmax), para que no aparezca de golpe; y otra vez hacia adelante, por si eso movió algo.
  // El estado de cada pose: `w` (la muñeca) y `off` (cuánto se aparta el codo del de la programación dinámica, como
  // vector: el codo es el punto del círculo de los largos fijos más cercano al del plan más `off`).
  const circuloDe = (r, w) => ({ hombro: r.hombro, muneca: alAlcance(r.hombro, w, r.largos), brazo: r.largos.brazo, antebrazo: r.largos.antebrazo, polo: r.polo });
  const poner = (f, w, off) => {
    const r = refs[f];
    const circ = circuloDe(r, w);
    const base = codoEnAlfa(circ, a0[f] + suave[f]);
    const { alfa } = norma(off) > 1e-9 ? codoCercano(circ, sumar(base, off)) : { alfa: a0[f] + suave[f] };
    return despejarMano(r, w, alfa, cuerpos[f], obst[f], obst[f]?.u ?? null, fijas[f]);
  };
  const malo = (f, e) => violacion(e, cuerpos[f], obst[f], ["antebrazo", "brazo"]);
  // (cuánto se apartó el codo de su base, como vector, para pasarlo a la pose siguiente)
  const offDe = (f, e) => restar(e.codo, codoEnAlfa(circuloDe(refs[f], e.muneca), a0[f] + suave[f]));
  // Un paso de empuje desde (w, off) en la dirección `dir` lo justo para lo hondo de `v`: el brazo de arriba, primero solo
  // el codo (la muñeca, la seña, no se mueve) y, si el círculo de los largos no alcanza, también la muñeca; el antebrazo,
  // entero (la muñeca y el codo lo mismo); con la mano de la tabla o de una letra, solo el codo.
  const paso = (f, w, off, e, v, dir) => {
    const largo = v.prof + HOLGURA_CRUCES;
    const d = escalar(dir, largo);
    if (v.parte === "brazo") {
      const prueba = poner(f, w, sumar(off, d));
      const logrado = punto(restar(prueba.codo, e.codo), dir);
      if (logrado >= 0.6 * largo || fijas[f]) return [w, sumar(off, d), prueba];
      const w2 = sumar(w, escalar(dir, largo - Math.max(0, logrado)));
      return [w2, sumar(off, d), poner(f, w2, sumar(off, d))];
    }
    const w2 = fijas[f] ? w : sumar(w, d);
    return [w2, sumar(off, d), poner(f, w2, sumar(off, d))];
  };
  // proyectar: desde (w0, off0), empujar lo justo hasta que nada entre. En cada paso, contra el cuerpo, se prueban unas
  // pocas direcciones (la del contacto, hacia adelante y en la que ya venía la muñeca) y se queda la que deja menos dentro
  // por lo que cuesta (la profundidad, barata: costoDireccion): así un codo metido en el costado sale hacia adelante, como
  // al cruzar los brazos, y no se lleva la muñeca 40 cm hacia un lado.
  const proyectar = (f, w0, off0) => {
    let [w, off] = [w0, off0];
    let e = poner(f, w, off);
    let v = malo(f, e);
    const c0 = restar(w0, refs[f].muneca);
    const previa = norma(c0) > 0.002 ? unitario(c0) : null;
    for (let it = 0; it < 14 && v.prof > umbral(f); it++) {
      const dirs = [];
      const agregar = (x) => {
        if (!x || norma(x) < 1e-9) return;
        let u = unitario(x);
        if (u[2] < -ATRAS_MAXIMO && !obst[f]?.atras) u = unitario(sumar(u, [0, 0, 1])); // (Parte 5: el de atrás que se aparta sí puede ir hacia atrás; si ahí está el cuerpo, la regla no lo deja entrar)
        if (!dirs.some((y) => punto(y, u) > 0.97)) dirs.push(u);
      };
      agregar(direccionDe(v, cuerpos[f], obst[f]?.u ?? null, obst[f]));
      // (también hacia adelante, en la que ya venía y, contra el otro brazo, por delante de él (`u`): se queda la que deja
      // menos dentro por lo que cuesta. Una mano que se apoya en el otro antebrazo sale por su lado, que la deja fuera con
      // un paso; dos antebrazos en X, por delante, porque por abajo habría que pasar todo el antebrazo: en ABRAZAR la mano
      // bajaba 33 cm)
      agregar([0, 0, 1]);
      agregar(previa);
      if (v.contra !== "cuerpo" && v.contra !== "sinTorso") agregar(obst[f]?.u);
      let mejor = null;
      for (const dir of dirs) {
        const [w2, off2, e2] = paso(f, w, off, e, v, dir);
        const v2 = malo(f, e2);
        const costo = Math.max(v2.prof, 0) * 3 + costoDireccion(restar(w2, w)) + 0.3 * costoDireccion(restar(off2, off));
        if (!mejor || costo < mejor.costo) mejor = { w: w2, off: off2, e: e2, v: v2, costo };
        // (si la primera, la del contacto, ya lo deja fuera y casi no mueve de lado, esa: probar las demás cuesta tiempo)
        if (mejor.v.prof <= umbral(f) && costoDireccion(restar(mejor.w, w)) <= 0.6 * norma(restar(mejor.w, w)) + 1e-9) break;
      }
      ({ w, off, e, v } = mejor);
    }
    const vm = e.vMano ?? { prof: -Infinity };
    return { est: e, delta: envolverAngulo(e.alfa - a0[f]), v: vm.prof > v.prof ? vm : v, imposible: v.prof > umbral(f) || vm.prof > FACTIBLE };
  };
  const sal = refs.map(() => null);
  const libreDe = (f) => info[f] && !info[f].fijo;
  const cDe = (f) => restar(sal[f].est.muneca, refs[f].muneca);
  // hacia adelante: desde lo de la anterior, que se quita a lo más vmax
  let previa = null;
  for (let f = 0; f < n; f++) {
    if (!info[f]) { previa = null; continue; }
    if (info[f].fijo) { sal[f] = { est: info[f].est, delta: 0, v: null, imposible: false }; previa = null; continue; }
    let [c0, off0] = [CERO, CERO];
    if (previa !== null && sal[previa]) {
      const dt = tiempos[f] - tiempos[previa];
      const [c, o] = [cDe(previa), offDe(previa, sal[previa].est)];
      const k = (x, quita) => (norma(x) > quita ? escalar(x, 1 - quita / norma(x)) : CERO);
      [c0, off0] = [k(c, vmax * dt), k(o, VELOCIDAD_CODO_LINEAL * dt)];
    }
    sal[f] = proyectar(f, sumar(refs[f].muneca, c0), off0);
    previa = f;
  }
  // de atrás hacia adelante (que lo que pide una pose empiece antes) y otra vez hacia adelante (que se quite despacio),
  // cada pose desde la vecina, acercada a lo más vmax
  const acercarA = (f, g) => {
    if (!libreDe(f) || !sal[f] || !sal[g]) return false;
    const dt = Math.abs(tiempos[g] - tiempos[f]);
    const [cf, cg] = [cDe(f), cDe(g)];
    const [of, og] = [offDe(f, sal[f].est), offDe(g, sal[g].est)];
    const d = restar(cf, cg);
    const dOff = restar(of, og);
    // (la muñeca a lo más vmax y el codo a lo más VELOCIDAD_CODO_LINEAL: en DERECHA el codo pasaba de atrás del cuerpo a
    // adelante en dos cuadros, y al interpolar atravesaba el pecho)
    const razon = Math.max(norma(d) / (vmax * dt + 1e-9), norma(dOff) / (VELOCIDAD_CODO_LINEAL * dt + 1e-9));
    if (razon <= 1 + 1e-6) return false;
    // (solo si la vecina pide más: lo que pide esta no se quita, se agrega lo de la vecina)
    if (norma(cg) + norma(og) <= norma(cf) + norma(of)) return false;
    const k = 1 / razon;
    sal[f] = proyectar(f, sumar(refs[f].muneca, sumar(cg, escalar(d, k))), sumar(og, escalar(dOff, k)));
    return true;
  };
  // (en una transición, su final no cambia: lo que la regla mueve tiene que haberse quitado al llegar, a lo más vmax;
  // si no, en la última muestra brincaba al final de la transición. Donde quitarlo así mete algo, se empuja desde ahí.)
  if (n > 1 && info[n - 1]?.fijo) {
    for (let f = n - 2; f >= 0 && libreDe(f) && sal[f]; f--) {
      const dt = tiempos[n - 1] - tiempos[f];
      const [c, o] = [cDe(f), offDe(f, sal[f].est)];
      const [mc, mo] = [vmax * dt, VELOCIDAD_CODO_LINEAL * dt];
      if (norma(c) <= mc + 1e-6 && norma(o) <= mo + 1e-6) break;
      const k = (x, m) => (norma(x) > m ? escalar(x, m / norma(x)) : x);
      sal[f] = proyectar(f, sumar(refs[f].muneca, k(c, mc)), k(o, mo));
    }
  }
  for (let vuelta = 0; vuelta < 3; vuelta++) {
    let cambio = false;
    for (let f = n - 2; f >= 0; f--) cambio = acercarA(f, f + 1) || cambio;
    for (let f = 1; f < n; f++) cambio = acercarA(f, f - 1) || cambio;
    if (!cambio) break;
  }
  // y sin zigzag: cada pose, el promedio con sus vecinas (1-2-1), si así nada entra (empujar pose por pose a veces deja
  // una pose un poco más lejos que sus dos vecinas, y eso al dibujar se veía como un giro de la mano)
  for (let vuelta = 0; vuelta < 2; vuelta++) {
    const cs = sal.map((x, f) => (x ? cDe(f) : null));
    const os = sal.map((x, f) => (x ? offDe(f, x.est) : null));
    for (let f = 1; f + 1 < n; f++) {
      if (!libreDe(f) || !cs[f - 1] || !cs[f + 1] || !cs[f]) continue;
      const prom = (v) => escalar(sumar(sumar(v[f - 1], v[f + 1]), escalar(v[f], 2)), 0.25);
      const [c, o] = [prom(cs), prom(os)];
      if (norma(restar(c, cs[f])) < 1e-4 && norma(restar(o, os[f])) < 1e-4) continue;
      const e = poner(f, sumar(refs[f].muneca, c), o);
      const v = malo(f, e);
      if (v.prof > umbral(f) || (e.vMano?.prof ?? -Infinity) > umbral(f)) continue;
      sal[f] = { est: e, delta: envolverAngulo(e.alfa - a0[f]), v: (e.vMano?.prof ?? -Infinity) > v.prof ? e.vMano : v, imposible: false };
    }
  }
  sal.cache = { refs, obst, info };
  return sal;
}

/** Un brazo con la regla en una sola pose (pasos 1–4), desde `ref` (su codo en `a0`; el codo se aparta solo del lado `lado`, si no es 0). */
function unBrazo(ref, a0, cuerpos, otro, fija, exceso, lado = 0) {
  if (!ref?.mano) return { est: ref, delta: 0, v: null, imposible: false };
  const est = despejarMano(ref, ref.muneca, a0, cuerpos, otro, otro?.u ?? null, fija);
  // (en una pose suelta el codo se aparta poco, DESVIO_SUELTO: que no brinque respecto a las poses vecinas, que ya se
  // resolvieron; si no alcanza, se mueve la muñeca)
  let x = elegirCodo(ref, est, a0, 0, cuerpos, otro, exceso, { lado, desvioMax: DESVIO_SUELTO });
  if (x.imposible) x = empujarMuneca(ref, est, x, a0, 0, cuerpos, otro, otro?.u ?? null, exceso, { lado, desvioMax: DESVIO_SUELTO });
  const vm = x.e.vMano ?? { prof: -Infinity };
  return { est: x.e, delta: x.delta, v: vm.prof > x.v.prof ? vm : x.v, imposible: Boolean(x.imposible) || vm.prof > FACTIBLE };
}

/**
 * La regla en una sola pose (para revisar lo que de verdad se dibuja): cada brazo con el cuerpo y, si se tocan entre
 * ellos, el de adelante (`orden`: {F, u, dirs} de su grupo; si no hay, el de adelante en esta pose) por delante del
 * otro, y el de atrás fuera del brazo del de adelante. `refs[i]`: el brazo como se dibuja, con sus piezas; `lados[i]`:
 * de qué lado puede apartarse el codo (0: cualquiera). Devuelve por brazo {est, delta, v, imposible}.
 */
export function reglaEnPose(refs, cuerpos, fijas, exceso, orden = null, lados = [0, 0]) {
  const a0 = refs.map((r) => r?.alfa ?? 0);
  const S = [0, 1].map((i) => unBrazo(refs[i], a0[i], cuerpos, null, fijas[i], exceso[i], lados[i]));
  if (!S[0].est?.piezas?.mano || !S[1].est?.piezas?.mano) return S;
  if (honduraEntre(S[0].est.piezas, S[1].est.piezas) <= FACTIBLE) return S;
  let o = orden;
  if (!o) {
    const g = ordenDe(contactosDe({ ...refs[0], piezas: S[0].est.piezas }, { ...refs[1], piezas: S[1].est.piezas }));
    o = { F: g.frente, u: g.u, dirs: g.dirs };
    if (fijas[o.F] && !fijas[1 - o.F]) o = { F: 1 - o.F, u: escalar(o.u, -1), dirs: null };
  }
  const [F, B] = [o.F, 1 - o.F];
  for (let ronda = 0; ronda < 2; ronda++) {
    S[F] = unBrazo(refs[F], a0[F], cuerpos, { piezas: S[B].est.piezas, pares: PARES_ADELANTE, u: o.u, dirs: o.dirs }, fijas[F], exceso[F], lados[F]);
    const atras = { piezas: S[F].est.piezas, pares: PARES_ATRAS, u: null };
    if (violacion(S[B].est, cuerpos, atras, ["mano", "antebrazo"]).prof <= FACTIBLE) break;
    S[B] = unBrazo(refs[B], a0[B], cuerpos, atras, fijas[B], exceso[B], lados[B]);
  }
  return S;
}

/**
 * Ronda 3: un arreglo CHICO de una pose suelta, para lo que queda al interpolar entre dos muestras guardadas (al afinar)
 * y al dibujar: cada brazo que entra en algo se mueve lo mínimo desde donde está (por la normal del contacto, hacia
 * adelante o, entre los brazos, en la dirección `orden.u` del de adelante), con su codo en el mismo ángulo o moviendo el
 * antebrazo entero, sin pasar de `max`. `refs[i]`: el brazo como se dibuja, con sus piezas. Devuelve por brazo
 * {d (lo que se mueve la muñeca), alfa} o null si con `max` no alcanza (entonces no se toca nada: nunca un empuje grande
 * fuera de la serie, que es lo que metía brincos).
 */
export function arregloChico(refs, cuerpos, fijas, orden = null, max = ARREGLO_CHICO, conOtro = false) {
  const est = refs.map((r) => (r?.piezas?.mano ? ponerBrazo(r, r.muneca, r.alfa, r.piezas.mano) : null));
  const salida = refs.map((r) => (r ? { d: CERO, alfa: r.alfa } : null));
  const enCuerpo = (e) => violacion(e, cuerpos, null, PIEZAS_BRAZO);
  const entre = () => (est[0] && est[1] ? honduraEntre(est[0].piezas, est[1].piezas) : -Infinity);
  const tolerancia = (i) => (fijas[i] ? TOLERANCIA_CRUCES - 0.0005 : FACTIBLE);
  for (let it = 0; it < 8; it++) {
    const vc = est.map((e) => (e ? enCuerpo(e) : null));
    const ve = entre();
    const malos = [0, 1].filter((i) => est[i] && vc[i].prof > tolerancia(i));
    if (!malos.length && ve <= FACTIBLE) return salida;
    // entre los brazos, se mueve el de adelante (o el que no deciden la tabla o una letra)
    // (y si el de adelante no puede, el otro)
    let quien = malos;
    let alterno = null;
    if (!malos.length) {
      // (Parte 5: si en ese grupo se aparta el de atrás, `cede`, primero él)
      let F = orden?.cede ? 1 - orden.F : orden?.F ?? 0;
      if (fijas[F] && !fijas[1 - F]) F = 1 - F;
      const libres = [F, 1 - F].filter((i) => !fijas[i]);
      if (!libres.length) return null;
      [quien, alterno] = [[libres[0]], conOtro ? libres[1] ?? null : null];
    }
    for (let q = 0; q < quien.length; q++) {
      const i = quien[q];
      const r = refs[i];
      const e = est[i];
      const otro = est[1 - i];
      const v = vc[i].prof > tolerancia(i) ? vc[i] : null;
      const dirs = [];
      const cede = Boolean(orden?.cede && i === 1 - orden.F);
      const agregar = (x) => { if (x && norma(x) > 1e-9) { const u = unitario(x); if ((u[2] >= -ATRAS_MAXIMO || cede) && !dirs.some((y) => punto(y, u) > 0.94)) dirs.push(u); } };
      if (v) agregar(v.contra === "sinTorso" ? cuerpos.sinTorso.salida(v.punto) : cuerpos.unido.salida(v.punto));
      if (!v && otro) {
        const c = paresEntreBrazos(i === 0 ? e.piezas : otro.piezas, i === 0 ? otro.piezas : e.piezas, 0).sort((x, y) => y.prof - x.prof)[0];
        if (c) agregar(escalar(c.normal, i === 0 ? 1 : -1));
        agregar(orden?.F === i ? orden.u : cede ? escalar(orden.u, -1) : null);
      }
      agregar([0, 0, 1]);
      let mejor = null;
      const bien = (x) => enCuerpo(x).prof <= tolerancia(i) && (!otro || honduraEntre(i === 0 ? x.piezas : otro.piezas, i === 0 ? otro.piezas : x.piezas) <= FACTIBLE);
      for (const dir of dirs) {
        for (const arrastre of [false, true]) {
          for (const t of [0.001, 0.002, 0.004, 0.007, 0.011, 0.016, 0.022, 0.03, 0.04, 0.055, 0.075, 0.1, 0.13, 0.17, 0.22].filter((x) => x <= max + 1e-9)) {
            if (mejor && t * costoDireccion(dir) >= mejor.costo) break;
            const w = sumar(e.muneca, escalar(dir, t));
            const a = arrastre ? alfaArrastrado({ ...r, muneca: e.muneca, codo: e.codo }, w, e.alfa) : e.alfa;
            const x = ponerBrazo(r, w, a);
            if (bien(x)) { mejor = { x, costo: t * costoDireccion(dir) }; break; }
          }
        }
      }
      if (!mejor || norma(restar(mejor.x.muneca, r.muneca)) > max + 1e-9) {
        if (alterno !== null && !quien.includes(alterno)) { quien.push(alterno); continue; }
        return null;
      }
      est[i] = mejor.x;
      salida[i] = { d: restar(mejor.x.muneca, r.muneca), alfa: mejor.x.alfa };
    }
  }
  return null;
}

/** El cuerpo fijo para la regla: {unido, sinTorso} (cuerpoUnido con y sin el torso). */
export function cuerposDeRegla(fijo) {
  return { unido: cuerpoUnido(fijo), sinTorso: cuerpoUnido(fijo, { torso: false }), sinCabeza: cuerpoUnido(fijo, { cabeza: false }) };
}

/** Si el brazo `b` (como se dibuja, con piezas) o el par entra en algo: lo más hondo (m). */
export function honduraDePose(brazos, cuerpos, fijas = [false, false]) {
  let max = -Infinity;
  brazos.forEach((b, i) => {
    if (!b?.piezas?.mano) return;
    // (un brazo que deciden la tabla o una letra, con lo que se acepta al medir)
    const v = violacion(ponerBrazo(b, b.muneca, b.alfa), cuerpos, null, PIEZAS_BRAZO).prof;
    max = Math.max(max, fijas[i] ? v - (TOLERANCIA_CRUCES - 0.0005 - FACTIBLE) : v);
  });
  if (brazos[0]?.piezas?.mano && brazos[1]?.piezas?.mano) max = Math.max(max, honduraEntre(brazos[0].piezas, brazos[1].piezas));
  return max;
}

export { piezasDeEstado };

/** Lo más hondo entre las piezas de dos brazos (`de` del primero contra `contra` del segundo). */
function honduraEntre(I, D, de = PIEZAS_BRAZO, contra = PIEZAS_BRAZO) {
  let max = -Infinity;
  for (const a of de) for (const b of contra) if (I[a] && D[b]) max = Math.max(max, profundidadPiezas(I[a], D[b]));
  return max;
}

/** Los contactos entre las piezas del brazo izquierdo `I` y las del derecho `D` (normal de D hacia I). */
function paresEntreBrazos(I, D, cerca = CERCA_GRUPO) {
  const salida = [];
  for (const a of PIEZAS_BRAZO) {
    for (const b of PIEZAS_BRAZO) {
      if (!I[a] || !D[b]) continue;
      const c = contactoPiezas(I[a], D[b]);
      if (c.prof > -cerca) salida.push({ ...c, a, b });
    }
  }
  return salida;
}

/** (Parte 5) La normal de la palma (hacia donde mira) de la mano de un brazo resuelto `e` (con su mano anatómica en e.ref). */
function normalPalma(e, izquierda) {
  const puntos = (e.ref?.mano ?? e.mano)?.puntos;
  if (!puntos) return CERO;
  const movidos = puntos.map((q) => sumar(q, restar(e.muneca, puntos[0])));
  const m = marcoMano(izquierda ? movidos.map(espejo) : movidos);
  return izquierda ? espejo(m[2]) : m[2];
}

/** (Parte 5) Las direcciones por pareja de piezas (ordenDe: `${del de adelante}-${del de atrás}`) vistas desde el de atrás. */
function dirsAlReves(dirs) {
  if (!dirs) return dirs;
  return Object.fromEntries(Object.entries(dirs).map(([clave, d]) => [clave.split("-").reverse().join("-"), escalar(d, -1)]));
}

/** La dirección «por delante» de una pieza que toca el eje `eje` (unitario): adelante (+z) sin la parte a lo largo del eje. */
function porDelante(eje) {
  return perpendicular([0, 0, 1], eje, [0, 1, 0]);
}

/** Los contactos (paresEntreBrazos) de dos brazos como los pide el clip, con su peso y la profundidad de sus manos. */
function contactosDe(I, D, cerca = CERCA_GRUPO) {
  // (la profundidad relativa de las dos piezas justo donde se tocan, como la da el clip: así se ve quién pasa por delante
  // donde se cruzan; la de las manos en su centro engaña cuando la mano toca el otro brazo lejos de su centro)
  // (y la de las dos muñecas, para cuando donde se tocan no se sabe: ordenDe. Solo la muñeca: los dedos, ya con los
  // límites de la mano, pueden quedar más adelante o más atrás sin que el brazo lo esté)
  const dzManos = I.muneca && D.muneca && I.mano && D.mano ? I.muneca[2] - D.muneca[2] : null;
  // (y entre las dos manos, de dónde a dónde están sus muñecas, o sus centros: si están muy metidas una en otra, la normal
  // del punto más hondo sale para cualquier lado; dos palmas que se miran están una al lado de la otra)
  const entreManos = I.muneca && D.muneca ? restar(I.muneca, D.muneca) : I.piezas.mano && D.piezas.mano ? restar(I.piezas.mano.env.c, D.piezas.mano.env.c) : null;
  const nCentros = entreManos && norma(entreManos) > 1e-6 ? unitario(entreManos) : null;
  return paresEntreBrazos(I.piezas, D.piezas, cerca).map((c) => ({ c, w: Math.max(c.prof + cerca, 1e-4), dz: c.puntoA[2] - c.puntoB[2], dzManos, nCentros }));
}

/**
 * El orden de un grupo de contactos (lista de {c (de paresEntreBrazos), w, dz}). Cuál va adelante: con la profundidad
 * del clip (dz: la z de la mano izquierda menos la de la derecha, en la muñeca y en el centro de la mano, como las da
 * MediaPipe; > 0, la izquierda más adelante), pesada por lo que se tocan; ese es el que se acomoda. Hacia dónde
 * (`u`): si en el clip las piezas se tocan siempre del mismo lado (la normal del contacto es pareja en el grupo), por
 * ese lado (un puño sobre la palma se queda arriba de ella, una mano sobre el antebrazo, sobre él); si no (se cruzan de
 * un lado al otro, como MediaPipe pone a veces una mano dentro del otro antebrazo), adelante, sin la parte a lo largo
 * de la pieza del otro (de frente se ve igual y nunca va hacia el pecho). Si solo se tocan las dos manos y de lado
 * (palma con palma), `lateral`: las dos, la mitad cada una, por la normal del contacto (de la derecha a la izquierda).
 */
function ordenDe(contactos) {
  let z = 0;
  let normal = CERO;
  let peso = 0;
  let pesoManos = 0;
  let normalManos = CERO;
  const adelante = [CERO, CERO];
  for (const { c, w, dz, nCentros } of contactos) {
    z += w * dz;
    peso += w;
    if (c.a === "mano" && c.b === "mano") {
      pesoManos += w;
      normalManos = sumar(normalManos, escalar(c.prof > 0.01 && nCentros ? nCentros : c.normal, w));
    }
    normal = sumar(normal, escalar(c.normal, w));
    const delante = (prim0, nombre) => (nombre !== "mano" && prim0.a !== prim0.b ? porDelante(unitario(restar(prim0.b, prim0.a))) : [0, 0, 1]);
    adelante[0] = sumar(adelante[0], escalar(delante(c.primB, c.b), w));
    adelante[1] = sumar(adelante[1], escalar(delante(c.primA, c.a), w));
  }
  // (ronda 3) con menos de ZONA_PROFUNDIDAD de diferencia de profundidad, el clip no dice cuál va adelante (es ruido de
  // MediaPipe): `dudoso`. Y si lo que más se toca son las dos manos, de lado (palma con palma), o el orden es dudoso y las
  // manos se tocan de lado, las dos se acomodan la mitad cada una, de lado (`lateral`), aunque los antebrazos también se
  // toquen: así ninguna queda detrás de la otra.
  // (si la mano o el antebrazo de uno tocan el BRAZO del otro, que cuelga del hombro y casi no puede moverse, el de
  // adelante es el primero: el brazo de arriba se queda atrás; en BANDERA un antebrazo cruza frente al otro hombro, y poner
  // ese hombro adelante movía la otra muñeca 30 a 50 cm. Solo para desempatar: ver abajo)
  let zBrazo = 0;
  for (const { c, w } of contactos) {
    if (c.b === "brazo" && c.a !== "brazo") zBrazo += w;
    if (c.a === "brazo" && c.b !== "brazo") zBrazo -= w;
  }
  // (la profundidad, sin los contactos con el brazo de arriba, que siempre queda atrás: con ellos, una mano que llega al
  // hombro del otro decía «adelante» aunque los antebrazos se cruzaran al revés)
  // Y donde se cruzan los antebrazos manda (si se cruzan): una mano puede quedar delante del otro antebrazo junto a su codo
  // aunque los antebrazos se crucen al revés.
  const antebrazos = contactos.filter(({ c }) => c.a === "antebrazo" && c.b === "antebrazo");
  const sinBrazo = antebrazos.length ? antebrazos : contactos.filter(({ c }) => c.a !== "brazo" && c.b !== "brazo");
  const pesoSin = sinBrazo.reduce((t, x) => t + x.w, 0);
  let zMedia = pesoSin > 0 ? sinBrazo.reduce((t, x) => t + x.w * x.dz, 0) / pesoSin : peso > 0 ? z / peso : 0;
  // (si donde se tocan no se sabe, la profundidad de las dos manos en el clip, si es clara; y si tampoco, quién toca el
  // brazo del otro)
  const conManos = contactos.filter((x) => x.dzManos != null);
  const zManos = conManos.length ? conManos.reduce((t, x) => t + x.dzManos, 0) / conManos.length : 0;
  if (Math.abs(zMedia) < ZONA_PROFUNDIDAD && Math.abs(zManos) >= ZONA_PROFUNDIDAD) zMedia = zManos;
  else if (Math.abs(zMedia) < ZONA_PROFUNDIDAD && peso > 0) zMedia += (PESO_BRAZO_AL_ORDENAR * zBrazo) / peso;
  const dudoso = Math.abs(zMedia) < ZONA_PROFUNDIDAD;
  const frente = zMedia >= 0 ? 0 : 1;
  const nManos = norma(normalManos) > 1e-9 ? unitario(normalManos) : null;
  const manosDeLado = Boolean(nManos) && Math.abs(nManos[2]) <= 0.5 && norma(normalManos) >= 0.5 * pesoManos;
  const lateral = manosDeLado && (pesoManos >= 0.5 * peso || dudoso);
  const n = norma(normal) > 1e-9 ? unitario(normal) : [1, 0, 0];
  const parejo = norma(normal) >= 0.5 * peso;
  const delLado = escalar(n, frente === 0 ? 1 : -1); // (la normal va de la pieza derecha a la izquierda)
  let u = norma(adelante[frente]) > 1e-6 ? unitario(adelante[frente]) : [0, 0, 1];
  let modo = "adelante";
  if (parejo && delLado[2] > -0.3) [u, modo] = [delLado, "lado"];
  // y por cada pareja de piezas (la del de adelante con la del otro): si en el clip se tocan siempre del mismo lado, por
  // ese lado (un puño sobre la palma, por arriba de ella), aunque las demás parejas no sean parejas
  const porPar = new Map();
  for (const { c, w } of contactos) {
    const clave = frente === 0 ? `${c.a}-${c.b}` : `${c.b}-${c.a}`;
    const x = porPar.get(clave) ?? { suma: CERO, peso: 0 };
    x.suma = sumar(x.suma, escalar(c.normal, (frente === 0 ? 1 : -1) * w));
    x.peso += w;
    porPar.set(clave, x);
  }
  const dirs = {};
  for (const [clave, x] of porPar) {
    if (norma(x.suma) < 0.6 * x.peso) continue;
    const d = unitario(x.suma);
    if (d[2] > -0.3) dirs[clave] = d;
  }
  return { frente, u, modo, dirs, lateral, normal: lateral ? nManos : n, z, zMedia, dudoso };
}

/** Los grupos de contacto entre brazos de una secuencia de brazos `des` (como los pide el clip), y su orden. */
function gruposDeContacto(des, tiempos, anclado = false) {
  const n = des.length;
  const grupoDe = new Array(n).fill(null);
  const grupos = [];
  let actual = null;
  for (let f = 0; f < n; f++) {
    const [I, D] = des[f].map((b) => (b?.mano ? b : null));
    if (!I || !D) continue;
    const cs = contactosDe(I, D);
    if (!cs.length) continue;
    if (!actual || tiempos[f] - tiempos[actual.ultimo] > JUNTAR_GRUPOS) {
      actual = { primero: f, ultimo: f, contactos: [] };
      grupos.push(actual);
    }
    actual.ultimo = f;
    actual.contactos.push(...cs);
    (actual.porMuestra ??= new Map()).set(f, cs);
  }
  for (const g of grupos) {
    // (en una transición, un grupo que empieza o termina en un extremo toma el orden que ya tienen ahí los brazos, como
    // se dibujan: si no, a media transición el de adelante podía cambiar y la regla lo pasaba de golpe al otro lado)
    if (anclado && (g.primero === 0 || g.ultimo === n - 1)) g.contactos = g.porMuestra.get(g.primero === 0 ? 0 : n - 1) ?? g.contactos;
    delete g.porMuestra;
    Object.assign(g, ordenDe(g.contactos));
    delete g.contactos;
    // (y un poco antes y después, EXTENDER_GRUPO: ahí llega la rampa con que aparece y se quita lo que se aparta el de
    // adelante, y sin el otro brazo de obstáculo esa rampa lo metía en él)
    for (let f = 0; f < n; f++) {
      if (tiempos[f] >= tiempos[g.primero] - EXTENDER_GRUPO && tiempos[f] <= tiempos[g.ultimo] + EXTENDER_GRUPO && (!grupoDe[f] || f >= g.primero - 1)) grupoDe[f] = g;
    }
  }
  return { grupoDe, grupos };
}

/**
 * Resuelve la regla en una secuencia de poses (los cuadros de un clip o las muestras de una transición). `tiempos`:
 * segundos de cada pose. `ctx` (lo arma avatar.js):
 *   - brazo(pose, i, {correccion, alfa} | {correccion, buscar} | {correccion, codoEntre}) → {hombro, hombros, k, largos,
 *     polo, codo, muneca, mano (anatómica, ya limitada), alfa, izquierda}: el brazo i (0 izquierdo, 1 derecho) como
 *     se dibuja;
 *   - fijo(pose) → cuerpoFijo; bloqueo(pose, i) → 0–1 (1: la mano no se mueve: la tabla, una letra); palma (m);
 *   - alfaDePose(pose, i) → el ángulo del codo de partida en el clip (el del plan), o null;
 *   - excesoDe(pose, i, b) (opcional) → (muneca, codo) → cuánto quedaría la mano fuera de sus topes;
 *   - replanear(estado) (opcional): si la regla movió algo, avatar.js vuelve a planear la mano con el antebrazo que
 *     de verdad se dibuja (estado[f][i] = {codo, muneca}, por cuadro) y se resuelve otra vez con esas manos;
 *   - guardarPlan() → plan y restaurarPlan(plan) (opcionales): el plan de la mano tal como está, y volver a él (para
 *     deshacer exactamente una prueba que no conviene: probarCede).
 * Opciones: `inicio`, `fin` (en una transición): {correcciones, codos, alfas} de sus extremos, que no cambian;
 * `rampas[f][m]`: en una transición, cuánto lleva cada brazo de un extremo al otro (0–1; si los brazos van
 * escalonados, distinto); `medio(f)` (en un clip): la pose entre los cuadros f − 1 y f. Donde algo se mueve rápido o
 * los brazos andan cerca de algo, ese instante también se resuelve y se guarda (al dibujar se interpola con él).
 * Devuelve {correcciones, codos} por pose, `medios` (por cuadro f, lo del instante entre f − 1 y f, si se resolvió),
 * `grupos` e `imposibles` (para medir).
 */
// (para depurar desde herramientas: las piezas internas, y `depurar`, que recibe lo resuelto en cada secuencia)
export const _interno = { depurar: null, resolverSerie, violacion, ponerBrazo, contactosDe, ordenDe, gruposDeContacto, cuerpoUnido, cuerposDeRegla, piezasDeEstado, despejarMano, elegirCodo, codosQueSirven };
export function resolverCruces(poses0, tiempos0, ctx, opciones = {}) {
  // (Revisión de la ronda 3) Lo nuevo de la Parte 5 (CEDE y la dirección nueva de las manos) se queda solo si en toda la seña
  // no queda peor que como antes (peorEnClip): si alguna vez se usó, la seña se resuelve también como antes, desde el mismo
  // plan de la mano, y se queda la que no empeora; si no conviene, queda EXACTAMENTE como antes (la ronda 2). Decidirlo grupo
  // por grupo y vuelta por vuelta no bastaba: una decisión que cambiaba después de volver a planear la mano dejaba la mano
  // planeada para otro antebrazo (PAPÁ: un giro de 26°). En las transiciones no se usa nada nuevo.
  const transicion = Boolean(opciones.inicio && opciones.fin);
  const plan0 = transicion || opciones.comoAntes != null ? null : ctx.guardarPlan?.() ?? null;
  const nuevo = resolverCrucesCon(poses0, tiempos0, ctx, { ...opciones, comoAntes: opciones.comoAntes ?? transicion });
  if (!plan0 || !nuevo.usoNuevo) return nuevo;
  const planNuevo = ctx.guardarPlan();
  ctx.restaurarPlan(plan0);
  const antes = resolverCrucesCon(poses0, tiempos0, ctx, { ...opciones, comoAntes: true });
  const peor = peorEnClip(nuevo.calidad, antes.calidad);
  _interno.depurarEleccion?.({ nuevo: nuevo.calidad, antes: antes.calidad, peor });
  if (peor) return antes;
  ctx.restaurarPlan(planNuevo);
  return nuevo;
}

/**
 * (Revisión de la ronda 3) Si lo resuelto con lo nuevo (`n`) queda peor que como antes (`a`), en un grupo (comoQueda) o en
 * toda la seña (la calidad de resolverCrucesCon). En este orden:
 *   1. peor si quedan más poses sin resolver o hay un brinco nuevo (el codo, lo que la regla mueve la muñeca o el giro de
 *      la mano van más rápido que antes y que lo permitido, más SALTO_NUEVO);
 *   2. mejor si quita poses sin resolver o un brinco grande que ya había (severidad: cuántas veces lo permitido, más de
 *      QUITA_BRINCO y que baje a la mitad; en DEPORTE de la publicada la muñeca brincaba 56 mm y las manos quedaban 14 mm
 *      una dentro de la otra);
 *   3. si no, peor si se pierde contacto, si lo más que se aparta una muñeca crece o si crece lo que se nota (costoDe: lo
 *      que se aparta un brazo mientras está quieto en el clip cuenta entero, mientras se mueve la mitad; así en BRAZO apartar
 *      la mano que baja en vez del antebrazo quieto conviene, y en ARETE apartar la mano derecha 11 cm para que la izquierda
 *      se aparte 4 cm menos no).
 */
function peorEnClip(n, a) {
  if (n.imposibles > a.imposibles) return true;
  const giro = (x) => x.mano ?? 0;
  if (n.codo > Math.max(a.codo, CODO_PERMITIDO) + SALTO_NUEVO || n.muneca > Math.max(a.muneca, VELOCIDAD_CORRECCION) + SALTO_NUEVO
    || giro(n) > Math.max(giro(a), GIRO_MANO_NUEVO) + GIRO_MANO_NUEVO / 2) return true;
  const severidad = (x) => Math.max(x.codo / CODO_PERMITIDO, x.muneca / VELOCIDAD_CORRECCION, giro(x) / GIRO_MANO_NUEVO);
  if (n.imposibles < a.imposibles || (severidad(a) > QUITA_BRINCO && severidad(n) <= severidad(a) / 2)) return false;
  return n.toca < a.toca || maximoDe(n) > maximoDe(a) + 0.001 || costoDe(n) > costoDe(a) + SUMA_NUEVA;
}

/** resolverCruces una vez: `comoAntes`, sin lo nuevo de la Parte 5 (como la ronda 2). */
function resolverCrucesCon(poses0, tiempos0, ctx, { inicio = null, fin = null, rampas = null, medio = null, depurar = null, subdividir = null, comoAntes = false } = {}) {
  const transicion = Boolean(inicio && fin);
  let usoNuevo = false; // (si lo nuevo de la Parte 5 se quedó alguna vez: entonces resolverCruces compara con como antes)
  const brazoDe = (p, i, opciones) => {
    const b = ctx.brazo(p, i, opciones);
    if (b?.mano) b.piezas = piezasDeEstado(b, ctx.palma);
    return b;
  };
  const cuerposDe = (p) => cuerposDeRegla(ctx.fijo(p));
  // La secuencia: en un clip, con los instantes de en medio que hacen falta (se deciden con los brazos del clip).
  let poses = poses0;
  let tiempos = tiempos0;
  let deCuadro = poses0.map((_, f) => f); // índice en la secuencia de cada cuadro
  const deMedio = new Map(); // cuadro f → [{u, k}]: los instantes entre f − 1 y f (u: 0–1) y su índice en la secuencia
  let alfaMedio = null;
  if (medio && !transicion) {
    const a0 = poses0.map((p) => [0, 1].map((i) => ctx.alfaDePose?.(p, i) ?? null));
    const d0 = poses0.map((p, f) => [0, 1].map((i) => brazoDe(p, i, a0[f][i] != null ? { correccion: CERO, alfa: a0[f][i] } : { correccion: CERO, buscar: true })));
    const cuerpos0 = poses0.map(cuerposDe);
    const cerca = d0.map((par, f) => par.some((b, i) => b?.mano && (violacion(ponerBrazo(b, b.muneca, b.alfa), cuerpos0[f], null, PIEZAS_BRAZO).prof > -CERCA_MEDIO
      || (par[1 - i]?.mano && honduraEntre(b.piezas, par[1 - i].piezas) > -CERCA_GRUPO))));
    const nuevas = [];
    const nuevosT = [];
    alfaMedio = [];
    deCuadro = [];
    poses0.forEach((p, f) => {
      if (f > 0) {
        const rapido = d0[f].some((b, i) => b?.mano && d0[f - 1][i]?.mano && norma(restar(b.muneca, d0[f - 1][i].muneca)) > MOVIMIENTO_PARA_MEDIO);
        // (ronda 3: entre los cuadros donde al interpolar algo entraba y no se pudo arreglar sin brinco, tres instantes)
        const us = subdividir?.has(f) ? [0.25, 0.5, 0.75] : rapido || cerca[f] || cerca[f - 1] ? [0.5] : [];
        if (us.length) deMedio.set(f, []);
        for (const u of us) {
          const pm = medio(f, u);
          deMedio.get(f).push({ u, k: nuevas.length });
          nuevas.push(pm);
          nuevosT.push(tiempos0[f - 1] + u * (tiempos0[f] - tiempos0[f - 1]));
          // su codo de partida: entre los de los dos cuadros, girando en su círculo
          alfaMedio.push([0, 1].map((i) => {
            const [a, b] = [d0[f - 1][i], d0[f][i]];
            return a?.mano && b?.mano ? ctx.brazo(pm, i, { correccion: CERO, codoEntre: [a.codo, b.codo, u] })?.alfa ?? null : null;
          }));
        }
      }
      deCuadro.push(nuevas.length);
      nuevas.push(p);
      nuevosT.push(tiempos0[f]);
      alfaMedio.push(a0[f]);
    });
    [poses, tiempos] = [nuevas, nuevosT];
  }
  const n = poses.length;
  const dur = Math.max(tiempos[n - 1] - tiempos[0], 1e-9);
  const s = rampas ?? tiempos.map((t) => { const x = suaveCruces((t - tiempos[0]) / dur); return [x, x]; });
  const base = poses.map((_, f) => [0, 1].map((i) => (transicion ? mezclar(inicio.correcciones?.[i] ?? CERO, fin.correcciones?.[i] ?? CERO, s[f][i]) : CERO)));
  const alfa0 = transicion ? alfasDeTransicion(s, inicio, fin) : alfaMedio ?? poses.map((p) => [0, 1].map((i) => ctx.alfaDePose?.(p, i) ?? null));
  const extremo = (f) => transicion && (f === 0 || f === n - 1);
  const fijas = poses.map((p) => [0, 1].map((i) => ctx.bloqueo(p, i) >= 1));
  const cuerpos = poses.map(cuerposDe);
  const deseados = () => poses.map((p, f) => [0, 1].map((i) => brazoDe(p, i, alfa0[f][i] != null ? { correccion: base[f][i], alfa: alfa0[f][i] } : { correccion: base[f][i], buscar: true })));
  let des = deseados();
  const { grupoDe, grupos } = gruposDeContacto(des, tiempos, transicion);
  const excesos = () => des.map((d, f) => [0, 1].map((i) => (d[i]?.mano && ctx.excesoDe ? ctx.excesoDe(poses[f], i, d[i]) : null)));
  let exceso = excesos();
  const columna = (m, i) => m.map((x) => x[i]);
  const vmax = transicion ? VELOCIDAD_CORRECCION_TRANSICION : VELOCIDAD_CORRECCION;
  const serie = (i, refs, obst, cache = null) => resolverSerie(refs, columna(alfa0, i), obst, cuerpos, columna(fijas, i), columna(exceso, i), tiempos, extremo, vmax, cache);
  const conPiezas = (x) => x?.est?.piezas ?? null;
  // (Parte 5) Qué tan rápido va cada muñeca en el clip, en cada pose (m/s).
  const rapidez = des.map((_, f) => [0, 1].map((i) => {
    const [a, b] = [Math.max(f - 1, 0), Math.min(f + 1, n - 1)];
    if (b === a || !des[a][i]?.mano || !des[b][i]?.mano) return 0;
    return norma(restar(des[b][i].muneca, des[a][i].muneca)) / Math.max(tiempos[b] - tiempos[a], 1e-6);
  }));
  const resolverTodo = () => {
    ultimo = null; // (si esta vez no hay orden, probarCede no usa lo de una vuelta anterior)
    // 1. Cada brazo, solo con el cuerpo.
    const S = [0, 1].map((i) => serie(i, columna(des, i), poses.map(() => null)));
    // (ronda 3) Quién va adelante: si con los brazos ya fuera del cuerpo uno queda claramente adelante (CUERPO_DECIDE_ORDEN:
    // el cuerpo lo empujó hacia adelante), ese, que es el que de verdad pasa por delante (con el del clip, el otro tenía que
    // pasar todavía más adelante: CONSTRUIR movía una muñeca 47 cm); si no, el del clip, si es claro (ZONA_PROFUNDIDAD); si
    // no, el de los brazos fuera del cuerpo. Las manos que se tocan de lado van lado a lado (ordenDe).
    for (const g of grupos) {
      if (transicion && (g.primero === 0 || g.ultimo === n - 1)) continue; // (anclado a los extremos)
      g.clip ??= { frente: g.frente, u: g.u, modo: g.modo, dirs: g.dirs, lateral: g.lateral, normal: g.normal, z: g.z, zMedia: g.zMedia, dudoso: g.dudoso };
      const cs = [];
      for (let f = g.primero; f <= g.ultimo; f++) {
        const [I, D] = [conPiezas(S[0][f]), conPiezas(S[1][f])];
        // (también si ya no se tocan, a menos de 10 cm: el cuerpo pudo haberlos separado, y entonces importa más dónde quedó cada uno)
        if (I && D) cs.push(...contactosDe({ piezas: I, muneca: S[0][f].est.muneca, mano: true }, { piezas: D, muneca: S[1][f].est.muneca, mano: true }, 0.1));
      }
      const o = cs.length ? ordenDe(cs) : null;
      const fuerte = o && !o.dudoso && Math.abs(o.zMedia) >= CUERPO_DECIDE_ORDEN;
      const elegido = fuerte ? o : !g.clip.dudoso ? g.clip : o && !o.dudoso ? o : (o ?? g.clip);
      Object.assign(g, elegido, { lateral: g.clip.lateral || Boolean(o?.lateral), normal: g.clip.lateral ? g.clip.normal : o?.lateral ? o.normal : elegido.normal });
    }
    // 2. Donde así se tocan entre ellos: el de adelante (del grupo; si no hay grupo, el de adelante en esa pose), por
    //    delante del de atrás. Dos manos palma con palma, antes, la mitad cada una.
    const orden = poses.map((_, f) => {
      const [I, D] = [conPiezas(S[0][f]), conPiezas(S[1][f])];
      if (!I || !D || extremo(f) || (!grupoDe[f] && honduraEntre(I, D) <= FACTIBLE)) return null;
      let g = grupoDe[f] ?? ordenDe(contactosDe({ ...des[f][0], piezas: I }, { ...des[f][1], piezas: D }));
      let [F, u, dirs] = [g.frente, g.u, g.dirs];
      if (fijas[f][F] && !fijas[f][1 - F]) [F, u, dirs] = [1 - F, escalar(u, -1), null];
      // (Parte 5: `cede` se decide abajo, después de ver lo que pasa si se aparta el de adelante; se guarda en el grupo)
      // (ronda 4: o, si así no se pudo, el que se mueve pasa por delante del quieto, `delanteFija`)
      if (grupoDe[f]?.delanteFija?.has(f) && !g.lateral && !fijas[f][1 - F]) [F, u, dirs] = [1 - F, [0, 0, 1], null];
      const cede = Boolean(grupoDe[f]?.cedeFija?.has(f)) && !g.lateral && !fijas[f][1 - F] && !grupoDe[f]?.delanteFija?.has(f);
      return { F, u, dirs, lateral: g.lateral && !fijas[f][0] && !fijas[f][1], normal: g.normal, cede };
    });
    if (!orden.some(Boolean)) return S;
    const S4 = conOrden(S, orden);
    ultimo = { S, orden, S4 };
    return S4;
  };
  let ultimo = null;
  /** (Parte 5) Con lo último que resolvió resolverTodo, si conviene que se aparte el de atrás (ver abajo): lo resuelto así, o null. */
  const probarCede = ({ S, orden, S4 }) => {
    if (transicion || comoAntes) return null; // (en las transiciones, como antes: ahí está el escalonado)
    // (Parte 5) El que se mueve es el que se aparta: donde con el de adelante apartándose, ese brazo, que en el clip está casi
    // quieto (CEDE.quieto), se movería mucho (más de CEDE.desde) mientras el de atrás sí se mueve (CEDE.razon, CEDE.margen),
    // se resuelve otra vez con el de atrás apartándose (hacia atrás, por su lado de cada pareja de piezas; si ahí está el
    // cuerpo, la regla no lo deja entrar), en esos instantes y CEDE.alrededor antes y después. En BRAZO la mano derecha baja
    // por detrás del antebrazo izquierdo al terminar: antes era el antebrazo izquierdo, quieto en la seña, el que salía 11 cm
    // hacia adelante y regresaba («se atora»). Solo se queda si así el brazo quieto se mueve mucho menos (CEDE.ganancia) y el
    // grupo no queda peor (peorQue: poses sin resolver, brincos, contacto, lo más y lo que se nota que se apartan los brazos);
    // si no, como antes. Se decide con lo último que se resolvió; si se queda, se vuelve a planear la mano y se revisa otra
    // vez (abajo), y al final resolverCruces compara toda la seña con como antes (peorEnClip).
    const nuevos = [];
    const marcadosDe = new Map(); // (ronda 4: los instantes de cada grupo, por si pasar por detrás no se puede)
    for (const g of grupos) {
      g.cedeEn = new Set();
      g.delanteEn = new Set();
      if (g.lateral || (transicion && (g.primero === 0 || g.ultimo === n - 1))) continue;
      const marcados = [];
      for (let f = 0; f < n; f++) {
        const o = orden[f];
        if (grupoDe[f] !== g || !o || o.lateral || fijas[f][1 - o.F]) continue;
        const [F, B] = [o.F, 1 - o.F];
        const x = S4[F][f]?.est;
        if (!x?.piezas?.mano || !des[f][F]?.mano) continue;
        const [vf, vb] = [rapidez[f][F], rapidez[f][B]];
        if (norma(restar(x.muneca, des[f][F].muneca)) > CEDE.desde && vf < CEDE.quieto && vb >= CEDE.razon * vf + CEDE.margen) marcados.push(tiempos[f]);
      }
      if (!marcados.length) continue;
      for (let f = 0; f < n; f++) if (grupoDe[f] === g && marcados.some((t) => Math.abs(tiempos[f] - t) <= CEDE.alrededor)) g.cedeEn.add(f);
      marcadosDe.set(g, new Set(g.cedeEn));
      nuevos.push(g);
    }
    if (!nuevos.length) return null;
    const marcar = () => orden.forEach((o, f) => { if (o) o.cede = Boolean(grupoDe[f]?.cedeEn?.has(f)) && !o.lateral && !fijas[f][1 - o.F]; });
    marcar();
    const S4b = conOrden(S, orden);
    const quieto = (Sx, g) => masMovido(Sx, g, (f) => (g.cedeEn.has(f) && orden[f] ? [orden[f].F] : []));
    // (revisión de la ronda 3: además, como con la dirección nueva de las manos, que el grupo no quede peor, peorQue: sin
    // brincos ni poses sin resolver nuevas, sin perder contacto, y sin que crezca lo que se nota, donde un brazo quieto que se
    // aparta cuenta entero y uno que se mueve, la mitad; en ARETE de la ronda 3 la mano derecha se apartaba 7 → 112 mm para
    // que la izquierda, quieta, se apartara solo 4 cm menos)
    const rechazados = nuevos.filter((g) => quieto(S4b, g) > CEDE.ganancia * quieto(S4, g) || peorQue(comoQueda(S4b, g), comoQueda(S4, g)));
    _interno.depurarCede?.(nuevos.map((g) => ({ primero: g.primero, ultimo: g.ultimo, antes: comoQueda(S4, g), despues: comoQueda(S4b, g), quietoAntes: quieto(S4, g), quietoDespues: quieto(S4b, g), n: g.cedeEn.size })));
    for (const g of rechazados) g.cedeEn = new Set();
    marcar();
    // (ronda 4) Donde pasar por detrás no se pudo (el de atrás choca con el cuerpo o queda peor), el que se mueve pasa POR
    // DELANTE del quieto, hacia adelante, en esos mismos instantes: también así el quieto no se mueve, y el que se mueve no tiene
    // que torcer el antebrazo para meterse entre el cuerpo y el otro brazo. En METRO, con la mano derecha pasando por detrás
    // de la izquierda, el antebrazo derecho se torcía y la mano giraba hasta 350 °/s más que en el clip (se volteaba).
    const delante = [];
    for (const g of OPCIONES_CRUCES.delante ? rechazados : []) {
      g.delanteEn = new Set([...(marcadosDe.get(g) ?? [])]);
      if (g.delanteEn.size) delante.push(g);
    }
    let S4c = null;
    if (delante.length) {
      const quietoDe = new Map();
      const conDelante = orden.map((o, f) => {
        const g = grupoDe[f];
        if (!o || !g?.delanteEn?.has(f) || o.lateral || fijas[f][1 - o.F]) return o;
        quietoDe.set(f, o.F);
        return { ...o, F: 1 - o.F, u: [0, 0, 1], dirs: null, cede: false };
      });
      S4c = conOrden(S, conDelante);
      const quietoC = (Sx, g) => masMovido(Sx, g, (f) => (g.delanteEn.has(f) && quietoDe.has(f) ? [quietoDe.get(f)] : []));
      // (como con CEDE, salvo el contacto: la mano que pasa por delante deja de tocar el antebrazo que, como antes, empujaba)
      const sinContacto = (x, y) => peorQue({ ...x, toca: y.toca }, y);
      const malos = delante.filter((g) => quietoC(S4c, g) > CEDE.ganancia * quietoC(S4, g) || sinContacto(comoQueda(S4c, g), comoQueda(S4, g)));
      _interno.depurarCede?.({ delante: delante.map((g) => ({ primero: g.primero, ultimo: g.ultimo, antes: comoQueda(S4, g), despues: comoQueda(S4c, g), quietoAntes: quietoC(S4, g), quietoDespues: quietoC(S4c, g), malo: malos.includes(g) })) });
      for (const g of malos) g.delanteEn = new Set();
      if (malos.length === delante.length) S4c = null;
      else {
        for (let f = 0; f < n; f++) if (conDelante[f] !== orden[f] && grupoDe[f]?.delanteEn?.has(f)) orden[f] = conDelante[f];
        if (malos.length) S4c = conOrden(S, orden);
      }
    }
    if (rechazados.length === nuevos.length) return S4c;
    return rechazados.length ? conOrden(S, orden) : S4b;
  };
  /**
   * (Parte 5, revisión de la ronda 3) Cómo queda un grupo con lo resuelto `Sx`, para comparar dos maneras de resolverlo:
   * `quieto` y `mueve`, lo más que la regla aparta cada muñeca (m, [izquierda, derecha]) en las poses en que en el clip esa
   * muñeca está casi quieta (CEDE.quieto) o se mueve; `toca`, en cuántas poses donde en el clip las manos (o una mano y el otro
   * antebrazo) se tocan quedan a TOLERANCIA_CRUCES o menos; `codo` y `muneca`, lo más que, entre dos poses seguidas, el codo
   * o lo que la regla mueve la muñeca van más rápido que en el clip (m/s: un brinco); `imposibles`, en cuántas poses la regla
   * no pudo.
   */
  const comoQueda = (Sx, g) => {
    const [quieto, mueve] = [[0, 0], [0, 0]];
    let [toca, codo, muneca, imposibles] = [0, 0, 0, 0];
    const MT = ["mano", "antebrazo"];
    for (let f = 0; f < n; f++) {
      if (grupoDe[f] !== g) continue;
      for (const i of [0, 1]) {
        if (Sx[i][f]?.imposible) imposibles++;
        if (!Sx[i][f]?.est?.piezas?.mano || !des[f][i]?.mano) continue;
        const d = norma(restar(Sx[i][f].est.muneca, des[f][i].muneca));
        if (rapidez[f][i] < CEDE.quieto) quieto[i] = Math.max(quieto[i], d);
        else mueve[i] = Math.max(mueve[i], d);
      }
      const [I, D] = [conPiezas(Sx[0][f]), conPiezas(Sx[1][f])];
      if (I && D && des[f][0]?.piezas && des[f][1]?.piezas && honduraEntre(des[f][0].piezas, des[f][1].piezas, MT, MT) > 0 && honduraEntre(I, D, MT, MT) >= -TOLERANCIA_CRUCES) toca++;
      if (f === 0 || grupoDe[f - 1] !== g) continue;
      const dt = Math.max(tiempos[f] - tiempos[f - 1], 1e-6);
      for (const i of [0, 1]) {
        const [a, b] = [Sx[i][f - 1]?.est, Sx[i][f]?.est];
        const [da, db] = [des[f - 1][i], des[f][i]];
        if (!a?.piezas?.mano || !b?.piezas?.mano || !da?.mano || !db?.mano) continue;
        codo = Math.max(codo, (norma(restar(b.codo, a.codo)) - norma(restar(db.codo, da.codo))) / dt);
        muneca = Math.max(muneca, norma(restar(restar(b.muneca, db.muneca), restar(a.muneca, da.muneca))) / dt);
      }
    }
    return { quieto, mueve, toca, codo, muneca, imposibles };
  };
  /** (Revisión de la ronda 3) Si `nuevo` (comoQueda de un grupo) es peor que `viejo`: peorEnClip, con lo de un grupo. */
  const peorQue = (nuevo, viejo) => peorEnClip(nuevo, viejo);
  // (Parte 5) Lo más que la regla mueve una muñeca (m) en las poses de un grupo (`brazosDe(f)`: cuáles; si no, los dos).
  const masMovido = (Sx, g, brazosDe = () => [0, 1]) => {
    let max = 0;
    for (let f = 0; f < n; f++) {
      if (grupoDe[f] !== g) continue;
      for (const i of brazosDe(f)) if (Sx[i][f]?.est?.piezas?.mano && des[f][i]?.mano) max = Math.max(max, norma(restar(Sx[i][f].est.muneca, des[f][i].muneca)));
    }
    return max;
  };
  /**
   * (Parte 5) Hacia dónde se separan dos manos que se tocan entre sí en un grupo (`lateral`: las dos, la mitad cada una), y
   * cuánto a lo más: la dirección con la que en todo el grupo hace falta separarlas menos, entre la de antes (de muñeca a
   * muñeca o la del contacto, `g.normal`), la normal de cada palma, de centro a centro de las manos, arriba-abajo, de lado y
   * adelante-atrás (cada una en los dos sentidos). Se queda la de antes salvo que otra pida claramente menos (LATERAL.mejor).
   * Con la de antes, lo más es LATERAL_MAXIMO, como antes; con otra, LATERAL.alcance. Un puño sobre la palma se separa hacia
   * arriba, no de lado (de muñeca a muñeca, el puño se resbalaba de la palma y la muñeca salía 17 cm).
   */
  const direccionLateral = (g, S, orden) => {
    const fs = [];
    for (let f = 0; f < n; f++) if (grupoDe[f] === g && orden[f]?.lateral && S[0][f]?.est?.piezas?.mano && S[1][f]?.est?.piezas?.mano) fs.push(f);
    if (!fs.length) return null;
    // (con menos de LATERAL.muestrasMin poses, como antes: no hay con qué decidir; si con otra dirección quedaban metidas; y en
    // las transiciones, que no son parte de la seña: ahí lo que la dirección nueva movía tenía que quitarse de golpe al llegar
    // al clip, y en CONTAR la mano brincaba 33 cm)
    // (y si el grupo empieza en el primer cuadro del clip o llega al último: ahí se une con la transición de entrada o con el
    // regreso, que se resuelven con lo de antes; en CONTAR la mano brincaba 33 cm al entrar al clip, y en CIEGO el codo derecho
    // brincaba 43 mm y la mano giraba 15° en el primer cuadro del regreso)
    if (transicion || comoAntes || fs.length < LATERAL.muestrasMin || g.lateralComoAntes || g.primero === 0 || g.ultimo === n - 1) return { d: g.normal, maximo: LATERAL_MAXIMO, cambio: false, partes: [0.5, 0.5], costo: 0 };
    // (y cuánto le toca a cada una: la mitad, salvo que una se mueva en el clip y la otra casi no, CEDE: entonces la que se
    // mueve se aparta CEDE.parte y la quieta casi no se mueve)
    const [vI, vD] = [0, 1].map((i) => fs.reduce((t, f) => t + rapidez[f][i], 0) / fs.length);
    const partes = vD >= CEDE.razon * vI + CEDE.margen ? [1 - CEDE.parte, CEDE.parte] : vI >= CEDE.razon * vD + CEDE.margen ? [CEDE.parte, 1 - CEDE.parte] : [0.5, 0.5];
    const reparte = partes[0] !== 0.5;
    const muestra = fs.filter((_, k) => k % Math.max(1, Math.ceil(fs.length / LATERAL.muestras)) === 0);
    let [cI, cD, nI, nD] = [CERO, CERO, CERO, CERO];
    for (const f of muestra) {
      const [a, b] = [S[0][f].est, S[1][f].est];
      cI = sumar(cI, a.piezas.mano.env.c);
      cD = sumar(cD, b.piezas.mano.env.c);
      const iz = restar(a.piezas.mano.env.c, b.piezas.mano.env.c);
      const orientar = (v) => (punto(v, iz) >= 0 ? v : escalar(v, -1));
      nI = sumar(nI, orientar(normalPalma(a, true)));
      nD = sumar(nD, orientar(normalPalma(b, false)));
    }
    const iz = restar(cI, cD);
    const orientar = (v) => (punto(v, iz) >= 0 ? v : escalar(v, -1));
    const antes = g.normal;
    // (cada una en los dos sentidos: con dos manos encimadas, en un sentido basta poco y en el otro tendrían que pasar una
    // por la otra)
    // (adelante-atrás solo si una pasa junto a la otra: si no, una mano queda detrás de la otra, y eso es lo que la integrante no
    // quería en POR-FAVOR; ver abajo)
    const opciones = [antes, ...[nI, nD, iz, [0, 1, 0], [1, 0, 0], [0, 0, 1]].filter((v) => v && norma(v) > 1e-9).flatMap((v) => [orientar(unitario(v)), escalar(orientar(unitario(v)), -1)])].map(unitario);
    const PASOS = [0.005, 0.01, 0.02, 0.03, 0.045, 0.06, 0.08, 0.1, 0.13, 0.16];
    const cuanto = (d, maximo) => muestra.reduce((total, f) => {
      const [a, b] = [S[0][f].est, S[1][f].est];
      for (const t of PASOS.filter((x) => x <= maximo + 1e-9)) {
        const p = ponerBrazo(des[f][0], sumar(a.muneca, escalar(d, t * partes[0])), a.alfa);
        const q = ponerBrazo(des[f][1], sumar(b.muneca, escalar(d, -t * partes[1])), b.alfa);
        if (honduraEntre(p.piezas, q.piezas, ["mano", "antebrazo"], ["mano", "antebrazo"]) <= -HOLGURA_CRUCES) return total + t;
      }
      return total + 2 * LATERAL.alcance; // (no alcanza)
    }, 0);
    const costoAntes = cuanto(opciones[0], LATERAL_MAXIMO);
    let mejor = { d: opciones[0], costo: costoAntes, maximo: LATERAL_MAXIMO, cambio: reparte, partes };
    // (salvo que una pase junto a la otra: si en el clip se mueven una respecto a la otra más rápido que LATERAL.pasan, la que
    // pasa puede ir por delante, como al apilar las manos, y se aparta de lado o adelante, no hacia atrás de su camino)
    const relativa = fs.reduce((t, f) => {
      const [a, b] = [Math.max(f - 1, 0), Math.min(f + 1, n - 1)];
      if (b === a || !des[a][0]?.mano || !des[b][0]?.mano || !des[a][1]?.mano || !des[b][1]?.mano) return t;
      const r = restar(restar(des[b][1].muneca, des[b][0].muneca), restar(des[a][1].muneca, des[a][0].muneca));
      return t + norma(r) / Math.max(tiempos[b] - tiempos[a], 1e-6);
    }, 0) / fs.length;
    const pasan = relativa > LATERAL.pasan;
    let deFrente = null; // (la mejor que va sobre todo adelante o atrás)
    for (const d of opciones.slice(1)) {
      if (punto(d, opciones[0]) > 0.97) continue;
      const frente = Math.abs(d[2]) > LATERAL.profundidad;
      if (frente && !pasan) continue;
      const c = cuanto(d, LATERAL.alcance);
      if (frente) { if (!deFrente || c < deFrente.costo) deFrente = { d, costo: c }; continue; }
      if (c < LATERAL.mejor * costoAntes && c < mejor.costo) mejor = { d, costo: c, maximo: LATERAL.alcance, cambio: true, partes };
    }
    // (por delante solo si así pide mucho menos que de lado: LATERAL.frente)
    if (deFrente && deFrente.costo < LATERAL.frente * mejor.costo && deFrente.costo < LATERAL.mejor * costoAntes) mejor = { d: deFrente.d, costo: deFrente.costo, maximo: LATERAL.alcance, cambio: true, partes };
    return mejor;
  };
  /**
   * Pasos 2–4 de resolverTodo con el orden de cada pose (`S`: cada brazo solo con el cuerpo). (Parte 5: si en un grupo donde las
   * manos se separan en otra dirección que antes quedan metidas una en otra, ese grupo vuelve a la de antes, para siempre.)
   * (Revisión de la ronda 3: y también si con la dirección nueva el grupo queda peor que con la de antes, peorQue: lo más que
   * se aparta una muñeca o la suma de las dos crece, se pierde contacto, el codo brinca o quedan poses sin resolver. Sin eso,
   * CIEGO, BIBLIOTECA y TENEDOR brincaban, TAMAULIPAS se apartaba 52 cm y BANDERA ya casi no se tocaba.)
   */
  const conOrden = (S, orden) => {
    const laterales = () => [...new Set(orden.map((o, f) => (o?.lateral ? grupoDe[f] : null)).filter(Boolean))];
    let S4 = conOrdenUnaVez(S, orden);
    const malos = new Set();
    orden.forEach((o, f) => {
      const g = grupoDe[f];
      if (!o?.lateral || !g?.normalLateral?.cambio || malos.has(g)) return;
      const [I, D] = [conPiezas(S4[0][f]), conPiezas(S4[1][f])];
      if (I && D && honduraEntre(I, D) > TOLERANCIA_CRUCES) malos.add(g);
    });
    if (malos.size) {
      for (const g of malos) g.lateralComoAntes = true;
      S4 = conOrdenUnaVez(S, orden);
    }
    const cambiados = laterales().filter((g) => g.normalLateral?.cambio);
    if (!cambiados.length) return S4;
    const nuevas = new Map(cambiados.map((g) => [g, g.normalLateral]));
    for (const g of cambiados) g.lateralComoAntes = true;
    const S4antes = conOrdenUnaVez(S, orden);
    const peores = cambiados.filter((g) => peorQue(comoQueda(S4, g), comoQueda(S4antes, g)));
    _interno.depurarLateral?.(cambiados.map((g) => ({ primero: g.primero, ultimo: g.ultimo, d: nuevas.get(g).d, partes: nuevas.get(g).partes, nuevo: comoQueda(S4, g), antes: comoQueda(S4antes, g), peor: peores.includes(g) })));
    for (const g of cambiados) if (!peores.includes(g)) [g.lateralComoAntes, g.normalLateral] = [false, nuevas.get(g)];
    if (peores.length === cambiados.length) return S4antes;
    usoNuevo = true;
    return peores.length ? conOrdenUnaVez(S, orden) : S4;
  };
  const conOrdenUnaVez = (S, orden) => {
    const refs = [columna(des, 0), columna(des, 1)].map((c) => [...c]);
    // (Parte 5) Las manos que se tocan entre sí: hacia dónde se separan, una vez por grupo (direccionLateral)
    for (const g of new Set(orden.map((o, f) => (o?.lateral ? grupoDe[f] : null)).filter(Boolean))) g.normalLateral = direccionLateral(g, S, orden);
    const mueve = [[], []];
    orden.forEach((o, f) => {
      if (!o?.lateral) return;
      const normal = grupoDe[f]?.normalLateral?.d ?? o.normal;
      const maximo = grupoDe[f]?.normalLateral?.maximo ?? LATERAL_MAXIMO;
      const [pI, pD] = grupoDe[f]?.normalLateral?.partes ?? [0.5, 0.5];
      const [a, b] = [S[0][f].est, S[1][f].est];
      const mover = (t) => [ponerBrazo(des[f][0], sumar(a.muneca, escalar(normal, t * pI)), a.alfa), ponerBrazo(des[f][1], sumar(b.muneca, escalar(normal, -t * pD)), b.alfa)];
      // (las manos y también las muñecas y los antebrazos, que con las manos juntas también se tocan)
      // (si para quedar lado a lado hay que separarlas más de LATERAL_MAXIMO, por ejemplo con los pulgares cruzados, mejor no:
      // se resuelven como las demás, una por delante)
      const t = avanzar((x) => { const [p, q] = mover(x); return honduraEntre(p.piezas, q.piezas, ["mano", "antebrazo"], ["mano", "antebrazo"]); }, maximo);
      if (t === null) return;
      // (donde la dirección es la de antes, como antes; donde cambió, se suaviza abajo)
      if (!grupoDe[f]?.normalLateral?.cambio) mover(t).forEach((e, i) => { refs[i][f] = { ...des[f][i], muneca: e.muneca, codo: e.codo, piezas: { ...des[f][i].piezas, mano: e.piezas.mano } }; });
      else mover(t).forEach((e, i) => { mueve[i][f] = restar(e.muneca, des[f][i].muneca); });
    });
    // (Parte 5: lo que se separan cambia a lo más vmax de una pose a la siguiente, como vector: con los datos de verdad, lo que
    // hace falta brinca de un cuadro a otro y las manos temblaban; donde la dirección no cambió, como antes)
    const suaves = [0, 1].map((i) => (orden.some((o, f) => o?.lateral && grupoDe[f]?.normalLateral?.cambio)
      ? limitarVectores(poses.map((_, f) => mueve[i][f] ?? CERO), tiempos, vmax, poses.map((_, f) => extremo(f) || !(orden[f]?.lateral && grupoDe[f]?.normalLateral?.cambio)))
      : null));
    orden.forEach((o, f) => {
      if (!o?.lateral || !grupoDe[f]?.normalLateral?.cambio) return;
      [0, 1].forEach((i) => {
        const d = suaves[i] ? suaves[i][f] : mueve[i][f];
        if (!d || norma(d) < 1e-9) return;
        const e = ponerBrazo(des[f][i], sumar(des[f][i].muneca, d), S[i][f].est.alfa);
        refs[i][f] = { ...des[f][i], muneca: e.muneca, codo: e.codo, piezas: { ...des[f][i].piezas, mano: e.piezas.mano } };
      });
    });
    // (ronda 3: si las manos se acomodaron de lado, cada brazo otra vez solo con el cuerpo desde ahí, y el de adelante se
    // aparta de ESE: antes se apartaba del de atrás sin acomodar y quedaban metidos 4 cm, que luego la revisión empujaba)
    const Sb = [0, 1].map((i) => (refs[i].some((r, f) => r !== des[f][i]) ? serie(i, refs[i], poses.map(() => null), S[i].cache) : S[i]));
    // (Parte 5: con `cede`, el que se aparta es el de atrás: que sus piezas no entren en las del de adelante, hacia atrás, por su
    // lado de cada pareja de piezas)
    const quienSeAparta = (o) => (o.cede ? 1 - o.F : o.F);
    const S2 = [0, 1].map((i) => {
      const obst = orden.map((o, f) => {
        if (!o || quienSeAparta(o) !== i) return null;
        if (!o.cede) return { piezas: conPiezas(Sb[1 - i][f]), pares: PARES_ADELANTE, u: o.u, dirs: o.dirs };
        return { piezas: conPiezas(Sb[1 - i][f]), pares: PARES_ADELANTE, u: escalar(o.u, -1), dirs: dirsAlReves(o.dirs), atras: true };
      });
      return obst.some(Boolean) ? serie(i, refs[i], obst, S[i].cache) : Sb[i];
    });
    // 3. Si la mano o el antebrazo del que no se apartó entran en el BRAZO del otro (el hombro no se mueve), se aparta.
    const S3 = [0, 1].map((i) => {
      const obst = orden.map((o, f) => {
        if (!o || quienSeAparta(o) === i || !conPiezas(S2[i][f]) || !conPiezas(S2[1 - i][f])) return null;
        const atras = { piezas: conPiezas(S2[1 - i][f]), pares: PARES_ATRAS, u: null };
        return violacion(S2[i][f].est, cuerpos[f], atras, ["mano", "antebrazo"]).prof > FACTIBLE ? atras : null;
      });
      return obst.some(Boolean) ? serie(i, refs[i], obst, S[i].cache) : S2[i];
    });
    // 4. Lo que todavía se toca (el de atrás se movió): el de adelante otra vez, contra el de atrás ya puesto.
    return [0, 1].map((i) => {
      const obst = orden.map((o, f) => (o && o.F === i && conPiezas(S3[i][f]) && conPiezas(S3[1 - i][f]) && honduraEntre(conPiezas(S3[0][f]), conPiezas(S3[1][f])) > FACTIBLE
        ? { piezas: conPiezas(S3[1 - i][f]), pares: PARES_ADELANTE, u: o.u, dirs: o.dirs } : null));
      if (!obst.some(Boolean)) return S3[i];
      const obstTodo = orden.map((o, f) => (o && o.F === i ? { piezas: conPiezas(S3[1 - i][f]), pares: PARES_ADELANTE, u: o.u, dirs: o.dirs } : null));
      return serie(i, refs[i], obstTodo, S[i].cache);
    });
  };
  let sol = resolverTodo(); // sol[i][f]
  const movio = () => sol.some((col, i) => col.some((x, f) => x?.est?.piezas?.mano && (Math.abs(x.delta) > 1e-6 || norma(restar(x.est.muneca, des[f][i].muneca)) > 1e-6)));
  // (ronda 3: y si con las manos nuevas la regla quedó muy distinta de la que se usó para planearlas, las manos se planean
  // otra vez con el antebrazo que de verdad queda y se resuelve una última vez: en TRACTOR el codo del primer plan estaba
  // 10 cm dentro del pecho, la primera vuelta movía la muñeca 30 cm y la mano se planeaba para ESE antebrazo, que luego ya
  // no se dibujaba: la mano daba vueltas.)
  const estadoDe = () => deCuadro.map((k) => [0, 1].map((i) => (sol[i][k]?.est?.piezas?.mano ? { codo: sol[i][k].est.codo, muneca: sol[i][k].est.muneca } : null)));
  if (ctx.replanear && movio()) {
    const usado = estadoDe();
    ctx.replanear(usado);
    if (medio && !transicion) deMedio.forEach((lista, f) => lista.forEach(({ u, k }) => { poses[k] = medio(f, u); cuerpos[k] = cuerposDe(poses[k]); }));
    des = deseados();
    exceso = excesos();
    sol = resolverTodo();
    const ahora = estadoDe();
    const cambio = Math.max(0, ...usado.flatMap((par, f) => par.map((b, i) => (b && ahora[f][i] ? Math.max(norma(restar(b.muneca, ahora[f][i].muneca)), norma(restar(b.codo, ahora[f][i].codo))) : 0))));
    if (cambio >= CAMBIO_PARA_REPLANEAR) {
      ctx.replanear(ahora);
      if (medio && !transicion) deMedio.forEach((lista, f) => lista.forEach(({ u, k }) => { poses[k] = medio(f, u); cuerpos[k] = cuerposDe(poses[k]); }));
      des = deseados();
      exceso = excesos();
      sol = resolverTodo();
    }
  }
  // (Parte 5) y al final, si conviene, el que se mueve es el que se aparta (probarCede); si se queda, las manos se planean otra
  // vez con ese antebrazo y se resuelve una última vez con esa decisión (si no, la mano daba un giro: CARPINTERO, 35°)
  // (revisión de la ronda 3: si así queda peor, peorQue, se vuelve EXACTAMENTE a lo de antes de probar: lo resuelto, el plan de
  // la mano, las poses de en medio y los grupos como estaban. Antes se volvía a planear la mano con el antebrazo de antes, pero
  // planear parte de la mano ya planeada, y CARPINTERO cambiaba (132 → 51 mm, contacto 23 → 16 cuadros) aunque no se quedara)
  const antesDeCede = ultimo ? { sol, des, exceso, poses: [...poses], cuerpos: [...cuerpos], grupos: grupos.map((g) => ({ ...g })), plan: null, uso: usoNuevo } : null;
  const conCede = ultimo ? probarCede(ultimo) : null;
  if (conCede) {
    antesDeCede.plan = ctx.guardarPlan?.() ?? null; // (probarCede no vuelve a planear la mano: el plan es el de antes)
    const cediendo = grupos.filter((g) => g.cedeEn?.size || g.delanteEn?.size);
    const sinCede = cediendo.map((g) => comoQueda(antesDeCede.sol, g));
    for (const g of grupos) [g.cedeFija, g.delanteFija] = [g.cedeEn, g.delanteEn];
    sol = conCede;
    usoNuevo = true;
    if (ctx.replanear) {
      ctx.replanear(estadoDe());
      if (medio && !transicion) deMedio.forEach((lista, f) => lista.forEach(({ u, k }) => { poses[k] = medio(f, u); cuerpos[k] = cuerposDe(poses[k]); }));
      des = deseados();
      exceso = excesos();
      sol = resolverTodo();
      // (si con las manos planeadas otra vez queda peor que sin apartarse el de atrás, como antes, exactamente)
      // (avatar.js da guardarPlan y restaurarPlan; sin ellos, la mano se queda con el último plan)
      const conCedeAhora = cediendo.map((g) => comoQueda(sol, g));
      if (cediendo.some((g, j) => peorQue(conCedeAhora[j], sinCede[j]))) {
        if (antesDeCede.plan) ctx.restaurarPlan(antesDeCede.plan);
        ({ sol, des, exceso } = antesDeCede);
        antesDeCede.poses.forEach((p, k) => { poses[k] = p; });
        antesDeCede.cuerpos.forEach((c, k) => { cuerpos[k] = c; });
        grupos.forEach((g, j) => {
          for (const clave of Object.keys(g)) if (!(clave in antesDeCede.grupos[j])) delete g[clave];
          Object.assign(g, antesDeCede.grupos[j]);
        });
        usoNuevo = antesDeCede.uso;
        _interno.depurarCede?.({ revierte: cediendo.map((g, j) => ({ sin: sinCede[j], con: conCedeAhora[j] })) });
      }
    }
  }
  const delta = poses.map((_, f) => [0, 1].map((i) => (sol[i][f]?.est?.piezas?.mano ? restar(sol[i][f].est.muneca, des[f][i].muneca) : CERO)));
  const giro = poses.map((_, f) => [0, 1].map((i) => sol[i][f]?.delta ?? 0));
  // La regla con lo que de verdad se dibuja: la mano se vuelve a limitar con el codo nuevo y puede quedar un poco
  // distinta de la que se usó al resolver; donde así algo entra, se resuelve esa pose otra vez desde lo dibujado.
  // (ronda 4: `dibujo`, con los dedos que se dibujan, con la forma estable; si no, con los que resuelve la regla. Lo que se repara,
  // los codos, lo que se acerca y lo que se afina va con los dibujados; cómo quedó la seña, para elegir, con los de la regla)
  const realDe = (f, i, dibujo = true) => {
    const a = alfa0[f][i] ?? des[f][i]?.alfa;
    const b = ctx.brazo(poses[f], i, a != null ? { correccion: sumar(base[f][i], delta[f][i]), alfa: a + giro[f][i], dibujo } : { correccion: sumar(base[f][i], delta[f][i]), buscar: true, dibujo });
    if (b?.mano) b.piezas = piezasDeEstado(b, ctx.palma);
    return b?.mano ? b : null;
  };
  const ordenes = poses.map((_, f) => {
    const g = grupoDe[f];
    if (!g) return null;
    let o = { F: g.frente, u: g.u, dirs: g.dirs, cede: Boolean(g.cedeEn?.has(f)) && !g.lateral && !fijas[f][1 - g.frente] };
    if (fijas[f][o.F] && !fijas[f][1 - o.F]) o = { F: 1 - o.F, u: escalar(o.u, -1), dirs: null, cede: false };
    else if (g.delanteFija?.has(f) && !g.lateral && !fijas[f][1 - o.F]) o = { F: 1 - o.F, u: [0, 0, 1], dirs: null, cede: false }; // (ronda 4)
    return o;
  });
  /**
   * (Ronda 4) Acerca las manos que en el clip se apoyan una en otra (ACERCAR): en cada episodio del clip (las poses seguidas en
   * que las manos, o una mano y el otro antebrazo, quedan a ACERCAR.casi o menos, con al menos una tocándose) y donde una mano
   * casi no se mueve respecto a la otra, si lo resuelto las deja separadas más de ACERCAR.toca, se acercan por la normal del
   * contacto hasta quedar a HOLGURA_CRUCES (las dos la mitad; si una se mueve en el clip y la otra casi no, la que se mueve
   * CEDE.parte), sin pasar de ACERCAR.maximo y solo si así nada entra en nada (si no, menos). Lo que se acercan aparece y se
   * quita a lo más a VELOCIDAD_CORRECCION (achicando, nunca extendiéndolo a poses que no lo piden). Cambia `delta` y devuelve en
   * qué poses acercó.
   */
  const acercarManos = () => {
    const separacion = (I, D) => {
      let mejor = null;
      for (const [a, b] of [["mano", "mano"], ["mano", "antebrazo"], ["antebrazo", "mano"]]) {
        if (!I[a] || !D[b]) continue;
        const c = contactoPiezas(I[a], D[b]);
        if (c.normal && (!mejor || c.prof > mejor.prof)) mejor = c;
      }
      return mejor; // (prof > 0: se hunden; −prof es lo que las separa)
    };
    // el clip: con la mano fina (como se dibuja y como se mide)
    const fina = (b) => ({ ...b.piezas, mano: piezaDeMano(b.mano, b.izquierda, ctx.palma) });
    const enClip = poses.map((_, f) => {
      if (!des[f][0]?.mano || !des[f][1]?.mano || fijas[f][0] || fijas[f][1]) return null;
      const c = separacion(fina(des[f][0]), fina(des[f][1]));
      return c ? -c.prof : null;
    });
    const quiere = new Array(n).fill(false);
    const esCuadro = new Set(deCuadro);
    const pasoCuadro = tiempos0.length > 1 ? (tiempos0[tiempos0.length - 1] - tiempos0[0]) / (tiempos0.length - 1) : 0;
    for (let f = 0; f < n; f++) {
      if (quiere[f] || enClip[f] == null || enClip[f] > ACERCAR.casi) continue;
      let g = f;
      while (g + 1 < n && enClip[g + 1] != null && enClip[g + 1] <= ACERCAR.casi) g++;
      // (tocándose en cuadros del clip que suman al menos ACERCAR.tocaMinimo segundos: con un roce de un cuadro, una mano que pasa
      // despacio junto a la otra quedaba pegada a ella todo el episodio. Solo cuentan los cuadros del clip, no los instantes de en
      // medio que se agregan para resolver)
      let toca = 0;
      for (let k = f; k <= g; k++) if (enClip[k] <= ACERCAR.toca && esCuadro.has(k)) toca += pasoCuadro;
      if (toca >= ACERCAR.tocaMinimo - 1e-9) for (let k = f; k <= g; k++) quiere[k] = true;
      f = g;
    }
    _interno.depurarAcercar?.({ enClip, quiere, esCuadro, tiempos });
    if (!quiere.some(Boolean)) return null;
    // (una mano respecto a la otra en el clip, m/s)
    const relativa = (f) => {
      const [a, b] = [Math.max(f - 1, 0), Math.min(f + 1, n - 1)];
      if (b === a || !des[a][0]?.mano || !des[b][0]?.mano || !des[a][1]?.mano || !des[b][1]?.mano) return 0;
      const r = restar(restar(des[b][1].muneca, des[b][0].muneca), restar(des[a][1].muneca, des[a][0].muneca));
      return norma(r) / Math.max(tiempos[b] - tiempos[a], 1e-6);
    };
    const reales = (f, extra = null) => [0, 1].map((i) => {
      const r = realDe(f, i);
      if (!r || !extra) return r;
      const e = ponerBrazo(r, sumar(r.muneca, extra[i]), r.alfa);
      return { ...r, muneca: e.muneca, codo: e.codo, alfa: e.alfa, piezas: e.piezas };
    });
    // (y con la mano fina, como se dibuja y se mide: la gruesa con que se resuelve puede quedarse corta hasta 4 mm en algún
    // punto, y al acercar a 1.5 mm la dibujada llegaba a hundirse 4–5 mm en el otro antebrazo: ORDENAR, TAXI)
    const finas = (b) => ({ ...b.piezas, mano: piezaDeMano({ ...b.mano, puntos: b.mano.puntos.map((q) => sumar(q, restar(b.muneca, b.mano.puntos[0]))) }, b.izquierda, ctx.palma) });
    const libre = (brazos, f) => {
      if (honduraDePose(brazos, cuerpos[f], fijas[f]) > FACTIBLE) return false;
      const [I, D] = brazos.map(finas);
      return honduraEntre(I, D, ["mano", "antebrazo"], ["mano", "antebrazo"]) <= FACTIBLE;
    };
    const acerca = poses.map(() => [CERO, CERO]);
    for (let f = 0; f < n; f++) {
      if (!quiere[f] || extremo(f) || relativa(f) > ACERCAR.relativa) continue;
      const real = reales(f);
      if (!real[0] || !real[1]) continue;
      const c = separacion(real[0].piezas, real[1].piezas);
      if (!c || -c.prof <= ACERCAR.toca) continue;
      const falta = Math.min(-c.prof - HOLGURA_CRUCES, ACERCAR.maximo);
      const [vI, vD] = [rapidez[f][0], rapidez[f][1]];
      const partes = vD >= CEDE.razon * vI + CEDE.margen ? [1 - CEDE.parte, CEDE.parte] : vI >= CEDE.razon * vD + CEDE.margen ? [CEDE.parte, 1 - CEDE.parte] : [0.5, 0.5];
      // (la normal va de la pieza derecha a la izquierda: la izquierda se acerca por −normal y la derecha por +normal)
      for (const k of [1, 0.75, 0.5, 0.25]) {
        const mover = [escalar(c.normal, -falta * k * partes[0]), escalar(c.normal, falta * k * partes[1])];
        if (libre(reales(f, mover), f)) { acerca[f] = mover; break; }
      }
    }
    // (que aparezca y se quite a lo más a VELOCIDAD_CORRECCION: de dos poses vecinas que difieren de más, la que pide más se
    // achica; así nunca se acerca una pose que no lo pidió) y otra vez que nada entre (si no, a la mitad, o nada)
    const suaves = [0, 1].map((i) => limitarVectoresHaciaAbajo(acerca.map((x) => x[i]), tiempos, VELOCIDAD_CORRECCION));
    const usadas = [];
    for (let f = 0; f < n; f++) {
      let mover = [suaves[0][f], suaves[1][f]];
      if (norma(mover[0]) + norma(mover[1]) < 1e-6) continue;
      if (!libre(reales(f, mover), f)) mover = mover.map((v) => escalar(v, 0.5));
      if (!libre(reales(f, mover), f)) continue;
      // (y con lo que de verdad se dibuja: con el codo nuevo la mano se vuelve a limitar y puede girar un poco; si así algo entra,
      // a la mitad, y si no, nada)
      let puesto = false;
      for (const k of [1, 0.5]) {
        for (const i of [0, 1]) delta[f][i] = sumar(delta[f][i], escalar(mover[i], k));
        if (libre([realDe(f, 0), realDe(f, 1)], f)) { puesto = true; break; }
        for (const i of [0, 1]) delta[f][i] = restar(delta[f][i], escalar(mover[i], k));
      }
      if (puesto) usadas.push(f);
    }
    return usadas;
  };
  const VUELTAS_REPARAR = 4;
  for (let vuelta = 0; vuelta < VUELTAS_REPARAR; vuelta++) {
    let reparo = false;
    for (let f = 0; f < n; f++) {
      if (extremo(f) || (!des[f][0]?.mano && !des[f][1]?.mano)) continue;
      const real = [0, 1].map((i) => (des[f][i]?.mano ? realDe(f, i) : null));
      if (honduraDePose(real, cuerpos[f], fijas[f]) <= FACTIBLE) continue;
      // (ronda 3: primero un arreglo chico, ARREGLO_CHICO, desde lo que se dibuja; solo si no alcanza, la regla en esa pose)
      reparo = true;
      const chico = arregloChico(real, cuerpos[f], fijas[f], ordenes[f]) ?? arregloChico(real, cuerpos[f], fijas[f], ordenes[f], ARREGLO_GRANDE);
      if (chico) {
        chico.forEach((x, i) => {
          if (!x || !real[i]) return;
          delta[f][i] = sumar(delta[f][i], x.d);
          giro[f][i] += envolverAngulo((x.alfa ?? real[i].alfa) - real[i].alfa);
        });
        continue;
      }
      const S = reglaEnPose(real, cuerpos[f], fijas[f], exceso[f], ordenes[f], [0, 1].map((i) => Math.sign(giro[f][i])));
      S.forEach((x, i) => {
        if (!x.est?.piezas?.mano || !real[i]) return;
        delta[f][i] = sumar(delta[f][i], restar(x.est.muneca, real[i].muneca));
        giro[f][i] += x.delta ?? 0;
      });
    }
    // (lo que se reparó tampoco brinca: la muñeca sigue cambiando a lo más vmax, como vector; y se revisa otra vez. En la
    // última vuelta, solo donde así nada entra: lo demás se queda como se reparó, para que nada se atraviese)
    if (!reparo) break;
    const antes = delta.map((x) => [...x]);
    for (const i of [0, 1]) {
      const env = limitarVectores(delta.map((x) => x[i]), tiempos, vmax, poses.map((_, f) => extremo(f)));
      env.forEach((v, f) => { delta[f][i] = v; });
    }
    if (vuelta === VUELTAS_REPARAR - 1) {
      for (let f = 0; f < n; f++) {
        if (extremo(f) || (!des[f][0]?.mano && !des[f][1]?.mano)) continue;
        const real = [0, 1].map((i) => (des[f][i]?.mano ? realDe(f, i) : null));
        if (honduraDePose(real, cuerpos[f], fijas[f]) > FACTIBLE) delta[f] = antes[f];
      }
    }
  }
  // (ronda 4) Y las manos que en el clip se apoyan una en otra, que se toquen (acercarManos): hoy la regla solo separa, y lo que
  // separó (o el freno con que se quita) dejaba las manos a centímetros donde el clip las tiene juntas.
  const acercadas = !transicion && OPCIONES_CRUCES.acercar ? acercarManos() : null;
  _interno.depurar?.({ tiempos, sol, des, delta, giro, transicion, acercadas });
  // Lo que queda: las correcciones y los codos que se dibujan.
  const correcciones = poses.map((_, f) => [0, 1].map((i) => sumar(base[f][i], delta[f][i])));
  const codos = poses.map((p, f) => [0, 1].map((i) => {
    if (extremo(f) && (f === 0 ? inicio : fin).codos?.[i]) return (f === 0 ? inicio : fin).codos[i];
    return realDe(f, i)?.codo ?? null;
  }));
  // Afinar: entre dos muestras seguidas, el instante de en medio como se va a dibujar (la corrección mezclada y el codo
  // girando de uno a otro); si ahí algo entra, se agrega una muestra en ese instante, resuelta desde lo interpolado, y se
  // revisan las dos mitades (hasta NIVELES_AFINAR veces más fino). Solo donde algo anda cerca o la regla movió algo.
  const extras = [];
  const pideMas = new Set();
  if (ctx.poseEn) {
    // (ronda 3: y donde lo que se dibuja anda a menos de CERCA_AFINAR de algo: entre dos muestras que no se tocan, una mano
    // podía pasar por el otro antebrazo)
    const cerca = poses.map((_, f) => grupoDe[f] || [0, 1].some((i) => norma(delta[f][i]) > 1e-6 || Math.abs(giro[f][i]) > 1e-6 || (sol[i][f]?.v && sol[i][f].v.prof > -CERCA_MEDIO))
      || honduraDePose([0, 1].map((i) => (des[f][i]?.mano ? realDe(f, i) : null)), cuerpos[f], fijas[f]) > -CERCA_AFINAR);
    const afinar = (a, b, nivel) => {
      const t = (a.t + b.t) / 2;
      const pose = ctx.poseEn(t);
      const cs = cuerposDe(pose);
      const real = [0, 1].map((i) => {
        if (!a.codos[i] || !b.codos[i]) return null;
        const r = ctx.brazo(pose, i, { correccion: mezclar(a.correcciones[i], b.correcciones[i], 0.5), codoEntre: [a.codos[i], b.codos[i], 0.5], dibujo: true });
        if (r?.mano) r.piezas = piezasDeEstado(r, ctx.palma);
        return r?.mano ? r : null;
      });
      if (!real[0] && !real[1]) return;
      const fijasM = [0, 1].map((i) => ctx.bloqueo(pose, i) >= 1);
      const orden = a.orden ?? b.orden ?? null;
      if (honduraDePose(real, cs, fijasM) <= FACTIBLE) {
        // (ronda 3: aunque el de en medio cumpla, si algo entra a un cuarto o a tres cuartos se revisan las dos mitades, con
        // el de en medio tal como se interpola: sin eso, un cruce entre dos muestras que no tocaba el de en medio se quedaba)
        if (nivel + 1 < NIVELES_AFINAR) {
          const m0 = { t, correcciones: [0, 1].map((i) => mezclar(a.correcciones[i], b.correcciones[i], 0.5)), codos: real.map((r, i) => r?.codo ?? a.codos[i]), orden };
          afinar(a, m0, nivel + 1);
          afinar(m0, b, nivel + 1);
        }
        return;
      }
      const m = { t, correcciones: [0, 1].map((i) => mezclar(a.correcciones[i], b.correcciones[i], 0.5)), codos: [null, null], orden };
      // (ronda 3: primero un arreglo chico desde lo interpolado; la regla de una pose suelta, que podía irse lejos y meter
      // un brinco, solo si con ARREGLO_CHICO no alcanza)
      // (y nunca más de lo que la muñeca puede cambiar en ese tiempo, a vmax: si no, la muestra nueva era un brinco; en ABRAZAR
      // la mano bajaba 10 cm y regresaba en un cuadro)
      const tope = Math.min(ARREGLO_GRANDE, 1.5 * vmax * Math.min(t - a.t, b.t - t) + 0.005);
      let chico = arregloChico(real, cs, fijasM, orden, Math.min(ARREGLO_AL_AFINAR, tope)) ?? arregloChico(real, cs, fijasM, orden, tope, true);
      let S = null;
      if (!chico) {
        // (en el clip, ese cuadro se resuelve otra vez con más instantes: ver abajo; si ya se hizo, o en una transición,
        // lo que haga falta: que nada se atraviese gana, aunque se note)
        if (medio && !transicion && !subdividir) {
          pideMas.add(tiempos0.findIndex((x) => x >= t - 1e-9));
          return;
        }
        // (en una transición, solo con lo interpolado algo más lejos, nunca la regla de una pose suelta: sus muestras están
        // a 1/60 s y ahí un empuje grande se veía como un giro de la mano)
        chico = arregloChico(real, cs, fijasM, orden, transicion ? Math.min(ARREGLO_GRANDE, 2 * tope) : ARREGLO_GRANDE);
        if (!chico && transicion) return;
        if (!chico) S = reglaEnPose(real, cs, fijasM, [null, null], orden);
      }
      [0, 1].forEach((i) => {
        if (!real[i]) return;
        const [mueve, alfa] = chico ? [chico[i].d, chico[i].alfa] : [S[i].est?.piezas?.mano ? restar(S[i].est.muneca, real[i].muneca) : CERO, S[i].est?.alfa ?? real[i].alfa];
        m.correcciones[i] = sumar(m.correcciones[i], mueve);
        const r = ctx.brazo(pose, i, { correccion: m.correcciones[i], alfa });
        m.codos[i] = r?.mano ? r.codo : real[i].codo;
      });
      extras.push(m);
      if (nivel + 1 < NIVELES_AFINAR) { afinar(a, m, nivel + 1); afinar(m, b, nivel + 1); }
    };
    const muestraDe = (f) => ({ t: tiempos[f], correcciones: correcciones[f], codos: codos[f], orden: ordenes[f], cerca: cerca[f] });
    for (let f = 0; f + 1 < n; f++) if (cerca[f] || cerca[f + 1]) afinar(muestraDe(f), muestraDe(f + 1), 0);
    // (las muestras nuevas cambian lo que se interpola junto a ellas: se revisa otra vez entre cada par seguido, con ellas)
    for (let vuelta = 0; vuelta < 2 && extras.length; vuelta++) {
      const antes = extras.length;
      const todas = [...poses.map((_, f) => muestraDe(f)), ...extras.map((x) => ({ ...x, cerca: true }))].sort((x, y) => x.t - y.t);
      for (let k = 0; k + 1 < todas.length; k++) if ((todas[k].cerca || todas[k + 1].cerca) && todas[k + 1].t - todas[k].t > 1e-4) afinar(todas[k], todas[k + 1], NIVELES_AFINAR - 1);
      if (extras.length === antes) break;
    }
    extras.sort((x, y) => x.t - y.t);
  }
  // Si en el clip quedaron instantes entre dos muestras que no se pudieron arreglar sin brinco, todo otra vez con tres
  // instantes en esos cuadros (una vez): así lo que se guarda casi no cambia de uno a otro y la serie misma los cuida.
  if (pideMas.size && medio && !transicion && !subdividir) {
    pideMas.delete(-1);
    pideMas.delete(0);
    if (pideMas.size) {
      // (si lo nuevo se usó en esta vuelta, también cuenta: la mano ya se planeó con ello)
      const r = resolverCrucesCon(poses0, tiempos0, ctx, { medio, depurar, subdividir: pideMas, comoAntes });
      r.usoNuevo ||= usoNuevo;
      return r;
    }
  }
  // Lo que la regla no pudo (para medir).
  const imposibles = [];
  sol.forEach((col, i) => col.forEach((x, f) => { if (x?.imposible) imposibles.push({ f, t: tiempos[f], i, prof: x.v?.prof ?? null, parte: x.v?.parte ?? null, contra: x.v?.contra ?? null, modo: grupoDe[f]?.modo ?? null, frente: grupoDe[f]?.frente ?? null }); }));
  if (depurar) depurar({ grupos: grupos.map((g) => ({ primero: g.primero, ultimo: g.ultimo, frente: g.frente, lateral: g.lateral, z: g.z })), imposibles });
  const medios = new Map([...deMedio].map(([f, lista]) => [f, lista.map(({ u, k }) => ({ u, correcciones: correcciones[k], codos: codos[k], orden: ordenes[k] }))]));
  // (revisión de la ronda 3) Cómo quedó la seña, para que resolverCruces compare con como antes (peorEnClip): como comoQueda,
  // en toda la seña y con lo que de verdad se dibuja, más lo más que la mano gira de más de una muestra a la siguiente (°/s).
  // El contacto, con la mano fina (como se dibuja y como lo mide medir_cruces), no con la gruesa con que se resuelve: con la
  // gruesa, en BANDERA las manos «se tocaban» aunque en lo dibujado ya no.
  let calidad = null;
  if (!transicion) {
    calidad = { quieto: [0, 0], mueve: [0, 0], toca: 0, codo: 0, muneca: 0, mano: 0, imposibles: imposibles.length };
    const fina = (b) => ({ antebrazo: b.piezas.antebrazo, mano: piezaDeMano(b.mano, b.izquierda, ctx.palma) });
    const PARES = [["mano", "mano"], ["mano", "antebrazo"], ["antebrazo", "mano"]];
    const reales = poses.map((_, f) => [0, 1].map((i) => (des[f][i]?.mano ? realDe(f, i, false) : null)));
    for (let f = 0; f < n; f++) {
      const real = reales[f];
      for (const i of [0, 1]) {
        if (!real[i]) continue;
        const d = norma(delta[f][i]);
        if (rapidez[f][i] < CEDE.quieto) calidad.quieto[i] = Math.max(calidad.quieto[i], d);
        else calidad.mueve[i] = Math.max(calidad.mueve[i], d);
      }
      if (real[0] && real[1]) {
        const [d0, d1] = [fina(des[f][0]), fina(des[f][1])];
        const pares = PARES.filter(([x, y]) => profundidadPiezas(d0[x], d1[y]) > 0);
        if (pares.length) {
          const [r0, r1] = [fina(real[0]), fina(real[1])];
          if (Math.min(...pares.map(([x, y]) => -profundidadPiezas(r0[x], r1[y]))) <= TOLERANCIA_CRUCES) calidad.toca++;
        }
      }
      if (f === 0) continue;
      const dt = Math.max(tiempos[f] - tiempos[f - 1], 1e-6);
      for (const i of [0, 1]) {
        const [a, b, da, db] = [reales[f - 1][i], real[i], des[f - 1][i], des[f][i]];
        if (!a || !b || !da?.mano || !db?.mano) continue;
        calidad.codo = Math.max(calidad.codo, (norma(restar(b.codo, a.codo)) - norma(restar(db.codo, da.codo))) / dt);
        calidad.muneca = Math.max(calidad.muneca, norma(restar(delta[f][i], delta[f - 1][i])) / dt);
        const giro = (x, y) => (180 / Math.PI) * Math.acos(Math.max(-1, Math.min(1, (punto(x[0], y[0]) + punto(x[1], y[1]) + punto(x[2], y[2]) - 1) / 2)));
        calidad.mano = Math.max(calidad.mano, (giro(marcoMano(a.mano.puntos), marcoMano(b.mano.puntos)) - giro(marcoMano(da.mano.puntos), marcoMano(db.mano.puntos))) / dt);
      }
    }
  }
  return {
    calidad, usoNuevo,
    correcciones: deCuadro.map((k) => correcciones[k]), codos: deCuadro.map((k) => codos[k]), medios, ordenes: deCuadro.map((k) => ordenes[k]), extras,
    grupos: grupos.map((g) => ({ ...g, primero: deCuadro.findIndex((k) => k >= g.primero), ultimo: deCuadro.findLastIndex((k) => k <= g.ultimo) })), imposibles,
  };
}

/**
 * Ronda 3: la serie de vectores (lo que la regla mueve una muñeca) con cambios de a lo más `vmax`·dt de una muestra a
 * la siguiente, COMO VECTOR (en la ronda 2 solo se cuidaba el tamaño: entre dos muestras que empujaban en direcciones
 * distintas, de abajo a arriba, el vector brincaba). De dos muestras vecinas que se alejan de más, la que pide menos se
 * acerca a la que pide más (así lo que hace falta nunca se pierde); las `fijas` no se mueven (y si las dos son fijas,
 * nada). Hacia adelante y hacia atrás hasta que no cambia.
 */
function limitarVectores(serie, tiempos, vmax, fijas) {
  const s = serie.map((v) => [...v]);
  const n = s.length;
  const acercar = (f, g) => {
    const d = restar(s[g], s[f]);
    const max = vmax * Math.abs(tiempos[g] - tiempos[f]) + 1e-9;
    const nd = norma(d);
    if (nd <= max) return false;
    // la que pide menos va hacia la otra; si es fija, la otra (si las dos lo son, nada)
    let [mover, ancla] = norma(s[g]) <= norma(s[f]) ? [g, f] : [f, g];
    if (fijas[mover]) [mover, ancla] = [ancla, mover];
    if (fijas[mover]) return false;
    s[mover] = sumar(s[ancla], escalar(restar(s[mover], s[ancla]), max / nd));
    return true;
  };
  for (let vuelta = 0; vuelta < 2 * n + 4; vuelta++) {
    let cambio = false;
    for (let f = 1; f < n; f++) cambio = acercar(f - 1, f) || cambio;
    for (let f = n - 2; f >= 0; f--) cambio = acercar(f + 1, f) || cambio;
    if (!cambio) break;
  }
  return s;
}

/**
 * (Ronda 4) Como limitarVectores, pero de dos muestras vecinas que se alejan de más, la que pide MÁS se acerca a la otra: lo
 * que pide cada muestra solo se achica, nunca se extiende a las vecinas (para lo que acerca dos manos: acercarManos).
 */
function limitarVectoresHaciaAbajo(serie, tiempos, vmax) {
  const s = serie.map((v) => [...v]);
  const n = s.length;
  const acercar = (f, g) => {
    const d = restar(s[g], s[f]);
    const max = vmax * Math.abs(tiempos[g] - tiempos[f]) + 1e-9;
    const nd = norma(d);
    if (nd <= max) return false;
    const [mover, ancla] = norma(s[g]) >= norma(s[f]) ? [g, f] : [f, g];
    s[mover] = sumar(s[ancla], escalar(restar(s[mover], s[ancla]), max / nd));
    return true;
  };
  for (let vuelta = 0; vuelta < 2 * n + 4; vuelta++) {
    let cambio = false;
    for (let f = 1; f < n; f++) cambio = acercar(f - 1, f) || cambio;
    for (let f = n - 2; f >= 0; f--) cambio = acercar(f + 1, f) || cambio;
    if (!cambio) break;
  }
  return s;
}

/**
 * Los ángulos de partida del codo en una transición (circuloDelCodo: medido desde su polo, abajo y afuera, como en
 * codoNatural), de un extremo al otro con la rampa de cada brazo (`s[f][i]`). Así pasa por donde lo pondría una persona
 * y no da la vuelta por arriba.
 */
function alfasDeTransicion(s, inicio, fin) {
  return s.map((sf) => [0, 1].map((i) => {
    const [a, b] = [inicio.alfas?.[i] ?? null, fin.alfas?.[i] ?? null];
    if (a === null || b === null) return a ?? b;
    return a + envolverAngulo(b - a) * sf[i];
  }));
}

const suaveCruces = (t) => { const u = acotar(t, 0, 1); return u * u * (3 - 2 * u); };
const envolverAngulo = (a) => Math.atan2(Math.sin(a), Math.cos(a));

/**
 * Las piezas de los dos brazos de una pose sencilla, para decidir si una transición cruza los brazos (avatar.js,
 * escalonar): cápsulas de brazo, antebrazo y mano (de la muñeca al centro de los dedos, del tamaño de la mano
 * dibujada) a partir de hombro, codo, muñeca y mano de los datos. `brazos[i]` = {hombro, codo, muneca, mano | null}.
 */
export function capsulasDeBrazos(brazos, k, palma) {
  return brazos.map((b) => {
    if (!b) return null;
    const salida = {
      brazo: prim(b.hombro, b.codo, BRAZO.brazo * k),
      antebrazo: prim(b.codo, b.muneca, BRAZO.antebrazo * k),
      mano: null,
    };
    if (b.mano) {
      const largo = norma(restar(b.mano[9], b.mano[0])) || 1;
      const centro = escalar(sumar(sumar(b.mano[8], b.mano[12]), sumar(b.mano[16], b.mano[9])), 0.25);
      const hacia = escalar(restar(centro, b.mano[0]), palma / largo);
      salida.mano = prim(b.muneca, sumar(b.muneca, hacia), 0.4 * palma);
    }
    return salida;
  });
}

/** Lo más hondo entre las cápsulas de los dos brazos (capsulasDeBrazos), sin brazo con brazo; −Infinity si falta uno. */
export function honduraDeCapsulas([I, D]) {
  if (!I || !D) return -Infinity;
  let max = -Infinity;
  for (const a of PIEZAS_BRAZO) {
    for (const b of PIEZAS_BRAZO) {
      if (a === "brazo" && b === "brazo") continue;
      if (I[a] && D[b]) max = Math.max(max, profundidadPrimitivas(I[a], D[b]));
    }
  }
  return max;
}
