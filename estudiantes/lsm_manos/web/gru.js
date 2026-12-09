// Pase hacia adelante del modelo de palabras que exporta lsm.palabras.exportar: las
// GRU de src/redneuronal/recurrente.py, las TCN de src/redneuronal/convolucional.py
// y la cabeza lineal de modelos.py, con las mismas ecuaciones (ver los docstrings en
// Python).

import { conGeometria } from "./secuencias.js";

function matVec(M, v) {
  return M.map((fila) => fila.reduce((s, w, j) => s + w * v[j], 0));
}

const sigma = (x) => 0.5 * (1 + Math.tanh(0.5 * x));

const FORMATO_COMPACTO = "float16";

/** Un float16 (sus 16 bits) como número; es exacto en un double. */
function deMitad(bits) {
  const signo = bits & 0x8000 ? -1 : 1;
  const exponente = (bits >> 10) & 0x1f;
  const fraccion = bits & 0x3ff;
  if (exponente === 0) return signo * fraccion * 2 ** -24;
  if (exponente === 0x1f) return fraccion ? NaN : signo * Infinity;
  return signo * (1 + fraccion / 1024) * 2 ** (exponente - 15);
}

/** {forma: [f, c], float16: base64 little-endian, fila tras fila} → f filas de c números. */
function descompactarMatriz({ forma: [filas, columnas], float16 }) {
  const bytes = Uint8Array.from(atob(float16), (letra) => letra.charCodeAt(0));
  if (bytes.length !== filas * columnas * 2) throw new Error("matriz float16 truncada");
  const datos = new DataView(bytes.buffer);
  return Array.from({ length: filas }, (_, i) =>
    Array.from({ length: columnas }, (_, j) => deMitad(datos.getUint16(2 * (i * columnas + j), true))));
}

/**
 * palabras.json con los pesos compactos (`pesos: "float16"`, ver docs/FORMATOS.md y
 * lsm/palabras/pagina.py) → el mismo modelo con cada matriz como filas de números, que es
 * lo que leen el pase hacia adelante y la adaptación. Un modelo en listas queda igual.
 */
export function descompactar(modelo) {
  if (modelo.pesos === undefined) return modelo;
  if (modelo.pesos !== FORMATO_COMPACTO) throw new Error(`palabras.json: formato de pesos desconocido «${modelo.pesos}»`);
  const params = (p) => Object.fromEntries(Object.entries(p).map(([k, v]) => [k, Array.isArray(v) ? v : descompactarMatriz(v)]));
  const red = (r) => ({ ...r, params: params(r.params) });
  const { pesos, ...resto } = modelo;
  return { ...resto, grus: resto.grus.map(red), tcns: (resto.tcns ?? []).map(red), params: params(resto.params) };
}

export function softmax(z) {
  const max = Math.max(...z);
  const e = z.map((v) => Math.exp(v - max));
  const suma = e.reduce((a, b) => a + b, 0);
  return e.map((v) => v / suma);
}

/** Estados h_1..h_T de una GRU (sin la capa de salida) sobre filas ya listas para la red. */
function estadosGRU(p, { media, desv }, x) {
  const n = p.U_z.length;
  let h = new Array(n).fill(0);
  const estados = [];
  for (const fila of x) {
    const xt = fila.map((v, j) => (v - media[j]) / desv[j]);
    const pre = (g) => matVec(p[`W_${g}`], xt).map((v, i) => v + p[`b_${g}`][i]);
    const uz = matVec(p.U_z, h);
    const ur = matVec(p.U_r, h);
    const z = pre("z").map((v, i) => sigma(v + uz[i]));
    const r = pre("r").map((v, i) => sigma(v + ur[i]));
    const uh = matVec(p.U_h, h.map((v, i) => r[i] * v));
    const c = pre("h").map((v, i) => Math.tanh(v + uh[i]));
    h = h.map((v, i) => (1 - z[i]) * v + z[i] * c[i]);
    estados.push(h);
  }
  return estados;
}

const DILATACIONES = [1, 2, 4];

/**
 * Resumen [media_t h; max_t h] de una TCN (convolucional.resumen en Python) sobre filas ya
 * listas para la red: por capa, A[t] = Σ_j W_j h[t + (j − 1)·dil] + b con ceros fuera de la
 * seña, h = ReLU(A), y desde la segunda capa se suma la entrada (residual).
 */
function resumenTCN(p, { media, desv }, x) {
  let H = x.map((fila) => fila.map((v, j) => (v - media[j]) / desv[j]));
  const T = H.length;
  DILATACIONES.forEach((dil, i) => {
    const W = [0, 1, 2].map((j) => p[`c${i}.W${j}`]);
    const S = H.map((_, t) => {
      const a = p[`c${i}.b`].slice();
      W.forEach((Wj, j) => {
        const s = t + (j - 1) * dil;
        if (s < 0 || s >= T) return;
        matVec(Wj, H[s]).forEach((v, k) => { a[k] += v; });
      });
      return a.map((v) => Math.max(v, 0));
    });
    H = i === 0 ? S : H.map((h, t) => h.map((v, k) => v + S[t][k]));
  });
  const n = H[0].length;
  const media_ = Array.from({ length: n }, (_, k) => H.reduce((s, h) => s + h[k], 0) / T);
  const maximo = Array.from({ length: n }, (_, k) => Math.max(...H.map((h) => h[k])));
  return [...media_, ...maximo];
}

/** Media, desviación, mínimo, máximo y medias por tramos de cada columna (resumen_temporal en modelos.py). */
export function resumenTemporal(x, tramos = []) {
  const T = x.length;
  const columna = (j, a = 0, b = T) => x.slice(a, b).map((fila) => fila[j]);
  const media = (v) => v.reduce((s, a) => s + a, 0) / v.length;
  const columnas = x[0].map((_, j) => columna(j));
  const partes = [
    columnas.map(media),
    columnas.map((v) => { const m = media(v); return Math.sqrt(media(v.map((a) => (a - m) ** 2))); }),
    columnas.map((v) => Math.min(...v)),
    columnas.map((v) => Math.max(...v)),
  ];
  for (const m of tramos) {
    // Mismos cortes que np.linspace(0, T, m + 1).astype(int).
    const cortes = Array.from({ length: m + 1 }, (_, k) => (k === m ? T : Math.floor(k * (T / m))));
    for (let k = 0; k < m; k++) partes.push(columnas.map((_, j) => media(columna(j, cortes[k], cortes[k + 1]))));
  }
  return partes.flat();
}

/**
 * La entrada de la capa de salida para una seña: los resúmenes [h_T; h̄] de las GRU, los
 * [media; máximo] de las TCN y el resumen estandarizado de la cabeza lineal, en ese orden
 * (el de los bloques de V). Devuelve { resumen, estados } con los estados de la primera GRU.
 */
function resumenDe(modelo, x) {
  const xGeometria = conGeometria(x);
  const lee = (red) => {
    const entrada = red.geometria ? xGeometria : x;
    return red.invertir ? [...entrada].reverse() : entrada;
  };
  const resumen = [];
  let estadosDibujo = null;
  for (const gru of modelo.grus) {
    const estados = estadosGRU(gru.params, gru.estandar, lee(gru));
    estadosDibujo ??= estados;
    const h = estados[estados.length - 1];
    resumen.push(...h, ...h.map((_, i) => estados.reduce((s, e) => s + e[i], 0) / estados.length));
  }
  for (const tcn of modelo.tcns ?? []) resumen.push(...resumenTCN(tcn.params, tcn.estandar, lee(tcn)));
  if (modelo.lineal) {
    const { geometria, tramos, estandar } = modelo.lineal;
    const F = resumenTemporal(geometria ? xGeometria : x, tramos);
    resumen.push(...F.map((v, j) => (v - estandar.media[j]) / estandar.desv[j]));
  }
  return { resumen, estados: estadosDibujo };
}

/**
 * modelo (palabras.json, ver docs/FORMATOS.md): un ensamble de GRU (`grus`), TCN (`tcns`)
 * y, si hay, una cabeza lineal sobre el resumen temporal (`lineal`), con una sola capa de
 * salida params = { V, c } sobre sus resúmenes puestos uno tras otro.
 * x: T filas de D números (features crudas de secuencias.js, sin estandarizar).
 * Devuelve { probabilidades, estados, resumen }: estados h_1..h_T de la primera GRU
 * (para dibujar la red) y resumen, la entrada de la capa de salida (para adaptarla).
 */
export function adelanteGRU(modelo, x) {
  return adelanteExtracciones(modelo, [x]);
}

/**
 * Lo mismo con varias extracciones de la misma seña (modelo.extracciones; ver
 * conjunto.EXTRACCIONES en Python): Python promedia los logits de cada una, y como la
 * salida es lineal en el resumen, V·(media de los resúmenes) + c es exactamente eso.
 * El resumen promedio es también lo que adapta la página.
 */
export function adelanteExtracciones(modelo, xs) {
  const partes = xs.map((x) => resumenDe(modelo, x));
  const resumen = partes[0].resumen.map((_, j) => partes.reduce((s, r) => s + r.resumen[j], 0) / partes.length);
  // La temperatura τ (calibrada en el experimento P5) solo suaviza la confianza
  // que se muestra; no cambia cuál glosa gana.
  const p = modelo.params;
  return { probabilidades: salida(p.V, p.c, resumen, modelo.temperatura ?? 1), estados: partes[0].estados, resumen };
}

/** ŷ = softmax((V resumen + c) / τ). */
export function salida(V, c, resumen, tau = 1) {
  return softmax(matVec(V, resumen).map((v, k) => (v + c[k]) / tau));
}

/** Las k glosas más probables: [{ glosa, probabilidad }]. */
export function mejoresGlosas(modelo, probabilidades, k = 3) {
  return probabilidades
    .map((p, i) => ({ glosa: modelo.glosas[i], probabilidad: p }))
    .sort((a, b) => b.probabilidad - a.probabilidad)
    .slice(0, k);
}
