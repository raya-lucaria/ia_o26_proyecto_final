// N18, Parte 8 · Preparar las señas en segundo plano (web/segundo_plano.js, web/preparar_worker.js): lo que prepara el
// worker es idéntico a lo que se prepara en la página (y por eso lo dibujado no cambia), sin Worker todo sigue como
// antes, una glosa pedida dos veces se planea una sola vez y cambiar de frase a media preparación no rompe nada.
// Con los datos de verdad (LSM_ANIMACIONES=<animaciones.json>) se comparan todas las glosas, el deletreo y la tabla.
import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";

import { crearPreparacion, crearPreparacionPorPartes } from "../../web/preparar.js";
import { atenderPedidos } from "../../web/preparar_worker.js";
import { crearSegundoPlano, crearSegundoPlanoPorPartes } from "../../web/segundo_plano.js";
import { cargarAvatar, dibujarLinea } from "../../herramientas/avatar_sin_navegador.mjs";
import { datosSinteticos } from "./sinteticos.mjs";
import { WorkerNodo } from "./worker_nodo.mjs";

const A = await cargarAvatar(new URL("../..", import.meta.url).pathname);
const RUTA_REAL = process.env.LSM_ANIMACIONES ?? null;
const conDatos = { skip: !(RUTA_REAL && existsSync(RUTA_REAL)) && "sin LSM_ANIMACIONES", timeout: 900000 };

/**
 * Un Worker en este mismo hilo (atenderPedidos con mensajes copiados), para contar y ordenar sin hilos. Como uno de
 * verdad, terminate() lo detiene: no atiende ni manda nada más ni da otro paso (si no, seguiría planeando en este hilo
 * y retrasaría la prueba siguiente).
 */
class WorkerAqui {
  constructor() {
    WorkerAqui.ultimo = this;
    this.recibidos = [];
    this.cerrado = false;
    this.mandar = (m) => {
      this.recibidos.push(m);
      setTimeout(() => this.cerrado || this.onmessage?.({ data: structuredClone(m) }));
    };
    this.atender = atenderPedidos((m) => this.cerrado || this.mandar(m), { programar: (f) => setTimeout(() => this.cerrado || f()) });
  }

  postMessage(m) {
    const copia = structuredClone(m);
    setTimeout(() => this.cerrado || this.atender(copia));
  }

  terminate() {
    this.cerrado = true;
  }
}

const glosa = (g) => ({ tipo: "glosa", glosa: g });
const deletreo = (letras) => ({ tipo: "deletreo", letras });
const espera = (ms) => new Promise((r) => setTimeout(r, ms));

/** Los datos sintéticos con letras de trazo (J, Ñ, Z) y sin forma (L de LL, M): todos los caminos del deletreo. */
function datosDePrueba() {
  const datos = datosSinteticos();
  datos.letras_con_movimiento = ["J", "Ñ", "Z"];
  return datos;
}

/**
 * La primera diferencia entre dos valores (null si son idénticos): números bit a bit (Object.is), arreglos con sus
 * propiedades extra, objetos con las mismas claves, Map por entradas. Las funciones se ignoran (no viajan al worker).
 */
function diferencia(a, b, ruta = "") {
  if (typeof a === "function" || typeof b === "function") return null;
  if (typeof a === "number" && typeof b === "number") return Object.is(a, b) ? null : `${ruta}: ${a} ≠ ${b}`;
  if (a === null || b === null || typeof a !== "object" || typeof b !== "object") return a === b ? null : `${ruta}: ${String(a)} ≠ ${String(b)}`;
  if (Array.isArray(a) !== Array.isArray(b)) return `${ruta}: arreglo y objeto`;
  if (a instanceof Map || b instanceof Map) {
    if (!(a instanceof Map && b instanceof Map) || a.size !== b.size) return `${ruta}: Map distinto`;
    for (const [k, v] of a) {
      const d = diferencia(v, b.get(k), `${ruta}<${k}>`);
      if (d) return d;
    }
    return null;
  }
  const claves = (x) => Object.keys(x).filter((k) => typeof x[k] !== "function").sort();
  const [ka, kb] = [claves(a), claves(b)];
  if (ka.join() !== kb.join()) return `${ruta}: claves ${ka.join()} ≠ ${kb.join()}`;
  for (const k of ka) {
    const d = diferencia(a[k], b[k], `${ruta}.${k}`);
    if (d) return d;
  }
  return null;
}

/** Espera a que el worker mande todo lo de la línea (todos sus segmentos listos). */
async function esperarLinea(preparador, linea, limite = 600000) {
  const t0 = Date.now();
  while (!linea.every((s) => preparador.listo(s))) {
    if (Date.now() - t0 > limite) throw new Error("el worker no terminó la línea");
    await espera(5);
  }
}

/** La misma línea preparada aquí, segmento por segmento, como lo hace la página sin worker. */
function lineaAqui(datos, tokens, visible = null) {
  const prep = crearPreparacion(datos);
  if (visible) prep.fijarVisible(visible);
  const linea = prep.construirLinea(tokens);
  for (const s of linea) s.preparar?.();
  return { prep, linea };
}

/** Compara segmento por segmento lo que preparó el worker (ya instalado en la página) con lo preparado aquí. */
function compararLineas(deWorker, clipsWorker, aqui, clipsAqui) {
  assert.equal(deWorker.length, aqui.length);
  for (let k = 0; k < aqui.length; k++) {
    const [w, a] = [deWorker[k], aqui[k]];
    assert.equal(w.dur, a.dur);
    if (a.resultado) assert.equal(diferencia(w.resultado(), a.resultado(), `segmento ${k}`), null);
    if (a.glosa) assert.equal(diferencia(clipsWorker.get(a.glosa), clipsAqui.get(a.glosa), `clip ${a.glosa}`), null);
    if (a.corrida) assert.equal(diferencia(w.corrida.muestras, a.corrida.muestras, `corrida del segmento ${k}`), null);
  }
}

/** Lo dibujado (codo, muñeca y los 21 puntos de cada mano) de una línea a 60 cuadros/s. */
function dibujado(esqueleto, linea) {
  const cuadros = [];
  dibujarLinea(A.M, esqueleto, linea, (c) => cuadros.push(c.brazos.map((b) => [b.codo, b.muneca, b.mano?.puntos ?? null])));
  return cuadros;
}

test("el worker prepara lo mismo que la página (glosas, tabla para señalar, deletreo con trazos) y lo dibujado es idéntico", { timeout: 300000 }, async () => {
  const datos = datosDePrueba();
  const preparador = crearSegundoPlano(datos, { Worker: WorkerNodo });
  try {
    assert.ok(preparador.enSegundoPlano);
    const frases = [
      Object.keys(datos.glosas).map(glosa), // (OREJAS, TU, EL, NARIZ… van con la tabla para señalar)
      [deletreo(["H", "O", "L", "A"]), glosa("HACER"), deletreo(["J", "Ñ", "Z", "LL", "D"]), glosa("OREJAS"), deletreo(["B"])],
    ];
    for (const tokens of frases) {
      const linea = preparador.construirLinea(tokens);
      await esperarLinea(preparador, linea);
      const { prep, linea: aqui } = lineaAqui(datos, tokens);
      compararLineas(linea, preparador.clips, aqui, prep.clips);
      assert.equal(diferencia(dibujado(preparador.esqueleto, linea), dibujado(prep.esqueleto, aqui)), null);
    }
  } finally {
    preparador.cerrar();
  }
});

test("una frase que empieza a media seña («Repetir» mientras seña) sale de la misma pose en la página y en el worker", { timeout: 300000 }, async () => {
  const datos = datosDePrueba();
  const preparador = crearSegundoPlano(datos, { Worker: WorkerNodo });
  try {
    const tokens = [glosa("TU"), deletreo(["D", "A"]), glosa("EL")];
    const primera = preparador.construirLinea(tokens);
    await esperarLinea(preparador, primera);
    const visible = primera[3].pose(0.4 * primera[3].dur); // (a media letra D)
    const linea = preparador.construirLinea(tokens, visible);
    await esperarLinea(preparador, linea);
    const { prep, linea: aqui } = lineaAqui(datos, tokens, visible);
    compararLineas(linea, preparador.clips, aqui, prep.clips);
    assert.equal(diferencia(dibujado(preparador.esqueleto, linea), dibujado(prep.esqueleto, aqui)), null);
  } finally {
    preparador.cerrar();
  }
});

test("sin Worker (o si no abre, o si falla a media frase) todo se prepara en la página como antes y se dibuja igual", { timeout: 300000 }, async () => {
  const datos = datosDePrueba();
  const tokens = [glosa("YO"), deletreo(["B", "A"]), glosa("HACER")];
  const { prep, linea: aqui } = lineaAqui(datos, tokens);
  const esperado = dibujado(prep.esqueleto, aqui);

  // (sin Worker en el navegador)
  const sinWorker = crearSegundoPlano(datos, { Worker: undefined });
  assert.equal(sinWorker.enSegundoPlano, false);
  const linea = sinWorker.construirLinea(tokens);
  assert.ok(linea.every((s) => sinWorker.listo(s)), "sin worker nada espera: se prepara al dibujar");
  assert.equal(diferencia(dibujado(sinWorker.esqueleto, linea), esperado), null);

  // (el constructor falla, como un navegador sin workers de módulo)
  const motivos = [];
  const noAbre = crearSegundoPlano(datos, { Worker: class { constructor() { throw new Error("sin workers de módulo"); } }, alFallar: (m) => motivos.push(m) });
  assert.equal(noAbre.enSegundoPlano, false);
  assert.match(motivos[0], /sin workers de módulo/);
  assert.equal(diferencia(dibujado(noAbre.esqueleto, noAbre.construirLinea(tokens)), esperado), null);

  // (el worker falla después del segundo segmento: lo que ya llegó se usa y el resto se prepara aquí)
  class FallaAMedias extends WorkerAqui {
    constructor() {
      super();
      let enviados = 0;
      const mandar = this.mandar;
      this.mandar = (m) => mandar(m.tipo === "segmento" && ++enviados > 2 ? { tipo: "error", mensaje: "falla a propósito" } : m);
    }
  }
  const falla = crearSegundoPlano(datos, { Worker: FallaAMedias, alFallar: (m) => motivos.push(m) });
  const lineaFalla = falla.construirLinea(tokens);
  for (let i = 0; i < 2000 && falla.enSegundoPlano; i++) await espera(5);
  assert.equal(falla.enSegundoPlano, false);
  assert.match(motivos.at(-1), /falla a propósito/);
  assert.ok(lineaFalla[0].listo(), "lo que ya mandó el worker se quedó");
  assert.equal(diferencia(dibujado(falla.esqueleto, lineaFalla), esperado), null);
});

test("pedir dos veces la misma glosa (en la frase, con «Repetir» o al escribirla) no la planea dos veces ni la manda dos veces, y «Repetir» no espera", { timeout: 300000 }, async () => {
  const datos = datosDePrueba();
  const preparador = crearSegundoPlano(datos, { Worker: WorkerAqui, orden: [] });
  const worker = WorkerAqui.ultimo;
  preparador.prepararGlosas(["TU", "HACER"]); // (lo que se está escribiendo)
  const tokens = [glosa("TU"), glosa("HACER"), glosa("TU")];
  const linea = preparador.construirLinea(tokens);
  await esperarLinea(preparador, linea);
  preparador.prepararGlosas(["TU"]);
  const otra = preparador.construirLinea(tokens); // «Repetir»
  // las transiciones entre el reposo y las glosas ya llegaron con la primera: están desde ya, sin esperar al worker
  assert.ok(otra.every((s) => preparador.listo(s)), "«Repetir» no espera al worker");
  await esperarLinea(preparador, otra);
  // (que el worker termine de revisar la frase repetida: se pregunta hasta que termine, sin un tiempo fijo)
  let cuentas = await preparador.cuentas();
  for (let i = 0; i < 1000 && cuentas.segmentos < linea.length + 3; i++) {
    await espera(5);
    cuentas = await preparador.cuentas();
  }
  await espera(20);
  cuentas = await preparador.cuentas();
  assert.deepEqual(cuentas.clips, { TU: 1, HACER: 1 });
  assert.equal(cuentas.segmentos, linea.length + 3, "con «Repetir» el worker solo revisa los 3 clips (ya planeados)");
  const clipsMandados = worker.recibidos.filter((m) => m.clip).map((m) => m.clip.glosa);
  assert.deepEqual(clipsMandados.sort(), ["HACER", "TU"]);
  // y la página usa el mismo clip en las dos veces que sale TU
  assert.equal(preparador.clips.get("TU"), preparador.clips.get("TU"));
  assert.equal(diferencia(dibujado(preparador.esqueleto, otra), dibujado(preparador.esqueleto, linea)), null);
  preparador.cerrar();
});

/** Como WorkerAqui, pero cada paso del worker (un segmento o un clip) corre solo cuando la prueba llama avanzar(). */
class WorkerPasoAPaso {
  constructor() {
    WorkerPasoAPaso.ultimo = this;
    this.pasos = [];
    this.atender = atenderPedidos((m) => setTimeout(() => this.onmessage?.({ data: structuredClone(m) })), { programar: (f) => this.pasos.push(f) });
  }

  postMessage(m) {
    const copia = structuredClone(m);
    setTimeout(() => this.atender(copia));
  }

  async avanzar(n = 1) {
    for (let i = 0; i < n && this.pasos.length; i++) this.pasos.shift()();
    await espera(10); // (que lleguen los mensajes)
  }

  terminate() {}
}

test("cambiar de frase a media preparación no rompe nada: la nueva sale completa e idéntica y la vieja se deja", { timeout: 300000 }, async () => {
  const datos = datosDePrueba();
  const preparador = crearSegundoPlano(datos, { Worker: WorkerPasoAPaso, orden: [] });
  const worker = WorkerPasoAPaso.ultimo;
  const vieja = preparador.construirLinea(Object.keys(datos.glosas).map(glosa));
  await espera(10);
  await worker.avanzar(3); // (el worker va en el tercer segmento de la vieja)
  assert.ok(vieja[0].listo() && vieja[2].listo() && !vieja[3].listo());
  const tokens = [glosa("HACER"), deletreo(["A", "D"]), glosa("NARIZ")];
  const nueva = preparador.construirLinea(tokens);
  await espera(10);
  while (worker.pasos.length) await worker.avanzar();
  assert.ok(preparador.enSegundoPlano, "el worker sigue (no falló)");
  assert.ok(nueva.every((s) => preparador.listo(s)));
  const { prep, linea: aqui } = lineaAqui(datos, tokens);
  compararLineas(nueva, preparador.clips, aqui, prep.clips);
  assert.equal(diferencia(dibujado(preparador.esqueleto, nueva), dibujado(prep.esqueleto, aqui)), null);
  // la vieja se dejó: el worker no preparó más de sus segmentos y la página no pone nada en ella
  const cuentas = (await Promise.all([preparador.cuentas(), espera(10).then(() => worker.avanzar())]))[0];
  assert.equal(cuentas.segmentos, 3 + nueva.length);
  assert.ok(!vieja[3].listo());
});

test("en ratos libres el worker planea las demás glosas en el orden pedido, y no mientras la página no se ve", { timeout: 300000 }, async () => {
  const datos = datosDePrueba();
  const preparador = crearSegundoPlano(datos, { Worker: WorkerAqui, orden: ["NARIZ", "YO", "ELLA"] });
  preparador.enEspera(false);
  await espera(200);
  assert.deepEqual((await preparador.cuentas()).clips, {}, "con la página oculta no planea nada");
  preparador.enEspera(true);
  let cuentas;
  for (let i = 0; i < 400; i++) {
    cuentas = await preparador.cuentas();
    if (Object.keys(cuentas.clips).length === 3) break;
    await espera(10);
  }
  assert.deepEqual(Object.keys(cuentas.clips), ["NARIZ", "YO", "ELLA"]);
  // y lo ya planeado en espera no se vuelve a planear cuando sale en una frase
  const linea = preparador.construirLinea([glosa("YO")]);
  await esperarLinea(preparador, linea);
  assert.equal((await preparador.cuentas()).clips.YO, 1);
  preparador.cerrar();
});

test("con los datos de verdad: las 280 glosas (con la tabla para señalar), el deletreo y una frase, idénticos en el worker", conDatos, async () => {
  const datos = JSON.parse(readFileSync(RUTA_REAL, "utf8"));
  const preparador = crearSegundoPlano(datos, { Worker: WorkerNodo, orden: [] });
  try {
    const letras = ["A", "B", "C", "D", "E", "F", "G", "H", "I", "J", "K", "L", "LL", "M", "N", "Ñ", "O", "P", "Q", "R", "RR", "S", "T", "U", "V", "W", "X", "Y", "Z", "CH"];
    const frases = [
      Object.keys(datos.glosas).map(glosa), // todas, una tras otra: cada clip y 281 transiciones entre glosas
      [deletreo(letras), glosa(Object.keys(datos.glosas)[0]), deletreo(["H", "O", "L", "A"])],
    ];
    for (const tokens of frases) {
      const linea = preparador.construirLinea(tokens);
      // (mientras el worker prepara, aquí se prepara lo mismo)
      const { prep, linea: aqui } = lineaAqui(datos, tokens);
      await esperarLinea(preparador, linea);
      compararLineas(linea, preparador.clips, aqui, prep.clips);
      if (tokens.length < 10) assert.equal(diferencia(dibujado(preparador.esqueleto, linea), dibujado(prep.esqueleto, aqui)), null);
    }
    const tokens = ["DEPORTE", "CONSTRUIR", "AYUDAR", "BRAZO"].filter((g) => datos.glosas[g]).map(glosa);
    const linea = preparador.construirLinea(tokens);
    await esperarLinea(preparador, linea);
    const { prep, linea: aqui } = lineaAqui(datos, tokens);
    assert.equal(diferencia(dibujado(preparador.esqueleto, linea), dibujado(prep.esqueleto, aqui)), null);
  } finally {
    preparador.cerrar();
  }
});

/** Lo que la página arma al cargar, en trozos o de corrido, es lo mismo: esqueleto, reposo, clips sin planear y planeados. */
async function compararPorPartes(datos, glosasAPlanear) {
  let cedidas = 0;
  const porPartes = await crearPreparacionPorPartes(datos, { ceder: () => { cedidas++; return Promise.resolve(); }, presupuesto: 0 });
  const deCorrido = crearPreparacion(datos);
  assert.ok(cedidas >= Object.keys(datos.glosas).length, `se armó en trozos (cedió ${cedidas} veces)`);
  assert.equal(diferencia(porPartes.esqueleto, deCorrido.esqueleto, "esqueleto"), null);
  assert.equal(diferencia(porPartes.reposo, deCorrido.reposo, "reposo"), null);
  assert.deepEqual([...porPartes.clips.keys()], [...deCorrido.clips.keys()]);
  const crudos = new Map(deCorrido.clips); // (recorrer el Map da los clips sin planear: clips.get los planea)
  for (const [g, clip] of porPartes.clips) assert.equal(diferencia(clip, crudos.get(g), g), null);
  for (const g of glosasAPlanear) assert.equal(diferencia(porPartes.clips.get(g), deCorrido.clips.get(g), `${g} planeado`), null);
  return { porPartes, deCorrido };
}

test("al cargar, la página arma sus clips en trozos (crearPreparacionPorPartes) y queda idéntico a armarlos de corrido", { timeout: 300000 }, async () => {
  const datos = datosDePrueba();
  const tokens = [glosa("YO"), deletreo(["J", "A"]), glosa("OREJAS"), glosa("HACER")];
  const { porPartes, deCorrido } = await compararPorPartes(datos, Object.keys(datos.glosas));
  const [a, b] = [porPartes.construirLinea(tokens), deCorrido.construirLinea(tokens)];
  assert.equal(diferencia(dibujado(porPartes.esqueleto, a), dibujado(deCorrido.esqueleto, b)), null);
  // y con el worker abierto mientras la página arma sus clips
  const preparador = await crearSegundoPlanoPorPartes(datos, { Worker: WorkerNodo, orden: [] });
  try {
    assert.ok(preparador.enSegundoPlano);
    const linea = preparador.construirLinea(tokens);
    await esperarLinea(preparador, linea);
    const { prep, linea: aqui } = lineaAqui(datos, tokens);
    compararLineas(linea, preparador.clips, aqui, prep.clips);
    assert.equal(diferencia(dibujado(preparador.esqueleto, linea), dibujado(prep.esqueleto, aqui)), null);
  } finally {
    preparador.cerrar();
  }
});

test("con los datos de verdad, armar los clips en trozos da lo mismo que de corrido", conDatos, async () => {
  const datos = JSON.parse(readFileSync(RUTA_REAL, "utf8"));
  const frase = ["DEPORTE", "CONSTRUIR", "AYUDAR", "BRAZO"].filter((g) => datos.glosas[g]);
  const { porPartes, deCorrido } = await compararPorPartes(datos, frase);
  const tokens = frase.map(glosa);
  const [a, b] = [porPartes.construirLinea(tokens), deCorrido.construirLinea(tokens)];
  assert.equal(diferencia(dibujado(porPartes.esqueleto, a), dibujado(deCorrido.esqueleto, b)), null);
});

test("el worker no carga three.js ni nada de la página: preparar.js y lo que importa no dibujan", () => {
  const web = new URL("../../web/", import.meta.url);
  const vistos = new Set();
  const visitar = (nombre) => {
    if (vistos.has(nombre)) return;
    vistos.add(nombre);
    const fuente = readFileSync(new URL(nombre, web), "utf8");
    assert.doesNotMatch(fuente, /from\s+"three/, `${nombre} importa three.js: el worker no podría cargarlo (no tiene el mapa de imports)`);
    assert.doesNotMatch(fuente.replace(/\/\/[^\n]*/g, ""), /\bdocument\.|\bwindow\./, `${nombre} usa la página`);
    for (const [, ruta] of fuente.matchAll(/^\s*(?:import|export)\s[^;]*?from\s+"\.\/([^"]+)"/gms)) visitar(ruta);
  };
  visitar("preparar_worker.js");
  assert.ok(vistos.has("preparar.js") && !vistos.has("avatar.js"));
});
