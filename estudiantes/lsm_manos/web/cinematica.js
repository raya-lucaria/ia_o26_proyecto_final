// Cinemática del avatar sin three.js (para poder probarla con node): vectores, una mano
// con proporciones y articulaciones humanas, y el codo que deja la muñeca menos doblada.
//
// Los 21 puntos de MediaPipe traen falanges de largo irreal (la proximal del índice sale
// más corta que la media) y a veces dedos doblados hacia el dorso. `anatomizar` mide de
// los datos solo los ángulos de cada articulación, los recorta a lo que una mano puede
// hacer y reconstruye la mano con huesos de largo fijo.

export const sumar = (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
export const restar = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
export const escalar = (a, k) => [a[0] * k, a[1] * k, a[2] * k];
export const punto = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
export const norma = (a) => Math.hypot(a[0], a[1], a[2]);
export const unitario = (a) => escalar(a, 1 / (norma(a) || 1));
export const cruz = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
export const mezclar = (a, b, t) => sumar(a, escalar(restar(b, a), t));
export const medio = (a, b) => mezclar(a, b, 0.5);
export const espejo = (a) => [-a[0], a[1], a[2]];

/** La componente de `v` perpendicular a `eje` (unitario); `otro` si casi no queda nada. */
export function perpendicular(v, eje, otro) {
  const resto = restar(v, escalar(eje, punto(v, eje)));
  return norma(resto) > 1e-3 ? unitario(resto) : perpendicular(otro, eje, [0, 0, 1]);
}

const grados = (g) => (g * Math.PI) / 180;
const acotar = (v, bajo, alto) => Math.min(Math.max(v, bajo), alto);

/**
 * Marco propio de una mano derecha: x del meñique al índice, y de la muñeca al nudillo
 * del medio y z = x × y, que en una mano derecha sale por la palma.
 */
export function marcoMano(forma) {
  const y = unitario(restar(forma[9], forma[0]));
  const x = perpendicular(restar(forma[5], forma[17]), y, [1, 0, 0]);
  return [x, y, cruz(x, y)];
}

// ---------- Unir dos manos girando, no punto por punto (N12) ----------
// Mover cada punto en línea recta de una mano a otra que está girada toma el atajo por dentro
// del arco: a la mitad la mano sale aplastada. Aquí se separa el giro de la forma: el marco de
// la mano se interpola como rotación (slerp de cuaterniones) y la forma, en ese marco.

/** Cuaternión [w, x, y, z] de la rotación cuyas columnas son el marco [x, y, z]. */
export function cuaternionDeMarco([x, y, z]) {
  const traza = x[0] + y[1] + z[2];
  let q;
  if (traza > 0) {
    const s = 2 * Math.sqrt(traza + 1);
    q = [s / 4, (y[2] - z[1]) / s, (z[0] - x[2]) / s, (x[1] - y[0]) / s];
  } else if (x[0] > y[1] && x[0] > z[2]) {
    const s = 2 * Math.sqrt(1 + x[0] - y[1] - z[2]);
    q = [(y[2] - z[1]) / s, s / 4, (y[0] + x[1]) / s, (z[0] + x[2]) / s];
  } else if (y[1] > z[2]) {
    const s = 2 * Math.sqrt(1 + y[1] - x[0] - z[2]);
    q = [(z[0] - x[2]) / s, (y[0] + x[1]) / s, s / 4, (z[1] + y[2]) / s];
  } else {
    const s = 2 * Math.sqrt(1 + z[2] - x[0] - y[1]);
    q = [(x[1] - y[0]) / s, (z[0] + x[2]) / s, (z[1] + y[2]) / s, s / 4];
  }
  const n = Math.hypot(...q);
  return q.map((v) => v / n);
}

/** El marco [x, y, z] (columnas de la rotación) del cuaternión unitario q. */
export function marcoDeCuaternion([w, x, y, z]) {
  return [
    [1 - 2 * (y * y + z * z), 2 * (x * y + w * z), 2 * (x * z - w * y)],
    [2 * (x * y - w * z), 1 - 2 * (x * x + z * z), 2 * (y * z + w * x)],
    [2 * (x * z + w * y), 2 * (y * z - w * x), 1 - 2 * (x * x + y * y)],
  ];
}

/** Interpolación esférica: el giro más corto de a a b, a velocidad constante. */
export function slerp(a, b, t) {
  let coseno = a.reduce((s, v, i) => s + v * b[i], 0);
  if (coseno < 0) { b = b.map((v) => -v); coseno = -coseno; } // q y −q son el mismo giro
  if (coseno > 0.9995) { // casi iguales: la recta (normalizada) ya es exacta
    const q = a.map((v, i) => v + (b[i] - v) * t);
    const n = Math.hypot(...q);
    return q.map((v) => v / n);
  }
  const angulo = Math.acos(coseno);
  const ka = Math.sin((1 - t) * angulo) / Math.sin(angulo);
  const kb = Math.sin(t * angulo) / Math.sin(angulo);
  return a.map((v, i) => ka * v + kb * b[i]);
}

/**
 * La mano a fracción t entre las manos a y b (21 puntos cada una, en el mundo): la muñeca
 * en línea recta, el marco por slerp y cada punto en ese marco. En t = 0 da a y en t = 1, b.
 */
export function mezclarMano(a, b, t) {
  if (!a || !b) return a ?? b;
  const [ma, mb] = [marcoMano(a), marcoMano(b)];
  const local = (mano, [x, y, z]) => mano.map((p) => {
    const d = restar(p, mano[0]);
    return [punto(d, x), punto(d, y), punto(d, z)];
  });
  const [la, lb] = [local(a, ma), local(b, mb)];
  const marco = marcoDeCuaternion(slerp(cuaternionDeMarco(ma), cuaternionDeMarco(mb), t));
  const muneca = mezclar(a[0], b[0], t);
  return la.map((p, i) => sumar(muneca, enMundo(marco, mezclar(p, lb[i], t))));
}

/**
 * Promedio ponderado de varias manos sin aplastarlas: los marcos se promedian como
 * cuaterniones (alineados al del medio y normalizados, exacto para giros chicos como los de
 * cuadros vecinos) y la forma, en el marco de cada mano. Las manos null no cuentan.
 */
export function promediarManos(manos, pesos) {
  const usadas = manos.map((m, i) => [m, pesos[i]]).filter(([m]) => m);
  if (!usadas.length) return null;
  const total = usadas.reduce((s, [, w]) => s + w, 0);
  const marcos = usadas.map(([m]) => marcoMano(m));
  const referencia = cuaternionDeMarco(marcos[Math.floor(marcos.length / 2)]);
  const q = [0, 0, 0, 0];
  const forma = usadas[0][0].map(() => [0, 0, 0]);
  let muneca = [0, 0, 0];
  usadas.forEach(([m, w], k) => {
    let qk = cuaternionDeMarco(marcos[k]);
    if (qk.reduce((s, v, i) => s + v * referencia[i], 0) < 0) qk = qk.map((v) => -v);
    qk.forEach((v, i) => { q[i] += (w / total) * v; });
    const [x, y, z] = marcos[k];
    m.forEach((p, i) => {
      const d = restar(p, m[0]);
      forma[i] = sumar(forma[i], escalar([punto(d, x), punto(d, y), punto(d, z)], w / total));
    });
    muneca = sumar(muneca, escalar(m[0], w / total));
  });
  const n = Math.hypot(...q);
  const marco = marcoDeCuaternion(q.map((v) => v / n));
  return forma.map((p) => sumar(muneca, enMundo(marco, p)));
}

// Mano derecha en su marco (x, y, z de `marcoMano`), en largos de palma (muñeca → nudillo
// del medio). Los nudillos y la base del pulgar son la mediana de las manos de
// animaciones.json; los largos de las falanges son proporciones anatómicas redondeadas
// (proximal > media > distal), porque las de MediaPipe no lo son.
const NUDILLOS = { 5: [0.16, 0.98, 0.03], 9: [0, 1, 0], 13: [-0.14, 0.95, 0.01], 17: [-0.27, 0.82, 0.04] };
const BASE_PULGAR = [0.21, 0.31, 0.12];
export const FALANGES = { 1: [0.45, 0.32, 0.26], 5: [0.4, 0.24, 0.18], 9: [0.44, 0.28, 0.19], 13: [0.41, 0.27, 0.19], 17: [0.32, 0.19, 0.17] };
export const DEDOS = [1, 5, 9, 13, 17]; // punto donde empieza cada dedo (el pulgar, en su base carpometacarpiana)

// Rangos de movimiento (grados): flexión hacia la palma positiva. Se dejan un poco
// cortos respecto a los máximos clínicos porque una mano relajada no llega a ellos.
export const LIMITES = {
  // abducción (abrir los dedos a los lados): ±15° recortaba 35 % de los dedos y juntaba la mano
  // como un mitón; una mano abierta llega a ~±25° (N12).
  nudillo: [-20, 90], abduccion: [-25, 25], medio: [0, 105], punta: [-5, 80],
  pulgarNudillo: [-10, 60], pulgarPunta: [-15, 80], pulgarCono: 55,
};
const PULGAR_NEUTRO = unitario([0.26, 0.88, 0.42]); // mediana de p1 → p2 en animaciones.json
const CENTRO_PALMA = [-0.05, 0.55, 0.15];

/** Los vectores del marco local pasados al mundo. */
function enMundo([x, y, z], v) {
  return sumar(sumar(escalar(x, v[0]), escalar(y, v[1])), escalar(z, v[2]));
}

/** Gira la base (f, n) del dedo `angulo` hacia la palma. */
function doblar(f, n, angulo) {
  const c = Math.cos(angulo);
  const s = Math.sin(angulo);
  return [sumar(escalar(f, c), escalar(n, s)), sumar(escalar(f, -s), escalar(n, c))];
}

/** Ángulo de flexión de `d` en la base (f, n): cuánto se inclina hacia n. */
const flexion = (d, f, n) => Math.atan2(punto(d, n), punto(d, f));

/**
 * Un dedo largo: del nudillo a la punta con los ángulos dados (radianes). `f` es la
 * dirección del metacarpiano y `n` la de la palma; devuelve los 3 puntos siguientes
 * y la normal de la palma en la falange distal (la uña va del otro lado).
 */
function construirDedo(base, f, n, angulos, largos) {
  const lado = cruz(f, n);
  const [nudillo, abduccion, ...resto] = angulos;
  let [d, normal] = doblar(f, n, nudillo);
  d = unitario(sumar(escalar(d, Math.cos(abduccion)), escalar(lado, Math.sin(abduccion))));
  normal = perpendicular(normal, d, n);
  const puntos = [sumar(base, escalar(d, largos[0]))];
  for (const [i, angulo] of resto.entries()) {
    [d, normal] = doblar(d, normal, angulo);
    puntos.push(sumar(puntos.at(-1), escalar(d, largos[i + 1])));
  }
  return { puntos, normal };
}

/** La dirección `d` dentro de un cono de `maximo` radianes alrededor de `eje`. */
function enCono(d, eje, maximo) {
  const angulo = Math.acos(acotar(punto(d, eje), -1, 1));
  if (angulo <= maximo) return d;
  const lado = perpendicular(d, eje, [1, 0, 0]);
  return sumar(escalar(eje, Math.cos(maximo)), escalar(lado, Math.sin(maximo)));
}

/** El pulgar: su metacarpiano sigue a los datos dentro de un cono; luego dos bisagras. */
function construirPulgar(base, metacarpiano, haciaPalma, angulos, largos) {
  const n = perpendicular(haciaPalma, metacarpiano, [0, 0, 1]);
  const dedo = construirDedo(sumar(base, escalar(metacarpiano, largos[0])), metacarpiano, n, [angulos[0], 0, angulos[1]],
    largos.slice(1));
  return { puntos: [sumar(base, escalar(metacarpiano, largos[0])), ...dedo.puntos], normal: dedo.normal };
}

/**
 * Recorta las flexiones a sus rangos sin perder cuánto se enrosca el dedo: MediaPipe
 * suele poner casi todo el doblez de un puño en la articulación del medio (≈ 145°) y
 * casi nada en el nudillo; lo que sobra de una articulación pasa a las que tienen margen,
 * primero al nudillo y luego a la punta.
 */
export function repartirFlexion(angulos, rangos) {
  const recortados = angulos.map((a, i) => acotar(a, rangos[i][0], rangos[i][1]));
  let sobra = angulos.reduce((s, a) => s + a, 0) - recortados.reduce((s, a) => s + a, 0);
  for (const i of [0, 2, 1]) {
    if (sobra <= 0) break;
    const paso = Math.min(sobra, rangos[i][1] - recortados[i]);
    recortados[i] += paso;
    sobra -= paso;
  }
  return recortados;
}

/** Ángulos de un dedo largo en los datos `P` (puntos b..b+3): [nudillo, abducción, medio, punta]. */
function angulosDeDedo(P, b, f, n, recorte = null) {
  const lado = cruz(f, n);
  const segmento = (i) => unitario(restar(P[b + i + 1], P[b + i]));
  const proximal = segmento(0);
  const nudillo = flexion(proximal, f, n);
  const abduccion = Math.asin(acotar(punto(proximal, lado), -1, 1));
  const normal = perpendicular(doblar(f, n, nudillo)[1], proximal, n);
  const intermedia = flexion(segmento(1), proximal, normal);
  const [g, m] = doblar(proximal, normal, intermedia);
  const punta = flexion(segmento(2), g, m);
  const L = LIMITES;
  const rango = (nombre) => L[nombre].map(grados);
  const [n1, n2, n3] = repartirFlexion([nudillo, intermedia, punta], [rango("nudillo"), rango("medio"), rango("punta")]);
  if (recorte) {
    // lo que quedó fuera de los rangos (sin contar lo que repartirFlexion pasó a otra articulación)
    const fuera = (a, [bajo, alto]) => Math.max(0, bajo - a, a - alto);
    recorte.total += Math.max(0, Math.abs(nudillo + intermedia + punta - n1 - n2 - n3)) + fuera(abduccion, rango("abduccion"))
      + Math.max(0, -nudillo - grados(20)) + Math.max(0, -intermedia) + Math.max(0, -punta - grados(5));
  }
  // Los tendones acoplan la punta con la articulación del medio (≈ 2/3 de su flexión);
  // MediaPipe casi nunca dobla la punta y los dedos enroscados se ven como garras.
  const acoplada = Math.min(Math.max(n3, (2 / 3) * n2), rango("punta")[1]);
  return [n1, acotar(abduccion, ...rango("abduccion")), n2, acoplada];
}

// Cuánto puede un dedo largo inclinarse hacia su vecino más que el vecino hacia él (N12). Los
// nudillos vecinos están a ~17 mm y los dedos dibujados miden 11-14 mm de radio: ya se tocan
// rectos, y si convergen más de ~10° uno atraviesa al otro. Con ±25° de abducción cada uno
// (para que la mano abierta no parezca mitón) hace falta este tope relativo.
export const CONVERGENCIA_MAXIMA = grados(10);

/**
 * Acota la abducción relativa de cada par de dedos vecinos (índice–medio, medio–anular,
 * anular–meñique): si el del lado del pulgar se inclina hacia el meñique y el otro hacia el
 * pulgar más de CONVERGENCIA_MAXIMA, se reparte el exceso entre los dos. Modifica `angulos`.
 */
export function sinDedosCruzados(angulos, maximo = CONVERGENCIA_MAXIMA) {
  const pares = [[5, 9], [9, 13], [13, 17]];
  for (let pasada = 0; pasada < 3; pasada++) {
    for (const [radial, cubital] of pares) {
      // abducción positiva = hacia el pulgar (lado = f × n apunta del meñique al índice)
      const exceso = angulos[cubital][1] - angulos[radial][1] - maximo;
      if (exceso > 0) {
        angulos[radial][1] += exceso / 2;
        angulos[cubital][1] -= exceso / 2;
      }
    }
  }
  return angulos;
}

/** Mano derecha reconstruida en el marco `ejes`, con la muñeca en `origen` y la palma de `palma` metros. */
function construirMano(origen, ejes, palma, angulos, metacarpianoPulgar) {
  const lugar = (v) => sumar(origen, escalar(enMundo(ejes, v), palma));
  const z = ejes[2];
  const puntos = new Array(21);
  const palmares = new Array(5);
  puntos[0] = origen;
  puntos[1] = lugar(BASE_PULGAR);
  const haciaPalma = restar(lugar(CENTRO_PALMA), puntos[1]);
  const pulgar = construirPulgar(puntos[1], metacarpianoPulgar, haciaPalma, angulos[1], FALANGES[1].map((l) => l * palma));
  pulgar.puntos.forEach((p, i) => { puntos[2 + i] = p; });
  palmares[0] = pulgar.normal;
  DEDOS.slice(1).forEach((b, k) => {
    puntos[b] = lugar(NUDILLOS[b]);
    const f = unitario(restar(puntos[b], origen));
    const dedo = construirDedo(puntos[b], f, perpendicular(z, f, ejes[1]), angulos[b], FALANGES[b].map((l) => l * palma));
    dedo.puntos.forEach((p, i) => { puntos[b + 1 + i] = p; });
    palmares[k + 1] = dedo.normal;
  });
  return { puntos, palmares };
}

/**
 * Mano anatómica a partir de 21 puntos de una mano (derecha si `derecha`). Conserva la
 * posición de la muñeca, la orientación de la palma y la postura de cada dedo, con la
 * palma de `palma` metros. Devuelve {puntos, palmares}: los 21 puntos y, por dedo
 * (pulgar a meñique), la normal de la palma en la falange distal.
 */
export function anatomizar(datos, { derecha, palma }) {
  return manoConAngulos(datos, { derecha, palma }, angulosDeMano(datos, derecha));
}

/**
 * La postura de los dedos que anatomizar saca de 21 puntos (derecha si `derecha`), ya dentro de los
 * rangos de LIMITES: {angulos, pulgar}, con `angulos` por dedo en radianes ({1: [nudillo, punta] del
 * pulgar, 5/9/13/17: [nudillo, abducción, medio, punta]}) y `pulgar`, la dirección del metacarpiano del
 * pulgar en el marco de la mano (marcoMano, de la mano reflejada si es izquierda). `exceso` (radianes):
 * cuánto quedaron los datos fuera de los rangos (lo que se recortó), para saber si la forma es rara (N18).
 */
export function angulosDeMano(datos, derecha) {
  if (!derecha) return angulosDeMano(datos.map(espejo), true);
  const ejes = marcoMano(datos);
  const [, , z] = ejes;
  const P = datos.map((p) => restar(p, datos[0]));
  const angulos = {};
  const recorte = { total: 0 };
  for (const b of DEDOS.slice(1)) {
    const f = unitario(enMundo(ejes, NUDILLOS[b]));
    angulos[b] = angulosDeDedo(P, b, f, perpendicular(z, f, ejes[1]), recorte);
  }
  const antes = DEDOS.slice(1).reduce((s, b) => s + Math.abs(angulos[b][1]), 0);
  sinDedosCruzados(angulos);
  recorte.total += Math.abs(DEDOS.slice(1).reduce((s, b) => s + Math.abs(angulos[b][1]), 0) - antes);
  const neutro = enMundo(ejes, PULGAR_NEUTRO);
  const crudo = unitario(restar(P[2], P[1]));
  const metacarpiano = enCono(crudo, neutro, grados(LIMITES.pulgarCono));
  recorte.total += Math.acos(acotar(punto(crudo, metacarpiano), -1, 1));
  const n = perpendicular(restar(enMundo(ejes, CENTRO_PALMA), enMundo(ejes, BASE_PULGAR)), metacarpiano, z);
  const proximal = unitario(restar(P[3], P[2]));
  const nudilloPulgar = flexion(proximal, metacarpiano, n);
  const m = perpendicular(doblar(metacarpiano, n, nudilloPulgar)[1], proximal, n);
  const puntaPulgar = flexion(unitario(restar(P[4], P[3])), proximal, m);
  angulos[1] = [
    acotar(nudilloPulgar, grados(LIMITES.pulgarNudillo[0]), grados(LIMITES.pulgarNudillo[1])),
    acotar(puntaPulgar, grados(LIMITES.pulgarPunta[0]), grados(LIMITES.pulgarPunta[1])),
  ];
  recorte.total += Math.abs(nudilloPulgar - angulos[1][0]) + Math.abs(puntaPulgar - angulos[1][1]);
  return { angulos, pulgar: [punto(metacarpiano, ejes[0]), punto(metacarpiano, ejes[1]), punto(metacarpiano, ejes[2])], exceso: recorte.total };
}

/**
 * La mano anatómica con la muñeca y el marco de los 21 puntos `datos` y la postura de dedos `dedos`
 * ({angulos, pulgar} de angulosDeMano). Con dedos = angulosDeMano(datos) es anatomizar(datos).
 */
export function manoConAngulos(datos, { derecha, palma }, dedos) {
  if (!derecha) {
    const reflejada = manoConAngulos(datos.map(espejo), { derecha: true, palma }, dedos);
    return { puntos: reflejada.puntos.map(espejo), palmares: reflejada.palmares.map(espejo) };
  }
  const ejes = marcoMano(datos);
  return construirMano(datos[0], ejes, palma, dedos.angulos, unitario(enMundo(ejes, dedos.pulgar)));
}

/** Mano derecha relajada (dedos un poco doblados) en su propio marco: muñeca en el origen. */
export function manoRelajada(palma) {
  const ejes = [[1, 0, 0], [0, 1, 0], [0, 0, 1]];
  const angulos = { 1: [grados(15), grados(20)] };
  DEDOS.slice(1).forEach((b, k) => { angulos[b] = [grados(18 + 6 * k), 0, grados(28 + 6 * k), grados(15)]; });
  return construirMano([0, 0, 0], ejes, palma, angulos, PULGAR_NEUTRO).puntos;
}

// ---------- Codo ----------

/**
 * Los codos posibles de un brazo de largos `brazo` y `antebrazo` con el hombro y la muñeca dados: un
 * círculo alrededor del eje hombro–muñeca. Devuelve la función alfa → codo; alfa = 0 es el lado de `polo`.
 * Con la muñeca fuera del alcance, el círculo es el del brazo casi estirado (el antebrazo no se estira:
 * quien llama debe acercar la muñeca).
 */
export function circuloDelCodo({ hombro, muneca, brazo, antebrazo, polo }) {
  const hacia = restar(muneca, hombro);
  const d = acotar(norma(hacia), Math.abs(brazo - antebrazo) + 1e-3, brazo + antebrazo - 1e-3);
  const u = unitario(hacia);
  const coseno = (brazo ** 2 + d ** 2 - antebrazo ** 2) / (2 * brazo * d);
  const centro = sumar(hombro, escalar(u, brazo * coseno));
  const radio = brazo * Math.sqrt(Math.max(0, 1 - coseno ** 2));
  const v1 = perpendicular(polo, u, [0, -1, 0]);
  const v2 = cruz(u, v1);
  return (alfa) => sumar(centro, escalar(sumar(escalar(v1, Math.cos(alfa)), escalar(v2, Math.sin(alfa))), radio));
}

/** El codo en el ángulo `alfa` del círculo (circuloDelCodo). */
export const codoEnAlfa = (brazo, alfa) => circuloDelCodo(brazo)(alfa);

/**
 * El codo del círculo (circuloDelCodo, largos fijos) más cercano al punto `p`, y su ángulo: {codo, alfa}.
 * N18: el plan guarda el codo como punto y no como ángulo, porque el lado de `polo` desde donde se mide el
 * ángulo gira de golpe cuando el brazo apunta cerca de él (y mezclar ángulos de dos cuadros lo hacía brincar).
 */
/**
 * N18: el codo a fracción t entre los codos `a` y `b` (puntos), girando sobre el círculo de los largos fijos
 * de este hombro y esta muñeca: mezclar los puntos en línea recta pasaba cerca del eje hombro–muñeca, donde
 * el codo da media vuelta de golpe.
 */
export function codoEntre({ hombro, muneca, brazo, antebrazo, polo }, a, b, t) {
  const hacia = restar(muneca, hombro);
  const d = acotar(norma(hacia), Math.abs(brazo - antebrazo) + 1e-3, brazo + antebrazo - 1e-3);
  const u = unitario(hacia);
  const coseno = (brazo ** 2 + d ** 2 - antebrazo ** 2) / (2 * brazo * d);
  const centro = sumar(hombro, escalar(u, brazo * coseno));
  const radio = brazo * Math.sqrt(Math.max(0, 1 - coseno ** 2));
  const v1 = perpendicular(polo, u, [0, -1, 0]);
  const dir = (p) => {
    const q = restar(p, centro);
    const fuera = restar(q, escalar(u, punto(q, u)));
    return norma(fuera) > 1e-9 ? unitario(fuera) : v1;
  };
  const [ea, eb] = [dir(a), dir(b)];
  let angulo = Math.atan2(punto(cruz(ea, eb), u), punto(ea, eb));
  // casi opuestos: por el lado del polo (el codo pasa por abajo y afuera, no por arriba)
  if (Math.abs(angulo) > (170 * Math.PI) / 180) {
    const mitad = (s) => girarEn(ea, u, (s * Math.abs(angulo)) / 2);
    angulo = punto(mitad(1), v1) >= punto(mitad(-1), v1) ? Math.abs(angulo) : -Math.abs(angulo);
  }
  return sumar(centro, escalar(girarEn(ea, u, angulo * t), radio));
}

/** v girado `angulo` alrededor de `eje` (unitario). */
function girarEn(v, eje, angulo) {
  const [c, s] = [Math.cos(angulo), Math.sin(angulo)];
  return sumar(sumar(escalar(v, c), escalar(cruz(eje, v), s)), escalar(eje, punto(eje, v) * (1 - c)));
}

export function codoCercano({ hombro, muneca, brazo, antebrazo, polo }, p) {
  const hacia = restar(muneca, hombro);
  const d = acotar(norma(hacia), Math.abs(brazo - antebrazo) + 1e-3, brazo + antebrazo - 1e-3);
  const u = unitario(hacia);
  const coseno = (brazo ** 2 + d ** 2 - antebrazo ** 2) / (2 * brazo * d);
  const centro = sumar(hombro, escalar(u, brazo * coseno));
  const radio = brazo * Math.sqrt(Math.max(0, 1 - coseno ** 2));
  const v1 = perpendicular(polo, u, [0, -1, 0]);
  const v2 = cruz(u, v1);
  const q = restar(p, centro);
  const fuera = restar(q, escalar(u, punto(q, u)));
  const dir = norma(fuera) > 1e-9 ? unitario(fuera) : v1;
  return { codo: sumar(centro, escalar(dir, radio)), alfa: Math.atan2(punto(dir, v2), punto(dir, v1)) };
}

const MUESTRAS_CODO = 48;
// Cuánto puede girar el codo alrededor del eje hombro–muñeca de un cuadro dibujado al
// siguiente (~360°/s a 60 fps). El costo de abajo tiene varios valles y, buscando en todo el
// círculo en cada cuadro, el codo brincaba de uno a otro (11 cm en 1/60 s al final de HACER).
// Con el codo anterior conocido se busca solo cerca de él: si el mejor está lejos, llega
// deslizándose en unos cuadros en vez de saltar (N12).
export const MAX_PASO_CODO = grados(6);
const MUESTRAS_PASO_CODO = 25;
const MEJORA_PARA_DESLIZAR = 1; // cuánto más barato debe ser un valle lejano para ir hacia él
const DOBLEZ_LIBRE = grados(45); // la muñeca se dobla esto sin que se note forzada
const CODO_AFUERA = 0.12; // m: más cerca del centro del pecho, el codo se ve encogido
// Cuánto pesa (por radián²) la mano fuera de sus topes de giro y doblez (N18): 20° de más pesan como
// unos 25° de muñeca doblada de más.
const PESO_EXCESO_MANO = 1.5;

/**
 * Codo de un brazo de largos `brazo` y `antebrazo` que deja la muñeca en `muneca`. Con
 * hombro y muñeca fijos el codo puede estar en cualquier punto de un círculo; se elige
 * el que deja el antebrazo más alineado con la mano (`ejeMano`, de la muñeca hacia los
 * dedos), sin subir el codo sobre el hombro, meterlo en el torso ni juntarlo al centro
 * del pecho, cerca del polo natural (abajo y afuera; su x dice qué lado es afuera) y
 * del codo del cuadro anterior (`alfaAnterior`). `excesoDeMano(codo)` (opcional, N18): cuánto (radianes)
 * quedaría la mano fuera de los topes humanos de giro y doblez con ese codo; el codo se mueve (el hombro
 * gira el brazo) antes que torcer la mano. `paso` (opcional): cuánto se busca y se desliza desde el codo
 * anterior (por omisión MAX_PASO_CODO, lo de un cuadro dibujado; limites.js lo usa por cuadro del clip).
 * `choque(codo)` (opcional, N18, colision.js): cuánto cuesta que el brazo con ese codo atraviese el torso, el
 * pantalón o el otro brazo; con él, la caja `torso` ya no hace falta. `soloCerca` (N18): con el codo anterior,
 * buscar solo a `paso` de él (sin ir hacia un valle lejano).
 * Devuelve {codo, alfa}.
 */
export function codoNatural({ hombro, muneca, ejeMano, brazo, antebrazo, polo, alfaAnterior = null, torso, excesoDeMano = null, paso = MAX_PASO_CODO, choque = null, soloCerca = false }) {
  const enCirculo = circuloDelCodo({ hombro, muneca, brazo, antebrazo, polo });
  const puntaje = (alfa) => {
    const codo = enCirculo(alfa);
    const doblez = Math.acos(acotar(punto(unitario(restar(muneca, codo)), ejeMano), -1, 1));
    let costo = Math.max(0, doblez - DOBLEZ_LIBRE) ** 2 + 0.3 * alfa ** 2;
    if (alfaAnterior !== null) costo += 0.6 * Math.atan2(Math.sin(alfa - alfaAnterior), Math.cos(alfa - alfaAnterior)) ** 2;
    costo += 4000 * Math.max(0, codo[1] - hombro[1]) ** 2;
    costo += 60 * Math.max(0, CODO_AFUERA - codo[0] * Math.sign(polo[0])) ** 2;
    if (torso && Math.abs(codo[0]) < torso.ancho && codo[2] < torso.frente && codo[1] > torso.abajo) {
      costo += 4 + 200 * (torso.frente - codo[2]) ** 2;
    }
    if (excesoDeMano) costo += PESO_EXCESO_MANO * excesoDeMano(codo) ** 2;
    if (choque) costo += choque(codo);
    return costo;
  };
  const buscar = (candidatos) => candidatos.reduce((m, alfa) => {
    const costo = puntaje(alfa);
    return costo < m.costo ? { alfa, costo } : m;
  }, { alfa: candidatos[0], costo: Infinity });
  if (soloCerca && alfaAnterior !== null) {
    const local = buscar(Array.from({ length: MUESTRAS_PASO_CODO }, (_, i) => alfaAnterior + paso * (2 * i / (MUESTRAS_PASO_CODO - 1) - 1)));
    const alfa = Math.atan2(Math.sin(local.alfa), Math.cos(local.alfa));
    return { codo: enCirculo(alfa), alfa };
  }
  const global = buscar(Array.from({ length: MUESTRAS_CODO }, (_, i) => -Math.PI + (2 * Math.PI * i) / MUESTRAS_CODO));
  let mejor = global.alfa;
  if (alfaAnterior !== null) {
    const local = buscar(Array.from({ length: MUESTRAS_PASO_CODO },
      (_, i) => alfaAnterior + paso * (2 * i / (MUESTRAS_PASO_CODO - 1) - 1)));
    mejor = local.alfa;
    // Si cerca solo hay un valle malo (p. ej. con el codo dentro del torso, cuyo costo es un
    // escalón sin pendiente) y lejos uno mucho mejor, el codo se desliza hacia él a MAX_PASO_CODO
    // por cuadro en vez de quedarse atorado (revisión de N12: hasta 300 cuadros atorado en CERRAR).
    if (global.costo < local.costo - MEJORA_PARA_DESLIZAR) {
      const hacia = Math.atan2(Math.sin(global.alfa - alfaAnterior), Math.cos(global.alfa - alfaAnterior));
      mejor = alfaAnterior + Math.sign(hacia) * Math.min(Math.abs(hacia), paso);
    }
  }
  mejor = Math.atan2(Math.sin(mejor), Math.cos(mejor)); // de vuelta a (−π, π]
  return { codo: enCirculo(mejor), alfa: mejor };
}

// ---------- Muñeca ----------

// Ángulo máximo entre el antebrazo y el eje de la mano (muñeca → nudillo del medio). Una
// muñeca real llega a ~80° de flexión y ~70° de extensión; con MediaPipe la orientación
// de la mano a veces sale volteada y el avatar doblaba la muñeca 120° o más.
export const MUNECA_MAXIMA = grados(70);

/** v girado `angulo` alrededor de `eje` (unitario), fórmula de Rodrigues. */
function girar(v, eje, angulo) {
  const [c, s] = [Math.cos(angulo), Math.sin(angulo)];
  return sumar(sumar(escalar(v, c), escalar(cruz(eje, v), s)), escalar(eje, punto(eje, v) * (1 - c)));
}

/**
 * La mano anatómica ({puntos, palmares}) girada en la muñeca lo justo para que no se doble
 * más de `maximo` respecto al antebrazo (de `codo` a `muneca`). La forma no cambia.
 */
export function limitarMuneca(mano, codo, muneca, maximo = MUNECA_MAXIMA) {
  const antebrazo = unitario(restar(muneca, codo));
  const eje = unitario(restar(mano.puntos[9], mano.puntos[0]));
  const doblez = Math.acos(acotar(punto(antebrazo, eje), -1, 1));
  if (doblez <= maximo) return mano;
  // Girar alrededor de eje × antebrazo acerca el eje al antebrazo; si son opuestos, cualquier perpendicular.
  const giro = perpendicular(cruz(eje, antebrazo), eje, [0, 0, 1]);
  const exceso = doblez - maximo;
  const enMuneca = (p) => sumar(mano.puntos[0], girar(restar(p, mano.puntos[0]), giro, exceso));
  return { ...mano, puntos: mano.puntos.map(enMuneca), palmares: mano.palmares.map((n) => girar(n, giro, exceso)) };
}

// ---------- Contacto entre manos ----------

// Distancia mínima entre el esqueleto de una mano y el de la otra: un dedo del avatar mide
// hasta 0.13 palmas de radio y la palma 0.13 de medio grosor (palma de 0.105), así que un
// dedo toca la otra palma a ~0.028; con poco más quedan juntas sin atravesarse.
export const DISTANCIA_ENTRE_MANOS = 0.03;
const HUESOS = [0, 5, 9, 13, 17].flatMap((base) => {
  const dedo = base === 0 ? [0, 1, 2, 3, 4] : [0, base, base + 1, base + 2, base + 3];
  return dedo.slice(1).map((b, i) => [dedo[i], b]);
});

const BORDE_PALMA = [0, 1, 5, 9, 13, 17];

/**
 * Los puntos de la mano, el medio de cada hueso y el interior de la palma: con solo las
 * articulaciones, un dedo de la otra mano cruzaba entre dos o se hundía en la palma.
 */
export function muestrasDeMano(puntos) {
  const centro = escalar(BORDE_PALMA.map((i) => puntos[i]).reduce(sumar, [0, 0, 0]), 1 / BORDE_PALMA.length);
  const palma = BORDE_PALMA.flatMap((i) => [centro, mezclar(centro, puntos[i], 0.5)]);
  return [...puntos, ...HUESOS.map(([a, b]) => medio(puntos[a], puntos[b])), ...palma];
}

function distanciaMinima(a, b) {
  let minimo = Infinity;
  for (const p of a) for (const q of b) minimo = Math.min(minimo, norma(restar(p, q)));
  return minimo;
}

const centroDe = (puntos) => escalar(puntos.reduce(sumar, [0, 0, 0]), 1 / puntos.length);

/**
 * Desplazamientos [da, db] que separan dos manos (21 puntos cada una) hasta que queden a
 * `minimo`: MediaPipe casi no mide profundidad y, cuando las manos se tocan en la seña
 * (AYUDAR, juntar palmas), el avatar las dibujaba una dentro de la otra. Cada mano se mueve
 * la mitad, sobre la recta entre sus centros (en profundidad si coinciden), así se siguen
 * tocando pero sin atravesarse. Manos ya separadas no se mueven.
 */
export function separarManos(a, b, minimo = DISTANCIA_ENTRE_MANOS) {
  const [ma, mb] = [muestrasDeMano(a), muestrasDeMano(b)];
  const entreCentros = restar(centroDe(a), centroDe(b));
  const direccion = norma(entreCentros) > 1e-6 ? unitario(entreCentros) : [0, 0, 1];
  let empuje = 0;
  for (let paso = 0; paso < 12; paso++) {
    const mover = escalar(direccion, empuje / 2);
    const falta = minimo - distanciaMinima(ma.map((p) => sumar(p, mover)), mb.map((q) => restar(q, mover)));
    if (falta <= 1e-4) break;
    empuje += falta;
  }
  return [escalar(direccion, empuje / 2), escalar(direccion, -empuje / 2)];
}

// El empuje fuera del antebrazo ajeno mueve la muñeca sin mover el codo: más de unos
// centímetros estira el antebrazo, y si cambia de golpe la muñeca brinca. Se acota y no puede
// cambiar más de EMPUJE_CAPSULA_PASO por cuadro (revisión de N12: empujes de hasta 14 cm).
export const EMPUJE_CAPSULA_MAXIMO = 0.05;
export const EMPUJE_CAPSULA_PASO = 0.01;

/** El empuje `nuevo` acotado a EMPUJE_CAPSULA_MAXIMO y a EMPUJE_CAPSULA_PASO de distancia del `anterior`. */
export function suavizarEmpuje(nuevo, anterior) {
  let e = norma(nuevo) > EMPUJE_CAPSULA_MAXIMO ? escalar(unitario(nuevo), EMPUJE_CAPSULA_MAXIMO) : nuevo;
  if (anterior) {
    const cambio = restar(e, anterior);
    if (norma(cambio) > EMPUJE_CAPSULA_PASO) e = sumar(anterior, escalar(unitario(cambio), EMPUJE_CAPSULA_PASO));
  }
  return e;
}

/** El punto del segmento a–b más cercano a p. */
function cercanoEnSegmento(p, a, b) {
  const ab = restar(b, a);
  const t = acotar(punto(restar(p, a), ab) / Math.max(punto(ab, ab), 1e-12), 0, 1);
  return sumar(a, escalar(ab, t));
}

/**
 * Desplazamiento que saca una mano (21 puntos) de una cápsula (el antebrazo de la OTRA mano,
 * del codo `a` a la muñeca `b`, con `radio`): separarManos solo comparaba mano con mano, y una
 * mano se metía en el antebrazo ajeno hasta 5 cm en el 4 % de los cuadros (N12). Empuja desde
 * el eje del antebrazo hacia la mano; una mano que ya está afuera no se mueve.
 */
export function fueraDeCapsula(puntos, a, b, radio, margen = DISTANCIA_ENTRE_MANOS / 2) {
  const muestras = muestrasDeMano(puntos);
  const centro = centroDe(puntos);
  const desde = restar(centro, cercanoEnSegmento(centro, a, b));
  const eje = unitario(restar(b, a));
  const direccion = norma(desde) > 1e-6 ? unitario(desde) : perpendicular([0, 0, 1], eje, [1, 0, 0]);
  const minimo = radio + margen;
  let empuje = 0;
  for (let paso = 0; paso < 12; paso++) {
    const mover = escalar(direccion, empuje);
    const falta = minimo - Math.min(...muestras.map((q) => {
      const p = sumar(q, mover);
      return norma(restar(p, cercanoEnSegmento(p, a, b)));
    }));
    if (falta <= 1e-4) break;
    empuje += falta;
  }
  return escalar(direccion, empuje);
}

/**
 * Desplazamiento que saca una mano (21 puntos) de un elipsoide ({centro, ejes, radios}, ejes
 * unitarios): con la profundidad de MediaPipe, en COMER o ESCUCHAR la mano del avatar se
 * hundía en la cara. La mano se aparta del centro hacia donde ya está, lo justo para quedar
 * a `margen` de la superficie: sigue tocando la boca o la oreja, por fuera.
 */
export function fueraDeElipsoide(puntos, { centro, ejes, radios }, margen = DISTANCIA_ENTRE_MANOS / 2) {
  const muestras = muestrasDeMano(puntos);
  const r = radios.map((v) => v + margen);
  // Qué tan adentro: < 1 si el punto está dentro del elipsoide agrandado.
  const alcance = (q) => Math.hypot(...ejes.map((e, i) => punto(restar(q, centro), e) / r[i]));
  const desde = restar(centroDe(puntos), centro);
  const direccion = norma(desde) > 1e-6 ? unitario(desde) : ejes[2];
  let empuje = 0;
  for (let paso = 0; paso < 12; paso++) {
    const mover = escalar(direccion, empuje);
    const adentro = 1 - Math.min(...muestras.map((q) => alcance(sumar(q, mover))));
    if (adentro <= 1e-3) break;
    empuje += adentro * Math.min(...r);
  }
  return escalar(direccion, empuje);
}
