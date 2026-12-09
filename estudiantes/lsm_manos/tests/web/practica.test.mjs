import { test } from "node:test";
import assert from "node:assert/strict";

import { evaluarIntento, glosasPracticables, SesionDePractica, textoDeProgreso } from "../../web/practica.js";

const vocabulario = {
  glosas: {
    HOLA: { tema: "saludos", sinonimos: ["hola"] },
    GRACIAS: { tema: "saludos", sinonimos: ["gracias", "muchas gracias"] },
    COMER: { tema: "verbos", sinonimos: ["comer"] },
    VOLAR: { tema: "verbos", sinonimos: ["volar"] },
  },
};
const lista = glosasPracticables(["COMER", "GRACIAS", "HOLA", "PERRO", "VOLAR"], new Set(["HOLA", "GRACIAS", "COMER", "PERRO"]), vocabulario);
const opciones = (...glosas) => glosas.map((glosa, i) => ({ glosa, probabilidad: 0.5 - 0.1 * i }));

test("solo se practica lo que la red reconoce y el avatar sabe mostrar, en orden del vocabulario", () => {
  assert.deepEqual(lista.map((p) => p.glosa), ["HOLA", "GRACIAS", "COMER", "PERRO"]);
  assert.deepEqual(lista[1], { glosa: "GRACIAS", tema: "saludos", significado: "gracias" });
  assert.deepEqual(lista[3], { glosa: "PERRO", tema: "otras", significado: "perro" });
});

test("un intento acierta solo si la palabra es la primera opción", () => {
  assert.deepEqual(evaluarIntento("HOLA", opciones("HOLA", "COMER", "GRACIAS")), { acierto: true, puesto: 1 });
  assert.deepEqual(evaluarIntento("HOLA", opciones("COMER", "GRACIAS", "HOLA")), { acierto: false, puesto: 3 });
  assert.deepEqual(evaluarIntento("HOLA", opciones("COMER", "GRACIAS", "PERRO")), { acierto: false, puesto: null });
});

test("las fases van de mirar a cuenta, a hacer la seña y al resultado", () => {
  const sesion = new SesionDePractica(lista, 3);
  assert.equal(sesion.fase, "elegir");
  assert.equal(sesion.sugerir().glosa, "HOLA");
  assert.equal(sesion.fase, "mirar");
  assert.equal(sesion.recibir({ opciones: opciones("HOLA") }), null, "fuera de tiempo no cuenta");
  assert.ok(sesion.empezarCuenta());
  assert.equal(sesion.recibir({ opciones: opciones("HOLA") }), null, "durante la cuenta tampoco");
  sesion.empezarAHacer();
  assert.equal(sesion.recibir({ tipo: "letra", letra: "A" }), null, "una letra no es un intento");
  const intento = sesion.recibir({ tipo: "glosa", opciones: opciones("HOLA", "COMER", "GRACIAS") });
  assert.equal(intento.acierto, true);
  assert.equal(sesion.fase, "resultado");
});

test("sin seña a tiempo se vuelve a mirar la palabra", () => {
  const sesion = new SesionDePractica(lista);
  sesion.elegir("COMER");
  sesion.empezarCuenta();
  sesion.empezarAHacer();
  sesion.sinSena();
  assert.equal(sesion.fase, "mirar");
  assert.equal(sesion.intentos.length, 0);
});

function practicar(sesion, glosa, ...vistas) {
  sesion.elegir(glosa);
  sesion.empezarCuenta();
  sesion.empezarAHacer();
  return sesion.recibir({ opciones: opciones(...vistas) });
}

test("el progreso cuenta palabras distintas y la sugerencia salta las ya practicadas", () => {
  const sesion = new SesionDePractica(lista, 3);
  practicar(sesion, "HOLA", "HOLA", "COMER", "PERRO");
  practicar(sesion, "HOLA", "COMER", "HOLA", "PERRO");
  practicar(sesion, "GRACIAS", "COMER", "PERRO", "HOLA");
  assert.deepEqual(sesion.progreso, { practicadas: 2, meta: 3, intentos: 3, aciertos: 1, enTop3: 2 });
  assert.equal(sesion.sugerir().glosa, "COMER");
});

test("deshacer quita el último intento y lo devuelve", () => {
  const sesion = new SesionDePractica(lista);
  const intento = practicar(sesion, "HOLA", "HOLA");
  intento.ejemplo = { marca: 1 };
  assert.equal(sesion.deshacer(), intento);
  assert.equal(sesion.progreso.practicadas, 0);
  assert.equal(sesion.fase, "mirar");
  assert.equal(sesion.deshacer(), null);
});

test("no se puede elegir una palabra que no está en la lista", () => {
  assert.throws(() => new SesionDePractica(lista).elegir("VOLAR"));
});

test("el texto de progreso dice cuánto falta y cuánto aprendió la red", () => {
  const vacio = textoDeProgreso({ practicadas: 0, meta: 10, intentos: 0, aciertos: 0, enTop3: 0 }, 0);
  assert.equal(vacio.avance, "0 de 10 palabras practicadas; la red todavía no ha aprendido de ti.");
  assert.equal(vacio.medida, "");
  const algo = textoDeProgreso({ practicadas: 3, meta: 10, intentos: 4, aciertos: 1, enTop3: 2 }, 4);
  assert.equal(algo.avance, "3 de 10 palabras practicadas; la red ya se adaptó a ti con 4 señas tuyas.");
  assert.match(algo.medida, /1 de 4 intentos/);
});
