// N17 · Tabla para señalar o tocar el cuerpo.
//
// La profundidad de MediaPipe es una suposición (se saca de la altura de la mano), así que en
// los clips la mano que «toca» la oreja, la nariz o el pecho queda 10-20 cm delante del avatar, y
// el índice que apunta a la cámara sale acortado y torcido (en TU se desvía unos 90°). Esta tabla
// dice, por glosa, qué punto de la mano va a qué parte del cuerpo o hacia qué lugar apunta el
// índice, y `corregirClip` corrige el clip con eso. La tabla NO reemplaza el clip: el clip da el
// ritmo, la forma de la mano y la ida y vuelta; la tabla da a dónde llega el punto de contacto o
// hacia dónde apunta el índice. Con peso 0 el avatar queda igual que sin tabla.
//
// Marcos: el de la cabeza es el de actualizarCabeza en avatar.js (x a la izquierda de la persona,
// y arriba, z adelante, en radios de la cabeza); el del torso, el de actualizarCuerpo (metros con
// hombros de 0.36 m, se escalan con k). Sin three.js, para poder probarlo y medirlo con node.

import {
  DEDOS, FALANGES, anatomizar, codoNatural, cruz, cuaternionDeMarco, escalar, espejo, limitarMuneca, marcoMano, mezclar, mezclarMano, muestrasDeMano, norma,
  perpendicular, punto, restar, slerp, sumar, unitario,
} from "./cinematica.js";
import { OPCIONES_MANO, excesoDeMano, limitarMano, topesConPeso } from "./limites.js";
import {
  APLANADO_TORSO, FINO, MEDIO_GROSOR_PALMA, PERFIL_TORSO as PERFIL_TORSO_DIBUJADO, PIEZAS_CABEZA as PIEZAS_DIBUJADAS, RADIO_DEDO,
} from "./cuerpo.js";

const grados = (g) => (g * Math.PI) / 180;
const acotar = (v, bajo, alto) => Math.min(Math.max(v, bajo), alto);

// ---------- El cuerpo del avatar ----------

const RX = (angulo) => [[1, 0, 0], [0, Math.cos(angulo), Math.sin(angulo)], [0, -Math.sin(angulo), Math.cos(angulo)]];

// Piezas de la cabeza como las dibuja crearCabeza (las medidas están en cuerpo.js): elipsoides con
// centro, radios y, si están giradas, sus ejes (columnas) en el marco de la cabeza. El cabello es un
// casquete: solo cuenta la parte con y local (normalizada) mayor que `corte`.
export const PIEZAS_CABEZA = Object.fromEntries(Object.entries(PIEZAS_DIBUJADAS).map(([nombre, { centro, radios, giroX, casquete }]) => [
  nombre, { centro, radios, ...(giroX !== undefined && { ejes: RX(giroX) }), ...(casquete !== undefined && { corte: Math.cos(casquete * Math.PI) }) },
]));

// Perfil del torso (radio, altura) que dibuja avatar.js, de la cintura a los hombros (sin la tapa
// del cuello); se aplana a APLANADO_TORSO de frente a atrás.
const PERFIL_TORSO = PERFIL_TORSO_DIBUJADO.filter(([r, y]) => r > 0 && y <= 0.035);

/** Radio del torso a la altura y (metros con hombros de 0.36). */
function radioTorso(y) {
  for (let i = 1; i < PERFIL_TORSO.length; i++) {
    const [[r0, y0], [r1, y1]] = [PERFIL_TORSO[i - 1], PERFIL_TORSO[i]];
    if (y <= y1) return r0 + ((r1 - r0) * Math.max(0, y - y0)) / (y1 - y0);
  }
  return PERFIL_TORSO.at(-1)[0];
}

/**
 * Puntos del cuerpo, por nombre:
 * - {rayo: dir}: donde un rayo desde el centro de la cabeza, en la dirección `dir` (marco de la
 *   cabeza), sale de la cabeza dibujada (la pieza más afuera: oreja, nariz, cabello o cráneo). Se usa
 *   el rayo y no una pieza fija porque la boca y los ojos de crearCabeza quedan dentro del cráneo:
 *   lo que se ve, y lo que se toca, es la superficie de afuera;
 * - {torso: [grados, y]}: en el contorno del torso a la altura y, girando desde el frente hacia la
 *   izquierda de la persona;
 * - {espacio: [x, y, z]}: un lugar en el aire (metros desde el centro de los hombros), para señalar.
 * Nombres con _der/_izq al final: lado de la persona (der = x negativa).
 */
export const PUNTOS_CUERPO = {
  oreja_der: { rayo: [-1, -0.02, 0.06] }, // cara de afuera de la oreja
  oreja_izq: { rayo: [1, -0.02, 0.06] },
  // delante de la oreja, junto a la entrada del oído (más atrás, la esfera de la punta entraba 1.3 mm en la oreja)
  oido_der: { rayo: [-1, -0.1, 0.2] },
  oido_izq: { rayo: [1, -0.1, 0.2] },
  ojo_der: { rayo: [-0.4, -0.12, 0.9] }, // bajo el ojo, en el pómulo (no se pica el ojo)
  ojo_izq: { rayo: [0.4, -0.12, 0.9] },
  nariz: { rayo: [0, -0.1, 1] },
  boca: { rayo: [0, -0.4, 0.92] },
  dientes: { rayo: [0, -0.38, 0.92] },
  bigote_centro: { rayo: [0, -0.33, 0.95] }, // labio de arriba, bajo la nariz (más arriba, la punta entraba 1.7 mm en la nariz)
  bigote_der: { rayo: [-0.28, -0.32, 0.9] },
  bigote_punta_der: { rayo: [-0.42, -0.48, 0.78] }, // la punta cae hacia la comisura
  bigote_izq: { rayo: [0.28, -0.32, 0.9] },
  bigote_punta_izq: { rayo: [0.42, -0.48, 0.78] },
  mejilla_der: { rayo: [-0.6, -0.25, 0.75] },
  mejilla_izq: { rayo: [0.6, -0.25, 0.75] },
  menton: { rayo: [0, -0.75, 0.6] }, // la barbilla
  bajo_menton: { rayo: [0, -1, 0.25] },
  frente: { rayo: [0, 0.45, 1] },
  sien_der: { rayo: [-1, 0.35, 0.35] },
  sien_izq: { rayo: [1, 0.35, 0.35] },
  coronilla: { rayo: [0, 1, 0.1] },
  cabeza_lado_der: { rayo: [-1, 0.9, 0.2] }, // arriba y al lado, sobre el cabello
  cabeza_lado_izq: { rayo: [1, 0.9, 0.2] },
  cabello_der: { rayo: [-1, 0.6, 0] },
  cabello_izq: { rayo: [1, 0.6, 0] },
  pecho: { torso: [0, -0.1] },
  pecho_centro: { torso: [0, -0.08] }, // el esternón: donde se toca uno para decir YO
  pecho_alto: { torso: [0, -0.03] }, // bajo las clavículas
  pecho_der: { torso: [-35, -0.08] },
  pecho_izq: { torso: [35, -0.08] },
  // Delante de cada hombro, donde empieza y acaba el arco de NOSOTROS (más afuera, la punta del
  // dedo entraría en la esfera del hombro que dibuja avatar.js).
  hombro_frente_der: { torso: [-50, -0.04] },
  hombro_frente_izq: { torso: [50, -0.04] },
  hombro_der: { torso: [-70, -0.01] },
  hombro_izq: { torso: [70, -0.01] },
  estomago: { torso: [0, -0.32] },
  // Para señalar en el aire, a la altura del pecho de quien mira:
  interlocutor: { espacio: [0, -0.1, 1.0] }, // la persona con quien se habla, enfrente (la cámara)
  tercero_der: { espacio: [-0.6, -0.1, 0.6] }, // alguien que no está en la plática: al frente en diagonal, del lado de la mano
  tercero_izq: { espacio: [0.6, -0.1, 0.6] },
  grupo_a_der: { espacio: [-0.5, -0.1, 0.7] }, // un grupo de terceros: el barrido corto de ELLOS va de a a b
  grupo_b_der: { espacio: [-0.72, -0.1, 0.42] },
  grupo_a_izq: { espacio: [0.5, -0.1, 0.7] },
  grupo_b_izq: { espacio: [0.72, -0.1, 0.42] },
  frente_der: { espacio: [-0.6, -0.1, 0.8] }, // al frente, hacia el lado de la mano (fin del barrido de USTEDES)
  frente_izq: { espacio: [0.6, -0.1, 0.8] },
};

/** Marco de la cabeza a partir de los puntos del cuerpo (lo mismo que dibuja actualizarCabeza). */
export function marcoCabeza(p) {
  const orejas = mezclar(p(7), p(8), 0.5);
  const x = unitario(restar(p(7), p(8)));
  const arriba = perpendicular(restar(mezclar(p(2), p(5), 0.5), mezclar(p(9), p(10), 0.5)), x, [0, 1, 0]);
  const radio = 0.72 * norma(restar(p(7), p(8)));
  return { centro: sumar(orejas, escalar(arriba, 0.1 * radio)), x, arriba, adelante: cruz(x, arriba), radio };
}

/** Marco del torso: centro de los hombros, ejes y escala k (como en actualizarCuerpo). */
export function marcoTorso(p) {
  const hombros = mezclar(p(11), p(12), 0.5);
  const x = unitario(restar(p(11), p(12)));
  const y = perpendicular(restar(hombros, mezclar(p(23), p(24), 0.5)), x, [0, 1, 0]);
  return { centro: hombros, x, y, z: cruz(x, y), k: norma(restar(p(11), p(12))) / 0.36 };
}

const enBase = (ejes, v) => sumar(sumar(escalar(ejes[0], v[0]), escalar(ejes[1], v[1])), escalar(ejes[2], v[2]));
const deBase = (ejes, v) => [punto(v, ejes[0]), punto(v, ejes[1]), punto(v, ejes[2])];

/** Las piezas de la cabeza en el mundo: {centro, ejes, radios, corte}. */
export function piezasEnMundo(cab) {
  const ejesCabeza = [cab.x, cab.arriba, cab.adelante];
  return Object.fromEntries(Object.entries(PIEZAS_CABEZA).map(([nombre, pz]) => {
    const ejes = (pz.ejes ?? [[1, 0, 0], [0, 1, 0], [0, 0, 1]]).map((e) => enBase(ejesCabeza, e));
    return [nombre, {
      centro: sumar(cab.centro, escalar(enBase(ejesCabeza, pz.centro), cab.radio)),
      ejes, radios: escalar(pz.radios, cab.radio), corte: pz.corte ?? -Infinity,
    }];
  }));
}

/** Distancia aproximada (con signo, negativa adentro) de q a la superficie de un elipsoide. */
export function distanciaAPieza(q, { centro, ejes, radios, corte }) {
  const l = deBase(ejes, restar(q, centro));
  const u = l.map((v, i) => v / radios[i]);
  const alcance = Math.hypot(...u);
  if (u[1] / (alcance || 1) < corte) return Infinity; // bajo el borde del casquete
  // F = |u| - 1 dividido entre |∇F|: exacto en una esfera y muy cerca de la superficie.
  const gradiente = Math.hypot(...l.map((v, i) => v / radios[i] ** 2)) / (alcance || 1);
  return (alcance - 1) / (gradiente || 1);
}

/** Normal de afuera del elipsoide en q (un punto de su superficie). */
function normalDePieza(q, { centro, ejes, radios }) {
  const l = deBase(ejes, restar(q, centro));
  return unitario(enBase(ejes, l.map((v, i) => v / radios[i] ** 2)));
}

/**
 * Dónde sale de la cabeza un rayo desde `origen` (dentro de ella) en la dirección `dir`: la
 * salida más lejana entre todas las piezas. Devuelve {punto, normal, pieza}.
 */
export function salidaDeRayo(piezas, origen, dir) {
  const d = unitario(dir);
  let mejor = null;
  for (const [nombre, pz] of Object.entries(piezas)) {
    const o = deBase(pz.ejes, restar(origen, pz.centro)).map((v, i) => v / pz.radios[i]);
    const v = deBase(pz.ejes, d).map((x, i) => x / pz.radios[i]);
    const [a, b, c] = [punto(v, v), punto(o, v), punto(o, o) - 1];
    const disc = b * b - a * c;
    if (disc < 0) continue;
    const t = (-b + Math.sqrt(disc)) / a;
    if (t <= 0) continue;
    const q = sumar(origen, escalar(d, t));
    if (distanciaAPieza(sumar(q, escalar(d, -1e-6)), pz) === Infinity) continue; // fuera del casquete
    if (!mejor || t > mejor.t) mejor = { t, punto: q, normal: normalDePieza(q, pz), pieza: nombre };
  }
  return mejor;
}

/** {punto, normal} de una definición de PUNTOS_CUERPO en el mundo. `marcos`: {cabeza, torso}. */
function puntoDeDefinicion(def, { cabeza: cab, torso }) {
  if (def.rayo) return salidaDeRayo(piezasEnMundo(cab), cab.centro, enBase([cab.x, cab.arriba, cab.adelante], def.rayo));
  const ejes = [torso.x, torso.y, torso.z];
  if (def.torso) {
    const [angulo, y] = def.torso;
    const a = grados(angulo);
    const r = radioTorso(y);
    const local = [r * Math.sin(a), y, APLANADO_TORSO * r * Math.cos(a)];
    const normal = [Math.sin(a) / r, 0, Math.cos(a) / (APLANADO_TORSO * r)];
    return { punto: sumar(torso.centro, escalar(enBase(ejes, local), torso.k)), normal: unitario(enBase(ejes, normal)) };
  }
  return { punto: sumar(torso.centro, escalar(enBase(ejes, def.espacio), torso.k)), normal: null };
}

/** {punto, normal} de una parte del cuerpo en el mundo. `marcos`: {cabeza, torso}. */
export function puntoDelCuerpo(nombre, marcos) {
  const def = PUNTOS_CUERPO[nombre];
  if (!def) throw new Error(`parte del cuerpo desconocida: ${nombre}`);
  return puntoDeDefinicion(def, marcos);
}

/** ¿Es un lugar en el aire (para señalar sin tocar)? */
export const esEspacio = (nombre) => Boolean(PUNTOS_CUERPO[nombre]?.espacio);

/**
 * Para un trazo, {punto, normal} a fracción u del recorrido. Entre dos puntos de la cara se
 * mezclan las direcciones de los rayos (no los puntos), así el punto vuelve a caer en la superficie
 * y el dedo sigue la curva de la cara; en el torso se mezclan el ángulo y la altura (el arco de
 * NOSOTROS baja por el pecho); en el aire, los lugares.
 */
export function puntoDeTrazo(trazo, u, marcos) {
  const tramos = trazo.length - 1;
  const i = Math.max(0, Math.min(Math.floor(u * tramos), tramos - 1));
  const t = Math.min(1, Math.max(0, u * tramos - i));
  const [a, b] = [PUNTOS_CUERPO[trazo[i]], PUNTOS_CUERPO[trazo[i + 1]]];
  if (a.rayo && b.rayo) return puntoDeDefinicion({ rayo: mezclar(unitario(a.rayo), unitario(b.rayo), t) }, marcos);
  if (a.torso && b.torso) return puntoDeDefinicion({ torso: mezclar([...a.torso, 0], [...b.torso, 0], t) }, marcos);
  if (a.espacio && b.espacio) return puntoDeDefinicion({ espacio: mezclar(a.espacio, b.espacio, t) }, marcos);
  const [pa, pb] = [puntoDeDefinicion(a, marcos), puntoDeDefinicion(b, marcos)];
  return { punto: mezclar(pa.punto, pb.punto, t), normal: pa.normal && pb.normal ? unitario(mezclar(pa.normal, pb.normal, t)) : null };
}

// ---------- La mano ----------

// Grosor de cada parte de la mano dibujada: RADIO_DEDO, FINO y MEDIO_GROSOR_PALMA de cuerpo.js.
export const HOLGURA = 0.001; // m entre la piel de la mano y la del cuerpo al tocar

/** Radio de cada muestra de muestrasDeMano (21 puntos, 20 huesos y 12 de la palma) con palma de `palma` m. */
export function radiosDeMuestras(palma) {
  const r = new Array(21).fill(MEDIO_GROSOR_PALMA * palma);
  DEDOS.forEach((base, d) => {
    const cadena = base === 1 ? [1, 2, 3, 4] : [base, base + 1, base + 2, base + 3];
    cadena.forEach((i, k) => { r[i] = RADIO_DEDO[d][0] * FINO ** k * palma; });
  });
  const huesos = DEDOS.flatMap((base) => {
    const dedo = base === 1 ? [0, 1, 2, 3, 4] : [0, base, base + 1, base + 2, base + 3];
    return dedo.slice(1).map((b, i) => (r[dedo[i]] + r[b]) / 2);
  });
  return [...r, ...huesos, ...new Array(12).fill(MEDIO_GROSOR_PALMA * palma)];
}

/** El punto de la mano que toca: un índice (8 = punta del índice), "palma", "yemas" o "pinza". */
export function puntoDeContacto(puntos, con) {
  if (typeof con === "number") return puntos[con];
  if (con === "pinza") return mezclar(puntos[4], puntos[8], 0.5);
  if (con === "yemas") return escalar([8, 12, 16, 20].map((i) => puntos[i]).reduce(sumar, [0, 0, 0]), 1 / 4);
  const borde = [0, 5, 9, 13, 17].map((i) => puntos[i]); // "palma": centro de la palma
  return escalar(borde.reduce(sumar, [0, 0, 0]), 1 / borde.length);
}

/** Cuánto sobresale la piel del punto de contacto. */
export function radioDeContacto(con, palma) {
  if (typeof con === "number") return radiosDeMuestras(palma)[con];
  if (con === "palma") return MEDIO_GROSOR_PALMA * palma;
  return RADIO_DEDO[1][0] * FINO ** 3 * palma;
}

/** Dónde debe quedar el punto de contacto (u: fracción del trazo): sobre la superficie, separado por su grosor. */
export function objetivoDeContacto(entrada, marcos, palma, u = 0) {
  const { punto: p, normal } = entrada.trazo ? puntoDeTrazo(entrada.trazo, u, marcos) : puntoDelCuerpo(entrada.parte, marcos);
  if (!normal) return p;
  const separacion = radioDeContacto(entrada.con, palma) + HOLGURA + (entrada.separacion ?? 0);
  return sumar(p, escalar(normal, separacion));
}

/**
 * De dónde llega la mano al tocar (dirección del punto de contacto hacia la muñeca, en el mundo).
 * En la cara: `desde` de la tabla en el marco de la cabeza o, si no hay, la normal de la parte
 * inclinada hacia abajo y adelante (la mano sube por delante de la cara, como cuando uno se toca la
 * oreja). En el torso: solo si la tabla da `desde` (en el marco del torso). Con la palma, null: la mano
 * llega como en los datos.
 */
export function desdeDeContacto(entrada, marcos, u = 0) {
  if (typeof entrada.con !== "number" && entrada.con !== "pinza") return null;
  const partes = entrada.trazo ?? [entrada.parte];
  const enCara = partes.every((n) => PUNTOS_CUERPO[n]?.rayo);
  const enTorso = partes.every((n) => PUNTOS_CUERPO[n]?.torso);
  if (enTorso && entrada.desde) {
    const t = marcos.torso;
    return unitario(enBase([t.x, t.y, t.z], entrada.desde));
  }
  if (!enCara) return null;
  const { cabeza: cab } = marcos;
  if (entrada.desde) return unitario(enBase([cab.x, cab.arriba, cab.adelante], entrada.desde));
  const { normal } = entrada.trazo ? puntoDeTrazo(entrada.trazo, u, marcos) : puntoDelCuerpo(entrada.parte, marcos);
  return unitario(sumar(normal, sumar(escalar(cab.arriba, -0.8), escalar(cab.adelante, 0.6))));
}

// ---------- Giros (cuaterniones [w, x, y, z], como en cinematica.js) ----------

export const IDENTIDAD = [1, 0, 0, 0];

/** Cuaternión del giro de `angulo` alrededor de `eje` (unitario). */
export function cuaternionDeGiro(eje, angulo) {
  const s = Math.sin(angulo / 2);
  return [Math.cos(angulo / 2), eje[0] * s, eje[1] * s, eje[2] * s];
}

/** a·b: primero b, luego a. */
export function multiplicar([aw, ax, ay, az], [bw, bx, by, bz]) {
  return [aw * bw - ax * bx - ay * by - az * bz, aw * bx + ax * bw + ay * bz - az * by,
    aw * by - ax * bz + ay * bw + az * bx, aw * bz + ax * by - ay * bx + az * bw];
}

/** v girado por q. */
export function rotar(q, v) {
  const [w, x, y, z] = q;
  const t = escalar(cruz([x, y, z], v), 2);
  return sumar(sumar(v, escalar(t, w)), cruz([x, y, z], t));
}

/** Cuánto gira q (radianes, de 0 a π). */
export const anguloDeGiro = (q) => 2 * Math.acos(acotar(Math.abs(q[0]), 0, 1));

/** Ángulo entre dos giros (radianes). */
export const anguloEntre = (a, b) => 2 * Math.acos(acotar(Math.abs(a[0] * b[0] + a[1] * b[1] + a[2] * b[2] + a[3] * b[3]), 0, 1));

/** El giro más corto que lleva la dirección unitaria a a la b. */
export function giroEntre(a, b) {
  const angulo = Math.acos(acotar(punto(a, b), -1, 1));
  if (angulo < 1e-9) return IDENTIDAD;
  const eje = norma(cruz(a, b)) > 1e-9 ? unitario(cruz(a, b)) : perpendicular([0, 1, 0], a, [1, 0, 0]);
  return cuaternionDeGiro(eje, angulo);
}

/** La fracción `peso` de un giro (0 = sin girar, 1 = todo). */
export const fraccionDeGiro = (q, peso) => slerp(IDENTIDAD, q, acotar(peso, 0, 1));

/**
 * Los giros `qs` (por cuadro; null donde no hay) con las rampas de `ventana` acotadas: desde la
 * ventana hacia afuera, cada giro cambia a lo más `paso` (radianes) respecto al vecino del lado de la
 * ventana. Un volteo de MediaPipe en la rampa de BOCA hacía girar la palma ±180° de un cuadro al siguiente.
 */
export function acotarGirosDeRampa(qs, [a, b], paso) {
  const r = [...qs];
  const acercar = (desde, hacia) => {
    const angulo = anguloEntre(desde, hacia);
    return angulo > paso ? slerp(desde, hacia, paso / angulo) : hacia;
  };
  for (let i = a - 1; i >= 0 && r[i]; i--) if (r[i + 1]) r[i] = acercar(r[i + 1], r[i]);
  for (let i = b + 1; i < r.length && r[i]; i++) if (r[i - 1]) r[i] = acercar(r[i - 1], r[i]);
  return r;
}

// Topes de la corrección. Van por SEGUNDO con el tiempo del clip, no por cuadro dibujado: así no
// dependen de los fps de la pantalla ni de la velocidad de reproducción (lección de N12). Las rampas
// duran lo que pidan el giro y el cambio de lugar de la mano con estos topes (y al menos RAMPA_SEGUNDOS)
// si caben en el clip; si no, la ventana se acorta y la rampa se aprieta (encajarEnClip).
export const VELOCIDAD_MAXIMA_GIRO = grados(360); // por segundo
export const VELOCIDAD_MAXIMA_ACERCAR = 0.3; // m/s en promedio en la rampa: lo que la tabla mueve la mano para llegar
// Al señalar en el aire, si con la muñeca donde la ponen los datos el índice no puede apuntar sin
// doblar la muñeca más de DOBLEZ_PARA_APUNTAR (el codo no puede subir sobre el hombro), la muñeca se
// acerca lo justo hacia donde quedaría con el brazo apuntando: a ALCANCE_APUNTAR del largo del brazo,
// desde el hombro, hacia el lugar. En los videos del canal la mano sale a la altura de la barbilla.
export const DOBLEZ_PARA_APUNTAR = grados(50);
export const ALCANCE_APUNTAR = 0.75;

/** Dirección del índice (nudillo → punta, p5 → p8). */
export const direccionDelIndice = (puntos) => unitario(restar(puntos[8], puntos[5]));

/** Ángulo (grados) entre el índice y la dirección de su nudillo al `lugar`. */
export function errorDeApuntado(puntos, lugar) {
  return (180 / Math.PI) * Math.acos(acotar(punto(direccionDelIndice(puntos), unitario(restar(lugar, puntos[5]))), -1, 1));
}

/**
 * El giro alrededor de la muñeca que deja el índice (p5 → p8) apuntando a `lugar`: el más corto,
 * así la palma gira lo menos posible. Se repite porque al girar se mueve el nudillo.
 */
export function giroParaApuntar(puntos, lugar) {
  let q = IDENTIDAD;
  for (let vuelta = 0; vuelta < 3; vuelta++) {
    const girados = [puntos[5], puntos[8]].map((p) => sumar(puntos[0], rotar(q, restar(p, puntos[0]))));
    q = multiplicar(giroEntre(unitario(restar(girados[1], girados[0])), unitario(restar(lugar, girados[0]))), q);
  }
  return q;
}

/** Qué tan estirado está el índice de una mano anatómica: 1 = recto (punta a todo su largo del nudillo). */
export function estiramientoDelIndice(puntos, palma) {
  return norma(restar(puntos[8], puntos[5])) / (FALANGES[5].reduce((s, l) => s + l, 0) * palma);
}

export const INDICE_ESTIRADO = 0.9; // por debajo, el índice de los datos sale doblado y no se lee como «señalar»

/**
 * La forma `forma` (21 puntos de una mano derecha, como las letras de los datos) en la muñeca y la
 * orientación de `mano`, girada además sobre la muñeca para que su índice apunte hacia donde apuntaba
 * el de `mano`: en YO el índice doblado de los datos apunta al pecho y el estirado de la D, puesto solo
 * con el marco de la mano, apuntaba hacia afuera y dejaba la muñeca dentro del torso. Si `mano` es una
 * izquierda, la forma se refleja antes: en una izquierda la z de marcoMano sale por el dorso, y la D
 * derecha puesta tal cual doblaba el medio, el anular y el meñique hacia el dorso. `peso`: cuánto del giro
 * hacia el índice de los datos (fuera de las ventanas, 0: la D en el marco de la mano, como los datos).
 */
export function conForma(mano, forma, izquierda = false, peso = 1) {
  const propia = izquierda ? forma.map(espejo) : forma;
  const puesta = formaEnMarco(propia, marcoMano(mano), mano[0], norma(restar(mano[9], mano[0])));
  const q = fraccionDeGiro(giroEntre(direccionDelIndice(puesta), direccionDelIndice(mano)), peso);
  return puesta.map((p) => sumar(mano[0], rotar(q, restar(p, mano[0]))));
}

/**
 * La forma `forma` (21 puntos) con el marco de mano [x, y, z] dado (el de marcoMano: x del meñique
 * al índice, y de la muñeca a los dedos), la muñeca en `muneca` y la palma de `largoPalma` m.
 */
export function formaEnMarco(forma, [x, y, z], muneca, largoPalma) {
  const [ex, ey, ez] = marcoMano(forma);
  const escala = largoPalma / (norma(restar(forma[9], forma[0])) || 1);
  return forma.map((p) => {
    const d = restar(p, forma[0]);
    const l = [punto(d, ex), punto(d, ey), punto(d, ez)];
    return sumar(muneca, escalar(sumar(sumar(escalar(x, l[0]), escalar(y, l[1])), escalar(z, l[2])), escala));
  });
}

// ---------- No hundirse en la cabeza ----------

/**
 * Desplazamiento que saca una mano (21 puntos) de las piezas de la cabeza: cada muestra con su
 * propio grosor (`radios`) más HOLGURA. A diferencia de fueraDeElipsoide (un solo elipsoide que
 * se tragaba las orejas), aquí la punta del índice puede llegar a la oreja o a la nariz sin
 * atravesarlas. Empuja desde el centro de la cabeza hacia la mano.
 */
export function fueraDePiezas(puntos, piezas, radios, centroCabeza, holgura = HOLGURA) {
  const muestras = muestrasDeMano(puntos);
  const lista = Object.values(piezas);
  const centroMano = escalar(puntos.reduce(sumar, [0, 0, 0]), 1 / puntos.length);
  const desde = restar(centroMano, centroCabeza);
  const direccion = norma(desde) > 1e-6 ? unitario(desde) : [0, 0, 1];
  const falta = (mover) => Math.max(0, ...muestras.map((q, j) => {
    const p = sumar(q, mover);
    return radios[j] + holgura - Math.min(...lista.map((pz) => distanciaAPieza(p, pz)));
  }));
  let empuje = 0;
  for (let paso = 0; paso < 16; paso++) {
    const f = falta(escalar(direccion, empuje));
    if (f <= 2e-4) break;
    empuje += f;
  }
  return escalar(direccion, empuje);
}

/** Lo más que se mete alguna muestra de la mano en alguna pieza (m; 0 si nada se hunde). */
export function hundimiento(puntos, piezas, radios) {
  const muestras = muestrasDeMano(puntos);
  const lista = Object.values(piezas);
  return Math.max(0, ...muestras.map((q, j) => radios[j] - Math.min(...lista.map((pz) => distanciaAPieza(q, pz)))));
}

/**
 * Distancia aproximada (negativa adentro) de q a la superficie del torso dibujado: el perfil de
 * revolución aplanado, medido en horizontal a la altura de q. Solo para medir (no empuja).
 */
export function distanciaATorso(q, torso) {
  const l = deBase([torso.x, torso.y, torso.z], restar(q, torso.centro)).map((v) => v / torso.k);
  if (l[1] < PERFIL_TORSO[0][1] || l[1] > PERFIL_TORSO.at(-1)[1]) return Infinity;
  const r = radioTorso(l[1]);
  const alcance = Math.hypot(l[0] / r, l[2] / (APLANADO_TORSO * r));
  const gradiente = Math.hypot(l[0] / r ** 2, l[2] / (APLANADO_TORSO * r) ** 2) / (alcance || 1);
  return (torso.k * (alcance - 1)) / (gradiente || 1);
}

/**
 * Desplazamiento que saca la mano (21 puntos, cada muestra con su grosor `radios` más `holgura`) del
 * torso dibujado, empujando en horizontal desde el eje del torso. Solo lo usa la tabla en los cuadros
 * que corrige: en las rampas de YO y de NOSOTROS la punta, camino al pecho, se metía en él hasta 3 cm.
 */
export function fueraDelTorso(puntos, torso, radios, holgura = HOLGURA) {
  const muestras = muestrasDeMano(puntos);
  const ejes = [torso.x, torso.y, torso.z];
  let empuje = [0, 0, 0];
  for (let paso = 0; paso < 8; paso++) {
    let [peor, direccion] = [2e-4, null];
    muestras.forEach((q, j) => {
      const p = sumar(q, empuje);
      const falta = radios[j] + holgura - distanciaATorso(p, torso);
      if (falta <= peor) return;
      const l = deBase(ejes, restar(p, torso.centro));
      [peor, direccion] = [falta, unitario(enBase(ejes, [l[0], 0, l[2] / APLANADO_TORSO ** 2]))];
    });
    if (!direccion) break;
    empuje = sumar(empuje, escalar(direccion, peor));
  }
  return empuje;
}

/** Lo más que se mete alguna muestra de la mano (con su grosor `radios`) en el torso (m; 0 si nada). */
export function hundimientoEnTorso(puntos, torso, radios) {
  return Math.max(0, ...muestrasDeMano(puntos).map((q, j) => radios[j] - distanciaATorso(q, torso)));
}

// ---------- Cuándo toca o señala: la ventana del clip ----------

export const TOLERANCIA_VENTANA = 0.025; // m sobre la distancia mínima (de frente) para seguir «tocando»
export const TOLERANCIA_QUIETA = 0.05; // m (de frente) que la muñeca se mueve mientras sostiene la seña al señalar
export const ELEVACION_BARRIDO = 0.15; // m bajo la muñeca más alta que todavía cuentan como «mano arriba»
export const RAMPA_SEGUNDOS = 0.25; // para llegar a tocar o apuntar y para soltar (4 cuadros a 15 fps)
const suave = (t) => t * t * (3 - 2 * t);

/** Pesos 1 dentro de `ventana` ([a, b] o null) y rampas suaves de `rampa` cuadros a cada lado ([antes, después] si difieren). */
export function pesosDeVentana(n, ventana, rampa) {
  if (!ventana) return new Array(n).fill(0);
  const [a, b] = ventana;
  const [ra, rb] = Array.isArray(rampa) ? rampa : [rampa, rampa];
  return Array.from({ length: n }, (_, i) => {
    if (i >= a && i <= b) return 1;
    const [lejos, r] = i < a ? [a - i, ra] : [i - b, rb];
    return lejos > r ? 0 : suave(1 - lejos / (r + 1));
  });
}

export const ENCOGER_MAXIMO = 0.4; // lo más que se acorta una ventana para que sus rampas quepan en el clip

/**
 * Ventana y rampas que caben en un clip de `n` cuadros con peso 0 en el primero y en el último:
 * así las transiciones de la página (del reposo, de otra glosa o de una letra) llegan y salen de los
 * cuadros de los datos, igual que sin tabla. Si las rampas pedidas no caben, la ventana se acorta (a lo
 * más `encoger` de su largo, repartido según lo que falte de cada lado) y lo que todavía no cabe se le
 * quita a la rampa, que queda más empinada que los topes por segundo. Devuelve {ventana, rampas}.
 */
export function encajarEnClip(n, [a, b], [ra, rb], encoger = ENCOGER_MAXIMO) {
  const falta = [Math.max(0, ra + 1 - a), Math.max(0, rb + 1 - (n - 1 - b))];
  const quitar = Math.min(falta[0] + falta[1], Math.floor(encoger * (b - a + 1)));
  let ea = falta[0] + falta[1] ? Math.round((quitar * falta[0]) / (falta[0] + falta[1])) : 0;
  let eb = quitar - ea;
  // por lo menos un cuadro de rampa de cada lado (y el del borde en 0), aunque la ventana se acorte más
  ea = Math.max(ea, 2 - a);
  eb = Math.max(eb, 2 - (n - 1 - b));
  let [a2, b2] = [a + ea, b - eb];
  if (a2 > b2) a2 = b2 = Math.min(Math.max(Math.round((a + b) / 2), 2), n - 3);
  return { ventana: [a2, b2], rampas: [Math.max(0, Math.min(ra, a2 - 1)), Math.max(0, Math.min(rb, n - 2 - b2))] };
}

/**
 * Peso de la corrección en cada cuadro del clip (0 = como los datos, 1 = tocando). Se mide de
 * frente (x, y), porque la profundidad de los datos no es confiable: la ventana son los cuadros
 * alrededor del más cercano que están a menos de `tolerancia` de él, con rampas suaves.
 * `cerca(i)` da la distancia de frente del cuadro i (Infinity si no hay mano o queda fuera de rango).
 */
export function pesosDeContacto(n, cerca, { tolerancia = TOLERANCIA_VENTANA, rampa = 4 } = {}) {
  const d = Array.from({ length: n }, (_, i) => cerca(i));
  let i0 = 0;
  d.forEach((v, i) => { if (v < d[i0]) i0 = i; });
  if (!Number.isFinite(d[i0])) return { pesos: new Array(n).fill(0), ventana: null };
  let [a, b] = [i0, i0];
  while (a > 0 && d[a - 1] <= d[i0] + tolerancia) a--;
  while (b < n - 1 && d[b + 1] <= d[i0] + tolerancia) b++;
  return { pesos: pesosDeVentana(n, [a, b], rampa), ventana: [a, b], minimo: d[i0], cercano: i0 };
}

/**
 * Ventana para señalar en el aire: el tramo más largo en que la muñeca se sostiene quieta (de
 * frente, a menos de `tolerancia` de un cuadro de referencia). Si el lugar está a un lado (EL), la
 * referencia se busca solo entre los cuadros con la muñeca más hacia ese lado (a 5 cm del extremo),
 * para no tomar otra parte de la seña (en ELLA, la mano que va hacia la barbilla).
 * `muneca(i)`: [x, y] de frente (null si no cuenta); `lado`: dirección de frente hacia el lugar o null.
 */
export function ventanaQuieta(n, muneca, { lado = null, tolerancia = TOLERANCIA_QUIETA, desde = 0, hasta = n - 1 } = {}) {
  const pos = Array.from({ length: n }, (_, i) => (i >= desde && i <= hasta ? muneca(i) : null));
  const usados = pos.map((p, i) => (p ? i : -1)).filter((i) => i >= 0);
  if (!usados.length) return null;
  let candidatos = usados;
  if (lado) {
    const hacia = (i) => pos[i][0] * lado[0] + pos[i][1] * lado[1];
    const extremo = Math.max(...usados.map(hacia));
    candidatos = usados.filter((i) => hacia(i) >= extremo - tolerancia);
  }
  const lejos = (i, j) => Math.hypot(pos[i][0] - pos[j][0], pos[i][1] - pos[j][1]);
  let mejor = null;
  for (const r of candidatos) {
    let [a, b] = [r, r];
    while (a - 1 >= desde && pos[a - 1] && lejos(a - 1, r) <= tolerancia) a--;
    while (b + 1 <= hasta && pos[b + 1] && lejos(b + 1, r) <= tolerancia) b++;
    if (!mejor || b - a > mejor[1] - mejor[0]) mejor = [a, b];
  }
  return mejor;
}

/**
 * Ventana de un barrido o de un trazo que da la tabla (NOSOTROS): del primer al último cuadro con
 * la mano vista y arriba (a menos de ELEVACION_BARRIDO bajo la muñeca más alta). La mano se mueve
 * todo el tiempo, así que no hay «quieta»; los cuadros sin mano en medio quedan dentro.
 */
export function ventanaArriba(n, altura, { elevacion = ELEVACION_BARRIDO, desde = 0, hasta = n - 1 } = {}) {
  const usados = Array.from({ length: n }, (_, i) => i).filter((i) => i >= desde && i <= hasta && altura(i) !== null);
  if (!usados.length) return null;
  const alto = Math.max(...usados.map(altura));
  const arriba = usados.filter((i) => altura(i) >= alto - elevacion);
  return [arriba[0], arriba.at(-1)];
}

/**
 * Para un trazo: la distancia de frente (x, y) de q al recorrido y en qué fracción u del recorrido
 * está el punto más cercano. Así el avance del dedo por el bigote sigue el ritmo de los datos.
 */
export function cercaDelTrazo(q, trazo, marcos, muestras = 32) {
  let mejor = { d: Infinity, u: 0 };
  for (let j = 0; j <= muestras; j++) {
    const u = j / muestras;
    const p = puntoDeTrazo(trazo, u, marcos).punto;
    const d = Math.hypot(q[0] - p[0], q[1] - p[1]);
    if (d < mejor.d) mejor = { d, u };
  }
  return mejor;
}

/**
 * Avance (0 a 1) por el trazo en cada cuadro: dentro de la ventana, la fracción más cercana de los
 * datos, sin retroceder y estirada para que el dedo haga todo el recorrido; si los datos casi no
 * recorren el trazo, avanza parejo en el tiempo. Antes de la ventana 0 y después 1.
 */
export function avanceDelTrazo(us, ventana) {
  const n = us.length;
  if (!ventana) return new Array(n).fill(0);
  const [a, b] = ventana;
  const dentro = us.slice(a, b + 1);
  const sentido = dentro.at(-1) >= dentro[0] ? 1 : -1;
  let maximo = -Infinity;
  const monotono = dentro.map((u) => (maximo = Math.max(maximo, sentido * u)));
  const [desde, hasta] = [monotono[0], monotono.at(-1)];
  const parejo = (i) => (b > a ? (i - a) / (b - a) : 1);
  return us.map((_, i) => {
    if (i < a) return 0;
    if (i > b) return 1;
    return hasta - desde < 0.2 ? parejo(i) : (monotono[i - a] - desde) / (hasta - desde);
  });
}

const ESPEJO_LADO = (nombre) => nombre.replace(/_der$|_izq$/, (lado) => (lado === "_der" ? "_izq" : "_der"));

/** La misma entrada para la otra mano: partes del otro lado y `desde` reflejado (x es el lado). */
export function espejoDeEntrada(e) {
  return {
    ...e, mano: e.mano === "der" ? "izq" : "der",
    parte: e.parte && ESPEJO_LADO(e.parte), trazo: e.trazo?.map(ESPEJO_LADO),
    desde: e.desde && [-e.desde[0], e.desde[1], e.desde[2]], reflejada: !e.reflejada,
    fases: e.fases?.map((f) => espejoDeEntrada({ ...f, mano: e.mano })).map(({ mano, ...f }) => f),
  };
}

// ---------- La tabla ----------

/**
 * Glosa → cómo se toca o se señala. tipo:
 * - "tocar": el punto `con` de la mano (8 = punta del índice) queda sobre la superficie de `parte`;
 * - "palmadita": toca y se separa, como en los datos;
 * - "señalar": a una parte del cuerpo, el punto queda a `separacion` de ella (OJOS); a un lugar en el
 *   aire (TU, EL), la mano gira sobre la muñeca para que el índice apunte ahí;
 * - "barrido": el índice apunta recorriendo lugares del aire (`trazo`) al ritmo de la muñeca;
 * - "trazo": el punto recorre `trazo` sobre la superficie. Con `ritmo: "clip"` el recorrido lo da
 *   solo la tabla y del clip se toma el tiempo (NOSOTROS: la foto de UAEMex no hace el arco), y con
 *   `orientacion: "tabla"` la mano no gira como en los datos sino con el índice hacia el pecho.
 * `mano`: el brazo ("der" es la dominante; si en el clip solo se ve la otra, se refleja la entrada).
 * `fases`: partes en orden (ELLA: señala al lado y luego toca la barbilla, la marca de mujer).
 * `forma: "indice"`: si el índice de los datos sale doblado, la mano toma la forma de la letra D.
 * Solo las glosas de ACTIVAS se corrigen; las demás quedan escritas para probarlas después.
 */
export const TABLA_SENALAR = {
  OREJAS: { tipo: "tocar", mano: "der", con: 8, parte: "oreja_der", desde: [-0.4, -0.55, 0.75] },
  NARIZ: { tipo: "tocar", mano: "der", con: 8, parte: "nariz" },
  BOCA: { tipo: "tocar", mano: "der", con: 8, parte: "boca" },
  OJOS: { tipo: "señalar", mano: "der", con: 8, parte: "ojo_der", separacion: 0.01 }, // debajo del ojo, sin picarlo
  // YO: la muñeca afuera y abajo de la punta (con la mano de los datos, los nudillos se metían 1.6 cm en el pecho).
  YO: { tipo: "tocar", mano: "der", con: 8, parte: "pecho_centro", forma: "indice", ventana: "quieta", desde: [-0.3, -0.55, 0.78] },
  TU: { tipo: "señalar", mano: "der", con: 8, parte: "interlocutor", forma: "indice" },
  EL: { tipo: "señalar", mano: "der", con: 8, parte: "tercero_der", forma: "indice" },
  ELLA: {
    mano: "der", con: 8, forma: "indice",
    fases: [{ tipo: "señalar", parte: "tercero_der" }, { tipo: "tocar", parte: "menton" }],
  },
  ELLOS: { tipo: "barrido", mano: "der", con: 8, trazo: ["grupo_a_der", "grupo_b_der"], forma: "indice" },
  ELLAS: { tipo: "barrido", mano: "der", con: 8, trazo: ["grupo_a_der", "grupo_b_der"], forma: "indice" }, // misma seña que ELLOS
  USTEDES: { tipo: "barrido", mano: "der", con: 8, trazo: ["interlocutor", "frente_der"], forma: "indice" },
  // NOSOTROS: el antebrazo cruza por delante desde el lado de la mano; el índice va hacia el pecho.
  NOSOTROS: {
    tipo: "trazo", mano: "der", con: 8, trazo: ["hombro_frente_der", "pecho", "hombro_frente_izq"],
    ritmo: "clip", orientacion: "tabla", forma: "indice", desde: [-0.7, -0.3, 0.65],
  },
  // Escritas, sin activar: fotos de UAEMex en que la mano nunca se acerca, la otra mano o la palma.
  NOSOTRAS: {
    tipo: "trazo", mano: "der", con: 8, trazo: ["hombro_frente_der", "pecho", "hombro_frente_izq"],
    ritmo: "clip", orientacion: "tabla", forma: "indice", desde: [-0.7, -0.3, 0.65],
  },
  OIDO: { tipo: "tocar", mano: "der", con: 8, parte: "oido_der" },
  DIENTES: { tipo: "palmadita", mano: "der", con: 8, parte: "dientes" },
  MEJILLA: { tipo: "tocar", mano: "der", con: 8, parte: "mejilla_der" },
  BIGOTE: { tipo: "trazo", mano: "der", con: 8, trazo: ["bigote_punta_der", "bigote_der", "bigote_centro", "bigote_izq", "bigote_punta_izq"] },
  BARBA: { tipo: "trazo", mano: "der", con: "pinza", trazo: ["menton", "bajo_menton"] },
  CABELLO: { tipo: "tocar", mano: "der", con: "pinza", parte: "cabello_der" },
  CABEZA: { tipo: "palmadita", mano: "der", con: "yemas", parte: "cabeza_lado_der" },
  CARA: { tipo: "trazo", mano: "der", con: "palma", trazo: ["frente", "sien_izq", "menton", "sien_der", "frente"], separacion: 0.04 },
};

export const ACTIVAS = new Set(["OREJAS", "NARIZ", "BOCA", "OJOS", "YO", "TU", "EL", "ELLA", "ELLOS", "ELLAS", "USTEDES", "NOSOTROS"]);

// La tabla solo corrige un clip si su `origen` (animaciones.json) empieza con un origen con que se
// probó: los cortes del canal B, más los clips de `origenes` de cada entrada, medidos uno por uno (con
// herramientas/medir_avatar.mjs y CUALQUIER_ORIGEN=1). Con otro clip la misma corrección puede salir
// mal: con la grabación propia de ELLA (p4) la punta se quedaba a 2.6 cm de la barbilla y la mano se
// metía en el pecho, y la foto de UAEMex de BOCA se quedaba a 5 mm de la boca.
// Antes decía "canal-" (se escribió cuando solo existía el B) y corregía también los canales C y D sin
// haberlos medido. Los pronombres del canal C (5z9sla0NaA4, que ganan desde la prioridad del 2026-12-08)
// se midieron uno por uno con el criterio de la prueba «con los datos de verdad» (tests/web/senalar.test.mjs).
// Entran TU, EL y ELLOS: hacen la seña de la entrada y la pasan. Los demás salen como en el clip:
// - YO, USTEDES y ELLAS, porque el C los hace con otra forma (resultados/canal_c_anotaciones.json) y la tabla
//   la cambiaría: YO con la mano en Y (la tabla le ponía la forma de la D y el índice en el pecho), USTEDES
//   con la mano plana y la palma arriba (la tabla giraba la mano para apuntar con el índice: hasta 41°) y
//   ELLAS con la marca de mujer al final (el barrido de la tabla se metía en los cuadros de la marca).
// - ELLA y NOSOTROS, porque la corrección no llega, como con la ELLA de p4: en ELLA el señalar al lado dura
//   tres cuadros y no tiene ventana (solo se corregiría la barbilla, a 0.9 mm); en NOSOTROS la punta queda a
//   8.6 mm del pecho en la mediana y hasta a 32 mm (con el clip del B, a 0.8 mm).
export const ORIGENES_PROBADOS = ["canal-B"];
const PROBADOS = {
  OREJAS: ["uaemex-10/10139"], // la punta a 1 mm de la oreja
  YO: ["propio-p2/sesion_p2_2026-11-29-08-15/0016"], // toca el pecho a 1.6 mm
  TU: ["propio-p4/sesion_p4_2026-12-03-19-02/0052", "canal-C/5z9sla0NaA4/01"], // el índice a 0.3° (mediana; C también)
  EL: ["propio-p4/sesion_p4_2026-12-03-19-02/0020", "canal-C/5z9sla0NaA4/02"], // a 4.7° (C: 3.7°)
  ELLOS: ["uaemex-01/01174", "canal-C/5z9sla0NaA4/04"], // a 5.6° (C: 7°, con la forma de la D: su índice sale doblado)
  USTEDES: ["uaemex-03/03178"], // a 3.1°
  NOSOTROS: ["uaemex-09/09176"], // la tabla da todo el arco; la foto, solo el tiempo
};
for (const [glosa, origenes] of Object.entries(PROBADOS)) TABLA_SENALAR[glosa].origenes = origenes;

// Para medir con y sin cada parte: piezas = false usa el elipsoide único de antes para sacar la
// mano de la cabeza; orientar = false no gira la mano para tocar la cara; cabezaAlFinal = false no
// revisa la cabeza otra vez después de separar las manos; cualquierOrigen = true corrige clips de
// cualquier origen (solo para medir qué pasaría).
export const OPCIONES_SENALAR = { piezas: true, orientar: true, cabezaAlFinal: true, cualquierOrigen: false };

/** ¿Se probó la entrada con clips de este origen? */
export function origenProbado(entrada, origen) {
  const probados = [...ORIGENES_PROBADOS, ...(entrada.origenes ?? [])];
  return OPCIONES_SENALAR.cualquierOrigen || (typeof origen === "string" && probados.some((o) => origen.startsWith(o)));
}

/** La entrada de la tabla con que se corrige el clip de `glosa` de origen `origen`, o null. */
export function entradaDeTabla(glosa, origen) {
  const entrada = ACTIVAS.has(glosa) ? TABLA_SENALAR[glosa] : null;
  return entrada && origenProbado(entrada, origen) ? entrada : null;
}

/** Las fases de una entrada, cada una con los campos comunes (mano, con, forma…). */
export function fasesDe(entrada) {
  const { fases, ...comun } = entrada;
  return (fases ?? [{}]).map((f) => ({ ...comun, ...f }));
}

const esContacto = (f) => f.tipo === "tocar" || f.tipo === "palmadita" || (f.tipo === "trazo" && f.ritmo !== "clip") ||
  (f.tipo === "señalar" && f.parte && !esEspacio(f.parte));
const esApuntar = (f) => f.tipo === "barrido" || (f.tipo === "señalar" && f.parte && esEspacio(f.parte));
/** N18: si la fase (entrada de la tabla) apunta en el aire, sin tocar (ahí el tope de giro sigue). */
export const apuntaEnElAire = esApuntar;

/**
 * Ventana, rampas, pesos y avance de la fase `f` (de un clip de `n` cuadros) a partir de la ventana que
 * se encontró en los datos y las rampas pedidas, con peso 0 en el primer y el último cuadro (encajarEnClip).
 */
function encajar(f, n) {
  Object.assign(f, encajarEnClip(n, f.ventanaPlan, f.rampasPedidas));
  f.pesos = pesosDeVentana(n, f.ventana, f.rampas);
  if (f.serieAvance) f.avance = avanceDelTrazo(f.serieAvance, f.ventana);
}

/**
 * Plan de la tabla para un clip, sin tocarlo: por fase, su ventana, sus pesos por cuadro y, para
 * trazos y barridos, el avance. `cuerpo`: {p(pose, mp), brazos (de crearEsqueleto), palma, fps,
 * visibles (por cuadro, [izq, der]: ¿la mano se vio en el video?)}.
 */
export function planearTabla(clip, entradaTabla, cuerpo) {
  const n = clip.length;
  const rampa = Math.max(1, Math.round(RAMPA_SEGUNDOS * cuerpo.fps));
  const marcosDe = (pose) => {
    const p = (mp) => cuerpo.p(pose, mp);
    return { cabeza: marcoCabeza(p), torso: marcoTorso(p) };
  };
  const visto = (m, i) => (cuerpo.visibles ? Boolean(cuerpo.visibles[i]?.[m]) : Boolean(clip[i].manos[m]));
  const planear = (entrada) => {
    const lado = entrada.mano;
    const br = cuerpo.brazos[lado];
    const m = br.mano;
    if (!clip.some((_, i) => visto(m, i))) return null;
    const fases = fasesDe(entrada).map((f) => ({ entrada: f, pesos: new Array(n).fill(0), avance: new Array(n).fill(0), ventana: null }));
    const enTorso = (i, q) => {
      const t = marcosDe(clip[i]).torso;
      return deBase([t.x, t.y, t.z], restar(q, t.centro)).map((v) => v / t.k);
    };
    // Rampas: al menos `rampa` cuadros, y más si la mano tiene que moverse mucho para llegar (a lo
    // más VELOCIDAD_MAXIMA_ACERCAR en promedio): con 4 cuadros la muñeca se jalaba 12-20 cm hacia atrás.
    const pasoAcercar = VELOCIDAD_MAXIMA_ACERCAR / cuerpo.fps;
    const rampasPorDistancia = (f) => f.ventana.map((i) => {
      const objetivo = objetivoDeContacto(f.entrada, marcosDe(clip[i]), cuerpo.palma, f.avance[i]);
      return Math.max(rampa, Math.ceil(norma(restar(objetivo, puntoDeContacto(clip[i].manos[m], f.entrada.con))) / pasoAcercar));
    });
    const contacto = (f, desde, hasta) => {
      const us = new Array(n).fill(0);
      const cerca = (i) => {
        if (i < desde || i > hasta || !visto(m, i)) return Infinity;
        const q = puntoDeContacto(clip[i].manos[m], f.entrada.con);
        if (f.entrada.trazo) {
          const { d, u } = cercaDelTrazo(q, f.entrada.trazo, marcosDe(clip[i]));
          us[i] = u;
          return d;
        }
        const objetivo = objetivoDeContacto(f.entrada, marcosDe(clip[i]), cuerpo.palma, 0);
        return Math.hypot(q[0] - objetivo[0], q[1] - objetivo[1]);
      };
      const r = pesosDeContacto(n, cerca, { rampa });
      // `ventana: "quieta"`: la mano se queda tocando mientras la muñeca no se mueve (YO: en los datos
      // la punta queda unos cm arriba del esternón y el cuadro más cercano es el de la mano que ya baja).
      if (f.entrada.ventana === "quieta" && r.ventana) {
        r.ventana = ventanaQuieta(n, (i) => (visto(m, i) ? enTorso(i, clip[i].cuerpo[br.muneca]).slice(0, 2) : null), { desde, hasta }) ?? r.ventana;
      }
      Object.assign(f, r, { avance: f.entrada.trazo ? avanceDelTrazo(us, r.ventana) : f.avance, serieAvance: f.entrada.trazo ? us : null });
      if (f.ventana) {
        f.rampas = rampasPorDistancia(f);
        f.pesos = pesosDeVentana(n, f.ventana, f.rampas);
      }
      if (f.entrada.tipo === "palmadita" && r.ventana) {
        // el dedo llega a la parte en el cuadro más cercano y, alrededor, conserva el ir y venir de los datos
        const dedo = (i) => clip[i].manos[m] && puntoDeContacto(clip[i].manos[m], f.entrada.con);
        f.desvio = clip.map((_, i) => (dedo(i) ? restar(dedo(i), dedo(r.cercano)) : null));
      }
    };
    const apuntar = (f, desde, hasta) => {
      const muneca = (i) => clip[i].cuerpo[br.muneca];
      if (f.entrada.tipo === "señalar") {
        // «a un lado» es de lado (x): con la altura, una mano que sube desde abajo parecía ir hacia un lugar bajo el hombro
        const lugar = enTorso(0, puntoDelCuerpo(f.entrada.parte, marcosDe(clip[0])).punto);
        const haciaLado = Math.abs(lugar[0]) > 0.3 * Math.abs(lugar[2]) ? [Math.sign(lugar[0]), 0] : null;
        f.ventana = ventanaQuieta(n, (i) => (visto(m, i) ? enTorso(i, muneca(i)).slice(0, 2) : null), { lado: haciaLado, desde, hasta });
      } else {
        f.ventana = ventanaArriba(n, (i) => (visto(m, i) ? enTorso(i, muneca(i))[1] : null), { desde, hasta });
        // el avance del barrido sigue a la muñeca en la dirección del barrido (de frente), si se mueve
        const [a, b] = [f.entrada.trazo[0], f.entrada.trazo.at(-1)].map((nombre) => PUNTOS_CUERPO[nombre].espacio);
        const dir = [b[0] - a[0], b[1] - a[1]];
        const largo = Math.hypot(...dir) || 1;
        const proy = clip.map((_, i) => { const w = enTorso(i, muneca(i)); return (w[0] * dir[0] + w[1] * dir[1]) / largo; });
        if (f.ventana) {
          const dentro = proy.slice(f.ventana[0], f.ventana[1] + 1);
          const [lo, hi] = [Math.min(...dentro), Math.max(...dentro)];
          f.serieAvance = proy.map((v) => (hi - lo > 0.03 ? (v - lo) / (hi - lo) : 0));
          f.avance = avanceDelTrazo(f.serieAvance, f.ventana);
        }
      }
      f.rampas = [rampa, rampa]; // corregirClip las alarga si el giro o el cambio de muñeca son grandes
      f.pesos = pesosDeVentana(n, f.ventana, f.rampas);
    };
    const trazoDeTabla = (f, desde, hasta) => {
      f.ventana = ventanaArriba(n, (i) => (visto(m, i) ? enTorso(i, clip[i].cuerpo[br.muneca])[1] : null), { desde, hasta });
      f.serieAvance = new Array(n).fill(0);
      f.avance = avanceDelTrazo(f.serieAvance, f.ventana); // parejo en el tiempo de la ventana
      if (f.ventana) f.rampas = rampasPorDistancia(f);
      f.pesos = pesosDeVentana(n, f.ventana, f.rampas ?? rampa);
    };
    // Primero las fases de contacto (se encuentran por distancia en todo el clip); las demás se
    // buscan entre ellas, en orden y sin que sus rampas se encimen.
    fases.forEach((f) => { if (esContacto(f.entrada)) contacto(f, 0, n - 1); });
    fases.forEach((f, k) => {
      if (esContacto(f.entrada)) return;
      const antes = fases.slice(0, k).filter((g) => g.ventana).map((g) => g.ventana[1] + g.rampas[1] + rampa + 1);
      const despues = fases.slice(k + 1).filter((g) => g.ventana && esContacto(g.entrada)).map((g) => g.ventana[0] - g.rampas[0] - rampa - 1);
      const [desde, hasta] = [Math.max(0, ...antes), Math.min(n - 1, ...despues)];
      if (desde > hasta) return;
      if (esApuntar(f.entrada)) apuntar(f, desde, hasta);
      else if (f.entrada.tipo === "trazo") trazoDeTabla(f, desde, hasta);
    });
    // La ventana que se encontró en los datos y las rampas que se piden; luego, que quepan en el clip.
    for (const f of fases) {
      if (!f.ventana) continue;
      [f.ventanaPlan, f.rampasPedidas] = [[...f.ventana], [...f.rampas]];
      encajar(f, n);
    }
    const minimo = Math.min(...fases.filter((f) => esContacto(f.entrada)).map((f) => f.minimo ?? Infinity));
    return { entrada, lado, mano: m, brazo: br, fases, rampa, minimo };
  };
  // Se prueba la mano de la tabla y la otra con las partes reflejadas (un clip de alguien zurdo o
  // reflejado): gana la que de frente se acerca más, con 3 cm de ventaja para la de la tabla. Si solo
  // se ve una de las dos manos, esa.
  const propia = planear(entradaTabla);
  const reflejada = planear(espejoDeEntrada(entradaTabla));
  if (!propia || !reflejada) return propia ?? reflejada;
  return reflejada.minimo < propia.minimo - 0.03 ? reflejada : propia;
}

/** El punto o lugar de una fase en el cuadro i (u: avance del trazo). */
function lugarDeFase(fase, marcos, palma, u) {
  if (esApuntar(fase.entrada)) {
    return fase.entrada.trazo ? puntoDeTrazo(fase.entrada.trazo, u, marcos).punto : puntoDelCuerpo(fase.entrada.parte, marcos).punto;
  }
  return objetivoDeContacto(fase.entrada, marcos, palma, u);
}

/**
 * Corrige un clip (cuadros ya suavizados, de 21 puntos por mano) con la entrada de la tabla: cambia
 * la forma y la orientación de la mano en sus cuadros y le deja a cada cuadro `desplazamientos`
 * (cuánto se mueve la muñeca, por mano), que avatar.js suma antes de poner el codo. El primer y el
 * último cuadro quedan como los datos. `cuerpo`: como en planearTabla, más `codo` ({polo, torso} de
 * avatar.js). `formas.indice`: la mano de la letra D.
 * Devuelve el plan (o null si la glosa no tiene la mano de la tabla en ningún cuadro).
 */
export function corregirClip(clip, entradaTabla, cuerpo, formas = {}) {
  const plan = planearTabla(clip, entradaTabla, cuerpo);
  if (!plan) return null;
  const n = clip.length;
  const { mano: m, lado, fases } = plan;
  const marcosDe = (pose) => {
    const p = (mp) => cuerpo.p(pose, mp);
    return { cabeza: marcoCabeza(p), torso: marcoTorso(p) };
  };
  const anatomica = (i) => anatomizar(clip[i].manos[m], { derecha: lado === "der", palma: cuerpo.palma });
  // Alarga las rampas de una fase a lo `pedido` (cuadros antes y después de la ventana encontrada en
  // los datos), sin encimarse con las rampas de las fases vecinas, y la vuelve a encajar en el clip.
  const alargarRampas = (f, pedido) => {
    const k = fases.indexOf(f);
    const previa = fases.slice(0, k).filter((g) => g.ventana).at(-1);
    const siguiente = fases.slice(k + 1).find((g) => g.ventana);
    const espacio = [
      previa ? f.ventanaPlan[0] - (previa.ventana[1] + previa.rampas[1]) - 1 : Infinity,
      siguiente ? siguiente.ventana[0] - siguiente.rampas[0] - f.ventanaPlan[1] - 1 : Infinity,
    ];
    f.rampasPedidas = f.rampasPedidas.map((r, j) => Math.max(r, Math.min(pedido[j], espacio[j])));
    encajar(f, n);
  };
  const pasoGiro = VELOCIDAD_MAXIMA_GIRO / cuerpo.fps;
  const pasoAcercar = VELOCIDAD_MAXIMA_ACERCAR / cuerpo.fps;

  // 1. Forma de índice: si dentro de las ventanas el índice de los datos sale doblado (mediana),
  // todo el clip toma la forma de la letra D (sin cambiar de forma a media seña). En las ventanas la D
  // gira para que su índice apunte como el doblado de los datos; fuera, poco a poco, queda en el marco
  // de la mano de los datos: girada en los bordes, la transición desde el reposo metía la mano en el pecho.
  const enVentana = (i) => fases.some((f) => f.ventana && i >= f.ventana[0] && i <= f.ventana[1]);
  if (plan.entrada.forma === "indice" && formas.indice) {
    const estirado = clip.map((c, i) => (c.manos[m] && enVentana(i) ? estiramientoDelIndice(anatomica(i).puntos, cuerpo.palma) : null))
      .filter((v) => v !== null).sort((a, b) => a - b);
    plan.indiceDeLosDatos = estirado.length ? estirado[Math.floor(estirado.length / 2)] : null;
    if (plan.indiceDeLosDatos !== null && plan.indiceDeLosDatos < INDICE_ESTIRADO) {
      clip.forEach((c, i) => {
        if (c.manos[m]) c.manos[m] = conForma(c.manos[m], formas.indice, lado === "izq", Math.max(0, ...fases.map((f) => f.pesos[i])));
      });
      plan.formaCambiada = true;
    }
  }

  // 2. Trazo con orientación de la tabla (NOSOTROS): dentro de la ventana la mano va con el índice
  // hacia el pecho y la palma abajo, sin los giros de los datos (la foto de UAEMex da una vuelta
  // entera), y su punta sigue el trazo; fuera, como en los datos, y en las rampas se mezclan girando
  // (rampas alargadas si el giro es grande, como al apuntar). La muñeca del cuerpo NO se toca: de ella
  // y del codo de los datos sale el largo del antebrazo (cambiarla lo estiraba de 8 a 38 cm). El paso 4
  // lleva la muñeca a la de la mano con `desplazamientos`.
  for (const f of fases) {
    if (f.entrada.orientacion !== "tabla" || !f.ventana) continue;
    const afuera = lado === "der" ? -1 : 1; // x del torso apunta a la izquierda de la persona
    const deTabla = (i) => {
      const c = clip[i];
      const marcos = marcosDe(c);
      const t = marcos.torso;
      // de la punta hacia la muñeca: `desde` de la tabla (marco del torso) o fuera del pecho, un poco abajo y hacia el lado de la mano
      const desde = desdeDeContacto(f.entrada, marcos, f.avance[i])
        ?? unitario(sumar(sumar(puntoDeTrazo(f.entrada.trazo, f.avance[i], marcos).normal, escalar(t.y, -0.6)), escalar(t.x, 0.3 * afuera)));
      const y = escalar(desde, -1);
      const palma = perpendicular(escalar(t.y, -1), y, t.z); // la palma hacia abajo
      const z = lado === "der" ? palma : escalar(palma, -1); // en una mano izquierda, z de marcoMano sale por el dorso
      const largo = norma(restar(c.manos[m][9], c.manos[m][0]));
      const enMarco = formaEnMarco(c.manos[m], [cruz(y, z), y, z], c.manos[m][0], largo);
      const punta = objetivoDeContacto(f.entrada, marcos, cuerpo.palma, f.avance[i]);
      return enMarco.map((q) => sumar(q, restar(punta, enMarco[8])));
    };
    const giroDeOrilla = (i) => (clip[i].manos[m] ? anguloEntre(...[clip[i].manos[m], deTabla(i)].map((h) => cuaternionDeMarco(marcoMano(h)))) : 0);
    alargarRampas(f, f.ventana.map((i) => Math.ceil(giroDeOrilla(i) / pasoGiro)));
    clip.forEach((c, i) => {
      if (!c.manos[m] || f.pesos[i] <= 0) return;
      c.manos[m] = mezclarMano(c.manos[m], deTabla(i), f.pesos[i]);
    });
  }

  // 3. Orientación al apuntar y al tocar la cara. Dentro de la ventana la mano queda orientada por
  // la tabla y no por cada cuadro de los datos: al apuntar, el índice hacia el lugar; al tocar, la
  // muñeca del lado `desde` (llega por delante de la cara); y en los dos, la palma mirando siempre
  // igual (la de los datos, en promedio). Primero el giro más corto desde los datos y luego un giro
  // sobre ese eje para la palma: así el ruido de MediaPipe (en el canal el índice y la palma saltan
  // de un cuadro a otro) no se ve. Se gira la mano del clip (sus 21 puntos: sobre la muñeca al
  // apuntar, sobre el punto de contacto al tocar) y no al dibujar, así mezclarMano une los cuadros
  // girando y no hay giros por cuadro dibujado. En las rampas se mezcla con los datos, y la rampa
  // dura lo que pida el giro a VELOCIDAD_MAXIMA_GIRO (°/s) como máximo.
  const desplazamientos = new Array(n).fill(null);
  for (const f of fases) {
    if (!f.ventana) continue;
    if (esApuntar(f.entrada)) orientarFase(f, apuntarCon(f));
    else if (esContacto(f.entrada) && OPCIONES_SENALAR.orientar && desdeDeContacto(f.entrada, marcosDe(clip[f.ventana[0]]), 0)) {
      orientarFase(f, tocarCon(f));
    }
  }

  /** Al tocar: girar sobre el punto de contacto para que la muñeca quede del lado `desde`. */
  function tocarCon(f) {
    return {
      giro(i, puntos) {
        const desde = desdeDeContacto(f.entrada, marcosDe(clip[i]), f.avance[i]);
        const c = puntoDeContacto(puntos, f.entrada.con);
        return { q: giroEntre(unitario(restar(puntos[0], c)), desde), eje: desde, pivote: c, mover: null };
      },
    };
  }

  /**
   * Al señalar en el aire: girar sobre la muñeca para que el índice apunte al lugar. Si con la
   * muñeca de los datos no se puede sin doblarla más de DOBLEZ_PARA_APUNTAR (el codo no sube sobre el
   * hombro), la muñeca se acerca hacia la posición de apuntar: la misma fracción en toda la ventana
   * (la mediana de lo que pide cada cuadro, sin brincos), que el paso 4 deja en `desplazamientos`.
   */
  function apuntarCon(f) {
    const br = plan.brazo;
    const datosDe = (i) => {
      const c = clip[i];
      const [hombro, codo, muneca] = [c.cuerpo[br.hombro], c.cuerpo[br.codo], c.cuerpo[br.muneca]];
      const lugar = lugarDeFase(f, marcosDe(c), cuerpo.palma, f.avance[i]);
      const alcance = ALCANCE_APUNTAR * (norma(restar(codo, hombro)) + norma(restar(muneca, codo)));
      return { hombro, codo, muneca, lugar, apuntando: sumar(hombro, escalar(unitario(restar(lugar, hombro)), alcance)) };
    };
    const doblezCon = (i, t) => {
      const d = datosDe(i);
      const mover = escalar(restar(d.apuntando, d.muneca), t);
      const puntos = anatomica(i).puntos.map((q) => sumar(q, mover));
      const q = giroParaApuntar(puntos, d.lugar);
      const eje = unitario(rotar(q, restar(puntos[9], puntos[0])));
      // (N18: con los largos fijos con que se dibuja, si los hay)
      const { codo } = codoNatural({
        hombro: d.hombro, muneca: puntos[0], ejeMano: eje, brazo: cuerpo.codo.largos?.[lado]?.brazo ?? norma(restar(d.codo, d.hombro)),
        antebrazo: cuerpo.codo.largos?.[lado]?.antebrazo ?? norma(restar(d.muneca, d.codo)), polo: cuerpo.codo.polo[lado], torso: cuerpo.codo.torso,
      });
      return Math.acos(acotar(punto(unitario(restar(puntos[0], codo)), eje), -1, 1));
    };
    let fraccion = 0;
    if (cuerpo.codo) {
      const pedidas = [];
      for (let i = f.ventana[0]; i <= f.ventana[1]; i++) {
        if (!clip[i].manos[m]) continue;
        let t = 0;
        while (t < 1 - 1e-9 && doblezCon(i, t) > DOBLEZ_PARA_APUNTAR) t += 0.1;
        pedidas.push(Math.min(t, 1));
      }
      pedidas.sort((x, y) => x - y);
      fraccion = pedidas.length ? pedidas[Math.floor(pedidas.length / 2)] : 0;
    }
    f.fraccionMuneca = fraccion;
    return {
      giro(i, puntos, peso) {
        const d = datosDe(i);
        const mover = escalar(restar(d.apuntando, d.muneca), fraccion * peso);
        const movidos = puntos.map((q) => sumar(q, mover));
        const q = giroParaApuntar(movidos, d.lugar);
        const girados = movidos.map((p) => sumar(movidos[0], rotar(q, restar(p, movidos[0]))));
        return { q, eje: direccionDelIndice(girados), pivote: puntos[0], mover };
      },
    };
  }

  /** Orienta la mano de la fase `f` con `como.giro(i, puntos, peso)` → {q, eje, pivote, mover}. */
  function orientarFase(f, como) {
    const palmaDe = (puntos, q, pivote) => marcoMano(puntos.map((p) => sumar(pivote, rotar(q, restar(p, pivote)))))[2];
    const anatomicas = clip.map((c, i) => (c.manos[m] ? anatomica(i).puntos : null)); // antes de girar ningún cuadro
    const enVentana = [];
    for (let i = f.ventana[0]; i <= f.ventana[1]; i++) {
      if (!clip[i].manos[m]) continue;
      const puntos = anatomicas[i];
      const g = como.giro(i, puntos, 1);
      enVentana.push(palmaDe(puntos, g.q, g.pivote));
    }
    if (!enVentana.length) return;
    // La palma de referencia: el promedio de las de la ventana (o, si se reparten por volteos, la que más se parece a las demás).
    let referencia = enVentana.reduce(sumar, [0, 0, 0]);
    if (norma(referencia) < 0.3 * enVentana.length) {
      const parecido = (p) => enVentana.reduce((suma, y) => suma + punto(p, y), 0);
      referencia = enVentana.reduce((mejor, p) => (parecido(p) > parecido(mejor) ? p : mejor));
    }
    const completo = (i, peso) => {
      const puntos = anatomicas[i];
      const g = como.giro(i, puntos, peso);
      const palma = palmaDe(puntos, g.q, g.pivote);
      const [a, b] = [perpendicular(palma, g.eje, [0, 1, 0]), perpendicular(referencia, g.eje, palma)];
      return { ...g, q: multiplicar(cuaternionDeGiro(g.eje, Math.atan2(punto(cruz(a, b), g.eje), punto(a, b))), g.q) };
    };
    // Rampas: lo bastante largas para el giro (y el cambio de muñeca, al apuntar) de la orilla de la ventana.
    alargarRampas(f, f.ventana.map((i) => {
      const { q, mover } = completo(i, 1);
      return Math.max(Math.ceil(anguloDeGiro(q) / pasoGiro), mover ? Math.ceil(norma(mover) / pasoAcercar) : 0);
    }));
    // En las rampas, el giro de cada cuadro pero sin cambiar más de VELOCIDAD_MAXIMA_GIRO (°/s) respecto
    // al cuadro vecino hacia la ventana: un volteo de MediaPipe en la rampa de BOCA hacía girar la
    // palma ±180° de un cuadro al siguiente.
    const giros = clip.map((c, i) => (c.manos[m] && f.pesos[i] > 0 ? completo(i, f.pesos[i]) : null));
    acotarGirosDeRampa(giros.map((g) => g?.q ?? null), f.ventana, pasoGiro).forEach((q, i) => { if (giros[i]) giros[i].q = q; });
    for (let i = 0; i < n; i++) {
      if (!giros[i]) continue;
      const g = giros[i];
      const q = g.q;
      const { pivote, mover } = g;
      // el mismo giro sobre la mano de los datos: anatomizar conserva la muñeca y no cambia con un giro
      const datos = clip[i].manos[m];
      const qp = fraccionDeGiro(q, f.pesos[i]);
      clip[i].manos[m] = datos.map((p) => sumar(pivote, rotar(qp, restar(p, pivote))));
      if (mover && norma(mover) > 1e-9) desplazamientos[i] = mover;
    }
  }

  // 4. Hornear: en cada cuadro corregido, la mano y la muñeca quedan ya donde se dibujan. Aquí (en el
  // tiempo del clip, no por cuadro dibujado) se lleva el punto de contacto a su lugar, se saca la mano
  // de las piezas de la cabeza, se acerca la muñeca al alcance del brazo y se pone el codo con
  // limitarMuneca, repitiendo hasta que la punta quede en su lugar. El clip guarda la mano girada con
  // su muñeca en la de los datos y `desplazamientos` (de la muñeca de los datos a la nueva): al dibujar
  // solo se suma, antes del codo, y las transiciones de la página mezclan poses que ya se ven bien.
  // Antes esto corría al dibujar: dependía del codo del cuadro dibujado anterior (los fps) y las
  // transiciones mezclaban el peso del contacto con poses sin corregir (el codo llegaba a 14 m/s).
  hornear(plan, clip, cuerpo, desplazamientos, marcosDe);
  return plan;
}

/** La mano anatómica ({puntos, palmares}) girada con q alrededor de `pivote`. */
function girarMano(mano, q, pivote) {
  return { ...mano, puntos: mano.puntos.map((x) => sumar(pivote, rotar(q, restar(x, pivote)))), palmares: mano.palmares.map((v) => rotar(q, v)) };
}

/** Giro que lleva el marco de la mano `a` (21 puntos) al de la mano `b`. */
function giroDeMano(a, b) {
  const [qa, qb] = [a, b].map((h) => cuaternionDeMarco(marcoMano(h)));
  return multiplicar(qb, [qa[0], -qa[1], -qa[2], -qa[3]]);
}

/**
 * Desplazamiento que deja la muñeca `w` a lo más a `fraccion` del alcance del brazo (hombro +
 * `alcance`): con la muñeca más lejos, codoNatural estira el antebrazo.
 */
export function acercarAlAlcance(w, hombro, alcance, fraccion = 0.98) {
  const d = restar(w, hombro);
  const largo = norma(d);
  return largo > fraccion * alcance ? escalar(d, (fraccion * alcance) / largo - 1) : [0, 0, 0];
}

/** El paso 4 de corregirClip (ver ahí). */
function hornear(plan, clip, cuerpo, desplazamientos, marcosDe) {
  const { mano: m, lado, fases, brazo: br } = plan;
  const n = clip.length;
  const radios = radiosDeMuestras(cuerpo.palma);
  const tocando = fases.filter((f) => esContacto(f.entrada) || f.entrada.ritmo === "clip");
  // El codo sigue al del cuadro anterior del clip (no al del dibujado), deslizándose lo mismo que en
  // la página a 60 cuadros/s: `pasos` veces MAX_PASO_CODO por cuadro del clip.
  const pasos = Math.max(1, Math.round(60 / cuerpo.fps));
  let alfa = null;
  const codos = new Array(n).fill(null); // N18: el codo con que quedó cada cuadro (colision.js parte de él)
  for (let i = 0; i < n; i++) {
    const c = clip[i];
    if (!c.manos[m]) { alfa = null; continue; }
    const corregido = fases.some((f) => f.pesos[i] > 0) || desplazamientos[i];
    const [hombro, codoDatos, munecaDatos] = [br.hombro, br.codo, br.muneca].map((j) => c.cuerpo[j]);
    // N18: los largos fijos con que se dibuja (cuerpo.codo.largos), si los hay; si no, los de los datos
    const largos = cuerpo.codo?.largos?.[lado] ?? { brazo: norma(restar(codoDatos, hombro)), antebrazo: norma(restar(munecaDatos, codoDatos)) };
    const alfaPrevio = alfa;
    // N18: cuánto valen los topes de la mano; el del giro solo se quita al tocar (al apuntar en el aire,
    // girar la mano sobre su eje casi no mueve el índice).
    const pesoTopes = 1 - Math.max(0, ...fases.map((g) => g.pesos[i]));
    const pesoGiro = 1 - Math.max(0, ...fases.filter((g) => !esApuntar(g.entrada)).map((g) => g.pesos[i]));
    const codoDe = (mano) => {
      let elegido = { alfa: alfaPrevio };
      for (let k = 0; k < pasos; k++) {
        elegido = codoNatural({
          hombro, muneca: mano.puntos[0], ejeMano: unitario(restar(mano.puntos[9], mano.puntos[0])), ...largos,
          polo: cuerpo.codo.polo[lado], alfaAnterior: elegido.alfa, torso: cuerpo.codo.torso,
          // N18: como al dibujar, el codo se acomoda antes que torcer la mano más allá de sus topes
          excesoDeMano: OPCIONES_MANO.activo && (pesoTopes > 0 || pesoGiro > 0) ? excesoDeMano(mano.puntos, hombro, mano.puntos[0], lado === "der", c.guias?.[m] ?? null, topesConPeso(pesoTopes, pesoGiro)) : null,
        });
      }
      return elegido;
    };
    const datos = anatomizar(c.manos[m], { derecha: lado === "der", palma: cuerpo.palma });
    if (!corregido) {
      if (cuerpo.codo) ({ alfa, codo: codos[i] } = codoDe(datos));
      continue;
    }
    const marcos = marcosDe(c);
    const piezas = OPCIONES_SENALAR.piezas ? piezasEnMundo(marcos.cabeza) : null;
    const trasladar = (mano, d) => ({ ...mano, puntos: mano.puntos.map((q) => sumar(q, d)) });
    let mano = desplazamientos[i] ? trasladar(datos, desplazamientos[i]) : datos;
    const f = tocando.reduce((mejor, g) => (!mejor || g.pesos[i] > mejor.pesos[i] ? g : mejor), null);
    let meta = null;
    if (f && f.pesos[i] > 0) {
      let objetivo = objetivoDeContacto(f.entrada, marcos, cuerpo.palma, f.avance[i]);
      if (f.desvio?.[i]) objetivo = sumar(objetivo, f.desvio[i]); // palmadita: el ir y venir de los datos
      meta = mezclar(puntoDeContacto(mano.puntos, f.entrada.con), objetivo, f.pesos[i]);
    }
    // Al tocar, lo que limitarMuneca gira la mano se hace a medias y sobre el punto de contacto (no sobre
    // la muñeca): así la punta no se sale de su lugar. El codo cambia con la muñeca y a veces (NOSOTROS al
    // empezar el arco) ningún codo deja la muñeca doblada menos de MUNECA_MAXIMA: entonces se queda la
    // vuelta con menos exceso, y lo que falta lo gira limitarMuneca al dibujar.
    let mejor = null;
    for (let vuelta = 0; vuelta < 24; vuelta++) {
      if (meta) mano = trasladar(mano, restar(meta, puntoDeContacto(mano.puntos, f.entrada.con)));
      if (piezas) mano = trasladar(mano, fueraDePiezas(mano.puntos, piezas, radios, marcos.cabeza.centro));
      mano = trasladar(mano, fueraDelTorso(mano.puntos, marcos.torso, radios));
      mano = trasladar(mano, acercarAlAlcance(mano.puntos[0], hombro, largos.brazo + largos.antebrazo));
      if (!cuerpo.codo) break;
      const elegido = codoDe(mano);
      // N18: con los topes humanos por dirección (limites.js), los mismos que al dibujar.
      // Donde la tabla pesa, el cono de antes (como al dibujar): la tabla decide ahí la orientación (y al
      // tocar, también el giro).
      const limitada = OPCIONES_MANO.activo
        ? limitarMano(mano, { hombro, codo: elegido.codo, muneca: mano.puntos[0], derecha: lado === "der", guia: c.guias?.[m] ?? null, peso: pesoTopes, pesoGiro })
        : limitarMuneca(mano, elegido.codo, mano.puntos[0]);
      if (!meta) { [mano, alfa, codos[i]] = [limitada, elegido.alfa, elegido.codo]; break; }
      const q = giroDeMano(mano.puntos, limitada.puntos);
      const exceso = anguloDeGiro(q) + norma(restar(meta, puntoDeContacto(mano.puntos, f.entrada.con))) / 0.1; // la punta, en radianes a 10 cm
      if (!mejor || exceso < mejor.exceso) mejor = { exceso, mano, alfa: elegido.alfa, codo: elegido.codo };
      if (exceso < grados(0.3)) break;
      mano = girarMano(mano, fraccionDeGiro(q, 0.6), puntoDeContacto(mano.puntos, f.entrada.con));
    }
    if (mejor) [mano, alfa, codos[i]] = [mejor.mano, mejor.alfa, mejor.codo];
    // La mano de los datos con el mismo giro, su muñeca en la de los datos, y lo que se mueve la muñeca.
    const q = giroDeMano(datos.puntos, mano.puntos);
    const crudo = c.manos[m];
    c.manos[m] = crudo.map((x) => sumar(munecaDatos, rotar(q, restar(x, crudo[0]))));
    desplazamientos[i] = restar(mano.puntos[0], munecaDatos);
  }
  clip.forEach((pose, i) => {
    pose.codosTabla = [null, null];
    pose.codosTabla[m] = codos[i];
    if (!desplazamientos.some(Boolean)) return;
    pose.desplazamientos = [null, null];
    pose.desplazamientos[m] = desplazamientos[i];
  });
}
