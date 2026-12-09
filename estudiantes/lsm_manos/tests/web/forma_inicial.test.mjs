// N18, ronda 5 · Lo que la integrante pidió en la revisión de la ronda 4, con clips sintéticos (tests/web/clips_ronda5.mjs) y el avatar
// real (avatar.js sin navegador):
//   - la forma de los dedos se queda como empieza: un intento (abre, cierra, vuelve a abrir, como el índice de TÍA) y un cambio a
//     media seña que no se queda (FEO) se quitan, aunque todos sus cuadros salgan bien vistos (la forma estable de la ronda 4 no los
//     tocaba); un cambio que se queda hasta el final (algo femenino), una forma que dura claramente, la mano que todavía se forma y
//     un clip que empieza con la mano relajada quedan como en la ronda 4;
//   - la mano no se voltea por una racha de lecturas malas de la palma (METRO), y sus vecinas no se contaminan al suavizar;
//   - con lo nuevo apagado, el avatar dibuja exactamente como el de la ronda 4 (su huella guardada); las letras y la tabla para
//     señalar no cambian.
// Las de lo nuevo revisan también que con lo de la ronda 4 (la opción apagada) fallan: así se ve que prueban lo nuevo.
// Con LSM_ANIMACIONES=<animaciones.json> corren también las de datos de verdad.
import { test } from "node:test";
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { existsSync, readFileSync } from "node:fs";

import { angulosDeMano, marcoMano, norma, restar } from "../../web/cinematica.js";
import { cargarAvatar, dibujarLinea } from "../../herramientas/avatar_sin_navegador.mjs";
import { huellaRonda4, NUEVO_RONDA5 } from "../../herramientas/huella_ronda4.mjs";
import { cambioSostenido, dobladoDeDedos, idaYVuelta, vaYRegresa } from "../../herramientas/medir_forma.mjs";
import { anguloEntreMarcos } from "../../herramientas/mano_medidas.mjs";
import { L_FORMA, PUNO, W_METRO, ayudar, clipDeFormas, cuadro, datosCon, doblada, medio3, medioDe, metro } from "./clips_ronda4.mjs";
import { RELAJADA, colocar } from "./sinteticos.mjs";
import { piezaDeMano, profundidadPiezas } from "../../web/colision.js";
import {
  CLIPS_HUELLA_R5, INDICE, INDICE_A_MEDIAS, cambioQueNoSeQueda, cercaDeRelajada, cambioQueSeQueda, empiezaRelajada, formaClara, formandose, garraPunoGarra,
  intento, metroCorta, metroRacha,
} from "./clips_ronda5.mjs";

const RAIZ = process.env.AVATAR_RAIZ ?? new URL("../..", import.meta.url).pathname;
const RUTA_REAL = process.env.LSM_ANIMACIONES;
const A = await cargarAvatar(RAIZ);
const G = 180 / Math.PI;

/** Corre `f` con OPCIONES_MANO cambiadas (y las deja como estaban). */
function conOpciones(cambios, f) {
  const guardado = { ...A.L.OPCIONES_MANO };
  Object.assign(A.L.OPCIONES_MANO, cambios);
  try { return f(); } finally { Object.assign(A.L.OPCIONES_MANO, guardado); }
}
const RONDA4 = Object.fromEntries(NUEVO_RONDA5.mano.map((k) => [k, false]));
const enRonda4 = (f) => conOpciones(RONDA4, f);

// ---------- La forma que se queda como empieza ----------

const planear = (formas, opciones = {}) => { const clip = clipDeFormas(formas); A.L.planearDedos(clip, { fps: 15, ...opciones }); return clip; };
/** Lo doblado del índice (nudillo + medio + punta, grados) planeado en cada cuadro de la mano derecha. */
const indice3 = (clip, campo = "dedos") => clip.map((c) => G * (c[campo][1].angulos[5][0] + c[campo][1].angulos[5][2] + c[campo][1].angulos[5][3]));
const indiceDe = (mano) => { const a = angulosDeMano(mano, true).angulos[5]; return G * (a[0] + a[2] + a[3]); };
/** Los dedos planeados (índice y medio) ahora y en la ronda 4. */
const dosVersiones = (formas) => {
  const [ahora, antes] = [planear(formas), enRonda4(() => planear(formas))];
  return { ahora: { indice: indice3(ahora), medio: medio3(ahora) }, antes: { indice: indice3(antes), medio: medio3(antes) } };
};

test("forma que se queda: un intento que abre, cierra y vuelve a abrir el índice (TÍA, bien visto) se quita", () => {
  const { ahora, antes } = dosVersiones(intento());
  const puno = indiceDe(PUNO);
  // (los cuadros del índice a medias: 7–9 y 18–20)
  const abiertos = [7, 8, 9, 18, 19, 20];
  const peor = Math.min(...abiertos.map((f) => ahora.indice[f]));
  assert.ok(peor >= puno - 30, `el índice se estira hasta ${peor.toFixed(0)}° (en el puño: ${puno.toFixed(0)}°)`);
  // (la ronda 4 lo dejaba: no hay cuadros poco confiables y la forma se repite, «es de la seña»)
  const antesPeor = Math.min(...abiertos.map((f) => antes.indice[f]));
  assert.ok(antesPeor < puno - 100, `con la ronda 4 el índice llega a ${antesPeor.toFixed(0)}°`);
  // (fuera de los dos intentos, lo de la ronda 4 tal cual)
  for (const f of [0, 1, 2, 3, 4, 13, 14, 24, 25, 26, 27]) assert.equal(ahora.indice[f], antes.indice[f], `cuadro ${f}`);
});

test("forma que se queda: un cambio a media seña que no se queda (FEO: 0.6 s abierta, bien vista, entre dos tramos de L) se quita", () => {
  const { ahora, antes } = dosVersiones(cambioQueNoSeQueda());
  const enL = medioDe(L_FORMA);
  const abiertos = Array.from({ length: 9 }, (_, k) => 7 + k);
  const peor = Math.min(...abiertos.map((f) => ahora.medio[f]));
  assert.ok(peor >= enL - 30, `el medio se estira hasta ${peor.toFixed(0)}° (en la L: ${enL.toFixed(0)}°)`);
  const antesPeor = Math.min(...abiertos.map((f) => antes.medio[f]));
  assert.ok(antesPeor < enL - 150, `con la ronda 4 el medio llega a ${antesPeor.toFixed(0)}°`);
});

test("forma que se queda: un cambio real que se queda hasta el final (algo femenino) se respeta, idéntico a la ronda 4", () => {
  const { ahora, antes } = dosVersiones(cambioQueSeQueda());
  assert.deepEqual(ahora, antes);
  const estirado = indiceDe(INDICE);
  for (let f = 20; f < 31; f++) assert.ok(Math.abs(ahora.indice[f] - estirado) <= 10, `cuadro ${f}: el índice en ${ahora.indice[f].toFixed(0)}° (estirado: ${estirado.toFixed(0)}°)`);
});

test("forma que se queda: una forma que dura claramente, la mano que todavía se forma y un clip que empieza relajado quedan como en la ronda 4", () => {
  // (0.8 s abierta entre dos tramos de L: FORMA_INICIAL.claro es 0.7 s)
  const clara = dosVersiones(formaClara());
  assert.deepEqual(clara.ahora, clara.antes, "la forma clara");
  // (casi relajada al empezar y el puño 0.4 s: la del inicio todavía se estaba formando, como en MECANICO)
  const forma = dosVersiones(formandose());
  assert.deepEqual(forma.ahora, forma.antes, "la mano que se forma");
  // (empieza con la mano relajada: no hay forma del inicio que se lea bien)
  const relajada = dosVersiones(empiezaRelajada());
  assert.deepEqual(relajada.ahora, relajada.antes, "empieza relajada");
});

test("forma que se queda: la mano que termina de formarse (garra → puño → garra, como MECANICO) y una mano que no se ve al empezar quedan como en la ronda 4", () => {
  // (la garra está lejos de la mano relajada y el puño más: el puño es la mano que termina de formarse, no un intento)
  const garra = dosVersiones(garraPunoGarra());
  assert.deepEqual(garra.ahora, garra.antes, "garra → puño → garra");
  const puno = medioDe(PUNO);
  for (const f of [8, 9, 10, 11]) assert.ok(Math.abs(garra.ahora.medio[f] - puno) <= 15, `cuadro ${f}: el medio en ${garra.ahora.medio[f].toFixed(0)}° (puño: ${puno.toFixed(0)}°)`);
  // (la mano no se ve los primeros 0.33 s: la forma del inicio no se leyó al empezar, FORMA_INICIAL.arranque)
  const formas = [...Array(5).fill(PUNO), ...intento()];
  const vistos = [formas.map(() => true), formas.map((_, f) => f >= 5)];
  const [ahora, antes] = [indice3(planear(formas, { vistos })), indice3(enRonda4(() => planear(formas, { vistos })))];
  assert.deepEqual(ahora, antes, "sin verse al empezar");
  // (la forma del inicio cerca de la mano relajada, a menos de FORMA_INICIAL.margen: puede ser la mano todavía formándose; la mano
  // relajada a media seña se queda, como en la ronda 4)
  const cerca = dosVersiones(cercaDeRelajada());
  assert.deepEqual(cerca.ahora, cerca.antes, "cerca de la relajada");
  assert.ok(Math.min(...ahora.slice(12, 15)) <= indiceDe(INDICE_A_MEDIAS) + 20, "el intento se queda, como en la ronda 4");
});

test("forma que se queda: con FORMA_INICIAL.claro menor que el cambio, el cambio se queda (el umbral decide)", () => {
  const guardado = A.L.FORMA_INICIAL.claro;
  A.L.FORMA_INICIAL.claro = 0.5;
  try {
    const { ahora, antes } = dosVersiones(cambioQueNoSeQueda());
    assert.deepEqual(ahora, antes);
  } finally { A.L.FORMA_INICIAL.claro = guardado; }
});

test("forma que se queda: la regla del cuerpo resuelve con los dedos de la ronda 3, y la tabla para señalar no se toca", () => {
  const formas = cambioQueNoSeQueda();
  const clip = planear(formas, { regla: true });
  const sinForma = conOpciones({ formaEstable: false, formaInicial: false }, () => planear(formas));
  assert.deepEqual(medio3(clip, "dedosRegla"), medio3(sinForma));
  assert.equal(clip[0].dedosRegla[0], null, "la mano izquierda no cambió: su dedosRegla es null");
  // (en la mano que corrige la tabla no se usa: ahí la forma la deja la tabla)
  const fijos = [[], formas.map((_, f) => f === 2)];
  assert.deepEqual(medio3(planear(formas, { fijos })), medio3(enRonda4(() => planear(formas, { fijos }))));
});

// ---------- El avatar entero ----------

/** Lo dibujado a 60 cuadros/s en los cuadros del clip: el marco de cada mano y lo doblado de sus dedos. */
function dibujar(datos, tokens) {
  const avatar = A.M.crear(datos);
  avatar.fijarVisible(avatar.reposo.pose);
  const salida = [];
  dibujarLinea(A.M, avatar.esqueleto, avatar.construirLinea(tokens), ({ indice, en, brazos }) => {
    salida.push({ indice, en, marcos: brazos.map((b) => (b.mano ? marcoMano(b.mano.puntos) : null)), dedos: brazos.map((b) => (b.mano ? dobladoDeDedos(b.mano.puntos) : null)), brazos });
  }, { fps: 60 });
  return salida;
}
const delClip = (cs) => cs.filter((c) => c.indice === 1);

test("en el avatar: la mano dibujada de TÍA ya no estira el índice a media seña", () => {
  const datos = datosCon({ INTENTO: CLIPS_HUELLA_R5().INTENTO });
  const indices = (cs) => delClip(cs).map((c) => c.dedos[1][1]);
  const ahora = indices(dibujar(datos, [{ tipo: "glosa", glosa: "INTENTO" }]));
  const antes = indices(enRonda4(() => dibujar(datos, [{ tipo: "glosa", glosa: "INTENTO" }])));
  const rango = (xs) => Math.max(...xs) - Math.min(...xs);
  assert.ok(rango(ahora) <= 40, `el índice dibujado va y viene ${rango(ahora).toFixed(0)}°`);
  assert.ok(rango(antes) > 120, `con la ronda 4: ${rango(antes).toFixed(0)}°`);
});

test("sin voltear la mano: una racha de lecturas malas de la palma (METRO) no voltea la dibujada; tampoco la que va y regresa", () => {
  const volteo = (clip) => idaYVuelta(delClip(dibujar(datosCon({ METRO: clip }), [{ tipo: "glosa", glosa: "METRO" }])).map((c) => c.marcos[1]), 24).max;
  const ahora = volteo(metroRacha());
  assert.ok(ahora <= 30, `la mano gira ${ahora}° de ida y vuelta en 0.4 s`);
  // (la ronda 4, con la opción apagada, la seguía; y con la opción prendida de la ronda 4 la racha no se veía: solo «va y regresa»)
  const antes = enRonda4(() => volteo(metroRacha()));
  assert.ok(antes > ahora + 60, `con la ronda 4: ${antes}° (ahora ${ahora}°)`);
  assert.ok(volteo(metro()) <= 10, "la que va y regresa");
});

test("sin voltear la mano: con una racha solo gira la mano (el brazo queda idéntico a la ronda 4), y una racha corta no se toca", () => {
  // (la regla del cuerpo resuelve con la mano de la ronda 4; la mano se orienta otra vez al final, solo junto a la racha)
  const datos = datosCon({ METRO: metroRacha() });
  const tokens = [{ tipo: "glosa", glosa: "METRO" }];
  const [ahora, antes] = [dibujar(datos, tokens), enRonda4(() => dibujar(datos, tokens))];
  let [brazo, giro, lejos] = [0, 0, 0];
  const k = Math.max(1, Math.round(A.L.COHERENCIA.rampa * 15));
  ahora.forEach((c, j) => c.brazos.forEach((b, i) => {
    const o = antes[j].brazos[i];
    brazo = Math.max(brazo, norma(restar(b.muneca, o.muneca)), norma(restar(b.codo, o.codo)));
    if (!c.marcos[i] || !antes[j].marcos[i]) return;
    const d = anguloEntreMarcos(c.marcos[i], antes[j].marcos[i]);
    giro = Math.max(giro, d);
    // (la racha va del cuadro 11 al 16: lejos de ella, en el clip, la mano es la de la ronda 4)
    if (c.indice === 1 && (c.en * 15 < 11 - k - 1 || c.en * 15 > 16 + k + 1)) lejos = Math.max(lejos, d);
  }));
  assert.equal(brazo, 0, `la muñeca o el codo cambian ${(1000 * brazo).toFixed(2)} mm`);
  assert.ok(giro > 10, `la mano casi no cambia (${giro.toFixed(0)}°): no se arregló la racha`);
  assert.ok(lejos < 0.01, `lejos de la racha la mano cambia ${lejos.toFixed(3)}°`);
  // (dos cuadros de saltos: puede ser un giro rápido de la seña, como AYUDAR al subir el puño; queda como en la ronda 4)
  const corta = datosCon({ METRO: metroCorta() });
  const huella = (cs) => JSON.stringify(cs.map((c) => c.brazos.map((b) => [b.muneca, b.codo, b.mano?.puntos ?? null])));
  assert.equal(huella(dibujar(corta, tokens)), huella(enRonda4(() => dibujar(corta, tokens))));
  assert.deepEqual(A.L.rachasDeSaltos(metroCorta().map((c) => c.manos[1]), 15), []);
  assert.deepEqual(A.L.rachasDeSaltos(metroRacha().map((c) => c.manos[1]), 15), [{ desde: 11, hasta: 16 }]);
});

test("sin voltear la mano: un giro rápido de la seña (un salto y sigue) no se toca", () => {
  // (la mano gira 75° en un cuadro y se queda así: más de COHERENCIA.salto, pero sin racha; en metroRacha el cuadro 11 es el primero
  // de la racha)
  const racha = metroRacha();
  const clip = racha.map((_, f) => (f < 11 ? racha[0] : racha[11]));
  const confianza = A.L.coherenciaDeOrientacion(clip.map((c) => c.manos[1]), 15);
  assert.ok(Math.min(...confianza) > 0.99, `la confianza baja a ${Math.min(...confianza).toFixed(2)}`);
});

test("las letras del deletreo se dibujan igual", () => {
  const datos = datosCon({ METRO: metroRacha() });
  const tokens = [{ tipo: "deletreo", letras: ["A", "B", "D"] }];
  const r = (v) => v.map((x) => Math.round(x * 1e6));
  const huella = (cs) => createHash("sha256").update(JSON.stringify(cs.map((c) => c.brazos.map((b) => [r(b.codo), r(b.muneca), b.mano ? b.mano.puntos.map(r) : null])))).digest("hex");
  assert.equal(huella(dibujar(datos, tokens)), huella(enRonda4(() => dibujar(datos, tokens))));
});

test("con lo nuevo de la ronda 5 apagado, el avatar dibuja exactamente como el de la ronda 4 (su huella guardada); con lo nuevo, no", async () => {
  // (tests/web/fixtures/huella_ronda4.json: herramientas/huella_ronda4.mjs con una copia de web/ de 36131f5)
  const guardada = JSON.parse(readFileSync(new URL("./fixtures/huella_ronda4.json", import.meta.url), "utf8"));
  assert.deepEqual(await huellaRonda4(RAIZ), guardada);
  // (y lo nuevo sí cambia el intento, el cambio que no se queda y la racha; lo femenino queda igual)
  const clips = CLIPS_HUELLA_R5();
  for (const [g, clip] of Object.entries(clips)) {
    const avatar = A.M.crear(datosCon({ [g]: clip }));
    avatar.fijarVisible(avatar.reposo.pose);
    const r = (v) => v.map((x) => Math.round(x * 1e6));
    const valores = [];
    dibujarLinea(A.M, avatar.esqueleto, avatar.construirLinea([{ tipo: "glosa", glosa: g }]), ({ brazos }) => valores.push(brazos.map((b) => [r(b.codo), r(b.muneca), b.mano ? b.mano.puntos.map(r) : null])), { fps: 60 });
    const igual = createHash("sha256").update(JSON.stringify(valores)).digest("hex") === guardada[g].huella;
    assert.equal(igual, g === "FEMENINO", `${g}: ${igual ? "igual" : "distinto"} que en la ronda 4`);
  }
});

// ---------- Con los datos de verdad ----------

const conDatos = { skip: !(RUTA_REAL && existsSync(RUTA_REAL)) && "sin LSM_ANIMACIONES" };

/** Por brazo, en los cuadros del clip: lo doblado de los dedos dibujados y su orientación. */
function trazoDe(datos, g) {
  const cs = delClip(dibujar(datos, [{ tipo: "glosa", glosa: g }]));
  return [0, 1].map((i) => ({ dedos: cs.filter((_, k) => k % 4 === 0).map((c) => c.dedos[i]), marcos: cs.map((c) => c.marcos[i]) }));
}

test("con los datos de verdad: FEO y TÍA del canal ya no cambian los dedos a media seña; lo femenino que se queda hasta el final, sí", conDatos, () => {
  const datos = JSON.parse(readFileSync(RUTA_REAL, "utf8"));
  const malas = [];
  const delCanal = (g) => datos.glosas[g]?.origen?.startsWith("canal-");
  if (delCanal("FEO")) {
    const [, der] = trazoDe(datos, "FEO");
    const r = vaYRegresa(der.dedos, 18);
    if (r.veces) malas.push(`FEO der: la forma va y regresa ${r.veces} vez(es), ${r.max}°`);
  }
  if (delCanal("TIA")) {
    const [izq, der] = trazoDe(datos, "TIA");
    const indice = izq.dedos.filter(Boolean).map((d) => d[1]);
    if (Math.min(...indice.slice(0, 20)) < 120) malas.push(`TIA izq: el índice se estira hasta ${Math.min(...indice.slice(0, 20)).toFixed(0)}°`);
    if (!(cambioSostenido(der.dedos) > 60)) malas.push(`TIA der: lo femenino no se queda (${cambioSostenido(der.dedos)}°)`);
  }
  // (las demás femeninas: si en la ronda 4 cambiaban de forma del principio al final, ahora también)
  for (const g of ["HERMANA", "PRIMA", "SOBRINA", "NOVIA", "ABUELA", "ESPOSA"].filter((x) => datos.glosas[x])) {
    const ahora = trazoDe(datos, g);
    const antes = enRonda4(() => trazoDe(datos, g));
    for (const i of [0, 1]) if (cambioSostenido(antes[i].dedos) > 60 && !(cambioSostenido(ahora[i].dedos) > 60)) malas.push(`${g} ${i ? "der" : "izq"}`);
  }
  assert.deepEqual(malas, []);
});

test("con los datos de verdad: la mano derecha de METRO ya no se voltea", conDatos, () => {
  const datos = JSON.parse(readFileSync(RUTA_REAL, "utf8"));
  // (el METRO del canal, el que revisó la integrante; el de la publicada es otro clip, sin racha de saltos)
  if (!datos.glosas.METRO?.origen?.startsWith("canal-")) return;
  const [, der] = trazoDe(datos, "METRO");
  const v = idaYVuelta(der.marcos, 24);
  assert.ok(v.max <= 60, `la mano derecha gira ${v.max}° de ida y vuelta en 0.4 s`);
});

test("con los datos de verdad, lo aprobado casi no cambia respecto a la ronda 4 (brazo y dedos) y el deletreo es idéntico", conDatos, () => {
  const datos = JSON.parse(readFileSync(RUTA_REAL, "utf8"));
  const trazar = (tokens) => {
    const avatar = A.M.crear(datos);
    avatar.fijarVisible(avatar.reposo.pose);
    const salida = [];
    dibujarLinea(A.M, avatar.esqueleto, avatar.construirLinea(tokens), ({ brazos }) => salida.push(brazos.map((b) => [b.muneca, b.codo, b.mano?.puntos ?? null])), { fps: 60 });
    return salida;
  };
  const diferencia = (tokens) => {
    const [a, b] = [trazar(tokens), enRonda4(() => trazar(tokens))];
    let [brazo, mano] = [0, 0];
    a.forEach((par, k) => par.forEach(([w, c, pts], i) => {
      const [w2, c2, pts2] = b[k][i];
      brazo = Math.max(brazo, norma(restar(w, w2)), norma(restar(c, c2)));
      if (pts && pts2) pts.forEach((q, j) => { mano = Math.max(mano, norma(restar(restar(q, w), restar(pts2[j], w2)))); });
    }));
    return { brazo, mano };
  };
  // (lo más que se apartan de la ronda 4 la muñeca o el codo, y la mano respecto a su muñeca: medido con comparar_dibujo.mjs, 0 mm
  // en las dos animaciones; ver NOTAS_ESTUDIO, N18, Parte 7)
  const TOPES = Object.fromEntries(["BRAZO", "CABEZA", "AÑO", "GUANTE", "AYUDAR", "POR-FAVOR", "ABRAZAR", "ACTOR", "CARPINTERO"].map((g) => [g, [0.001, 0.001]]));
  const malas = [];
  for (const [g, [tBrazo, tMano]] of Object.entries(TOPES)) {
    if (!datos.glosas[g]) continue;
    const d = diferencia([{ tipo: "glosa", glosa: g }]);
    if (d.brazo > tBrazo) malas.push(`${g}: el brazo ${(1000 * d.brazo).toFixed(1)} mm (tope ${1000 * tBrazo})`);
    if (d.mano > tMano) malas.push(`${g}: la mano ${(1000 * d.mano).toFixed(1)} mm (tope ${1000 * tMano})`);
  }
  const letras = ["H", "O", "L", "A"].filter((l) => datos.letras?.[l]);
  if (letras.length === 4) {
    const d = diferencia([{ tipo: "deletreo", letras }]);
    if (d.brazo > 0 || d.mano > 0) malas.push(`HOLA: ${(1000 * d.brazo).toFixed(1)} / ${(1000 * d.mano).toFixed(1)} mm`);
  }
  assert.deepEqual(malas, []);
});

// ---------- Revisión de la ronda 5 (dos lentes) ----------
//
// Lo que encontró la revisión y su arreglo, en general y sin excepciones por glosa:
//   - un tramo en que la mano no se vio FORMA_INICIAL.oculta o más se queda como en la ronda 4 (VENTANA de la publicada: el índice
//     estirado y luego 9 cuadros sin verse se quitaba, y las manos dejaban de tocarse);
//   - un tramo que dura más que todo lo que la mano está en la forma del inicio se queda (una lectura mala de 0.2 s al empezar
//     imponía su forma a 0.8 s de la seña);
//   - la rampa de la mano que se orienta otra vez crece si queda muy girada (NO-ME-GUSTO giraba 64° en un cuadro al salir de la
//     racha);
//   - y pruebas de lo que no tenía: 30 cuadros/s, «solo junto a la racha» y «solo si no mete nada».

test("revisión: un tramo en que la mano no se ve 0.2 s o más queda como en la ronda 4; con menos, se quita", () => {
  // (el cambio que no se queda: la L, 0.6 s abierta y la L; la mano no se ve en `ocultos` cuadros a media apertura)
  const formas = cambioQueNoSeQueda();
  const conOcultos = (ocultos) => {
    const vistos = [formas.map(() => true), formas.map((_, f) => !ocultos.includes(f))];
    return [medio3(planear(formas, { vistos })), medio3(enRonda4(() => planear(formas, { vistos })))];
  };
  // (3 cuadros, 0.2 s: no se sabe si de verdad regresó)
  const [ahora, antes] = conOcultos([11, 12, 13]);
  assert.deepEqual(ahora, antes, "con 0.2 s sin verse");
  // (2 cuadros: se quita, como sin ocultos)
  const [ahora2, antes2] = conOcultos([11, 12]);
  const enL = medioDe(L_FORMA);
  assert.ok(Math.min(...ahora2.slice(7, 16)) >= enL - 30, `con 0.13 s sin verse el medio se estira hasta ${Math.min(...ahora2.slice(7, 16)).toFixed(0)}°`);
  assert.notDeepEqual(ahora2, antes2);
  // (el umbral decide: con `oculta` de 0.27 s, los 3 cuadros también se quitan)
  const guardado = A.L.FORMA_INICIAL.oculta;
  A.L.FORMA_INICIAL.oculta = 0.27;
  try {
    const [ahora3] = conOcultos([11, 12, 13]);
    assert.ok(Math.min(...ahora3.slice(7, 16)) >= enL - 30, "con oculta = 0.27 s se quita");
  } finally { A.L.FORMA_INICIAL.oculta = guardado; }
});

test("revisión: una lectura mala de 0.2 s al empezar no impone su forma a una más larga de la seña", () => {
  // (el puño 0.2 s, la L 0.6 s, el puño 0.2 s y la L 0.8 s: el tramo de L dura más que todo el puño)
  const rep = (m, n) => Array.from({ length: n }, () => m);
  const formas = [...rep(PUNO, 3), ...rep(L_FORMA, 9), ...rep(PUNO, 3), ...rep(L_FORMA, 12)];
  let info = null;
  A.L._formaInterno.depurar = (d) => { if (d.mano === 1) info = d.inicio; };
  let ahora;
  try { ahora = medio3(planear(formas)); } finally { A.L._formaInterno.depurar = null; }
  assert.deepEqual(ahora, medio3(enRonda4(() => planear(formas))));
  assert.equal(info.tramos[0].larga, true, "el tramo de L es más largo que el puño");
  assert.deepEqual(info.cambios, []);
});

test("revisión: a 30 cuadros por segundo la forma decide igual que a 15 (los umbrales son segundos)", () => {
  // (el mismo clip con cada cuadro dos veces)
  const dos = (xs) => xs.flatMap((x) => [x, x]);
  // (y el índice a medias 2 cuadros al empezar, 0.13 s: no se lee bien a 15 ni, con 4 cuadros, a 30; la forma del inicio es el puño)
  const breve = [INDICE_A_MEDIAS, INDICE_A_MEDIAS, ...intento()];
  for (const [nombre, formas, serie] of [["intento", intento(), indice3], ["cambio que no se queda", cambioQueNoSeQueda(), medio3], ["forma breve al empezar", breve, indice3]]) {
    const a15 = serie(planear(formas));
    const a30 = serie(planear(dos(formas), { fps: 30 })).filter((_, i) => i % 2 === 0);
    // (desde el cuadro 4: antes, en la forma breve, la velocidad de los dedos de la ronda 4 da otros bordes a 30 que a 15)
    const peor = Math.max(...a15.map((x, i) => (i < 4 ? 0 : Math.abs(x - a30[i]))));
    assert.ok(peor <= 1, `${nombre}: a 30 cuadros/s se aparta ${peor.toFixed(1)}° de lo de 15`);
  }
  // (la forma clara, 0.8 s, se queda también a 30: idéntica a la ronda 4 a 30 cuadros/s; la velocidad de los dedos de la ronda 4
  // da otros bordes a 30 que a 15, igual con y sin lo nuevo)
  const clara = dos(formaClara());
  assert.deepEqual(medio3(planear(clara, { fps: 30 })), medio3(enRonda4(() => planear(clara, { fps: 30 }))));
});

/** El clip a 30 cuadros/s: entre cada dos cuadros, uno a la mitad (la mano girando por el camino más corto). */
function a30(clip) {
  const mitad = (a, b) => ({
    cuerpo: a.cuerpo.map((q, j) => (q && b.cuerpo[j] ? q.map((v, k) => (v + b.cuerpo[j][k]) / 2) : q)),
    manos: a.manos.map((m, i) => (m && b.manos[i] ? A.C.mezclarMano(m, b.manos[i], 0.5) : m)),
  });
  return clip.flatMap((c, f) => (f + 1 < clip.length ? [c, mitad(c, clip[f + 1])] : [c]));
}

test("revisión: a 30 cuadros por segundo una racha de lecturas malas tampoco voltea la mano", () => {
  const racha = a30(metroRacha());
  const rachas = A.L.rachasDeSaltos(racha.map((c) => c.manos[1]), 30);
  assert.ok(rachas.length === 1 && (rachas[0].hasta - rachas[0].desde + 1) / 30 >= A.L.COHERENCIA.racha, `rachas a 30 cuadros/s: ${JSON.stringify(rachas)}`);
  // (la racha corta, dos saltos a 15 cuadros/s, sigue siendo corta a 30: menos de COHERENCIA.racha segundos)
  assert.deepEqual(A.L.rachasDeSaltos(a30(metroCorta()).map((c) => c.manos[1]), 30), []);
  const datos = { ...datosCon({ METRO: racha }), fps: 30 };
  const volteo = () => idaYVuelta(delClip(dibujar(datos, [{ tipo: "glosa", glosa: "METRO" }])).map((c) => c.marcos[1]), 24).max;
  const [ahora, antes] = [volteo(), enRonda4(volteo)];
  assert.ok(ahora <= 35, `la mano gira ${ahora}° de ida y vuelta en 0.4 s`);
  assert.ok(antes > ahora + 60, `con la ronda 4: ${antes}° (ahora ${ahora}°)`);
});

test("revisión: la mano nueva se usa solo junto a la racha (un pico lejos de ella queda como en la ronda 4)", () => {
  // (la racha de METRO, cuadros 11–16, y un pico de un cuadro en el 3: va y regresa, sin racha)
  const racha = metroRacha();
  const clip = racha.map((c, f) => (f === 3 ? cuadro({ der: W_METRO }, { der: colocar(RELAJADA, doblada(100), W_METRO) }) : c));
  const datos = datosCon({ X: clip });
  const tokens = [{ tipo: "glosa", glosa: "X" }];
  const [ahora, antes] = [dibujar(datos, tokens), conOpciones({ orientacionCoherente: false }, () => dibujar(datos, tokens))];
  const kMax = Math.round(A.L.COHERENCIA.rampaMaxima * 15);
  let lejos = 0;
  ahora.forEach((c, j) => { if (c.indice === 1 && c.marcos[1] && antes[j].marcos[1] && c.en * 15 < 11 - kMax - 1) lejos = Math.max(lejos, anguloEntreMarcos(c.marcos[1], antes[j].marcos[1])); });
  assert.ok(lejos < 0.01, `lejos de la racha la mano cambia ${lejos.toFixed(3)}°`);
});

/** Gira los puntos de una mano `a` grados sobre `eje` (unitario), alrededor de su muñeca. */
function girarMano(mano, eje, a) {
  const r = (a * Math.PI) / 180;
  const [c, s] = [Math.cos(r), Math.sin(r)];
  return mano.map((q) => {
    const v = restar(q, mano[0]);
    const d = eje[0] * v[0] + eje[1] * v[1] + eje[2] * v[2];
    const k = [eje[1] * v[2] - eje[2] * v[1], eje[2] * v[0] - eje[0] * v[2], eje[0] * v[1] - eje[1] * v[0]];
    return [0, 1, 2].map((i) => mano[0][i] + v[i] * c + k[i] * s + eje[i] * d * (1 - c));
  });
}

test("revisión: una racha mientras las manos se tocan no mete una mano en la otra (solo si no mete nada)", () => {
  // (AYUDAR, el puño sobre la palma; de los cuadros 8 a 14 la palma derecha se lee cada cuadro hacia otro lado)
  const RUIDO = [[[1, 0, 0], 80], [[0, 0, 1], -85], [[0, 1, 0], 110], [[1, 0, 0], -75], [[0.7, 0.7, 0], 95], [[0, 0, 1], 90], [[0, 1, 0], -100]];
  const clip = ayudar().map((c, f) => (f >= 8 && f < 8 + RUIDO.length ? { ...c, manos: [c.manos[0], girarMano(c.manos[1], ...RUIDO[f - 8])] } : c));
  assert.ok(A.L.rachasDeSaltos(clip.map((c) => c.manos[1]), 15).length, "hay una racha");
  const datos = datosCon({ AYUDA: clip });
  const PALMA = A.M.PALMA_AVATAR;
  const hondo = () => Math.max(0, ...delClip(dibujar(datos, [{ tipo: "glosa", glosa: "AYUDA" }])).map(({ brazos: [i, d] }) => (i.mano && d.mano ? profundidadPiezas(piezaDeMano(i.mano, true, PALMA), piezaDeMano(d.mano, false, PALMA)) : 0)));
  const [ahora, antes] = [hondo(), enRonda4(hondo)];
  assert.ok(ahora <= antes + 0.0005, `una mano entra ${(1000 * ahora).toFixed(1)} mm en la otra (ronda 4: ${(1000 * antes).toFixed(1)} mm)`);
});

test("con los datos de verdad: al salir de una racha la mano no gira más rápido que en la ronda 4", conDatos, () => {
  const datos = JSON.parse(readFileSync(RUTA_REAL, "utf8"));
  // (lo más que gira la mano dibujada de un cuadro al siguiente, a 60 cuadros/s, en las glosas con racha)
  const pasoMaximo = (g, i) => { const ms = delClip(dibujar(datos, [{ tipo: "glosa", glosa: g }])).map((c) => c.marcos[i]); let p = 0; for (let k = 1; k < ms.length; k++) if (ms[k] && ms[k - 1]) p = Math.max(p, anguloEntreMarcos(ms[k], ms[k - 1])); return p; };
  const malas = [];
  for (const [g, glosa] of Object.entries(datos.glosas)) {
    for (const i of [0, 1]) {
      if (!A.L.rachasDeSaltos(glosa.cuadros.map((c) => c.manos[i]), datos.fps).length) continue;
      const [ahora, antes] = [pasoMaximo(g, i), enRonda4(() => pasoMaximo(g, i))];
      if (ahora > antes + 2) malas.push(`${g} ${i ? "der" : "izq"}: ${ahora.toFixed(0)}° por cuadro (ronda 4: ${antes.toFixed(0)}°)`);
    }
  }
  assert.deepEqual(malas, []);
});
