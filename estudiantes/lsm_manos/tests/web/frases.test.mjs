// N9: 40 frases cotidianas → glosas esperadas (voz → señas), con el vocabulario real de la página.
// Correr: node --test tests/web/
//
// Lo esperado está en fixtures/frases_voz_desarrollo_esperado.json (MAYÚSCULAS = la glosa que corresponde al
// sentido de la palabra; «palabra?» = no hay seña y se deletrea), para que herramientas/cobertura_voz.mjs mida
// con la misma tabla. Las frases son las de desarrollo de fixtures/frases_voz.json (fijadas antes de mirar el
// vocabulario). Las 20 reservadas NO se prueban aquí: solo las mide herramientas/cobertura_voz.mjs, para que la
// cifra que se reporta no salga de frases con las que se corrigió el código.

import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import { crearDiccionario, lematizar, textoAGlosas } from "../../web/texto_a_glosas.js";

const vocabulario = JSON.parse(readFileSync(new URL("../../web/vocabulario.json", import.meta.url)));
const fijadas = JSON.parse(readFileSync(new URL("./fixtures/frases_voz.json", import.meta.url)));
const diccionario = crearDiccionario(vocabulario);
const glosas = (texto, opciones) => textoAGlosas(texto, diccionario, opciones).map((t) => t.glosa ?? `${t.texto}?`);

const ESPERADO = JSON.parse(readFileSync(new URL("./fixtures/frases_voz_desarrollo_esperado.json", import.meta.url))).esperado;

// Errores que se quedan: la palabra está en el vocabulario, pero con otro sentido. Palabra por palabra no se
// pueden resolver (haría falta ver la frase entera). Si un cambio los arregla, esta prueba avisa.
const CONOCIDOS = {
  "Estoy muy cansado, quiero dormir.": ["ESTAR muy? CANSADO AMAR DORMIR", "«quiero» de desear sale AMAR (el de cariño)"],
  "Hace mucho calor hoy.": ["HACER mucho? CALOR hoy?", "«hace calor» es el clima, no HACER"],
};

test("las 40 frases son las fijadas antes de mirar el vocabulario", () => {
  assert.deepEqual(Object.keys(ESPERADO), fijadas.desarrollo);
});

for (const [frase, esperado] of Object.entries(ESPERADO)) {
  test(`frase: ${frase}`, () => {
    const conocido = CONOCIDOS[frase];
    assert.equal(glosas(frase).join(" "), conocido ? conocido[0] : esperado.join(" "), conocido?.[1]);
  });
}

test("los tres huecos de lematización que se corrigieron (antes se deletreaban)", () => {
  // 1. plurales, también el posesivo «mis/tus»
  assert.deepEqual(glosas("mis papás y tus tíos"), ["YO", "PAPA", "TU", "TIO"]);
  assert.deepEqual(glosas("mis papás y tus tíos", { lematizar: false }), ["mis?", "papás?", "tus?", "tíos?"]);
  // 2. verbos conjugados, con el cambio de raíz del presente
  assert.deepEqual(glosas("comimos, juegan, duermen, cierran, construyen, lloró"),
    ["COMER", "JUGAR", "DORMIR", "CERRAR", "CONSTRUIR", "LLORAR"]);
  // 3. pronombre pegado al infinitivo o al gerundio
  assert.deepEqual(glosas("ayudarte ayudándome"), ["AYUDAR", "AYUDAR"]);
  // y el token recuerda la forma base, para mostrarla
  assert.deepEqual(textoAGlosas("comimos", diccionario)[0], { tipo: "glosa", glosa: "COMER", texto: "comimos", lema: "comer" });
});

test("las palabras funcionales comunes no se vuelven glosa", () => {
  const funcionales = `para pero sobre entre contra hasta desde durante mientras nada cada toda todo otra otro mismo
    esta este esto estas estos esa ese eso esos aquel aquella aquello ello nos les más menos tras pues entonces
    con por sin según hacia ante cuando donde aunque sino porque muy mucho poco tan también nunca siempre ya
    aquí ahí allí hoy ahora luego antes después casi solo así uno dos tres algo alguno nuestro su sus`.split(/\s+/);
  for (const palabra of funcionales) {
    const token = textoAGlosas(palabra, diccionario)[0];
    // «esta(s)» → ESTAR es un hueco de antes de N9, que no se tocó: la búsqueda sin acentos (para quien escribe
    // «esta» por «está») lo confunde con el demostrativo. La voz del navegador sí pone el acento.
    const permitida = { aquí: "AQUI", esta: "ESTAR", estas: "ESTAR" }[palabra];
    if (token?.tipo === "glosa") assert.equal(token.glosa, permitida, `«${palabra}» salió ${token.glosa}`);
    assert.equal(lematizar(palabra, diccionario), null, `«${palabra}» no debe lematizarse`);
  }
});

test("lo que ya estaba en el vocabulario gana a la lematización", () => {
  assert.deepEqual(glosas("cocina"), ["COCINA"]); // el sustantivo del vocabulario, no COCINAR
  assert.deepEqual(glosas("calle"), ["calle?"]); // «calle» no es «callé»: CALLAR solo con el acento
  assert.deepEqual(glosas("callé"), ["CALLAR"]);
  assert.deepEqual(glosas("estados"), ["estados?"]); // el participio plural no se lematiza
});

test("resultados/cobertura_voz.json está al día con el código (si cambias texto_a_glosas, vuelve a correr el script)", () => {
  const r = JSON.parse(readFileSync(new URL("../../resultados/cobertura_voz.json", import.meta.url)));
  for (const conjunto of ["desarrollo", "reservadas"]) {
    for (const [version, opciones] of [["antes", { lematizar: false }], ["despues", {}]]) {
      const salidas = r[conjunto][version].salidas;
      assert.deepEqual(Object.keys(salidas), fijadas[conjunto]);
      for (const [frase, sale] of Object.entries(salidas)) assert.equal(glosas(frase, opciones).join(" "), sale, frase);
    }
  }
});
