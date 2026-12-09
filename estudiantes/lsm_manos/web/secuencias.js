// De los puntos crudos de una seña a la entrada de la GRU: T cuadros × D números.
// Hace exactamente lo mismo que src/lsm/palabras/secuencias.py (ver su docstring);
// tests/web/secuencias.test.mjs compara los dos.
//
// Un cuadro es { cuerpo: 33 [x, y, z, vis] o null, manos: [mano0, mano1] }, donde
// mano0 es la del brazo izquierdo de la persona y cada mano es 21 [x, y, z] o null.
// Con la búsqueda en recortes (camara.js) trae además manosRecortes: las mismas manos
// más las que se hallaron en recortes (extraer.py --recortes).

import { normalizar } from "./features.js";

export const T = 16;
const HOMBRO_IZQ = 11;
const HOMBRO_DER = 12;
const MUNECA_IZQ = 15;
const MUNECA_DER = 16;
export const POR_MANO = 2 + 60 + 1;
export const D = 2 * POR_MANO;
const HUECO_MAXIMO = 3;

function mediana(valores) {
  const v = [...valores].sort((a, b) => a - b);
  const m = v.length >> 1;
  return v.length % 2 ? v[m] : (v[m - 1] + v[m]) / 2;
}

function corregirAspecto(cuadros, aspecto) {
  return cuadros.map(({ cuerpo, manos }) => ({
    cuerpo: cuerpo && cuerpo.map(([x, y, z, v]) => [x * aspecto, y, z, v]),
    manos: manos.map((m) => m && m.map(([x, y, z]) => [x * aspecto, y, z * aspecto])),
  }));
}

const PALMA_POR_HOMBRO = 0.24;
const HOMBROS_PLAUSIBLES = [0.6, 1.6];

function escalaDePalmas(cuadros) {
  const palmas = cuadros.flatMap(({ manos }) => manos.filter(Boolean).map((m) => Math.hypot(m[9][0] - m[0][0], m[9][1] - m[0][1])));
  return palmas.length ? Math.max(mediana(palmas) / PALMA_POR_HOMBRO, 1e-3) : null;
}

function centroDeHombros(cuadros, escala) {
  const medios = [];
  for (const { cuerpo } of cuadros) {
    if (!cuerpo) continue;
    const [a, b] = [cuerpo[HOMBRO_IZQ], cuerpo[HOMBRO_DER]];
    const ancho = Math.hypot(a[0] - b[0], a[1] - b[1]);
    if (Number.isFinite(ancho) && ancho >= HOMBROS_PLAUSIBLES[0] * escala && ancho <= HOMBROS_PLAUSIBLES[1] * escala) {
      medios.push([(a[0] + b[0]) / 2, (a[1] + b[1]) / 2]);
    }
  }
  return medios.length ? [mediana(medios.map((m) => m[0])), mediana(medios.map((m) => m[1]))] : null;
}

// Supuesto burdo, igual que en Python: los hombros quedan 1.5 anchos arriba de la muñeca más baja.
function centroSinCuerpo(cuadros, escala) {
  const munecas = cuadros.flatMap(({ manos }) => manos.filter(Boolean).map((m) => m[0]));
  if (!munecas.length) return [0.5, 0.5];
  return [mediana(munecas.map((p) => p[0])), Math.max(...munecas.map((p) => p[1])) - 1.5 * escala];
}

function marcoDelCuerpo(cuadros, centroRespaldo = null) {
  const escala = escalaDePalmas(cuadros) ?? 1;
  const hombros = centroDeHombros(cuadros, escala);
  const centro = hombros ?? centroRespaldo ?? centroSinCuerpo(cuadros, escala);
  return { centro, escala, hombros };
}

/**
 * Marco de cuadros crudos (sin corregir la proporción): para el video en vivo. `hombros` es el
 * centro medido en hombros creíbles, o null si `centro` es el respaldo o una estimación.
 */
// Sin hombros creíbles el centro sale de suponer que la muñeca más baja está en reposo: si la
// única mano visible es la que se levantó, la seña nunca «sube». Pasa al sentarse muy cerca.
// Sin ninguna mano a la vista la escala no se puede medir y los hombros nunca resultan creíbles:
// eso es normal en reposo con las manos fuera de cuadro y no amerita aviso.
export function faltanHombros(cuadros, marco) {
  return !marco.hombros && cuadros.some(({ manos }) => manos.some(Boolean));
}

export const AVISO_SIN_HOMBROS = "No veo bien tus hombros: aléjate hasta que se vean de la cintura "
  + "para arriba, con las manos abajo dentro del cuadro.";

export function marcoEnVivo(cuadros, aspecto, centroRespaldo = null) {
  return marcoDelCuerpo(corregirAspecto(cuadros, aspecto), centroRespaldo);
}

/** Reasigna las manos a los brazos por continuidad (paso 3 en secuencias.py). */
export function seguirManos(cuadros, { centro, escala }) {
  const ultima = [[centro[0] + 0.8 * escala, centro[1] + 1.6 * escala], [centro[0] - 0.8 * escala, centro[1] + 1.6 * escala]];
  const dist = (m, p) => Math.hypot(m[0][0] - p[0], m[0][1] - p[1]);
  return cuadros.map(({ cuerpo, manos }) => {
    const vistas = manos.filter(Boolean);
    let nuevas = [null, null];
    if (vistas.length === 2) {
      const directo = dist(vistas[0], ultima[0]) + dist(vistas[1], ultima[1]);
      const cruzado = dist(vistas[1], ultima[0]) + dist(vistas[0], ultima[1]);
      nuevas = directo <= cruzado ? [vistas[0], vistas[1]] : [vistas[1], vistas[0]];
    } else if (vistas.length === 1) {
      const brazo = dist(vistas[0], ultima[1]) < dist(vistas[0], ultima[0]) ? 1 : 0;
      nuevas[brazo] = vistas[0];
    }
    nuevas.forEach((m, brazo) => { if (m) ultima[brazo] = [m[0][0], m[0][1]]; });
    return { cuerpo, manos: nuevas };
  });
}

// N14: cómo se decide qué mano es de qué brazo (asignar_manos en secuencias.py). "continuidad" es
// lo de siempre (seguirManos); "hibrida" usa la pose si la seña tiene hombros plausibles. Tiene que
// coincidir con el modelo: no se cambia sin reentrenar.
export const ASIGNACION = "continuidad";
const AJENA_FACTOR = 2.0; // la muñeca de la pose del propio brazo queda más de 2 veces más lejos que la del otro…
const AJENA_MINIMO = 0.4; // …y a más de 0.4 anchos de hombro de la mano

/**
 * Las manos puestas en el brazo que no les toca según la pose (su muñeca queda mucho más cerca de
 * la muñeca del OTRO brazo) se quitan: son la copia de una mano detectada dos veces, que
 * asignarManos (manos.js) mandó al brazo libre. Dos manos juntas de verdad tienen cerca las dos
 * muñecas de la pose y se quedan. Igual que sin_mano_ajena en secuencias.py.
 */
export function sinManoAjena(cuadros, escala) {
  return cuadros.map(({ cuerpo, manos }) => {
    if (!cuerpo) return { cuerpo, manos };
    const munecas = [cuerpo[MUNECA_IZQ], cuerpo[MUNECA_DER]];
    const dist = (m, p) => Math.hypot(m[0][0] - p[0], m[0][1] - p[1]);
    return {
      cuerpo,
      manos: manos.map((m, brazo) => {
        if (!m) return m;
        const propia = dist(m, munecas[brazo]);
        const ajena = dist(m, munecas[1 - brazo]);
        return propia > AJENA_FACTOR * ajena && propia > AJENA_MINIMO * escala ? null : m;
      }),
    };
  });
}

/** Cada mano a su brazo según `asignacion` (paso 3 en secuencias.py); sin ella, ASIGNACION. */
export function repartirManos(cuadros, marco, asignacion = null) {
  const modo = asignacion || ASIGNACION; // como `asignacion or ASIGNACION` en Python
  if (modo === "hibrida" && marco.hombros) return sinManoAjena(cuadros, marco.escala);
  if (modo !== "continuidad" && modo !== "hibrida") throw new Error(`asignación desconocida: ${modo}`);
  return seguirManos(cuadros, marco);
}

function movimiento(cuadros, i) {
  const m = cuadros.map((c) => c.manos[i]).filter(Boolean).map((p) => p[0]);
  if (m.length < 2) return m.length * 1e-3;
  let recorrido = 0;
  for (let k = 1; k < m.length; k++) recorrido += Math.hypot(m[k][0] - m[k - 1][0], m[k][1] - m[k - 1][1]);
  return recorrido + (m.length / cuadros.length) * 1e-3;
}

/** 0 (brazo izquierdo) o 1 (derecho): la mano que más se mueve en la seña. */
export function manoQueMasSeMueve(cuadros) {
  return movimiento(cuadros, 1) >= movimiento(cuadros, 0) ? 1 : 0;
}

function rellenarHuecos(filas, presente) {
  const idx = presente.flatMap((p, i) => (p ? [i] : []));
  for (let k = 0; k + 1 < idx.length; k++) {
    const a = idx[k];
    const b = idx[k + 1];
    if (b - a > 1 && b - a <= HUECO_MAXIMO + 1) {
      for (let i = a + 1; i < b; i++) {
        const t = (i - a) / (b - a);
        filas[i] = filas[a].map((v, j) => v + t * (filas[b][j] - v));
        presente[i] = true;
      }
    }
  }
}

/** { x: F filas de D números, dominante }, sin remuestrear. */
export function cuadrosAEntrada(cuadrosCrudos, aspecto, dominante = null, centroRespaldo = null, asignacion = null) {
  const corregidos = corregirAspecto(cuadrosCrudos, aspecto);
  const marco = marcoDelCuerpo(corregidos, centroRespaldo);
  const { centro, escala } = marco;
  const cuadros = repartirManos(corregidos, marco, asignacion);
  const dom = dominante ?? manoQueMasSeMueve(cuadros);
  const espejo = dom === 0;
  const F = cuadros.length;
  const x = Array.from({ length: F }, () => new Array(D).fill(0));
  [dom, 1 - dom].forEach((brazo, posicion) => {
    const presente = cuadros.map((c) => Boolean(c.manos[brazo]));
    const filas = cuadros.map((c) => {
      const mano = c.manos[brazo];
      if (!mano) return new Array(POR_MANO).fill(0);
      const muneca = [(mano[0][0] - centro[0]) / escala, (mano[0][1] - centro[1]) / escala];
      if (espejo) muneca[0] *= -1;
      // Misma entrada que la red de letras (ver el comentario en secuencias.py).
      const forma = normalizar(mano, brazo === 1).slice(1).flat();
      return [...muneca, ...forma, 1];
    });
    rellenarHuecos(filas, presente);
    filas.forEach((fila, i) => {
      if (presente[i]) x[i].splice(posicion * POR_MANO, POR_MANO, ...fila);
    });
  });
  return { x, dominante: dom };
}

/** F filas → t filas por interpolación lineal en el tiempo (como np.interp). */
export function remuestrear(x, t = T) {
  if (x.length === 1) return Array.from({ length: t }, () => x[0].slice());
  const F = x.length;
  return Array.from({ length: t }, (_, k) => {
    const pos = (k / (t - 1)) * (F - 1);
    const i = Math.min(Math.floor(pos), F - 2);
    const f = pos - i;
    return x[i].map((v, j) => v + f * (x[i + 1][j] - v));
  });
}

export function secuencia(cuadros, aspecto, dominante = null, t = T, centroRespaldo = null, asignacion = null) {
  return remuestrear(cuadrosAEntrada(cuadros, aspecto, dominante, centroRespaldo, asignacion).x, t);
}

const PALMA_PLAUSIBLE = [0.5, 1.6];
const palma = (m) => Math.hypot(m[9][0] - m[0][0], m[9][1] - m[0][1]);

/**
 * Las manos de la extracción «filtrada» (conjunto.filtrada en Python): las de la normal
 * más las que solo hallaron los recortes con palma entre 0.5 y 1.6 veces la mediana de
 * las palmas de la normal en la seña (coordenadas de imagen, sin corregir la proporción).
 */
export function manosFiltradas(manos, manosRecortes) {
  const palmas = manos.flatMap((cuadro) => cuadro.filter(Boolean).map(palma));
  if (!palmas.length) return manos.map((cuadro) => cuadro.slice());
  const referencia = mediana(palmas);
  return manos.map((cuadro, f) => cuadro.map((mano, i) => {
    const extra = manosRecortes[f][i];
    if (mano || !extra) return mano;
    const razon = palma(extra) / referencia;
    return razon >= PALMA_PLAUSIBLE[0] && razon <= PALMA_PLAUSIBLE[1] ? extra : null;
  }));
}

/**
 * Las tres extracciones de una seña en vivo (normal, recortes, filtrada; las del
 * entrenamiento), como listas de cuadros. Sin manosRecortes, las tres son la normal.
 */
export function extraccionesDeSena(cuadros) {
  const manos = cuadros.map((c) => c.manos);
  const recortes = cuadros.map((c) => c.manosRecortes ?? c.manos);
  const filtradas = manosFiltradas(manos, recortes);
  return [manos, recortes, filtradas].map((m) => cuadros.map((c, f) => ({ cuerpo: c.cuerpo, manos: m[f] })));
}

const DEDOS = [[0, 1, 2, 3, 4], [0, 5, 6, 7, 8], [0, 9, 10, 11, 12], [0, 13, 14, 15, 16], [0, 17, 18, 19, 20]];
const PUNTAS = [4, 8, 12, 16, 20];

/** 30 números de una mano (ver geometria_de_mano en secuencias.py): ángulos de flexión y distancias. */
function geometriaDeMano(forma, presencia) {
  const P = [[0, 0, 0]];
  for (let i = 0; i < 60; i += 3) P.push(forma.slice(i, i + 3));
  const resta = (a, b) => a.map((v, k) => v - b[k]);
  const norma = (v) => Math.hypot(...v);
  const angulos = DEDOS.flatMap((dedo) => [1, 2, 3].map((k) => {
    const u = resta(P[dedo[k - 1]], P[dedo[k]]);
    const v = resta(P[dedo[k + 1]], P[dedo[k]]);
    const coseno = u.reduce((s, ui, j) => s + ui * v[j], 0) / (norma(u) * norma(v) + 1e-6);
    return Math.acos(Math.min(1, Math.max(-1, coseno)));
  }));
  const entrePuntas = PUNTAS.flatMap((i, a) => PUNTAS.slice(a + 1).map((j) => norma(resta(P[i], P[j]))));
  const aMuneca = PUNTAS.map((i) => norma(P[i]));
  return [...angulos, ...entrePuntas, ...aMuneca].map((v) => v * presencia);
}

/** Cada fila de D números más la geometría de las dos manos (con_geometria en secuencias.py). */
export function conGeometria(x) {
  return x.map((fila) => [
    ...fila,
    ...[0, POR_MANO].flatMap((b) => geometriaDeMano(fila.slice(b + 2, b + 62), fila[b + 62])),
  ]);
}
