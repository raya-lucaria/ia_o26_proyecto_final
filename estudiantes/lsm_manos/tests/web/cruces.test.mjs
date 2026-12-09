// N18 · Que nada se atraviese (la regla del cuerpo) y largos de hueso fijos, con el avatar real (avatar.js sin navegador) y la
// línea de tiempo de la página (construirLinea: reposo → transición → glosa → regreso). Se mide lo
// dibujado con web/colision.js (las piezas como se dibujan, con la distancia exacta), así que mide igual
// cualquier versión del avatar: con AVATAR_RAIZ=<carpeta con web/> se prueba otra (la de antes de esta
// parte falla; ver docs/NOTAS_ESTUDIO.md, N18).
//
// Los clips sintéticos tienen brazos de largo fijo (0.28 y 0.25 m, como animaciones.py). Con los datos de
// verdad (LSM_ANIMACIONES=<animaciones.json>) se miden las glosas difíciles.
import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";

import { anatomizar, codoEnAlfa, marcoMano, medio, norma, restar, sumar, unitario } from "../../web/cinematica.js";
import * as K from "../../web/colision.js";
import { marcoCabeza } from "../../web/senalar.js";
import { cargarAvatar, dibujarLinea, partesStub } from "../../herramientas/avatar_sin_navegador.mjs";
import { anguloEntreMarcos } from "../../herramientas/mano_medidas.mjs";
import { ESQ, INDICES, RELAJADA, UNO, colocar, ejes } from "./sinteticos.mjs";

const RAIZ = process.env.AVATAR_RAIZ ?? new URL("../..", import.meta.url).pathname;
export { medir, datosCon, manosJuntas, manoPorElAntebrazo, cruzada }; // (para depurar)
const A = await cargarAvatar(RAIZ);
const PALMA = A.M.PALMA_AVATAR;
const [BRAZO, ANTEBRAZO] = [0.28, 0.25];
const POLO = { izq: [0.4, -1, -0.2], der: [-0.4, -1, -0.2] };
const HOMBRO = { izq: ESQ[11], der: ESQ[12] };
const REPOSO = { izq: [0.21, -0.52, 0.04], der: [-0.21, -0.52, 0.04] }; // (al alcance del brazo)

/** Un cuadro con los dos brazos de largo fijo: cada codo en su círculo, del lado de abajo y afuera. */
function cuadro(muneca, manos) {
  const cuerpo = INDICES.map((mp) => ESQ[mp] ?? null);
  const poner = (mp, v) => { cuerpo[INDICES.indexOf(mp)] = v; };
  for (const [lado, codo, mu] of [["izq", 13, 15], ["der", 14, 16]]) {
    const w = muneca[lado] ?? REPOSO[lado];
    poner(codo, codoEnAlfa({ hombro: HOMBRO[lado], muneca: w, brazo: BRAZO, antebrazo: ANTEBRAZO, polo: POLO[lado] }, 0));
    poner(mu, w);
  }
  return { cuerpo, manos: [manos.izq ?? null, manos.der ?? null] };
}
const espejoMano = (mano, w) => mano.map((q) => [-q[0], q[1], q[2]]).map((q, j, m) => sumar(w, restar(q, m[0])));

const datosCon = (glosas) => ({
  fps: 15, cuerpo_indices: INDICES,
  glosas: Object.fromEntries(Object.entries(glosas).map(([g, cuadros]) => [g, { cuadros, origen: "canal-B/prueba/cruces" }])),
  letras: { A: { mano: RELAJADA }, B: { mano: RELAJADA }, D: { mano: UNO } }, letras_con_movimiento: [],
});

/**
 * Dibuja una glosa con la línea de la página a `fps` y mide por cuadro: lo más hondo entre las piezas de los
 * dos brazos y contra el cuerpo, el largo dibujado del brazo y del antebrazo, y la separación entre las
 * manos y la mano y el antebrazo ajeno (para saber si siguen tocándose).
 */
function medir(datos, glosa, fps = 60) {
  const avatar = A.M.crear(datos);
  avatar.fijarVisible(avatar.reposo.pose);
  const esq = avatar.esqueleto;
  const brazos = Object.values(esq.brazos);
  const cuadros = [];
  dibujarLinea(A.M, esq, avatar.construirLinea([{ tipo: "glosa", glosa }]), ({ t, pose, indice, brazos: dib }) => {
    const p = (mp) => esq.p(pose, mp);
    const hombros = medio(p(11), p(12));
    const k = norma(restar(p(11), p(12))) / 0.36;
    const pz = brazos.map((br, i) => ({
      ...K.piezasDelBrazo({ hombro: pose.cuerpo[br.hombro], hombros, codo: dib[i].codo, muneca: dib[i].muneca, k }),
      mano: dib[i].mano ? K.piezaDeMano(dib[i].mano, i === 0, PALMA) : null,
    }));
    const fijo = K.cuerpoFijo(p, marcoCabeza(p), true);
    let entre = -Infinity;
    for (const a of ["brazo", "antebrazo", "mano"]) for (const b of ["brazo", "antebrazo", "mano"]) entre = Math.max(entre, K.profundidadPiezas(pz[0][a], pz[1][b]));
    let cuerpo = -Infinity;
    for (const i of [0, 1]) for (const a of ["brazoBajo", "antebrazo", "mano"]) for (const f of ["torso", "pantalon", "cuello", "cabeza"]) cuerpo = Math.max(cuerpo, K.profundidadEnSdf(pz[i][a], fijo[f]));
    const distancia = (A1, B1) => Math.min(...A1.prims.flatMap((P) => B1.prims.map((Q) => -K.profundidadPrimitivas(P, Q))));
    cuadros.push({
      t, indice, muneca: dib.map((b) => b.muneca), entre, cuerpo,
      antebrazo: dib.map((b) => norma(restar(b.muneca, b.codo))), brazo: dib.map((b, i) => norma(restar(b.codo, pose.cuerpo[brazos[i].hombro]))),
      manos: pz[0].mano && pz[1].mano ? distancia(pz[0].mano, pz[1].mano) : Infinity,
      manoDAntebrazoI: pz[1].mano ? distancia(pz[1].mano, pz[0].antebrazo) : Infinity,
    });
  }, { fps });
  return cuadros;
}

const mm = (v) => (1000 * v).toFixed(1);
const peor = (cuadros, campo) => Math.max(...cuadros.map((c) => c[campo]));

// Las manos frente al pecho, una encimada en la otra (como PIES o POR-FAVOR en los datos): las dos muñecas a
// 2 cm, las palmas mirándose.
const W_IZQ = [0.01, -0.22, 0.25];
const W_DER = [-0.01, -0.22, 0.25];
const manosJuntas = () => {
  const der = colocar(RELAJADA, ejes([0, 1, 0.2], [1, 0, 0]), W_DER);
  return Array.from({ length: 18 }, () => cuadro({ izq: W_IZQ, der: W_DER }, { izq: espejoMano(colocar(RELAJADA, ejes([0, 1, 0.2], [1, 0, 0]), [0, 0, 0]), W_IZQ), der }));
};

test("dos manos encimadas en los datos no se atraviesan en el clip", () => {
  // (en las transiciones de entrada y salida todavía se atraviesan unos 2–3 cm, y en el clip quedan más
  // separadas de lo que se tocaban: ver NOTAS_ESTUDIO, N18)
  const clip = medir(datosCon({ JUNTAS: manosJuntas() }), "JUNTAS").filter((c) => c.indice === 1);
  assert.ok(peor(clip, "entre") <= 0.003, `se atraviesan ${mm(peor(clip, "entre"))} mm`);
  assert.ok(peor(clip, "cuerpo") <= 0.003, `entran ${mm(peor(clip, "cuerpo"))} mm en el cuerpo`);
});

// BRAZO: el antebrazo izquierdo de lado frente al cuerpo y la mano derecha que baja por él, a la misma
// profundidad (MediaPipe la pone dentro del antebrazo).
const W_BRAZO = [-0.06, -0.2, 0.25];
const manoPorElAntebrazo = () => {
  const codoI = codoEnAlfa({ hombro: HOMBRO.izq, muneca: W_BRAZO, brazo: BRAZO, antebrazo: ANTEBRAZO, polo: POLO.izq }, 0);
  const izq = espejoMano(colocar(RELAJADA, ejes(unitario(restar(W_BRAZO, codoI)), [0, 1, 0]), [0, 0, 0]), W_BRAZO);
  return Array.from({ length: 24 }, (_, f) => {
    const sobre = sumar(medio(codoI, W_BRAZO), [0, 0.015, 0]); // encima del antebrazo, bajando hacia la muñeca
    const w = sumar(restar(sobre, [0, 0.07, 0]), escalar3(restar(W_BRAZO, codoI), (f - 12) / 40));
    return cuadro({ izq: W_BRAZO, der: w }, { izq, der: colocar(RELAJADA, ejes([0, 1, -0.3], [0, 0, -1]), w) });
  });
};
const escalar3 = (v, s) => v.map((x) => x * s);

test("una mano que baja por el otro antebrazo: en el clip, los brazos casi no entran en el cuerpo", () => {
  // Antes: 45 mm. Quedan unos 8 mm del codo en el torso: el codo solo se aparta si así no tuerce la mano más
  // allá de sus topes (y la mano y el antebrazo ajeno todavía se cruzan en este clip: ver NOTAS_ESTUDIO, N18).
  const clip = medir(datosCon({ BRAZO: manoPorElAntebrazo() }), "BRAZO").filter((c) => c.indice === 1);
  assert.ok(peor(clip, "cuerpo") <= 0.01, `entra ${mm(peor(clip, "cuerpo"))} mm en el cuerpo`);
});

// La mano derecha del otro lado, frente a la cadera izquierda, con el brazo casi estirado (como BAILAR o
// TRACTOR en los datos): el brazo cruza la panza y todavía se atraviesa (NOTAS_ESTUDIO, N18); aquí sirve para
// medir los largos en una transición larga.
const cruzada = () => {
  const w = [0.13, -0.4, 0.15]; // (al alcance del brazo)
  return Array.from({ length: 12 }, () => cuadro({ der: w }, { izq: espejoMano(colocar(RELAJADA, ejes([0, -1, 0], [-1, 0, 0]), [0, 0, 0]), REPOSO.izq), der: colocar(RELAJADA, ejes([1, 0.2, 0.3], [0, 1, 0]), w) }));
};

test("el brazo y el antebrazo miden siempre lo mismo, también en las transiciones (±2 mm)", () => {
  for (const [g, cuadros] of [["JUNTAS", manosJuntas()], ["CRUZADA", cruzada()], ["BRAZO", manoPorElAntebrazo()]]) {
    const dibujo = medir(datosCon({ [g]: cuadros }), g);
    for (const c of dibujo) {
      for (const i of [0, 1]) {
        assert.ok(Math.abs(c.antebrazo[i] - ANTEBRAZO) <= 0.002, `${g}, t=${c.t.toFixed(3)}: antebrazo de ${mm(c.antebrazo[i])} mm`);
        assert.ok(Math.abs(c.brazo[i] - BRAZO) <= 0.002, `${g}, t=${c.t.toFixed(3)}: brazo de ${mm(c.brazo[i])} mm`);
      }
    }
  }
});

test("lo que se separa no depende de los cuadros por segundo (30, 60 y 120)", () => {
  const datos = datosCon({ BRAZO: manoPorElAntebrazo() });
  const munecas = [30, 60, 120].map((fps) => new Map(medir(datos, "BRAZO", fps).map((c) => [Math.round(c.t * 120), c.muneca])));
  let max = 0;
  for (const [k, w] of munecas[0]) for (const otra of munecas.slice(1)) if (otra.has(k)) for (const i of [0, 1]) max = Math.max(max, norma(restar(w[i], otra.get(k)[i])));
  assert.ok(max < 0.002, `la muñeca cambia ${mm(max)} mm con los fps`);
});

// ---------- Sin brincos: en los bordes de cada parte de la línea, al interrumpir y con el brazo casi estirado ----------

/** Dibuja una línea a `fps`; por cuadro: la fase, el codo, la muñeca, el marco de cada mano y la corrección de la pose. */
function trazar(avatar, linea, { fps = 60, partes = partesStub() } = {}) {
  const cuadros = [];
  dibujarLinea(A.M, avatar.esqueleto, linea, ({ t, pose, indice, brazos: dib }) => {
    cuadros.push({
      t, indice, pose, brazos: dib.map((b) => ({ codo: [...b.codo], muneca: [...b.muneca], marco: b.mano ? marcoMano(b.mano.puntos) : null })),
      correcciones: [0, 1].map((m) => pose.correcciones?.[m] ?? [0, 0, 0]),
    });
  }, { fps, partes });
  return cuadros;
}

/**
 * Los brincos de una serie de cuadros dibujados (como herramientas de la revisión de N18): un paso del codo, de la
 * muñeca (> 12 mm) o de la mano (> 12°) de un cuadro al siguiente que es más de 3 veces el mayor de los pasos vecinos
 * (un movimiento rápido no es brinco: sus pasos vecinos también son grandes).
 */
function brincos(cuadros) {
  const salida = [];
  for (const i of [0, 1]) {
    const pasos = cuadros.slice(1).map((c, k) => {
      const [a, b] = [cuadros[k].brazos[i], c.brazos[i]];
      return { codo: norma(restar(b.codo, a.codo)), muneca: norma(restar(b.muneca, a.muneca)), mano: a.marco && b.marco ? anguloEntreMarcos(a.marco, b.marco) : 0, t: c.t, borde: c.indice !== cuadros[k].indice };
    });
    for (const [q, umbral, unidad] of [["codo", 0.012, 1000], ["muneca", 0.012, 1000], ["mano", 12, 1]]) {
      for (let j = 1; j + 1 < pasos.length; j++) {
        const vecino = Math.max(pasos[j - 1][q], pasos[j + 1][q]);
        if (pasos[j][q] > umbral && pasos[j][q] > 3 * vecino) salida.push(`${i ? "der" : "izq"}, ${q} ${(unidad * pasos[j][q]).toFixed(1)} (vecinos ${(unidad * vecino).toFixed(1)}) en t=${pasos[j].t.toFixed(3)}${pasos[j].borde ? ", en un borde" : ""}`);
      }
    }
  }
  return salida;
}

// El brazo derecho casi estirado que cruza al otro lado y sube, con la mano izquierda encimada (como MAYO o TRACTOR
// en los datos: antes el codo daba media vuelta en un cuadro, hasta 21 cm).
const IZQ_ESTIRADA = [0.14, -0.3, 0.3];
const estirada = () => Array.from({ length: 20 }, (_, f) => {
  const w = [0.1 + 0.004 * f, -0.33 + 0.01 * f, 0.33];
  return cuadro({ der: w, izq: IZQ_ESTIRADA }, { izq: espejoMano(colocar(RELAJADA, ejes([0, 1, 0.3], [-1, 0, 0]), [0, 0, 0]), IZQ_ESTIRADA), der: colocar(RELAJADA, ejes([1, 0.3, 0.2], [0, 0, -1]), w) });
});

const sinBrincos = (g, cuadros, filtro = () => true) => {
  const avatar = A.M.crear(datosCon({ [g]: cuadros }));
  avatar.fijarVisible(avatar.reposo.pose);
  const malos = brincos(trazar(avatar, avatar.construirLinea([{ tipo: "glosa", glosa: g }]))).filter(filtro);
  assert.deepEqual(malos, [], `${g}: ${malos.join("; ")}`);
};

test("ni el codo ni la mano brincan en un cuadro: en el clip, en las transiciones y en sus bordes", () => {
  // Antes: en BRAZO la mano giraba 17° en un cuadro (girarla con el antebrazo se prendía y se apagaba con umbrales) y
  // en la estirada el codo brincaba 26 mm (el codo que se guardaba no regresaba cuando la corrección volvía a 0).
  for (const [g, cuadros] of [["BRAZO", manoPorElAntebrazo()], ["JUNTAS", manosJuntas()]]) sinBrincos(g, cuadros);
  // (la estirada: el codo y la muñeca; el giro de la mano, en la prueba pendiente de abajo)
  sinBrincos("ESTIRADA", estirada(), (b) => !b.includes(", mano "));
});

test("la estirada: al regresar al reposo la mano derecha no gira de golpe", () => {
  // (revisión de la ronda 3: estaba marcada como pendiente, pero ya pasaba desde la ronda 2)
  sinBrincos("ESTIRADA", estirada());
});

test("de una seña a letras y de vuelta, el codo y la muñeca no brincan", () => {
  // (el codo de la mano que deletrea se recorre al armar la línea; la transición que sigue a la última letra sale de él)
  const datos = datosCon({ BRAZO: manoPorElAntebrazo() });
  datos.letras_con_movimiento = ["Z"];
  // M: la mano relajada con los dedos doblados 50° hacia el meñique: el codo se mueve para acompañarla
  const [mx, my, mz] = marcoMano(RELAJADA);
  const a = (50 * Math.PI) / 180;
  datos.letras.M = { mano: RELAJADA.map((q) => {
    const d = restar(q, RELAJADA[0]);
    const [u, v, w] = [mx, my, mz].map((e) => d[0] * e[0] + d[1] * e[1] + d[2] * e[2]);
    const [u2, v2] = [u * Math.cos(a) - v * Math.sin(a), u * Math.sin(a) + v * Math.cos(a)];
    return [0, 1, 2].map((k) => RELAJADA[0][k] + mx[k] * u2 + my[k] * v2 + mz[k] * w);
  }) };
  const avatar = A.M.crear(datos);
  avatar.fijarVisible(avatar.reposo.pose);
  const linea = avatar.construirLinea([{ tipo: "glosa", glosa: "BRAZO" }, { tipo: "deletreo", letras: ["A", "M", "Z", "M"] }, { tipo: "glosa", glosa: "BRAZO" }]);
  const malos = brincos(trazar(avatar, linea)).filter((b) => !b.includes(", mano "));
  assert.deepEqual(malos, [], malos.join("; "));
});

test("al interrumpir a media seña («Repetir»), la línea nueva sale de lo dibujado: ni la mano ni el codo brincan", () => {
  // Antes la mano giraba de golpe (hasta 92 mm la punta de los dedos en los datos de verdad): en el clip se giraba con el
  // antebrazo y en la transición nueva no.
  for (const [g, cuadros] of [["BRAZO", manoPorElAntebrazo()], ["JUNTAS", manosJuntas()]]) {
    for (const [parte, fraccion] of [[0, 0.5], [1, 0.4], [1, 0.8], [2, 0.5]]) {
      const avatar = A.M.crear(datosCon({ [g]: cuadros }));
      avatar.fijarVisible(avatar.reposo.pose);
      const linea = avatar.construirLinea([{ tipo: "glosa", glosa: g }]);
      const partes = partesStub();
      const corta = linea.slice(0, parte + 1).map((s, k) => (k === parte ? { ...s, dur: fraccion * s.dur } : s));
      const antes = trazar(avatar, corta, { partes });
      avatar.fijarVisible(antes.at(-1).pose); // como la página: reproducir arma la línea desde la pose visible
      const despues = trazar(avatar, [avatar.construirLinea([{ tipo: "glosa", glosa: g }])[0]], { partes });
      const [a, b] = [antes.at(-1).brazos, despues[0].brazos];
      for (const i of [0, 1]) {
        const donde = `${g}, parte ${parte} al ${100 * fraccion} %, brazo ${i ? "der" : "izq"}`;
        assert.ok(norma(restar(a[i].muneca, b[i].muneca)) < 0.001, `${donde}: la muñeca brinca ${mm(norma(restar(a[i].muneca, b[i].muneca)))} mm`);
        assert.ok(norma(restar(a[i].codo, b[i].codo)) < 0.001, `${donde}: el codo brinca ${mm(norma(restar(a[i].codo, b[i].codo)))} mm`);
        assert.ok(anguloEntreMarcos(a[i].marco, b[i].marco) < 1, `${donde}: la mano gira ${anguloEntreMarcos(a[i].marco, b[i].marco).toFixed(1)}°`);
      }
    }
  }
});

// ---------- La regla del cuerpo (N18, ronda 2): un límite dentro del movimiento, sin tope ----------
// Con la ronda 1 (e10bca2) estas fallan: la corrección después tenía un tope de 10 cm, el de adelante era «el que menos se
// mueve», las transiciones dejaban pasar hasta 1 cm y los brazos se movían siempre a la vez.

/** Lo más hondo de lo dibujado (entre brazos y contra el cuerpo) en todas las partes de la línea, a `fps`. */
const peorDeTodo = (datos, glosa, fps = 60) => {
  const dibujo = medir(datos, glosa, fps);
  return { entre: peor(dibujo, "entre"), cuerpo: peor(dibujo, "cuerpo"), dibujo };
};
const enTodo = (nombre, r) => {
  assert.ok(r.entre <= 0.003, `${nombre}: entre los brazos ${mm(r.entre)} mm`);
  assert.ok(r.cuerpo <= 0.003, `${nombre}: contra el cuerpo ${mm(r.cuerpo)} mm`);
};

// La mano derecha 12 cm dentro del pecho (más que el tope de 10 cm de la ronda 1).
const muyAdentro = () => {
  const w = [-0.02, -0.25, -0.03];
  return Array.from({ length: 14 }, () => cuadro({ der: w }, { izq: espejoMano(colocar(RELAJADA, ejes([0, -1, 0], [-1, 0, 0]), [0, 0, 0]), REPOSO.izq), der: colocar(RELAJADA, ejes([0.4, 1, 0], [0, 0, -1]), w) }));
};
// El brazo derecho cruzado sobre el pecho, con la mano del otro lado y metida en el torso (necesita más de 10 cm).
const cruzadoAlPecho = () => {
  const w = [0.1, -0.16, 0.0];
  return Array.from({ length: 14 }, () => cuadro({ der: w }, { izq: espejoMano(colocar(RELAJADA, ejes([0, -1, 0], [-1, 0, 0]), [0, 0, 0]), REPOSO.izq), der: colocar(RELAJADA, ejes([1, 0.3, 0], [0, 0, -1]), w) }));
};

test("sin tope: una mano 12 cm dentro del pecho y un brazo cruzado sobre él no atraviesan nada en ningún cuadro (30, 60 y 120 cuadros/s)", () => {
  for (const [g, cuadros] of [["ADENTRO", muyAdentro()], ["CRUZADO", cruzadoAlPecho()]]) {
    for (const fps of [30, 60, 120]) {
      const r = peorDeTodo(datosCon({ [g]: cuadros }), g, fps);
      enTodo(`${g} a ${fps}`, r);
      // y la mano sí se movió más de 10 cm desde donde la pone el clip (la regla siempre gana)
      if (fps === 60) {
        const clip = r.dibujo.filter((c) => c.indice === 1);
        const w0 = cuadros[0].cuerpo[INDICES.indexOf(16)];
        const lejos = Math.max(...clip.map((c) => norma(restar(c.muneca[1], w0))));
        assert.ok(g !== "ADENTRO" || lejos > 0.1, `${g}: la muñeca solo se movió ${mm(lejos)} mm`);
      }
    }
  }
});

test("en todas las partes de la línea (transiciones, clip y regreso) nada entra más de 3 mm, a 30, 60 y 120 cuadros/s", () => {
  for (const [g, cuadros] of [["JUNTAS", manosJuntas()], ["BRAZO", manoPorElAntebrazo()], ["ESTIRADA", estirada()], ["PECHO", enElPecho()]]) {
    for (const fps of [30, 60, 120]) enTodo(`${g} a ${fps}`, peorDeTodo(datosCon({ [g]: cuadros }), g, fps));
  }
});

// Los dos antebrazos cruzados en X frente al pecho, y en el clip una muñeca 2 cm por delante de la otra. (Ronda 3: con los
// codos en su círculo, donde se cruzan los antebrazos quedan a casi la misma profundidad; entonces decide la de las
// muñecas.)
const enX = (izqAdelante) => {
  const dz = izqAdelante ? 0.01 : -0.01;
  const [wi, wd] = [[-0.12, -0.17, 0.27 + dz], [0.12, -0.17, 0.27 - dz]];
  const izq = espejoMano(colocar(RELAJADA, ejes([-1, 0.4, 0.2], [0, 0, -1]), [0, 0, 0]), wi);
  const der = colocar(RELAJADA, ejes([1, 0.4, 0.2], [0, 0, -1]), wd);
  return Array.from({ length: 14 }, () => cuadro({ izq: wi, der: wd }, { izq, der }));
};

test("quién va adelante lo dice la profundidad del clip donde se cruzan (y queda así, sin atravesarse)", () => {
  for (const izqAdelante of [true, false]) {
    const g = izqAdelante ? "XIZQ" : "XDER";
    const avatar = A.M.crear(datosCon({ [g]: enX(izqAdelante) }));
    avatar.fijarVisible(avatar.reposo.pose);
    let visto = null;
    dibujarLinea(A.M, avatar.esqueleto, avatar.construirLinea([{ tipo: "glosa", glosa: g }]), ({ indice, en, brazos: dib }) => {
      if (indice !== 1 || visto || en < 0.4) return;
      // los puntos más cercanos de los dos antebrazos: el de adelante tiene más z
      const [s, t] = K.cercanosEntreSegmentos(dib[0].codo, dib[0].muneca, dib[1].codo, dib[1].muneca);
      const pi = sumar(dib[0].codo, restar(dib[0].muneca, dib[0].codo).map((v) => v * s));
      const pd = sumar(dib[1].codo, restar(dib[1].muneca, dib[1].codo).map((v) => v * t));
      visto = pi[2] - pd[2];
    }, { fps: 60 });
    assert.ok(izqAdelante ? visto > 0.01 : visto < -0.01, `${g}: el antebrazo izquierdo queda ${mm(visto)} mm por delante del derecho`);
    enTodo(g, peorDeTodo(datosCon({ [g]: enX(izqAdelante) }), g));
  }
});

// Una seña que mete la mano 2 cm en el pecho solo a la mitad (cuadros 12–17); antes y después, lejos de todo.
const choqueEnMedio = () => Array.from({ length: 30 }, (_, f) => {
  const w = f >= 12 && f <= 17 ? [-0.04, -0.22, 0.075] : [-0.2, -0.15, 0.3];
  return cuadro({ der: w }, { izq: espejoMano(colocar(RELAJADA, ejes([0, -1, 0], [-1, 0, 0]), [0, 0, 0]), REPOSO.izq), der: colocar(RELAJADA, ejes([0.3, 1, 0.2], [0, 0, -1]), w) });
});

test("donde el clip no choca, la seña no cambia: lejos del choque la muñeca y la punta del índice quedan donde las pone el clip", () => {
  // (lo que se aparta aparece y se quita a lo más VELOCIDAD_CORRECCION, así que los dos cuadros vecinos sí cambian un poco)
  const datos = datosCon({ MEDIO: choqueEnMedio() });
  const dibujo = (soloLargos) => {
    const antes = A.X.OPCIONES_CRUCES.soloLargos;
    A.X.OPCIONES_CRUCES.soloLargos = soloLargos;
    try {
      const avatar = A.M.crear(datos);
      const salida = [];
      const clip = avatar.clips.get("MEDIO");
      dibujarLinea(A.M, avatar.esqueleto, [{ dur: (clip.length - 1) / 15, pose: (t) => avatar.poseDeClip(clip, t), glosa: "MEDIO" }], ({ t, brazos: dib }) => salida.push({ t, muneca: dib[1].muneca, punta: dib[1].mano.puntos[8] }), { fps: 60 });
      return salida;
    } finally {
      A.X.OPCIONES_CRUCES.soloLargos = antes;
    }
  };
  const [con, sin] = [dibujo(false), dibujo(true)];
  let [lejos, cerca] = [0, 0];
  con.forEach((c, k) => {
    const f = c.t * 15;
    const d = Math.max(norma(restar(c.muneca, sin[k].muneca)), norma(restar(c.punta, sin[k].punta)));
    if (f <= 9 || f >= 20) lejos = Math.max(lejos, d); // a 3 cuadros (0.2 s) o más del choque
    if (f >= 12 && f <= 17) cerca = Math.max(cerca, d);
  });
  assert.ok(lejos < 0.001, `lejos del choque la mano se mueve ${mm(lejos)} mm`);
  assert.ok(cerca > 0.01, `en el choque la mano debía salir del pecho (se movió ${mm(cerca)} mm)`);
});

// Los brazos cruzados al final de la seña (cada mano del otro lado, los antebrazos en X): al regresar al reposo
// no deben pasar uno por otro.
const terminaCruzado = () => Array.from({ length: 12 }, () => {
  const [wi, wd] = [[-0.12, -0.17, 0.29], [0.12, -0.17, 0.25]];
  return cuadro({ izq: wi, der: wd }, { izq: espejoMano(colocar(RELAJADA, ejes([-1, 0.4, 0.2], [0, 0, -1]), [0, 0, 0]), wi), der: colocar(RELAJADA, ejes([1, 0.4, 0.2], [0, 0, -1]), wd) });
});

test("si al regresar al reposo los brazos se cruzan en el camino, van escalonados (uno primero) y no se atraviesan", () => {
  const datos = datosCon({ CRUZA: terminaCruzado() });
  const avatar = A.M.crear(datos);
  avatar.fijarVisible(avatar.reposo.pose);
  const linea = avatar.construirLinea([{ tipo: "glosa", glosa: "CRUZA" }]);
  const regreso = linea.at(-1);
  assert.ok(regreso.escalon, "el regreso no se escalonó");
  assert.ok(regreso.escalon.retraso > 0 && regreso.escalon.retraso <= 0.3, `retraso ${regreso.escalon.retraso} s`);
  assert.ok(Math.abs(regreso.dur - (0.5 + regreso.escalon.retraso)) < 1e-9, "solo se alarga la transición");
  // la decisión es la misma cada vez (se calcula al armar la línea)
  avatar.fijarVisible(avatar.reposo.pose);
  assert.deepEqual(avatar.construirLinea([{ tipo: "glosa", glosa: "CRUZA" }]).at(-1).escalon, regreso.escalon);
  enTodo("CRUZA", peorDeTodo(datos, "CRUZA"));
});

// La mano derecha metida en el pecho (MediaPipe la pone dentro del torso).
const enElPecho = () => {
  const w = [-0.04, -0.2, 0.1];
  return Array.from({ length: 16 }, () => cuadro({ der: w }, { izq: espejoMano(colocar(RELAJADA, ejes([0, -1, 0], [-1, 0, 0]), [0, 0, 0]), REPOSO.izq), der: colocar(RELAJADA, ejes([0.3, 1, 0], [0, 0, -1]), w) }));
};

test("una mano metida en el torso sale de él (en el clip y en las transiciones)", () => {
  const dibujo = medir(datosCon({ PECHO: enElPecho() }), "PECHO");
  const clip = dibujo.filter((c) => c.indice === 1);
  assert.ok(peor(clip, "cuerpo") <= 0.003, `en el clip entra ${mm(peor(clip, "cuerpo"))} mm en el cuerpo`);
  assert.ok(peor(dibujo, "cuerpo") <= 0.01, `en las transiciones entra ${mm(peor(dibujo, "cuerpo"))} mm en el cuerpo`);
});

test("el modelo rápido de la mano (para resolver) no deja pasar un cruce de la mano dibujada", () => {
  // Esferitas al azar alrededor de manos al azar. Lo que importa para que nada se atraviese: donde la mano
  // dibujada (esferas finas en la palma) se hunde, la gruesa (cápsulas, la que usa el solucionador) también,
  // casi lo mismo. La gruesa sí puede sobrar un poco en las orillas de la palma (deja algo de hueco).
  let semilla = 7;
  const azar = () => ((semilla = (semilla * 16807) % 2147483647) / 2147483647) * 2 - 1;
  const hondo = (sonda, prims) => Math.max(...prims.map((P) => K.profundidadPrimitivas(sonda, P)));
  let [falta, sobra] = [-Infinity, -Infinity];
  for (let k = 0; k < 40; k++) {
    const mano = anatomizar(colocar(RELAJADA, ejes([azar(), 1, azar()], [azar(), azar(), 1]), [azar() * 0.1, azar() * 0.1, 0.2]), { derecha: true, palma: PALMA });
    const fina = K.primitivasMano(mano, false, PALMA);
    const gruesa = K.primitivasManoGruesa(mano, false, PALMA);
    for (let j = 0; j < 30; j++) {
      const sonda = K.esfera(sumar(mano.puntos[9], [azar() * 0.08, azar() * 0.08, azar() * 0.08]), 0.01);
      const [f, g] = [hondo(sonda, fina), hondo(sonda, gruesa)];
      if (f > -0.005) falta = Math.max(falta, f - g);
      sobra = Math.max(sobra, g - f);
    }
  }
  assert.ok(falta <= 0.004, `la gruesa ve ${mm(falta)} mm menos de lo que se hunde la dibujada`);
  assert.ok(sobra <= 0.015, `la gruesa sobra ${mm(sobra)} mm`);
});

// Con los datos de verdad: LSM_ANIMACIONES=<animaciones.json> node --test tests/web/cruces.test.mjs
const RUTA_REAL = process.env.LSM_ANIMACIONES ?? null;
const DIFICILES = ["BRAZO", "PIES", "NOSOTROS", "TIA", "APRENDER", "DEPORTE", "ESPOSA", "TREN", "CIEGO", "HACER", "MAYO", "TRACTOR", "ESCUELA", "CERRAR", "GUANTE", "AYUDAR", "POR-FAVOR"];
test("con los datos de verdad, en las glosas difíciles: largos fijos y nada se atraviesa más de 3 mm", { skip: !(RUTA_REAL && existsSync(RUTA_REAL)) && "sin LSM_ANIMACIONES" }, () => {
  const datos = JSON.parse(readFileSync(RUTA_REAL, "utf8"));
  const malas = [];
  for (const g of DIFICILES.filter((x) => datos.glosas[x])) {
    const dibujo = medir(datos, g);
    for (const c of dibujo) for (const i of [0, 1]) assert.ok(Math.abs(c.antebrazo[i] - ANTEBRAZO) <= 0.002, `${g}: antebrazo de ${mm(c.antebrazo[i])} mm`);
    const r = { entre: peor(dibujo, "entre"), cuerpo: peor(dibujo, "cuerpo") };
    // (antes de la regla del cuerpo, en la ronda 1: 13 de las 17 pasaban de 5 mm, hasta 140 mm)
    if (r.entre > 0.003 || r.cuerpo > 0.003) malas.push(`${g} (entre brazos ${mm(r.entre)} mm, contra el cuerpo ${mm(r.cuerpo)} mm)`);
  }
  assert.deepEqual(malas, []);
});

// ---------- Ronda 3 de N18 ----------

test("al dibujar, la regla nunca mueve una muñeca más de unos milímetros (30, 60 y 120 cuadros/s)", () => {
  // (en la ronda 2 la revisión al dibujar llegaba a mover 20 cm en un cuadro y el siguiente ya no: un brinco, y distinto según
  // los cuadros por segundo; ahora lo que haga falta se arregla al preparar)
  const R = A.M.REGLA_AL_DIBUJAR;
  for (const [g, cuadros] of [["JUNTAS", manosJuntas()], ["BRAZO", manoPorElAntebrazo()], ["ESTIRADA", estirada()], ["CRUZADO", cruzadoAlPecho()], ["CRUZA", terminaCruzado()]]) {
    for (const fps of [30, 60, 120]) {
      R.maximo = 0;
      medir(datosCon({ [g]: cuadros }), g, fps);
      assert.ok(R.maximo <= A.X.ARREGLO_AL_DIBUJAR + 1e-9, `${g} a ${fps}: la regla al dibujar movió ${mm(R.maximo)} mm`);
    }
  }
});

test("dos manos encimadas en los datos siguen tocándose en el clip (sin separarlas de más)", () => {
  // (con la muñeca de 7.2 cm de la ronda 2, para que no se atravesaran había que separarlas 7 cm; con la de 5 cm, como
  // una de verdad, quedan a lo más 1 cm)
  const clip = medir(datosCon({ JUNTAS: manosJuntas() }), "JUNTAS").filter((c) => c.indice === 1);
  const lejos = Math.max(...clip.map((c) => c.manos));
  assert.ok(lejos <= 0.01, `las manos quedan a ${mm(lejos)} mm`);
});

test("si al regresar al reposo se escalonan los brazos, en lo dibujado arranca primero el que dice la decisión", () => {
  const datos = datosCon({ CRUZA: terminaCruzado() });
  const avatar = A.M.crear(datos);
  avatar.fijarVisible(avatar.reposo.pose);
  const linea = avatar.construirLinea([{ tipo: "glosa", glosa: "CRUZA" }]);
  const regreso = linea.at(-1);
  const { plan } = regreso.preparar();
  const escalon = plan?.escalon;
  if (!escalon) return; // (la regla del cuerpo decidió moverlos a la vez: lo prueba la de arriba)
  const cuadros = trazar(avatar, linea).filter((c) => c.indice === linea.length - 1);
  const arranca = [0, 1].map((i) => cuadros.findIndex((c) => norma(restar(c.brazos[i].muneca, cuadros[0].brazos[i].muneca)) > 0.005));
  assert.ok(arranca[escalon.lider] < arranca[1 - escalon.lider], `arranca primero el ${arranca[0] < arranca[1] ? "izquierdo" : "derecho"}, y la decisión era el ${escalon.lider ? "derecho" : "izquierdo"} (${escalon.razon})`);
});

// Con los datos de verdad: las aprobadas a ojo en la ronda 1 no brincan, y la regla no las cambia de más. El tope es lo más
// que la regla mueve la muñeca en las dos animaciones (rescate y publicada) con un poco de margen; en la ronda 2 era
// CONSTRUIR 453 mm, ABRAZAR 419, ACTOR 81, TIA 103, CABEZA 9 y CARPINTERO 152.
const APROBADAS = { CONSTRUIR: 0.32, ABRAZAR: 0.2, ACTOR: 0.04, TIA: 0.11, CABEZA: 0.02, CARPINTERO: 0.15 }; // m
test("con los datos de verdad, las aprobadas (y CARPINTERO) no brincan y la muñeca no se aparta de más", { skip: !(RUTA_REAL && existsSync(RUTA_REAL)) && "sin LSM_ANIMACIONES" }, () => {
  const datos = JSON.parse(readFileSync(RUTA_REAL, "utf8"));
  const avatar = A.M.crear(datos);
  const malas = [];
  for (const [g, tope] of Object.entries(APROBADAS).filter(([x]) => datos.glosas[x])) {
    avatar.fijarVisible(avatar.reposo.pose);
    const linea = avatar.construirLinea([{ tipo: "glosa", glosa: g }]);
    const cuadros = trazar(avatar, linea);
    const b = brincos(cuadros);
    if (b.length) malas.push(`${g}: ${b.join("; ")}`);
    const lejos = Math.max(...cuadros.flatMap((c) => c.correcciones.map((v) => norma(v))));
    if (lejos > tope) malas.push(`${g}: la muñeca se aparta ${mm(lejos)} mm (tope ${mm(tope)})`);
  }
  assert.deepEqual(malas, []);
});

// ---------- Parte 5 de N18 (ronda 3 de la integrante) y su revisión ----------
// Con la ronda 2 (HEAD de nadia/limites-avatar-2, 8ad28ad) fallan, con los datos de verdad, la de BRAZO (el que se apartaba era
// siempre el de adelante, aunque estuviera quieto: el antebrazo izquierdo salía 11 cm al terminar) y la de ADULTO (se apartaba
// la mano quieta). Con la ronda 3 tal como se entregó falla la de los bordes de todas las glosas en la vista previa (CIEGO: el
// codo brincaba 43 mm al empezar el regreso). La de apilar y la del puño sobre la palma quedan pendientes.

/** Lo dibujado de una glosa a 60 cuadros/s con, por cuadro, la muñeca dibujada y la que pide el clip (sin la regla). */
function dibujarConPedidas(datos, glosa) {
  const avatar = A.M.crear(datos);
  avatar.fijarVisible(avatar.reposo.pose);
  const brazos = Object.values(avatar.esqueleto.brazos);
  const cuadros = [];
  let previo = null;
  dibujarLinea(A.M, avatar.esqueleto, avatar.construirLinea([{ tipo: "glosa", glosa }]), ({ t, pose, indice, brazos: dib }) => {
    const pedidas = brazos.map((br) => sumar(pose.cuerpo[br.muneca], pose.desplazamientos?.[br.mano] ?? [0, 0, 0]));
    const v = previo ? dib.map((b, i) => norma(restar(b.muneca, previo.muneca[i])) * 60) : [0, 0];
    const vp = previo ? pedidas.map((w, i) => norma(restar(w, previo.pedidas[i])) * 60) : [0, 0];
    cuadros.push({ t, indice, muneca: dib.map((b) => b.muneca), pedidas, v, vp });
    previo = { muneca: dib.map((b) => b.muneca), pedidas };
  }, { fps: 60 });
  return cuadros;
}

/**
 * Lo que las manos que regresan al reposo quedan quietas a la vez (< 0.08 m/s) junto al fin del clip (s), sin contar los cuadros
 * en que el clip también está quieto (esos son de la seña, no del avatar).
 */
function pausaAlTerminar(cuadros) {
  const k = cuadros.findIndex((c) => c.indice === 2);
  const regresan = [0, 1].filter((i) => norma(restar(cuadros[k - 1].muneca[i], cuadros.at(-1).muneca[i])) >= 0.05);
  const quieto = (j) => j >= 0 && j < cuadros.length && regresan.every((i) => cuadros[j].v[i] < 0.08);
  let [a, b] = quieto(k - 1) ? [k - 1, k - 1] : quieto(k) ? [k, k] : [null, null];
  if (a === null) return 0;
  while (quieto(a - 1) && cuadros[a - 1].indice === 1) a--;
  while (quieto(b + 1)) b++;
  let propios = 0;
  for (let j = a; j <= b; j++) if (cuadros[j].indice === 2 || regresan.some((i) => cuadros[j].vp[i] >= 0.08)) propios++;
  return propios / 60;
}

// Al terminar, la mano derecha baja junto a la izquierda y por detrás de su antebrazo, que está quieto de lado frente al pecho,
// hasta el último cuadro del clip (las manos se tocan: se separan «de lado», la mitad cada una).
const W_QUIETO = [0.02, -0.14, 0.25];
const bajaPorDetras = () => {
  const codoI = codoEnAlfa({ hombro: HOMBRO.izq, muneca: W_QUIETO, brazo: BRAZO, antebrazo: ANTEBRAZO, polo: POLO.izq }, 0);
  const izq = espejoMano(colocar(RELAJADA, ejes(unitario(restar(W_QUIETO, codoI)), [0, 1, 0]), [0, 0, 0]), W_QUIETO);
  return Array.from({ length: 22 }, (_, f) => {
    const y = f < 8 ? -0.02 : -0.02 - (0.2 * (f - 8)) / 13; // (baja hasta el último cuadro)
    const w = [-0.05, y, 0.225];
    return cuadro({ izq: W_QUIETO, der: w }, { izq, der: colocar(RELAJADA, ejes([0.3, 1, 0.1], [1, 0, 0]), w) });
  });
};

test("al terminar con las manos juntas hasta el último cuadro, el regreso sale sin brinco ni pausa del avatar y nada entra", () => {
  // (revisión de la ronda 3: ahí se une el clip con el regreso, que se resuelve como antes; en CIEGO, con la dirección nueva de
  // las manos hasta el último cuadro, el codo brincaba 43 mm y la mano giraba 15° en el primer cuadro del regreso)
  const datos = datosCon({ BAJA: bajaPorDetras() });
  const avatar = A.M.crear(datos);
  avatar.fijarVisible(avatar.reposo.pose);
  const malos = brincos(trazar(avatar, avatar.construirLinea([{ tipo: "glosa", glosa: "BAJA" }])));
  assert.deepEqual(malos, [], malos.join("; "));
  const pausa = pausaAlTerminar(dibujarConPedidas(datos, "BAJA"));
  assert.ok(pausa <= 0.15, `las manos quedan quietas ${pausa.toFixed(2)} s antes de regresar`);
  enTodo("BAJA", peorDeTodo(datos, "BAJA"));
});

test("al terminar con las manos juntas hasta el último cuadro, el brazo quieto no se aparta y regresa", { todo: "N18, revisión de la ronda 3: en un grupo de manos que se tocan hasta el último cuadro la regla deja la dirección de antes (para que el regreso no brinque), y el antebrazo quieto se aparta 98 mm al terminar, como en la ronda 2. En BRAZO de verdad la mano toca el antebrazo, no la otra mano, y ahí sí se aparta la que se mueve (prueba con datos de verdad, abajo)" }, () => {
  const cuadros = dibujarConPedidas(datosCon({ BAJA: bajaPorDetras() }), "BAJA");
  const clip = cuadros.filter((c) => c.indice === 1);
  const tFin = clip.at(-1).t;
  const quieto = Math.max(...clip.filter((c) => c.t > tFin - 0.5).map((c) => norma(restar(c.muneca[0], c.pedidas[0]))));
  assert.ok(quieto <= 0.03, `el antebrazo quieto se aparta ${mm(quieto)} mm al terminar`);
});

/** Cuánto hay que subir la mano `arriba` (de ese lado) para que apenas toque a `abajo`, con las manos del tamaño del avatar. */
function subirHastaTocar(abajo, izqAbajo, arriba, izqArriba) {
  const pz = (m, izq) => K.piezaDeMano(anatomizar(m, { derecha: !izq, palma: PALMA }), izq, PALMA);
  const pa = pz(abajo, izqAbajo);
  for (let h = -0.05; h < 0.2; h += 0.001) if (K.profundidadPiezas(pa, pz(arriba.map((q) => sumar(q, [0, h, 0])), izqArriba)) <= 0) return h;
  return 0.2;
}

// Dos puños que se apilan alternándose (CONSTRUIR): con la palma hacia el pecho y los dedos hacia el otro lado; el de abajo sube
// en línea recta por donde está el de arriba (a la misma profundidad, como lo da MediaPipe) y queda encima, metido 5 mm; cuatro
// veces. Como en una seña de verdad, al principio llegan desde lejos y al final se separan (si el contacto llega al primer o al
// último cuadro del clip, ahí se une con la transición y la regla deja la dirección de antes).
const apilar = () => {
  const forma = (izq, w) => (izq ? espejoMano(colocar(RELAJADA, ejes([1, 0, 0], [0, 0, -1]), [0, 0, 0]), w) : colocar(RELAJADA, ejes([1, 0, 0], [0, 0, -1]), w));
  const W = [[0.05, -0.25, 0.27], [-0.05, -0.25, 0.27]];
  const alto = subirHastaTocar(forma(true, W[0]), true, forma(false, W[1]), false) - 0.005;
  const cuadros = [];
  const y = [0, alto]; // (la derecha arriba)
  const poner = () => {
    const [wi, wd] = [sumar(W[0], [0, y[0], 0]), sumar(W[1], [0, y[1], 0])];
    cuadros.push(cuadro({ izq: wi, der: wd }, { izq: forma(true, wi), der: forma(false, wd) }));
  };
  // (llegan: la derecha baja desde 8 cm más arriba hasta quedar encima)
  for (let k = 0; k < 4; k++) { y[1] = alto + 0.08 * (1 - k / 3); poner(); }
  for (let vez = 0; vez < 4; vez++) {
    const i = vez % 2; // sube la de abajo
    const [desde, hasta] = [y[i], y[1 - i] + alto];
    for (let k = 1; k <= 6; k++) { y[i] = desde + ((hasta - desde) * k) / 6; poner(); }
    for (let k = 0; k < 2; k++) poner();
  }
  // (y se separan: la de arriba sube 8 cm)
  const arriba = y[0] > y[1] ? 0 : 1;
  const y0 = y[arriba];
  for (let k = 1; k <= 3; k++) { y[arriba] = y0 + (0.08 * k) / 3; poner(); }
  return cuadros;
};

test("dos manos que se apilan alternándose no se traban: la que sube pasa (por delante) y nada se atraviesa", { todo: "N18 Parte 5: sin resolver. La que sube se queda hasta 10 cm detrás de su camino, igual que en la ronda 2: aquí los antebrazos se tocan desde el primer cuadro, y en un grupo que empieza con el clip la regla deja la dirección de antes (ver NOTAS_ESTUDIO, N18, Parte 5)" }, () => {
  // (ronda 2: la que subía se quedaba hasta 10 cm por debajo de donde la pone el clip, detenida por la otra, y luego pasaba)
  const cuadros = dibujarConPedidas(datosCon({ APILAR: apilar() }), "APILAR");
  const clip = cuadros.filter((c) => c.indice === 1);
  let atras = 0; // lo más que la regla deja una mano detrás de su camino en el clip
  for (let k = 1; k < clip.length; k++) {
    for (const i of [0, 1]) {
      const v = restar(clip[k].pedidas[i], clip[k - 1].pedidas[i]);
      if (norma(v) < 1e-5) continue;
      const d = restar(clip[k].muneca[i], clip[k].pedidas[i]);
      atras = Math.max(atras, -(d[0] * v[0] + d[1] * v[1] + d[2] * v[2]) / norma(v));
    }
  }
  assert.ok(atras <= 0.02, `una mano se queda ${mm(atras)} mm detrás de su camino`);
  enTodo("APILAR", peorDeTodo(datosCon({ APILAR: apilar() }), "APILAR"));
});

// Con los datos de verdad: las aprobadas y AYUDAR (el clip de ITESO de la animación publicada, con las dos manos). Las de la
// ronda 2, por clip (glosa y origen): lo más que la regla aparta una muñeca en el clip (m) y en cuántos cuadros se tocan las
// manos de los que se tocan en los datos (como medir_cruces, 60 cuadros/s).
const RONDA2 = {
  "AYUDAR iteso-0/Ayudar/32": { desv: 0.171, conservados: 13, cuadros: 78 },
  "POR-FAVOR propio-p4/sesion_p4_2026-12-03-19-02/0037": { desv: 0.038, conservados: 58, cuadros: 58 },
  "ABRAZAR canal-B/iQNQ3wRHCt4/04": { desv: 0.183, conservados: 0, cuadros: 7 },
  "ABRAZAR uaemex-03/03181": { desv: 0.001, conservados: 0, cuadros: 0 },
  "ACTOR uaemex-03/03206": { desv: 0.028, conservados: 0, cuadros: 63 },
  "TIA canal-B/TzfEPqQtYFc/10": { desv: 0.009, conservados: 0, cuadros: 0 },
  "TIA uaemex-06/06065": { desv: 0.096, conservados: 0, cuadros: 9 },
  "CABEZA canal-B/S4CY17MjgPk/00": { desv: 0.009, conservados: 0, cuadros: 0 },
  "CABEZA uaemex-01/01134": { desv: 0.001, conservados: 0, cuadros: 0 },
};
/** Lo más que la regla aparta una muñeca en el clip y el contacto conservado (como medir_cruces) de una glosa. */
function desviacionYContacto(datos, glosa) {
  const avatar = A.M.crear(datos);
  avatar.fijarVisible(avatar.reposo.pose);
  const esq = avatar.esqueleto;
  const brazos = Object.values(esq.brazos);
  let [desv, cuadrosC, conservados] = [0, 0, 0];
  dibujarLinea(A.M, esq, avatar.construirLinea([{ tipo: "glosa", glosa }]), ({ pose, indice, brazos: dib }) => {
    if (indice !== 1) return;
    const p = (mp) => esq.p(pose, mp);
    const hombros = medio(p(11), p(12));
    const k = norma(restar(p(11), p(12))) / 0.36;
    const piezas = (lados, manos) => brazos.map((br, i) => ({ ...K.piezasDelBrazo({ hombro: pose.cuerpo[br.hombro], hombros, codo: lados[i].codo, muneca: lados[i].muneca, k }), mano: manos[i] ? K.piezaDeMano(manos[i], i === 0, PALMA) : null }));
    const pedidas = brazos.map((br) => sumar(pose.cuerpo[br.muneca], pose.desplazamientos?.[br.mano] ?? [0, 0, 0]));
    dib.forEach((b, i) => { if (b.mano) desv = Math.max(desv, norma(restar(b.muneca, pedidas[i]))); });
    const manosDatos = brazos.map((br, i) => (pose.manos[br.mano] ? anatomizar(pose.manos[br.mano].map((q) => sumar(q, pose.desplazamientos?.[br.mano] ?? [0, 0, 0])), { derecha: i === 1, palma: PALMA }) : null));
    const pd = piezas(brazos.map((br, i) => ({ codo: pose.cuerpo[br.codo], muneca: pedidas[i] })), manosDatos);
    const pz = piezas(dib, dib.map((b) => b.mano));
    const pares = [["mano", "mano"], ["mano", "antebrazo"], ["antebrazo", "mano"]].filter(([a, b]) => pd[0][a] && pd[1][b] && K.profundidadPiezas(pd[0][a], pd[1][b]) > 0);
    if (!pares.length) return;
    cuadrosC++;
    if (Math.min(...pares.map(([a, b]) => (pz[0][a] && pz[1][b] ? -K.profundidadPiezas(pz[0][a], pz[1][b]) : Infinity))) <= 0.003) conservados++;
  }, { fps: 60 });
  return { desv, cuadros: cuadrosC, conservados };
}

const conDatos = { skip: !(RUTA_REAL && existsSync(RUTA_REAL)) && "sin LSM_ANIMACIONES" };

test("con los datos de verdad, las aprobadas (POR-FAVOR, ABRAZAR, ACTOR, TÍA, CABEZA) y AYUDAR no cambian: desviación y contacto como en la ronda 2", conDatos, () => {
  const datos = JSON.parse(readFileSync(RUTA_REAL, "utf8"));
  const malas = [];
  let probadas = 0;
  for (const g of ["POR-FAVOR", "ABRAZAR", "ACTOR", "TIA", "CABEZA", "AYUDAR"]) {
    const antes = RONDA2[`${g} ${datos.glosas[g]?.origen}`];
    if (!antes) continue;
    probadas++;
    const r = desviacionYContacto(datos, g);
    if (r.desv > antes.desv + 0.002) malas.push(`${g}: la muñeca se aparta ${mm(r.desv)} mm (ronda 2: ${mm(antes.desv)})`);
    if (r.conservados < antes.conservados) malas.push(`${g}: se tocan en ${r.conservados} de ${r.cuadros} (ronda 2: ${antes.conservados} de ${antes.cuadros})`);
  }
  assert.ok(probadas >= 4, `solo ${probadas} glosas con un clip conocido`);
  assert.deepEqual(malas, []);
});

test("con los datos de verdad, el deletreo (HOLA) no pasa por la regla: nada se corrige y nada brinca", conDatos, () => {
  const datos = JSON.parse(readFileSync(RUTA_REAL, "utf8"));
  const letras = ["H", "O", "L", "A"].filter((l) => datos.letras?.[l]);
  if (letras.length < 4) return;
  const avatar = A.M.crear(datos);
  avatar.fijarVisible(avatar.reposo.pose);
  const linea = avatar.construirLinea([{ tipo: "deletreo", letras }]);
  const cuadros = trazar(avatar, linea).filter((c) => c.indice > 0 && c.indice < linea.length - 1);
  const lejos = Math.max(0, ...cuadros.flatMap((c) => c.correcciones.map((v) => norma(v))));
  assert.ok(lejos === 0, `la regla mueve una muñeca ${mm(lejos)} mm en las letras`);
  const malos = brincos(trazar(avatar, linea));
  assert.deepEqual(malos, [], malos.join("; "));
});

test("con los datos de verdad, BRAZO de la vista previa: al terminar se aparta la mano que baja, no el antebrazo quieto (sin la «pausa»)", conDatos, (t) => {
  // (ronda 2: el antebrazo izquierdo, quieto en la seña, salía 112 mm hacia adelante en el último medio segundo y regresaba
  // mientras la seña ya estaba quieta; eso parecía una pausa que era parte de la seña. Ahora se aparta la mano derecha, que es
  // la que se mueve: CEDE. Solo con el clip del canal, que es el que revisó la integrante.)
  const datos = JSON.parse(readFileSync(RUTA_REAL, "utf8"));
  if (datos.glosas.BRAZO?.origen !== "canal-B/S4CY17MjgPk/06") { t.skip(`BRAZO viene de otro clip (${datos.glosas.BRAZO?.origen ?? "ninguno"})`); return; }
  const cuadros = dibujarConPedidas(datos, "BRAZO");
  const clip = cuadros.filter((c) => c.indice === 1);
  const tFin = clip.at(-1).t;
  const fin = clip.filter((c) => c.t > tFin - 0.5);
  const quieto = Math.max(...fin.map((c) => norma(restar(c.muneca[0], c.pedidas[0]))));
  assert.ok(quieto <= 0.03, `el antebrazo izquierdo se aparta ${mm(quieto)} mm al terminar (ronda 2: 112)`);
  // (y lo que se mueve la corrección mientras el clip está quieto, sumado en el último medio segundo, que es lo que se veía
  // como pausa: ronda 2, 226 mm el antebrazo izquierdo y 0 la mano derecha)
  const extra = [0, 0];
  for (let k = 1; k < fin.length; k++) for (const i of [0, 1]) {
    if (fin[k].vp[i] >= 0.15) continue;
    extra[i] += norma(restar(restar(fin[k].muneca[i], fin[k].pedidas[i]), restar(fin[k - 1].muneca[i], fin[k - 1].pedidas[i])));
  }
  assert.ok(extra[0] <= 0.02 && extra[1] <= 0.04, `con el clip quieto, la corrección se mueve ${mm(extra[0])} mm (izquierda) y ${mm(extra[1])} mm (derecha); ronda 2: 226 y 0`);
  assert.ok(pausaAlTerminar(cuadros) <= 0.15, `las manos quedan quietas ${pausaAlTerminar(cuadros).toFixed(2)} s antes de regresar`);
  enTodo("BRAZO", peorDeTodo(datos, "BRAZO"));
});

/** Lo que el paso de cada brazo en los bordes del clip (entrada y regreso) excede a sus pasos vecinos: codo y muñeca en mm, mano en °. */
function costuras(cuadros) {
  const paso = (j, i) => {
    const [a, b] = [cuadros[j - 1]?.brazos[i], cuadros[j]?.brazos[i]];
    if (!a || !b) return { codo: 0, muneca: 0, mano: 0 };
    return { codo: 1000 * norma(restar(b.codo, a.codo)), muneca: 1000 * norma(restar(b.muneca, a.muneca)), mano: a.marco && b.marco ? anguloEntreMarcos(a.marco, b.marco) : 0 };
  };
  const ini = cuadros.findIndex((c) => c.indice === 1);
  const fin = cuadros.findIndex((c) => c.indice === 2);
  let peor = { exceso: 0, donde: "" };
  for (const [j, borde] of [[ini, "entrada"], [fin, "regreso"]]) {
    if (j < 2 || j + 1 >= cuadros.length) continue;
    for (const i of [0, 1]) {
      const [a, s, b] = [paso(j - 1, i), paso(j, i), paso(j + 1, i)];
      for (const q of ["codo", "muneca", "mano"]) {
        const exceso = s[q] - Math.max(a[q], b[q]);
        if (exceso > peor.exceso) peor = { exceso, donde: `${borde}, ${i ? "der" : "izq"}, ${q} ${s[q].toFixed(1)} (vecinos ${Math.max(a[q], b[q]).toFixed(1)})` };
      }
    }
  }
  return peor;
}
// Los bordes que ya brincaban en la ronda 2 (más de 8), por clip (lo que excede, mm o °), en la vista previa y la publicada;
// la prueba pide que no empeoren.
const COSTURAS_RONDA2 = {
  "TAXI uaemex-01/01151": 24.2, "ESPOSA uaemex-01/01048": 27.4, "CINE canal-B/TuuyArehf3M/04": 12.1, "TREN canal-B/rAYxfMOwHWU/06": 11.5,
  "BUENAS-TARDES propio-p4/sesion_p4_2026-12-03-19-02/0012": 27.7,
};
test("con los datos de verdad, en todas las glosas, ni el codo ni la muñeca ni la mano brincan al entrar al clip o al empezar el regreso", conDatos, () => {
  // (revisión de la ronda 3: en CIEGO el codo brincaba 43 mm y la mano 15° en el primer cuadro del regreso; las pruebas de los
  // bordes solo usaban clips hechos a mano)
  const datos = JSON.parse(readFileSync(RUTA_REAL, "utf8"));
  const avatar = A.M.crear(datos);
  const malas = [];
  for (const g of Object.keys(datos.glosas)) {
    avatar.fijarVisible(avatar.reposo.pose);
    const { exceso, donde } = costuras(trazar(avatar, avatar.construirLinea([{ tipo: "glosa", glosa: g }])));
    const antes = COSTURAS_RONDA2[`${g} ${datos.glosas[g].origen}`];
    if (exceso > Math.max(8, antes != null ? antes + 2 : 0)) malas.push(`${g}: ${donde}${antes != null ? ` (ronda 2: ${antes})` : ""}`);
  }
  assert.deepEqual(malas, []);
});

test("con los datos de verdad, CONTAR: al entrar al clip, con las manos tocándose desde el primer cuadro, nada brinca ni se atraviesa (120 cuadros/s)", conDatos, (t) => {
  // (si la dirección nueva de las manos se usara en un grupo que empieza con el clip, la transición de entrada, que se resuelve
  // como antes, llegaba a otra cosa: la mano brincaba 33 cm y se atravesaba 34 mm)
  const datos = JSON.parse(readFileSync(RUTA_REAL, "utf8"));
  if (datos.glosas.CONTAR?.origen !== "iteso-0/Contar/27") { t.skip(`CONTAR viene de otro clip (${datos.glosas.CONTAR?.origen ?? "ninguno"})`); return; }
  const avatar = A.M.crear(datos);
  avatar.fijarVisible(avatar.reposo.pose);
  const { exceso, donde } = costuras(trazar(avatar, avatar.construirLinea([{ tipo: "glosa", glosa: "CONTAR" }])));
  assert.ok(exceso <= 8, `CONTAR: ${donde}`);
  enTodo("CONTAR a 120", peorDeTodo(datos, "CONTAR", 120));
});

test("con los datos de verdad, al interrumpir CIEGO y BRAZO a media seña («Repetir»), ni la mano ni el codo brincan", conDatos, () => {
  // (revisión de la ronda 3: al 90 % del clip de CIEGO la mano giraba 3° de golpe)
  const datos = JSON.parse(readFileSync(RUTA_REAL, "utf8"));
  const malas = [];
  for (const g of ["CIEGO", "BRAZO"].filter((x) => datos.glosas[x])) {
    for (const [parte, fraccion] of [[1, 0.3], [1, 0.6], [1, 0.9], [2, 0.5]]) {
      const avatar = A.M.crear(datos);
      avatar.fijarVisible(avatar.reposo.pose);
      const linea = avatar.construirLinea([{ tipo: "glosa", glosa: g }]);
      const partes = partesStub();
      const corta = linea.slice(0, parte + 1).map((s, k) => (k === parte ? { ...s, dur: fraccion * s.dur } : s));
      const antes = trazar(avatar, corta, { partes });
      avatar.fijarVisible(antes.at(-1).pose);
      const despues = trazar(avatar, [avatar.construirLinea([{ tipo: "glosa", glosa: g }])[0]], { partes });
      const [a, b] = [antes.at(-1).brazos, despues[0].brazos];
      for (const i of [0, 1]) {
        const donde = `${g}, parte ${parte} al ${100 * fraccion} %, brazo ${i ? "der" : "izq"}`;
        if (norma(restar(a[i].muneca, b[i].muneca)) >= 0.001) malas.push(`${donde}: la muñeca brinca ${mm(norma(restar(a[i].muneca, b[i].muneca)))} mm`);
        if (norma(restar(a[i].codo, b[i].codo)) >= 0.001) malas.push(`${donde}: el codo brinca ${mm(norma(restar(a[i].codo, b[i].codo)))} mm`);
        if (a[i].marco && b[i].marco && anguloEntreMarcos(a[i].marco, b[i].marco) >= 1) malas.push(`${donde}: la mano gira ${anguloEntreMarcos(a[i].marco, b[i].marco).toFixed(1)}°`);
      }
    }
  }
  assert.deepEqual(malas, []);
});

test("con los datos de verdad, ADULTO: de dos manos que se tocan de lado, la que casi no se mueve casi no se aparta", conDatos, (t) => {
  // (Parte 5: si una mano se mueve en el clip y la otra casi no, la que se mueve se aparta el 85 %. Ronda 2: la mano derecha,
  // casi quieta, se apartaba 35 mm; con el reparto al revés, 32 mm)
  const datos = JSON.parse(readFileSync(RUTA_REAL, "utf8"));
  if (datos.glosas.ADULTO?.origen !== "uaemex-04/04086") { t.skip(`ADULTO viene de otro clip (${datos.glosas.ADULTO?.origen ?? "ninguno"})`); return; }
  const clip = dibujarConPedidas(datos, "ADULTO").filter((c) => c.indice === 1);
  const quieta = Math.max(...clip.map((c) => norma(restar(c.muneca[1], c.pedidas[1]))));
  assert.ok(quieta <= 0.015, `la mano derecha, casi quieta, se aparta ${mm(quieta)} mm (ronda 2: 35)`);
});

test("con los datos de verdad, el puño sobre la palma de AYUDAR (ITESO) queda apoyado: se toca en lo más alto de la subida", { ...conDatos, todo: "N18, ronda 4: con la regla que acerca (ACERCAR) el puño de AYUDAR de la publicada se toca en 34 de 78 cuadros (rondas 2 y 3: 13) y la muñeca se sigue apartando 171 mm, pero no llega al 80 %: la regla resuelve con la mano gruesa, que en las orillas de la palma sobra hasta 15 mm, y acerca a lo más 4 cm (ver NOTAS_ESTUDIO, N18, Parte 6)" }, (t) => {
  const datos = JSON.parse(readFileSync(RUTA_REAL, "utf8"));
  if (!RONDA2[`AYUDAR ${datos.glosas.AYUDAR?.origen}`]) { t.skip(`AYUDAR viene de otro clip (${datos.glosas.AYUDAR?.origen ?? "ninguno"})`); return; }
  const r = desviacionYContacto(datos, "AYUDAR");
  assert.ok(r.conservados / r.cuadros >= 0.8, `se tocan en ${r.conservados} de ${r.cuadros} cuadros`);
});
