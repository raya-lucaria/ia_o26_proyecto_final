import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const WEB = new URL("../../web/", import.meta.url);

/** Los módulos locales que el navegador descarga al abrir `entrada` (imports estáticos). */
function grafoDeModulos(entrada) {
  const vistos = new Set();
  const visitar = (nombre) => {
    if (vistos.has(nombre)) return;
    vistos.add(nombre);
    const fuente = readFileSync(new URL(nombre, WEB), "utf8");
    for (const [, ruta] of fuente.matchAll(/^\s*(?:import|export)\s[^;]*?from\s+"\.\/([^"]+)"/gms)) visitar(ruta);
  };
  visitar(entrada);
  return vistos;
}

test("el grabador y B6 usan la cámara sin cargar el traductor ni la red", () => {
  for (const entrada of ["grabar.js", "b6.js"]) {
    const grafo = grafoDeModulos(entrada);
    assert.ok(grafo.has("camara.js") && grafo.has("manos.js"));
    for (const sobra of ["en_vivo.js", "gru.js", "red.js", "adaptar.js", "practicar.js"]) {
      assert.ok(!grafo.has(sobra), `${entrada} no debería cargar ${sobra}`);
    }
  }
});

test("la página de señas carga el traductor y la búsqueda en recortes", () => {
  const grafo = grafoDeModulos("senas.js");
  for (const modulo of ["camara.js", "manos.js", "en_vivo.js", "gru.js", "practicar.js"]) {
    assert.ok(grafo.has(modulo), `senas.js debería cargar ${modulo}`);
  }
});
