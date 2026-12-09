// N17 · Tabla para señalar (web/senalar.js): la geometría del cuerpo, el giro para apuntar y, con el
// avatar real (avatar.js sin navegador, herramientas/avatar_sin_navegador.mjs) sobre clips sintéticos
// (tests/web/sinteticos.mjs): con la tabla apagada queda igual que main, la punta toca a ~1 mm, el
// índice apunta al lugar, las transiciones no brincan y las letras no cambian.
import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";

import { anatomizar, espejo, manoRelajada, marcoMano, norma, punto, restar, sumar, unitario } from "../../web/cinematica.js";
import * as S from "../../web/senalar.js";
import { cargarAvatar, dibujarLinea } from "../../herramientas/avatar_sin_navegador.mjs";
import { huellaSinTabla } from "../../herramientas/huella_avatar.mjs";
import {
  DOBLADO, MARCOS as marcos, OREJA, UNO, clipQueSostiene, colocar, cuadro, datosSinteticos, distancia, ejes, enSuMarco, reflejarGlosa,
} from "./sinteticos.mjs";

const {
  PUNTOS_CUERPO, TABLA_SENALAR, avanceDelTrazo, distanciaAPieza, errorDeApuntado, fueraDePiezas, giroParaApuntar, hundimiento,
  objetivoDeContacto, pesosDeContacto, piezasEnMundo, puntoDeContacto, puntoDelCuerpo, radiosDeMuestras, rotar,
} = S;

const piezas = piezasEnMundo(marcos.cabeza);
const PALMA = 0.105;
const sobreCabeza = (q) => Math.min(...Object.values(piezas).map((pz) => distanciaAPieza(q, pz)));
const RAIZ = new URL("../..", import.meta.url).pathname;

// ---------- Geometría ----------

test("cada punto de la cabeza cae en la superficie de afuera: ninguna otra pieza lo tapa", () => {
  for (const [nombre, def] of Object.entries(PUNTOS_CUERPO)) {
    if (!def.rayo) continue;
    const { punto: q, pieza } = puntoDelCuerpo(nombre, marcos);
    assert.ok(Math.abs(distanciaAPieza(q, piezas[pieza])) < 1e-6, `${nombre} no está en su pieza`);
    for (const [otra, pz] of Object.entries(piezas)) {
      if (otra !== pieza) assert.ok(distanciaAPieza(q, pz) > -1e-4, `${nombre} queda dentro de ${otra}`);
    }
  }
});

test("en cada parte de la cara, la punta del índice (con su grosor) queda fuera de todas las piezas", () => {
  // Revisar solo el punto no basta: en bigote_centro la esfera de la punta entraba 1.7 mm en la nariz y en oido_der 1.3 mm en la oreja.
  const radio = S.radioDeContacto(8, PALMA);
  for (const [nombre, def] of Object.entries(PUNTOS_CUERPO)) {
    if (!def.rayo) continue;
    const piel = sobreCabeza(objetivoDeContacto({ parte: nombre, con: 8 }, marcos, PALMA)) - radio;
    assert.ok(piel > 0.0009, `${nombre}: la punta queda a ${(1000 * piel).toFixed(2)} mm`);
  }
});

test("la distancia aproximada a la oreja es casi la exacta cerca de la superficie", () => {
  const oreja = piezas.oreja_der;
  const exacta = (q) => {
    let minimo = Infinity;
    for (let i = 0; i <= 200; i++) for (let j = 0; j < 400; j++) {
      const [t, f] = [(Math.PI * i) / 200, (2 * Math.PI * j) / 400];
      const s = [Math.sin(t) * Math.cos(f), Math.cos(t), Math.sin(t) * Math.sin(f)].map((v, k) => v * oreja.radios[k]);
      minimo = Math.min(minimo, norma(restar(q, sumar(oreja.centro, s))));
    }
    return minimo;
  };
  for (const d of [[-1, 0, 0.5], [-0.3, 1, 0.4], [0.2, -1, 1], [-1, -0.2, -0.3]]) {
    for (const afuera of [0.003, 0.01, 0.02]) {
      const s = d.map((v) => v / Math.hypot(...d.map((w, k) => w / oreja.radios[k])));
      const n = s.map((v, k) => v / oreja.radios[k] ** 2);
      const q = sumar(sumar(oreja.centro, s), n.map((v) => (v / norma(n)) * afuera));
      assert.ok(Math.abs(distanciaAPieza(q, oreja) - exacta(q)) < 0.0015, `dirección ${d}, a ${afuera} m`);
    }
  }
});

test("el objetivo de OREJAS deja la piel de la punta a la holgura de la oreja; el de OJOS, a 1 cm más", () => {
  const radio = radiosDeMuestras(PALMA)[8];
  const piel = (entrada) => sobreCabeza(objetivoDeContacto(entrada, marcos, PALMA)) - radio;
  assert.ok(Math.abs(piel(TABLA_SENALAR.OREJAS) - 0.001) < 2e-4);
  assert.ok(Math.abs(piel(TABLA_SENALAR.OJOS) - 0.011) < 2e-4);
});

test("fueraDePiezas saca una mano metida en la cabeza y no mueve una que está afuera", () => {
  const forma = manoRelajada(PALMA);
  const radios = radiosDeMuestras(PALMA);
  const centro = marcos.cabeza.centro;
  const adentro = forma.map((q) => sumar(q, sumar(centro, [0, -0.05, 0.05])));
  const d = fueraDePiezas(adentro, piezas, radios, centro);
  assert.ok(norma(d) > 0.01);
  assert.ok(hundimiento(adentro.map((q) => sumar(q, d)), piezas, radios) < 5e-4);
  assert.equal(norma(fueraDePiezas(forma.map((q) => sumar(q, [0, -0.3, 0.3])), piezas, radios, centro)), 0);
});

test("giroParaApuntar deja el índice hacia el lugar sin mover la muñeca", () => {
  const mano = anatomizar(manoRelajada(PALMA).map((q) => sumar(q, [-0.2, 0, 0.3])), { derecha: true, palma: PALMA }).puntos;
  for (const lugar of [[0, -0.1, 1], [-0.6, -0.1, 0.6], [0.5, 0.4, 0.2]]) {
    const q = giroParaApuntar(mano, lugar);
    const girada = mano.map((x) => sumar(mano[0], rotar(q, restar(x, mano[0]))));
    assert.ok(errorDeApuntado(girada, lugar) < 0.5, `lugar ${lugar}: ${errorDeApuntado(girada, lugar)}°`);
    assert.deepEqual(girada[0], mano[0]);
  }
});

test("la ventana de contacto rodea al cuadro más cercano y tiene rampas suaves", () => {
  const d = [0.3, 0.2, 0.1, 0.05, 0.04, 0.05, 0.06, 0.2, 0.3, 0.3, 0.3, 0.3];
  const { pesos, ventana } = pesosDeContacto(d.length, (i) => d[i], { tolerancia: 0.025, rampa: 2 });
  assert.deepEqual(ventana, [3, 6]);
  assert.deepEqual(pesos.slice(3, 7), [1, 1, 1, 1]);
  assert.ok(pesos[2] > pesos[1] && pesos[1] > pesos[0] && pesos[0] === 0);
  assert.equal(pesos[9], 0);
});

test("la ventana para señalar es donde la muñeca se sostiene, del lado del lugar", () => {
  // sube (0-3), se sostiene a un lado (4-10), va al centro y se sostiene otra vez más tiempo (12-22)
  const pos = (i) => (i < 4 ? [-0.1, -0.3 + 0.1 * i] : i <= 10 ? [-0.3, 0.05] : i === 11 ? [-0.15, 0.05] : [0, 0.05]);
  assert.deepEqual(S.ventanaQuieta(23, pos, { lado: [-1, 0] }), [4, 10]);
  assert.deepEqual(S.ventanaQuieta(23, pos), [12, 22]); // sin lado: el tramo quieto más largo
});

test("el avance por el trazo no retrocede y recorre todo", () => {
  const a = avanceDelTrazo([0, 0, 0.1, 0.3, 0.25, 0.6, 0.9, 0.9, 0.9], [2, 6]);
  assert.deepEqual([a[0], a[1], a[2], a[6], a[8]], [0, 0, 0, 1, 1]);
  for (let i = 1; i < a.length; i++) assert.ok(a[i] >= a[i - 1]);
});

test("ELLA reflejada señala y toca del otro lado, fase por fase", () => {
  const e = S.espejoDeEntrada(TABLA_SENALAR.ELLA);
  assert.equal(e.mano, "izq");
  assert.deepEqual(S.fasesDe(e).map((f) => f.parte), ["tercero_izq", "menton"]);
});

test("en las rampas, el giro de la corrección cambia a lo más un paso por cuadro desde la ventana", () => {
  const eje = [0, 0, 1];
  // ventana [3, 5]; antes y después, volteos de casi 180° de un cuadro al siguiente
  const angulos = [3.0, -3.0, 2.9, 0.1, 0.12, 0.1, -3.0, 3.0, -2.9];
  const qs = angulos.map((a) => S.cuaternionDeGiro(eje, a));
  const paso = (360 * Math.PI) / 180 / 15;
  const acotados = S.acotarGirosDeRampa(qs, [3, 5], paso);
  for (let i = 0; i < qs.length - 1; i++) assert.ok(S.anguloEntre(acotados[i], acotados[i + 1]) <= paso + 1e-9, `cuadros ${i}-${i + 1}`);
  assert.deepEqual(acotados.slice(3, 6), qs.slice(3, 6)); // la ventana no cambia
});

test("la tabla solo corrige clips de un origen con que se probó", () => {
  assert.equal(S.entradaDeTabla("ELLA", "canal-B/abc/03"), TABLA_SENALAR.ELLA);
  assert.equal(S.entradaDeTabla("ELLA", "propio-p4/sesion/0010"), null); // la mano se metía 7.7 cm en el pecho
  assert.equal(S.entradaDeTabla("BOCA", "uaemex-01/01132"), null); // no llegaba a la boca
  assert.equal(S.entradaDeTabla("YO", "propio-p2/sesion_p2_2026-11-29-08-15/0016"), TABLA_SENALAR.YO);
  assert.equal(S.entradaDeTabla("YO", "propio-p2/sesion_p2_2026-11-29-08-15/0099"), null); // otra repetición: sin medir
  assert.equal(S.entradaDeTabla("NOSOTROS", "uaemex-09/09176 (filtrada)"), TABLA_SENALAR.NOSOTROS);
  assert.equal(S.entradaDeTabla("CASA", "canal-B/abc/01"), null); // no está en la tabla
  assert.equal(S.entradaDeTabla("OREJAS", undefined), null);
});

test("del canal C solo se corrigen los clips medidos que hacen la seña de la entrada y pasan; el D no se probó", () => {
  assert.deepEqual(S.ORIGENES_PROBADOS, ["canal-B"]);
  for (const [glosa, corte] of [["TU", "01"], ["EL", "02"], ["ELLOS", "04"]]) {
    assert.equal(S.entradaDeTabla(glosa, `canal-C/5z9sla0NaA4/${corte}`), TABLA_SENALAR[glosa], glosa);
  }
  // Otra forma de la seña (YO con la mano en Y, USTEDES con la palma arriba y ELLAS con la marca de mujer) o una
  // corrección que no llega (ELLA: el señalar al lado no tiene ventana; NOSOTROS: la punta a 8.6 mm del pecho).
  for (const [glosa, corte] of [["YO", "00"], ["ELLA", "03"], ["ELLAS", "05"], ["NOSOTROS", "06"], ["USTEDES", "07"]]) {
    assert.equal(S.entradaDeTabla(glosa, `canal-C/5z9sla0NaA4/${corte}`), null, glosa);
  }
  assert.equal(S.entradaDeTabla("YO", "canal-C/tz4EH6uNSxY/05"), null); // otro clip del C: sin medir
  assert.equal(S.entradaDeTabla("OREJAS", "canal-D/abc/00"), null);
});

// ---------- El avatar con clips sintéticos ----------

const DATOS = datosSinteticos();
const A = await cargarAvatar(RAIZ);
const ACTIVAS_ORIGINALES = new Set(A.S.ACTIVAS);
const DT = 1 / 60;
const BRAZO_DER = { hombro: DATOS.cuerpo_indices.indexOf(12), codo: DATOS.cuerpo_indices.indexOf(14), muneca: DATOS.cuerpo_indices.indexOf(16) };

/** El avatar con las glosas `activas` en la tabla (y las opciones dadas), y lo dibujado de `linea(avatar)`. */
function dibujar(activas, linea, opciones = {}, { datos = DATOS, fps = 60 } = {}) {
  const antes = { ...A.S.OPCIONES_SENALAR };
  A.S.ACTIVAS.clear();
  for (const g of activas) A.S.ACTIVAS.add(g);
  Object.assign(A.S.OPCIONES_SENALAR, opciones);
  try {
    const avatar = A.M.crear(datos);
    const cuadros = [];
    dibujarLinea(A.M, avatar.esqueleto, linea(avatar), (c) => cuadros.push(c), { fps });
    return { avatar, cuadros };
  } finally {
    A.S.ACTIVAS.clear();
    for (const g of ACTIVAS_ORIGINALES) A.S.ACTIVAS.add(g);
    Object.assign(A.S.OPCIONES_SENALAR, antes);
  }
}
const deClip = (glosa, fps = DATOS.fps) => (avatar) => [{ dur: (avatar.clips.get(glosa).length - 1) / fps, pose: (t) => avatar.poseDeClip(avatar.clips.get(glosa), t), glosa }];
const frase = (...tokens) => (avatar) => {
  avatar.fijarVisible(avatar.reposo.pose);
  return avatar.construirLinea(tokens.map((t) => (typeof t === "string" ? { tipo: "glosa", glosa: t } : t)));
};
const posiciones = (cuadros) => cuadros.map((c) => c.brazos.map((b) => [b.codo, b.muneca, b.mano?.puntos ?? null]));

test("con la tabla apagada (y el elipsoide de la cara de antes) el avatar dibuja lo mismo que main", async () => {
  // La huella guardada es la de main (herramientas/huella_avatar.mjs con una copia de su web/).
  const guardada = JSON.parse(readFileSync(new URL("./fixtures/huella_avatar_sin_tabla.json", import.meta.url), "utf8"));
  assert.deepEqual(await huellaSinTabla(RAIZ), guardada);
});

test("las glosas fuera de la tabla y las letras no cambian al activarla", () => {
  const f = frase({ tipo: "deletreo", letras: ["D", "A"] }, "HACER", { tipo: "deletreo", letras: ["B"] });
  assert.deepEqual(posiciones(dibujar(ACTIVAS_ORIGINALES, f).cuadros), posiciones(dibujar([], f).cuadros));
  // las piezas de la cabeza solo mueven manos que se meten en ella
  assert.deepEqual(posiciones(dibujar([], f, { piezas: true }).cuadros), posiciones(dibujar([], f, { piezas: false }).cuadros));
});

test("después de una glosa de la tabla, cada letra sostenida queda igual", () => {
  const f = frase({ tipo: "deletreo", letras: ["D"] }, "OREJAS", { tipo: "deletreo", letras: ["A", "B"] });
  const [con, sin] = [dibujar(ACTIVAS_ORIGINALES, f).cuadros, dibujar([], f).cuadros];
  let sostenidas = 0;
  con.forEach((c, k) => {
    if (!c.segmento.letra || c.segmento.dur < 0.35 || c.en < 0.05) return; // el paso a la letra sí empieza de otra pose
    sostenidas++;
    c.brazos.forEach((b, i) => {
      if (b.mano) b.mano.puntos.forEach((q, j) => assert.ok(norma(restar(q, sin[k].brazos[i].mano.puntos[j])) < 1e-9));
      assert.ok(norma(restar(b.codo, sin[k].brazos[i].codo)) < 0.005); // el codo sigue al del cuadro anterior
    });
  });
  assert.ok(sostenidas > 20);
});

/** El plan con que se corrigió el clip de `glosa` (ventanas y pesos por cuadro). */
const planDe = (glosa, avatar) => avatar.clips.get(glosa).plan;
const enTiempo = (serie, t, fps = DATOS.fps) => {
  const f = Math.min(t * fps, serie.length - 1);
  const i = Math.floor(f);
  return serie[i] + (serie[Math.min(i + 1, serie.length - 1)] - serie[i]) * (f - i);
};
/** Lo dibujado de una glosa con la tabla, solo los cuadros con peso 1 en la fase `k`. */
function conPlan(glosa, k = 0) {
  const { avatar, cuadros } = dibujar(ACTIVAS_ORIGINALES, deClip(glosa));
  const plan = planDe(glosa, avatar);
  return { plan, avatar, cuadros: cuadros.filter((c) => enTiempo(plan.fases[k].pesos, c.t) >= 0.99) };
}
const pielEnCara = (mano) => sobreCabeza(puntoDeContacto(mano, 8)) - radiosDeMuestras(PALMA)[8];

test("OREJAS: la punta del índice queda a ~1 mm de la oreja en los cuadros de contacto, sin hundirse", () => {
  const { cuadros } = conPlan("OREJAS");
  assert.ok(cuadros.length >= 20);
  const radios = radiosDeMuestras(PALMA);
  for (const c of cuadros) {
    const mano = c.brazos[1].mano.puntos;
    const piel = pielEnCara(mano);
    assert.ok(piel > 0.0005 && piel < 0.0016, `piel ${(1000 * piel).toFixed(2)} mm`);
    assert.ok(hundimiento(mano, piezas, radios) < 0.0005);
  }
  // sin la tabla la punta se queda donde la dejan los datos, lejos de la oreja
  const sin = dibujar([], deClip("OREJAS")).cuadros;
  assert.ok(Math.min(...sin.map((c) => norma(restar(c.brazos[1].mano.puntos[8], OREJA)))) > 0.08);
});

test("en cada glosa de la tabla la corrección vale 0 en el primer y el último cuadro del clip", () => {
  // Así las transiciones de la página salen y llegan a los cuadros de los datos. NARIZ toca hasta el
  // último cuadro del clip y YO desde el primero: sus ventanas se acortan para que quepan las rampas.
  const { avatar } = dibujar(ACTIVAS_ORIGINALES, deClip("NARIZ"));
  const n = (g) => DATOS.glosas[g].cuadros.length;
  assert.equal(planDe("NARIZ", avatar).fases[0].ventanaPlan[1], n("NARIZ") - 1);
  assert.equal(planDe("YO", avatar).fases[0].ventanaPlan[0], 0);
  for (const glosa of ["OREJAS", "NARIZ", "YO", "TU", "EL", "ELLA", "NOSOTROS"]) {
    const plan = planDe(glosa, avatar);
    const clip = avatar.clips.get(glosa);
    for (const f of plan.fases) assert.ok(f.pesos[0] === 0 && f.pesos.at(-1) === 0, `${glosa}: pesos ${f.pesos[0]} … ${f.pesos.at(-1)}`);
    for (const i of [0, clip.length - 1]) assert.ok(!clip[i].desplazamientos?.[plan.mano], `${glosa}: la muñeca se mueve en el cuadro ${i}`);
  }
});

test("NARIZ, cuya ventana llega al último cuadro del clip: la punta toca la nariz a ~1 mm", () => {
  const { cuadros } = conPlan("NARIZ");
  assert.ok(cuadros.length >= 20);
  for (const c of cuadros) {
    const piel = pielEnCara(c.brazos[1].mano.puntos);
    assert.ok(piel > 0.0005 && piel < 0.002, `piel ${(1000 * piel).toFixed(2)} mm`);
  }
});

test("TU y EL: el índice apunta al lugar (error en grados) dentro de la ventana", () => {
  for (const [glosa, maximo] of [["TU", 8], ["EL", 12]]) {
    const { plan, cuadros } = conPlan(glosa);
    assert.ok(cuadros.length >= 20, glosa);
    const lugar = puntoDelCuerpo(plan.fases[0].entrada.parte, marcos).punto;
    const errores = cuadros.map((c) => errorDeApuntado(c.brazos[1].mano.puntos, lugar)).sort((a, b) => a - b);
    assert.ok(errores[Math.floor(errores.length / 2)] < 5, `${glosa}: mediana ${errores[Math.floor(errores.length / 2)].toFixed(1)}°`);
    assert.ok(errores.at(-1) < maximo, `${glosa}: máximo ${errores.at(-1).toFixed(1)}°`);
    // sin la tabla, los datos apuntan a otro lado
    const sin = dibujar([], deClip(glosa)).cuadros.filter((c) => cuadros.some((x) => Math.abs(x.t - c.t) < 1e-9));
    assert.ok(Math.min(...sin.map((c) => errorDeApuntado(c.brazos[1].mano.puntos, lugar))) > 30, glosa);
  }
});

test("ELLA: primero señala al lado y luego toca la barbilla, las dos fases con su ventana", () => {
  const { avatar } = dibujar(ACTIVAS_ORIGINALES, deClip("ELLA"));
  const plan = planDe("ELLA", avatar);
  assert.equal(plan.fases.length, 2);
  for (const f of plan.fases) assert.ok(f.ventana && f.pesos.filter((w) => w >= 0.99).length >= 5, `${f.entrada.tipo} sin ventana`);
  const apuntar = conPlan("ELLA", 0).cuadros;
  const lugar = puntoDelCuerpo("tercero_der", marcos).punto;
  const errores = apuntar.map((c) => errorDeApuntado(c.brazos[1].mano.puntos, lugar)).sort((a, b) => a - b);
  assert.ok(errores[Math.floor(errores.length / 2)] < 10, `señalar: mediana ${errores[Math.floor(errores.length / 2)]?.toFixed(1)}°`);
  const tocar = conPlan("ELLA", 1).cuadros;
  assert.ok(tocar.length >= 20);
  for (const c of tocar) {
    const piel = pielEnCara(c.brazos[1].mano.puntos);
    assert.ok(piel > 0.0005 && piel < 0.002, `barbilla: piel ${(1000 * piel).toFixed(2)} mm`);
  }
});

test("NOSOTROS: la punta recorre el pecho con el índice hacia él, y el antebrazo no se estira", () => {
  const { avatar, cuadros } = dibujar(ACTIVAS_ORIGINALES, deClip("NOSOTROS"));
  const plan = planDe("NOSOTROS", avatar);
  const crudo = A.M.prepararClip(DATOS.glosas.NOSOTROS, avatar.esqueleto, avatar.relajada); // sin corregir
  const radio = radiosDeMuestras(PALMA)[8];
  let enVentana = 0;
  const [hacia, pieles] = [[], []];
  for (const c of cuadros) {
    const datos = avatar.poseDeClip(crudo, c.t).cuerpo;
    // el de los datos (antes de N18) o el largo fijo con que se dibuja (desde N18)
    const antebrazo = avatar.esqueleto.largos?.der?.antebrazo ?? distancia(datos[BRAZO_DER.muneca], datos[BRAZO_DER.codo]);
    const dibujado = distancia(c.brazos[1].muneca, c.brazos[1].codo);
    assert.ok(Math.abs(dibujado / antebrazo - 1) < 0.05, `t=${c.t.toFixed(3)}: antebrazo ×${(dibujado / antebrazo).toFixed(2)}`);
    const [a, b] = plan.fases[0].ventana;
    if (c.t * DATOS.fps < a || c.t * DATOS.fps > b) continue;
    enVentana++;
    const mano = c.brazos[1].mano.puntos;
    const piel = S.distanciaATorso(puntoDeContacto(mano, 8), marcos.torso) - radio;
    pieles.push(piel);
    // Al empezar el arco (delante del hombro de la mano) ningún codo deja la muñeca doblada menos de
    // 70° con el índice hacia el pecho: limitarMuneca la gira, los nudillos irían al pecho y la mano se
    // aparta del torso; en este clip la punta se separa hasta ~3.5 cm en un par de cuadros.
    assert.ok(piel > -0.001 && piel < 0.04, `t=${c.t.toFixed(3)}: piel ${(1000 * piel).toFixed(2)} mm`);
    hacia.push(punto(S.direccionDelIndice(mano), marcos.torso.z)); // < 0: hacia el pecho (los datos apuntan al frente: +1)
  }
  assert.ok(enVentana >= 20);
  pieles.sort((x, y) => x - y);
  assert.ok(pieles[Math.floor(pieles.length / 2)] < 0.003, `piel ${(1000 * pieles[Math.floor(pieles.length / 2)]).toFixed(1)} mm (mediana)`);
  hacia.sort((x, y) => x - y);
  // (al empezar el arco limitarMuneca lo gira hacia el frente: ver arriba)
  assert.ok(hacia[Math.floor(hacia.length / 2)] < -0.2, `el índice no va hacia el pecho: ${hacia.map((v) => v.toFixed(2))}`);
});

test("TU con el índice doblado toma la forma de índice (letra D)", () => {
  const { avatar } = dibujar(ACTIVAS_ORIGINALES, deClip("TU"));
  const enMedio = avatar.clips.get("TU")[12].manos[1];
  const mano = anatomizar(enMedio, { derecha: true, palma: PALMA }).puntos;
  assert.ok(S.estiramientoDelIndice(mano, PALMA) > 0.97);
});

test("con la mano izquierda (seña reflejada), la forma de índice dobla los dedos hacia la palma", () => {
  const datos = { ...DATOS, glosas: { TU: reflejarGlosa(DATOS.glosas.TU) } };
  const { avatar } = dibujar(ACTIVAS_ORIGINALES, deClip("TU"), {}, { datos });
  assert.equal(planDe("TU", avatar).lado, "izq");
  const izquierda = avatar.clips.get("TU")[12].manos[0];
  assert.ok(S.estiramientoDelIndice(anatomizar(izquierda, { derecha: false, palma: PALMA }).puntos, PALMA) > 0.97);
  // reflejada, la izquierda es una derecha: medio, anular y meñique hacia la palma (z > 0), como en la D
  const [d, corregida] = [enSuMarco(UNO), enSuMarco(izquierda.map(espejo))];
  for (const punta of [12, 16, 20]) {
    assert.ok(Math.sign(corregida[punta][2]) === Math.sign(d[punta][2]), `punta ${punta}: z ${corregida[punta][2].toFixed(3)} (en la D ${d[punta][2].toFixed(3)})`);
  }
});

test("un clip de un origen que no se probó no se corrige", () => {
  const datos = { ...DATOS, glosas: { OREJAS: { ...DATOS.glosas.OREJAS, origen: "uaemex-10/10140" } } };
  const [con, sin] = [dibujar(ACTIVAS_ORIGINALES, deClip("OREJAS"), {}, { datos }), dibujar([], deClip("OREJAS"), {}, { datos })];
  assert.deepEqual(posiciones(con.cuadros), posiciones(sin.cuadros));
});

/** Velocidades (m/s) de codo y muñeca, antebrazo dibujado ÷ el de los datos y hundimiento en el torso del brazo derecho, por segmento. */
// `largo`: el largo fijo del antebrazo derecho (N18); sin él, el de los datos de cada pose.
function porSegmento(cuadros, largo = null) {
  const r = {};
  const radios = radiosDeMuestras(PALMA);
  cuadros.forEach((c, k) => {
    const x = (r[c.indice] ??= { codo: 0, muneca: 0, antebrazo: 0, torso: 0, giro: 0 });
    const b = c.brazos[1];
    x.antebrazo = Math.max(x.antebrazo, distancia(b.codo, b.muneca) / (largo ?? distancia(c.pose.cuerpo[BRAZO_DER.codo], c.pose.cuerpo[BRAZO_DER.muneca])));
    if (b.mano) x.torso = Math.max(x.torso, S.hundimientoEnTorso(b.mano.puntos, marcos.torso, radios));
    if (!k) return;
    const a = cuadros[k - 1].brazos[1];
    x.codo = Math.max(x.codo, distancia(b.codo, a.codo) / DT);
    x.muneca = Math.max(x.muneca, distancia(b.muneca, a.muneca) / DT);
  });
  return r;
}

test("las transiciones (del reposo a la glosa y de vuelta) no brincan ni estiran el antebrazo", () => {
  // La corrección ya va en las poses del clip: la transición mezcla lo que se ve. Antes las transiciones
  // mezclaban el peso del contacto con poses sin corregir: al volver al reposo tras NARIZ el codo iba a 8 m/s.
  for (const glosa of ["OREJAS", "NARIZ", "YO", "TU", "EL", "ELLA", "NOSOTROS"]) {
    // (N18: el antebrazo dibujado mide siempre su largo fijo; las poses mezcladas de los datos lo encogían)
    const dibujo = dibujar(ACTIVAS_ORIGINALES, frase(glosa));
    const segmentos = porSegmento(dibujo.cuadros, dibujo.avatar.esqueleto.largos?.der?.antebrazo ?? null);
    const sinTabla = porSegmento(dibujar([], frase(glosa)).cuadros); // la mano en reposo ya roza la cadera
    for (const k of [0, 2]) { // del reposo al clip y del clip al reposo
      const x = segmentos[k];
      const donde = `${glosa}, ${k ? "al reposo" : "del reposo"}`;
      assert.ok(x.codo < 3 && x.muneca < 3, `${donde}: codo ${x.codo.toFixed(2)} m/s, muñeca ${x.muneca.toFixed(2)} m/s`);
      assert.ok(x.antebrazo < 1.02, `${donde}: antebrazo ×${x.antebrazo.toFixed(3)}`);
      assert.ok(x.torso < sinTabla[k].torso + 0.003, `${donde}: la mano entra ${(1000 * x.torso).toFixed(1)} mm en el torso (sin la tabla ${(1000 * sinTabla[k].torso).toFixed(1)})`);
    }
    // en el clip, camino al pecho (YO, NOSOTROS) la punta no se mete en él (entre dos cuadros del clip corta la curva unos mm)
    assert.ok(segmentos[1].torso < sinTabla[1].torso + 0.007, `${glosa}, en el clip: la mano entra ${(1000 * segmentos[1].torso).toFixed(1)} mm en el torso`);
  }
});

test("de NARIZ a YO (las dos tocando en el borde del clip) la mano no se teletransporta", () => {
  // mezclarPoses elegía la entrada de la tabla por el peso de los extremos: al llegar a YO la meta
  // seguía siendo la nariz y en el primer cuadro de YO la muñeca brincaba ~29 cm en 1/60 s.
  // Como las dos glosas salen y llegan a sus cuadros de los datos, el paso de una a otra es el de sin
  // tabla. Se mide la transición (segmento 2) y los primeros 0.1 s del clip B, donde estaba el brinco.
  const borde = (cuadros) => porSegmento(cuadros.filter((c) => c.indice === 2 || (c.indice === 3 && c.en <= 0.1)).map((c) => ({ ...c, indice: 0 })))[0];
  for (const tokens of [["NARIZ", "YO"], ["YO", "NARIZ"], ["ELLA", "YO"], ["NARIZ", "NOSOTROS"]]) {
    const [con, sin] = [ACTIVAS_ORIGINALES, []].map((activas) => borde(dibujar(activas, frase(...tokens)).cuadros));
    for (const parte of ["codo", "muneca"]) {
      assert.ok(con[parte] < Math.max(3, 1.1 * sin[parte]), `${tokens.join(">")}: ${parte} a ${con[parte].toFixed(2)} m/s (sin la tabla ${sin[parte].toFixed(2)})`);
    }
  }
});

test("a 30, 60 y 120 cuadros/s la muñeca dibujada es la misma en los mismos instantes", () => {
  // Antes el contacto se resolvía al dibujar, con el codo del cuadro dibujado anterior: la muñeca de NARIZ cambiaba 14 cm entre 60 y 120.
  for (const glosa of ["OREJAS", "NARIZ", "ELLA", "NOSOTROS", "TU"]) {
    const munecas = [30, 60, 120].map((fps) => {
      const mapa = new Map();
      for (const c of dibujar(ACTIVAS_ORIGINALES, frase(glosa), {}, { fps }).cuadros) mapa.set(Math.round(c.t * 120), c.brazos[1].muneca);
      return mapa;
    });
    let peor = 0;
    for (const [k, w] of munecas[0]) for (const otra of munecas.slice(1)) if (otra.has(k)) peor = Math.max(peor, distancia(w, otra.get(k)));
    assert.ok(peor < 0.002, `${glosa}: la muñeca cambia ${(1000 * peor).toFixed(1)} mm con los fps`);
  }
});

test("las rampas duran lo que pide el giro: la mano no gira mucho más rápido que el tope por segundo", () => {
  // TU con el índice hacia atrás: hay que girar la mano ~180°. Sin alargar la rampa a lo que pide
  // VELOCIDAD_MAXIMA_GIRO, el giro se hacía en los 4 cuadros de la rampa mínima.
  const atras = ejes([0.2, 0, -1], [0, -1, 0]);
  const datos = { ...DATOS, glosas: { TU: clipQueSostiene([-0.2, -0.08, 0.3], UNO, atras, { subir: 14, quieto: 16, origen: "canal-B/prueba/tu" }) } };
  const { avatar, cuadros } = dibujar(ACTIVAS_ORIGINALES, deClip("TU"), {}, { datos });
  const plan = planDe("TU", avatar);
  assert.ok(plan.fases[0].ventana[0] >= 10, `ventana ${plan.fases[0].ventana}`); // la rampa cabe en el clip
  const limite = (1.5 * 360 + 60) * DT; // la rampa suave llega a 1.5 veces el promedio en su punto más empinado
  for (let k = 1; k < cuadros.length; k++) {
    const [a, b] = [cuadros[k - 1], cuadros[k]].map((c) => marcoMano(c.brazos[1].mano.puntos));
    const giro = Math.acos(Math.min(1, Math.max(-1, (punto(a[0], b[0]) + punto(a[1], b[1]) + punto(a[2], b[2]) - 1) / 2)));
    assert.ok(giro < (limite * Math.PI) / 180, `t=${cuadros[k].t.toFixed(3)}: ${((giro * 180) / Math.PI / DT).toFixed(0)} °/s`);
  }
});

test("dentro de la ventana la palma mira siempre igual aunque MediaPipe la voltee", () => {
  // Cada dos cuadros los datos voltean la palma (giro de 180° alrededor del índice): la tabla toma la palma promedio.
  const derecho = ejes([0, 1, 0], [0, 0, 1]);
  const volteado = ejes([0, 1, 0], [0, 0, -1]);
  const datos = { ...DATOS, glosas: { EL: clipQueSostiene([-0.23, 0.11, 0.23], UNO, (i) => (i > 6 && i % 2 ? volteado : derecho), { origen: "canal-B/prueba/el" }) } };
  const { avatar, cuadros } = dibujar(ACTIVAS_ORIGINALES, deClip("EL"), {}, { datos });
  const plan = planDe("EL", avatar);
  const palmas = cuadros.filter((c) => enTiempo(plan.fases[0].pesos, c.t) >= 0.99).map((c) => marcoMano(c.brazos[1].mano.puntos)[2]);
  assert.ok(palmas.length >= 20);
  const media = unitario(palmas.reduce(sumar, [0, 0, 0]));
  for (const p of palmas) assert.ok(punto(p, media) > Math.cos((20 * Math.PI) / 180), `palma a ${((Math.acos(punto(p, media)) * 180) / Math.PI).toFixed(0)}° de la media`);
});

test("si al separar las manos una entra en la cabeza, la revisión del final la saca", () => {
  // Las dos manos frente a la nariz, una delante de la otra: separarlas empuja la de atrás hacia la cara.
  const nariz = puntoDelCuerpo("nariz", marcos).punto;
  const [wd, wi] = [sumar(nariz, [0, -0.15, 0.04]), sumar(nariz, [0, -0.15, 0.05])];
  const arriba = ejes([0, 1, 0], [0, 0, 1]);
  const cuadros = Array.from({ length: 12 }, () => cuadro(wd, colocar(UNO, arriba, wd), colocar(UNO, arriba, wi).map(espejo).map((q, j, m) => (j ? sumar(wi, restar(q, m[0])) : wi))));
  const datos = { ...DATOS, glosas: { JUNTAS: { cuadros, origen: "canal-B/prueba/juntas" } } };
  const radios = radiosDeMuestras(PALMA);
  // Sin los límites de la mano de N18: con ellos las manos (palma al frente, más allá del tope de
  // pronación) se giran y ya no se meten en la cabeza al separarlas, y aquí se prueba la revisión final.
  // Y sin la parte de cruces de N18 (colision.js), que separa las manos antes de dibujar y sin estos empujes.
  const peor = (opciones) => {
    const [activo, cruces] = [A.L.OPCIONES_MANO.activo, A.X.OPCIONES_CRUCES?.activo];
    A.L.OPCIONES_MANO.activo = false;
    if (A.X.OPCIONES_CRUCES) A.X.OPCIONES_CRUCES.activo = false;
    try {
      return Math.max(...dibujar([], deClip("JUNTAS"), opciones, { datos }).cuadros.flatMap((c) => c.brazos.map((b) => hundimiento(b.mano.puntos, piezas, radios))));
    } finally {
      A.L.OPCIONES_MANO.activo = activo;
      if (A.X.OPCIONES_CRUCES) A.X.OPCIONES_CRUCES.activo = cruces;
    }
  };
  assert.ok(peor({ cabezaAlFinal: false }) > 0.001, "la prueba no mete ninguna mano en la cabeza");
  assert.ok(peor({ cabezaAlFinal: true }) < 0.0005);
});

test("las piezas de la cabeza que se dibujan son las mismas con que la tabla mide la piel", () => {
  // crearCabeza (avatar.js) con three.js de mentira: cada pieza de cuerpo.js aparece dibujada igual.
  const fuente = A.fuente;
  const i = fuente.indexOf("\nfunction crearCabeza(");
  let prof = 0;
  let j = fuente.indexOf("{", fuente.indexOf(")", i));
  for (; j < fuente.length; j++) if (fuente[j] === "{") prof++; else if (fuente[j] === "}" && --prof === 0) break;
  const mallas = [];
  const vector = () => { const v = { set: (...x) => { v.v = x; }, setScalar: (s) => { v.v = [s, s, s]; } }; return v; };
  const malla = (padre, geometria) => { const m = { geometria, position: vector(), scale: vector(), rotation: { x: 0, z: 0 } }; mallas.push(m); return m; };
  const THREE = { Group: class { add() {} } };
  new Function("THREE", "malla", "GEOMETRIA", "PIEZAS_CABEZA", `${fuente.slice(i, j + 1)}; return crearCabeza;`)(
    THREE, malla, { esfera: "esfera", cabello: "cabello", capsula: "capsula" }, A.K.PIEZAS_CABEZA,
  )({ add() {} }, new Proxy({}, { get: () => ({}) }));
  for (const [nombre, pz] of Object.entries(A.K.PIEZAS_CABEZA)) {
    const dibujada = mallas.find((m) => JSON.stringify(m.position.v ?? [0, 0, 0]) === JSON.stringify(pz.centro) && JSON.stringify(m.scale.v) === JSON.stringify(pz.radios));
    assert.ok(dibujada, `${nombre} no se dibuja con las medidas de cuerpo.js`);
    assert.equal(dibujada.rotation.x, pz.giroX ?? 0, nombre);
  }
  // el grosor de la punta del índice y el perfil del torso de la tabla son los que se dibujan
  assert.equal(radiosDeMuestras(1)[8], A.K.RADIO_DEDO[1][0] * A.K.FINO ** 3);
  for (const [r, y] of A.K.PERFIL_TORSO.filter(([r, y]) => r > 0 && y <= 0.035)) {
    const enPerfil = sumar(marcos.torso.centro, [0, y * marcos.torso.k, r * A.K.APLANADO_TORSO * marcos.torso.k]);
    assert.ok(Math.abs(S.distanciaATorso(enPerfil, marcos.torso)) < 1e-6, `torso a la altura ${y}`);
  }
});

// Con los datos de verdad: LSM_ANIMACIONES=<animaciones.json con los clips del canal> node --test …
const RUTA_REAL = process.env.LSM_ANIMACIONES ?? null;
test("con los datos de verdad: tocar a ~1 mm, apuntar con poco error y transiciones sin brincos", { skip: !(RUTA_REAL && existsSync(RUTA_REAL)) && "sin LSM_ANIMACIONES" }, () => {
  const datos = JSON.parse(readFileSync(RUTA_REAL, "utf8"));
  const avatar = A.M.crear(datos);
  const radios = radiosDeMuestras(PALMA);
  const brazos = avatar.esqueleto.brazos;
  let corregidas = 0;
  for (const glosa of ACTIVAS_ORIGINALES) {
    const g = datos.glosas[glosa];
    if (!g || !S.entradaDeTabla(glosa, g.origen)) continue;
    corregidas++;
    const plan = planDe(glosa, avatar);
    const clip = avatar.clips.get(glosa);
    const br = brazos[plan.lado];
    plan.fases.forEach((f) => {
      const donde = `${glosa}, ${f.entrada.tipo} ${f.entrada.parte ?? f.entrada.trazo.join(">")}`;
      assert.ok(f.ventana && f.pesos.some((w) => w >= 0.99), `${donde}: sin ventana`);
      const medidas = [];
      dibujarLinea(A.M, avatar.esqueleto, [{ dur: (clip.length - 1) / datos.fps, pose: (t) => avatar.poseDeClip(clip, t) }], (c) => {
        const i = c.t * datos.fps;
        if (f.pesos[Math.floor(i)] < 0.99 || f.pesos[Math.min(Math.ceil(i), f.pesos.length - 1)] < 0.99) return;
        const mano = c.brazos[plan.mano].mano.puntos;
        const pp = (mp) => avatar.esqueleto.p(c.pose, mp);
        const m = { cabeza: S.marcoCabeza(pp), torso: S.marcoTorso(pp) };
        const u = f.avance[Math.round(i)];
        if (f.entrada.tipo === "barrido" || (f.entrada.tipo === "señalar" && S.esEspacio(f.entrada.parte))) {
          medidas.push(errorDeApuntado(mano, f.entrada.trazo ? S.puntoDeTrazo(f.entrada.trazo, u, m).punto : puntoDelCuerpo(f.entrada.parte, m).punto));
        } else {
          const enCara = (f.entrada.trazo ?? [f.entrada.parte]).every((n) => PUNTOS_CUERPO[n].rayo);
          const q = puntoDeContacto(mano, f.entrada.con);
          const piel = enCara ? Math.min(...Object.values(piezasEnMundo(m.cabeza)).map((pz) => distanciaAPieza(q, pz))) : S.distanciaATorso(q, m.torso);
          medidas.push(1000 * (piel - radios[8]) - 1000 * (f.entrada.separacion ?? 0));
        }
      });
      assert.ok(medidas.length >= 5, `${donde}: solo ${medidas.length} cuadros dibujados con peso 1`);
      medidas.sort((a, b) => a - b);
      const mediana = medidas[Math.floor(medidas.length / 2)];
      if (f.entrada.tipo === "barrido" || (f.entrada.tipo === "señalar" && S.esEspacio(f.entrada.parte))) {
        assert.ok(mediana < 10, `${donde}: el índice se desvía ${mediana.toFixed(1)}° (mediana)`);
      } else {
        // (en el arco de NOSOTROS, entre dos cuadros del clip, la punta corta la curva del pecho: mediana ~0.4 mm)
        assert.ok(mediana > 0.2 && mediana < 2, `${donde}: la piel queda a ${mediana.toFixed(1)} mm (mediana)`);
      }
    });
    // reposo → glosa → reposo con la línea de la página: sin brincos ni antebrazo estirado
    avatar.fijarVisible(avatar.reposo.pose);
    let previo = null;
    dibujarLinea(A.M, avatar.esqueleto, avatar.construirLinea([{ tipo: "glosa", glosa }]), (c) => {
      const b = c.brazos[plan.mano];
      // el largo fijo del antebrazo (N18) o, en una versión anterior, el de los datos de la pose
      const antebrazo = avatar.esqueleto.largos?.[plan.lado]?.antebrazo ?? distancia(c.pose.cuerpo[br.codo], c.pose.cuerpo[br.muneca]);
      assert.ok(distancia(b.codo, b.muneca) / antebrazo < 1.02, `${glosa}, segmento ${c.indice}: antebrazo ×${(distancia(b.codo, b.muneca) / antebrazo).toFixed(2)}`);
      if (previo) {
        const a = previo.brazos[plan.mano];
        assert.ok(distancia(b.codo, a.codo) / DT < 3, `${glosa}, segmento ${c.indice}: codo a ${(distancia(b.codo, a.codo) / DT).toFixed(2)} m/s`);
      }
      previo = c;
    });
  }
  assert.ok(corregidas > 0, "ninguna glosa de la tabla se corrige con estos datos");
});
