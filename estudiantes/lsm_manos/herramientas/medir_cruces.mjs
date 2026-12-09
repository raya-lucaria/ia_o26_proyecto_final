// N18 · Cuánto se atraviesan las piezas del avatar TAL COMO SE DIBUJAN, sin navegador (adaptado de la
// revisión del plan del avatar, diseno_avatar/cruces). Usa el avatar real de la carpeta que se le pase
// (avatar_sin_navegador.mjs: así se comparan dos versiones) con la línea de tiempo de la página
// (construirLinea: reposo → transición → glosa → regreso al reposo), a 60 cuadros por segundo, y mide con
// web/colision.js de ESTA carpeta (las medidas de cuerpo.js, con la distancia exacta a los elipsoides):
//   - brazo, antebrazo y mano izquierdos contra brazo, antebrazo y mano derechos (9 pares);
//   - cada una de esas 6 piezas contra el torso, el pantalón, el cuello y la cabeza (el brazo contra el
//     torso, solo su cuarto de abajo y el codo: el hombro se mete en el torso a propósito).
// Tocar sin hundirse no cuenta: profundidad ≤ 0. Por par y fase (transición, clip, regreso): profundidad
// máxima (mm) y cuadros con más de 2 y de 5 mm.
// Además:
//   - el largo dibujado del brazo y del antebrazo contra el fijo (0.28 y 0.25 m en los datos);
//   - «contacto conservado»: en los cuadros en que la mano toca la otra mano o el antebrazo ajeno en los
//     datos (las piezas puestas donde las pide la pose, con la muñeca de la tabla para señalar, sin otras
//     correcciones), si lo dibujado queda tocando (a 3 mm o menos) o se separó de más;
//   - la velocidad de la muñeca y del codo dibujados (que separar no meta brincos);
//   - el tiempo de carga: crear el avatar y preparar todos los clips (y la línea de cada glosa).
//
// Uso (desde estudiantes/lsm_manos):
//   node herramientas/medir_cruces.mjs <carpeta con web/> <animaciones.json> <salida.json> [GLOSA ...]
//   (con glosas, solo esas). FPS=30 dibuja a otros cuadros por segundo.
import { readFileSync, writeFileSync } from "node:fs";
import { performance } from "node:perf_hooks";
import { cargarAvatar, dibujarLinea } from "./avatar_sin_navegador.mjs";
import * as K from "../web/colision.js";
import { anatomizar, medio, norma, restar, sumar } from "../web/cinematica.js";
import { marcoCabeza } from "../web/senalar.js";

const [raiz, rutaDatos, rutaSalida, ...soloGlosas] = process.argv.slice(2);
const FPS = Number(process.env.FPS ?? 60);
const DT = 1 / FPS;
const datos = JSON.parse(readFileSync(rutaDatos, "utf8"));

const A = await cargarAvatar(raiz);
const PALMA = A.M.PALMA_AVATAR; // el largo de palma con que dibuja esa versión
// y su muñeca (desde la ronda 3 de N18, más delgada: BRAZO.muneca; antes, el antebrazo afinado con FINO)
const RADIO_MUNECA = A.K.BRAZO?.muneca ?? (A.K.BRAZO?.antebrazo ?? 0.041) * (A.K.FINO ?? 0.88);
let t0 = performance.now();
const avatar = A.M.crear(datos);
const tiempoCrear = (performance.now() - t0) / 1000;
const glosas = soloGlosas.length ? soloGlosas : Object.keys(datos.glosas);
// Preparar cada clip (la primera vez que se usa: clips.get) y armar su línea (construirLinea).
const porGlosaMs = {};
t0 = performance.now();
for (const g of Object.keys(datos.glosas)) {
  const t = performance.now();
  avatar.clips.get(g);
  porGlosaMs[g] = performance.now() - t;
}
const tiempoClips = (performance.now() - t0) / 1000;
const esq = avatar.esqueleto;
const brazos = Object.values(esq.brazos); // [izq, der]
// los largos fijos de cada brazo (desde N18; en una versión anterior, los del reposo)
const largosDe = (i) => avatar.esqueleto.largos?.[i ? "der" : "izq"] ?? { brazo: avatar.reposo.brazo, antebrazo: avatar.reposo.antebrazo };
const LARGOS = largosDe(1);

const NOMBRES = ["brazo", "antebrazo", "mano"];
const FIJOS = ["torso", "pantalon", "cuello", "cabeza"];
const PARES = [];
for (const a of NOMBRES) for (const b of NOMBRES) PARES.push(`${a}I-${b}D`);
for (const lado of ["I", "D"]) for (const a of NOMBRES) for (const f of FIJOS) PARES.push(`${a}${lado}-${f}`);
const GRUPOS = {
  entre_brazos: PARES.filter((p) => p.includes("I-") && p.endsWith("D")),
  antebrazo_antebrazo: ["antebrazoI-antebrazoD"],
  mano_antebrazo_ajeno: ["manoI-antebrazoD", "antebrazoI-manoD"],
  mano_mano: ["manoI-manoD"],
  contra_torso: PARES.filter((p) => p.endsWith("-torso")),
  mano_torso: ["manoI-torso", "manoD-torso"],
  brazo_o_antebrazo_torso: ["brazoI-torso", "brazoD-torso", "antebrazoI-torso", "antebrazoD-torso"],
  contra_cuello: PARES.filter((p) => p.endsWith("-cuello")),
  contra_cabeza: PARES.filter((p) => p.endsWith("-cabeza")),
  contra_pantalon: PARES.filter((p) => p.endsWith("-pantalon")),
  todo: PARES,
};
const CONTACTOS = ["manoI-manoD", "manoI-antebrazoD", "antebrazoI-manoD"]; // los que pueden ser parte de la seña

/** Las piezas de los dos brazos a partir de hombro, codo, muñeca y mano anatómica. */
function piezasDe(pose, ladosCodoMuneca, manos) {
  const p = (mp) => esq.p(pose, mp);
  const hombros = medio(p(11), p(12));
  const k = norma(restar(p(11), p(12))) / 0.36;
  return brazos.map((br, i) => {
    const { codo, muneca } = ladosCodoMuneca[i];
    const b = K.piezasDelBrazo({ hombro: pose.cuerpo[br.hombro], hombros, codo, muneca, k, radioMuneca: RADIO_MUNECA });
    return { ...b, mano: manos[i] ? K.piezaDeMano(manos[i], i === 0, PALMA, 0.06) : null };
  });
}

/** Profundidad (m) de cada par. */
function profundidades(lados, fijo) {
  const out = {};
  const [I, D] = lados;
  for (const a of NOMBRES) for (const b of NOMBRES) out[`${a}I-${b}D`] = I[a] && D[b] ? K.profundidadPiezas(I[a], D[b]) : -Infinity;
  ["I", "D"].forEach((lado, i) => {
    for (const a of NOMBRES) for (const f of FIJOS) {
      const pz = a === "brazo" && f === "torso" ? lados[i].brazoBajo : lados[i][a];
      out[`${a}${lado}-${f}`] = pz ? K.profundidadEnSdf(pz, fijo[f]) : -Infinity;
    }
  });
  return out;
}

/** Las piezas que pueden tocarse en la seña, puestas donde las pide la pose (sin las correcciones de N18). */
function contactosDeLosDatos(pose) {
  const lados = brazos.map((br, i) => {
    const d = pose.desplazamientos?.[br.mano] ?? [0, 0, 0];
    return { codo: pose.cuerpo[br.codo], muneca: sumar(pose.cuerpo[br.muneca], d) };
  });
  const manos = brazos.map((br, i) => {
    const m = pose.manos[br.mano];
    if (!m) return null;
    const d = pose.desplazamientos?.[br.mano] ?? [0, 0, 0];
    return anatomizar(m.map((q) => sumar(q, d)), { derecha: i === 1, palma: PALMA });
  });
  const pz = piezasDe(pose, lados, manos);
  return {
    "manoI-manoD": pz[0].mano && pz[1].mano ? K.profundidadPiezas(pz[0].mano, pz[1].mano) : -Infinity,
    "manoI-antebrazoD": pz[0].mano ? K.profundidadPiezas(pz[0].mano, pz[1].antebrazo) : -Infinity,
    "antebrazoI-manoD": pz[1].mano ? K.profundidadPiezas(pz[0].antebrazo, pz[1].mano) : -Infinity,
  };
}

const mm = (v) => +(1000 * v).toFixed(1);
const salida = {};
const tiemposLinea = [];
t0 = performance.now();
for (const glosa of glosas) {
  avatar.fijarVisible(avatar.reposo.pose);
  const tl = performance.now();
  const linea = avatar.construirLinea([{ tipo: "glosa", glosa }]);
  for (const s of linea) s.preparar?.(); // (desde la revisión de N18 la línea prepara cada segmento al dibujarlo)
  tiemposLinea.push(performance.now() - tl);
  const porPar = Object.fromEntries(PARES.map((p) => [p, { maxf: [0, 0, 0], n2f: [0, 0, 0], n5f: [0, 0, 0], peor: null }]));
  const cuadrosF = [0, 0, 0];
  const largos = { antebrazo: [[Infinity, 0], [Infinity, 0], [Infinity, 0]], brazo: [[Infinity, 0], [Infinity, 0], [Infinity, 0]] };
  const contacto = { cuadros: 0, conservados: 0, separados: 0, separacion_max_mm: 0 };
  const vel = { muneca: [0, 0, 0], codo: [0, 0, 0] };
  let previo = null;
  let k = 0;
  dibujarLinea(A.M, esq, linea, ({ pose, indice, brazos: dib }) => {
    const fase = Math.min(indice, 2);
    cuadrosF[fase]++;
    const p = (mp) => esq.p(pose, mp);
    const fijo = K.cuerpoFijo(p, marcoCabeza(p), true);
    const lados = piezasDe(pose, dib, dib.map((b) => b.mano));
    const prof = profundidades(lados, fijo);
    for (const par of PARES) {
      const d = prof[par];
      const r = porPar[par];
      if (d > r.maxf[fase]) { r.maxf[fase] = d; if (d >= Math.max(...r.maxf)) r.peor = { cuadro: k, fase }; }
      if (d > 0.002) r.n2f[fase]++;
      if (d > 0.005) r.n5f[fase]++;
    }
    brazos.forEach((br, i) => {
      const fa = norma(restar(dib[i].muneca, dib[i].codo)) / largosDe(i).antebrazo;
      const fb = norma(restar(dib[i].codo, pose.cuerpo[br.hombro])) / largosDe(i).brazo;
      largos.antebrazo[fase] = [Math.min(largos.antebrazo[fase][0], fa), Math.max(largos.antebrazo[fase][1], fa)];
      largos.brazo[fase] = [Math.min(largos.brazo[fase][0], fb), Math.max(largos.brazo[fase][1], fb)];
      if (previo) {
        vel.muneca[fase] = Math.max(vel.muneca[fase], norma(restar(dib[i].muneca, previo[i].muneca)) / DT);
        vel.codo[fase] = Math.max(vel.codo[fase], norma(restar(dib[i].codo, previo[i].codo)) / DT);
      }
    });
    if (indice === 1) {
      const datosC = contactosDeLosDatos(pose);
      const tocan = CONTACTOS.filter((par) => datosC[par] > 0);
      if (tocan.length) {
        contacto.cuadros++;
        const separacion = Math.min(...tocan.map((par) => -prof[par])); // lo que más se acerca de los pares que tocan en los datos
        if (separacion <= 0.003) contacto.conservados++;
        else { contacto.separados++; contacto.separacion_max_mm = Math.max(contacto.separacion_max_mm, mm(separacion)); }
      }
    }
    previo = dib.map((b) => ({ codo: b.codo, muneca: b.muneca }));
    k++;
  }, { fps: FPS });
  const pares = Object.fromEntries(PARES.map((par) => [par, { max_mm_por_fase: porPar[par].maxf.map(mm), n2_por_fase: porPar[par].n2f, n5_por_fase: porPar[par].n5f, peor: porPar[par].peor }]));
  const grupos = Object.fromEntries(Object.entries(GRUPOS).map(([gr, ps]) => [gr, { max_mm_por_fase: [0, 1, 2].map((f) => Math.max(...ps.map((par) => pares[par].max_mm_por_fase[f]))) }]));
  const r3 = (v) => +v.toFixed(3);
  salida[glosa] = {
    origen: datos.glosas[glosa].origen ?? null, cuadros_por_fase: cuadrosF,
    max_mm: Math.max(...PARES.map((par) => Math.max(...pares[par].max_mm_por_fase))),
    par_peor: PARES.reduce((a, b) => (Math.max(...pares[b].max_mm_por_fase) > Math.max(...pares[a].max_mm_por_fase) ? b : a)),
    grupos, pares,
    largo_antebrazo_por_fase: largos.antebrazo.map((x) => x.map(r3)), largo_brazo_por_fase: largos.brazo.map((x) => x.map(r3)),
    contacto, vel_muneca_por_fase: vel.muneca.map((v) => +v.toFixed(2)), vel_codo_por_fase: vel.codo.map((v) => +v.toFixed(2)),
    preparar_ms: +porGlosaMs[glosa].toFixed(1), linea_ms: +tiemposLinea.at(-1).toFixed(1),
  };
}

// ---------- Resumen ----------
const vals = Object.values(salida);
const cuenta = (pred) => vals.filter(pred).length;
const UMBRALES = { "2mm": 2, "3mm": 3, "5mm": 5 };
const resumenGrupos = Object.fromEntries(Object.keys(GRUPOS).map((gr) => {
  const x = (v, f) => v.grupos[gr].max_mm_por_fase[f];
  const fila = {};
  for (const [nombre, u] of Object.entries(UMBRALES)) {
    fila[`glosas_${nombre}_clip`] = cuenta((v) => x(v, 1) > u);
    fila[`glosas_${nombre}_transiciones`] = cuenta((v) => x(v, 0) > u || x(v, 2) > u);
    fila[`glosas_${nombre}_alguna_fase`] = cuenta((v) => Math.max(x(v, 0), x(v, 1), x(v, 2)) > u);
  }
  fila.max_mm_por_fase = [0, 1, 2].map((f) => Math.max(0, ...vals.map((v) => x(v, f))));
  fila.peores = Object.entries(salida).sort((a, b) => Math.max(...b[1].grupos[gr].max_mm_por_fase) - Math.max(...a[1].grupos[gr].max_mm_por_fase))
    .slice(0, 6).map(([g, v]) => `${g} ${Math.max(...v.grupos[gr].max_mm_por_fase)}`);
  return [gr, fila];
}));
const largoMin = (campo, f) => Math.min(...vals.map((v) => v[campo][f][0]));
const largoMax = (campo, f) => Math.max(...vals.map((v) => v[campo][f][1]));
const conContacto = vals.filter((v) => v.contacto.cuadros > 0);
const sumaC = (campo) => conContacto.reduce((s, v) => s + v.contacto[campo], 0);
const orden = (a) => [...a].sort((x, y) => x - y);
const q = (a, p) => (a.length ? orden(a)[Math.floor(p * (a.length - 1))] : null);
const preparar = Object.values(porGlosaMs);
const resumen = {
  glosas: vals.length, fps: FPS,
  glosas_con_algo_mas_de_2mm: cuenta((v) => v.max_mm > 2),
  glosas_con_algo_mas_de_3mm: cuenta((v) => v.max_mm > 3),
  glosas_con_algo_mas_de_5mm: cuenta((v) => v.max_mm > 5),
  max_mm: Math.max(...vals.map((v) => v.max_mm)),
  antebrazo_min_max_por_fase: [0, 1, 2].map((f) => [+largoMin("largo_antebrazo_por_fase", f).toFixed(3), +largoMax("largo_antebrazo_por_fase", f).toFixed(3)]),
  brazo_min_max_por_fase: [0, 1, 2].map((f) => [+largoMin("largo_brazo_por_fase", f).toFixed(3), +largoMax("largo_brazo_por_fase", f).toFixed(3)]),
  glosas_antebrazo_menos_60pct: cuenta((v) => Math.min(...v.largo_antebrazo_por_fase.map((x) => x[0])) < 0.6),
  glosas_antebrazo_fuera_2mm: cuenta((v) => v.largo_antebrazo_por_fase.some(([a, b]) => Math.abs(a - 1) * LARGOS.antebrazo > 0.002 || Math.abs(b - 1) * LARGOS.antebrazo > 0.002)),
  glosas_brazo_fuera_2mm: cuenta((v) => v.largo_brazo_por_fase.some(([a, b]) => Math.abs(a - 1) * LARGOS.brazo > 0.002 || Math.abs(b - 1) * LARGOS.brazo > 0.002)),
  contacto: {
    glosas_con_contacto_en_los_datos: conContacto.length, cuadros: sumaC("cuadros"), conservados: sumaC("conservados"), separados_de_mas: sumaC("separados"),
    fraccion_conservada: +(sumaC("conservados") / Math.max(1, sumaC("cuadros"))).toFixed(3),
    peores: conContacto.sort((a, b) => b.contacto.separados / b.contacto.cuadros - a.contacto.separados / a.contacto.cuadros).slice(0, 6)
      .map((v) => `${Object.keys(salida).find((g) => salida[g] === v)} ${v.contacto.conservados}/${v.contacto.cuadros} (sep. máx ${v.contacto.separacion_max_mm} mm)`),
  },
  glosas_muneca_mas_3ms_por_fase: [0, 1, 2].map((f) => cuenta((v) => v.vel_muneca_por_fase[f] > 3)),
  glosas_codo_mas_3ms_por_fase: [0, 1, 2].map((f) => cuenta((v) => v.vel_codo_por_fase[f] > 3)),
  tiempo: {
    crear_avatar_s: +tiempoCrear.toFixed(2), preparar_todos_los_clips_s: +tiempoClips.toFixed(2), carga_total_s: +(tiempoCrear + tiempoClips).toFixed(2),
    preparar_glosa_ms_mediana: +q(preparar, 0.5).toFixed(1), preparar_glosa_ms_max: +Math.max(...preparar).toFixed(1),
    linea_ms_mediana: +q(tiemposLinea, 0.5).toFixed(1), linea_ms_max: +Math.max(...tiemposLinea).toFixed(1),
    medir_s: +((performance.now() - t0) / 1000).toFixed(1),
  },
};
writeFileSync(rutaSalida, JSON.stringify({ resumen, grupos: resumenGrupos, glosas: salida }, null, 1));
console.log(JSON.stringify(resumen, null, 1));
for (const [gr, r] of Object.entries(resumenGrupos)) console.log(gr.padEnd(26), JSON.stringify(r));
