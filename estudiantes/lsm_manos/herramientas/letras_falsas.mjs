// ¿Cuántas señas de palabra dispararían el deletreo en vivo? Repite la regla de
// web/en_vivo.js (muñeca quieta y letra segura durante N cuadros seguidos) sobre sesiones de
// grabar.html, donde toda repetición es una palabra: cada letra que sale es falsa.
//
//   node herramientas/letras_falsas.mjs modelos/pesos.json resultados/letras_falsas_webcam.json \
//     $(ls datos/propios/*.json | grep -v sesion_p4_)
//
// Las sesiones p4 se dejan fuera: son la prueba final (B1).
import fs from "node:fs";
import { vectorEntrada } from "../web/features.js";
import { adelante } from "../web/red.js";
import { marcoEnVivo } from "../web/secuencias.js";

// La regla que tenía la página antes de la casilla «Deletrear» y las alternativas más estrictas.
const REGLAS = [[0.03, 8, 0.8], [0.03, 15, 0.8], [0.03, 8, 0.95], [0.02, 15, 0.95], [0.015, 20, 0.97]];
const CUADROS_DEL_MARCO = 90;

/** Por cuadro: velocidad de la muñeca derecha en anchos de hombro, letra más probable y su probabilidad. */
function cuadrosDeLetras(red, { cuadros, aspecto }) {
  let ultima = null;
  let centro = null;
  return cuadros.map((c, i) => {
    const marco = marcoEnVivo(cuadros.slice(Math.max(0, i - CUADROS_DEL_MARCO + 1), i + 1), aspecto, centro);
    centro = marco.hombros ?? centro;
    const mano = c.manos[1];
    if (!mano) {
      ultima = null;
      return null;
    }
    const muneca = [(mano[0][0] * aspecto) / marco.escala, mano[0][1] / marco.escala];
    const velocidad = ultima ? Math.hypot(muneca[0] - ultima[0], muneca[1] - ultima[1]) : Infinity;
    ultima = muneca;
    const x = vectorEntrada(mano, true, { aspecto, rotar: red.features.rotar, usarZ: red.features.usar_z });
    const { a } = adelante(red, x);
    const p = a[a.length - 1];
    const k = p.indexOf(Math.max(...p));
    return { velocidad, letra: red.letras[k], probabilidad: p[k] };
  });
}

function letrasQueSalen(cuadros, [quieta, seguidos, probabilidad]) {
  const salen = [];
  let actual = null;
  let n = 0;
  for (const c of cuadros) {
    if (!c || !(c.velocidad < quieta && c.probabilidad >= probabilidad)) {
      actual = null;
      n = 0;
      continue;
    }
    if (c.letra !== actual) {
      actual = c.letra;
      n = 0;
    }
    n += 1;
    if (n === seguidos) salen.push(c.letra);
  }
  return salen;
}

const [rutaPesos, salida, ...sesiones] = process.argv.slice(2);
if (sesiones.some((s) => s.includes("sesion_p4_"))) throw new Error("las sesiones p4 son la prueba final (B1)");
const red = JSON.parse(fs.readFileSync(rutaPesos));
const muestras = sesiones.flatMap((ruta) => {
  const sesion = JSON.parse(fs.readFileSync(ruta));
  return sesion.muestras.map((m) => ({ cuadros: m.cuadros, aspecto: sesion.aspecto }));
});
const porSena = muestras.map((m) => cuadrosDeLetras(red, m));
const reglas = REGLAS.map((regla) => {
  const letras = porSena.map((c) => letrasQueSalen(c, regla));
  const conLetras = letras.filter((l) => l.length).length;
  const [quieta, cuadros, probabilidad] = regla;
  return { quieta, cuadros, probabilidad, senas_con_letras: conLetras,
    fraccion: +(conLetras / letras.length).toFixed(3), letras_falsas: letras.flat().length };
});
const resultado = {
  que_mide: "señas de palabra de webcam que dispararían letras con la regla de deletreo de web/en_vivo.js",
  sesiones: sesiones.map((s) => s.split("/").pop()),
  senas: muestras.length,
  reglas,
};
fs.writeFileSync(salida, `${JSON.stringify(resultado, null, 2)}\n`);
console.log(reglas.map((r) => `${r.quieta}/${r.cuadros}/${r.probabilidad}: ${r.fraccion}`).join("\n"));
