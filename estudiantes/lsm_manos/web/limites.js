// N18 · Límites del avatar: lo que una mano humana puede hacer respecto a su antebrazo, venga de donde
// venga el clip. Sin three.js (se prueba con node).
//
// La orientación de la mano respecto al antebrazo se separa en tres partes, cada una con su tope humano:
//   1. giro del antebrazo (pronación–supinación) alrededor del antebrazo: 0 = neutro (con el codo
//      doblado, el pulgar hacia el hombro, como al dar la mano), + = supinación (palma arriba);
//   2. doblez hacia la palma (+) o hacia el dorso (−), sobre el eje meñique → índice de la mano;
//   3. doblez de lado, sobre la normal de la palma: hacia el meñique (+) o hacia el pulgar (−).
// Es mano = antebrazo · Ry(giro) · Rx(palma) · Rz(lado), con el lado en (−90°, 90°]. Los topes se aplican
// siempre con la misma regla (sin cambiar de regla en un ángulo, que crea brincos): el giro se acota y el
// doblez se lleva a una elipse por cuadrante (palma/dorso × pulgar/meñique).
//
// Qué se calcula una vez por clip (prepararClip de avatar.js, como la tabla para señalar) y se guarda:
//   - planearMano: el giro de cada mano en todo el clip con programación dinámica (como el clip se conoce
//     antes de reproducirlo), con el volteo de palma de MediaPipe como opción, escogiendo con el error
//     que queda DESPUÉS de los topes; luego el doblez dentro de sus topes. Gira la mano del clip.
//   - planearDedos: los ángulos de los dedos con sus rangos, una velocidad máxima en °/s y, donde los datos
//     no son confiables (cambios imposibles, formas raras, mano vista de canto), acercados a lo que
//     muestran los cuadros confiables vecinos o, si no hay, a una mano relajada.
//   - referenciasDelClip: el antebrazo con que se mide cada cuadro (el codo que pondrá la página).
// Al dibujar solo se interpola (mezclarPlan, en mezclarPoses: el giro y el doblez como números, así
// una transición nunca toma el camino largo) y limitarMano revisa los topes con el antebrazo del plan
// llevado hacia el dibujado (marcoDeReferencia); el codo, además, se acomoda antes que torcer la mano
// (excesoDeMano, en codoNatural). Las letras del deletreo y los cuadros en que la tabla para señalar toca
// o apunta conservan el cono de antes (peso 0).
import {
  MAX_PASO_CODO, MUNECA_MAXIMA, angulosDeMano, codoNatural, cruz, escalar, espejo, limitarMuneca, manoRelajada, marcoMano, mezclar, norma, punto,
  restar, sumar, unitario, cuaternionDeMarco, marcoDeCuaternion, slerp,
} from "./cinematica.js";

const grados = (g) => (g * Math.PI) / 180;
const acotar = (v, bajo, alto) => Math.min(Math.max(v, bajo), alto);
const envolver = (a) => Math.atan2(Math.sin(a), Math.cos(a));
const suave = (t) => { const u = acotar(t, 0, 1); return u * u * (3 - 2 * u); };

/**
 * Con `activo: false` el avatar dibuja como antes de N18 (para comparar y para las pruebas). Ronda 4: con `formaEstable:
 * false`, los dedos como en la ronda 3 (sin FORMA_ESTABLE: solo cambia lecturas cortas que van y regresan). Ronda 5: con
 * `formaInicial: false`, sin la forma que se queda como empieza (FORMA_INICIAL); con `orientacionCoherente: false`, la mano sigue
 * cada lectura de la palma (COHERENCIA). En la ronda 4 `orientacionCoherente` estaba apagada (no bajaba el volteo de METRO y metía
 * brincos en CONSTRUIR y TAMAULIPAS); desde la ronda 5 la regla del cuerpo ya no la usa, solo la mano que se dibuja alrededor de las
 * rachas largas de saltos (rachasDeSaltos; avatar.js, orientarSinRuido), y está prendida (ver NOTAS_ESTUDIO, N18, Partes 6 y 7).
 */
export const OPCIONES_MANO = { activo: true, formaEstable: true, formaInicial: true, orientacionCoherente: true };

// Topes humanos (radianes). Pronación–supinación ~85° + 90° (unos 175° en total); la muñeca se dobla
// ~75° hacia la palma, ~65° hacia el dorso, ~20° hacia el pulgar y ~30° hacia el meñique.
export const TOPES_MANO = {
  pronacion: grados(85), supinacion: grados(90), palma: grados(75), dorso: grados(65), pulgar: grados(20), menique: grados(30),
};
// Con el codo casi recto el plano del codo (de donde sale el giro neutro) casi no existe, y el hombro
// también puede girar la mano: el tope de giro se abre poco a poco entre estas dos flexiones del codo.
export const FLEX_SIN_TOPE = grados(8);
export const FLEX_CON_TOPE = grados(20);
// Velocidades máximas (rad/s), en el tiempo del clip: no dependen de los cuadros por segundo de la pantalla.
export const VELOCIDAD_GIRO = grados(720);
export const VELOCIDAD_DEDOS = grados(720);

// ---------- Marco del antebrazo y descomposición (brazo derecho; el izquierdo se refleja) ----------

/**
 * Marco del antebrazo de un brazo derecho [x, y, z]: y del codo a la muñeca, x la dirección neutra del
 * pulgar (del codo hacia el hombro, sin la parte a lo largo del antebrazo) y z = x × y. Con el brazo casi
 * recto se suma un poco de «adelante» para que no brinque (colgando, el pulgar neutro va adelante).
 */
export function marcoAntebrazo(hombro, codo, muneca) {
  const y = unitario(restar(muneca, codo));
  const quitarY = (v) => restar(v, escalar(y, punto(v, y)));
  const x = unitario(sumar(quitarY(restar(hombro, codo)), escalar(quitarY([0, 0, 1]), 0.005)));
  return [x, y, cruz(x, y)];
}

// Cuándo el antebrazo dibujado y el del plan se parecen (ángulo entre los dos): hasta 30° se mide con
// el dibujado y desde 60° con el del plan, pasando poco a poco. En las transiciones de hoy el codo de
// las poses mezcladas encoge el antebrazo de los datos (hasta 5 cm en PIJAMA) y el dibujado apunta a
// cualquier lado: seguirlo hacía girar la mano 10,000 °/s.
const PARECIDO = [Math.cos(grados(60)), Math.cos(grados(30))];

/**
 * El marco del plan F llevado hacia el antebrazo dibujado (de `codo` a `muneca`) por el giro más corto,
 * todo si los dos se parecen y nada si no (así el giro neutro viaja con el antebrazo sin torcerse).
 */
function marcoConReferencia(codo, muneca, F) {
  const y = unitario(restar(muneca, codo));
  const c = acotar(punto(F[1], y), -1, 1);
  const w = suave((c - PARECIDO[0]) / (PARECIDO[1] - PARECIDO[0]));
  if (w <= 0) return F;
  const eje = cruz(F[1], y);
  if (norma(eje) < 1e-9) return F;
  const angulo = w * Math.acos(c);
  const e = unitario(eje);
  const [co, si] = [Math.cos(angulo), Math.sin(angulo)];
  const girar = (v) => sumar(sumar(escalar(v, co), escalar(cruz(e, v), si)), escalar(e, punto(e, v) * (1 - co)));
  return F.map(girar);
}

/** Flexión del codo (0 = recto), en radianes. */
export const flexionDelCodo = (hombro, codo, muneca) =>
  Math.acos(acotar(punto(unitario(restar(codo, hombro)), unitario(restar(muneca, codo))), -1, 1));

/** La mano H (columnas [x, y, z]) escrita en el marco F: M[i][j] = F_i · H_j. */
const enMarco = (F, H) => F.map((f) => H.map((h) => punto(f, h)));

/** M = Ry(giro) · Rx(palma) · Rz(lado), por filas. */
function matriz(giro, palma, lado) {
  const [ca, sa, cb, sb, cc, sc] = [Math.cos(giro), Math.sin(giro), Math.cos(palma), Math.sin(palma), Math.cos(lado), Math.sin(lado)];
  return [
    [ca * cc + sa * sb * sc, -ca * sc + sa * sb * cc, sa * cb],
    [cb * sc, cb * cc, -sb],
    [-sa * cc + ca * sb * sc, sa * sc + ca * sb * cc, ca * cb],
  ];
}

/** {giro, palma, lado} exactos de M, con el lado en (−π/2, π/2]. */
function descomponer(M) {
  let palma = Math.asin(acotar(-M[1][2], -1, 1));
  let giro = Math.atan2(M[0][2], M[2][2]);
  let lado = Math.atan2(M[1][0], M[1][1]);
  if (Math.abs(lado) > Math.PI / 2) [giro, palma, lado] = [envolver(giro + Math.PI), envolver(Math.PI - palma), envolver(lado + Math.PI)];
  return { giro, palma, lado };
}

/** El doblez (palma, lado) que deja la dirección de los dedos de M con el giro dado: lo demás de M es giro sobre la mano. */
function dobladoCon(M, giro) {
  const [ca, sa] = [Math.cos(giro), Math.sin(giro)];
  const y = [M[0][1], M[1][1], M[2][1]]; // los dedos (columna y), en el marco del antebrazo
  const yp = [ca * y[0] - sa * y[2], y[1], sa * y[0] + ca * y[2]]; // Ry(−giro) · y
  return { palma: Math.atan2(yp[2], yp[1]), lado: Math.asin(acotar(-yp[0], -1, 1)) };
}

/**
 * Los topes del giro con el codo doblado `flex`: con el codo casi recto se abren poco a poco hasta no
 * acotar (un poco más de media vuelta a cada lado, porque el giro se mide cerca de la guía).
 */
export function topesDeGiro(flex, topes = TOPES_MANO) {
  const abierto = 1 - suave((flex - FLEX_SIN_TOPE) / (FLEX_CON_TOPE - FLEX_SIN_TOPE));
  const todo = grados(200);
  return [-topes.pronacion - Math.max(0, todo - topes.pronacion) * abierto, topes.supinacion + Math.max(0, todo - topes.supinacion) * abierto];
}

/** El doblez llevado a la elipse de su cuadrante (palma/dorso × pulgar/meñique); igual si ya cabe. */
export function acotarDoblez(palma, lado, topes = TOPES_MANO) {
  const p = palma >= 0 ? topes.palma : topes.dorso;
  const l = lado >= 0 ? topes.menique : topes.pulgar;
  const e = (palma / p) ** 2 + (lado / l) ** 2;
  return e <= 1 ? [palma, lado] : [palma / Math.sqrt(e), lado / Math.sqrt(e)];
}

/**
 * El error (radianes) que queda con el giro dado después de los topes, con la mano M de los datos y con
 * ella volteada (girada 180° sobre su propio eje: el volteo de palma por dorso de MediaPipe). Las dos
 * tienen los dedos hacia el mismo lado, así que el doblez es el mismo y solo cambia el giro sobre la mano.
 */
function erroresCon(M, giro) {
  const { palma, lado } = dobladoCon(M, giro);
  const [p, l] = acotarDoblez(palma, lado);
  const N = matriz(giro, p, l);
  const columna = (j) => M[0][j] * N[0][j] + M[1][j] * N[1][j] + M[2][j] * N[2][j];
  const [c0, c1, c2] = [columna(0), columna(1), columna(2)];
  const angulo = (traza) => Math.acos(acotar((traza - 1) / 2, -1, 1));
  return [angulo(c0 + c1 + c2), angulo(-c0 + c1 - c2)];
}

/** Columnas del marco F · M. */
const marcoDe = (F, M) => [0, 1, 2].map((j) => sumar(sumar(escalar(F[0], M[0][j]), escalar(F[1], M[1][j])), escalar(F[2], M[2][j])));

/** Gira la mano anatómica ({puntos, palmares}) sobre la muñeca, del marco H al marco H2 (columnas). */
function girarDeA(mano, H, H2) {
  const w = mano.puntos[0];
  const rotar = (v) => {
    const local = H.map((h) => punto(h, v));
    return sumar(sumar(escalar(H2[0], local[0]), escalar(H2[1], local[1])), escalar(H2[2], local[2]));
  };
  return { ...mano, puntos: mano.puntos.map((p) => sumar(w, rotar(restar(p, w)))), palmares: mano.palmares?.map(rotar) ?? [] };
}

const reflejarMano = (mano) => ({ ...mano, puntos: mano.puntos.map(espejo), palmares: mano.palmares?.map(espejo) ?? [] });
const reflejarRef = ({ hombro, codo, muneca }) => ({ hombro: espejo(hombro), codo: espejo(codo), muneca: espejo(muneca) });

/**
 * {giro, palma, lado} (radianes) de la mano `puntos` (21) respecto al antebrazo `ref` ({hombro, codo,
 * muneca}); `derecha`: brazo derecho (el izquierdo se refleja, así los ángulos significan lo mismo).
 */
export function angulosEnAntebrazo(puntos, ref, derecha) {
  if (!derecha) return angulosEnAntebrazo(puntos.map(espejo), reflejarRef(ref), true);
  return descomponer(enMarco(marcoAntebrazo(ref.hombro, ref.codo, ref.muneca), marcoMano(puntos)));
}

/** La representación de `b` (±2π) para ir desde `a`: la más corta que menos sale de [bajo, alto]. */
export function caminoHacia(a, b, [bajo, alto]) {
  let mejor = b;
  let costo = Infinity;
  for (const c of [b - 2 * Math.PI, b, b + 2 * Math.PI]) {
    const exceso = Math.max(0, Math.max(a, c) - alto, bajo - Math.min(a, c));
    const k = Math.abs(c - a) + 2 * exceso;
    if (k < costo) [mejor, costo] = [c, k];
  }
  return mejor;
}

// ---------- Límite al dibujar ----------

/**
 * La mano anatómica ({puntos, palmares}) girada sobre la muñeca lo justo para que su giro, su doblez
 * hacia la palma o el dorso y su doblez de lado queden dentro de los topes humanos, respecto al antebrazo
 * dibujado (`hombro`, `codo`, `muneca`). Sin memoria del cuadro anterior: `guia` ({giro, palma, lado},
 * del plan del clip, mezclado en las transiciones) dice de qué lado está la mano cuando una medida da
 * casi media vuelta (sin ella, cerca de 180° no se sabe hacia dónde regresarla).
 * `marcoRef` (opcional, marcoDeReferencia de la pose): de él sale el giro neutro, y del antebrazo
 * dibujado, hacia dónde va el antebrazo. En el clip el codo del plan y el dibujado son casi el mismo; en
 * una transición el codo dibujado puede dar un brinco (el brazo se estira o se encoge), y medir el giro
 * con él hacía que la mano diera media vuelta en un cuadro.
 * `peso` (0–1) es cuánto valen los topes del doblez: con 0, en vez de ellos, el cono parejo de
 * limitarMuneca de antes (las letras del deletreo, que conservan su forma, y los cuadros en que la tabla
 * para señalar toca o apunta, que ya dejó la mano donde debe); entre 0 y 1 se pasa de uno a otro
 * abriendo poco a poco la elipse y cerrando el cono. `pesoGiro` (0–1), lo mismo para el tope del giro
 * (0 solo en las letras). Si la mano ya cabe, devuelve la misma mano.
 */
export function limitarMano(mano, { hombro, codo, muneca, derecha, guia = null, peso = 1, pesoGiro = 1, topes = TOPES_MANO, marcoRef = null }) {
  if (!mano) return mano;
  if (peso <= 0 && pesoGiro <= 0) return limitarMuneca(mano, codo, muneca);
  const efectivos = topesConPeso(peso, pesoGiro, topes);
  let nueva;
  if (derecha) nueva = limitarDerecha(mano, hombro, codo, muneca, guia, efectivos, marcoRef);
  else {
    const reflejada = limitarDerecha(reflejarMano(mano), espejo(hombro), espejo(codo), espejo(muneca), guia, efectivos, marcoRef);
    nueva = reflejada && reflejarMano(reflejada);
  }
  const limitada = nueva ?? mano;
  return peso >= 1 ? limitada : limitarMuneca(limitada, codo, muneca, MUNECA_MAXIMA + (Math.PI - MUNECA_MAXIMA) * peso);
}

/** Los topes con `peso` (doblez) y `pesoGiro` < 1: abiertos hasta no acotar nada con peso 0. */
export function topesConPeso(peso = 1, pesoGiro = 1, topes = TOPES_MANO) {
  if (peso >= 1 && pesoGiro >= 1) return topes;
  const abrir = (tope) => tope + (2 * Math.PI - tope) * (1 - peso);
  return {
    pronacion: topes.pronacion + 2 * Math.PI * (1 - pesoGiro), supinacion: topes.supinacion + 2 * Math.PI * (1 - pesoGiro),
    palma: abrir(topes.palma), dorso: abrir(topes.dorso), pulgar: abrir(topes.pulgar), menique: abrir(topes.menique),
  };
}

/** limitarMano en un brazo derecho; null si no hay que girar nada. */
function limitarDerecha(mano, hombro, codo, muneca, guia, topes, marcoRef) {
  const F = marcoRef ? marcoConReferencia(codo, muneca, marcoRef) : marcoAntebrazo(hombro, codo, muneca);
  const H = marcoMano(mano.puntos);
  const M = enMarco(F, H);
  const exacto = descomponer(M);
  let { giro, palma } = exacto;
  const { lado } = exacto;
  if (guia) {
    // del lado de la guía: la medida y el plan casi nunca difieren media vuelta (solo ahí brincaría)
    giro = guia.giro + envolver(giro - guia.giro);
    palma = guia.palma + envolver(palma - guia.palma);
  }
  const [bajo, alto] = topesDeGiro(flexionDelCodo(hombro, codo, muneca), topes);
  const [pDentro, lDentro] = acotarDoblez(palma, lado, topes);
  if (giro >= bajo && giro <= alto && pDentro === palma && lDentro === lado) return null; // ya cabe
  // Con la mano doblada ~90° hacia la palma o el dorso, el giro y el doblez de lado giran casi sobre el
  // mismo eje y su reparto es ruido: ahí se toma el giro de la guía (o, sin guía, el que no dobla de
  // lado), pasando poco a poco. Solo pasa fuera de los topes del doblez (|palma| > 75°).
  const w = suave((Math.abs(Math.cos(palma)) - 0.1) / 0.15);
  const sinLado = guia ? guia.giro : giro - Math.sin(palma) * lado;
  const giroUsado = w * giro + (1 - w) * sinLado;
  const giroC = acotar(giroUsado, bajo, alto);
  const cambiaGiro = Math.abs(giroC - giro) > 1e-9;
  let [p, l] = [palma, lado];
  if (cambiaGiro) {
    const nuevo = dobladoCon(M, giroC); // el doblez que deja los dedos donde estaban, con el giro nuevo
    [p, l] = [palma + envolver(nuevo.palma - palma), nuevo.lado];
  }
  const [pc, lc] = acotarDoblez(p, l, topes);
  if (!cambiaGiro && pc === p && lc === l) return null;
  return girarDeA(mano, H, marcoDe(F, matriz(giroC, pc, lc)));
}

/**
 * Para codoNatural: una función codo → cuánto (radianes) quedaría la mano (21 puntos) fuera de los topes
 * de giro y de doblez con ese codo. Con la `guia`, del lado del plan. Así el codo (el hombro, que gira
 * el brazo) se acomoda antes que torcer la mano, como hace una persona.
 */
export function excesoDeMano(puntos, hombro, muneca, derecha, guia = null, topes = TOPES_MANO) {
  const R = derecha ? (v) => v : espejo;
  const [h, w] = [R(hombro), R(muneca)];
  const H = marcoMano(derecha ? puntos : puntos.map(espejo));
  return (codo) => {
    const c = R(codo);
    const M = enMarco(marcoAntebrazo(h, c, w), H);
    let { giro, palma, lado } = descomponer(M);
    if (guia) [giro, palma] = [guia.giro + envolver(giro - guia.giro), guia.palma + envolver(palma - guia.palma)];
    const [bajo, alto] = topesDeGiro(flexionDelCodo(h, c, w), topes);
    const [pc, lc] = acotarDoblez(palma, lado, topes);
    return Math.max(0, giro - alto, bajo - giro) + Math.hypot(palma - pc, lado - lc);
  };
}

// ---------- Plan del giro por clip ----------

/**
 * Planea el giro (programación dinámica sobre una rejilla de giros, en todo el clip). `costo(f, s)`:
 * cuánto cuesta el giro s (grados) en el cuadro f; `permitido(f, s)`: si s cabe en los topes del cuadro;
 * `paso`: lo más que cambia de un cuadro al siguiente (grados). La rejilla da la vuelta completa (con el
 * codo recto el giro no se acota), y el cambio entre cuadros se mide por el camino corto.
 * Devuelve el giro planeado de cada cuadro (grados, en (−180, 180]).
 */
export function planearGiros(n, costo, permitido, { rejilla = 5, paso = 48, suavidad = 0.5 } = {}) {
  if (!n) return [];
  const estados = [];
  for (let s = -180 + rejilla; s <= 180 + 1e-9; s += rejilla) estados.push(s);
  const E = estados.length;
  const alcance = Math.max(1, Math.floor(paso / rejilla + 1e-9));
  const caro = 1e12;
  const local = (f) => Float64Array.from(estados, (s) => (permitido(f, s) ? costo(f, s) : caro));
  let acumulado = local(0);
  const atras = [];
  for (let f = 1; f < n; f++) {
    const aqui = local(f);
    const previo = acumulado;
    const elegido = new Int16Array(E);
    acumulado = new Float64Array(E);
    for (let j = 0; j < E; j++) {
      let mejor = Infinity;
      for (let d = -alcance; d <= alcance; d++) {
        const i = (j + d + E) % E;
        const c = previo[i] + suavidad * (d * rejilla) ** 2;
        if (c < mejor) { mejor = c; elegido[j] = i; }
      }
      acumulado[j] = mejor + aqui[j];
    }
    atras.push(elegido);
  }
  let j = 0;
  for (let k = 1; k < E; k++) if (acumulado[k] < acumulado[j]) j = k;
  const salida = new Array(n);
  for (let f = n - 1; f >= 0; f--) {
    salida[f] = estados[j];
    if (f > 0) j = atras[f - 1][j];
  }
  return salida;
}

/** Media ponderada en el tiempo (núcleo gaussiano de `sigma` cuadros) de los valores con peso, más `extra` con peso `w0`. */
function rellenar(valores, pesos, sigma, extra = null, w0 = 0) {
  const n = valores.length;
  const r = Math.ceil(3 * sigma);
  return valores.map((v, f) => {
    let [suma, total] = [extra === null ? 0 : extra * w0, extra === null ? 0 : w0];
    for (let g = Math.max(0, f - r); g <= Math.min(n - 1, f + r); g++) {
      if (g === f) continue;
      const k = Math.exp(-0.5 * ((g - f) / sigma) ** 2) * pesos[g];
      suma += k * valores[g];
      total += k;
    }
    return total > 1e-9 ? suma / total : v;
  });
}

// (ronda 4) Una lectura de la orientación que va y regresa más rápido de lo que gira una mano no es confiable: MediaPipe la lee
// mal (en METRO, mientras la mano derecha pasa frente a la izquierda, la palma de los datos salta 50–120° por cuadro, hacia un
// lado y de regreso, y el plan, que la seguía, la volteaba de ida y vuelta). Se mide en los datos tal como salen de MediaPipe
// (con el promedio móvil de 3 cuadros de avatar.js esos saltos se ven como un giro rápido pero creíble), sin contar el volteo de
// palma por dorso de MediaPipe (que el plan ya resuelve): en cada cuadro, lo que la mano gira de ida y de vuelta con sus dos
// vecinos (el camino menos lo que queda girada). Un giro rápido que sigue de largo no cuenta (puede ser de la seña); uno que va y
// regresa en `ventana` segundos (de cada lado; a 15 cuadros/s, un cuadro), por encima de `desde` grados, baja la confianza de la
// orientación, hasta 0 en `hasta`. Esos cuadros toman el giro y el doblez de los confiables cercanos (planearBrazo).
//
// (Ronda 5) En METRO los saltos no van y regresan: de 1.47 a 1.93 s la palma de los datos salta 51–123° en cada cuadro hacia un
// lado distinto, y con vecinos que también saltan el «va y regresa» no lo ve (bajaba solo 3 de esos 7 cuadros). Ahora también las
// rachas de saltos: cuadros seguidos a los que se llega y de los que se sale girando más de `salto` (°/s; a 15 cuadros/s, 50° por
// cuadro; sin el volteo de palma por dorso), durante `racha` segundos o más, tienen confianza 0. Una racha así no es un giro de la
// seña (una mano no cambia de dirección de giro a más de 750 °/s cada cuadro durante 0.3 s); un salto que sigue de largo, o dos o
// tres cuadros así, pueden serlo (AYUDAR al subir el puño), y quitarlos cambiaba lo aprobado. Con 50° por cuadro hay rachas de dos
// cuadros o más en 55 brazos de la vista previa y 89 de la publicada; de 0.3 s o más (5 cuadros), en 4 y 5 (METRO, 7 cuadros; en
// la publicada, la mano izquierda de PAPÁ, 14). Con 60° por cuadro, en METRO solo bajarían 3 de sus 7 cuadros y ya no habría racha.
//
// Desde la ronda 5 la regla del cuerpo ya no usa esta confianza: resuelve con la mano planeada sin ella, y la mano que se dibuja
// se planea otra vez al final solo alrededor de las rachas (avatar.js, orientarSinRuido). En la ronda 4 la confianza entraba antes
// de la regla, y con otra mano la regla elegía otra solución (CONSTRUIR de la publicada: la muñeca derecha brincaba 32 cm en un
// cuadro); prendida así en la ronda 5, METRO apartaba el brazo izquierdo 32 cm de su clip y AYUDAR, aprobada, cambiaba 20 cm.
// (Revisión de la ronda 5) `giroRampa` y `rampaMaxima`: la rampa de cada lado de una racha crece hasta que la mano, al pasar de la
// nueva a la de antes, gire a lo más la mitad de `salto` (375 °/s), sin pasar de 0.5 s (ver avatar.js, orientarSinRuido).
export const COHERENCIA = { desde: grados(60), hasta: grados(120), ventana: 1 / 15, salto: grados(750), racha: 0.3, rampa: 2 / 15, giroRampa: grados(375), rampaMaxima: 0.5 };

/**
 * La confianza (0–1) de la orientación de una mano en cada cuadro por lo que va y regresa con sus vecinos (ver COHERENCIA).
 * `manos[f]`: los 21 puntos de los datos tal como salieron de MediaPipe, o null donde no se vio (ahí 1: la confianza de esos
 * cuadros ya es 0 por no verse).
 */
export function coherenciaDeOrientacion(manos, fps) {
  if (OPCIONES_MANO.orientacionCoherente === false) return manos.map(() => 1);
  const H = manos.map((m) => (m ? marcoMano(m) : null));
  const volteada = (A) => [escalar(A[0], -1), A[1], escalar(A[2], -1)];
  const entre = (A, B) => Math.acos(acotar((punto(A[0], B[0]) + punto(A[1], B[1]) + punto(A[2], B[2]) - 1) / 2, -1, 1));
  // (de dos lecturas seguidas, la del vecino como venga o volteada, la que más se le parece: así un volteo no cuenta)
  const alinear = (A, B) => (entre(A, volteada(B)) < entre(A, B) ? volteada(B) : B);
  // (los vecinos a `ventana` segundos: así «va y regresa» es la misma rapidez con datos a 15 o a 30 cuadros/s)
  const k = Math.max(1, Math.round(COHERENCIA.ventana * fps));
  const vaYRegresa = H.map((h, f) => {
    if (!h || !H[f - k] || !H[f + k]) return 1;
    const a = alinear(h, H[f - k]);
    const b = alinear(h, H[f + k]);
    const camino = entre(a, h) + entre(h, b) - entre(a, b);
    return 1 - suave((camino - COHERENCIA.desde) / (COHERENCIA.hasta - COHERENCIA.desde));
  });
  // (ronda 5) las rachas de saltos
  const enRacha = new Set(rachasDeSaltos(manos, fps).flatMap(({ desde, hasta }) => Array.from({ length: hasta - desde + 1 }, (_, i) => desde + i)));
  return vaYRegresa.map((c, f) => (enRacha.has(f) ? 0 : c));
}

/**
 * (Ronda 5) Las rachas de saltos de la orientación de una mano (ver COHERENCIA): [{desde, hasta}] (cuadros), las que duran
 * `COHERENCIA.racha` segundos o más. `manos[f]`: como en coherenciaDeOrientacion. Con la opción apagada, ninguna.
 */
export function rachasDeSaltos(manos, fps) {
  if (OPCIONES_MANO.orientacionCoherente === false) return [];
  const H = manos.map((m) => (m ? marcoMano(m) : null));
  const volteada = (A) => [escalar(A[0], -1), A[1], escalar(A[2], -1)];
  const entre = (A, B) => Math.acos(acotar((punto(A[0], B[0]) + punto(A[1], B[1]) + punto(A[2], B[2]) - 1) / 2, -1, 1));
  // (lo menos que gira al llegar y al salir de cada cuadro, en °/s, sin el volteo de palma por dorso)
  const paso = (A, B) => Math.min(entre(A, B), entre(A, volteada(B))) * fps;
  const salta = H.map((h, f) => Boolean(h && H[f - 1] && H[f + 1] && Math.min(paso(H[f - 1], h), paso(h, H[f + 1])) > COHERENCIA.salto));
  const minimo = Math.max(2, Math.ceil(COHERENCIA.racha * fps - 1e-9));
  const rachas = [];
  for (let f = 0; f < salta.length; f++) {
    if (!salta[f]) continue;
    let g = f;
    while (g + 1 < salta.length && salta[g + 1]) g++;
    if (g - f + 1 >= minimo) rachas.push({ desde: f, hasta: g });
    f = g;
  }
  return rachas;
}

// Cuánto cuesta escoger la palma volteada (grados², como un error de 40°) y el gusto por el giro
// neutro: con pocos datos, la mano no se queda en un tope.
const COSTO_VOLTEO = 40 ** 2;
const GUSTO_NEUTRO = 0.002;

/**
 * El codo que pondrá la página en cada cuadro del clip para el brazo `br` (el mismo codoNatural, con el
 * del cuadro anterior deslizándose lo que se desliza a 60 cuadros/s). `ejeDe(f)`: eje de la mano;
 * `munecaDe(f)`: dónde queda la muñeca.
 */
function codosDelClip(clip, br, lado, ejeDe, munecaDe, { fps, codo: params }, excesoDe = null, alfas = null) {
  // Una búsqueda por cuadro del clip, que se desliza lo de los cuadros dibujados a 60 por segundo.
  const paso = MAX_PASO_CODO * Math.max(1, Math.round(60 / fps));
  let alfa = null;
  return clip.map((pose, f) => {
    const [hombro, codoDatos, munecaDatos] = [br.hombro, br.codo, br.muneca].map((j) => pose.cuerpo[j]);
    // con los largos fijos con que se dibuja (parte de cruces de N18), si los hay
    const largos = params.largos?.[lado] ?? { brazo: norma(restar(codoDatos, hombro)), antebrazo: norma(restar(munecaDatos, codoDatos)) };
    const exceso = excesoDe ? excesoDe(f, hombro) : null;
    const elegido = codoNatural({
      hombro, muneca: munecaDe(f), ejeMano: ejeDe(f), ...largos, polo: params.polo[lado], alfaAnterior: alfa, torso: params.torso, excesoDeMano: exceso, paso,
    });
    alfa = elegido.alfa;
    if (alfas) alfas[f] = alfa;
    return elegido.codo;
  });
}

/**
 * Planea la orientación de las manos de un clip (cuadros ya suavizados, con las dos manos rellenas) y
 * gira cada mano del clip a la planeada. `brazos`: los del esqueleto; `vistos[m][f]`: si la mano m se vio
 * en el cuadro f (las copias de rellenarManos no son dato); `opciones`: {fps, codo: {polo, torso}, coherencia} (ronda 4:
 * `coherencia[m][f]`, coherenciaDeOrientacion de los datos tal como salieron de MediaPipe).
 * Guarda en cada cuadro `guias` (el plan, en radianes) y devuelve, por mano, el giro planeado (grados).
 *
 * Por cuadro: la confianza (solo para planear) es 0 en las copias, baja con el codo casi recto y cuando
 * los datos doblan la muñeca más de lo que se puede (la mano cortada en el borde del video sale de
 * cabeza). El giro sale de planearGiros con el costo = el error que queda después de los topes, con
 * la palma de los datos o volteada; el doblez es el que deja los dedos como en los datos con ese giro,
 * dentro de su elipse (en las copias, el de los cuadros vistos cercanos). La mano gira sobre la muñeca.
 */
export function planearMano(clip, brazos, vistos, opciones) {
  const n = clip.length;
  const fps = opciones.fps;
  const planes = [null, null];
  clip.forEach((pose) => { pose.guias = [null, null]; });
  for (const [lado, br] of Object.entries(brazos)) {
    const m = br.mano;
    if (!clip.some((c) => c.manos[m])) continue;
    const derecha = lado === "der";
    const datos = clip.map((c) => c.manos[m]); // las manos de los datos (no cambian entre pasadas)
    const nunca = !vistos[m].some(Boolean);
    let resultado = null;
    for (let pasada = 0; pasada < 2; pasada++) {
      // Primero el codo como lo pone la página con las manos de los datos; luego, con las manos ya
      // planeadas y acomodándose a sus topes (excesoDeMano), como lo pondrá al dibujarlas.
      const previo = resultado;
      const manosAhora = previo ? previo.manos : datos;
      const excesoDe = previo ? (f, hombro) => excesoDeMano(previo.manos[f], hombro, clip[f].cuerpo[br.muneca], derecha, previo.guias[f]) : null;
      const codos = codosDelClip(clip, br, lado, (f) => unitario(restar(manosAhora[f][9], manosAhora[f][0])), (f) => clip[f].cuerpo[br.muneca], opciones, excesoDe);
      resultado = planearBrazo(clip, br, derecha, datos, codos, vistos[m], nunca, fps, { coherencia: opciones.coherencia?.[m] ?? null });
    }
    resultado.manos.forEach((mano, f) => { clip[f].manos[m] = mano; clip[f].guias[m] = resultado.guias[f]; });
    planes[m] = resultado.giros;
  }
  return planes;
}

/**
 * Una pasada de planearMano para un brazo, con los codos dados. `extra` (replanearMano): {munecas, fijos}: las
 * muñecas de cada cuadro (si no, las de los datos) y los cuadros cuya mano no se toca (la tabla para señalar):
 * ahí el plan sigue el giro que ya tiene la mano, para llegar a él sin brincos.
 */
function planearBrazo(clip, br, derecha, datos, codos, visto, nunca, fps, { munecas = null, fijos = null, coherencia = null } = {}) {
  const n = clip.length;
  const G = 180 / Math.PI;
  const R = (v) => (derecha ? v : espejo(v));
  const munecaDe = (f) => munecas?.[f] ?? clip[f].cuerpo[br.muneca];
  const F = clip.map((pose, f) => marcoAntebrazo(R(pose.cuerpo[br.hombro]), R(codos[f]), R(munecaDe(f))));
  const flex = clip.map((pose, f) => flexionDelCodo(pose.cuerpo[br.hombro], codos[f], munecaDe(f)));
  const H = datos.map((mano) => marcoMano(derecha ? mano : mano.map(espejo)));
  const M = H.map((h, f) => enMarco(F[f], h));
  const fijo = (f) => Boolean(fijos?.[f]);
  const giroFijo = M.map((m, f) => (fijo(f) ? descomponer(m).giro * G : 0));
  const confianza = M.map((m, f) => {
    if (!nunca && !visto[f]) return 0;
    const doblez = Math.acos(acotar(m[1][1], -1, 1)); // entre el antebrazo y los dedos
    const codo = 0.25 + 0.75 * suave((flex[f] - grados(5)) / grados(10));
    return codo * (1 - 0.8 * suave((doblez - grados(110)) / grados(40))) * (coherencia?.[f] ?? 1);
  });

  const costoDe = (f, s) => {
    if (fijo(f)) return 1e3 * envolver((s - giroFijo[f]) / G) ** 2;
    if (confianza[f] <= 0) return GUSTO_NEUTRO * s * s;
    const [d, v] = erroresCon(M[f], s / G);
    return confianza[f] * Math.min((d * G) ** 2, (v * G) ** 2 + COSTO_VOLTEO) + GUSTO_NEUTRO * s * s;
  };
  const topes = flex.map((x) => topesDeGiro(x).map((v) => v * G));
  const dentro = (f, v) => v >= topes[f][0] - 1e-9 && v <= topes[f][1] + 1e-9;
  const permitido = (f, s) => fijo(f) || dentro(f, s) || dentro(f, s - 360) || dentro(f, s + 360);
  const giros = planearGiros(n, costoDe, permitido, { paso: (VELOCIDAD_GIRO * G) / fps });
  // El doblez con el giro planeado: el que deja los dedos como en los datos, sin brincos de ±360° en el
  // clip (un solo lado para todo el clip, el que menos se pasa de los topes) y, en los cuadros con poca
  // confianza, el de los vistos cercanos. Luego, dentro de su elipse.
  const crudo = M.map((m, f) => dobladoCon(m, giros[f] / G));
  const palmas = [];
  crudo.forEach(({ palma }, f) => { palmas.push(f ? palmas[f - 1] + envolver(palma - palmas[f - 1]) : palma); });
  const excesoCon = (k) => palmas.reduce((s, p) => s + Math.max(0, p + k - TOPES_MANO.palma, -TOPES_MANO.dorso - (p + k)), 0);
  const desplazar = [-2 * Math.PI, 0, 2 * Math.PI].reduce((a, k) => (excesoCon(k) < excesoCon(a) ? k : a), 0);
  const sigma = 0.15 * fps;
  const pal = palmas.map((p) => p + desplazar);
  const lad = crudo.map((c) => c.lado);
  const [palR, ladR] = [rellenar(pal, confianza, sigma), rellenar(lad, confianza, sigma)];
  const manos = [];
  const guias = [];
  for (let f = 0; f < n; f++) {
    if (fijo(f)) {
      // la mano como está; su guía, sus ángulos en este antebrazo (del lado del plan)
      const a = descomponer(M[f]);
      const giro = giros[f] / G + envolver(a.giro - giros[f] / G);
      manos.push(datos[f]);
      guias.push({ giro, palma: a.palma, lado: a.lado });
      continue;
    }
    const c = confianza[f];
    const [p, l] = acotarDoblez(c * pal[f] + (1 - c) * palR[f], c * lad[f] + (1 - c) * ladR[f]);
    const giro = giros[f] / G;
    const H2 = marcoDe(F[f], matriz(giro, p, l));
    const mano = datos[f];
    const girada = derecha ? girarDeA({ puntos: mano }, H[f], H2).puntos
      : girarDeA({ puntos: mano.map(espejo) }, H[f], H2).puntos.map(espejo);
    manos.push(girada);
    guias.push({ giro, palma: p, lado: l });
  }
  return { manos, guias, giros, confianza };
}

/**
 * La mano del clip planeada otra vez (planearBrazo, desde la ya planeada) con el antebrazo que de verdad se dibuja:
 * `codos[m][f]` y `munecas[m][f]` (con el codo apartado y la muñeca separada por colision.js), sin tocar los cuadros
 * `fijos[m][f]` (la tabla para señalar), a los que el plan llega sin brincos. Así la mano queda dentro de sus topes
 * respecto a ese antebrazo, con el giro a lo más VELOCIDAD_GIRO en el tiempo del clip (antes, si la separación
 * ladeaba el antebrazo, la mano giraba con él al dibujar, y como eso se prendía y se apagaba con umbrales, brincaba
 * hasta 60° en un cuadro). Donde el antebrazo no cambió, la mano casi no cambia. Deja en cada cuadro `antebrazos[m]`
 * = el dibujado (con él se mezcla y se limita) y `guias[m]`. (Planear desde las manos de los datos, sin la primera
 * pasada, giraba más la mano y dejaba más brincos: 7 glosas contra 4 en el rescate.)
 */
export function replanearMano(clip, brazos, vistos, { fps, codos, munecas, fijos, coherencia = null, datos: otros = null }) {
  for (const [lado, br] of Object.entries(brazos)) {
    const m = br.mano;
    if (!clip.every((c, f) => c.manos[m] && codos[m]?.[f] && munecas[m]?.[f])) continue;
    const derecha = lado === "der";
    // (ronda 5, `datos[m][f]`: las manos de las que parte, si no las que ya tiene el clip; en los cuadros de la tabla, las del clip)
    const datos = clip.map((c, f) => (otros?.[m]?.[f] && !fijos[m]?.[f] ? otros[m][f] : c.manos[m]));
    const nunca = !vistos[m].some(Boolean);
    const r = planearBrazo(clip, br, derecha, datos, codos[m], vistos[m], nunca, fps, { munecas: munecas[m], fijos: fijos[m], coherencia: coherencia?.[m] ?? null });
    // (en los cuadros de la tabla quedan la mano, la guía y el antebrazo de antes: ahí la mano puede ir doblada
    // cerca de 90°, donde el giro y el doblez de lado casi no se distinguen, y medirla con otro antebrazo cambiaba
    // cómo se mezcla entre dos cuadros)
    clip.forEach((pose, f) => {
      if (fijos[m]?.[f]) return;
      pose.manos[m] = r.manos[f];
      pose.guias[m] = r.guias[f];
      pose.antebrazos[m] = { ...pose.antebrazos[m], hombro: pose.cuerpo[br.hombro], codo: codos[m][f], muneca: munecas[m][f] };
    });
  }
}

/**
 * N18: la mano de una transición respecto al antebrazo que de verdad se dibuja (`hombro`, `codo`, `muneca`). `ext`
 * ({Fa, Fb, Aa, Ab}, de resolverTransicion de avatar.js): el marco del antebrazo dibujado en cada extremo y los
 * ángulos {giro, palma, lado} de la mano dibujada ahí (espacio derecho). En `s` (0–1, la rampa de la transición)
 * los ángulos se mezclan como números (por el camino corto dentro de los topes) y se ponen en el marco del
 * antebrazo dibujado: el de anatomía (giro neutro con el pulgar hacia el hombro) con el codo doblado, y con el
 * codo casi recto, el de los extremos mezclado y llevado al antebrazo por el giro más corto. Así la mano nunca
 * da la vuelta alrededor del antebrazo que se ve (antes se mezclaba con un antebrazo que podía apuntar a 118° del
 * dibujado, y la mano daba vueltas de 300–400°), y en los extremos sale la mano dibujada. Devuelve {mano, marco,
 * guia} (el marco y la guía, para limitarMano) o null.
 */
export function colocarEnTransicion(mano, { hombro, codo, muneca, derecha }, { Fa, Fb, Aa, Ab }, s) {
  if (!mano) return null;
  if (Math.max(Math.abs(Aa.palma), Math.abs(Ab.palma)) > PALMA_PARA_MEZCLAR) return null; // (como mezclarPlan)
  const R = derecha ? (v) => v : espejo;
  const [h, c, w] = [R(hombro), R(codo), R(muneca)];
  const y = unitario(restar(w, c));
  const Fs = s <= 0 ? Fa : s >= 1 ? Fb : marcoDeCuaternion(slerp(cuaternionDeMarco(Fa), cuaternionDeMarco(Fb), s));
  const Fmin = girarHacia(Fs, y);
  const Fanat = marcoAntebrazo(h, c, w);
  const peso = suave((flexionDelCodo(h, c, w) - FLEX_SIN_TOPE) / (FLEX_CON_TOPE - FLEX_SIN_TOPE));
  const torcer = peso * Math.atan2(punto(cruz(Fmin[0], Fanat[0]), y), punto(Fmin[0], Fanat[0]));
  const F = Fmin.map((v) => girarSobre(v, y, torcer));
  const giroB = caminoHacia(Aa.giro, Ab.giro, [-TOPES_MANO.pronacion, TOPES_MANO.supinacion]);
  const palmaB = caminoHacia(Aa.palma, Ab.palma, [-TOPES_MANO.dorso, TOPES_MANO.palma]);
  const guia = { giro: Aa.giro + (giroB - Aa.giro) * s, palma: Aa.palma + (palmaB - Aa.palma) * s, lado: Aa.lado + (Ab.lado - Aa.lado) * s };
  const enDerecha = derecha ? mano : reflejarMano(mano);
  const girada = girarDeA(enDerecha, marcoMano(enDerecha.puntos), marcoDe(F, matriz(guia.giro, guia.palma, guia.lado)));
  return { mano: derecha ? girada : reflejarMano(girada), marco: F, guia };
}

/** Los ángulos {giro, palma, lado} de la mano `puntos` en el marco del antebrazo dibujado, y ese marco (espacio derecho). */
export function extremoDeTransicion(puntos, { hombro, codo, muneca, derecha }) {
  const R = derecha ? (v) => v : espejo;
  const F = marcoAntebrazo(R(hombro), R(codo), R(muneca));
  return { F, A: angulosEnMarco(puntos, F, derecha) };
}

/** v girado `angulo` alrededor de `eje` (unitario). */
function girarSobre(v, eje, angulo) {
  const [co, si] = [Math.cos(angulo), Math.sin(angulo)];
  return sumar(sumar(escalar(v, co), escalar(cruz(eje, v), si)), escalar(eje, punto(eje, v) * (1 - co)));
}

/** El marco F girado por el giro más corto que lleva su y a `y`. */
function girarHacia(F, y) {
  const eje = cruz(F[1], y);
  const s = norma(eje);
  const c = acotar(punto(F[1], y), -1, 1);
  if (s < 1e-9) return c > 0 ? F : F.map((v) => girarSobre(v, F[0], Math.PI));
  const e = escalar(eje, 1 / s);
  const angulo = Math.atan2(s, c);
  return F.map((v) => girarSobre(v, e, angulo));
}

// ---------- Referencias del antebrazo para mezclar ----------

/**
 * Deja en cada cuadro del clip `antebrazos[m]` = {hombro, codo, muneca}: el antebrazo con que se miden
 * el giro y el doblez de la mano al mezclar (mezclarPlan). El codo es el que pondrá la página y la
 * muñeca, la de la mano más lo que la mueve la tabla para señalar.
 */
export function referenciasDelClip(clip, brazos, opciones) {
  clip.forEach((pose) => { pose.antebrazos = [null, null]; });
  for (const [lado, br] of Object.entries(brazos)) {
    const m = br.mano;
    if (!clip.every((c) => c.manos[m])) continue;
    const munecaDe = (f) => sumar(clip[f].cuerpo[br.muneca], clip[f].desplazamientos?.[m] ?? [0, 0, 0]);
    // Con los mismos topes que al dibujar (en las ventanas de la tabla, ninguno).
    const excesoDe = (f, hombro) => {
      const [peso, pesoGiro] = [clip[f].limites?.[m] ?? 1, clip[f].limitesGiro?.[m] ?? 1];
      return peso > 0 || pesoGiro > 0 ? excesoDeMano(clip[f].manos[m], hombro, munecaDe(f), lado === "der", clip[f].guias?.[m] ?? null, topesConPeso(peso, pesoGiro)) : null;
    };
    const alfas = [];
    const codos = codosDelClip(clip, br, lado, (f) => unitario(restar(clip[f].manos[m][9], clip[f].manos[m][0])), munecaDe, opciones, excesoDe, alfas);
    // (alfa: el codo en su círculo, para que la parte de cruces de N18, colision.js, parta de él)
    clip.forEach((pose, f) => { pose.antebrazos[m] = { hombro: pose.cuerpo[br.hombro], codo: codos[f], muneca: munecaDe(f), alfa: alfas[f] }; });
  }
}

// ---------- Dedos por clip ----------

// La postura de dedos como una lista de números (radianes): 4 por dedo largo y 2 del pulgar.
const LARGOS = [5, 9, 13, 17];
const aLista = (d) => [...LARGOS.flatMap((b) => d.angulos[b]), ...d.angulos[1]];
const deLista = (v, pulgar) => ({ angulos: { 1: v.slice(16, 18), ...Object.fromEntries(LARGOS.map((b, k) => [b, v.slice(4 * k, 4 * k + 4)])) }, pulgar });
const RELAJADA = angulosDeMano(manoRelajada(1), true);
const RELAJADA_LISTA = aLista(RELAJADA);

// Cuándo la forma de una mano no es confiable (radianes): lo que hubo que recortar de los datos para
// meterlos en los rangos de las articulaciones y cuánto se aparta un ángulo de la mediana de sus vecinos
// (un cambio que va y regresa). Y la mano vista de canto: el ancho de los nudillos ÷ el largo de la palma.
const RECORTE = [grados(40), grados(110)];
const PICO = [grados(25), grados(60)];
const CANTO = [0.12, 0.28];
const PESO_RELAJADA = 0.25; // cuánto pesa la mano relajada frente a un cuadro vecino confiable

/** Confianza (0–1) de la forma de una mano de los datos, sin ver a sus vecinas. */
function confianzaDeForma(datos, dedos) {
  const ancho = norma(restar(datos[5], datos[17])) / Math.max(norma(restar(datos[9], datos[0])), 1e-9);
  return (1 - suave((dedos.exceso - RECORTE[0]) / (RECORTE[1] - RECORTE[0]))) * suave((ancho - CANTO[0]) / (CANTO[1] - CANTO[0]));
}

/**
 * Acota a `paso` el cambio entre cuadros de cada serie, repartiéndolo entre los dos. `fijos(j)`: los cuadros de la
 * serie j que no se mueven.
 */
function acotarVelocidad(series, paso, fijosDe) {
  for (let vuelta = 0; vuelta < 30; vuelta++) {
    let cambio = false;
    for (const [j, s] of series.entries()) {
      const fijos = fijosDe(j);
      for (let f = 0; f + 1 < s.length; f++) {
        const d = s[f + 1] - s[f];
        const exceso = Math.abs(d) - paso;
        if (exceso <= 1e-12) continue;
        cambio = true;
        const [a, b] = [fijos[f] ? 0 : 1, fijos[f + 1] ? 0 : 1];
        if (!a && !b) continue;
        s[f] += (Math.sign(d) * exceso * a) / (a + b);
        s[f + 1] -= (Math.sign(d) * exceso * b) / (a + b);
      }
    }
    if (!cambio) break;
  }
}

// ---------- Forma estable (ronda 4) ----------
//
// La idea de la integrante: «en todas las señas, como se empieza la configuración de los dedos, se termina; si la lee bien al
// inicio, que se quede con esa mientras hace los movimientos (excepto algo femenino, porque ahí cambia)». MediaPipe lee mal los
// dedos a media seña (la mano de canto, encima de la otra, movida): LIMPIAR perdía la L 0.7 s y la recuperaba; TÍA abría el
// índice un instante. Con la confianza de arriba no bastaba: esos cuadros salen «bien vistos».
//
// (Revisión de la ronda 4) La primera versión dejaba la forma de los primeros 0.2 s y solo aceptaba otra si duraba 1 s cuando
// después volvía: borraba formas reales a media seña (37 glosas en la vista previa: el puño de TLAXCALA, la mano plana de
// CONSTRUIR, el índice de PRIMO), porque al principio la mano todavía se está formando (casi siempre relajada) y al final se
// relaja otra vez. Ahora solo se cambia una LECTURA QUE VA Y REGRESA, con todo esto:
//   - un hueco corto (FORMA_ESTABLE.corto o menos, por tiempo) entre dos tramos de la misma forma (`parecida`), cada uno de al
//     menos FORMA_ESTABLE.estable y entre los dos más largos que el hueco; esa forma no es la mano relajada (la de entrar y salir);
//   - la forma del hueco no aparece en ningún otro momento de la seña (una que se repite es de la seña: el índice de TÍA que se
//     dobla y se estira, la mano que se cierra al final de AYUDAR);
//   - y en el hueco hay cuadros poco confiables (`dudosos`): la confianza ya vio que ahí algo anda mal. Un hueco todo bien visto
//     es una forma de la seña (el puño de CLASE o de MECANICO).
// Todo lo demás queda exactamente como en la ronda 3: la forma que se forma al principio, un cambio que se queda hasta el final
// (algo femenino), una forma real entre la entrada y la salida, una que se repite o una que dura más de `corto`.
//
// En el hueco, cada cuadro que muestra otra forma toma la que va de un lado al otro (la del último cuadro antes y la del
// primero después, mezcladas en el tiempo: así no hay escalón ni la mano queda congelada); uno que se le parece queda tal cual.
export const FORMA_ESTABLE = {
  confiable: 0.5, // confianza de la forma desde la que un cuadro cuenta para decidir
  estable: 0.2, // s: lo menos que dura (por tiempo) la forma a cada lado de la lectura que va y regresa
  corto: 0.8, // s: lo más que dura (por tiempo) la lectura que va y regresa (LIMPIAR: 0.73 s)
  dudosos: 0.25, // lo menos de los cuadros vistos de esa lectura que son poco confiables
  parecida: 0.6, // (en umbrales) lo más que se apartan la forma de antes y la de después para ser «la misma»
  doblado: grados(60), // un dedo que se dobla o se estira más que esto (suma de sus tres ángulos) es otra forma
  pulgar: grados(60), // lo mismo para el pulgar (sus dos ángulos, o la dirección de su metacarpiano)
  abierto: grados(30), // y lo abierto entre dos dedos vecinos
  lejania: [0.8, 1], // un cuadro que se aparta de la forma que se queda hasta lejania[0] (en umbrales) queda tal cual; desde [1], toma esa
};

/** Lo que distingue una configuración (lista de aLista y dirección del metacarpiano del pulgar): ver formaDistinta. */
function rasgos(v, pulgar) {
  return {
    doblado: [0, 1, 2, 3].map((k) => v[4 * k] + v[4 * k + 2] + v[4 * k + 3]),
    abierto: [0, 1, 2].map((k) => v[4 * k + 1] - v[4 * k + 5]),
    pulgar: v[16] + v[17],
    metacarpiano: pulgar,
  };
}
const RASGOS_RELAJADA = rasgos(RELAJADA_LISTA, RELAJADA.pulgar);

/** Cuánto se parecen dos configuraciones (rasgos): lo que más difieren, entre su umbral (1 o más: son distintas). */
function lejaniaDeForma(a, b, umbral = FORMA_ESTABLE) {
  return Math.max(
    ...a.doblado.map((x, k) => Math.abs(x - b.doblado[k]) / umbral.doblado),
    ...a.abierto.map((x, k) => Math.abs(x - b.abierto[k]) / umbral.abierto),
    Math.abs(a.pulgar - b.pulgar) / umbral.pulgar,
    Math.acos(acotar(punto(a.metacarpiano, b.metacarpiano), -1, 1)) / umbral.pulgar,
  );
}

/** Si dos configuraciones (rasgos) son distintas. */
const formaDistinta = (a, b, umbral = FORMA_ESTABLE) => lejaniaDeForma(a, b, umbral) > 1;

/** La mediana de cada componente (números o vectores) de una lista de rasgos. */
function rasgosMedianos(lista) {
  const med = (xs) => { const o = [...xs].sort((a, b) => a - b); return o[Math.floor(o.length / 2)]; };
  return {
    doblado: [0, 1, 2, 3].map((k) => med(lista.map((r) => r.doblado[k]))),
    abierto: [0, 1, 2].map((k) => med(lista.map((r) => r.abierto[k]))),
    pulgar: med(lista.map((r) => r.pulgar)),
    metacarpiano: unitario([0, 1, 2].map((k) => med(lista.map((r) => r.metacarpiano[k])))),
  };
}

/**
 * Las lecturas que van y regresan de una mano (ver arriba). `rasgosDe[f]`: los rasgos del cuadro f, o null si no es confiable
 * (no decide); `dudoso[f]`: si el cuadro se vio y es poco confiable (null si no se vio). Devuelve una lista de {antes, despues}:
 * el último cuadro de la forma que se queda antes del hueco y el primero después; los cuadros de en medio (confiables o no) son
 * la lectura que va y regresa. Exportada para las pruebas.
 */
/**
 * Corridas: cuadros confiables seguidos (los poco confiables de en medio no cortan) con la misma forma, respecto a la mediana de la
 * corrida. Cada una: {cuadros, desde, hasta, forma}.
 */
function corridasDeForma(rasgosDe, opciones = FORMA_ESTABLE) {
  const corridas = [];
  let actual = null;
  rasgosDe.forEach((r, f) => {
    if (!r) return;
    if (actual && !formaDistinta(r, rasgosMedianos(actual.cuadros.map((g) => rasgosDe[g])), opciones)) actual.cuadros.push(f);
    else corridas.push((actual = { cuadros: [f] }));
  });
  for (const c of corridas) [c.desde, c.hasta, c.forma] = [c.cuadros[0], c.cuadros.at(-1), rasgosMedianos(c.cuadros.map((g) => rasgosDe[g]))];
  return corridas;
}

export function lecturasQueRegresan(rasgosDe, fps, opciones = FORMA_ESTABLE, dudoso = rasgosDe.map((r) => !r)) {
  // 1. Corridas: cuadros confiables seguidos con la misma forma (respecto a la mediana de la corrida).
  const corridas = corridasDeForma(rasgosDe, opciones);
  const dura = (desde, hasta) => (hasta - desde + 1) / fps; // por tiempo, contando los cuadros poco confiables de en medio
  const lecturas = [];
  // 2. Desde cada corrida que no es la mano relajada, las siguientes de su misma forma mientras el hueco entre ellas dure
  //    `corto` o menos; cada hueco con al menos `estable` de esa forma antes y después es una lectura que va y regresa.
  let cubierto = -1; // (hasta dónde llega el último hueco: un grupo que empieza dentro de él no cuenta)
  for (let k = 0; k < corridas.length; k++) {
    const forma = corridas[k].forma;
    if (corridas[k].desde < cubierto || !formaDistinta(forma, RASGOS_RELAJADA, opciones)) continue;
    const grupo = [k];
    for (let j = k + 1; j < corridas.length; j++) {
      if (dura(corridas[grupo.at(-1)].hasta + 1, corridas[j].desde - 1) > opciones.corto + 1e-9) break;
      if (lejaniaDeForma(corridas[j].forma, forma, opciones) <= opciones.parecida) grupo.push(j);
    }
    if (grupo.length < 2) continue;
    const [primero, ultimo] = [corridas[grupo[0]].desde, corridas[grupo.at(-1)].hasta];
    for (let q = 1; q < grupo.length; q++) {
      const [a, b] = [corridas[grupo[q - 1]], corridas[grupo[q]]];
      if (b.desde - a.hasta < 2 || grupo[q] === grupo[q - 1] + 1) continue; // (sin nada distinto en medio: ya es la misma forma)
      // (con al menos `estable` de esa forma de cada lado, y más de ella que del hueco: si no, la que se queda es la del hueco)
      const [previa, siguiente, hueco] = [dura(primero, a.hasta), dura(b.desde, ultimo), dura(a.hasta + 1, b.desde - 1)];
      if (previa < opciones.estable - 1e-9 || siguiente < opciones.estable - 1e-9 || previa + siguiente < hueco) continue;
      // (y la forma del hueco, la que más se aparta de la que se queda, no aparece en ningún otro momento de la seña, en dos
      // cuadros confiables o más)
      const enHueco = corridas.slice(grupo[q - 1] + 1, grupo[q]);
      const peor = enHueco.reduce((x, c) => (lejaniaDeForma(c.forma, forma, opciones) > lejaniaDeForma(x.forma, forma, opciones) ? c : x));
      const fuera = rasgosDe.filter((r, f) => r && (f <= a.hasta || f >= b.desde) && !formaDistinta(r, peor.forma, opciones)).length;
      if (fuera >= 2) continue;
      // (y en el hueco hay cuadros poco confiables, al menos `dudosos` de los que se vieron: los que no se vieron son copias del
      // último visto y no dicen nada)
      let [pocos, vistos] = [0, 0];
      for (let f = a.hasta + 1; f < b.desde; f++) if (dudoso[f] != null) { vistos++; if (dudoso[f]) pocos++; }
      if (!vistos || pocos < opciones.dudosos * vistos - 1e-9) continue;
      lecturas.push({ antes: a.hasta, despues: b.desde });
      cubierto = Math.max(cubierto, b.desde);
    }
  }
  return lecturas;
}

// ---------- Forma que se queda como empieza (ronda 5) ----------
//
// (Revisión de la ronda 4) La integrante: FEO «igual cambia la configuración de las manos a mitad de la seña»; TÍA «estira el
// dedo índice una vez, luego lo vuelve a meter, como que lo vuelve a intentar sacar y ya después cambia de seña». La forma estable
// de la ronda 4 solo cambiaba lecturas cortas que van y regresan con cuadros poco confiables; en FEO y TÍA los cuadros salen bien
// vistos. Ahora, la idea de la integrante tal cual: si la forma del inicio se lee bien, se queda toda la seña, y solo cambia por
// una forma nueva que se queda hasta el final (algo femenino) o que dura claramente. Sin excepciones por glosa:
//   - la forma del inicio (la base): la primera corrida (cuadros confiables seguidos con la misma configuración, como en
//     FORMA_ESTABLE) que se lee bien, con al menos `inicio` de cuadros confiables. Si empieza después de `arranque` o se parece a
//     la mano relajada (a menos de `margen` umbrales: puede ser la mano todavía formándose), no se cambia nada en esa mano;
//   - la salida: las corridas del final que son la mano relajada (la que se va), con las cortas de en medio; queda como estaba;
//   - entre las dos, cada tramo en que los cuadros confiables se apartan de la base (otra configuración: los umbrales de
//     FORMA_ESTABLE) o no hay cuadros confiables:
//       · si regresa a la base (otra vez `inicio` de cuadros dentro de ella), se quita: toma la base. Salvo que muestre una forma
//         clara (una corrida de una misma forma que dura `claro` o más, por tiempo, con al menos `inicio` de cuadros confiables)
//         o una que se aparta de la mano relajada `formandose` umbrales más que la base (la mano que termina de formarse);
//       · si no regresa, queda como estaba: es la forma que se queda hasta el final (algo femenino; TÍA, la derecha), la mano que
//         se va o la que ya no se ve. (Probado y quitado: dejar la base hasta el final cuando no se ve otra forma cambiaba los
//         dedos de CABEZA, aprobada.)
//   Los cuadros que toman la base van a la mediana de los cuadros que se le parecen, con una rampa de `rampa` segundos desde los
//   cuadros de los lados; uno que ya se parece (lejania[0] o menos) queda tal cual. La regla del cuerpo resuelve con los dedos de
//   la ronda 3 (dedosRegla), como en la ronda 4. No se usa en la mano que corrige la tabla para señalar ni en las letras.
export const FORMA_INICIAL = {
  inicio: 0.2, // s de cuadros confiables: lo menos para que una forma «se lea bien»
  arranque: 0.2, // s: la forma del inicio empieza a más tardar aquí (si no, el clip empieza con otra cosa: la mano que llega)
  margen: 1.5, // (en umbrales) lo menos que se aparta de la mano relajada (cerca de ella puede ser la mano todavía formándose)
  claro: 0.7, // s (por tiempo): una forma a media seña que dura esto o más se queda (FEO 0.6 s; lo femenino más corto, 0.8 s)
  formandose: 0.25, // (en umbrales) una forma a media seña que se aparta de la mano relajada esto más que la del inicio se queda
  parecida: 0.35, // (en umbrales) un tramo que toma la forma del inicio va de un cuadro a otro que se le parecen a esto o menos
  lejania: [0.25, 0.5], // como FORMA_ESTABLE.lejania, en los tramos que toman la forma del inicio
  rampa: 0.15, // s: en los extremos de un tramo, de los cuadros de los lados a la forma del inicio
  // (Revisión de la ronda 5) Un tramo que regresa también se queda como estaba:
  oculta: 0.2, // s: si en él la mano no se vio esto o más (cabe una forma que se lee bien: no se sabe si de verdad regresó)
  // y si dura más que todo lo que la mano está en la forma del inicio (la del inicio no es la de la seña: una lectura mala al empezar)
};

/**
 * Los tramos que toman la forma del inicio (ver arriba). `rasgosDe[f]`: los rasgos del cuadro f, o null si no es confiable. Devuelve
 * {cambios, base, salida, tramos}: `cambios`, una lista de {antes, despues} (como lecturasQueRegresan; `despues` null: hasta el
 * final, con la forma de `antes`); `base`, la corrida del inicio (o null); `salida`, el primer cuadro de la mano que se va (o el
 * largo del clip); `tramos`, cada tramo con lo que se decidió (para las herramientas). Exportada para las pruebas.
 */
export function formaComoEmpieza(rasgosDe, fps, opciones = FORMA_INICIAL, umbral = FORMA_ESTABLE, visto = null) {
  const n = rasgosDe.length;
  const corridas = corridasDeForma(rasgosDe, umbral);
  const relajada = (c) => !formaDistinta(c.forma, RASGOS_RELAJADA, umbral);
  const minimo = Math.max(1, Math.ceil(opciones.inicio * fps - 1e-9)); // cuadros confiables para «leerse bien»
  const seLee = (c) => c.cuadros.length >= minimo;
  // 1. La forma del inicio: la primera que se lee bien; desde el arranque y lejos de la mano relajada.
  const kb = corridas.findIndex(seLee);
  const base = corridas[kb];
  const sin = { cambios: [], base: null, salida: n, tramos: [] };
  const relajadaBase = base ? lejaniaDeForma(base.forma, RASGOS_RELAJADA, umbral) : 0;
  if (!base || base.desde / fps > opciones.arranque + 1e-9 || relajadaBase < opciones.margen) return sin;
  // 2. La salida: desde el final, mientras las corridas sean la mano relajada o cortas; empieza en la primera relajada de esas.
  let salida = n;
  for (let k = corridas.length - 1; k > kb && (relajada(corridas[k]) || !seLee(corridas[k])); k--) if (relajada(corridas[k])) salida = corridas[k].desde;
  // 3. Cada cuadro: dentro de la base (D), fuera (F) o sin lectura confiable (N). La base «vuelve» si se lee bien otra vez: al
  //    menos `minimo` cuadros dentro sin uno fuera en medio.
  const lejos = rasgosDe.map((r) => (r ? lejaniaDeForma(r, base.forma, umbral) : null));
  const estado = lejos.map((x) => (x === null ? "N" : x > 1 ? "F" : "D"));
  const vueltas = [];
  for (let f = base.desde; f < salida;) {
    if (estado[f] === "F") { f++; continue; }
    let [g, dentro, primero, ultimo] = [f, 0, -1, -1];
    for (; g < salida && estado[g] !== "F"; g++) if (estado[g] === "D") { dentro++; ultimo = g; if (primero < 0) primero = g; }
    if (dentro >= minimo || (dentro && !vueltas.length && primero <= base.hasta)) vueltas.push({ desde: primero, hasta: ultimo });
    f = g;
  }
  // (los extremos de un tramo que toma la base: en los `rampa` segundos de la vuelta junto al tramo, el más cercano a él que se
  // parece de verdad a la base, o si ninguno, el que más se le parece; así no se lleva a medias la lectura que se quita)
  const junto = Math.max(1, Math.round(opciones.rampa * fps));
  const parecido = (f) => lejos[f] !== null && lejos[f] <= opciones.parecida;
  const masParecido = (desde, hasta) => { let m = -1; for (let f = desde; f <= hasta; f++) if (lejos[f] !== null && (m < 0 || lejos[f] < lejos[m])) m = f; return m; };
  const antesDe = (v) => {
    const desde = Math.max(v.desde, v.hasta - junto);
    for (let f = v.hasta; f >= desde; f--) if (parecido(f)) return f;
    return masParecido(desde, v.hasta);
  };
  const despuesDe = (v) => {
    const hasta = Math.min(v.hasta, v.desde + junto);
    for (let f = v.desde; f <= hasta; f++) if (parecido(f)) return f;
    return masParecido(v.desde, hasta);
  };
  // 4. Cada tramo entre dos vueltas (regresa) o después de la última (no regresa).
  const cambios = [];
  const tramos = [];
  const dura = (desde, hasta) => (hasta - desde + 1) / fps;
  // (lo que la mano está en la forma del inicio, en todo el clip hasta la salida)
  const enBase = estado.filter((x, f) => x === "D" && f >= base.desde && f < salida).length / fps;
  for (let k = 0; k < vueltas.length; k++) {
    const s = vueltas[k].hasta + 1;
    const e = k + 1 < vueltas.length ? vueltas[k + 1].desde - 1 : salida - 1;
    if (e < s) continue;
    // (las formas del tramo que se leen bien: sus cuadros confiables partidos en corridas; la más larga, por tiempo)
    const formas = corridasDeForma(rasgosDe.map((r, f) => (f >= s && f <= e ? r : null)), umbral).filter(seLee);
    const mayor = Math.max(0, ...formas.map((c) => dura(c.desde, c.hasta)));
    const clara = mayor >= opciones.claro - 1e-9;
    // (una forma que se aparta de la mano relajada más que la del inicio es la mano que termina de formarse: la del inicio
    // todavía se estaba formando, como el puño de MECANICO)
    const formandose = formas.some((c) => lejaniaDeForma(c.forma, RASGOS_RELAJADA, umbral) >= relajadaBase + opciones.formandose - 1e-9);
    if (k + 1 < vueltas.length) {
      // regresa a la base: se quita, salvo que muestre una forma clara o una que se sigue formando. (Revisión de la ronda 5) Y
      // salvo que la mano no se haya visto `oculta` o más en él (VENTANA de la publicada: el índice estirado y luego 9 cuadros sin
      // verse; se quitaba y las manos dejaban de tocarse), o que dure más que todo lo que la mano está en la forma del inicio.
      const sinVer = visto ? Array.from({ length: e - s + 1 }, (_, i) => s + i).filter((f) => !visto[f]).length / fps : 0;
      const oculta = sinVer >= (opciones.oculta ?? Infinity) - 1e-9;
      const larga = dura(s, e) > enBase + 1e-9;
      tramos.push({ desde: s, hasta: e, regresa: true, clara, mayor, formandose, sinVer, oculta, larga });
      if (!clara && !formandose && !oculta && !larga) cambios.push({ antes: antesDe(vueltas[k]), despues: despuesDe(vueltas[k + 1]) });
      continue;
    }
    // no regresa: queda como estaba (la forma que se queda hasta el final, como algo femenino; la mano que se va o que ya no se
    // ve). (Probado y quitado: dejar la base hasta el final cuando no se ve otra forma cambiaba los dedos de CABEZA, aprobada, 6 cm)
    tramos.push({ desde: s, hasta: e, regresa: false, clara, mayor, formas: formas.length });
  }
  const dentro = estado.flatMap((x, f) => (x === "D" && f >= base.desde && f < salida ? [f] : []));
  return { cambios, base: { desde: base.desde, hasta: base.hasta, cuadros: base.cuadros.length }, dentro, salida, tramos };
}

/** (Para las pruebas y las herramientas) `depurar({lecturas, inicio, rasgosDe, mano})`, si se pone, recibe lo que encontró estabilizarForma. */
export const _formaInterno = { depurar: null };

/**
 * Deja la forma de una mano estable (ver arriba). `series[j][f]`: cada ángulo (aLista) ya con la confianza; `pulgar[f]`: la
 * dirección del metacarpiano del pulgar (unitaria); `listas` y `pulgares`: los de los datos; `confianza[f]`; `visto[f]` (opcional):
 * si la mano se vio en ese cuadro. `estable`: las lecturas que van y regresan (ronda 4); `inicial`: la forma que se queda como
 * empieza (ronda 5; las de la ronda 4 que no se enciman con sus tramos se cambian también). Cambia `series` y `pulgar` en su lugar
 * y devuelve cuántos cuadros cambió.
 */
function estabilizarForma(series, pulgar, listas, pulgares, confianza, fps, visto = null, { estable = true, inicial = false, mano = null } = {}) {
  const n = listas.length;
  // (los cuadros en que la mano no se vio son copias del último visto: no deciden nada)
  const rasgosDe = listas.map((v, f) => (confianza[f] >= FORMA_ESTABLE.confiable && (!visto || visto[f]) ? rasgos(v, pulgares[f]) : null));
  // (poco confiable: se vio y la confianza es baja; null: no se vio)
  const dudoso = listas.map((_, f) => (!visto || visto[f] ? confianza[f] < FORMA_ESTABLE.confiable : null));
  const lecturas = estable ? lecturasQueRegresan(rasgosDe, fps, FORMA_ESTABLE, dudoso) : [];
  const inicio = inicial ? formaComoEmpieza(rasgosDe, fps, FORMA_INICIAL, FORMA_ESTABLE, visto) : null;
  // (ronda 5) La forma del inicio, ángulo por ángulo: la mediana de los cuadros que se le parecen (y su pulgar)
  const J = series.length;
  const mediana = (xs) => { const o = [...xs].sort((a, b) => a - b); return o[Math.floor(o.length / 2)]; };
  const deBase = inicio?.dentro ?? [];
  const forma = deBase.length ? { angulos: series.map((s) => mediana(deBase.map((f) => s[f]))), pulgar: unitario([0, 1, 2].map((k) => mediana(deBase.map((f) => pulgar[f][k])))) } : null;
  const rampa = Math.max(1, FORMA_INICIAL.rampa * fps);
  const propios = (inicio?.cambios ?? []).map((c) => ({ ...c, lejania: FORMA_INICIAL.lejania, forma }));
  const encima = (l) => propios.some((c) => l.antes < c.despues && l.despues > c.antes);
  const tramos = [...propios, ...lecturas.filter((l) => !encima(l)).map((l) => ({ ...l, lejania: FORMA_ESTABLE.lejania, forma: null }))];
  _formaInterno.depurar?.({ lecturas, inicio, rasgosDe, mano });
  let cambiados = 0;
  for (const { antes, despues, lejania: [cerca, lejos], forma: fija } of tramos) {
    const [a, b] = [series.map((s) => s[antes]), series.map((s) => s[despues])];
    for (let f = antes + 1; f < despues; f++) {
      const u = (f - antes) / (despues - antes);
      let objetivo = { angulos: a.map((x, k) => x + (b[k] - x) * u), pulgar: unitario(mezclar(pulgar[antes], pulgar[despues], u)) };
      // (en los de la forma del inicio: esa forma, pasando a ella desde los cuadros de los lados en `rampa`)
      if (fija) {
        const w = suave(Math.min((f - antes) / rampa, (despues - f) / rampa));
        objetivo = { angulos: objetivo.angulos.map((x, k) => x + (fija.angulos[k] - x) * w), pulgar: unitario(mezclar(objetivo.pulgar, fija.pulgar, w)) };
      }
      // (un cuadro que se parece a la forma que se queda, lejania[0] o menos, queda tal cual; uno que muestra otra, la toma; en
      // medio, poco a poco)
      const lejania = lejaniaDeForma(rasgos(series.map((s) => s[f]), pulgar[f]), rasgos(objetivo.angulos, objetivo.pulgar));
      const deja = 1 - suave((lejania - cerca) / (lejos - cerca));
      if (deja >= 1) continue;
      cambiados++;
      for (let k = 0; k < J; k++) series[k][f] = objetivo.angulos[k] + deja * (series[k][f] - objetivo.angulos[k]);
      pulgar[f] = unitario(mezclar(objetivo.pulgar, pulgar[f], deja));
    }
  }
  return cambiados;
}

/**
 * Planea los dedos de cada mano del clip y deja en cada cuadro `dedos[m]` ({angulos, pulgar} de
 * angulosDeMano): rangos por articulación (los de anatomizar), velocidad máxima VELOCIDAD_DEDOS en el
 * tiempo del clip, y en los cuadros poco confiables, la forma de los vecinos confiables (o la relajada si
 * no hay). `fijos[m][f]`: cuadros cuya forma no se toca (los que corrige la tabla para señalar): ahí solo se acota la
 * velocidad de los dedos que no son el índice. Ronda 4: `estable` (por omisión, OPCIONES_MANO.formaEstable): con la forma
 * estable (estabilizarForma); `vistos[m][f]` (opcional): si la mano m se vio en el cuadro f (para la forma estable); `regla`:
 * deja además `dedosRegla[m]` = los dedos sin la forma estable (con ellos resuelve la regla del cuerpo, colision.js) en las
 * manos en que la forma estable cambió algo (en las demás, null: son los mismos). Todo se planea una sola vez.
 * Devuelve, por mano, la confianza de cada cuadro.
 */
export function planearDedos(clip, { fps, fijos = [[], []], vistos = null, estable = OPCIONES_MANO.formaEstable !== false, inicial = OPCIONES_MANO.formaInicial !== false, regla = false }) {
  const n = clip.length;
  const confianzas = [null, null];
  clip.forEach((pose) => { pose.dedos = [null, null]; if (regla) pose.dedosRegla = [null, null]; });
  for (const m of [0, 1]) {
    if (!clip.every((c) => c.manos[m])) continue;
    const derecha = m === 1;
    const dedos = clip.map((c) => angulosDeMano(c.manos[m], derecha));
    const listas = dedos.map(aLista);
    const pulgares = dedos.map((d) => d.pulgar);
    const fijo = clip.map((_, f) => Boolean(fijos[m]?.[f]));
    // Confianza: forma (recorte y canto) y picos (respecto a la mediana de ±2 cuadros).
    const forma = clip.map((c, f) => confianzaDeForma(derecha ? c.manos[m] : c.manos[m].map(espejo), dedos[f]));
    const confianza = listas.map((v, f) => {
      if (fijo[f]) return 1;
      let pico = 0;
      for (let j = 0; j < v.length; j++) {
        const vecinos = [];
        for (let g = Math.max(0, f - 2); g <= Math.min(n - 1, f + 2); g++) vecinos.push(listas[g][j]);
        vecinos.sort((a, b) => a - b);
        pico = Math.max(pico, Math.abs(v[j] - vecinos[Math.floor(vecinos.length / 2)]));
      }
      return forma[f] * (1 - suave((pico - PICO[0]) / (PICO[1] - PICO[0])));
    });
    const sigma = 0.12 * fps;
    const J = RELAJADA_LISTA.length;
    const series = Array.from({ length: J }, (_, j) => {
      const serie = listas.map((v) => v[j]);
      const relleno = rellenar(serie, confianza, sigma, RELAJADA_LISTA[j], PESO_RELAJADA);
      return serie.map((v, f) => confianza[f] * v + (1 - confianza[f]) * relleno[f]);
    });
    // El pulgar (dirección del metacarpiano) igual, componente por componente y normalizado.
    const comp = [0, 1, 2].map((k) => {
      const serie = pulgares.map((p) => p[k]);
      const relleno = rellenar(serie, confianza, sigma, RELAJADA.pulgar[k], PESO_RELAJADA);
      return serie.map((v, f) => confianza[f] * v + (1 - confianza[f]) * relleno[f]);
    });
    const pulgar = comp[0].map((_, f) => unitario([comp[0][f], comp[1][f], comp[2][f]]));
    // Donde la tabla para señalar toca o apunta, el índice queda como lo dejó ella (con él toca o apunta); los
    // demás dedos sí tienen la velocidad máxima (antes, en EL, ELLOS o USTEDES se movían hasta 1,600 °/s).
    const paso = VELOCIDAD_DEDOS / fps;
    const sinFijos = clip.map(() => false);
    const terminar = (series, pulgar) => {
      acotarVelocidad(series, paso, (j) => (j < 4 ? fijo : sinFijos));
      // velocidad del metacarpiano del pulgar: se acerca al vecino si gira más que `paso` entre cuadros
      for (let vuelta = 0; vuelta < 20; vuelta++) {
        let cambio = false;
        for (let f = 0; f + 1 < n; f++) {
          const angulo = Math.acos(acotar(punto(pulgar[f], pulgar[f + 1]), -1, 1));
          if (angulo <= paso + 1e-12) continue;
          cambio = true;
          const t = (angulo - paso) / angulo;
          const [pa, pb] = [pulgar[f], pulgar[f + 1]];
          pulgar[f] = unitario(mezclar(pa, pb, t / 2));
          pulgar[f + 1] = unitario(mezclar(pb, pa, t / 2));
        }
        if (!cambio) break;
      }
      return clip.map((_, f) => deLista(series.map((s) => s[f]), pulgar[f]));
    };
    // (ronda 4) Una lectura corta que va y regresa a media seña toma la forma de antes y después (estabilizarForma), sobre una
    // copia: los de sin ella quedan para la regla del cuerpo. No en la mano que corrige la tabla para señalar: ahí la forma la deja
    // la tabla.
    const [seriesE, pulgarE] = [series.map((s) => [...s]), [...pulgar]];
    const cambio = (estable || inicial) && !fijo.some(Boolean) ? estabilizarForma(seriesE, pulgarE, listas, pulgares, confianza, fps, vistos?.[m] ?? null, { estable, inicial, mano: m }) : 0;
    const dibujados = terminar(seriesE, pulgarE);
    clip.forEach((pose, f) => { pose.dedos[m] = dibujados[f]; });
    if (regla && cambio) {
      const sinEstable = terminar(series, pulgar);
      clip.forEach((pose, f) => { pose.dedosRegla[m] = sinEstable[f]; });
    }
    confianzas[m] = confianza;
  }
  return confianzas;
}

/** La postura de dedos `a` a fracción t de `b` (números; el metacarpiano del pulgar, normalizado). */
export function mezclarDedos(a, b, t) {
  const [la, lb] = [aLista(a), aLista(b)];
  return deLista(la.map((v, j) => v + (lb[j] - v) * t), unitario(mezclar(a.pulgar, b.pulgar, t)));
}

// ---------- Mezclar poses (transiciones y entre cuadros del clip) ----------

const PALMA_PARA_MEZCLAR = grados(80);

/** La forma de una mano en su propio marco (x al índice, y a los dedos, z a la palma). */
function local(mano) {
  const [x, y, z] = marcoMano(mano);
  return mano.map((p) => { const d = restar(p, mano[0]); return [punto(d, x), punto(d, y), punto(d, z)]; });
}

/**
 * El marco de referencia del antebrazo de la mano m de una pose, en el espacio de una mano derecha (la
 * izquierda reflejada): el que dejó mezclarPlan o, si no, el de sus antebrazos (codo del plan).
 */
export function marcoDeReferencia(pose, m) {
  if (pose.marcosRef?.[m]) return pose.marcosRef[m];
  const ref = pose.antebrazos?.[m];
  if (!ref) return null;
  const r = m === 1 ? ref : reflejarRef(ref);
  return marcoAntebrazo(r.hombro, r.codo, r.muneca);
}

/** {giro, palma, lado} de la mano `puntos` respecto al marco F (espacio derecho). */
function angulosEnMarco(puntos, F, derecha) {
  return descomponer(enMarco(F, marcoMano(derecha ? puntos : puntos.map(espejo))));
}

/**
 * Completa `pose` (ya mezclada por mezclarPoses de avatar.js entre `a` y `b` a fracción t) con lo de
 * N18: cada mano con su giro y su doblez respecto al antebrazo mezclados como números (sale exacta en
 * t = 0 y t = 1, y en medio nunca toma el camino largo respecto al antebrazo, aunque la mano gire mucho
 * en el mundo), y el marco del antebrazo de referencia girando del de una pose al de la otra (suave,
 * aunque el codo dibujado dé un brinco); además la guía para limitarMano, el peso de los topes (0 en
 * las letras) y los dedos (como números). Solo cambia las manos con antebrazo de referencia en las dos poses.
 */
export function mezclarPlan(pose, a, b, t) {
  pose.limites = [0, 1].map((m) => (a.limites?.[m] ?? 1) * (1 - t) + (b.limites?.[m] ?? 1) * t);
  pose.limitesGiro = [0, 1].map((m) => (a.limitesGiro?.[m] ?? 1) * (1 - t) + (b.limitesGiro?.[m] ?? 1) * t);
  pose.guias = [null, null];
  pose.dedos = [null, null];
  pose.marcosRef = [null, null];
  const rango = [-TOPES_MANO.pronacion, TOPES_MANO.supinacion];
  const rangoPalma = [-TOPES_MANO.dorso, TOPES_MANO.palma];
  for (const m of [0, 1]) {
    const [ma, mb] = [a.manos[m], b.manos[m]];
    if (!ma || !mb) continue;
    const derecha = m === 1;
    if (a.dedos?.[m] || b.dedos?.[m]) {
      const [da, db] = [a.dedos?.[m] ?? angulosDeMano(ma, derecha), b.dedos?.[m] ?? angulosDeMano(mb, derecha)];
      pose.dedos[m] = t <= 0 ? da : t >= 1 ? db : mezclarDedos(da, db, t);
    }
    // (ronda 4: los dedos sin la forma estable, con que resuelve la regla del cuerpo: ver planearClip de avatar.js)
    if (a.dedosRegla?.[m] || b.dedosRegla?.[m]) {
      const [da, db] = [a.dedosRegla?.[m] ?? a.dedos?.[m] ?? angulosDeMano(ma, derecha), b.dedosRegla?.[m] ?? b.dedos?.[m] ?? angulosDeMano(mb, derecha)];
      (pose.dedosRegla ??= [null, null])[m] = t <= 0 ? da : t >= 1 ? db : mezclarDedos(da, db, t);
    }
    const [Fa, Fb] = [marcoDeReferencia(a, m), marcoDeReferencia(b, m)];
    if (!Fa || !Fb) continue;
    const F = t <= 0 ? Fa : t >= 1 ? Fb : marcoDeCuaternion(slerp(cuaternionDeMarco(Fa), cuaternionDeMarco(Fb), t));
    pose.marcosRef[m] = F;
    const [Aa, Ab] = [angulosEnMarco(ma, Fa, derecha), angulosEnMarco(mb, Fb, derecha)];
    // Con la mano doblada cerca de 90° (solo pasa donde no hay topes: en las ventanas de la tabla) el giro
    // y el doblez de lado casi no se distinguen y sus números saltan: ahí se mezcla girando en el mundo,
    // como antes. Se decide por pareja de poses, así que en sus extremos sigue saliendo cada pose tal cual.
    if (Math.max(Math.abs(Aa.palma), Math.abs(Ab.palma)) > PALMA_PARA_MEZCLAR) continue;
    const giroB = caminoHacia(Aa.giro, Ab.giro, rango);
    const palmaB = caminoHacia(Aa.palma, Ab.palma, rangoPalma);
    const A = { giro: Aa.giro + (giroB - Aa.giro) * t, palma: Aa.palma + (palmaB - Aa.palma) * t, lado: Aa.lado + (Ab.lado - Aa.lado) * t };
    pose.guias[m] = A;
    if (t <= 0 || t >= 1) continue; // en los extremos, la mano de la pose tal cual
    const R = derecha ? (v) => v : espejo;
    const H = marcoDe(F, matriz(A.giro, A.palma, A.lado));
    const [la, lb] = [local(ma.map(R)), local(mb.map(R))];
    const w = mezclar(ma[0], mb[0], t);
    pose.manos[m] = la.map((p, i) => {
      const q = mezclar(p, lb[i], t);
      return sumar(w, R(sumar(sumar(escalar(H[0], q[0]), escalar(H[1], q[1])), escalar(H[2], q[2]))));
    });
  }
  return pose;
}

/** La guía de una pose que no salió de mezclarPoses (el reposo, una letra sostenida): sus ángulos. */
export function guiaDePose(pose, m) {
  if (pose.guias?.[m]) return pose.guias[m];
  const F = marcoDeReferencia(pose, m);
  return F && pose.manos[m] ? angulosEnMarco(pose.manos[m], F, m === 1) : null;
}
