// N18 (ronda 4) · Lo que la integrante revisa a ojo en la ronda 3, medido sin navegador en lo que de verdad se dibuja (la
// línea de la página: reposo → transición → glosa → regreso, a 60 cuadros por segundo), para cualquier versión del avatar
// (avatar_sin_navegador.mjs: así se comparan dos versiones; las medidas no usan web/limites.js ni web/colision.js de la
// versión medida):
//
//   - Forma de los dedos que «va y regresa» a media seña: en los cuadros del clip, la forma dibujada (lo doblado de cada
//     dedo: la suma de sus tres ángulos entre huesos, mano_medidas.angulosDedos) se aparta más de VA grados de la de un
//     instante y vuelve a menos de REGRESA grados de ella en VENTANA_FORMA segundos o menos (LIMPIAR perdía la L a la mitad
//     y la recuperaba). Lo mismo en los datos (los cuadros en que la mano se vio), para comparar. Y el cambio «sostenido»:
//     la forma del último 20 % del clip contra la del primer 20 % (las señas que sí cambian de forma: debe quedar como en
//     los datos).
//   - Volteos de la mano: en el clip, en VENTANA_VOLTEO segundos, lo que la mano dibujada gira de ida y vuelta (el camino
//     que recorre su orientación menos lo que queda girada al final). Un volteo es más de VOLTEO grados (al menos la mitad
//     de ida y la mitad de vuelta).
//   - Brincos (como revision/brincos.mjs de la Parte 3): un paso de un cuadro de más de 12 mm o 12° y 3 veces mayor que sus
//     vecinos, en toda la línea.
//   - Desviación respecto al clip: lo más que la muñeca dibujada se aparta de la del clip (con lo que mueve la tabla para
//     señalar), por brazo, en los cuadros del clip.
//   - Contacto entre las manos (o una mano y el otro antebrazo): las piezas puestas donde las pide el clip (con la mano del
//     tamaño del avatar) contra lo dibujado. «Se tocan en el clip»: hundidas; «casi»: separadas a CASI o menos. Cuenta en
//     cuántos de esos cuadros lo dibujado queda tocando (a TOCA o menos, sin hundirse más de TOCA). Y «pegadas de más»:
//     cuadros en que en el clip están a más de LEJOS y lo dibujado las deja tocando; «pegadas cerca» (revisión de la ronda 4):
//     en el clip están a CERCA[0]–CERCA[1] sin tocarse y lo dibujado las deja tocando (lo que la regla que acerca pega de más).
//   - Forma que no sigue a los datos (revisión de la ronda 4): por brazo, el tramo más largo en que la forma dibujada se aparta
//     más de VA grados de la de los datos en los cuadros confiables (confianza de los dedos de 0.5 o más, y la mano vista; los
//     poco confiables de en medio no lo cortan). Una forma real que se borra sale aquí; también una lectura mala que se arregla
//     a propósito (LIMPIAR), así que es una lista para revisar a ojo.
//
// Uso (desde estudiantes/lsm_manos):
//   node herramientas/medir_forma.mjs <carpeta con web/> <animaciones.json> <salida.json> [GLOSA ...]
//   (con OPCIONES="formaEstable=false,..." se apaga algo de la versión medida)
import { readFileSync, writeFileSync } from "node:fs";
import { cargarAvatar, dibujarLinea } from "./avatar_sin_navegador.mjs";
import { angulosDedos, anguloEntreMarcos } from "./mano_medidas.mjs";
import * as K from "../web/colision.js";
import { anatomizar, marcoMano, medio, norma, restar, sumar } from "../web/cinematica.js";

export const VA = 60; // grados de lo doblado de un dedo: se apartó de la forma
export const REGRESA = 25; // grados: volvió a ella
export const VENTANA_FORMA = 1.2; // s
export const VENTANA_VOLTEO = 0.4; // s
export const VOLTEO = 60; // grados de ida y vuelta
const UMBRAL_BRINCO = { muneca: 0.012, codo: 0.012, mano: 12 };
export const TOCA = 0.003; // m
export const CASI = 0.015; // m
export const LEJOS = 0.03; // m
export const CERCA = [0.005, 0.02]; // m
export const TRAMO_FORMA = 0.3; // s: desde aquí, un tramo en que la forma no sigue a los datos se lista

/** Lo doblado de cada dedo (pulgar a meñique, grados): la suma de sus tres ángulos entre huesos. */
export function dobladoDeDedos(puntos) {
  const a = angulosDedos(puntos);
  return [0, 1, 2, 3, 4].map((d) => a[3 * d] + a[3 * d + 1] + a[3 * d + 2]);
}
const distanciaForma = (a, b) => Math.max(...a.map((v, k) => Math.abs(v - b[k])));

/**
 * Las veces que la forma (`formas[k]`, lo doblado de cada dedo, o null) va y regresa: desde un instante t1, en `ventana`
 * cuadros o menos se aparta más de VA y vuelve a menos de REGRESA. Devuelve {veces, max} (max: lo más que se apartó en una
 * de esas veces, grados). Las veces no se enciman (después de una, se busca desde que regresó).
 */
export function vaYRegresa(formas, ventana) {
  let [veces, max] = [0, 0];
  for (let i = 0; i < formas.length; i++) {
    if (!formas[i]) continue;
    let lejos = 0;
    let regreso = -1;
    for (let j = i + 1; j < formas.length && j - i <= ventana; j++) {
      if (!formas[j]) continue;
      const d = distanciaForma(formas[i], formas[j]);
      if (d > VA) lejos = Math.max(lejos, d);
      else if (lejos > 0 && d < REGRESA) { regreso = j; break; }
    }
    if (regreso >= 0) { veces++; max = Math.max(max, lejos); i = regreso - 1; }
  }
  return { veces, max: +max.toFixed(0) };
}

/** La forma mediana (por dedo) de una lista de formas (null se ignora). */
function mediana(formas) {
  const xs = formas.filter(Boolean);
  if (!xs.length) return null;
  return xs[0].map((_, k) => { const o = xs.map((x) => x[k]).sort((a, b) => a - b); return o[Math.floor(o.length / 2)]; });
}

/** El cambio de forma del primer 20 % del clip al último 20 % (grados), o null. */
export function cambioSostenido(formas) {
  const n = formas.length;
  const q = Math.max(1, Math.round(0.2 * n));
  const [a, b] = [mediana(formas.slice(0, q)), mediana(formas.slice(n - q))];
  return a && b ? +distanciaForma(a, b).toFixed(0) : null;
}

/** Lo más que la mano gira de ida y vuelta en `ventana` cuadros (marcos [x, y, z] o null): camino − neto, grados. */
export function idaYVuelta(marcos, ventana) {
  let max = 0;
  let veces = 0;
  let hasta = -1;
  for (let i = 0; i + ventana < marcos.length; i++) {
    let camino = 0;
    let ok = true;
    for (let j = i + 1; j <= i + ventana; j++) {
      if (!marcos[j] || !marcos[j - 1]) { ok = false; break; }
      camino += anguloEntreMarcos(marcos[j - 1], marcos[j]);
    }
    if (!ok) continue;
    const z = camino - anguloEntreMarcos(marcos[i], marcos[i + ventana]);
    max = Math.max(max, z);
    if (z > VOLTEO && i > hasta) { veces++; hasta = i + ventana; }
  }
  return { veces, max: +max.toFixed(0) };
}

async function main() {
  const [raiz, rutaDatos, rutaSalida, ...solo] = process.argv.slice(2);
  const datos = JSON.parse(readFileSync(rutaDatos, "utf8"));
  const A = await cargarAvatar(raiz);
  // OPCIONES="formaEstable=false,acercar=false" cambia las opciones (OPCIONES_MANO u OPCIONES_CRUCES) de la versión medida
  for (const par of (process.env.OPCIONES ?? "").split(",").filter(Boolean)) {
    const [k, v] = par.split("=");
    (k in (A.L.OPCIONES_MANO ?? {}) ? A.L.OPCIONES_MANO : A.X.OPCIONES_CRUCES)[k] = v === "true";
  }
  const av = A.M.crear(datos);
  const esq = av.esqueleto;
  const brazos = Object.values(esq.brazos); // [izq, der]
  const PALMA = A.M.PALMA_AVATAR;
  const RADIO_MUNECA = A.K.BRAZO?.muneca ?? (A.K.BRAZO?.antebrazo ?? 0.041) * (A.K.FINO ?? 0.88);
  const fps = datos.fps;
  const glosas = solo.length ? solo : Object.keys(datos.glosas);
  const piezasDe = (pose, lados, manos) => {
    const p = (mp) => esq.p(pose, mp);
    const hombros = medio(p(11), p(12));
    const k = norma(restar(p(11), p(12))) / 0.36;
    return brazos.map((br, i) => ({
      ...K.piezasDelBrazo({ hombro: pose.cuerpo[br.hombro], hombros, codo: lados[i].codo, muneca: lados[i].muneca, k, radioMuneca: RADIO_MUNECA }),
      mano: manos[i] ? K.piezaDeMano(manos[i], i === 0, PALMA, 0.06) : null,
    }));
  };
  // la separación (m; negativa si se hunden) entre las manos, o entre una mano y el otro antebrazo: la más cercana
  const separacion = (pz) => {
    const pares = [[pz[0].mano, pz[1].mano], [pz[0].mano, pz[1].antebrazo], [pz[0].antebrazo, pz[1].mano]].filter(([a, b]) => a && b);
    return pares.length ? Math.min(...pares.map(([a, b]) => -K.profundidadPiezas(a, b))) : Infinity;
  };
  const salida = {};
  for (const g of glosas) {
    av.fijarVisible(av.reposo.pose);
    const linea = av.construirLinea([{ tipo: "glosa", glosa: g }]);
    for (const s of linea) s.preparar?.();
    const clip = av.clips.get(g);
    const crudo = datos.glosas[g].cuadros;
    const n = crudo.length;
    const formas = [[], []];
    const marcos = [[], []];
    const desv = [0, 0];
    const contacto = { tocan: 0, tocan_ok: 0, casi: 0, casi_ok: 0, pegadas_de_mas: 0, lejos: 0, cerca: 0, pegadas_cerca: 0 };
    const pasos = [{ muneca: [], codo: [], mano: [] }, { muneca: [], codo: [], mano: [] }];
    const fases = [];
    let previo = null;
    dibujarLinea(A.M, esq, linea, ({ pose, indice, en, brazos: dib }) => {
      fases.push(Math.min(indice, 2));
      dib.forEach((b, i) => {
        const p = previo?.[i];
        const ok = b.mano && p?.mano;
        pasos[i].muneca.push(ok ? norma(restar(b.muneca, p.muneca)) : 0);
        pasos[i].codo.push(ok ? norma(restar(b.codo, p.codo)) : 0);
        pasos[i].mano.push(ok ? anguloEntreMarcos(marcoMano(p.mano.puntos), marcoMano(b.mano.puntos)) : 0);
      });
      previo = dib;
      if (indice !== 1) return;
      dib.forEach((b, i) => marcos[i].push(b.mano ? marcoMano(b.mano.puntos) : null));
      if (Math.abs(en * fps - Math.round(en * fps)) > 1e-6) return;
      const f = Math.round(en * fps);
      if (f >= n) return;
      dib.forEach((b, i) => { formas[i][f] = b.mano ? dobladoDeDedos(b.mano.puntos) : null; });
      const c = clip[f];
      brazos.forEach((br, i) => {
        const d = c.desplazamientos?.[br.mano] ?? [0, 0, 0];
        desv[i] = Math.max(desv[i], norma(restar(dib[i].muneca, sumar(c.cuerpo[br.muneca], d))));
      });
      // el contacto en el clip: las piezas donde las pide el clip (con lo que mueve la tabla), la mano del tamaño del avatar
      const lados = brazos.map((br) => {
        const d = c.desplazamientos?.[br.mano] ?? [0, 0, 0];
        return { codo: c.cuerpo[br.codo], muneca: sumar(c.cuerpo[br.muneca], d) };
      });
      const manos = brazos.map((br, i) => {
        const m = c.manos[br.mano];
        if (!m) return null;
        const d = c.desplazamientos?.[br.mano] ?? [0, 0, 0];
        return anatomizar(m.map((q) => sumar(q, d)), { derecha: i === 1, palma: PALMA });
      });
      const enClip = separacion(piezasDe(c, lados, manos));
      const dibujado = separacion(piezasDe(pose, dib, dib.map((b) => b.mano)));
      const tocando = dibujado <= TOCA && dibujado >= -TOCA;
      if (enClip < 0) { contacto.tocan++; if (tocando) contacto.tocan_ok++; } else if (enClip <= CASI) { contacto.casi++; if (tocando) contacto.casi_ok++; } else if (enClip > LEJOS) {
        contacto.lejos++;
        if (dibujado <= TOCA) contacto.pegadas_de_mas++;
      }
      if (enClip >= CERCA[0] && enClip <= CERCA[1]) { contacto.cerca++; if (tocando) contacto.pegadas_cerca++; }
    }, { fps: 60 });
    // los datos: la forma de los cuadros en que la mano se vio y su orientación (módulo nada: es lo que dio MediaPipe)
    const formasDatos = brazos.map((br) => crudo.map((c) => (c.manos[br.mano] ? dobladoDeDedos(c.manos[br.mano]) : null)));
    // el tramo más largo en que lo dibujado no sigue a los datos confiables (s), con dónde empieza
    const noSigue = brazos.map((br, i) => {
      const conf = clip.confianzaDedos?.[br.mano] ?? null;
      let [mejor, desde, inicio, ultimo] = [0, -1, -1, -1];
      for (let f = 0; f < n; f++) {
        const confiable = formasDatos[i][f] && formas[i][f] && (!conf || conf[f] >= 0.5);
        if (!confiable) continue;
        if (distanciaForma(formas[i][f], formasDatos[i][f]) > VA) {
          if (inicio < 0) inicio = f;
          ultimo = f;
          if ((ultimo - inicio + 1) / fps > mejor) [mejor, desde] = [(ultimo - inicio + 1) / fps, inicio];
        } else inicio = -1;
      }
      return { s: +mejor.toFixed(2), desde: desde >= 0 ? +(desde / fps).toFixed(2) : null };
    });
    const brincos = [];
    for (const i of [0, 1]) {
      for (const que of ["muneca", "codo", "mano"]) {
        const s = pasos[i][que];
        for (let j = 1; j + 1 < s.length; j++) {
          const vecino = Math.max(s[j - 1], s[j + 1], 1e-9);
          if (s[j] > UMBRAL_BRINCO[que] && s[j] >= 3 * vecino) brincos.push({ brazo: i ? "der" : "izq", que, fase: fases[j], paso: +(que === "mano" ? s[j] : 1000 * s[j]).toFixed(1) });
        }
      }
    }
    const ventanaF = Math.round(VENTANA_FORMA * fps);
    const ventanaV = Math.round(VENTANA_VOLTEO * 60);
    salida[g] = {
      origen: datos.glosas[g].origen ?? null,
      forma: [0, 1].map((i) => ({ dibujado: vaYRegresa(formas[i], ventanaF), datos: vaYRegresa(formasDatos[i], ventanaF), sostenido: cambioSostenido(formas[i]), sostenido_datos: cambioSostenido(formasDatos[i]), no_sigue: noSigue[i] })),
      volteos: [0, 1].map((i) => idaYVuelta(marcos[i], ventanaV)),
      desviacion_mm: desv.map((x) => +(1000 * x).toFixed(0)),
      contacto,
      brincos,
    };
  }
  const vals = Object.entries(salida);
  const brazosCon = (pred) => vals.reduce((t, [, v]) => t + [0, 1].filter((i) => pred(v, i)).length, 0);
  const resumen = {
    glosas: vals.length,
    forma: {
      brazos_va_y_regresa_dibujado: brazosCon((v, i) => v.forma[i].dibujado.veces > 0),
      veces_dibujado: vals.reduce((t, [, v]) => t + v.forma[0].dibujado.veces + v.forma[1].dibujado.veces, 0),
      brazos_va_y_regresa_datos: brazosCon((v, i) => v.forma[i].datos.veces > 0),
      glosas_va_y_regresa_dibujado: vals.filter(([, v]) => v.forma.some((x) => x.dibujado.veces > 0)).map(([g]) => g),
      // las que sí cambian de forma en los datos (más de VA del principio al final): ¿lo dibujado también?
      brazos_cambio_sostenido_datos: brazosCon((v, i) => v.forma[i].sostenido_datos > VA),
      ...(() => {
        const sost = vals.flatMap(([g, v]) => [0, 1].filter((i) => v.forma[i].sostenido_datos > VA).map((i) => ({ g, i, dib: v.forma[i].sostenido, dat: v.forma[i].sostenido_datos })));
        return { brazos_cambio_sostenido_conservado: sost.filter((x) => x.dib > VA).length, cambio_sostenido_perdido: sost.filter((x) => !(x.dib > VA)).map((x) => `${x.g} ${x.i ? "der" : "izq"} ${x.dib}/${x.dat}`) };
      })(),
    },
    volteos: {
      brazos_con_volteo: brazosCon((v, i) => v.volteos[i].veces > 0),
      peores: vals.flatMap(([g, v]) => [0, 1].map((i) => [g, i, v.volteos[i].max])).sort((a, b) => b[2] - a[2]).slice(0, 10).map(([g, i, m]) => `${g} ${i ? "der" : "izq"} ${m}`),
    },
    brincos: { glosas: vals.filter(([, v]) => v.brincos.length).length, lista: vals.filter(([, v]) => v.brincos.length).map(([g, v]) => `${g} ${v.brincos.map((b) => `${b.brazo}:${b.que}:${b.paso}@${b.fase}`).join(",")}`) },
    contacto: Object.fromEntries(["tocan", "tocan_ok", "casi", "casi_ok", "lejos", "pegadas_de_mas", "cerca", "pegadas_cerca"].map((k) => [k, vals.reduce((t, [, v]) => t + (v.contacto[k] ?? 0), 0)])),
    no_sigue: {
      brazos: brazosCon((v, i) => v.forma[i].no_sigue.s >= TRAMO_FORMA - 1e-9),
      lista: vals.flatMap(([g, v]) => [0, 1].filter((i) => v.forma[i].no_sigue.s >= TRAMO_FORMA - 1e-9).map((i) => `${g} ${i ? "der" : "izq"} ${v.forma[i].no_sigue.s} s desde ${v.forma[i].no_sigue.desde}`)),
    },
    desviacion: { glosas_mas_100mm: vals.filter(([, v]) => Math.max(...v.desviacion_mm) > 100).length },
  };
  writeFileSync(rutaSalida, JSON.stringify({ resumen, glosas: salida }, null, 1));
  console.log(JSON.stringify(resumen, null, 1));
}

if (import.meta.url === `file://${process.argv[1]}`) await main();
