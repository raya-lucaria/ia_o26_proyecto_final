import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import { Adaptacion } from "../../web/adaptar.js";
import { salida } from "../../web/gru.js";

const paridad = JSON.parse(readFileSync(new URL("../../web/fixtures/paridad_palabras.json", import.meta.url)));
const copiaDelModelo = () => structuredClone(paridad.modelo);
const resumen = (modelo, semilla) => Array.from({ length: modelo.params.V[0].length }, (_, j) => Math.sin(semilla * 7.3 + j));

test("un ejemplo sube la probabilidad de su glosa", () => {
  const modelo = copiaDelModelo();
  const adaptacion = new Adaptacion(modelo);
  const r = resumen(modelo, 1);
  const glosa = modelo.glosas[2];
  const antes = salida(modelo.params.V, modelo.params.c, r)[2];
  adaptacion.agregar(r, glosa);
  const despues = salida(modelo.params.V, modelo.params.c, r)[2];
  assert.ok(despues > antes, `${despues} > ${antes}`);
});

test("quitar un ejemplo deja la red como si nunca se hubiera dado", () => {
  const modelo = copiaDelModelo();
  const adaptacion = new Adaptacion(modelo);
  adaptacion.agregar(resumen(modelo, 1), modelo.glosas[0]);
  const conUno = structuredClone(modelo.params);
  const segundo = adaptacion.agregar(resumen(modelo, 2), modelo.glosas[1]);
  adaptacion.quitar(segundo);
  assert.deepEqual(modelo.params, conUno);
  adaptacion.olvidar();
  assert.deepEqual(modelo.params, paridad.modelo.params);
});

test("una glosa que el modelo no conoce es un error", () => {
  const modelo = copiaDelModelo();
  assert.throws(() => new Adaptacion(modelo).agregar(resumen(modelo, 1), "NO-EXISTE"));
});

test("N11: corregir dos veces la misma seña deja un solo ejemplo, el último", () => {
  const modelo = copiaDelModelo();
  const adaptacion = new Adaptacion(modelo);
  const r = resumen(modelo, 3);
  const primero = adaptacion.reemplazar(null, r, modelo.glosas[0]);
  const segundo = adaptacion.reemplazar(primero, r, modelo.glosas[1]);
  assert.equal(adaptacion.ejemplos.length, 1);
  assert.equal(adaptacion.ejemplos[0], segundo);
  const soloElUltimo = copiaDelModelo();
  new Adaptacion(soloElUltimo).agregar(r, modelo.glosas[1]);
  assert.deepEqual(modelo.params, soloElUltimo.params, "como si solo se hubiera dado la última corrección");
  assert.throws(() => adaptacion.reemplazar(segundo, r, "NO-EXISTE"));
  assert.equal(adaptacion.ejemplos[0], segundo, "una glosa desconocida no borra la corrección anterior");
});

test("N11: reiniciar la práctica olvida solo sus ejemplos; olvidar todo, todos", () => {
  const modelo = copiaDelModelo();
  const adaptacion = new Adaptacion(modelo);
  adaptacion.agregar(resumen(modelo, 4), modelo.glosas[0]);  // corrección del modo de traducir
  const soloTraducir = structuredClone(modelo.params);
  adaptacion.agregar(resumen(modelo, 5), modelo.glosas[1], "practica");
  adaptacion.agregar(resumen(modelo, 6), modelo.glosas[2], "practica");
  adaptacion.olvidar("practica");
  assert.deepEqual(adaptacion.ejemplos.map((e) => e.origen), ["traducir"]);
  assert.deepEqual(modelo.params, soloTraducir);
  adaptacion.olvidar();
  assert.equal(adaptacion.ejemplos.length, 0);
  assert.deepEqual(modelo.params, paridad.modelo.params);
});

test("N11: la página usa reemplazar al corregir y la práctica marca y borra solo lo suyo", () => {
  const fuente = (nombre) => readFileSync(new URL(`../../web/${nombre}`, import.meta.url), "utf8");
  const senas = fuente("senas.js");
  const confirmar = senas.slice(senas.indexOf("function confirmar("), senas.indexOf("function olvidar("));
  assert.match(confirmar, /adaptacion\.reemplazar\(r\.ejemplo/);
  assert.match(confirmar, /reconocidos\[i\] = \{[^}]*\bejemplo \}/, "la ficha guarda su ejemplo para reemplazarlo después");
  assert.doesNotMatch(confirmar, /adaptacion\.agregar\(/);
  const practicar = fuente("practicar.js");
  assert.match(practicar, /adaptacion\.agregar\([^)]*"practica"\)/);
  const reiniciar = practicar.slice(practicar.indexOf("function reiniciar("), practicar.indexOf("async function preparar("));
  assert.match(reiniciar, /adaptacion\.olvidar\("practica"\)/);
});
