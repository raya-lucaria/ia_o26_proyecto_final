// N18, ronda 5 · Clips sintéticos de las pruebas de la forma que se queda como empieza y del volteo por ruido
// (tests/web/forma_inicial.test.mjs) y de la huella de la ronda 4 (herramientas/huella_ronda4.mjs). Todos los cuadros salen bien
// vistos (sin cuadros raros): lo que la forma estable de la ronda 4 no tocaba. Solo usa cinematica.js, sinteticos.mjs y
// clips_ronda4.mjs, así que sirve también con la versión de la ronda 4.
import { ABIERTA, L_FORMA, PUNO, W, W_METRO, cuadro, doblada, forma } from "./clips_ronda4.mjs";
import { RELAJADA, colocar, ejes } from "./sinteticos.mjs";

const repetir = (mano, n) => Array.from({ length: n }, () => mano);

// ---------- Formas (la mano derecha; ver forma() de clips_ronda4.mjs) ----------

// El puño con el índice a medio estirar (TÍA: «estira el dedo índice una vez, luego lo vuelve a meter, como que lo vuelve a intentar
// sacar»), y el cuadro de en medio para pasar de uno a otro sin un salto que la confianza vea como pico.
export const INDICE_A_MEDIAS = forma([20, 30, 20], [85, 100, 65]);
export const PUNO_A_INDICE = forma([52, 62, 40], [85, 100, 65]);
// El índice estirado con los demás doblados (el final de TÍA, lo femenino), y su paso desde el puño.
export const INDICE = forma([0, 0, 0], [85, 100, 65]);
const PASO_A_INDICE = forma([42, 48, 30], [85, 100, 65]);
// La mano abierta desde la L, con su paso.
const L_A_ABIERTA = forma([0, 0, 0], [40, 47, 30]);

/** Una forma `otra` de `n` cuadros (con un cuadro de paso de cada lado) entre la forma `base`. */
const tramo = (base, paso, otra, n) => [paso, ...repetir(otra, n), paso];

/** TÍA: el puño 0.4 s, el índice a medias 0.2 s, el puño 0.4 s, el índice a medias otra vez 0.2 s, el puño 0.53 s (2.1 s). */
export const intento = () => [
  ...repetir(PUNO, 6), ...tramo(PUNO, PUNO_A_INDICE, INDICE_A_MEDIAS, 3), ...repetir(PUNO, 6), ...tramo(PUNO, PUNO_A_INDICE, INDICE_A_MEDIAS, 3), ...repetir(PUNO, 8),
];
/** FEO: la L 0.4 s; 0.6 s abierta (bien vista, no regresa a la L sino hasta después); la L 1 s. */
export const cambioQueNoSeQueda = () => [...repetir(L_FORMA, 6), ...tramo(L_FORMA, L_A_ABIERTA, ABIERTA, 9), ...repetir(L_FORMA, 15)];
/** Lo femenino: el puño 1 s y luego el índice estirado hasta el final (1 s). */
export const cambioQueSeQueda = () => [...repetir(PUNO, 15), PASO_A_INDICE, ...repetir(INDICE, 15)];
/** Una forma a media seña que dura claramente (0.8 s abierta) entre dos tramos de L. */
export const formaClara = () => [...repetir(L_FORMA, 6), ...tramo(L_FORMA, L_A_ABIERTA, ABIERTA, 12), ...repetir(L_FORMA, 10)];
/** La mano que todavía se forma: casi relajada al empezar, el puño 0.4 s y otra vez casi relajada (como MECANICO). */
export const CASI_RELAJADA = forma([45, 40, 30], [50, 50, 40]);
export const formandose = () => [...repetir(CASI_RELAJADA, 4), ...tramo(CASI_RELAJADA, forma([65, 70, 45], [68, 75, 52]), PUNO, 6), ...repetir(CASI_RELAJADA, 8)];
/**
 * La mano que termina de formarse: una garra (a más de FORMA_INICIAL.margen de la relajada) 0.4 s, el puño 0.4 s y otra vez la
 * garra. El puño se aparta de la relajada más que la garra: es la mano que termina de formarse (como el puño de MECANICO), no un
 * intento.
 */
export const GARRA = forma([45, 50, 35], [60, 70, 50]);
export const garraPunoGarra = () => [...repetir(GARRA, 6), ...tramo(GARRA, forma([65, 72, 48], [72, 85, 57]), PUNO, 6), ...repetir(GARRA, 9)];
/** Una forma a 1.25 umbrales de la relajada (menos que FORMA_INICIAL.margen) 0.4 s, la relajada 0.27 s y otra vez la primera. */
const CERCA = forma([50, 50, 40], [55, 55, 45]);
export const cercaDeRelajada = () => [...repetir(CERCA, 6), ...tramo(CERCA, forma([30, 30, 25], [30, 32, 28]), RELAJADA.map((q) => [q[0] + W[0], q[1] + W[1], q[2] + W[2]]), 2), ...repetir(CERCA, 10)];
/** El clip empieza con la mano relajada (la que llega): no hay forma del inicio que imponer (el índice a medias se queda). */
export const empiezaRelajada = () => [
  ...repetir(RELAJADA.map((q) => [q[0] + W[0], q[1] + W[1], q[2] + W[2]]), 5), ...repetir(PUNO, 6), ...tramo(PUNO, PUNO_A_INDICE, INDICE_A_MEDIAS, 3), ...repetir(PUNO, 8),
];

// ---------- Volteo por ruido (METRO) ----------

/** Ejes de la mano girados `a` grados sobre el eje `eje` (unitario) desde los de la mano doblada 0 (los dedos arriba). */
function girados([x, y, z], eje, a) {
  const r = (a * Math.PI) / 180;
  const [c, s] = [Math.cos(r), Math.sin(r)];
  const girar = (v) => {
    const d = eje[0] * v[0] + eje[1] * v[1] + eje[2] * v[2];
    const k = [eje[1] * v[2] - eje[2] * v[1], eje[2] * v[0] - eje[0] * v[2], eje[0] * v[1] - eje[1] * v[0]];
    return [0, 1, 2].map((i) => v[i] * c + k[i] * s + eje[i] * d * (1 - c));
  };
  return [girar(x), girar(y), girar(z)];
}
// METRO: la mano sostenida frente al pecho; mientras pasa frente a la otra, MediaPipe lee la palma cada cuadro hacia otro lado (51–123°
// por cuadro en el de verdad), sin ir y regresar: con vecinos que también saltan, el «va y regresa» de la ronda 4 no lo ve.
const RUIDO = [[[1, 0, 0], 75], [[0, 0, 1], -80], [[0, 1, 0], 110], [[1, 0, 0], -70], [[0.7, 0.7, 0], 90], [[0, 0, 1], 85]];
export const metroRacha = () => Array.from({ length: 28 }, (_, f) => {
  const k = f - 11;
  const orientacion = k >= 0 && k < RUIDO.length ? girados(doblada(0), RUIDO[k][0], RUIDO[k][1]) : doblada(0);
  return cuadro({ der: W_METRO }, { der: colocar(RELAJADA, orientacion, W_METRO) });
});

/** Como metroRacha, pero con solo dos cuadros de saltos (11 y 12): una racha corta, que puede ser un giro rápido de la seña. */
export const metroCorta = () => { const r = metroRacha(); return r.map((c, f) => (f >= 13 && f <= 16 ? r[10] : c)); };

/** Los clips de la huella de la ronda 4 (herramientas/huella_ronda4.mjs). */
export const CLIPS_HUELLA_R5 = () => {
  const deFormas = (formas) => formas.map((m) => {
    const ponerEn = (mano) => colocar(mano.map((q) => [q[0] - mano[0][0], q[1] - mano[0][1], q[2] - mano[0][2]]), ejes([0, 1, 0.2], [0, -0.2, 1]), W_METRO);
    return cuadro({ der: W_METRO }, { der: ponerEn(m) });
  });
  return { INTENTO: deFormas(intento()), CAMBIO: deFormas(cambioQueNoSeQueda()), FEMENINO: deFormas(cambioQueSeQueda()), RACHA: metroRacha() };
};
