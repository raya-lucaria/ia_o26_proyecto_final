// Descripción en palabras de cómo se hace una seña, sacada de su clip en animaciones.json.
//
// Los clips están en el sistema del avatar (docs/FORMATOS.md): metros, origen entre los
// hombros, x a la izquierda de la persona, y arriba, z hacia la cámara. De ahí salen los
// parámetros con que se describe una seña en LSM: la forma de la mano (dedos extendidos y
// la letra del alfabeto más parecida), el lugar (respecto a la cara y el cuerpo) y el
// movimiento. Es una lectura automática y aproximada de una sola grabación.

const NARIZ = 0;
const BOCA = [9, 10];
const MUNECA = [15, 16]; // brazo izquierdo, brazo derecho (igual que manos[0], manos[1])
const PUNTAS = [4, 8, 12, 16, 20];
const ARTICULACIONES = [3, 6, 10, 14, 18]; // la del medio de cada dedo (la del pulgar no se usa)
const DEDOS = ["pulgar", "índice", "medio", "anular", "meñique"];

const LEVANTADA = -0.3; // m: más arriba que esto la mano ya no cuelga en reposo
const CUADROS_PARA_CONTAR = 3;
// Las grabaciones suben la mano, la sostienen y la bajan; subir y bajar no son parte de la
// seña. Se describe solo el «núcleo»: los cuadros a menos de esto (m) de la altura máxima.
const NUCLEO = 0.15;
// El pulgar no se describe: con estas medidas sale «estirado» en las letras U, V y R de D1,
// donde va doblado; la letra parecida ya dice cómo va.
// Punta más lejos de la muñeca que su articulación, por este factor. En las letras de D1 el
// cociente se separa en dos grupos (≤ 1.0 y ≥ 1.25); en los clips el valle está cerca de 1.1.
const EXTENDIDO = 1.15;
const SIN_MOVIMIENTO = 0.06; // m de recorrido
const MOVIMIENTO_AMPLIO = 0.35;
const IDA_Y_VUELTA = 0.025; // m: un cambio de sentido más chico que esto es temblor
const AL_COSTADO = 0.22;
const LETRA_PARECIDA = 0.45; // distancia máxima entre descriptores para nombrar una letra

const DATASETS = {
  uaemex: "UAEMex «Mexican sign language dataset» (Mendeley, doi:10.17632/6rj76z6y3n.1, CC BY 4.0)",
  iteso: "ITESO-MX-100 (Mendeley, doi:10.17632/g45jkzys4f.1, CC BY 4.0)",
};

const mayuscula = (texto) => texto[0].toUpperCase() + texto.slice(1);
const restar = (a, b) => a.map((v, i) => v - b[i]);
const distancia = (a, b) => Math.hypot(...restar(a, b));
const promedio = (puntos) => puntos[0].map((_, i) => puntos.reduce((s, p) => s + p[i], 0) / puntos.length);

function masFrecuente(valores) {
  const conteo = new Map();
  for (const v of valores) conteo.set(v, (conteo.get(v) ?? 0) + 1);
  return [...conteo.entries()].sort((a, b) => b[1] - a[1])[0]?.[0];
}

/** «uaemex-03/03181» → de qué dataset y de qué persona (solo su número) viene el clip. */
export function creditoDeOrigen(origen) {
  const [fuente, resto = ""] = origen.split("-");
  const dataset = DATASETS[fuente];
  if (!dataset) return `Grabación «${origen}».`;
  const persona = fuente === "uaemex" ? `, persona ${resto.split("/")[0]}` : "";
  return `Grabación real de ${dataset}${persona}.`;
}

/** Qué dedos (sin el pulgar) están extendidos en una mano de 21 puntos. */
export function dedosExtendidos(mano) {
  return DEDOS.filter((_, i) => i > 0
    && distancia(mano[0], mano[PUNTAS[i]]) > EXTENDIDO * distancia(mano[0], mano[ARTICULACIONES[i]]));
}

/** Números que resumen la forma de la mano y no cambian si se espeja (para comparar con letras). */
export function descriptorDeForma(mano) {
  const palma = distancia(mano[0], mano[9]);
  return [...PUNTAS.map((p) => distancia(mano[0], mano[p]) / palma), distancia(mano[4], mano[8]) / palma];
}

/** La letra del alfabeto cuya forma se parece más, o null si ninguna se parece lo bastante. */
export function letraParecida(mano, letras) {
  const d = descriptorDeForma(mano);
  let mejor = null;
  for (const [letra, { mano: forma }] of Object.entries(letras)) {
    const dist = Math.hypot(...restar(d, descriptorDeForma(forma)));
    if (!mejor || dist < mejor.dist) mejor = { letra, dist };
  }
  return mejor && mejor.dist <= LETRA_PARECIDA ? mejor.letra : null;
}

function textoDeDedos(dedos) {
  if (dedos.length === 0) return "dedos cerrados";
  if (dedos.length === 4) return "mano extendida, con los dedos estirados";
  if (dedos.length === 1) return `solo el ${dedos[0]} estirado`;
  return `${dedos.slice(0, -1).join(", ")} y ${dedos.at(-1)} estirados`;
}

/** A qué altura de la cara o el cuerpo está la muñeca (los dedos quedan ~0.1 m más arriba). */
function altura(y, cara) {
  if (y >= cara.nariz) return "a la altura de la frente";
  if (y >= cara.boca - 0.12) return "frente a la cara";
  if (y >= -0.15) return "frente al cuello";
  if (y >= LEVANTADA) return "frente al pecho";
  return "a la altura de la cintura";
}

function lado(x, hacia) {
  const lateral = x * hacia; // positivo: hacia el lado de la mano que seña
  if (lateral > AL_COSTADO) return ", hacia el costado";
  if (lateral < -0.05) return ", cruzando al otro lado del cuerpo";
  return "";
}

function cambiosDeSentido(valores) {
  let cambios = 0;
  let sentido = 0;
  let extremo = valores[0];
  for (const v of valores) {
    const d = v - extremo;
    if (Math.abs(d) >= IDA_Y_VUELTA && Math.sign(d) !== sentido) {
      if (sentido !== 0) cambios += 1;
      sentido = Math.sign(d);
      extremo = v;
    } else if (Math.sign(d) === sentido) {
      extremo = v;
    }
  }
  return cambios;
}

function textoDeMovimiento(trayectoria, hacia) {
  const recorrido = trayectoria.slice(1).reduce((s, p, i) => s + distancia(p, trayectoria[i]), 0);
  if (recorrido < SIN_MOVIMIENTO) return "casi sin movimiento: importan la forma y el lugar";
  const rango = [0, 1, 2].map((e) => Math.max(...trayectoria.map((p) => p[e])) - Math.min(...trayectoria.map((p) => p[e])));
  const eje = rango.indexOf(Math.max(...rango));
  const signo = eje === 0 ? hacia : 1;
  const neto = (trayectoria.at(-1)[eje] - trayectoria[0][eje]) * signo;
  const sentidos = [["hacia afuera", "hacia adentro"], ["hacia arriba", "hacia abajo"], ["hacia adelante", "hacia ti"]][eje];
  const tamano = recorrido > MOVIMIENTO_AMPLIO ? "amplio" : "corto";
  if (cambiosDeSentido(trayectoria.map((p) => p[eje])) >= 2) {
    return `movimiento ${tamano} repetido, de ida y vuelta (${sentidos.join(" y ")})`;
  }
  if (Math.abs(neto) < rango[eje] / 2) {
    // Subir, sostener y bajar es la entrada y salida de toda seña, no un movimiento propio.
    if (eje === 1) return "casi sin movimiento: la mano llega al lugar, se queda y baja";
    return `movimiento ${tamano} de ida y vuelta (${sentidos.join(" y ")})`;
  }
  return `movimiento ${tamano} ${sentidos[neto > 0 ? 0 : 1]}`;
}

/**
 * clip: { origen, cuadros: [{ cuerpo, manos }] } de animaciones.json.
 * Devuelve { manos, forma, letra, lugar, movimiento, credito } en texto (letra puede ser null).
 */
export function describirSena(clip, { cuerpoIndices, letras = {} }) {
  const indice = new Map(cuerpoIndices.map((mp, i) => [mp, i]));
  const punto = (cuadro, mp) => cuadro.cuerpo[indice.get(mp)];
  const alturaMuneca = (cuadro, m) => punto(cuadro, MUNECA[m])[1];
  const levantada = [0, 1].map((m) => clip.cuadros.filter((c) => alturaMuneca(c, m) > LEVANTADA).length);
  const dominante = levantada[1] >= levantada[0] ? 1 : 0;
  const dosManos = levantada[1 - dominante] >= CUADROS_PARA_CONTAR;
  const hacia = dominante === 1 ? -1 : 1; // la derecha de la persona está en −x

  const cima = Math.max(...clip.cuadros.map((c) => alturaMuneca(c, dominante)));
  const nucleo = clip.cuadros.filter((c) => alturaMuneca(c, dominante) >= cima - NUCLEO);
  // La muñeca y no el centro de la mano: la mano falta en ~28 % de los cuadros y mezclar
  // los dos puntos inventaría movimiento.
  const trayectoria = nucleo.map((c) => punto(c, MUNECA[dominante]));
  const cara = (c) => ({ nariz: punto(c, NARIZ)[1], boca: promedio(BOCA.map((mp) => punto(c, mp)))[1] });
  const inicio = altura(trayectoria[0][1], cara(nucleo[0]));
  const fin = altura(trayectoria.at(-1)[1], cara(nucleo.at(-1)));
  const donde = (inicio === fin ? mayuscula(inicio) : `Empieza ${inicio} y termina ${fin}`) + lado(trayectoria.at(-1)[0], hacia);

  // La forma que más se repite en el núcleo, y la letra más votada entre esos cuadros.
  const formas = nucleo.map((c) => c.manos[dominante]).filter(Boolean);
  const claves = formas.map((f) => dedosExtendidos(f).join(","));
  const clave = masFrecuente(claves);
  const letra = masFrecuente(formas.filter((_, i) => claves[i] === clave).map((f) => letraParecida(f, letras))) ?? null;

  return {
    manos: dosManos ? "Con las dos manos; la principal es tu mano dominante." : "Con una sola mano: la dominante.",
    forma: clave === undefined ? "La grabación no deja ver la mano." : `${mayuscula(textoDeDedos(clave ? clave.split(",") : []))}.`,
    letra,
    lugar: `${donde}.`,
    movimiento: `${mayuscula(textoDeMovimiento(trayectoria, hacia))}.`,
    credito: creditoDeOrigen(clip.origen),
  };
}
