// Preparar las señas del avatar, sin three.js: de los datos a clips listos para reproducir (el plan de la mano y de
// los dedos, la tabla para señalar, la regla del cuerpo), las transiciones entre glosas, el deletreo y la línea de
// tiempo. Lo usan la página (avatar.js dibuja con three.js lo que sale de aquí) y el worker (preparar_worker.js, N18
// Parte 8): planear un clip tarda de 0.1 a 1.3 s en node, y en un teléfono lento trababa la animación.
//
// Los datos siguen docs/FORMATOS.md: metros, origen entre los hombros, x a la izquierda de la persona, y arriba, z hacia
// la cámara.

import {
  anatomizar, codoCercano, codoEnAlfa, codoEntre, codoNatural, cruz, escalar, espejo, limitarMuneca, manoConAngulos, manoRelajada, marcoMano, medio,
  mezclar, mezclarMano, norma, perpendicular, promediarManos, punto, restar, sumar, unitario,
} from "./cinematica.js";
import {
  ARREGLO_AL_DIBUJAR, arregloChico, capsulasDeBrazos, cuerpoFijo, cuerposDeRegla, honduraDeCapsulas, honduraDePose, OPCIONES_CRUCES, piezasDeEstado,
  resolverCruces,
} from "./colision.js";
import {
  COHERENCIA, coherenciaDeOrientacion, colocarEnTransicion, excesoDeMano, extremoDeTransicion, guiaDePose, limitarMano, marcoDeReferencia,
  mezclarPlan, OPCIONES_MANO, planearDedos, planearMano, rachasDeSaltos, referenciasDelClip, replanearMano, topesConPeso,
} from "./limites.js";
import { acercarAlAlcance, apuntaEnElAire, corregirClip, entradaDeTabla, marcoCabeza } from "./senalar.js";

// Largo de la palma (muñeca → nudillo del medio) con que se dibuja toda mano. Las
// grabaciones miden distinto; un poco más grande que la real (~0.09 m) para que la
// forma se lea a la distancia de la cámara, como en otros avatares de señas.
const PALMA_AVATAR = 0.105;

// Tiempos en segundos (a velocidad 1×).
const TRANSICION = 0.25;
const CAMBIO_LETRA = 0.12;
const LETRA = 0.35;
const LETRA_CON_TRAZO = 0.8;
const A_REPOSO = 0.5;
// Las letras con movimiento no están en D1: se hacen con una forma estática parecida más un trazo.
// K y P comparten configuración en la LSM; Q y X son aproximaciones nuestras, sin validar con intérpretes.
const BASE_DE_MOVIMIENTO = { J: "I", Ñ: "N", Z: "D", K: "P", Q: "G", X: "D" };
// Trazos de la muñeca (metros) desde la vista de quien seña; +x es su izquierda.
const TRAZOS = {
  J: [[0, 0, 0], [0, -0.05, 0], [0.015, -0.075, 0.01], [0.035, -0.06, 0.01]],
  Z: [[0.03, 0.03, 0], [-0.03, 0.03, 0], [0.03, -0.03, 0], [-0.03, -0.03, 0]],
  Ñ: [[0, 0, 0], [0.015, 0, 0], [-0.015, 0, 0], [0.015, 0, 0], [0, 0, 0]],
  K: [[0, -0.02, 0], [0, 0.04, 0]],
  Q: [[0, 0, 0], [0, -0.04, 0.02]],
  X: [[0, 0, 0], [0, -0.02, 0.04]],
};
const DIGRAFOS = new Set(["LL", "RR", "CH"]);

// Dónde se deletrea: muñeca derecha frente al hombro derecho, relativa a ese hombro.
const ESPACIO_DELETREO = [0.04, -0.06, 0.28];
const POLO_CODO = { izq: [0.4, -1, -0.2], der: [-0.4, -1, -0.2] }; // el codo cae hacia abajo y afuera
// Volumen del torso que el codo no atraviesa (metros, desde el centro de los hombros).
const TORSO_CODO = { ancho: 0.15, frente: 0.1, abajo: -0.5 };

const suave = (t) => t * t * (3 - 2 * t);

function mediana(valores) {
  const orden = [...valores].sort((a, b) => a - b);
  return orden[Math.floor(orden.length / 2)];
}

// ---------- Poses: {cuerpo: [[x,y,z] × n], manos: [izquierda, derecha]} ----------

// Girando, no punto por punto: mover cada punto en línea recta aplasta una mano que gira (N12).
const mezclarManos = mezclarMano;

function mezclarPoses(a, b, t) {
  const pose = {
    cuerpo: a.cuerpo.map((p, i) => mezclar(p, b.cuerpo[i], t)),
    manos: [0, 1].map((m) => mezclarManos(a.manos[m], b.manos[m], t)),
  };
  // Tabla para señalar (senalar.js): cuánto se mueve cada muñeca. Las manos del clip ya vienen
  // giradas, así que se mezcla lo que se ve, también en las transiciones entre glosas o al reposo.
  if (a.desplazamientos || b.desplazamientos) {
    pose.desplazamientos = [0, 1].map((m) => {
      const [da, db] = [a.desplazamientos?.[m] ?? null, b.desplazamientos?.[m] ?? null];
      return da || db ? mezclar(da ?? [0, 0, 0], db ?? [0, 0, 0], t) : null;
    });
  }
  // N18 (limites.js): la mano se mezcla con su giro y su doblez respecto al antebrazo como números (una
  // transición nunca toma el camino largo respecto al antebrazo), y los dedos por sus ángulos.
  if (OPCIONES_MANO.activo) mezclarPlan(pose, a, b, t);
  // N18 (colision.js): lo que se mueve cada muñeca para no atravesar nada. El codo guardado no se mezcla aquí
  // (una transición que no armó construirLinea busca el codo al dibujar, como antes): entre dos cuadros del
  // clip lo pone poseDeClip, y en una transición, conPlanDeTransicion.
  // N18 (la regla del cuerpo): el codo con que la tabla dejó la mano tocando o apuntando (calcularBrazo limita la mano con él)
  if (a.codosTabla || b.codosTabla) {
    pose.codosTabla = [0, 1].map((m) => {
      const [ca, cb] = [a.codosTabla?.[m] ?? null, b.codosTabla?.[m] ?? null];
      return ca && cb ? mezclar(ca, cb, t) : ca ?? cb;
    });
  }
  if (a.correcciones || b.correcciones) {
    pose.correcciones = [0, 1].map((m) => {
      const [ca, cb] = [a.correcciones?.[m] ?? null, b.correcciones?.[m] ?? null];
      return ca || cb ? mezclar(ca ?? [0, 0, 0], cb ?? [0, 0, 0], t) : null;
    });
  }
  return pose;
}

function copiarPose(pose) {
  const copia = { cuerpo: pose.cuerpo.map((p) => [...p]), manos: pose.manos.map((m) => m && m.map((p) => [...p])) };
  if (pose.desplazamientos) copia.desplazamientos = [...pose.desplazamientos];
  for (const campo of ["antebrazos", "dedos", "dedosRegla", "guias", "limites", "limitesGiro", "marcosRef", "correcciones", "codos", "codosTabla"]) if (pose[campo]) copia[campo] = [...pose[campo]]; // N18
  if (pose.codosEntre) copia.codosEntre = pose.codosEntre;
  return copia;
}

/**
 * Coloca una forma de mano (derecha, cualquier orientación) en la muñeca, con los
 * dedos siguiendo al antebrazo y la palma hacia el cuerpo. La izquierda es su espejo.
 */
function orientarMano(forma, codo, muneca, esIzquierda) {
  if (!forma) return null;
  if (esIzquierda) return orientarMano(forma, espejo(codo), espejo(muneca), false).map(espejo);
  const [fx, fy, fz] = marcoMano(forma);
  const y = unitario(restar(muneca, codo));
  // fz sale por la palma; el brazo derecho está en −x, así que la palma mira a +x (al
  // cuerpo) y queda el pulgar adelante, como un brazo que cuelga relajado.
  const z = perpendicular([1, 0, 0], y, [0, 0, 1]);
  const x = cruz(y, z);
  return forma.map((p) => {
    const q = restar(p, forma[0]);
    const local = [punto(q, fx), punto(q, fy), punto(q, fz)];
    return sumar(muneca, sumar(sumar(escalar(x, local[0]), escalar(y, local[1])), escalar(z, local[2])));
  });
}

/** IK de dos huesos: el codo que deja la muñeca en `objetivo`, doblado hacia `polo`. */
function codoIK(hombro, objetivo, brazo, antebrazo, polo) {
  const eje = unitario(restar(objetivo, hombro));
  const d = Math.min(Math.max(norma(restar(objetivo, hombro)), Math.abs(brazo - antebrazo) + 1e-3), brazo + antebrazo - 1e-3);
  const coseno = (brazo ** 2 + d ** 2 - antebrazo ** 2) / (2 * brazo * d);
  const lado = perpendicular(polo, eje, [0, -1, 0]);
  const codo = sumar(hombro, escalar(sumar(escalar(eje, coseno), escalar(lado, Math.sqrt(1 - coseno ** 2))), brazo));
  return { codo, muneca: sumar(hombro, escalar(eje, d)) };
}

/** Punto en una poligonal de trazo, con cada tramo suavizado; u ∈ [0, 1]. */
function puntoDeTrazo(trazo, u) {
  const tramos = trazo.length - 1;
  const i = Math.min(Math.floor(u * tramos), tramos - 1);
  return mezclar(trazo[i], trazo[i + 1], suave(u * tramos - i));
}

// ---------- De los datos a clips listos para reproducir ----------

function crearEsqueleto(datos) {
  const lugar = new Map(datos.cuerpo_indices.map((mp, i) => [mp, i]));
  const brazos = {
    izq: { hombro: lugar.get(11), codo: lugar.get(13), muneca: lugar.get(15), mano: 0 },
    der: { hombro: lugar.get(12), codo: lugar.get(14), muneca: lugar.get(16), mano: 1 },
  };
  // N18: los largos del brazo y del antebrazo de cada lado con que se dibuja siempre: en las transiciones las
  // poses mezcladas encogían el antebrazo hasta 8 %. Las animaciones ya traen largos fijos (0.28 y 0.25 m,
  // animaciones.py) y este es ese valor. Si en los datos un hueso varía más de VARIACION_DE_LARGO, no vienen
  // de ese esqueleto (los clips hechos a mano de las pruebas): ese brazo usa los largos de cada pose (null).
  const cuadros = Object.values(datos.glosas).flatMap((g) => g.cuadros);
  const largo = (br, a, b) => {
    const orden = cuadros.map((c) => norma(restar(c.cuerpo[br[a]], c.cuerpo[br[b]]))).sort((x, y) => x - y);
    const q = (p) => orden[Math.min(orden.length - 1, Math.floor(p * orden.length))];
    return q(0.95) - q(0.05) > VARIACION_DE_LARGO ? null : q(0.5);
  };
  const largos = Object.fromEntries(Object.entries(brazos).map(([lado, br]) => {
    const [brazo, antebrazo] = [largo(br, "hombro", "codo"), largo(br, "codo", "muneca")];
    return [lado, brazo !== null && antebrazo !== null ? { brazo, antebrazo } : null];
  }));
  // (los de antes de N18: la mediana de los dos brazos juntos, para el reposo con OPCIONES_CRUCES apagado)
  const ambos = (a, b) => mediana(cuadros.flatMap((c) => Object.values(brazos).map((br) => norma(restar(c.cuerpo[br[a]], c.cuerpo[br[b]])))));
  const comunes = { brazo: ambos("hombro", "codo"), antebrazo: ambos("codo", "muneca") };
  return { lugar, brazos, p: (pose, mp) => pose.cuerpo[lugar.get(mp)], largos, comunes };
}

/** Pose de descanso: cabeza y torso promedio de todos los cuadros, brazos colgando. */
function crearReposo(datos, esqueleto, relajada) {
  const cuadros = Object.values(datos.glosas).flatMap((g) => g.cuadros);
  const n = datos.cuerpo_indices.length;
  const cuerpo = Array.from({ length: n }, (_, i) =>
    escalar(cuadros.reduce((s, c) => sumar(s, c.cuerpo[i]), [0, 0, 0]), 1 / cuadros.length));
  const manos = [null, null];
  for (const [lado, br] of Object.entries(esqueleto.brazos)) {
    const { brazo, antebrazo } = (OPCIONES_CRUCES.activo && esqueleto.largos[lado]) || esqueleto.comunes;
    const afuera = lado === "izq" ? 1 : -1;
    cuerpo[br.codo] = sumar(cuerpo[br.hombro], [0.02 * afuera, -brazo, 0]);
    cuerpo[br.muneca] = sumar(cuerpo[br.codo], [0.01 * afuera, -antebrazo, 0.04]);
    manos[br.mano] = orientarMano(relajada, cuerpo[br.codo], cuerpo[br.muneca], lado === "izq");
  }
  // N18: el antebrazo con que se mide la mano del reposo al mezclarla (limites.js, mezclarPlan).
  const antebrazos = [null, null];
  for (const br of Object.values(esqueleto.brazos)) antebrazos[br.mano] = { hombro: cuerpo[br.hombro], codo: cuerpo[br.codo], muneca: cuerpo[br.muneca] };
  const pose = { cuerpo, manos, antebrazos };
  fijarCodos(pose, esqueleto); // N18: el codo del reposo (el mismo al que llegaba la página dibujándolo)
  return { pose, ...((OPCIONES_CRUCES.activo && esqueleto.largos.der) || esqueleto.comunes) }; // brazo y antebrazo del lado que deletrea
}

/**
 * N18: deja en una pose quieta (el reposo, una letra) `codos`, el codo de cada brazo al que llega
 * codoNatural dibujándola muchos cuadros seguidos: así una transición sale de él y llega a él sin brincos.
 */
function fijarCodos(pose, esqueleto) {
  if (!OPCIONES_CRUCES.activo || OPCIONES_CRUCES.soloLargos) return pose;
  pose.codos = Object.entries(esqueleto.brazos).map(([lado, br]) => {
    let alfa = null;
    let codo = null;
    for (let k = 0; k < 40; k++) {
      const b = calcularBrazo(pose, esqueleto, lado, br, { buscar: true, alfaAnterior: alfa });
      if (!b.mano) return null;
      codo = b.codo;
      if (alfa !== null && Math.abs(b.alfa - alfa) < 1e-6) break;
      alfa = b.alfa;
    }
    return codo;
  });
  return pose;
}

/** Donde no se vio una mano: la última vista (o la siguiente) movida con la muñeca; si nunca, la relajada. */
function rellenarManos(cuadros, br, lado, relajada) {
  const vistos = cuadros.flatMap((c, i) => (c.manos[br.mano] ? [i] : []));
  cuadros.forEach((c, i) => {
    if (c.manos[br.mano]) return;
    const muneca = c.cuerpo[br.muneca];
    if (vistos.length === 0) {
      c.manos[br.mano] = orientarMano(relajada, c.cuerpo[br.codo], muneca, lado === "izq");
      return;
    }
    const fuente = cuadros[vistos.findLast((v) => v < i) ?? vistos[0]];
    const mover = restar(muneca, fuente.cuerpo[br.muneca]);
    c.manos[br.mano] = fuente.manos[br.mano].map((p) => sumar(p, mover));
  });
}

// Promedio móvil de 3 cuadros. Se probó 5 con pesos triangulares: quitaba más temblor, pero
// promediar puntos de una mano que gira la encoge (cuadros con la palma aplastada de 20 a 29 %
// en UAEMex), y anatomizar sacaba de esa mano aplastada una forma «amorfa». Desde N12 las
// manos se promedian por giro y forma (promediarManos), así que ya no se aplastan.
const PESOS = [1, 1, 1];

/** Promedio móvil con `pesos` (centrado; en los bordes, con los vecinos que haya). */
function promedioMovil(serie, pesos) {
  const r = (pesos.length - 1) / 2;
  return serie.map((actual, i) => {
    let suma = actual.map(() => [0, 0, 0]);
    let total = 0;
    for (let k = -r; k <= r; k++) {
      const v = serie[i + k];
      if (!v) continue;
      suma = suma.map((s, j) => sumar(s, escalar(v[j], pesos[k + r])));
      total += pesos[k + r];
    }
    return suma.map((s) => escalar(s, 1 / total));
  });
}

/**
 * Como promedioMovil, pero promediando giro y forma de cada mano (sin aplastarla al girar). `confianza[i]` (opcional, ronda 5):
 * cuánto vale el cuadro i como vecino (el propio cuadro vale siempre su peso): una lectura mala de la palma no se mezcla en sus
 * vecinos (orientarSinRuido).
 */
function promedioMovilManos(serie, pesos, confianza = null) {
  const r = (pesos.length - 1) / 2;
  const pesosEn = (i) => (confianza ? pesos.map((w, k) => (k === r ? w : w * (confianza[i + k - r] ?? 1))) : pesos);
  return serie.map((actual, i) => actual && promediarManos(pesos.map((_, k) => serie[i + k - r] ?? null), pesosEn(i)));
}

/**
 * Quita el temblor de MediaPipe sin borrar el movimiento. La forma de cada mano se suaviza
 * respecto a su muñeca y se vuelve a poner en la muñeca del cuerpo ya suavizada: así la mano
 * no se despega del antebrazo.
 */
function suavizar(cuadros, esqueleto, confianza = null) {
  const cuerpo = promedioMovil(cuadros.map((c) => c.cuerpo), PESOS);
  const salida = cuadros.map((c, i) => ({ cuerpo: cuerpo[i], manos: [null, null] }));
  for (const br of Object.values(esqueleto.brazos)) {
    const formas = promedioMovilManos(cuadros.map((c) => c.manos[br.mano]?.map((p) => restar(p, c.manos[br.mano][0]))), PESOS, confianza?.[br.mano] ?? null);
    cuadros.forEach((c, i) => {
      if (c.manos[br.mano]) salida[i].manos[br.mano] = formas[i].map((q) => sumar(q, cuerpo[i][br.muneca]));
    });
  }
  return salida;
}

/** La mayor altura que alcanza un punto de mano en todos los clips. */
function manoMasAlta(clips) {
  let alto = -Infinity;
  for (const cuadros of clips.values()) {
    for (const { manos } of cuadros) for (const m of manos) if (m) for (const p of m) alto = Math.max(alto, p[1]);
  }
  return alto;
}

/**
 * Clip listo para reproducir. Con una entrada de la tabla para señalar (senalar.js), el clip se
 * corrige para que la mano toque o apunte donde dice la tabla; `opciones`: {fps, formas} (formas.indice:
 * la mano de la letra D, para las señas con el índice si en los datos sale doblado).
 */
function prepararClip(glosa, esqueleto, relajada, entrada = null, opciones = {}) {
  const cuadros = glosa.cuadros.map(copiarPose);
  const visibles = cuadros.map((c) => c.manos.map(Boolean)); // antes de rellenar: ¿la mano se vio en el video?
  for (const [lado, br] of Object.entries(esqueleto.brazos)) rellenarManos(cuadros, br, lado, relajada);
  const clip = suavizar(cuadros, esqueleto);
  const fps = opciones.fps ?? 15;
  // N18: el codo del plan de la mano y de la tabla, con los largos fijos con que se dibuja
  const codo = { polo: POLO_CODO, torso: TORSO_CODO, ...(OPCIONES_CRUCES.activo ? { largos: esqueleto.largos } : {}) };
  const corregir = () => {
    if (!entrada) return;
    const cuerpo = { p: esqueleto.p, brazos: esqueleto.brazos, palma: PALMA_AVATAR, fps, visibles, codo };
    clip.plan = corregirClip(clip, entrada, cuerpo, opciones.formas ?? {}); // ventanas y pesos, para medir
  };
  if (!OPCIONES_MANO.activo) {
    corregir();
    return clip;
  }
  // N18 (limites.js): todo una vez por clip, la primera vez que se usa (planearSiFalta), también las de la tabla
  // para señalar: planearlas al cargar hacía tardar la carga 2.8 s en un teléfono lento (CPU frenada 4×).
  // (ronda 4: qué tan confiable es la orientación de cada mano por lo que salta, en los datos tal como salieron de MediaPipe)
  clip.pendiente = () => {
    clip.coherencia = [0, 1].map((m) => coherenciaDeOrientacion(glosa.cuadros.map((c) => c.manos[m] ?? null), fps));
    // (ronda 5) las manos suavizadas sin mezclar las lecturas malas de la palma en sus vecinos, para orientarSinRuido
    clip.rachas = [0, 1].map((m) => rachasDeSaltos(glosa.cuadros.map((c) => c.manos[m] ?? null), fps));
    if (clip.rachas.some((r) => r.length)) {
      const sinRuido = suavizar(cuadros, esqueleto, clip.coherencia);
      clip.manosSinRuido = [0, 1].map((m) => sinRuido.map((c) => c.manos[m])); // [mano][cuadro]
    }
    planearClip(clip, esqueleto, visibles, { fps, codo }, corregir);
  };
  return clip;
}

/** N18: el plan de la mano de un clip que aún no se ha usado (prepararClip). */
function planearSiFalta(clip) {
  if (clip?.pendiente) {
    const planear = clip.pendiente;
    delete clip.pendiente;
    planear();
  }
  return clip;
}

/**
 * N18 (limites.js): el giro y el doblez de cada mano planeados en todo el clip, dentro de los topes
 * humanos; luego la tabla para señalar (`corregir`), que parte de manos posibles; luego los dedos y el
 * antebrazo con que se mezcla cada cuadro.
 */
function planearClip(clip, esqueleto, visibles, { fps, codo }, corregir) {
  const visto = [0, 1].map((m) => visibles.map((v) => v[m]));
  // (ronda 5) La regla del cuerpo resuelve con la mano planeada sin la coherencia de la orientación (como en la ronda 4, con
  // OPCIONES_MANO.orientacionCoherente apagada); la coherencia se usa al final, solo en la mano que se dibuja (orientarSinRuido)
  clip.giros = planearMano(clip, esqueleto.brazos, visto, { fps, codo });
  corregir();
  const plan = clip.plan;
  // Donde la tabla toca o apunta, la mano queda con el cono de antes (la tabla ya la dejó ahí tocando o
  // apuntando con él, y decide su orientación); pasa poco a poco a los topes en sus rampas. Al apuntar en
  // el aire el tope de giro sigue (girar la mano sobre su eje casi no mueve el índice). Tampoco se tocan
  // ahí los dedos: ya tocan o apuntan con esa forma.
  const pesoTabla = (i, fases = plan?.fases ?? []) => Math.max(0, ...fases.map((f) => f.pesos[i]));
  clip.forEach((c, i) => {
    [c.limites, c.limitesGiro] = [[1, 1], [1, 1]];
    if (!plan) return;
    c.limites[plan.mano] = 1 - pesoTabla(i);
    c.limitesGiro[plan.mano] = 1 - pesoTabla(i, plan.fases.filter((f) => !apuntaEnElAire(f.entrada)));
  });
  const fijos = [0, 1].map((m) => clip.map((c, i) => Boolean(plan && plan.mano === m && (pesoTabla(i) > 0 || c.desplazamientos?.[m]))));
  // (ronda 4) Los dedos con la forma estable se dibujan; la regla del cuerpo (colision.js) resuelve con los de sin ella
  // (`dedosRegla`, en las manos en que la forma estable cambió algo): con los dedos estables, cambios chicos de la mano hacían que
  // la regla eligiera otra cosa (TAXI de la publicada brincaba 16 cm; AÑO cambiaba 5.5 cm). Lo que la forma estable cambia lo
  // cuidan el final de la regla (lo que repara, acerca y afina va con los dedos que se dibujan: realDe de colision.js) y la red al
  // dibujar (reglaAlDibujar).
  clip.confianzaDedos = planearDedos(clip, { fps, fijos, vistos: visto, estable: OPCIONES_MANO.formaEstable !== false, inicial: OPCIONES_MANO.formaInicial !== false, regla: true });
  referenciasDelClip(clip, esqueleto.brazos, { fps, codo });
  // N18 (colision.js): que nada se atraviese en el clip, con largos de hueso fijos. Se guarda, por cuadro, lo
  // que se mueve cada muñeca y el codo; al dibujar solo se interpola (como la tabla y el giro).
  if (OPCIONES_CRUCES.activo && !OPCIONES_CRUCES.soloLargos) resolverClip(clip, esqueleto, fps, { visto, fijos });
  orientarSinRuido(clip, esqueleto, visto, fps, fijos);
}

/**
 * (Ronda 5) La orientación de la mano que se dibuja, sin las rachas de lecturas malas de la palma (limites.js, COHERENCIA y
 * rachasDeSaltos: como la mano derecha de METRO). Ya resuelto el brazo, en cada mano con alguna racha, la mano se planea otra vez
 * (replanearMano) con el codo y la muñeca que se van a dibujar, la confianza de la orientación y las manos suavizadas sin mezclar
 * esas lecturas en sus vecinas (manosSinRuido). Esa mano nueva se usa solo junto a la racha: en COHERENCIA.rampa segundos de cada
 * lado pasa poco a poco de la de antes a ella, y dentro de la racha la mano gira de la del cuadro anterior a la del siguiente. En el
 * resto del clip, y en el brazo, todo queda como en la ronda 4 (la regla del cuerpo ya resolvió con la mano de antes).
 * Y solo si no mete nada: si con la mano nueva algo entra más que con la de antes, esa racha queda como estaba. En la ronda 4 la
 * confianza entraba antes de la regla y con otra mano la regla elegía otra solución (ver COHERENCIA).
 */
function orientarSinRuido(clip, esqueleto, visto, fps, fijos) {
  const { coherencia, rachas } = clip;
  if (!OPCIONES_MANO.activo || !rachas?.some((r) => r.length)) return;
  const codos = [[], []];
  const munecas = [[], []];
  const antes = [null, null];
  for (const [lado, br] of Object.entries(esqueleto.brazos)) {
    const m = br.mano;
    if (!rachas[m]?.length) continue; // (replanearMano deja las demás)
    antes[m] = clip.map((pose) => ({ mano: pose.manos[m], guia: pose.guias?.[m] ?? null, antebrazo: pose.antebrazos?.[m] ?? null }));
    clip.forEach((pose, f) => {
      const b = calcularBrazo(pose, esqueleto, lado, br);
      [codos[m][f], munecas[m][f]] = [b.codo, b.muneca];
    });
  }
  // (lo más hondo que algo entra en algo en el cuadro f, como se dibuja: la mano nueva no se deja si mete algo)
  let ctx = CONTEXTOS.get(esqueleto);
  if (!ctx) CONTEXTOS.set(esqueleto, (ctx = contextoCruces(esqueleto)));
  const lados = Object.entries(esqueleto.brazos);
  const hondura = (f) => {
    const refs = lados.map(([lado, br]) => {
      const b = calcularBrazo(clip[f], esqueleto, lado, br);
      return b.mano ? { ...b, piezas: piezasDeEstado(b, PALMA_AVATAR) } : null;
    });
    return honduraDePose(refs, cuerposDeRegla(ctx.fijo(clip[f])), [0, 1].map((i) => ctx.bloqueo(clip[f], i) >= 1));
  };
  const k = Math.max(1, Math.round(COHERENCIA.rampa * fps));
  // (revisión de la ronda 5) la rampa de cada lado crece si la mano nueva queda muy girada respecto a la de antes, para que al pasar
  // de una a otra no gire más de COHERENCIA.giroRampa (NO-ME-GUSTO: al salir de la racha la mano nueva iba 94° apartada y en 2
  // cuadros giraba 64° en uno); a lo más COHERENCIA.rampaMaxima segundos
  const kMax = Math.max(k, Math.round((COHERENCIA.rampaMaxima ?? COHERENCIA.rampa) * fps));
  const ventanas = [0, 1].map((m) => (antes[m] ? rachas[m].map(({ desde, hasta }) => {
    const cuadros = [];
    for (let f = Math.max(0, desde - kMax); f <= Math.min(clip.length - 1, hasta + kMax); f++) cuadros.push(f);
    return { cuadros, hondo: cuadros.map(hondura) };
  }) : []));
  replanearMano(clip, esqueleto.brazos, visto, { fps, codos, munecas, fijos, coherencia, datos: clip.manosSinRuido ?? null });
  const entreMarcos = (A, B) => Math.acos(Math.min(1, Math.max(-1, (punto(A[0], B[0]) + punto(A[1], B[1]) + punto(A[2], B[2]) - 1) / 2)));
  const rampaDe = (m, f) => {
    if (f < 0 || f >= clip.length || !COHERENCIA.giroRampa) return k;
    const [a, b] = [antes[m][f].mano, clip[f].manos[m]];
    if (!a || !b) return k;
    // (con la rampa suave el paso más grande es 1.5 veces el promedio)
    const g = entreMarcos(marcoMano(a), marcoMano(b));
    return Math.min(kMax, Math.max(k, Math.ceil((1.5 * g) / (COHERENCIA.giroRampa / fps) - 1)));
  };
  for (const m of [0, 1]) {
    if (!antes[m]) continue;
    // (cuánto de la mano nueva: 1 en la racha, y de ahí a 0 en la rampa de cada lado)
    const rampas = rachas[m].map(({ desde, hasta }) => [rampaDe(m, desde - 1), rampaDe(m, hasta + 1)]);
    const peso = clip.map((_, f) => Math.max(0, ...rachas[m].map(({ desde, hasta }, r) => {
      const [d, kr] = f < desde ? [desde - f, rampas[r][0]] : f > hasta ? [f - hasta, rampas[r][1]] : [0, k];
      return d > kr ? 0 : 1 - suave(d / (kr + 1));
    })));
    clip.forEach((pose, f) => {
      const viejo = antes[m][f];
      if (peso[f] >= 1 || fijos[m]?.[f]) return;
      if (peso[f] <= 0) {
        pose.manos[m] = viejo.mano;
        if (pose.guias) pose.guias[m] = viejo.guia;
        if (pose.antebrazos) pose.antebrazos[m] = viejo.antebrazo;
        return;
      }
      pose.manos[m] = mezclarMano(viejo.mano, pose.manos[m], peso[f]);
      if (pose.guias) pose.guias[m] = null; // (guiaDePose la toma de la mano mezclada)
    });
    // En la racha, la mano gira en el mundo de la del cuadro anterior a la del siguiente (con su muñeca): planeado respecto al
    // antebrazo, la mano seguía lo que la regla del cuerpo mueve el antebrazo en esos cuadros (en METRO, que aparta la muñeca derecha,
    // la mano iba y venía 62° en 0.4 s; así gira parejo, 6° por cuadro). Al dibujar, los topes humanos la limitan como siempre.
    for (const { desde, hasta } of rachas[m]) {
      const [a, b] = [Math.max(0, desde - 1), Math.min(clip.length - 1, hasta + 1)];
      const [ma, mb] = [clip[a].manos[m], clip[b].manos[m]];
      for (let f = desde; f <= hasta; f++) {
        if (fijos[m]?.[f] || a === b) continue;
        const h = mezclarMano(ma, mb, (f - a) / (b - a));
        const w = clip[f].manos[m][0];
        clip[f].manos[m] = h.map((q) => sumar(w, restar(q, h[0])));
        if (clip[f].guias) clip[f].guias[m] = null;
      }
    }
  }
  // Se queda solo si no mete nada: si en algún cuadro de una racha (con sus rampas) algo entra más de 0.5 mm más que con la mano de
  // antes, esa racha queda como en la ronda 4 (en PAPÁ de la publicada la mano izquierda, con 14 cuadros de saltos mientras toca la
  // derecha, se metía 2 cm en ella: la regla del cuerpo había resuelto con la mano de antes).
  for (const m of [0, 1]) {
    for (const { cuadros, hondo } of ventanas[m]) {
      if (cuadros.every((f, i) => hondura(f) <= Math.max(hondo[i], 0) + 0.0005)) continue;
      for (const f of cuadros) {
        const viejo = antes[m][f];
        clip[f].manos[m] = viejo.mano;
        if (clip[f].guias) clip[f].guias[m] = viejo.guia;
        if (clip[f].antebrazos) clip[f].antebrazos[m] = viejo.antebrazo;
      }
    }
  }
}

/**
 * N18 (colision.js): la regla del cuerpo en el clip (que nada se atraviese), una vez, con largos de hueso fijos. Se
 * guarda en cada cuadro lo que la regla mueve cada muñeca y el codo; al dibujar se interpola. El instante entre dos
 * cuadros (que al dibujar se interpola) también se revisa (`medio`), y donde al interpolar algo entra se agregan
 * muestras (`subs`).
 */
function resolverClip(clip, esqueleto, fps, { visto, fijos }) {
  const lados = Object.entries(esqueleto.brazos);
  const tiempos = clip.map((_, f) => f / fps);
  const replanear = (estado) => {
    const codos = [[], []];
    const munecas = [[], []];
    clip.forEach((_, f) => lados.forEach(([, br], i) => {
      const b = estado[f][i];
      codos[br.mano][f] = b ? b.codo : null;
      munecas[br.mano][f] = b ? b.muneca : null;
    }));
    replanearMano(clip, esqueleto.brazos, visto, { fps, codos, munecas, fijos }); // (ronda 5: sin la coherencia: orientarSinRuido)
  };
  // (revisión de la ronda 3) el plan de la mano tal como está, para volver a él exactamente: replanear parte de la mano que
  // ya está planeada, así que planear otra vez con el mismo antebrazo no regresa a la misma mano (CARPINTERO cambiaba)
  const guardarPlan = () => clip.map((pose) => ({ manos: [...pose.manos], guias: [...(pose.guias ?? [])], antebrazos: [...(pose.antebrazos ?? [])] }));
  const restaurarPlan = (plan) => clip.forEach((pose, f) => {
    for (const campo of ["manos", "guias", "antebrazos"]) if (pose[campo]) plan[f][campo].forEach((x, m) => { pose[campo][m] = x; });
  });
  const medio = (f, u = 0.5) => mezclarPoses(clip[f - 1], clip[f], u);
  // la pose del clip en cualquier instante (como poseDeClip, sin lo de la regla): para afinar entre dos muestras
  const poseEn = (t) => {
    const fr = Math.min(Math.max(t * fps, 0), clip.length - 1);
    const i = Math.min(Math.floor(fr), clip.length - 2);
    return i < 0 ? copiarPose(clip[0]) : mezclarPoses(clip[i], clip[i + 1], fr - i);
  };
  // Si la regla movió algo, la mano del clip se planea otra vez con el antebrazo que de verdad se va a dibujar (limites.js,
  // replanearMano: así queda dentro de sus topes respecto a él, y las transiciones salen y llegan a esa mano) y se resuelve
  // otra vez con esas manos. (Con OPCIONES_CRUCES.replanear = false no: la mano queda idéntica a la del plan donde la
  // regla no movió nada, pero una transición puede no llegar a la mano dibujada.)
  const conReplan = OPCIONES_MANO.activo && OPCIONES_CRUCES.replanear;
  const resuelto = resolverCruces(clip, tiempos, { ...contextoCruces(esqueleto), replanear: conReplan ? replanear : null, guardarPlan, restaurarPlan, poseEn }, { medio });
  const guardar = (c) => (norma(c) > 1e-6 ? c : null);
  clip.forEach((pose, f) => {
    pose.correcciones = resuelto.correcciones[f].map(guardar);
    pose.codos = resuelto.codos[f];
    pose.ordenRegla = resuelto.ordenes[f]; // (quién va adelante, para revisar la regla al dibujar)
    // los instantes entre este cuadro y el anterior que también se resolvieron (`u`: 0–1 de uno a otro): poseDeClip
    // interpola pasando por ellos
    const subs = [];
    for (const m of resuelto.medios.get(f) ?? []) subs.push({ u: m.u, correcciones: m.correcciones.map(guardar), codos: m.codos, ordenRegla: m.orden });
    for (const x of resuelto.extras) {
      const u = x.t * fps - (f - 1);
      if (u > 1e-6 && u < 1 - 1e-6) subs.push({ u, correcciones: x.correcciones.map(guardar), codos: x.codos, ordenRegla: x.orden });
    }
    if (subs.length) pose.subs = subs.sort((a, b) => a.u - b.u);
  });
  clip.regla = { grupos: resuelto.grupos, imposibles: resuelto.imposibles }; // (para medir)
}

const VARIACION_DE_LARGO = 0.01; // m (crearEsqueleto)

/** N18: lo que colision.js necesita del avatar para resolver los cruces de una secuencia de poses. */
function contextoCruces(esqueleto) {
  const lados = Object.entries(esqueleto.brazos);
  return {
    palma: PALMA_AVATAR,
    // (ronda 4: con los dedos sin la forma estable, salvo `dibujo`: lo que se revisa como se dibuja)
    brazo: (pose, i, opciones) => calcularBrazo(pose, esqueleto, lados[i][0], lados[i][1], { ...opciones, paraRegla: !opciones?.dibujo }),
    fijo: (pose) => {
      const p = (mp) => esqueleto.p(pose, mp);
      return cuerpoFijo(p, marcoCabeza(p));
    },
    // la mano que la tabla tiene tocando o apuntando (también en sus rampas: ahí la mano y el antebrazo son los que
    // dejó la tabla, y no se vuelven a planear), o la de una letra, no se mueve
    bloqueo: (pose, i) => ((pose.limites?.[lados[i][1].mano] ?? 1) < 1 ? 1 : 0),
    // el codo de partida: el de la pose (plan de cruces); donde la tabla toca o apunta, el que dejó la tabla
    // (con él quedó tocando o apuntando); si no, el que escogió el plan de la mano (referenciasDelClip)
    // (su ángulo en el círculo de los largos fijos, sin la separación: colision.js lo aparta desde ahí)
    // cuánto quedaría la mano fuera de sus topes con otro codo (la regla prefiere el codo que no la tuerce)
    excesoDe: (pose, i, b) => {
      const m = lados[i][1].mano;
      const [peso, pesoGiro] = [pose.limites?.[m] ?? 1, pose.limitesGiro?.[m] ?? 1];
      if (!OPCIONES_MANO.activo || !b?.manoSinTopes || (peso <= 0 && pesoGiro <= 0)) return null;
      const topes = topesConPeso(peso, pesoGiro);
      return (muneca, codo) => excesoDeMano(b.manoSinTopes.puntos, b.hombro, muneca, lados[i][0] === "der", b.guia ?? null, topes)(codo);
    },
    alfaDePose: (pose, i) => {
      const m = lados[i][1].mano;
      let q = pose.antebrazos?.[m]?.codo ?? null;
      if ((pose.limites?.[m] ?? 1) < 1 && pose.codosTabla?.[m]) q = pose.codosTabla[m];
      if (pose.codos?.[m]) q = pose.codos[m];
      return q ? calcularBrazo(pose, esqueleto, lados[i][0], lados[i][1], { correccion: null, codo: q }).alfa : null;
    },
  };
}

// Muestras por segundo (del tiempo de la línea, no de la pantalla) con que se resuelve una transición, y con que se
// recorre el codo de las letras (construirLinea).
const MUESTRAS_TRANSICION = 60;
const MUESTRAS_LETRA = 60;

/** El ángulo del codo en el tiempo t, entre las muestras [t, alfa] (por el camino corto); null si no hay. */
function alfaEn(muestras, t) {
  if (!muestras?.length) return null;
  const j = muestras.findIndex(([tm]) => tm >= t - 1e-9);
  if (j < 0) return muestras.at(-1)[1];
  if (j === 0) return muestras[0][1];
  const [[ta, a], [tb, b]] = [muestras[j - 1], muestras[j]];
  if (a === null || b === null) return b ?? a;
  const w = (t - ta) / Math.max(tb - ta, 1e-9);
  return a + Math.atan2(Math.sin(b - a), Math.cos(b - a)) * w;
}

/**
 * N18: los cruces de una transición de `dur` segundos de `desde` a `destino` (colision.js): {tiempos,
 * correcciones, codos} en muestras del tiempo de la línea; null si no hace falta (entre dos letras).
 */
function resolverTransicion(desde, destino, dur, esqueleto, escalon = null) {
  if (!OPCIONES_CRUCES.activo || OPCIONES_CRUCES.soloLargos || !OPCIONES_MANO.activo || (desde.esLetra && destino.esLetra)) return null;
  // Con los brazos escalonados se resuelve también a la vez (con la misma duración) y se queda la que menos mueve la regla
  // de una muestra a la siguiente (la decisión de escalonar se tomó al armar la línea, con piezas sencillas): así
  // escalonar nunca deja algo peor que no hacerlo.
  if (escalon) {
    // (y con el otro orden: si con él la regla mueve menos, ese es el que de verdad no choca)
    const otro = { ...escalon, lider: 1 - escalon.lider, razon: "primero el otro: con la regla del cuerpo, así se mueve menos" };
    const opciones = [[escalon, "como se decidió"], [otro, "otro orden"], [null, "a la vez"]]
      .map(([e, nombre]) => ({ r: resolverTransicionCon(desde, destino, dur, esqueleto, e), nombre })).filter((o) => o.r);
    if (!opciones.length) return null;
    // (de cada muestra contra la de al menos 1/90 s antes: las que agregó afinar están muy juntas y exageraban el brinco)
    const brinco = (r) => {
      let max = 0;
      for (let k = 1; k < r.tiempos.length; k++) {
        let j = k - 1;
        while (j > 0 && r.tiempos[k] - r.tiempos[j] < 1 / 90) j--;
        const dt = Math.max(r.tiempos[k] - r.tiempos[j], 1e-9);
        for (const i of [0, 1]) max = Math.max(max, norma(restar(r.correcciones[k][i], r.correcciones[j][i])) / dt);
      }
      return max;
    };
    const total = (r) => r.correcciones.reduce((t, c) => t + norma(c[0]) + norma(c[1]), 0) / r.correcciones.length;
    // la que menos rápido cambia lo que mueve la regla (lo que se ve como brinco) y, casi igual, la que menos mueve; a
    // igualdad, la decidida (primero el que cruza)
    const costo = (o) => brinco(o.r) + 2 * total(o.r);
    let elegido = opciones[0];
    for (const o of opciones.slice(1)) if (costo(o) < 0.6 * costo(elegido)) elegido = o;
    elegido.r.escalonado = Boolean(elegido.r.escalon);
    elegido.r.opcionEscalon = elegido.nombre;
    return elegido.r;
  }
  return resolverTransicionCon(desde, destino, dur, esqueleto, null);
}

/** resolverTransicion con un escalón dado (o ninguno). */
function resolverTransicionCon(desde, destino, dur, esqueleto, escalon) {
  const n = Math.max(4, Math.ceil(dur * MUESTRAS_TRANSICION));
  const tiempos = Array.from({ length: n + 1 }, (_, j) => (dur * j) / n);
  const lados = Object.entries(esqueleto.brazos);
  const extremo = (pose) => {
    let codos = [0, 1].map((m) => pose.codos?.[m] ?? (pose.codosEntre || pose.alfasLetra?.[m] != null ? calcularBrazo(pose, esqueleto, lados[m][0], lados[m][1], {}).codo : null));
    if (codos.some((c) => !c)) {
      const quieta = fijarCodos(copiarPose(pose), esqueleto).codos ?? [null, null];
      codos = codos.map((c, m) => c ?? quieta[m]);
    }
    // y el brazo como se dibuja en ese extremo: el ángulo del codo desde el polo (con la corrección de la pose), su
    // mano y su antebrazo (para colocarEnTransicion)
    const dibujados = lados.map(([lado, br], m) => (codos[m] ? calcularBrazo(pose, esqueleto, lado, br, { codo: codos[m] }) : null));
    return { correcciones: pose.correcciones ?? [null, null], codos, alfas: dibujados.map((b) => b?.alfa ?? null), dibujados };
  };
  const [inicio, fin] = [extremo(desde), extremo(destino)];
  // La mano en la transición: sus ángulos respecto al antebrazo dibujado, mezclados entre los de los dos extremos.
  const extremos = lados.map(([lado, br]) => {
    const [a, b] = [inicio.dibujados[br.mano], fin.dibujados[br.mano]];
    if (!a?.mano || !b?.mano) return null;
    const [ea, eb] = [a, b].map((x) => extremoDeTransicion(x.mano.puntos, { hombro: x.hombro, codo: x.codo, muneca: x.muneca, derecha: lado === "der" }));
    return { Fa: ea.F, Fb: eb.F, Aa: ea.A, Ab: eb.A };
  });
  const manos = [0, 1].map((m) => extremos[lados.findIndex(([, br]) => br.mano === m)]);
  // (con los brazos escalonados, cada uno con su rampa: mezclarEscalonado)
  const poseEn = (t) => {
    const pose = mezclarEscalonado(desde, destino, t, dur, escalon, esqueleto);
    return Object.assign(pose, { enTransicion: true, manoTransicion: { extremos: manos, s: pose.rampas } });
  };
  const poses = tiempos.map(poseEn);
  const r = resolverCruces(poses, tiempos, { ...contextoCruces(esqueleto), poseEn }, { inicio, fin, rampas: poses.map((p) => p.rampas) });

  // (con los instantes que se agregaron al afinar, en orden)
  const todas = [...tiempos.map((t, j) => ({ t, correcciones: r.correcciones[j], codos: r.codos[j], orden: r.ordenes[j] })), ...r.extras].sort((a, b) => a.t - b.t);
  return {
    tiempos: todas.map((x) => x.t), correcciones: todas.map((x) => x.correcciones), codos: todas.map((x) => x.codos), ordenes: todas.map((x) => x.orden),
    manos, escalon, grupos: r.grupos, imposibles: r.imposibles,
  };
}

// ---------- N18 · Escalonar los brazos cuando una transición los cruza (idea de la integrante) ----------
//
// Antes de mover los brazos, al armar la línea, se revisa con las poses de los dos extremos si en el camino los brazos
// se cruzan o chocan (con cápsulas sencillas de brazo, antebrazo y mano: es rápido). Si sí, no se mueven a la vez: primero
// sube y se acomoda el brazo que cruza (el que pasa al otro lado del cuerpo, o el de adelante según la profundidad del
// clip) y un poco después el otro, así nunca pasan por el mismo lugar al mismo tiempo. Al regresar al reposo o pasar a
// otra seña, igual: primero el que cruza, que así se quita primero. Se prueba con la geometría que ese orden no choque
// en el camino; si el otro orden es el que no choca (o choca menos), se usa ese. El retraso es el más corto que alcanza
// (RETRASOS), solo alarga la transición (el clip no cambia de ritmo) y se calcula al armar la línea: es igual a
// cualquier cuadros por segundo y con «Repetir». La regla del cuerpo (colision.js) sigue valiendo en cada cuadro.
const RETRASOS = [0.06, 0.1, 0.14, 0.18, 0.22, 0.26]; // s
const CHOQUE_EN_CAMINO = 0.003; // m: lo que se meten uno en otro más que esto cuenta (choqueEnCamino)
const AREA_PARA_ESCALONAR = 0.0003; // m·s: con menos (p. ej. 3 mm durante 0.1 s), no hace falta escalonar
const MUESTRAS_ESCALON = 16;

/** Las rampas (0–1) de cada mano en el tiempo t de una transición de `dur` s; con `escalon` {lider, retraso}, el otro brazo empieza `retraso` s después. */
function rampasDe(t, dur, escalon) {
  const u = (x) => suave(Math.min(Math.max(x, 0), 1));
  if (!escalon) { const x = u(t / dur); return [x, x]; }
  const T = dur - escalon.retraso;
  const r = [0, 0];
  r[escalon.lider] = u(t / T);
  r[1 - escalon.lider] = u((t - escalon.retraso) / T);
  return r;
}

/**
 * La pose de una transición en el tiempo t: mezclarPoses con la rampa de cada brazo (rampasDe). El cuerpo y el brazo que
 * va primero, con la suya; el codo, la muñeca y la mano del otro, con la del otro. Deja `rampas` en la pose.
 */
function mezclarEscalonado(a, b, t, dur, escalon, esqueleto) {
  const s = rampasDe(t, dur, escalon);
  if (!escalon) return Object.assign(mezclarPoses(a, b, s[0]), { rampas: s });
  const m = 1 - escalon.lider;
  const pose = mezclarPoses(a, b, s[escalon.lider]);
  const otra = mezclarPoses(a, b, s[m]);
  const br = Object.values(esqueleto.brazos).find((x) => x.mano === m);
  pose.cuerpo[br.codo] = otra.cuerpo[br.codo];
  pose.cuerpo[br.muneca] = otra.cuerpo[br.muneca];
  for (const campo of ["manos", "dedos", "dedosRegla", "guias", "marcosRef", "limites", "limitesGiro", "correcciones", "desplazamientos", "antebrazos", "codosTabla"]) { // (ronda 3: también el antebrazo del plan y el codo de la tabla, que limitan la mano: sin ellos, al terminar la rampa del primero la mano del otro daba un giro)
    if (!pose[campo] && !otra[campo]) continue;
    pose[campo] = [...(pose[campo] ?? [null, null])];
    pose[campo][m] = otra[campo]?.[m] ?? null;
  }
  pose.rampas = s;
  return pose;
}

/** Hombro, codo, muñeca y mano de cada brazo de una pose (de los datos, sin la regla), y la escala. */
function brazosSencillos(pose, esqueleto) {
  const p = (mp) => esqueleto.p(pose, mp);
  const k = norma(restar(p(11), p(12))) / 0.36;
  const brazos = [null, null];
  for (const br of Object.values(esqueleto.brazos)) {
    const d = pose.desplazamientos?.[br.mano] ?? [0, 0, 0];
    brazos[br.mano] = { hombro: pose.cuerpo[br.hombro], codo: pose.cuerpo[br.codo], muneca: sumar(pose.cuerpo[br.muneca], d), mano: pose.manos[br.mano]?.map((q) => sumar(q, d)) ?? null };
  }
  return { brazos, k };
}

/**
 * Cuánto se meten los dos brazos uno en otro en el camino de `a` a `b` (poses sencillas) con el escalón dado, en
 * MUESTRAS_ESCALON muestras: {max (m), area (m·s: lo que se meten más de CHOQUE_EN_CAMINO, por el tiempo que dura)}.
 */
function choqueEnCamino(a, b, dur, escalon) {
  let max = -Infinity;
  let area = 0;
  // (lo que ya se tocan en los extremos no cuenta: de cada muestra se resta lo de los extremos, mezclado)
  const extremo = (x) => Math.max(0, honduraDeCapsulas(capsulasDeBrazos(x.brazos, x.k, PALMA_AVATAR)));
  const [ea, eb] = [extremo(a), extremo(b)];
  for (let j = 0; j <= MUESTRAS_ESCALON; j++) {
    const s = rampasDe((dur * j) / MUESTRAS_ESCALON, dur, escalon);
    const brazos = [0, 1].map((m) => {
      const [x, y] = [a.brazos[m], b.brazos[m]];
      const mano = x.mano && y.mano ? x.mano.map((q, i) => mezclar(q, y.mano[i], s[m])) : null;
      return { hombro: mezclar(x.hombro, y.hombro, s[m]), codo: mezclar(x.codo, y.codo, s[m]), muneca: mezclar(x.muneca, y.muneca, s[m]), mano };
    });
    const prof = honduraDeCapsulas(capsulasDeBrazos(brazos, a.k, PALMA_AVATAR));
    max = Math.max(max, prof);
    const u = j / MUESTRAS_ESCALON;
    area += (Math.max(0, prof - Math.max(ea * (1 - u), eb * u) - CHOQUE_EN_CAMINO) * dur) / MUESTRAS_ESCALON;
  }
  return { max, area };
}

/**
 * Qué brazo cruza (índice de mano) en una pose sencilla: el que pasa al otro lado del cuerpo (su muñeca más allá del
 * centro, hacia el lado del otro brazo); si los dos o ninguno, el de adelante según la profundidad de las manos.
 */
function brazoQueCruza({ brazos }) {
  const pasa = brazos.map((b, m) => (m === 0 ? -b.muneca[0] : b.muneca[0])); // (x es la izquierda de la persona; la mano 0 es la izquierda)
  if (pasa[0] > 0.02 !== pasa[1] > 0.02) return pasa[0] > pasa[1] ? 0 : 1;
  const z = brazos.map((b) => (b.mano ? (b.muneca[2] + b.mano.reduce((t, q) => t + q[2], 0) / b.mano.length) / 2 : b.muneca[2]));
  return z[0] >= z[1] ? 0 : 1;
}

/**
 * Si en la transición de `desde` a `hasta` (poses sencillas de los datos, sin la regla) los brazos se meten uno en otro
 * en el camino: {lider (la mano que va primero), retraso, cruza (la que cruza), razon, choque}; si no, null. Se compara
 * lo que se meten por el tiempo que dura (choqueEnCamino): moverlos a la vez, primero el que cruza o primero el otro,
 * con el retraso más corto que da casi todo lo que se puede ganar. Ver arriba.
 */
function escalonDeTransicion(desde, hasta, dur, esqueleto) {
  if (!OPCIONES_CRUCES.activo || !OPCIONES_CRUCES.escalonar || OPCIONES_CRUCES.soloLargos || !desde || !hasta) return null;
  const [a, b] = [brazosSencillos(desde, esqueleto), brazosSencillos(hasta, esqueleto)];
  if (!a.brazos.every(Boolean) || !b.brazos.every(Boolean)) return null;
  const aLaVez = choqueEnCamino(a, b, dur, null);
  if (aLaVez.area < AREA_PARA_ESCALONAR) return null; // en el camino casi no se meten uno en otro
  // qué brazo cruza: en el extremo más cruzado (el de la seña)
  const tocan = (x) => honduraDeCapsulas(capsulasDeBrazos(x.brazos, x.k, PALMA_AVATAR));
  const cruzado = (x) => Math.max(-x.brazos[0].muneca[0], x.brazos[1].muneca[0], tocan(x));
  const cruza = brazoQueCruza(cruzado(b) >= cruzado(a) ? b : a);
  const mejorCon = (lider) => {
    const opciones = RETRASOS.map((retraso) => ({ lider, retraso, ...choqueEnCamino(a, b, dur + retraso, { lider, retraso }) }));
    const minimo = Math.min(...opciones.map((o) => o.area));
    return opciones.find((o) => o.area <= minimo + 0.1 * Math.max(0, aLaVez.area - minimo) + 1e-12); // el más corto que da casi todo
  };
  const [primero, otro] = [mejorCon(cruza), mejorCon(1 - cruza)];
  // por omisión, primero el que cruza; el otro orden solo si se mete bastante menos
  let elegido = primero;
  let razon = primero.area < 1e-6 ? "primero el que cruza: así no se tocan en el camino" : "primero el que cruza: así se tocan menos en el camino";
  if (otro.area < 0.8 * primero.area - 1e-5) {
    elegido = otro;
    razon = otro.area < 1e-6 ? "primero el otro: si va primero el que cruza, chocan en el camino; así no" : "primero el otro: si va primero el que cruza, chocan más en el camino";
  }
  if (elegido.area > 0.7 * aLaVez.area) return null; // escalonar casi no ayuda
  return { lider: elegido.lider, retraso: elegido.retraso, cruza, razon, choque: { aLaVez: aLaVez.area, escalonado: elegido.area, otroOrden: (elegido === primero ? otro : primero).area } };
}

// N18: las transiciones ya resueltas, por pareja de poses (las de un clip y el reposo no cambian): repetir una frase
// no vuelve a resolverlas.
const TRANSICIONES = new WeakMap();

/** resolverTransicion, guardada por pareja (desde, destino) y duración. */
function transicionGuardada(desde, destino, dur, esqueleto, escalon = null) {
  let porDestino = TRANSICIONES.get(desde);
  if (!porDestino) TRANSICIONES.set(desde, (porDestino = new WeakMap()));
  const guardadas = porDestino.get(destino) ?? new Map();
  porDestino.set(destino, guardadas);
  const clave = `${dur}|${escalon ? `${escalon.lider},${escalon.retraso}` : "-"}`;
  if (!guardadas.has(clave)) guardadas.set(clave, resolverTransicion(desde, destino, dur, esqueleto, escalon));
  return guardadas.get(clave);
}

/** La pose de una transición con lo que resolvió resolverTransicion, en su tiempo t (interpolado). */
function conPlanDeTransicion(pose, plan, t) {
  if (!plan) return pose;
  const { tiempos } = plan;
  // la muestra de antes de t (las muestras no van parejas: al afinar se agregaron algunas)
  const tt = Math.min(Math.max(t, 0), tiempos.at(-1));
  let [bajo, alto] = [0, tiempos.length - 1];
  while (alto - bajo > 1) { const m = (bajo + alto) >> 1; if (tiempos[m] <= tt) bajo = m; else alto = m; }
  const j = Math.min(bajo, tiempos.length - 2);
  const w = Math.min(Math.max((tt - tiempos[j]) / Math.max(tiempos[j + 1] - tiempos[j], 1e-9), 0), 1);
  pose.correcciones = [0, 1].map((m) => mezclar(plan.correcciones[j][m], plan.correcciones[j + 1][m], w));
  delete pose.codos;
  pose.codosEntre = { a: plan.codos[j], b: plan.codos[j + 1], t: w };
  pose.enTransicion = true;
  pose.manoTransicion = { extremos: plan.manos, s: rampasDe(t, tiempos.at(-1), plan.escalon) };
  pose.ordenRegla = plan.ordenes?.[w < 0.5 ? j : j + 1] ?? plan.ordenes?.[j] ?? null;
  return pose;
}

/**
 * Los clips de todas las glosas; los de la tabla para señalar (ACTIVAS, de un origen probado) van corregidos.
 * `armados`: (Parte 8) los que ya armó crearPreparacionPorPartes, en trozos.
 */
function prepararClips(datos, esqueleto, relajada, armados = null) {
  const opciones = { fps: datos.fps, formas: { indice: datos.letras?.D?.mano ?? null } };
  const clips = new Map(Object.entries(datos.glosas).map(([g, glosa]) =>
    [g, armados?.get(g) ?? prepararClip(glosa, esqueleto, relajada, entradaDeTabla(g, glosa.origen), opciones)]));
  // N18: quien pide un clip lo recibe ya planeado (clips.values() da los clips sin planear, para el encuadre).
  const tomar = clips.get.bind(clips);
  clips.get = (glosa) => planearSiFalta(tomar(glosa));
  // (Parte 8) si el clip ya está planeado (pedirlo no calcula nada), y poner el que planeó el worker
  clips.listo = (glosa) => !tomar(glosa)?.pendiente;
  clips.instalar = (glosa, clip) => { clips.set(glosa, clip); };
  return clips;
}

/**
 * N18: un brazo como se dibuja, sin three.js: {lado, br, hombro, hombros, k, codo, muneca, mano, alfa, largos,
 * munecaTabla}. La muñeca es la de los datos más lo que la mueven la tabla para señalar (desplazamientos) y la
 * separación de colision.js (correcciones), dentro del alcance del brazo; el codo, con los largos fijos del
 * esqueleto, el que guardó el plan (codos, llevado al círculo de los largos fijos), el recorrido de una corrida de
 * letras (alfasLetra, construirLinea) o, si no hay, el de codoNatural desde el del cuadro anterior; luego la mano: en
 * una transición armada por construirLinea, puesta respecto a este antebrazo (manoTransicion), y dentro de sus
 * topes (limites.js).
 * `opciones`: {alfaAnterior, correccion (en vez de la de la pose), codo (punto, en vez del de la pose), alfa
 * (en vez del codo), buscar (codoNatural aunque haya plan), paso, soloCerca, choque (colision.js:
 * (brazo) → costo del codo)}.
 */
function calcularBrazo(pose, esqueleto, lado, br, opciones = {}) {
  const p = (mp) => esqueleto.p(pose, mp);
  const hombros = medio(p(11), p(12));
  const k = norma(restar(p(11), p(12))) / 0.36;
  const [hombro, codoDatos, munecaDatos] = [br.hombro, br.codo, br.muneca].map((j) => pose.cuerpo[j]);
  // (los fijos del esqueleto o, si los datos no vienen de un esqueleto de largos fijos, los de esta pose)
  const largos = esqueleto.largos[lado] ?? { brazo: norma(restar(codoDatos, hombro)), antebrazo: norma(restar(munecaDatos, codoDatos)) };
  // (ronda 4: la regla del cuerpo resuelve con los dedos sin la forma estable, `paraRegla`; se dibujan los estables)
  const dedos = (opciones.paraRegla ? pose.dedosRegla?.[br.mano] : null) ?? pose.dedos?.[br.mano];
  let mano = pose.manos[br.mano] && (dedos ? manoConAngulos(pose.manos[br.mano], { derecha: lado === "der", palma: PALMA_AVATAR }, dedos)
    : anatomizar(pose.manos[br.mano], { derecha: lado === "der", palma: PALMA_AVATAR }));
  const base = { lado, br, hombro, hombros, k, largos, izquierda: lado === "izq", polo: POLO_CODO[lado] };
  if (!mano) return { ...base, codo: codoDatos, muneca: munecaDatos, mano: null, alfa: null };
  // La muñeca: la tabla (con el alcance de antes, 98 %) y la separación, sin pasar del alcance del brazo.
  const desplazamiento = pose.desplazamientos?.[br.mano] ?? null;
  const correccion = opciones.correccion !== undefined ? opciones.correccion : pose.correcciones?.[br.mano] ?? null;
  let d = [0, 0, 0];
  if (desplazamiento) d = sumar(desplazamiento, acercarAlAlcance(sumar(munecaDatos, desplazamiento), hombro, largos.brazo + largos.antebrazo));
  const munecaTabla = sumar(munecaDatos, d); // (sin la separación: colision.js guarda lo que la separación mueve de verdad)
  if (correccion) d = sumar(d, correccion);
  d = sumar(d, acercarAlAlcance(sumar(munecaDatos, d), hombro, largos.brazo + largos.antebrazo - 0.002, 1));
  if (norma(d) > 0) mano = { ...mano, puntos: mano.puntos.map((q) => sumar(q, d)) };
  const muneca = mano.puntos[0];
  const guia = OPCIONES_MANO.activo ? guiaDePose(pose, br.mano) : null;
  const [peso, pesoGiro] = [pose.limites?.[br.mano] ?? 1, pose.limitesGiro?.[br.mano] ?? 1];
  const brazo = { hombro, muneca, ...largos, polo: POLO_CODO[lado] };
  const m = br.mano;
  const entre = opciones.codoEntre ?? (pose.codosEntre?.a[m] && pose.codosEntre?.b[m] ? [pose.codosEntre.a[m], pose.codosEntre.b[m], pose.codosEntre.t] : null);
  const planeado = opciones.buscar || opciones.alfa != null ? null
    : opciones.codo ?? pose.codos?.[m] ?? (entre ? codoEntre(brazo, entre[0], entre[1], entre[2]) : null);
  let codo;
  let alfa;
  if (opciones.alfa != null && !opciones.buscar) [codo, alfa] = [codoEnAlfa(brazo, opciones.alfa), opciones.alfa];
  else if (planeado) ({ codo, alfa } = codoCercano(brazo, planeado));
  else if (pose.alfasLetra?.[m] != null && !opciones.buscar) [codo, alfa] = [codoEnAlfa(brazo, pose.alfasLetra[m]), pose.alfasLetra[m]];
  else {
    const elegido = codoNatural({
      ...brazo, ejeMano: unitario(restar(mano.puntos[9], mano.puntos[0])), alfaAnterior: opciones.alfaAnterior ?? null,
      // con el costo de choque de colision.js la caja del torso ya no hace falta
      torso: opciones.choque ? null : TORSO_CODO, ...(opciones.paso ? { paso: opciones.paso } : {}), soloCerca: Boolean(opciones.soloCerca),
      choque: opciones.choque ? opciones.choque({ hombro, hombros, k, muneca }) : null,
      excesoDeMano: OPCIONES_MANO.activo && (peso > 0 || pesoGiro > 0) ? excesoDeMano(mano.puntos, hombro, muneca, lado === "der", guia, topesConPeso(peso, pesoGiro)) : null,
    });
    [codo, alfa] = [elegido.codo, elegido.alfa];
  }
  // En una transición armada por construirLinea, la mano se pone respecto al antebrazo que se dibuja, con sus
  // ángulos mezclados como números entre los de la mano dibujada en cada extremo (limites.js, colocarEnTransicion).
  // En el clip ya viene planeada con el antebrazo dibujado (resolverClip): no se gira al dibujar.
  let marcoRef = marcoDeReferencia(pose, br.mano);
  let guiaUsada = guia;
  const enTransicion = OPCIONES_MANO.activo ? pose.manoTransicion?.extremos?.[m] : null;
  if (enTransicion) {
    const s = pose.manoTransicion.s;
    const puesta = colocarEnTransicion(mano, { hombro, codo, muneca, derecha: lado === "der" }, enTransicion, Array.isArray(s) ? s[m] : s);
    if (puesta) [mano, marcoRef, guiaUsada] = [puesta.mano, puesta.marco, puesta.guia];
  }
  const manoSinTopes = mano; // (para la regla del cuerpo: cuánto se torcería la mano con otro codo, colision.js)
  // Donde la tabla toca o apunta, la mano se limita con el codo de la tabla: si la regla del cuerpo aparta el codo (el brazo
  // entraba en el torso), la mano sigue tocando o apuntando igual.
  const codoMano = peso < 1 && pose.codosTabla?.[m] ? codoCercano(brazo, pose.codosTabla[m]).codo : codo;
  mano = OPCIONES_MANO.activo
    ? limitarMano(mano, { hombro, codo: codoMano, muneca, derecha: lado === "der", guia: guiaUsada, peso, pesoGiro, marcoRef })
    : limitarMuneca(mano, codoMano, muneca);
  return { ...base, codo, muneca, mano, alfa, munecaTabla, manoSinTopes, guia: guiaUsada };
}

// N18: cuántas veces la regla del cuerpo tuvo que acomodar algo al dibujar, y cuánto (para medir). `quedan`: cuadros en que
// con ARREGLO_AL_DIBUJAR no alcanzó (y `hondo`, lo más que quedó dentro).
const REGLA_AL_DIBUJAR = { cuadros: 0, veces: 0, maximo: 0, quedan: 0, hondo: 0 };
const CONTEXTOS = new WeakMap();

/**
 * N18: la regla del cuerpo también en lo que de verdad se dibuja, como red de milímetros. Casi siempre ya se cumple (se
 * resolvió al preparar el clip y la transición, con las muestras de en medio que hicieron falta). Si al interpolar algo
 * entra, se arregla aquí solo si basta mover la muñeca a lo más ARREGLO_AL_DIBUJAR (arregloChico de colision.js); nunca un
 * empuje grande ni distinto según los cuadros por segundo (ronda 3: antes llegaba a mover 20 cm en un cuadro y el
 * siguiente ya no, y eso era un brinco).
 */
function reglaAlDibujar(brazos, pose, esqueleto) {
  if (!OPCIONES_CRUCES.alDibujar || !brazos.some((b) => b.mano)) return brazos;
  let ctx = CONTEXTOS.get(esqueleto);
  if (!ctx) CONTEXTOS.set(esqueleto, (ctx = contextoCruces(esqueleto)));
  REGLA_AL_DIBUJAR.cuadros++;
  const refs = brazos.map((b) => (b.mano ? { ...b, piezas: piezasDeEstado(b, PALMA_AVATAR) } : null));
  const cuerpos = cuerposDeRegla(ctx.fijo(pose));
  const fijas = [0, 1].map((i) => ctx.bloqueo(pose, i) >= 1);
  const hondo = honduraDePose(refs, cuerpos, fijas);
  if (hondo <= 0) return brazos;
  REGLA_AL_DIBUJAR.veces++;
  const arreglo = arregloChico(refs, cuerpos, fijas, pose.ordenRegla ?? null, ARREGLO_AL_DIBUJAR);
  if (!arreglo) {
    REGLA_AL_DIBUJAR.quedan++;
    REGLA_AL_DIBUJAR.hondo = Math.max(REGLA_AL_DIBUJAR.hondo, hondo);
    REGLA_AL_DIBUJAR.registro?.push({ queda: hondo });
    return brazos;
  }
  const lados = Object.entries(esqueleto.brazos);
  return brazos.map((b, i) => {
    const x = arreglo[i];
    if (!b.mano || !x || (norma(x.d) < 1e-6 && Math.abs((x.alfa ?? 0) - (b.alfa ?? 0)) < 1e-9)) return b;
    REGLA_AL_DIBUJAR.maximo = Math.max(REGLA_AL_DIBUJAR.maximo, norma(x.d));
    REGLA_AL_DIBUJAR.registro?.push({ i, mueve: norma(x.d), hondo });
    const m = lados[i][1].mano;
    return calcularBrazo(pose, esqueleto, lados[i][0], lados[i][1], { correccion: sumar(pose.correcciones?.[m] ?? [0, 0, 0], x.d), alfa: x.alfa });
  });
}

// ---------- N18, Parte 8 · Lo que la página y el worker preparan igual ----------

/** Lo que identifica unas animaciones sin compararlas todas (la página y el worker deben tener las mismas). */
function huellaDeDatos(datos) {
  const glosas = Object.values(datos.glosas);
  return { glosas: glosas.length, cuadros: glosas.reduce((s, g) => s + g.cuadros.length, 0), fps: datos.fps };
}

/**
 * Lo que crearAvatar arma antes de la escena, sin three.js: el esqueleto, el reposo, los clips (cada uno se planea la
 * primera vez que se pide) y la línea de tiempo (construirLinea). Corre igual en la página (avatar.js, segundo_plano.js)
 * y en el worker (preparar_worker.js): con los mismos datos y los mismos tokens, las dos líneas son iguales.
 * `fijarVisible(pose)`: desde qué pose sale la próxima línea (la que el avatar tiene en pantalla).
 * `partes`: (Parte 8) {esqueleto, relajada, armados} que ya armó crearPreparacionPorPartes.
 */
function crearPreparacion(datos, partes = {}) {
  const esqueleto = partes.esqueleto ?? crearEsqueleto(datos);
  const letras = datos.letras ?? {};
  const conMovimiento = new Set(datos.letras_con_movimiento ?? []);
  const manoGenerica = (letras.B ?? Object.values(letras)[0])?.mano ?? null;
  const relajada = partes.relajada ?? manoRelajada(PALMA_AVATAR);
  const reposo = crearReposo(datos, esqueleto, relajada);
  const clips = prepararClips(datos, esqueleto, relajada, partes.armados);
  const fps = datos.fps;
  let poseVisible = reposo.pose;

  // ----- Deletreo -----

  function poseDeLetra(forma, desplazamiento) {
    const pose = copiarPose(reposo.pose);
    const br = esqueleto.brazos.der;
    const hombro = pose.cuerpo[br.hombro];
    const objetivo = sumar(sumar(hombro, ESPACIO_DELETREO), desplazamiento);
    const { codo, muneca } = codoIK(hombro, objetivo, reposo.brazo, reposo.antebrazo, POLO_CODO.der);
    pose.cuerpo[br.codo] = codo;
    pose.cuerpo[br.muneca] = muneca;
    pose.manos[br.mano] = forma && forma.map((q) => sumar(muneca, restar(q, forma[0])));
    // N18: la letra conserva su forma y su orientación (peso 0 de los topes nuevos) y se mezcla con su
    // propio antebrazo, así el paso de una seña a una letra une números y no brinca.
    pose.limites = [1, 1];
    pose.limites[br.mano] = 0;
    pose.limitesGiro = [1, 1];
    pose.limitesGiro[br.mano] = 0;
    pose.antebrazos = [...(pose.antebrazos ?? [null, null])];
    pose.antebrazos[br.mano] = { hombro, codo, muneca };
    if (pose.dedos) pose.dedos[br.mano] = null;
    if (pose.dedosRegla) pose.dedosRegla[br.mano] = null; // (ronda 4)
    if (pose.marcosRef) pose.marcosRef[br.mano] = null;
    if (pose.guias) pose.guias[br.mano] = null;
    // N18: la letra no tiene plan de codo (se busca al dibujar, como antes) y su mano no se separa
    pose.esLetra = true;
    if (pose.codos) pose.codos[br.mano] = null;
    delete pose.codosEntre;
    if (pose.correcciones) pose.correcciones[br.mano] = null;
    return pose;
  }

  function piezasDeLetra(letra) {
    if (conMovimiento.has(letra)) {
      const forma = letras[BASE_DE_MOVIMIENTO[letra]]?.mano ?? manoGenerica;
      return [{ forma, trazo: TRAZOS[letra], letra, nota: "trazo aproximado" }];
    }
    if (letras[letra]) return [{ forma: letras[letra].mano, letra }];
    if (DIGRAFOS.has(letra)) {
      const nota = `${letra} no tiene forma en los datos: se deletrea ${[...letra].join(" + ")}`;
      return [...letra].flatMap(piezasDeLetra).map((pieza) => ({ ...pieza, letra, nota }));
    }
    return [{ forma: manoGenerica, letra, nota: `sin forma de mano para «${letra}»` }];
  }

  // ----- Línea de tiempo: segmentos {dur, pose(t), token, letra, nota} -----

  // N18: la línea se arma sin planear nada: cada segmento se prepara (su clip y su transición sin cruces, que es lo
  // que tarda) la primera vez que se dibuja, o antes, en los ratos libres (prepararEnEspera). Así darle
  // «reproducir» a una frase larga no congela la página: antes tardaba hasta 1 s en un teléfono lento.
  // (Parte 8) Cada segmento dice si ya está listo (`listo()`: dibujarlo no calcula nada) y puede recibir lo que preparó el
  // worker (`instalar`, `resultado`): la página y el worker arman la misma línea con los mismos tokens y desde la misma pose.
  function construirLinea(tokens) {
    const segmentos = [];
    const visible = poseVisible;
    let ultima = () => visible; // (las poses de los extremos, como funciones: se piden al preparar)
    let ultimaCruda = visible; // (y la de los datos, sin preparar: para decidir al armar la línea si se escalonan los brazos)
    let ultimaEsLetra = Boolean(visible.esLetra);
    // (Parte 8) cómo se llama la última pose si es una de siempre (el reposo, o el inicio o el final de una glosa): una
    // transición entre dos de esas, con la misma duración y el mismo escalón, es la misma en cualquier frase (`clave`), y la
    // página guarda la que le mandó el worker con ese nombre (así «Repetir» no espera al worker)
    let ultimaClave = visible === reposo.pose ? "reposo" : null;
    // N18: los segmentos de letras sin codo guardado (las letras sostenidas y el cambio de una letra a otra) buscan el
    // codo con codoNatural desde el del cuadro anterior; ese camino se recorre una vez, en muestras de 1/60 s del
    // tiempo de la línea (preparar), y al dibujar se interpola: a 60 cuadros por segundo es lo mismo que antes, y
    // a otros cuadros por segundo o velocidades ya no cambia (antes el codo cambiaba hasta 23 cm en la Ñ).
    const corridas = [];
    const enCorrida = (segmento, conLetra) => {
      if (!conLetra) return;
      let c = corridas.at(-1);
      if (!c || c.ultimo !== segmentos.length - 2) corridas.push((c = { primero: segmentos.length - 1, ultimo: null, muestras: null }));
      c.ultimo = segmentos.length - 1;
      segmento.corrida = c;
    };
    const irA = (destino, dur0, info, { esLetra = false, cruda = null, clave = null } = {}) => {
      const [desdeDe, destinoDe] = [ultima, destino];
      // N18: si los brazos se cruzan en el camino, van escalonados (primero el que cruza): la transición dura `retraso` más
      const escalon = escalonDeTransicion(ultimaCruda, cruda, dur0, esqueleto);
      const dur = dur0 + (escalon?.retraso ?? 0);
      let preparado = null;
      const preparar = () => {
        if (preparado) return preparado;
        const [desde, hasta] = [desdeDe(), destinoDe()];
        // N18: la transición sin cruces, resuelta una vez (colision.js) y no por cuadro dibujado
        return (preparado = { desde, hasta, plan: transicionGuardada(desde, hasta, dur, esqueleto, escalon) });
      };
      const segmento = { dur, preparar, escalon, base: (t) => { const { desde, hasta, plan } = preparar(); return conPlanDeTransicion(mezclarEscalonado(desde, hasta, t, dur, plan ? plan.escalon : escalon, esqueleto), plan, t); }, ...info };
      // (Parte 8) la transición ya resuelta, aquí o en el worker
      Object.assign(segmento, { listo: () => preparado !== null, resultado: () => preparado, instalar: (r) => { preparado = r; } });
      segmento.clave = ultimaClave && clave ? `${ultimaClave}>${clave}|${dur}|${escalon ? `${escalon.lider},${escalon.retraso}` : "-"}` : null;
      ultimaClave = clave;
      segmentos.push(segmento);
      enCorrida(segmento, esLetra && ultimaEsLetra);
      [ultima, ultimaEsLetra, ultimaCruda] = [destino, esLetra, cruda];
    };
    const sostener = (dur, pose, info, { preparar = null, esLetra = false, cruda = null, glosa = null, clave = null } = {}) => {
      // (Parte 8) el de una glosa está listo cuando su clip ya está planeado (aquí o en el worker)
      const segmento = { dur, base: pose, preparar, glosa, listo: () => glosa === null || clips.listo(glosa), ...info };
      segmentos.push(segmento);
      enCorrida(segmento, esLetra);
      [ultima, ultimaEsLetra, ultimaCruda, ultimaClave] = [() => segmento.pose(dur), esLetra, cruda, clave];
    };

    tokens.forEach((token, i) => {
      if (token.tipo === "glosa") {
        const clip = () => clips.get(token.glosa); // (se planea la primera vez que se pide)
        const cuadrosDatos = datos.glosas[token.glosa].cuadros;
        const duracion = Math.max(cuadrosDatos.length - 1, 1) / fps;
        irA(() => clip()[0], TRANSICION, { token: i }, { cruda: cuadrosDatos[0], clave: `inicio:${token.glosa}` });
        sostener(duracion, (t) => poseDeClip(clip(), t), { token: i }, { preparar: clip, cruda: cuadrosDatos.at(-1), glosa: token.glosa, clave: `fin:${token.glosa}` });
        return;
      }
      token.letras.flatMap(piezasDeLetra).forEach((pieza, k) => {
        const info = { token: i, letra: pieza.letra, nota: pieza.nota ?? null };
        const enTrazo = (u) => poseDeLetra(pieza.forma, pieza.trazo ? puntoDeTrazo(pieza.trazo, u) : [0, 0, 0]);
        const inicio = enTrazo(0);
        irA(() => inicio, k === 0 ? TRANSICION : CAMBIO_LETRA, info, { esLetra: true, cruda: inicio });
        const dur = pieza.trazo ? LETRA_CON_TRAZO : LETRA;
        sostener(dur, (t) => enTrazo(t / dur), info, { esLetra: true, cruda: pieza.trazo ? enTrazo(1) : inicio });
      });
    });
    irA(() => reposo.pose, A_REPOSO, { token: null }, { cruda: reposo.pose, clave: "reposo" });
    // Dónde empieza cada segmento en la línea, y su pose: la base más, en las corridas de letras, el codo recorrido.
    let inicio = 0;
    for (const segmento of segmentos) {
      segmento.inicio = inicio;
      inicio += segmento.dur;
      const { corrida } = segmento;
      if (!corrida) {
        segmento.pose = segmento.base;
        continue;
      }
      const [prepararAntes, listoAntes] = [segmento.preparar, segmento.listo];
      segmento.preparar = () => { prepararAntes?.(); recorrerCorrida(corrida, segmentos); };
      segmento.listo = () => listoAntes() && corrida.muestras !== null; // (Parte 8: el codo de la corrida, aquí o en el worker)
      segmento.pose = (t) => {
        recorrerCorrida(corrida, segmentos);
        const pose = segmento.base(t);
        pose.alfasLetra = [null, null];
        pose.alfasLetra[esqueleto.brazos.der.mano] = alfaEn(corrida.muestras, segmento.inicio + t);
        return pose;
      };
    }
    return segmentos;
  }

  /** El codo de la mano que deletrea en una corrida de letras: codoNatural cuadro a cuadro, en muestras de 1/60 s. */
  function recorrerCorrida(corrida, segmentos) {
    if (corrida.muestras) return;
    const [lado, br] = ["der", esqueleto.brazos.der];
    const enLinea = (t) => {
      const segmento = segmentos.find((s) => t <= s.inicio + s.dur + 1e-9) ?? segmentos.at(-1);
      return segmento.corrida === corrida ? segmento.base(t - segmento.inicio) : segmento.pose(Math.min(t - segmento.inicio, segmento.dur));
    };
    const [desde, hasta] = [segmentos[corrida.primero].inicio, segmentos[corrida.ultimo].inicio + segmentos[corrida.ultimo].dur];
    // el codo del último cuadro antes de la corrida (como la página a 60 cuadros por segundo)
    let k = Math.ceil(desde * MUESTRAS_LETRA - 1e-9) - 1;
    let alfa = k >= 0 ? calcularBrazo(enLinea(k / MUESTRAS_LETRA), esqueleto, lado, br, {}).alfa : null;
    corrida.muestras = [];
    for (k += 1; k / MUESTRAS_LETRA <= hasta + 1e-9; k++) {
      const t = k / MUESTRAS_LETRA;
      alfa = calcularBrazo(enLinea(t), esqueleto, lado, br, { alfaAnterior: alfa }).alfa;
      corrida.muestras.push([t, alfa]);
    }
  }

  function poseDeClip(clip, t) {
    const f = Math.min(t * fps, clip.length - 1);
    const i = Math.floor(f);
    const [a, b] = [clip[i], clip[Math.min(i + 1, clip.length - 1)]];
    const pose = mezclarPoses(a, b, f - i);
    // N18: el codo guardado de los dos cuadros, girando sobre el círculo de los largos fijos (calcularBrazo); si la regla
    // del cuerpo resolvió también el instante de en medio (b.medio), la corrección y el codo pasan por él.
    let [x, y, w] = [a, b, f - i];
    if (b.subs && b !== a) {
      const marcas = [{ u: 0, ...a }, ...b.subs, { u: 1, ...b }];
      const j = Math.max(0, marcas.findIndex((mk) => mk.u >= w) - 1);
      [x, y] = [marcas[j], marcas[Math.min(j + 1, marcas.length - 1)]];
      w = (w - x.u) / Math.max(y.u - x.u, 1e-9);
      pose.correcciones = [0, 1].map((m) => (x.correcciones?.[m] || y.correcciones?.[m] ? mezclar(x.correcciones?.[m] ?? [0, 0, 0], y.correcciones?.[m] ?? [0, 0, 0], w) : null));
    }
    if (x.codos && y.codos) pose.codosEntre = { a: x.codos, b: y.codos, t: w };
    pose.ordenRegla = (w < 0.5 ? x.ordenRegla ?? y.ordenRegla : y.ordenRegla ?? x.ordenRegla) ?? null;
    return pose;
  }

  return { esqueleto, reposo, relajada, clips, fps, construirLinea, poseDeClip, fijarVisible: (pose) => { poseVisible = pose; } };
}

/**
 * (Parte 8) Deja trabajar a la página (dibujar, atender una tecla) y sigue en cuanto pueda: una tarea normal de un
 * MessageChannel (no espera los 4 ms de un setTimeout anidado). scheduler.yield no sirve aquí: lo que sigue va antes que
 * dibujar, y Chrome solo dibujaba cada 100 ms mientras se armaban los clips.
 */
function cederTurno() {
  return new Promise((seguir) => {
    const { port1, port2 } = new MessageChannel();
    port1.onmessage = () => {
      port1.close();
      seguir();
    };
    port2.postMessage(null);
  });
}

/**
 * (Parte 8) Lo mismo que crearPreparacion, para la página al cargar: armar los clips sin planear tarda unos 0.15 s en
 * node (1 s en un teléfono lento, todo de corrido). Aquí se arman en trozos de `presupuesto` ms y entre uno y otro se
 * espera `ceder()`: la página sigue respondiendo. Los mismos clips, en el mismo orden, con el mismo esqueleto.
 */
async function crearPreparacionPorPartes(datos, { ceder = cederTurno, presupuesto = 8 } = {}) {
  await ceder(); // (que no se sume a la tarea que leyó el JSON)
  const esqueleto = crearEsqueleto(datos);
  const relajada = manoRelajada(PALMA_AVATAR);
  await ceder();
  const opciones = { fps: datos.fps, formas: { indice: datos.letras?.D?.mano ?? null } }; // (las de prepararClips)
  const armados = new Map();
  let t0 = performance.now();
  for (const [g, glosa] of Object.entries(datos.glosas)) {
    armados.set(g, prepararClip(glosa, esqueleto, relajada, entradaDeTabla(g, glosa.origen), opciones));
    if (performance.now() - t0 > presupuesto) {
      await ceder();
      t0 = performance.now();
    }
  }
  await ceder();
  return crearPreparacion(datos, { esqueleto, relajada, armados });
}

// (sin `export function`: herramientas/avatar_sin_navegador.mjs copia las funciones por nombre)
export {
  calcularBrazo, cederTurno, crearPreparacion, crearPreparacionPorPartes, huellaDeDatos, manoMasAlta, PALMA_AVATAR, POLO_CODO, reglaAlDibujar,
  TORSO_CODO,
};
