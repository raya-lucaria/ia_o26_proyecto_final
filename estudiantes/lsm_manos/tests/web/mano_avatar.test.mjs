// N18 · Límites de la mano con el avatar real (avatar.js sin navegador) sobre clips sintéticos: ningún
// giro del antebrazo imposible, la muñeca dentro de sus topes por dirección, los dedos sin cambios
// imposibles, en el clip y en las transiciones, igual a 30, 60 y 120 cuadros/s, y sin tocar las letras.
// Solo usa herramientas/mano_medidas.mjs para medir (no web/limites.js), así que también corre con el
// avatar de antes de N18: con él estas pruebas fallan (ver docs/NOTAS_ESTUDIO.md, N18).
import { test } from "node:test";
import assert from "node:assert/strict";

import { anatomizar, limitarMuneca, marcoMano, norma, restar, sumar, unitario, cruz, escalar } from "../../web/cinematica.js";
import { cargarAvatar, dibujarLinea } from "../../herramientas/avatar_sin_navegador.mjs";
import { anguloEntreMarcos, anguloMano, angulosDedos, desenrollar, flexionCodo } from "../../herramientas/mano_medidas.mjs";
import { INDICES, RELAJADA, UNO, DOBLADO, colocar, cuadro, ejes } from "./sinteticos.mjs";

const RAIZ = process.env.AVATAR_RAIZ ?? new URL("../..", import.meta.url).pathname; // (otra versión del avatar, para comparar)
const A = await cargarAvatar(RAIZ);
const DT = 1 / 60;
const FPS = 15;
const HOMBRO_DER = [-0.18, 0, 0];

/** La palma girada `a` radianes alrededor de los dedos (`dedos` unitario), desde `base` (perpendicular a ellos). */
const palmaGirada = (dedos, base, a) => {
  const u = unitario(restar(base, escalar(dedos, base[0] * dedos[0] + base[1] * dedos[1] + base[2] * dedos[2])));
  const v = cruz(dedos, u);
  return sumar(escalar(u, Math.cos(a)), escalar(v, Math.sin(a)));
};

/** Datos con unas glosas (nombre → cuadros), las letras de siempre y 15 cuadros/s. */
const datosCon = (glosas) => ({
  fps: FPS, cuerpo_indices: INDICES,
  glosas: Object.fromEntries(Object.entries(glosas).map(([g, cuadros]) => [g, { cuadros, origen: "canal-B/prueba/n18" }])),
  letras: { A: { mano: RELAJADA }, B: { mano: RELAJADA }, D: { mano: UNO } },
  letras_con_movimiento: [],
});

/** Dibuja una frase (glosas y deletreos) a `fps` y devuelve, por cuadro, lo medido del brazo derecho. */
function dibujarFrase(datos, tokens, fps = 60) {
  const avatar = A.M.crear(datos);
  avatar.fijarVisible(avatar.reposo.pose);
  const linea = avatar.construirLinea(tokens.map((t) => (typeof t === "string" ? { tipo: "glosa", glosa: t } : t)));
  const cuadros = [];
  const br = avatar.esqueleto.brazos.der;
  dibujarLinea(A.M, avatar.esqueleto, linea, ({ t, pose, segmento, indice, en, brazos }) => {
    const b = brazos[1];
    const hombro = pose.cuerpo[br.hombro];
    cuadros.push({
      t, indice, en, letra: segmento.letra ?? null, dur: segmento.dur, puntos: b.mano.puntos, codo: b.codo, muneca: b.muneca,
      ...anguloMano(b.mano.puntos, hombro, b.codo, b.muneca, true), flex: flexionCodo(hombro, b.codo, b.muneca), dedos: angulosDedos(b.mano.puntos),
    });
  }, { fps });
  return cuadros;
}

/**
 * El giro (grados, desenrollado; la parte de giro de la descomposición giro–balanceo, que no salta con la
 * mano muy doblada) de los cuadros con el codo doblado (el giro neutro existe) y su velocidad máxima.
 */
function giros(cuadros, filtro = () => true) {
  const serie = desenrollar(cuadros.map((c) => (filtro(c) && c.flex >= 25 ? c.giroST : null)));
  const v = serie.filter((x) => x !== null);
  let vel = 0;
  for (let k = 1; k < serie.length; k++) if (serie[k] !== null && serie[k - 1] !== null) vel = Math.max(vel, Math.abs(serie[k] - serie[k - 1]) / DT);
  return { amplitud: Math.max(...v) - Math.min(...v), maximo: Math.max(...v.map(Math.abs)), vel, cuadros: v.length };
}

// La muñeca frente al pecho, con el codo doblado: los dedos siguen al antebrazo de los datos.
const W = [-0.2, -0.16, 0.28];
const DEDOS = unitario(restar(W, sumar(sumar(HOMBRO_DER, W).map((v) => v / 2), [-0.06, -0.12, -0.04])));
const ARRIBA = [0, 1, 0];

test("un giro de 360° de la mano en los datos no se dibuja: el antebrazo gira lo que una persona", () => {
  // MediaPipe a veces hace girar la mano una vuelta entera sobre su eje (NOSOTROS): 24 cuadros, 225 °/s.
  const cuadros = Array.from({ length: 30 }, (_, f) => cuadro(W, colocar(RELAJADA, ejes(DEDOS, palmaGirada(DEDOS, ARRIBA, (2 * Math.PI * f) / 24)), W)));
  const dibujo = dibujarFrase(datosCon({ VUELTA: cuadros }), ["VUELTA"]);
  const g = giros(dibujo);
  assert.ok(g.cuadros > 60, `solo ${g.cuadros} cuadros con el codo doblado`);
  assert.ok(g.amplitud <= 180, `el giro recorre ${g.amplitud.toFixed(0)}°`);
  assert.ok(g.maximo <= 95, `el giro llega a ${g.maximo.toFixed(0)}° del neutro`);
  assert.ok(g.vel <= 760, `el giro va a ${g.vel.toFixed(0)} °/s`);
});

test("un volteo de palma de MediaPipe (varios cuadros) no voltea la mano dibujada", () => {
  // La palma hacia el cuerpo, y en los cuadros 8 a 13 volteada (los mismos puntos vistos por el dorso).
  const derecho = ejes(DEDOS, palmaGirada(DEDOS, ARRIBA, -Math.PI / 2));
  const volteado = ejes(DEDOS, palmaGirada(DEDOS, ARRIBA, Math.PI / 2));
  const cuadros = Array.from({ length: 24 }, (_, f) => cuadro(W, colocar(RELAJADA, f >= 8 && f <= 13 ? volteado : derecho, W)));
  const dibujo = dibujarFrase(datosCon({ VOLTEO: cuadros }), ["VOLTEO"]);
  const g = giros(dibujo, (c) => c.indice === 1); // en el clip
  assert.ok(g.amplitud <= 45, `en el clip el giro recorre ${g.amplitud.toFixed(0)}°`);
});

test("la muñeca no se dobla más de lo humano en ninguna dirección (palma, dorso, pulgar, meñique)", () => {
  // Cuatro poses que se sostienen: la mano doblada 70° hacia el meñique, 55° hacia el pulgar, 100° hacia la
  // palma y 95° hacia el dorso, respecto a los dedos de arriba (el codo no alcanza a enderezarlas todas).
  const z = palmaGirada(DEDOS, ARRIBA, -Math.PI / 2); // la palma hacia el cuerpo
  const x = cruz(DEDOS, z); // del meñique al índice
  const doblar = (eje, a) => unitario(sumar(escalar(DEDOS, Math.cos(a)), escalar(eje, Math.sin(a))));
  const poses = [
    ["menique", doblar(escalar(x, -1), (70 * Math.PI) / 180), z],
    ["pulgar", doblar(x, (55 * Math.PI) / 180), z],
    ["palma", doblar(z, (100 * Math.PI) / 180), null],
    ["dorso", doblar(escalar(z, -1), (95 * Math.PI) / 180), null],
  ];
  const glosas = {};
  for (const [nombre, dedos, palma] of poses) {
    const p = palma ?? unitario(cruz(x, dedos)); // al doblar hacia la palma, la palma sigue a los dedos
    glosas[nombre] = Array.from({ length: 16 }, () => cuadro(W, colocar(RELAJADA, ejes(dedos, nombre === "dorso" ? escalar(p, -1) : p), W)));
  }
  const datos = datosCon(glosas);
  const peor = {};
  for (const nombre of Object.keys(glosas)) {
    for (const c of dibujarFrase(datos, [nombre])) {
      peor.palma = Math.max(peor.palma ?? -Infinity, c.palma);
      peor.dorso = Math.max(peor.dorso ?? -Infinity, -c.palma);
      peor.pulgar = Math.max(peor.pulgar ?? -Infinity, -c.lado);
      peor.menique = Math.max(peor.menique ?? -Infinity, c.lado);
    }
  }
  assert.ok(peor.palma <= 76, `hacia la palma ${peor.palma.toFixed(0)}°`);
  assert.ok(peor.dorso <= 66, `hacia el dorso ${peor.dorso.toFixed(0)}°`);
  assert.ok(peor.pulgar <= 21, `hacia el pulgar ${peor.pulgar.toFixed(0)}°`);
  assert.ok(peor.menique <= 31, `hacia el meñique ${peor.menique.toFixed(0)}°`);
});

test("los dedos no cambian más rápido de lo humano aunque MediaPipe los haga temblar", () => {
  // El índice estirado y doblado en cuadros alternos (como el canal a 360p).
  const uno = ejes(DEDOS, palmaGirada(DEDOS, ARRIBA, -Math.PI / 2));
  const cuadros = Array.from({ length: 24 }, (_, f) => cuadro(W, colocar(f % 2 && f > 4 && f < 18 ? DOBLADO : UNO, uno, W)));
  const dibujo = dibujarFrase(datosCon({ TIEMBLA: cuadros }), ["TIEMBLA"]);
  let vel = 0;
  for (let k = 1; k < dibujo.length; k++) {
    vel = Math.max(vel, ...dibujo[k].dedos.map((v, j) => Math.abs(v - dibujo[k - 1].dedos[j]) / DT));
  }
  assert.ok(vel <= 760, `un dedo se mueve a ${vel.toFixed(0)} °/s`);
});

test("una forma de mano que se sostiene (bien vista) no cambia: los dedos dibujados son los de los datos", () => {
  const uno = ejes(DEDOS, palmaGirada(DEDOS, ARRIBA, -Math.PI / 2));
  const cuadros = Array.from({ length: 20 }, () => cuadro(W, colocar(UNO, uno, W)));
  const esperada = angulosDedos(anatomizar(colocar(UNO, uno, W), { derecha: true, palma: 0.105 }).puntos);
  const dibujo = dibujarFrase(datosCon({ UNO: cuadros }), ["UNO"]).filter((c) => c.indice === 1);
  for (const c of dibujo) c.dedos.forEach((v, j) => assert.ok(Math.abs(v - esperada[j]) < 1, `ángulo ${j}: ${v.toFixed(1)}° y en los datos ${esperada[j].toFixed(1)}°`));
});

test("de una seña con la palma arriba a una letra con la palma al frente, el giro va por el lado posible", () => {
  // La seña acaba con supinación (palma arriba) y la letra A va en pronación: el giro más corto en el
  // mundo pasa por media vuelta del antebrazo; el que una persona hace pasa por el neutro.
  const hombroDel = [0.04, -0.06, 0.28]; // la muñeca donde se deletrea, relativa al hombro (ESPACIO_DELETREO)
  const w = sumar(HOMBRO_DER, hombroDel);
  const dedos = unitario(restar(w, sumar(sumar(HOMBRO_DER, w).map((v) => v / 2), [-0.06, -0.12, -0.04])));
  const palmaArriba = ejes(dedos, palmaGirada(dedos, ARRIBA, 0));
  const cuadros = Array.from({ length: 14 }, () => cuadro(w, colocar(RELAJADA, palmaArriba, w)));
  const dibujo = dibujarFrase(datosCon({ ARRIBA: cuadros }), ["ARRIBA", { tipo: "deletreo", letras: ["A"] }]);
  const paso = dibujo.filter((c) => c.indice === 2); // la transición a la letra
  const g = giros(paso);
  assert.ok(g.cuadros >= 10);
  assert.ok(g.maximo <= 110, `en el paso a la letra el giro llega a ${g.maximo.toFixed(0)}°`);
});

test("las letras sostenidas no cambian de forma ni de orientación", () => {
  const uno = ejes(DEDOS, palmaGirada(DEDOS, ARRIBA, -Math.PI / 2));
  // M: la mano relajada con los dedos doblados 50° hacia el meñique, como la M y la N de los datos (la orientación
  // es parte de la letra). Pasa el tope nuevo hacia el meñique (30°) y no el cono de antes (70°).
  const [mx, my, mz] = marcoMano(RELAJADA);
  const a = (50 * Math.PI) / 180;
  const girar = (q) => {
    const d = restar(q, RELAJADA[0]);
    const [u, v, w] = [d[0] * mx[0] + d[1] * mx[1] + d[2] * mx[2], d[0] * my[0] + d[1] * my[1] + d[2] * my[2], d[0] * mz[0] + d[1] * mz[1] + d[2] * mz[2]];
    const [u2, v2] = [u * Math.cos(a) - v * Math.sin(a), u * Math.sin(a) + v * Math.cos(a)];
    return sumar(RELAJADA[0], sumar(sumar(escalar(mx, u2), escalar(my, v2)), escalar(mz, w)));
  };
  const datos = datosCon({ UNO: Array.from({ length: 10 }, () => cuadro(W, colocar(UNO, uno, W))) }); // el reposo sale de las glosas
  datos.letras.M = { mano: RELAJADA.map(girar) };
  const dibujo = dibujarFrase(datos, ["UNO", { tipo: "deletreo", letras: ["D", "M", "A", "B"] }]);
  const sostenidas = dibujo.filter((c) => c.letra && c.dur >= 0.35 && c.en > 0.05);
  assert.ok(sostenidas.length > 40);
  assert.ok(sostenidas.some((c) => c.letra === "M"));
  for (const c of sostenidas) {
    // La forma: igual a la de los datos con la mano anatómica.
    const forma = datos.letras[c.letra].mano;
    const esperada = anatomizar(forma.map((q) => sumar(c.muneca, restar(q, forma[0]))), { derecha: true, palma: 0.105 });
    const local = (p) => p.map((q) => restar(q, p[0]));
    const [pa, pb] = [local(c.puntos), local(esperada.puntos)];
    const d = Math.max(...pa.map((q, j) => Math.abs(norma(q) - norma(pb[j]))));
    assert.ok(d < 1e-6, `${c.letra}: la forma cambia ${(1000 * d).toFixed(3)} mm`);
    // La orientación: la de los datos, solo con el cono de antes (limitarMuneca, 70°) respecto al antebrazo dibujado.
    const conCono = limitarMuneca(esperada, c.codo, c.muneca);
    const giro = anguloEntreMarcos(marcoMano(c.puntos), marcoMano(conCono.puntos));
    assert.ok(giro < 0.1, `${c.letra}: la mano gira ${giro.toFixed(1)}° respecto a la letra`);
  }
});

test("la mano dibujada es la misma a 30, 60 y 120 cuadros/s en los mismos instantes", () => {
  const cuadros = Array.from({ length: 30 }, (_, f) => cuadro(W, colocar(RELAJADA, ejes(DEDOS, palmaGirada(DEDOS, ARRIBA, (2 * Math.PI * f) / 24)), W)));
  const datos = datosCon({ VUELTA: cuadros });
  const porInstante = [30, 60, 120].map((fps) => new Map(dibujarFrase(datos, ["VUELTA"], fps).map((c) => [Math.round(c.t * 120), c])));
  let peor = 0;
  for (const [k, c] of porInstante[0]) {
    for (const otro of porInstante.slice(1)) {
      const d = otro.get(k);
      if (!d) continue;
      const marco = (p) => {
        const y = unitario(restar(p[9], p[0]));
        const x = unitario(restar(restar(p[5], p[17]), escalar(y, (p[5][0] - p[17][0]) * y[0] + (p[5][1] - p[17][1]) * y[1] + (p[5][2] - p[17][2]) * y[2])));
        return [x, y, cruz(x, y)];
      };
      peor = Math.max(peor, anguloEntreMarcos(marco(c.puntos), marco(d.puntos)));
    }
  }
  assert.ok(peor < 3, `la mano cambia ${peor.toFixed(1)}° con los cuadros por segundo`);
});

test("las letras, también las de trazo y los cambios de letra, se dibujan igual a 30, 60 y 120 cuadros/s", () => {
  // Antes el codo de la mano que deletrea se buscaba al dibujar, desde el del cuadro anterior, y se deslizaba a lo más
  // 6° por cuadro dibujado: con otros cuadros por segundo (o a 0.5× y 1.5×) la mano cambiaba hasta 46° en la Ñ.
  const uno = ejes(DEDOS, palmaGirada(DEDOS, ARRIBA, -Math.PI / 2));
  const datos = datosCon({ UNO: Array.from({ length: 10 }, () => cuadro(W, colocar(UNO, uno, W))) });
  datos.letras_con_movimiento = ["Z"]; // (la Z es la D con su trazo)
  const frase = ["UNO", { tipo: "deletreo", letras: ["A", "Z", "D", "B"] }, "UNO"];
  const porInstante = [30, 60, 120].map((fps) => new Map(dibujarFrase(datos, frase, fps).map((c) => [Math.round(c.t * 120), c])));
  let [mano, codo] = [0, 0];
  for (const [k, c] of porInstante[1]) {
    for (const otro of [porInstante[0], porInstante[2]]) {
      const d = otro.get(k);
      if (!d) continue;
      mano = Math.max(mano, anguloEntreMarcos(marcoMano(c.puntos), marcoMano(d.puntos)));
      codo = Math.max(codo, norma(restar(c.codo, d.codo)));
    }
  }
  assert.ok(mano < 1, `la mano cambia ${mano.toFixed(1)}° con los cuadros por segundo`);
  assert.ok(codo < 0.002, `el codo cambia ${(1000 * codo).toFixed(1)} mm con los cuadros por segundo`);
});

test("una mano que MediaPipe dejó de ver sigue al antebrazo y no se tuerce", () => {
  // Se ve 3 cuadros abajo y luego no (rellenarManos la copia); la muñeca sube frente a la cara.
  const abajo = [-0.2, -0.42, 0.12];
  const arriba = [-0.18, 0.12, 0.22];
  const cuadros = Array.from({ length: 22 }, (_, f) => {
    const t = Math.min(1, f / 12);
    const w = abajo.map((v, k) => v + (arriba[k] - v) * t);
    const dedos = unitario(restar(w, sumar(sumar(HOMBRO_DER, w).map((v) => v / 2), [-0.06, -0.12, -0.04])));
    return cuadro(w, f < 3 ? colocar(RELAJADA, ejes(dedos, palmaGirada(dedos, [1, 0, 0], 0)), w) : null);
  });
  const g = giros(dibujarFrase(datosCon({ COPIA: cuadros }), ["COPIA"]));
  assert.ok(g.maximo <= 95, `el giro llega a ${g.maximo.toFixed(0)}°`);
});
