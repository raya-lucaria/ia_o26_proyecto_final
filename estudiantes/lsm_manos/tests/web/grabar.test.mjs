import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";

import { BAJAR, Segmentador, alturas } from "../../web/segmentador.js";
import { leerGlosas } from "../../web/lista_glosas.js";

// Ejecuta la página con DOM y cámara simulados; conserva el segmentador real.
// Los imports se sustituyen por las dependencias del contexto para no cargar el CDN.
const codigo = readFileSync(new URL("../../web/grabar.js", import.meta.url), "utf8")
  .replace(/^import .*;$/gm, "");

async function pagina(repeticiones = 1, lista = "HOLA", { marco = () => ({ centro: [0.5, 0.3], escala: 0.2, hombros: [0.5, 0.3] }) } = {}) {
  const elementos = new Map();
  const eventos = {};
  let cuadro;
  let archivo;
  let aperturas = 0;
  let confirmar = true;
  let confirmaciones = 0;
  const $ = (id) => {
    if (!elementos.has(id)) elementos.set(id, {
      value: "", disabled: true, textContent: "", dataset: {}, eventos: {},
      addEventListener(tipo, fn) { this.eventos[tipo] = fn; },
    });
    return elementos.get(id);
  };
  $("video").videoWidth = 640;
  $("video").videoHeight = 480;
  $("alias").value = "p1";
  $("repeticiones").value = String(repeticiones);
  await runInNewContext(codigo, {
    document: { getElementById: $, createElement: () => ({ click() {} }) },
    window: { addEventListener: (tipo, fn) => { eventos[tipo] = fn; },
      confirm() { confirmaciones++; return confirmar; } },
    fetch: async () => ({ json: async () => ({ glosas: { HOLA: {}, ADIOS: {} } }) }),
    cargarDetectores: async () => [],
    encenderCamara: async () => { aperturas++; },
    cicloDeVideo: (_video, _detectores, fn) => { cuadro = fn; },
    dibujarEscena() {},
    HandLandmarker: { HAND_CONNECTIONS: [] },
    marcoEnVivo: marco,
    AVISO_SIN_HOMBROS: "aléjate",
    faltanHombros: () => false,
    Segmentador, alturas, BAJAR, leerGlosas, Blob,
    URL: { createObjectURL: (blob) => { archivo = blob; return "blob:sesion"; }, revokeObjectURL() {} },
  });
  $("lista").value = lista;
  await $("empezar").eventos.click();
  return {
    $, aperturas: () => aperturas,
    confirmar: (valor) => { confirmar = valor; },
    confirmaciones: () => confirmaciones,
    archivo: () => archivo,
    cuadros(alturas, x = 0.4, tiempos = null) {
      alturas.forEach((y, i) => cuadro({
        cuerpo: null, cuerpo3d: null, manos3d: [null, null],
        manos: [null, Array.from({ length: 21 }, () => [x, 0.3 + y * 0.2, 0])],
        ...(tiempos ? { t: tiempos[i] } : {}),
      }));
    },
    async descargar() {
      $("descargar").eventos.click();
      return JSON.parse(await archivo.text());
    },
    avisaAlSalir() {
      let aviso = false;
      eventos.beforeunload({ preventDefault() { aviso = true; } });
      return aviso;
    },
  };
}

const sena = [1.5, 1.5, 1.5, 1.5, 0.5, 0.4, 0.2, 1.5, 1.5, 1.5, 1.5, 1.5];

test("al descartar la última muestra de una sesión completa se puede volver a grabar", async () => {
  const p = await pagina();
  p.cuadros(sena);
  assert.equal(p.$("progreso").textContent, "1 repeticiones grabadas.");
  assert.equal((await p.descargar()).muestras.length, 1);
  assert.equal(p.avisaAlSalir(), false);

  p.$("descartar").eventos.click();
  assert.equal(p.avisaAlSalir(), true, "descartar cambia la sesión ya descargada");
  assert.equal(p.$("indicacion").textContent, "HOLA  (1/1)");
  p.cuadros(sena, 0.7);
  const sesion = await p.descargar();
  assert.equal(sesion.muestras.length, 1);
  assert.equal(sesion.muestras[0].glosa, "HOLA");
  assert.ok(sesion.muestras[0].cuadros.every((c) => c.manos[1][0][0] === 0.7));
  assert.equal(p.aperturas(), 1, "se reutiliza el ciclo de cámara existente");
});

test("descartar mientras se hace otra repetición no mezcla sus cuadros con el reemplazo", async () => {
  const p = await pagina(2);
  p.cuadros(sena);
  p.cuadros([0.5, 0.4, 0.2], 0.9);
  p.$("descartar").eventos.click();
  p.cuadros([1.5, 1.5, 1.5, 1.5], 0.9);
  assert.equal((await p.descargar()).muestras.length, 0, "se descarta el segmento en curso");
  p.cuadros(sena, 0.7);
  p.cuadros(sena, 0.8);
  const sesion = await p.descargar();
  assert.equal(sesion.muestras.length, 2);
  assert.ok(sesion.muestras[0].cuadros.every((c) => c.manos[1][0][0] === 0.7));
  assert.ok(sesion.muestras[1].cuadros.every((c) => c.manos[1][0][0] === 0.8));
});

test("muestra avance por glosa y avisa antes de descargar una sesión incompleta", async () => {
  const p = await pagina(2);
  assert.match(p.$("resumen-glosas").textContent, /HOLA: 0\/2/);
  p.cuadros(sena);
  assert.match(p.$("resumen-glosas").textContent, /HOLA: 1\/2 · faltan 1/);
  p.confirmar(false);
  p.$("descargar").eventos.click();
  assert.equal(p.confirmaciones(), 1);
  assert.equal(p.archivo(), undefined);
  p.confirmar(true);
  p.cuadros(sena);
  assert.match(p.$("resumen-glosas").textContent, /HOLA: 2\/2 · lista/);
  await p.descargar();
  assert.equal(p.confirmaciones(), 1, "una sesión completa no necesita aviso");
});

test("saltar a media seña no guarda ese pedazo con la palabra siguiente", async () => {
  const p = await pagina(1, "HOLA ADIOS");
  p.cuadros([1.5, 1.5, 1.5, 1.5, 0.5, 0.4], 0.9); // empieza HOLA…
  p.$("saltar").eventos.click(); // …y a la mitad salta a ADIOS
  assert.equal(p.$("indicacion").textContent, "ADIOS  (1/1)");
  p.cuadros([0.2, 0.3, 1.5, 1.5, 1.5, 1.5, 1.5], 0.9); // termina el HOLA y baja las manos
  assert.equal(p.$("progreso").textContent, "0 grabadas · faltan 1", "el final del HOLA no cuenta como ADIOS");
  p.cuadros(sena, 0.7); // ahora sí, ADIOS
  const sesion = await p.descargar();
  assert.equal(sesion.muestras.length, 1);
  assert.equal(sesion.muestras[0].glosa, "ADIOS");
  assert.ok(sesion.muestras[0].cuadros.every((c) => c.manos[1][0][0] === 0.7));
});

test("descartar con las manos todavía arriba tampoco empieza otra seña con ese final", async () => {
  const p = await pagina(2);
  p.cuadros(sena);
  p.cuadros([1.5, 1.5, 0.5, 0.4], 0.9); // segunda repetición a medias…
  p.$("descartar").eventos.click(); // …se descarta la primera mientras sigue la seña
  p.cuadros([0.2, 0.3, 1.5, 1.5, 1.5, 1.5, 1.5], 0.9);
  assert.equal((await p.descargar()).muestras.length, 0, "el final de la seña a medias no se guarda");
  p.cuadros(sena, 0.7);
  const sesion = await p.descargar();
  assert.equal(sesion.muestras.length, 1);
  assert.ok(sesion.muestras[0].cuadros.every((c) => c.manos[1][0][0] === 0.7));
});

test("cada cuadro guarda su tiempo en ms desde el inicio de la muestra", async () => {
  const p = await pagina();
  // Una cámara irregular: casi siempre 33 ms entre cuadros, pero con un salto de 100 ms.
  const tiempos = [];
  sena.forEach((_, i) => tiempos.push(5000.4 + 33.3 * i + (i >= 6 ? 66.7 : 0)));
  p.cuadros(sena, 0.4, tiempos);
  const [muestra] = (await p.descargar()).muestras;
  const t = muestra.cuadros.map((c) => c.t);
  assert.equal(t[0], 0);
  assert.ok(t.every((v, i) => Number.isInteger(v) && (i === 0 || v > t[i - 1])));
  assert.ok(t.some((v, i) => i > 0 && v - t[i - 1] >= 99), "el salto de la cámara se nota en t");
});

test("sin tiempo de la cámara la muestra se guarda igual, sin t", async () => {
  const p = await pagina();
  p.cuadros(sena);
  const [muestra] = (await p.descargar()).muestras;
  assert.ok(muestra.cuadros.every((c) => !("t" in c)));
});

test("el centro de respaldo solo se guarda de hombros creíbles, como en en_vivo.js", async () => {
  // marcoEnVivo falso: los primeros cuadros no tienen hombros (centro estimado sin cuerpo,
  // [0.5, 0.5]); luego se ven hombros en [0.45, 0.3]; luego otra vez no.
  const respaldos = [];
  let llamada = 0;
  const p = await pagina(1, "HOLA", { marco: (_cuadros, _aspecto, respaldo) => {
    respaldos.push(respaldo);
    llamada += 1;
    const conHombros = llamada > 3 && llamada <= 5;
    return conHombros ? { centro: [0.45, 0.3], escala: 0.2, hombros: [0.45, 0.3] }
      : { centro: respaldo ?? [0.5, 0.5], escala: 0.2, hombros: null };
  } });
  p.cuadros([1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5]);
  assert.deepEqual(respaldos.slice(0, 4), [null, null, null, null], "una estimación sin hombros no es respaldo");
  assert.deepEqual(respaldos.slice(5), [[0.45, 0.3], [0.45, 0.3], [0.45, 0.3]], "se queda el último centro de hombros");
});
