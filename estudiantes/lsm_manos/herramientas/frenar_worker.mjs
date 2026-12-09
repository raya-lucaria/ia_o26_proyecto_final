// N18, Parte 8: frena el worker de una COPIA de web/ (no la de verdad) para medirla con herramientas/medir_telefono.mjs:
// Chrome frena el hilo principal con el protocolo de depuración, pero no un worker («Operation is only supported for
// pages, not workers»). Cada trabajo del worker (leer el JSON, armar la preparación, armar la línea de una frase, cada
// segmento o clip) termina con una espera activa de (N − 1) veces lo que tardó: así tarda N veces más, como en una CPU
// N veces más lenta. Lo que el worker manda durante ese trabajo se guarda y sale después de la espera, como saldría de
// una CPU lenta (la primera versión lo mandaba antes de esperar: los resultados llegaban a 1× y la primera seña salía
// demasiado pronto). Es aproximado: Chrome frena el hilo principal de otra forma.
//
// Uso: cp -R web /tmp/copia/web && node herramientas/frenar_worker.mjs /tmp/copia/web 4
import { readFileSync, writeFileSync } from "node:fs";
import { join, resolve } from "node:path";

const [carpeta, n] = process.argv.slice(2);
if (!carpeta || !(Number(n) >= 1)) throw new Error("uso: node herramientas/frenar_worker.mjs <copia de web/> <veces>");
if (resolve(carpeta) === resolve(new URL("../web", import.meta.url).pathname)) throw new Error("esta es la web/ de verdad: frena una copia");
const archivo = join(carpeta, "preparar_worker.js");
let s = readFileSync(archivo, "utf8");
if (s.includes("const FRENO =")) throw new Error(`${archivo} ya está frenado`);
const cambiar = (a, b) => {
  if (s.split(a).length !== 2) throw new Error(`preparar_worker.js cambió: no encuentro una sola vez «${a.trim().slice(0, 50)}»`);
  s = s.replace(a, b);
};
// frenar(f): corre f y luego espera (N − 1) veces lo que tardó; lo que se manda dentro sale al final
cambiar("async function leerJSON(", `const FRENO = ${Number(n)}; // (solo para medir: herramientas/frenar_worker.mjs)
let guardados = null;
function frenar(f) {
  const t0 = performance.now();
  const afuera = guardados === null;
  if (afuera) guardados = [];
  try {
    return f();
  } finally {
    if (afuera) {
      const fin = performance.now() + (FRENO - 1) * (performance.now() - t0);
      while (performance.now() < fin);
      const salen = guardados;
      guardados = null;
      for (const mandar of salen) mandar();
    }
  }
}

async function leerJSON(`);
cambiar("  return respuesta.json();", "  const texto = await respuesta.text();\n  return frenar(() => JSON.parse(texto));");
cambiar("export function atenderPedidos(enviar, { programar = (f) => setTimeout(f, 0), leer = leerJSON } = {}) {",
  `export function atenderPedidos(enviarSinFreno, { programar = (f) => setTimeout(f, 0), leer = leerJSON } = {}) {
  const enviar = (m) => (guardados ? guardados.push(() => enviarSinFreno(m)) : enviarSinFreno(m));`);
cambiar("    prep = crearPreparacion(datos);", "    prep = frenar(() => crearPreparacion(datos));");
cambiar("linea: prep.construirLinea(m.tokens),", "linea: frenar(() => prep.construirLinea(m.tokens)),");
cambiar("    programar(paso);", "    programar(() => frenar(paso));");
writeFileSync(archivo, s);
console.log(`${archivo}: el worker tarda ${n} veces más`);
