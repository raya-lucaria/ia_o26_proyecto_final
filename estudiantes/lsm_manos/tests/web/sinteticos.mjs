// Clips sintéticos para probar el avatar y la tabla para señalar (tests/web/senalar.test.mjs) y para
// la huella del avatar sin tabla (herramientas/huella_avatar.mjs). Cuerpo fijo, en metros, como en
// los datos (x a la izquierda de la persona, y arriba, z hacia la cámara). Solo usa cinematica.js y
// la geometría de senalar.js, así que sirve también con versiones viejas de avatar.js.
import { espejo, manoRelajada, norma, restar, sumar, unitario } from "../../web/cinematica.js";
import { marcoCabeza, marcoTorso, puntoDelCuerpo } from "../../web/senalar.js";

// Esqueleto fijo de animaciones.py (ESQUELETO), como en los datos.
export const ESQ = {
  0: [0, 0.21, 0.1], 2: [0.032, 0.235, 0.085], 5: [-0.032, 0.235, 0.085], 7: [0.075, 0.215, 0], 8: [-0.075, 0.215, 0],
  9: [0.025, 0.165, 0.085], 10: [-0.025, 0.165, 0.085], 11: [0.18, 0, 0], 12: [-0.18, 0, 0], 23: [0.13, -0.5, 0], 24: [-0.13, -0.5, 0],
};
const p = (mp) => ESQ[mp];
export const MARCOS = { cabeza: marcoCabeza(p), torso: marcoTorso(p) };
export const INDICES = [0, 2, 5, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 23, 24];
export const RELAJADA = manoRelajada(0.09);
// Índice estirado (las demás como la relajada): la «D» de los datos de letras.
export const UNO = RELAJADA.map((q, i) => {
  if (i < 6 || i > 8) return q;
  const largo = [0.4, 0.4 + 0.24, 0.4 + 0.24 + 0.18][i - 6] * 0.09;
  return sumar(RELAJADA[5], [0, largo, 0]);
});
// Índice muy doblado hacia la palma (como el del canal al apuntar a la cámara).
export const DOBLADO = RELAJADA.map((q, i) => (i >= 6 && i <= 8 ? sumar(RELAJADA[5], [[0, 0.03, 0.025], [0, 0.03, 0.045], [0, 0.015, 0.055]][i - 6]) : q));

const cruzar = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
/** Ejes [x, y, z] de una mano con los dedos hacia `dedos` y la palma hacia `palma` (x = y × z). */
export const ejes = (dedos, palma) => {
  const y = unitario(dedos);
  const z = unitario(restar(palma, y.map((v) => v * (y[0] * palma[0] + y[1] * palma[1] + y[2] * palma[2]))));
  return [cruzar(y, z), y, z];
};
/** La forma (en su marco: x al índice, y a los dedos, z a la palma) con esos ejes y la muñeca en `w`. */
export const colocar = (forma, [x, y, z], w) => forma.map((q) => sumar(w, sumar(sumar(x.map((v) => v * q[0]), y.map((v) => v * q[1])), z.map((v) => v * q[2]))));

/** Un cuadro: el brazo derecho con la muñeca en `w` y la mano dada; el izquierdo colgando (o con `izquierda`). */
export function cuadro(w, mano, izquierda = null) {
  const cuerpo = INDICES.map((mp) => ESQ[mp] ?? null);
  const poner = (mp, v) => { cuerpo[INDICES.indexOf(mp)] = v; };
  poner(14, sumar(sumar(ESQ[12], w).map((v) => v / 2), [-0.06, -0.12, -0.04]));
  poner(16, w);
  poner(13, [0.2, -0.28, 0]);
  poner(15, izquierda?.[0] ?? [0.21, -0.53, 0.04]);
  if (izquierda) poner(13, sumar(sumar(ESQ[11], izquierda[0]).map((v) => v / 2), [0.06, -0.12, -0.04]));
  return { cuerpo, manos: [izquierda, mano] };
}

const ABAJO = [-0.2, -0.45, 0.12];
/**
 * Un tramo de cuadros: la muñeca de `desde` a `hasta` en `cuadros` cuadros (sin repetir `desde`) con
 * la mano `forma` en `orientacion` (una función del cuadro, o fija).
 */
function tramo(desde, hasta, cuadros, forma, orientacion) {
  return Array.from({ length: cuadros }, (_, i) => {
    const t = (i + 1) / cuadros;
    const w = desde.map((v, k) => v + (hasta[k] - v) * t);
    return cuadro(w, colocar(forma, typeof orientacion === "function" ? orientacion(i) : orientacion, w));
  });
}
/** Clip que sube de abajo a `w` en `subir` cuadros, se queda `quieto` cuadros y (si `bajar`) baja en 5. */
export function clipQueSostiene(w, forma, orientacion, { quieto = 14, subir = 5, bajar = true, origen = "canal-B/prueba/0" } = {}) {
  const cuadros = [];
  const total = subir + quieto + (bajar ? 5 : 0);
  for (let i = 0; i < total; i++) {
    const t = i < subir ? i / subir : i < subir + quieto ? 1 : 1 - (i - subir - quieto + 1) / 5;
    const muneca = ABAJO.map((v, k) => v + (w[k] - v) * t);
    const ori = typeof orientacion === "function" ? orientacion(i) : orientacion;
    cuadros.push(cuadro(muneca, colocar(forma, ori, muneca)));
  }
  return { cuadros, origen };
}

export const OREJA = puntoDelCuerpo("oreja_der", MARCOS).punto;
export const NARIZ = puntoDelCuerpo("nariz", MARCOS).punto;
export const MENTON = puntoDelCuerpo("menton", MARCOS).punto;
export const PECHO = puntoDelCuerpo("pecho_centro", MARCOS).punto;
// OREJAS: el índice arriba, 12 cm delante de la oreja (la profundidad de MediaPipe), de frente sobre ella.
const munecaOrejas = sumar(OREJA, [0, -0.17, 0.12]);
// TU: la mano frente al pecho con el índice doblado y hacia un lado (como el canal).
const ejesTu = ejes([1, 0, 0], [0, 0, -1]);
// EL: la mano a la altura de la barbilla con el índice hacia arriba (la del canal sale así de alta).
export const ejesArriba = ejes([0, 1, 0], [0, 0, 1]);

function hacer() { // dos manos frente al pecho, que se mueven: no está en la tabla
  return {
    origen: "canal-B/prueba/hacer",
    cuadros: Array.from({ length: 20 }, (_, i) => {
      const s = Math.sin(i / 3);
      const [wd, wi] = [[-0.12, -0.22 + 0.05 * s, 0.3], [0.12, -0.22 - 0.05 * s, 0.3]];
      return cuadro(wd, colocar(RELAJADA, ejes([0, 1, 0], [0.3, 0, 1]), wd),
        colocar(RELAJADA, ejes([0, 1, 0], [-0.3, 0, 1]), wi).map((q) => [-q[0], q[1], q[2]]).map((q, j, m) => (j === 0 ? wi : sumar(wi, restar(q, m[0])))));
    }),
  };
}

/** NARIZ: sube frente a la nariz y se queda tocando hasta el último cuadro (la ventana llega al borde del clip). */
const nariz = () => clipQueSostiene(sumar(NARIZ, [0, -0.17, 0.1]), UNO, ejesArriba, { quieto: 12, bajar: false });

/** YO: empieza ya tocando el pecho (la ventana empieza en el primer cuadro) y baja. */
function yo() {
  const w = sumar(PECHO, [-0.07, -0.1, 0.17]);
  const orientacion = ejes(restar(sumar(PECHO, [0, 0, 0.06]), w), [0, -1, 0]);
  const cuadros = tramo(w, w, 13, UNO, orientacion);
  cuadros.push(...tramo(w, ABAJO, 5, UNO, orientacion));
  return { cuadros, origen: "canal-B/prueba/yo" };
}

/** ELLA: señala al lado (como EL), lleva la mano frente a la barbilla, la sostiene ahí y baja. */
function ella() {
  const lado = [-0.23, 0.11, 0.23];
  const barbilla = sumar(MENTON, [0, -0.16, 0.08]);
  const cuadros = [cuadro(ABAJO, colocar(UNO, ejesArriba, ABAJO)), ...tramo(ABAJO, lado, 4, UNO, ejesArriba)];
  cuadros.push(...tramo(lado, lado, 12, UNO, ejesArriba), ...tramo(lado, barbilla, 6, UNO, ejesArriba));
  cuadros.push(...tramo(barbilla, barbilla, 12, UNO, ejesArriba), ...tramo(barbilla, ABAJO, 5, UNO, ejesArriba));
  return { cuadros, origen: "canal-B/prueba/ella" };
}

/**
 * NOSOTROS: la muñeca cruza frente al pecho de derecha a izquierda con los dedos hacia adelante,
 * girando la mano como la foto de UAEMex (la tabla da el arco y la orientación; el clip, el tiempo).
 */
function nosotros() {
  const [der, izq] = [[-0.2, -0.12, 0.2], [0.05, -0.12, 0.22]];
  const girando = (i) => {
    const a = (2 * Math.PI * i) / 14;
    return ejes([0, 0, 1], [Math.sin(a), Math.cos(a), 0]);
  };
  const cuadros = [cuadro(ABAJO, colocar(UNO, girando(0), ABAJO)), ...tramo(ABAJO, der, 8, UNO, girando(0))];
  cuadros.push(...tramo(der, izq, 14, UNO, girando), ...tramo(izq, ABAJO, 8, UNO, girando(0)));
  return { cuadros, origen: "uaemex-09/09176 (filtrada)" };
}

/** Los datos sintéticos de las pruebas: glosas de la tabla, HACER (fuera de ella) y letras. */
export function datosSinteticos() {
  return {
    fps: 15, cuerpo_indices: INDICES,
    glosas: {
      OREJAS: clipQueSostiene(munecaOrejas, UNO, ejesArriba, { origen: "canal-B/prueba/orejas" }),
      TU: clipQueSostiene([-0.2, -0.08, 0.3], DOBLADO, ejesTu, { origen: "canal-B/prueba/tu" }),
      EL: clipQueSostiene([-0.23, 0.11, 0.23], UNO, ejesArriba, { origen: "canal-B/prueba/el" }),
      NARIZ: nariz(),
      YO: yo(),
      ELLA: ella(),
      NOSOTROS: nosotros(),
      HACER: hacer(),
    },
    letras: { A: { mano: RELAJADA }, B: { mano: RELAJADA }, D: { mano: UNO } },
    letras_con_movimiento: [],
  };
}

const PARES = { 2: 5, 5: 2, 7: 8, 8: 7, 9: 10, 10: 9, 11: 12, 12: 11, 13: 14, 14: 13, 15: 16, 16: 15, 23: 24, 24: 23 };
/** La misma glosa hecha con la otra mano: el cuerpo y las manos reflejados (x → −x). */
export function reflejarGlosa(glosa) {
  return {
    ...glosa,
    cuadros: glosa.cuadros.map(({ cuerpo, manos }) => ({
      cuerpo: INDICES.map((mp) => espejo(cuerpo[INDICES.indexOf(PARES[mp] ?? mp)])),
      manos: [manos[1] && manos[1].map(espejo), manos[0] && manos[0].map(espejo)],
    })),
  };
}

/** La forma de una mano en su propio marco (x al índice, y a los dedos, z a la palma). */
export function enSuMarco(mano) {
  const y = unitario(restar(mano[9], mano[0]));
  const lado = restar(mano[5], mano[17]);
  const x = unitario(restar(lado, y.map((v) => v * (lado[0] * y[0] + lado[1] * y[1] + lado[2] * y[2]))));
  const z = cruzar(x, y);
  return mano.map((q) => { const d = restar(q, mano[0]); return [x, y, z].map((e) => e[0] * d[0] + e[1] * d[1] + e[2] * d[2]); });
}

export const distancia = (a, b) => norma(restar(a, b));
