// Avatar 3D que seña: recibe tokens (glosas y deletreo) y anima un cuerpo estilizado.
//
// Los datos siguen docs/FORMATOS.md: metros, origen entre los hombros, x a la izquierda de la persona, y arriba, z hacia
// la cámara. Es el mismo sistema que el de three.js con la cámara de frente, así que no hay que reflejar nada.
// N18, Parte 8: aquí se dibuja (three.js) y se reproduce la línea de tiempo; preparar las señas (los clips, las
// transiciones, el deletreo) está en preparar.js, y lo que tarda lo hace un worker (segundo_plano.js).

import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";

import {
  anatomizar, codoCercano, codoNatural, cruz, DEDOS, escalar, espejo, fueraDeCapsula, fueraDeElipsoide, limitarMuneca, manoConAngulos, marcoMano,
  medio, mezclar, norma, perpendicular, restar, separarManos, suavizarEmpuje, sumar, unitario,
} from "./cinematica.js";
import { OPCIONES_CRUCES } from "./colision.js";
import {
  APLANADO_TORSO, BRAZO, CARA_UNICA, CUELLO, FINO, PERFIL_PANTALON, PERFIL_TORSO, PIEZAS_CABEZA, RADIO_DEDO, RADIO_NUDILLOS, VOLUMENES_PALMA,
} from "./cuerpo.js";
import { excesoDeMano, guiaDePose, limitarMano, marcoDeReferencia, OPCIONES_MANO, topesConPeso } from "./limites.js";
import { calcularBrazo, cederTurno, manoMasAlta, PALMA_AVATAR, POLO_CODO, reglaAlDibujar, TORSO_CODO } from "./preparar.js";
import { crearSegundoPlanoPorPartes } from "./segundo_plano.js";
import { acercarAlAlcance, fueraDePiezas, marcoCabeza, OPCIONES_SENALAR, piezasEnMundo, radiosDeMuestras } from "./senalar.js";

const RADIO_ANTEBRAZO = BRAZO.antebrazo; // m, con hombros de 0.36 m (se escala con k)
const RADIOS_MUESTRAS = radiosDeMuestras(PALMA_AVATAR); // grosor de cada muestra de la mano, para no hundirla en la cabeza
// El grosor de los dedos (RADIO_DEDO, FINO), el torso y las piezas de la cabeza están en cuerpo.js:
// senalar.js toca y choca con las mismas medidas que se dibujan.

// m sobre el punto de mano más alto de los datos: la mano dibujada es más grande que la medida.
const MARGEN_MANO_ALTA = 0.04;

const COLORES = {
  piel: 0xd9a27e, una: 0xf0c4b0, ropa: 0x3d5a80, pantalon: 0x2f3237, cabello: 0x2b2118, rasgos: 0x2a2226, ojos: 0xf4f1ec,
};

// ---------- Escena de three.js ----------

function crearMateriales() {
  const material = (hex, extra = {}) => new THREE.MeshStandardMaterial({ color: hex, roughness: 0.6, ...extra });
  return {
    piel: material(COLORES.piel, { roughness: 0.5 }),
    ropa: material(COLORES.ropa, { roughness: 0.85 }),
    pantalon: material(COLORES.pantalon, { roughness: 0.9 }),
    cabello: material(COLORES.cabello, { roughness: 0.9 }),
    rasgos: material(COLORES.rasgos, { roughness: 0.3 }),
    una: material(COLORES.una, { roughness: 0.3 }),
    ojos: material(COLORES.ojos, { roughness: 0.25 }),
  };
}

// Torso y pantalón (PERFIL_TORSO y PERFIL_PANTALON de cuerpo.js) como sólidos de revolución: perfil (radio, altura)
// en metros para un ancho de hombros de 0.36 m; luego se aplanan de frente a atrás. La camisa cae
// un poco sobre el pantalón, que sigue más abajo de lo que se ve: el encuadre es de intérprete,
// de la cintura para arriba.
const perfil = (puntos) => puntos.map(([r, y]) => new THREE.Vector2(r, y));

const GEOMETRIA = {
  esfera: new THREE.SphereGeometry(1, 32, 20),
  capsula: new THREE.CapsuleGeometry(1, 1, 8, 16),
  cilindro: new THREE.CylinderGeometry(1, 1, 1, 20),
  falange: new THREE.CylinderGeometry(FINO, 1, 1, 16), // arriba (la punta) más delgada
  antebrazo: new THREE.CylinderGeometry(BRAZO.muneca / BRAZO.antebrazo, 1, 1, 20), // N18: se afina hasta la muñeca
  torso: new THREE.LatheGeometry(perfil(PERFIL_TORSO), 48),
  pantalon: new THREE.LatheGeometry(perfil(PERFIL_PANTALON), 48),
  cabello: new THREE.SphereGeometry(1, 32, 20, 0, Math.PI * 2, 0, Math.PI * PIEZAS_CABEZA.cabello.casquete),
};

function malla(padre, geometria, material) {
  const m = new THREE.Mesh(geometria, material);
  m.castShadow = true;
  m.receiveShadow = true;
  padre.add(m);
  return m;
}

const tmpA = new THREE.Vector3();
const tmpB = new THREE.Vector3();
const EJE_Y = new THREE.Vector3(0, 1, 0);

/** Un cilindro (radio 1, alto 1) de a a b; las uniones las tapan esferas. */
function colocarSegmento(m, a, b, radio) {
  tmpA.set(...a);
  tmpB.set(...b).sub(tmpA);
  const largo = tmpB.length();
  m.position.set(...medio(a, b));
  m.quaternion.setFromUnitVectors(EJE_Y, tmpB.divideScalar(largo || 1));
  m.scale.set(radio, Math.max(largo, 1e-4), radio);
}

function colocarEsfera(m, p, radio) {
  m.position.set(...p);
  m.scale.setScalar(radio);
}

/** Orienta un objeto con la base (x, y, z) dada en coordenadas del mundo. */
function orientarObjeto(objeto, x, y, z) {
  objeto.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(
    new THREE.Vector3(...x), new THREE.Vector3(...y), new THREE.Vector3(...z)));
}

/**
 * Cabeza en coordenadas locales de radio ~1: cráneo, cabello, orejas, ojos, cejas y nariz. Las
 * piezas que se tocan (PIEZAS_CABEZA de cuerpo.js) son las mismas con que senalar.js mide la piel.
 */
function crearCabeza(escena, materiales) {
  const cabeza = new THREE.Group();
  const pieza = (nombre, geometria, material) => {
    const { centro, radios, giroX } = PIEZAS_CABEZA[nombre];
    const m = malla(cabeza, geometria, material);
    m.position.set(...centro);
    m.scale.set(...radios);
    if (giroX !== undefined) m.rotation.x = giroX;
    return m;
  };
  pieza("craneo", GEOMETRIA.esfera, materiales.piel);
  pieza("menton", GEOMETRIA.esfera, materiales.piel);
  pieza("cabello", GEOMETRIA.cabello, materiales.cabello);
  pieza("oreja_izq", GEOMETRIA.esfera, materiales.piel);
  pieza("oreja_der", GEOMETRIA.esfera, materiales.piel);
  for (const lado of [-1, 1]) {
    const ojo = malla(cabeza, GEOMETRIA.esfera, materiales.ojos);
    ojo.position.set(0.3 * lado, 0.08, 0.8);
    ojo.scale.set(0.13, 0.11, 0.08);
    const iris = malla(cabeza, GEOMETRIA.esfera, materiales.rasgos);
    iris.position.set(0.3 * lado, 0.07, 0.87);
    iris.scale.set(0.065, 0.075, 0.03);
    const ceja = malla(cabeza, GEOMETRIA.capsula, materiales.cabello);
    ceja.position.set(0.3 * lado, 0.27, 0.84);
    ceja.rotation.z = Math.PI / 2 + 0.12 * lado;
    ceja.scale.set(0.035, 0.16, 0.035);
  }
  pieza("nariz", GEOMETRIA.esfera, materiales.piel);
  const boca = malla(cabeza, GEOMETRIA.capsula, materiales.rasgos);
  boca.position.set(0, -0.38, 0.8);
  boca.rotation.z = Math.PI / 2;
  boca.scale.set(0.025, 0.14, 0.025);
  escena.add(cabeza);
  return cabeza;
}

// Los volúmenes de la palma (VOLUMENES_PALMA) están en cuerpo.js: colision.js choca con los mismos.

/** Las piezas de una mano: palma de volúmenes suaves, falanges que se afinan y uñas. */
function crearMano(escena, materiales) {
  const piel = () => malla(escena, GEOMETRIA.esfera, materiales.piel);
  return {
    palma: VOLUMENES_PALMA.map(piel),
    nudillos: [0, 1, 2].map(() => malla(escena, GEOMETRIA.cilindro, materiales.piel)),
    falanges: DEDOS.map(() => [0, 1, 2].map(() => malla(escena, GEOMETRIA.falange, materiales.piel))),
    articulaciones: DEDOS.map(() => [0, 1, 2, 3].map(piel)),
    unas: DEDOS.map(() => malla(escena, GEOMETRIA.esfera, materiales.una)),
  };
}

function piezasDeMano(mano) {
  return [...mano.palma, ...mano.nudillos, ...mano.falanges.flat(), ...mano.articulaciones.flat(), ...mano.unas];
}

/** Dibuja la mano ya anatómica ({puntos, palmares} de cinematica.js); izquierda si `esIzquierda`. */
function actualizarMano(mano, anatomica, esIzquierda) {
  for (const m of piezasDeMano(mano)) m.visible = Boolean(anatomica);
  if (!anatomica) return;
  const { puntos, palmares } = anatomica;
  const L = PALMA_AVATAR;
  // Una mano izquierda es el espejo de una derecha, y su marco, el espejo del de esa derecha.
  const marco = marcoMano(esIzquierda ? puntos.map(espejo) : puntos);
  const [x, y, z] = esIzquierda ? marco.map(espejo) : marco;
  const enMano = (v) => sumar(puntos[0], escalar(sumar(sumar(escalar(x, v[0]), escalar(y, v[1])), escalar(z, v[2])), L));
  VOLUMENES_PALMA.forEach(({ centro, radios }, i) => {
    colocarEsfera(mano.palma[i], enMano(centro), 1);
    orientarObjeto(mano.palma[i], cruz(y, z), y, z); // un elipsoide no distingue x de −x
    mano.palma[i].scale.set(...escalar(radios, L));
  });
  [[5, 9], [9, 13], [13, 17]].forEach(([a, b], i) => colocarSegmento(mano.nudillos[i], puntos[a], puntos[b], RADIO_NUDILLOS * L));
  DEDOS.forEach((base, d) => {
    const [radioBase] = RADIO_DEDO[d];
    const radios = [0, 1, 2, 3].map((k) => radioBase * FINO ** k * L);
    for (let k = 0; k < 3; k++) colocarSegmento(mano.falanges[d][k], puntos[base + k], puntos[base + k + 1], radios[k]);
    radios.forEach((r, k) => colocarEsfera(mano.articulaciones[d][k], puntos[base + k], r));
    const [penultimo, punta] = [puntos[base + 2], puntos[base + 3]];
    const largo = unitario(restar(punta, penultimo));
    const dorso = escalar(palmares[d], -1);
    const una = mano.unas[d];
    colocarEsfera(una, sumar(mezclar(penultimo, punta, 0.62), escalar(dorso, radios[3] * 0.72)), 1);
    const lado = cruz(largo, dorso);
    orientarObjeto(una, lado, largo, dorso);
    una.scale.set(radios[3] * 0.78, norma(restar(punta, penultimo)) * 0.42, radios[3] * 0.3);
  });
}

function crearCuerpo(escena) {
  const materiales = crearMateriales();
  return {
    cabeza: crearCabeza(escena, materiales),
    cuello: malla(escena, GEOMETRIA.cilindro, materiales.piel),
    torso: malla(escena, GEOMETRIA.torso, materiales.ropa),
    pantalon: malla(escena, GEOMETRIA.pantalon, materiales.pantalon),
    brazos: ["izq", "der"].map(() => ({
      hombro: malla(escena, GEOMETRIA.esfera, materiales.ropa),
      brazo: malla(escena, GEOMETRIA.cilindro, materiales.ropa),
      codo: malla(escena, GEOMETRIA.esfera, materiales.ropa),
      antebrazo: malla(escena, GEOMETRIA.antebrazo, materiales.piel),
      muneca: malla(escena, GEOMETRIA.esfera, materiales.piel),
      puno: malla(escena, GEOMETRIA.cilindro, materiales.ropa),
    })),
    manos: [crearMano(escena, materiales), crearMano(escena, materiales)],
    alfasCodo: [null, null], // el codo de cada brazo en el cuadro anterior, para que no salte
    empujesCapsula: [null, null], // empuje de cada mano fuera del antebrazo ajeno en el cuadro anterior
  };
}

function actualizarCabeza(cabeza, p) {
  const marco = marcoCabeza(p); // senalar.js: el mismo marco sirve para saber dónde tocar
  cabeza.position.set(...marco.centro);
  cabeza.scale.setScalar(marco.radio);
  orientarObjeto(cabeza, marco.x, marco.arriba, marco.adelante);
  return marco;
}

function actualizarCuerpo(partes, pose, esqueleto) {
  const p = (mp) => esqueleto.p(pose, mp);
  const hombros = medio(p(11), p(12));
  const ancho = norma(restar(p(11), p(12)));
  const k = ancho / 0.36;

  const cabeza = actualizarCabeza(partes.cabeza, p);
  const baseCuello = sumar(hombros, [CUELLO.base[0] * k, CUELLO.base[1] * k, CUELLO.base[2]]);
  colocarSegmento(partes.cuello, baseCuello, sumar(cabeza.centro, escalar(cabeza.arriba, -CUELLO.arriba * cabeza.radio)), CUELLO.radio * k);

  const x = unitario(restar(p(11), p(12)));
  const y = perpendicular(restar(hombros, medio(p(23), p(24))), x, [0, 1, 0]);
  partes.torso.position.set(...hombros);
  orientarObjeto(partes.torso, x, y, cruz(x, y));
  partes.torso.scale.set(k, k, k * APLANADO_TORSO);
  partes.pantalon.position.copy(partes.torso.position);
  partes.pantalon.quaternion.copy(partes.torso.quaternion);
  partes.pantalon.scale.copy(partes.torso.scale);

  const piezasCabeza = piezasEnMundo(cabeza);
  let brazos;
  if (OPCIONES_CRUCES.activo) {
    // N18: largos fijos, la muñeca ya separada (colision.js, por clip y por transición) y el codo del plan.
    brazos = Object.entries(esqueleto.brazos).map(([lado, br], i) => {
      const b = calcularBrazo(pose, esqueleto, lado, br, { alfaAnterior: partes.alfasCodo[i] });
      if (b.mano) partes.alfasCodo[i] = b.alfa;
      return b;
    });
    brazos = reglaAlDibujar(brazos, pose, esqueleto);
    // Red final, de milímetros: la mano fuera de las piezas de la cabeza; el codo la acompaña (mismo
    // ángulo, largos fijos), así el antebrazo no se estira.
    for (const b of brazos) {
      if (!b.mano) continue;
      const d = fueraDePiezas(b.mano.puntos, piezasCabeza, RADIOS_MUESTRAS, cabeza.centro);
      if (norma(d) < 1e-9) continue;
      b.muneca = sumar(b.muneca, d);
      b.mano = { ...b.mano, puntos: b.mano.puntos.map((q) => sumar(q, d)) };
      b.codo = codoCercano({ hombro: b.hombro, muneca: b.muneca, ...b.largos, polo: b.polo }, b.codo).codo;
    }
  } else {
    brazos = actualizarBrazosAntes(partes, pose, esqueleto, cabeza, piezasCabeza, k);
  }

  brazos.forEach(({ lado, br, hombro, codo, muneca, mano }, i) => {
    const piezas = partes.brazos[i];
    actualizarMano(partes.manos[br.mano], mano, lado === "izq");
    const hacia = unitario(restar(hombro, hombros));
    const articulacion = sumar(hombro, escalar(hacia, -BRAZO.adentroHombro * k)); // adentro: el hombro redondea el torso
    colocarEsfera(piezas.hombro, sumar(articulacion, [0, -BRAZO.bajaHombro * k, 0]), BRAZO.hombro * k);
    colocarSegmento(piezas.brazo, articulacion, codo, BRAZO.brazo * k);
    colocarEsfera(piezas.codo, codo, BRAZO.codo * k);
    colocarSegmento(piezas.antebrazo, codo, muneca, RADIO_ANTEBRAZO * k);
    colocarEsfera(piezas.muneca, muneca, BRAZO.muneca * k);
    // Puño de la manga a medio antebrazo: la manga es corta, el resto es piel.
    colocarSegmento(piezas.puno, codo, mezclar(codo, muneca, BRAZO.largoPuno), BRAZO.puno * k);
  });
}

/** Los brazos como antes de N18 (OPCIONES_CRUCES.activo = false): largos de los datos y empujes por cuadro dibujado. */
function actualizarBrazosAntes(partes, pose, esqueleto, cabeza, piezasCabeza, k) {
  const brazos = Object.entries(esqueleto.brazos).map(([lado, br], i) => {
    const [hombro, codoDatos, munecaDatos] = [br.hombro, br.codo, br.muneca].map((j) => pose.cuerpo[j]);
    // N18: los dedos con los ángulos planeados en el clip (limites.js); sin plan (letras, reposo), los de los datos.
    const dedos = pose.dedos?.[br.mano];
    let mano = pose.manos[br.mano] && (dedos ? manoConAngulos(pose.manos[br.mano], { derecha: lado === "der", palma: PALMA_AVATAR }, dedos)
      : anatomizar(pose.manos[br.mano], { derecha: lado === "der", palma: PALMA_AVATAR }));
    let [codo, muneca] = [codoDatos, munecaDatos];
    // Tabla para señalar: senalar.js ya dejó en el clip la mano girada y cuánto se mueve la muñeca
    // para tocar o apuntar. Se mueve antes del codo, que así la acompaña, y sin pasar del 98 % del
    // alcance del brazo (en las transiciones los largos son los de poses mezcladas): más lejos,
    // codoNatural estiraba el antebrazo.
    const desplazamiento = mano && pose.desplazamientos?.[br.mano];
    if (desplazamiento) {
      const movido = sumar(munecaDatos, desplazamiento);
      const d = sumar(desplazamiento, acercarAlAlcance(movido, hombro, norma(restar(codoDatos, hombro)) + norma(restar(munecaDatos, codoDatos))));
      mano = { ...mano, puntos: mano.puntos.map((q) => sumar(q, d)) };
      muneca = mano.puntos[0];
    }
    if (mano) {
      // Los largos son los de los datos aunque la muñeca se mueva: el antebrazo no se estira.
      const guia = OPCIONES_MANO.activo ? guiaDePose(pose, br.mano) : null;
      const [peso, pesoGiro] = [pose.limites?.[br.mano] ?? 1, pose.limitesGiro?.[br.mano] ?? 1];
      const elegido = codoNatural({
        hombro, muneca, ejeMano: unitario(restar(mano.puntos[9], mano.puntos[0])),
        brazo: norma(restar(codoDatos, hombro)), antebrazo: norma(restar(munecaDatos, codoDatos)),
        polo: POLO_CODO[lado], alfaAnterior: partes.alfasCodo[i], torso: TORSO_CODO,
        // N18: el codo se acomoda antes que torcer la mano más allá de sus topes (no en las letras)
        excesoDeMano: OPCIONES_MANO.activo && (peso > 0 || pesoGiro > 0) ? excesoDeMano(mano.puntos, hombro, muneca, lado === "der", guia, topesConPeso(peso, pesoGiro)) : null,
      });
      codo = elegido.codo;
      partes.alfasCodo[i] = elegido.alfa;
      // N18: giro, doblez hacia la palma o el dorso y doblez de lado dentro de los topes humanos, con el
      // antebrazo del plan llevado hacia el dibujado (marcoDeReferencia); la guía (el plan del clip) dice de
      // qué lado está la mano. Las letras y donde la tabla toca o apunta (peso 0), el cono de antes.
      mano = OPCIONES_MANO.activo
        ? limitarMano(mano, { hombro, codo, muneca, derecha: lado === "der", guia, peso, pesoGiro, marcoRef: marcoDeReferencia(pose, br.mano) })
        : limitarMuneca(mano, codo, muneca);
    }
    return { lado, br, hombro, codo, muneca, mano };
  });
  // Al final, ya con la muñeca limitada: una mano que toca la cara o la otra mano se aparta
  // con su muñeca unos centímetros; el codo se queda (el antebrazo cambia de largo imperceptiblemente).
  const mover = (b, d) => {
    b.muneca = sumar(b.muneca, d);
    b.mano = { ...b.mano, puntos: b.mano.puntos.map((q) => sumar(q, d)) };
  };
  const cara = {
    centro: cabeza.centro, ejes: [cabeza.x, cabeza.arriba, cabeza.adelante],
    radios: CARA_UNICA.map((v) => v * cabeza.radio), // el elipsoide único de antes (cráneo con la nariz)
  };
  if (OPCIONES_SENALAR.piezas) {
    // Cada pieza de la cabeza (cráneo, nariz, orejas, cabello) y cada muestra de la mano con su grosor:
    // el elipsoide único se tragaba las orejas y la punta del dedo no podía llegar a tocarlas.
    for (const b of brazos) if (b.mano) mover(b, fueraDePiezas(b.mano.puntos, piezasCabeza, RADIOS_MUESTRAS, cabeza.centro));
  } else {
    for (const b of brazos) if (b.mano) mover(b, fueraDeElipsoide(b.mano.puntos, cara));
  }
  if (brazos.every((b) => b.mano)) {
    // Primero cada mano fuera del antebrazo del otro brazo (con el empuje acotado y suavizado) y
    // luego las manos entre sí. Se probó también recordar la dirección de separación del cuadro
    // anterior: hacía brincar la muñeca al soltarla (brazos a más de 5 m/s de 0 a 21), así que no (N12).
    brazos.forEach((b, i) => {
      const otro = brazos[1 - i];
      const empuje = suavizarEmpuje(fueraDeCapsula(b.mano.puntos, otro.codo, otro.muneca, RADIO_ANTEBRAZO * k), partes.empujesCapsula[i]);
      partes.empujesCapsula[i] = empuje;
      mover(b, empuje);
    });
    separarManos(brazos[0].mano.puntos, brazos[1].mano.puntos).forEach((d, i) => mover(brazos[i], d));
  } else {
    partes.empujesCapsula = [null, null];
  }
  // Separar las manos o sacarlas del antebrazo ajeno puede volver a meterlas en la cabeza (CIEGO,
  // DERECHA): la cabeza se revisa otra vez al final, porque nada debe atravesarla.
  if (OPCIONES_SENALAR.piezas && OPCIONES_SENALAR.cabezaAlFinal) {
    for (const b of brazos) if (b.mano) mover(b, fueraDePiezas(b.mano.puntos, piezasCabeza, RADIOS_MUESTRAS, cabeza.centro));
  }

  return brazos;
}

function crearLuces(escena, centro) {
  escena.add(new THREE.HemisphereLight(0xfff4ea, 0x5a6070, 1.4));
  const principal = new THREE.DirectionalLight(0xffffff, 2.4);
  principal.position.set(0.9, 2.2, 2.4);
  principal.target.position.set(...centro);
  principal.castShadow = true;
  principal.shadow.mapSize.set(2048, 2048);
  Object.assign(principal.shadow.camera, { left: -1, right: 1, top: 1, bottom: -1, near: 0.5, far: 8 });
  principal.shadow.bias = -0.0003;
  principal.shadow.radius = 4;
  const contra = new THREE.DirectionalLight(0xbfd4ff, 1.2); // luz de contorno que separa la figura del fondo
  contra.position.set(-1.5, 1.5, -2);
  escena.add(principal, principal.target, contra);
}

// ---------- El avatar ----------

/**
 * Crea el avatar en `canvas` (async: N18, Parte 8, los clips se arman en trozos para no trabar la página al cargar).
 * `eventos`: alCambiarToken(i | null), alCambiarLetra(letra | null, nota | null),
 * alTerminar(), alPreparar(esperando) (N18, Parte 8: el avatar se quedó esperando lo que prepara el worker, o ya
 * siguió). `opciones` (Parte 8, segundo_plano.js): {fuente (la dirección de las animaciones: el worker las lee él
 * mismo), orden (glosas en orden de uso probable), segundoPlano (false: todo en el hilo principal, como antes)}.
 * Devuelve (una promesa de) {glosasDisponibles, reproducir(tokens), prepararGlosas(glosas), velocidad, enSegundoPlano};
 * los tokens son {tipo: "glosa", glosa} o {tipo: "deletreo", letras: [...]}.
 */
export async function crearAvatar(canvas, datos, eventos, opciones = {}) {
  // N18, Parte 8: el esqueleto, el reposo, los clips y la línea salen de preparar.js; lo que tarda lo prepara el worker
  let linea = null;
  const preparador = await crearSegundoPlanoPorPartes(datos, {
    ...opciones,
    alFallar: (motivo) => {
      console.warn(`Las señas se preparan en la página (sin worker): ${motivo}`);
      if (linea) prepararEnEspera(linea);
    },
  });
  const { esqueleto, reposo, clips } = preparador;
  await cederTurno(); // (armar la escena es otra tarea)

  // Encuadre: de las manos en reposo a la coronilla, o más arriba si alguna seña sube la mano
  // sobre la cabeza (EL, ALTO, APRENDER); el torso sigue bajo el borde.
  const abajo = Math.min(...reposo.pose.manos.flatMap((m) => (m ? m.map((q) => q[1]) : [])),
    esqueleto.p(reposo.pose, 16)[1] - 0.2) - 0.03;
  const cabezaY = Math.max(esqueleto.p(reposo.pose, 0)[1] + 0.16, manoMasAlta(clips) + MARGEN_MANO_ALTA);
  const centro = [0, (cabezaY + abajo) / 2, 0];

  const escena = new THREE.Scene();
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.shadowMap.enabled = true;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  const camara = new THREE.PerspectiveCamera(32, 1, 0.05, 20);
  const distancia = 1.08 * (cabezaY - abajo) / 2 / Math.tan(THREE.MathUtils.degToRad(16));
  camara.position.set(0, centro[1] + 0.05, distancia);
  const controles = new OrbitControls(camara, canvas);
  controles.target.set(...centro);
  Object.assign(controles, { enableDamping: true, enablePan: false, minDistance: 0.8, maxDistance: 6 });

  crearLuces(escena, centro);
  const partes = crearCuerpo(escena);

  new ResizeObserver(() => {
    const { clientWidth: ancho, clientHeight: alto } = canvas;
    renderer.setSize(ancho, alto, false);
    camara.aspect = ancho / alto;
    camara.updateProjectionMatrix();
  }).observe(canvas);

  let poseVisible = reposo.pose;
  // (Parte 8) en ratos libres el worker planea las demás glosas, pero no mientras la página no se ve ni mientras la página
  // lo pide (p. ej. mientras se escribe: así lo que se escribe no espera a que termine una glosa que nadie pidió)
  let ratosLibres = true;
  const actualizarEspera = () => preparador.enEspera(ratosLibres && !globalThis.document?.hidden);
  globalThis.document?.addEventListener("visibilitychange", actualizarEspera);

  // ----- Reproducción -----

  let tiempo = 0;
  let velocidad = 1;
  let actual = { token: null, letra: null, nota: null };
  let pausa = 0; // ms que se fueron en preparar segmentos: no cuentan como tiempo de la animación
  let esperando = false; // (Parte 8) el avatar espera lo que prepara el worker

  /** Prepara un segmento (su clip y su transición) y descuenta lo que tardó del tiempo de la animación. */
  function preparar(segmento) {
    if (!segmento?.preparar) return;
    const t0 = performance.now();
    segmento.preparar();
    pausa += performance.now() - t0;
  }

  /** Prepara los segmentos que siguen de la línea, uno por rato libre, para que al llegar a ellos ya estén. */
  function prepararEnEspera(laLinea) {
    if (preparador.enSegundoPlano) return; // (Parte 8: los prepara el worker, sin tocar el hilo principal)
    const enEspera = globalThis.requestIdleCallback ?? ((f) => setTimeout(f, 30));
    let k = 0;
    const paso = () => {
      if (linea !== laLinea || k >= laLinea.length) return;
      preparar(laLinea[k++]);
      enEspera(paso);
    };
    enEspera(paso);
  }

  function avisarCambios(segmento) {
    const siguiente = { token: segmento?.token ?? null, letra: segmento?.letra ?? null, nota: segmento?.nota ?? null };
    if (siguiente.token !== actual.token) eventos.alCambiarToken?.(siguiente.token);
    if (siguiente.letra !== actual.letra || siguiente.nota !== actual.nota) {
      eventos.alCambiarLetra?.(siguiente.letra, siguiente.nota);
    }
    actual = siguiente;
  }

  /** (Parte 8) Avisa cuando el avatar se queda esperando al worker y cuando sigue. */
  function esperar(valor) {
    if (valor === esperando) return;
    esperando = valor;
    eventos.alPreparar?.(valor);
  }

  function poseEnTiempo() {
    let t = tiempo;
    for (let k = 0; k < linea.length; k++) {
      const segmento = linea[k];
      // N18, Parte 8: un segmento que el worker todavía no manda no se dibuja, ni los que siguen: el avatar se queda en la
      // última pose (al final del segmento anterior, o donde estaba) y la línea no avanza hasta que llegue. Sin worker
      // siempre está listo: se prepara aquí, como antes.
      if (!preparador.listo(segmento)) {
        tiempo -= t;
        esperar(true);
        return k > 0 ? linea[k - 1].pose(linea[k - 1].dur) : poseVisible;
      }
      if (t <= segmento.dur) {
        esperar(false);
        avisarCambios(segmento);
        preparar(segmento);
        return segmento.pose(t);
      }
      t -= segmento.dur;
    }
    esperar(false);
    linea = null;
    avisarCambios(null);
    eventos.alTerminar?.();
    return reposo.pose;
  }

  let antes = performance.now();
  function cuadro(ahora) {
    // (una pestaña dormida no salta toda la seña; lo que tardó preparar un segmento no se salta)
    const dt = Math.min(Math.max(0, ahora - antes - pausa) / 1000, 0.1);
    antes = ahora;
    pausa = 0;
    if (linea) {
      tiempo += dt * velocidad;
      poseVisible = poseEnTiempo();
    }
    actualizarCuerpo(partes, poseVisible, esqueleto);
    controles.update();
    renderer.render(escena, camara);
    requestAnimationFrame(cuadro);
  }
  requestAnimationFrame(cuadro);

  return {
    glosasDisponibles: new Set(clips.keys()),
    reproducir(tokens) {
      esperar(false); // (si esperaba al worker: que la línea nueva vuelva a avisar si también espera)
      linea = preparador.construirLinea(tokens, poseVisible);
      tiempo = 0;
      prepararEnEspera(linea);
    },
    /** (Parte 8) Que el worker vaya planeando estas glosas (las de lo que se está escribiendo o diciendo). */
    prepararGlosas: (glosas) => preparador.prepararGlosas(glosas),
    /** (Parte 8) Si el worker puede planear las demás glosas en sus ratos libres. */
    prepararEnRatosLibres(activa) {
      ratosLibres = Boolean(activa);
      actualizarEspera();
    },
    get enSegundoPlano() {
      return preparador.enSegundoPlano;
    },
    set velocidad(valor) {
      velocidad = valor;
    },
  };
}
