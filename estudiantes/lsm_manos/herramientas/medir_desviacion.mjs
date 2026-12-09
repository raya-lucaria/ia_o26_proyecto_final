// N18 · ¿La regla del cuerpo cambia la seña? Cuánto se aparta lo dibujado del clip, en los cuadros del clip, separando
// por BRAZO los cuadros en que ese brazo choca en el clip, los que están cerca de un choque y los que no. Sirve para
// cualquier versión del avatar (avatar_sin_navegador).
//
// - El clip: la pose preparada de cada cuadro (suavizada, con lo que mueve la tabla para señalar), con la muñeca de los
//   datos y la mano de los datos.
// - «Con choque» (por brazo): si ese brazo del clip, dibujado SIN la regla (esta carpeta con OPCIONES_CRUCES.soloLargos:
//   largos fijos y el codo del plan, nada más; sin la regla al dibujar), entra más de 0 mm en el cuerpo o en el otro
//   brazo; `hondo`: cuánto. «Cerca»: sin choque, pero a 0.2 s o menos de un cuadro con choque de ese brazo. «Lejos»: lo
//   demás. Se decide una vez, con esta versión, y vale para todas las que se comparan.
// - Desviación, en cada brazo y cuadro: la muñeca dibujada contra la del clip (mm, relativa al cuerpo: el cuerpo es el
//   mismo en todas) y la dirección de la muñeca a la punta del índice, dibujada contra la del clip (grados: la mano del
//   avatar es de otro tamaño que la de los datos, así que se compara la dirección).
// - Con choque, además, cuántos brazos-cuadro mueven la muñeca más de 2 veces lo hondo más 3 cm (más de lo que hace falta).
//
import { readFileSync, writeFileSync } from "node:fs";
import { cargarAvatar, dibujarLinea } from "./avatar_sin_navegador.mjs";
import * as K from "../web/colision.js";
import { medio, norma, punto, restar, sumar, unitario } from "../web/cinematica.js";
import { marcoCabeza } from "../web/senalar.js";

const [rutaDatos, rutaSalida, ...raices] = process.argv.slice(2);
const datos = JSON.parse(readFileSync(rutaDatos, "utf8"));
const fps = datos.fps;
const AQUI = new URL("..", import.meta.url).pathname;
const N = ["brazo", "antebrazo", "mano"];
const G = 180 / Math.PI;

/** Lo dibujado en la fase del clip, a los cuadros del clip: por cuadro, por brazo {muneca, punta} y la pose. */
function dibujarClips(A, av, glosas, alCuadro) {
  for (const g of glosas) {
    av.fijarVisible(av.reposo.pose);
    const linea = av.construirLinea([{ tipo: "glosa", glosa: g }]);
    // (a 60 cuadros/s, y solo los cuadros que caen justo en un cuadro del clip: la transición de entrada dura 0.25 s)
    dibujarLinea(A.M, av.esqueleto, linea, ({ pose, indice, en, brazos }) => {
      if (indice !== 1 || Math.abs(en * fps - Math.round(en * fps)) > 1e-6) return;
      alCuadro(g, Math.round(en * fps), pose, brazos);
    }, { fps: 60 });
  }
}

// 1. Qué cuadros chocan en el clip (con esta carpeta, sin la regla).
const glosas = Object.keys(datos.glosas);
const A0 = await cargarAvatar(AQUI);
A0.X.OPCIONES_CRUCES.soloLargos = true;
A0.X.OPCIONES_CRUCES.alDibujar = false; // (tampoco la regla al dibujar: el clip tal cual)
const av0 = A0.M.crear(datos);
const choca = {};
const clipDe = {};
dibujarClips(A0, av0, glosas, (g, f, pose, brazos) => {
  const p = (mp) => av0.esqueleto.p(pose, mp);
  const hombros = medio(p(11), p(12));
  const k = norma(restar(p(11), p(12))) / 0.36;
  const pz = Object.values(av0.esqueleto.brazos).map((br, i) => ({
    ...K.piezasDelBrazo({ hombro: pose.cuerpo[br.hombro], hombros, codo: brazos[i].codo, muneca: brazos[i].muneca, k }),
    mano: brazos[i].mano ? K.piezaDeMano(brazos[i].mano, i === 0, A0.M.PALMA_AVATAR, 0.06) : null,
  }));
  const fijo = K.cuerpoFijo(p, marcoCabeza(p), true);
  let entre = -Infinity;
  for (const a of N) for (const b of N) if (pz[0][a] && pz[1][b]) entre = Math.max(entre, K.profundidadPiezas(pz[0][a], pz[1][b]));
  const hondo = [0, 1].map((i) => {
    let max = entre;
    for (const a of N) {
      for (const fi of ["torso", "pantalon", "cuello", "cabeza"]) {
        const x = a === "brazo" && fi === "torso" ? pz[i].brazoBajo : pz[i][a];
        if (x) max = Math.max(max, K.profundidadEnSdf(x, fijo[fi]));
      }
    }
    return max;
  });
  (choca[g] ??= [])[f] = hondo;
});
const fpsDe = (g) => datos.fps;
/** Por glosa, cuadro y brazo: "con", "cerca" o "lejos". */
const tipoDe = (g, f, i) => {
  const c = choca[g] ?? [];
  if (c[f]?.[i] > 0) return "con";
  const v = Math.round(0.2 * fpsDe(g));
  for (let h = Math.max(0, f - v); h <= Math.min(c.length - 1, f + v); h++) if (c[h]?.[i] > 0) return "cerca";
  return "lejos";
};
// el clip de referencia: la muñeca (con la tabla) y la dirección muñeca → punta del índice de la mano de los datos
for (const g of glosas) {
  const clip = av0.clips.get(g);
  clipDe[g] = clip.map((c) => Object.values(av0.esqueleto.brazos).map((br) => {
    const d = c.desplazamientos?.[br.mano] ?? [0, 0, 0];
    const w = sumar(c.cuerpo[br.muneca], d);
    const mano = c.manos[br.mano];
    return { muneca: w, dir: mano ? unitario(restar(mano[8], mano[0])) : null };
  }));
}
A0.X.OPCIONES_CRUCES.soloLargos = false;
A0.X.OPCIONES_CRUCES.alDibujar = true;

// 2. Cada versión: la desviación por tipo de brazo-cuadro.
const resumen = (serie) => {
  const o = [...serie].sort((a, b) => a - b);
  const q = (p) => (o.length ? o[Math.floor(p * (o.length - 1))] : null);
  return { n: o.length, mediana: q(0.5), p95: q(0.95), max: o.length ? o.at(-1) : null, fraccion_mas_1mm: +(o.filter((x) => x > 1).length / Math.max(1, o.length)).toFixed(4) };
};
const TIPOS = ["lejos", "cerca", "con"];
const salida = { brazos_cuadro: Object.fromEntries(TIPOS.map((t) => [t, 0])), versiones: {} };
for (const g of glosas) (choca[g] ?? []).forEach((_, f) => [0, 1].forEach((i) => { if (clipDe[g][f]?.[i]?.dir) salida.brazos_cuadro[tipoDe(g, f, i)]++; }));
for (const raiz of raices) {
  const A = await cargarAvatar(raiz);
  const av = A.M.crear(datos);
  const series = Object.fromEntries(TIPOS.map((t) => [t, { muneca: [], indice: [] }]));
  let deMas = 0;
  const porGlosa = {};
  dibujarClips(A, av, glosas, (g, f, pose, brazos) => {
    const ref = clipDe[g][f];
    if (!ref) return;
    brazos.forEach((b, i) => {
      if (!b.mano || !ref[i]?.dir) return;
      const tipo = tipoDe(g, f, i);
      const dw = 1000 * norma(restar(b.muneca, ref[i].muneca));
      const di = G * Math.acos(Math.max(-1, Math.min(1, punto(unitario(restar(b.mano.puntos[8], b.mano.puntos[0])), ref[i].dir))));
      series[tipo].muneca.push(dw);
      series[tipo].indice.push(di);
      if (tipo === "con" && dw > 2000 * choca[g][f][i] + 30) deMas++;
      const pg = (porGlosa[g] ??= Object.fromEntries(TIPOS.map((t) => [t, { muneca: 0, indice: 0, n: 0 }])))[tipo];
      pg.muneca = +Math.max(pg.muneca, dw).toFixed(1);
      pg.indice = +Math.max(pg.indice, di).toFixed(1);
      pg.n++;
    });
  });
  const redondear = (r) => Object.fromEntries(Object.entries(r).map(([k, v]) => [k, typeof v === "number" ? +v.toFixed(2) : v]));
  salida.versiones[raiz] = {
    ...Object.fromEntries(TIPOS.map((t) => [t, { muneca_mm: redondear(resumen(series[t].muneca)), indice_grados: redondear(resumen(series[t].indice)) }])),
    con_choque_de_mas: deMas,
    glosas_mas_20mm: Object.fromEntries(TIPOS.map((t) => [t, Object.values(porGlosa).filter((x) => x[t].muneca > 20).length])),
    glosas_mas_100mm: Object.fromEntries(TIPOS.map((t) => [t, Object.values(porGlosa).filter((x) => x[t].muneca > 100).length])),
    por_glosa: porGlosa,
  };
  const v = salida.versiones[raiz];
  console.log(raiz, JSON.stringify(Object.fromEntries(TIPOS.map((t) => [t, v[t].muneca_mm]))), "de más", deMas, "glosas >20 mm", JSON.stringify(v.glosas_mas_20mm), ">100 mm", JSON.stringify(v.glosas_mas_100mm));
}
writeFileSync(rutaSalida, JSON.stringify(salida, null, 1));
console.log("brazos-cuadro", JSON.stringify(salida.brazos_cuadro));
