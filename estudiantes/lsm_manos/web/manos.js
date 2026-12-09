// Manos detectadas → brazos, y búsqueda de las que faltan en recortes, igual que extraer.py.
// Va aparte del traductor para que la página de grabación use la cámara sin cargar la red.

import { BAJAR } from "./segmentador.js";

const MUNECA_IZQ = 15;
const MUNECA_DER = 16;
const SEPARACION_MINIMA = 0.08; // entre muñecas, en fracción de la imagen: igual que extraer.py

const HOMBRO_IZQ = 11;
const HOMBRO_DER = 12;
const HOMBROS_VISIBLES = 0.5;
// Una mano de verdad tiene su muñeca junto a una muñeca del cuerpo; más lejos que esto (en
// anchos de hombro) de las dos, es un falso positivo, casi siempre la cara.
const LEJOS_DEL_CUERPO = 0.8;

/**
 * ¿Está esta mano en algún brazo? El detector usa un umbral de 0.1 (el de extraer.py,
 * pensado para las fotos borrosas de UAEMex) y con una webcam a veces toma la cara por mano.
 * Solo se juzga con hombros visibles y al menos una muñeca del cuerpo visible: si no, no hay
 * con qué comparar y la mano se queda (así las fotos de UAEMex, con cuerpo casi nunca
 * detectado, no cambian). Es un filtro solo de la página: extraer.py no lo tiene.
 * `aspecto` (ancho/alto) pasa x a las mismas unidades que y antes de medir.
 */
export function enAlgunBrazo(mano, cuerpo, aspecto = 1) {
  if (!cuerpo || cuerpo[HOMBRO_IZQ][3] < HOMBROS_VISIBLES || cuerpo[HOMBRO_DER][3] < HOMBROS_VISIBLES) return true;
  const munecas = [MUNECA_IZQ, MUNECA_DER].filter((k) => cuerpo[k][3] >= HOMBROS_VISIBLES);
  if (!munecas.length) return true;
  const distancia = (a, b) => Math.hypot((a[0] - b[0]) * aspecto, a[1] - b[1]);
  const ancho = distancia(cuerpo[HOMBRO_IZQ], cuerpo[HOMBRO_DER]);
  return Math.min(...munecas.map((k) => distancia(mano[0], cuerpo[k]))) <= LEJOS_DEL_CUERPO * ancho;
}

/** Las manos que están en algún brazo (ver enAlgunBrazo). */
export function sinManosFantasma(manos, cuerpo, aspecto = 1) {
  return manos.filter((m) => enAlgunBrazo(m, cuerpo, aspecto));
}

/** Mano 0 = brazo izquierdo de la persona; igual que lado_de_mano en extraer.py. */
export function asignarManos(manosDetectadas, cuerpo) {
  const manos = [null, null];
  for (const mano of manosDetectadas) {
    const libres = [0, 1].filter((i) => !manos[i]);
    let orden;
    if (cuerpo) {
      const d = [MUNECA_IZQ, MUNECA_DER].map((k) => Math.hypot(mano[0][0] - cuerpo[k][0], mano[0][1] - cuerpo[k][1]));
      orden = d[0] <= d[1] ? [0, 1] : [1, 0];
    } else {
      orden = mano[0][0] > 0.5 ? [0, 1] : [1, 0];
    }
    const lado = orden.find((i) => libres.includes(i)) ?? orden[0];
    manos[lado] = mano;
  }
  return manos;
}

/**
 * Manos nuevas (hasta completar dos) en 6 recortes cuadrados de 2/3 del alto, igual que
 * manos_en_recortes en extraer.py. detectar(x0, y0, lado) corre el detector en el recorte
 * y devuelve sus manos en coordenadas del recorte; aquí se pasan a la imagen completa y se
 * ignora la que cae a menos de SEPARACION_MINIMA de una ya hallada (`ya`).
 */
export function manosEnRecortes(detectar, ancho, alto, ya, esMano = () => true) {
  const lado = Math.floor((2 * alto) / 3);
  const nuevas = [];
  for (const x0 of [0, Math.floor((ancho - lado) / 2), ancho - lado]) {
    for (const y0 of [0, alto - lado]) {
      for (const mano of detectar(x0, y0, lado)) {
        const m = mano.map(([x, y, z]) => [(x * lado + x0) / ancho, (y * lado + y0) / alto, (z * lado) / ancho]);
        const vistas = [...ya, ...nuevas];
        const lejos = vistas.every((v) => Math.hypot(m[0][0] - v[0][0], m[0][1] - v[0][1]) > SEPARACION_MINIMA);
        // esMano se revisa antes de ocupar un lugar: un falso positivo (la cara, en el recorte de
        // arriba) no debe quitarle el lugar a la mano real de otro recorte.
        if (vistas.length < 2 && lejos && esMano(m)) nuevas.push(m);
      }
    }
  }
  return nuevas;
}

const VISIBILIDAD_MINIMA = 0.5;

/**
 * ¿Vale la pena buscar en recortes? Solo si a un brazo le falta su mano y el detector de
 * cuerpo ve esa muñeca dentro de la imagen (sin cuerpo, siempre). En UAEMex se buscaba en
 * toda foto con menos de dos manos; en vivo eso costaría 6 detecciones más en casi todos los
 * cuadros de reposo (manos abajo, fuera de cuadro), donde los recortes no tienen qué hallar.
 */
export function faltaManoVisible(manos, cuerpo) {
  if (!cuerpo) return manos.some((m) => !m);
  return [MUNECA_IZQ, MUNECA_DER].some((k, brazo) => {
    const [x, y, , visibilidad] = cuerpo[k];
    return !manos[brazo] && visibilidad >= VISIBILIDAD_MINIMA && x >= 0 && x <= 1 && y >= 0 && y <= 1;
  });
}

/** Regla anterior a B7: busca siempre que falta una mano cuya muñeca es visible. */
export function decisionRecortesAnterior(cuadro) {
  const buscar = faltaManoVisible(cuadro.manos, cuadro.cuerpo);
  return { buscar, motivo: buscar ? "mano-visible-faltante" : "manos-completas" };
}

/** Evita los seis recortes de un cuadro en reposo solo si los cuatro puntos del
 * cuerpo necesarios son fiables. Sin cuerpo o durante una seña conserva la
 * búsqueda anterior para no perder una mano al empezar a señar. */
export function decisionRecortes(cuadro, enSena, aspecto) {
  if (!faltaManoVisible(cuadro.manos, cuadro.cuerpo)) return { buscar: false, motivo: "manos-completas" };
  const c = cuadro.cuerpo;
  if (!c) return { buscar: true, motivo: "sin-cuerpo" };
  if (enSena) return { buscar: true, motivo: "sena-activa" };
  const faltantes = [0, 1].filter((brazo) => !cuadro.manos[brazo]);
  const puntos = [11, 12, ...faltantes.map((brazo) => brazo === 0 ? MUNECA_IZQ : MUNECA_DER)].map((i) => c[i]);
  if (puntos.some((p) => !p || p[3] < VISIBILIDAD_MINIMA || !p.slice(0, 2).every(Number.isFinite))) {
    return { buscar: true, motivo: "cuerpo-no-fiable" };
  }
  const escala = Math.hypot((c[11][0] - c[12][0]) * aspecto, c[11][1] - c[12][1]);
  if (escala < 0.08 || escala > 0.6) return { buscar: true, motivo: "escala-no-fiable" };
  const hombrosY = (c[11][1] + c[12][1]) / 2;
  const levantada = faltantes.some((brazo) => {
    const muneca = c[brazo === 0 ? MUNECA_IZQ : MUNECA_DER];
    return (muneca[1] - hombrosY) / escala < BAJAR;
  });
  return levantada ? { buscar: true, motivo: "mano-a-la-altura-de-la-sena" }
    : { buscar: false, motivo: "mano-en-reposo" };
}

export function buscarRecortes(cuadro, enSena, aspecto) {
  return decisionRecortes(cuadro, enSena, aspecto).buscar;
}
