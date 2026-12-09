// N18 · Mide la mano tal como la dibuja el avatar (sin navegador, con avatar_sin_navegador.mjs): giros
// del antebrazo imposibles, doblez de la muñeca por dirección y velocidad de los dedos, en el clip y en
// las transiciones de la página (del reposo a la seña, de la seña a una letra, de una letra a la seña y
// de vuelta al reposo). Con --antes <carpeta> dibuja lo mismo con otra versión y compara: si las letras
// sostenidas cambian (mm) y cuánto cambia la forma de los dedos en las señas.
//
// Uso (desde estudiantes/lsm_manos):
//   node herramientas/medir_mano.mjs <carpeta con web/> <animaciones.json> <salida.json> [--antes <carpeta>] [--fps 30,60,120] [GLOSA ...]
//   Las glosas listadas se vuelcan cuadro a cuadro en la salida (series).
import { readFileSync, writeFileSync } from "node:fs";
import { cargarAvatar, dibujarLinea, partesStub } from "./avatar_sin_navegador.mjs";
import { G, anguloEntreMarcos, anguloMano, angulosDedos, desenrollar, distancia, flexionCodo, formaEnSuMarco } from "./mano_medidas.mjs";
import { marcoMano } from "../web/cinematica.js";

const args = process.argv.slice(2);
const opcion = (nombre) => { const i = args.indexOf(nombre); if (i < 0) return null; const v = args[i + 1]; args.splice(i, 2); return v; };
const raizAntes = opcion("--antes");
const listaFps = (opcion("--fps") ?? "").split(",").filter(Boolean).map(Number);
const [raiz, rutaDatos, rutaSalida, ...volcar] = args;
const datos = JSON.parse(readFileSync(rutaDatos, "utf8"));
const soloGlosas = process.env.GLOSAS ? process.env.GLOSAS.split(",") : null;

// Topes humanos con que se cuenta lo que se pasa (grados; los de N18, con 1° de tolerancia). El recorrido,
// la velocidad y lo que sale de ±100° del giro se miden con giroST (ver mano_medidas.mjs); el tope de giro
// por cuadro (frac_giro_tope), con el giro de la descomposición en tres partes.
const TOPES = { pronacion: 85, supinacion: 90, palma: 75, dorso: 65, pulgar: 20, menique: 30 };
const TOLERANCIA = 1;
const RANGO_GIRO = 100; // como medir_giros del prototipo: fuera de ±100° cuenta como imposible
const FLEX_VALIDO = 25; // con el codo más recto el plano del codo (y el giro) apenas existe
const VEL_GIRO = 720; // °/s
const VEL_DEDO = 720; // °/s (VELOCIDAD_DEDOS de limites.js)
const DT = 1 / 60;

async function avatarDe(carpeta) {
  const A = await cargarAvatar(carpeta);
  const avatar = A.M.crear(datos);
  return { A, avatar };
}

/** Las líneas que se miden por glosa: reposo → glosa → reposo (fases), y dos frases con letras. */
function lineas({ A, avatar }, glosa) {
  const clip = avatar.clips.get(glosa);
  const reposo = avatar.reposo.pose;
  const dur = Math.max(clip.length - 1, 1) / datos.fps;
  const M = A.M;
  // reposo → glosa → reposo con la línea de la página (construirLinea): desde la parte de cruces de N18 las
  // transiciones se resuelven ahí (colision.js), y armarlas a mano con mezclarPoses ya no es lo que se dibuja.
  avatar.fijarVisible(reposo);
  const tipos = ["reposo>glosa", "glosa", "glosa>reposo"];
  const sola = avatar.construirLinea([{ tipo: "glosa", glosa }]).map((s, k) => ({ ...s, tipo: tipos[k] }));
  void clip; void dur; void M;
  // Frases de la página (construirLinea): glosa y luego una letra; una letra y luego la glosa.
  const frase = (tokens) => {
    avatar.fijarVisible(reposo);
    const linea = avatar.construirLinea(tokens);
    // Segmentos en pares (ir a la pieza, sostenerla) y al final, al reposo.
    const piezas = linea.filter((_, k) => k % 2 === 1).map((s) => (s.letra ? "letra" : "glosa"));
    return linea.map((s, k) => {
      if (k % 2 === 1) return { ...s, tipo: piezas[(k - 1) / 2], sostenida: true };
      const j = k / 2;
      const desde = j === 0 ? "reposo" : piezas[j - 1];
      const hacia = j < piezas.length ? piezas[j] : "reposo";
      return { ...s, tipo: `${desde}>${hacia}` };
    });
  };
  const g = { tipo: "glosa", glosa };
  return {
    sola,
    glosa_letra: frase([g, { tipo: "deletreo", letras: ["A"] }]),
    letra_glosa: frase([{ tipo: "deletreo", letras: ["B"] }, g]),
  };
}

/** Dibuja una línea a `fps` y devuelve por cuadro lo que se mide de cada brazo. */
function medirLinea({ A, avatar }, linea, fps = 60) {
  const esq = avatar.esqueleto;
  const brazos = Object.values(esq.brazos);
  const cuadros = [];
  dibujarLinea(A.M, esq, linea, ({ t, pose, segmento, indice, en, brazos: dib }) => {
    cuadros.push({
      t, tipo: segmento.tipo, indice, en, sostenida: Boolean(segmento.sostenida), letra: segmento.letra ?? null,
      brazos: dib.map(({ codo, muneca, mano }, i) => {
        if (!mano) return null;
        const hombro = pose.cuerpo[brazos[i].hombro];
        const a = anguloMano(mano.puntos, hombro, codo, muneca, i === 1);
        return { ...a, flex: flexionCodo(hombro, codo, muneca), marco: marcoMano(mano.puntos), dedos: angulosDedos(mano.puntos), puntos: mano.puntos, codo, muneca };
      }),
    });
  }, { fps, partes: partesStub() });
  return cuadros;
}

const fuera = (a) => Math.max(0, a.palma - TOPES.palma, -a.palma - TOPES.dorso, -a.lado - TOPES.pulgar, a.lado - TOPES.menique,
  -a.giro - TOPES.pronacion, a.giro - TOPES.supinacion);

/** Resumen de un brazo en los cuadros dados (índices en `cuadros`). */
function resumirBrazo(cuadros, i, filtro = () => true) {
  const ks = cuadros.map((_, k) => k).filter((k) => cuadros[k].brazos[i] && filtro(cuadros[k]));
  if (ks.length < 2) return null;
  const enKs = new Set(ks);
  const b = (k) => cuadros[k].brazos[i];
  const valido = (k) => b(k) && b(k).flex >= FLEX_VALIDO;
  const giros = desenrollar(cuadros.map((c, k) => (enKs.has(k) && valido(k) ? c.brazos[i].giroST : null)));
  const v = giros.filter((x) => x !== null);
  let velGiro = 0, segGiro = 0, velDedo = 0, segDedo = 0, velRot = 0;
  for (const k of ks) {
    if (k === 0 || !b(k - 1) || !enKs.has(k - 1)) continue;
    if (giros[k] !== null && giros[k - 1] !== null) {
      const w = Math.abs(giros[k] - giros[k - 1]) / DT;
      velGiro = Math.max(velGiro, w);
      if (w > VEL_GIRO) segGiro += DT;
    }
    const d = Math.max(...b(k).dedos.map((x, j) => Math.abs(x - b(k - 1).dedos[j]))) / DT;
    velDedo = Math.max(velDedo, d);
    if (d > VEL_DEDO) segDedo += DT;
    velRot = Math.max(velRot, anguloEntreMarcos(b(k - 1).marco, b(k).marco) / DT);
  }
  const todos = ks.map(b);
  const pasa = (f) => todos.filter(f).length / todos.length;
  const env = v.map((x) => ((x + 540) % 360) - 180);
  return {
    cuadros: ks.length,
    giro_amplitud: v.length ? Math.max(...v) - Math.min(...v) : 0,
    giro_frac_fuera: env.length ? env.filter((x) => Math.abs(x) > RANGO_GIRO).length / env.length : 0,
    giro_vel_max: velGiro, giro_seg_rapido: segGiro,
    rot_vel_max: velRot,
    // doblez por dirección (todas las flexiones del codo): fracción de cuadros que pasan cada tope
    frac_palma: pasa((a) => a.palma > TOPES.palma + TOLERANCIA), frac_dorso: pasa((a) => -a.palma > TOPES.dorso + TOLERANCIA),
    frac_pulgar: pasa((a) => -a.lado > TOPES.pulgar + TOLERANCIA), frac_menique: pasa((a) => a.lado > TOPES.menique + TOLERANCIA),
    frac_giro_tope: pasa((a) => a.flex >= FLEX_VALIDO && (a.giro > TOPES.supinacion + TOLERANCIA || -a.giro > TOPES.pronacion + TOLERANCIA)),
    frac_doblez70: pasa((a) => a.doblez > 70),
    exceso_max: Math.max(...todos.map(fuera)),
    palma_max: Math.max(...todos.map((a) => a.palma)), dorso_max: Math.max(...todos.map((a) => -a.palma)),
    pulgar_max: Math.max(...todos.map((a) => -a.lado)), menique_max: Math.max(...todos.map((a) => a.lado)),
    dedo_vel_max: velDedo, dedo_seg_rapido: segDedo,
  };
}
const imposible = (r) => r && (r.giro_amplitud > 180 || r.giro_frac_fuera > 0.1 || r.giro_vel_max > VEL_GIRO);

function medirGlosa(av, glosa) {
  av.avatar.clips.get(glosa); // (planea el clip si hace falta)
  const L = lineas(av, glosa);
  const sola = medirLinea(av, L.sola);
  const frases = { glosa_letra: medirLinea(av, L.glosa_letra), letra_glosa: medirLinea(av, L.letra_glosa) };
  const r = { origen: datos.glosas[glosa].origen };
  // N18: fracción de cuadros del clip con dedos poco confiables (si la versión lo guarda)
  const conf = av.avatar.clips.get(glosa).confianzaDedos;
  if (conf) r.dedos_poco_confiables = +(conf.flatMap((c) => c ?? []).filter((x) => x < 0.5).length / Math.max(1, conf.flatMap((c) => c ?? []).length)).toFixed(3);
  [0, 1].forEach((i) => {
    const lado = i ? "der" : "izq";
    r[lado] = {
      toda: resumirBrazo(sola, i), clip: resumirBrazo(sola, i, (c) => c.tipo === "glosa"),
      desde_reposo: resumirBrazo(sola, i, (c) => c.tipo === "reposo>glosa"), a_reposo: resumirBrazo(sola, i, (c) => c.tipo === "glosa>reposo"),
      a_letra: resumirBrazo(frases.glosa_letra, i, (c) => c.tipo === "glosa>letra"),
      de_letra: resumirBrazo(frases.letra_glosa, i, (c) => c.tipo === "letra>glosa"),
    };
  });
  return { r, sola, frases };
}

const glosas = Object.keys(datos.glosas).filter((g) => !soloGlosas || soloGlosas.includes(g));
const av = await avatarDe(raiz);
const avAntes = raizAntes ? await avatarDe(raizAntes) : null;
const salida = {};
const series = {};
const comparar = {};
const t0 = Date.now();
for (const glosa of glosas) {
  const m = medirGlosa(av, glosa);
  salida[glosa] = m.r;
  if (volcar.includes(glosa)) {
    series[glosa] = m.sola.map((c) => ({ t: +c.t.toFixed(3), tipo: c.tipo, brazos: c.brazos.map((b) => b && {
      giro: +b.giro.toFixed(1), palma: +b.palma.toFixed(1), lado: +b.lado.toFixed(1), flex: +b.flex.toFixed(1), dedos: b.dedos.map((x) => Math.round(x)),
    }) }));
  }
  if (avAntes) {
    const a = medirGlosa(avAntes, glosa);
    // Letras sostenidas (después de 0.05 s): la mano dibujada antes y ahora, y su forma en su propio marco.
    let letraMm = 0, letraFormaMm = 0, sostenidas = 0;
    for (const nombre of ["glosa_letra", "letra_glosa"]) {
      m.frases[nombre].forEach((c, k) => {
        const c0 = a.frases[nombre][k];
        if (!c0 || !c.letra || !c.sostenida || c.en < 0.05) return;
        const [b, b0] = [c.brazos[1], c0.brazos[1]];
        if (!b || !b0) return;
        sostenidas++;
        const [f, f0] = [formaEnSuMarco(b.puntos), formaEnSuMarco(b0.puntos)];
        b.puntos.forEach((q, j) => {
          letraMm = Math.max(letraMm, 1000 * distancia(q, b0.puntos[j]));
          letraFormaMm = Math.max(letraFormaMm, 1000 * distancia(f[j], f0[j]));
        });
      });
    }
    // Forma de los dedos en el clip: cuánto cambia cada ángulo dibujado (grados), en los cuadros del clip
    // (no entre dos: ahí cada versión interpola a su modo).
    const cambios = [];
    m.sola.forEach((c, k) => {
      const c0 = a.sola[k];
      if (c.tipo !== "glosa" || !c0 || Math.abs(c.en * datos.fps - Math.round(c.en * datos.fps)) > 1e-6) return;
      c.brazos.forEach((b, i) => {
        const b0 = c0.brazos[i];
        if (b && b0) cambios.push(Math.max(...b.dedos.slice(0, 15).map((x, j) => Math.abs(x - b0.dedos[j]))));
      });
    });
    cambios.sort((x, y) => x - y);
    comparar[glosa] = {
      origen: datos.glosas[glosa].origen, letras_sostenidas: sostenidas, letra_mm: +letraMm.toFixed(3), letra_forma_mm: +letraFormaMm.toFixed(3),
      dedos_cambio_mediana: cambios.length ? +cambios[Math.floor(cambios.length / 2)].toFixed(1) : 0,
      dedos_frac_cambio_15: cambios.length ? +(cambios.filter((x) => x > 15).length / cambios.length).toFixed(3) : 0,
      antes: a.r,
    };
  }
}

// Igual a 30, 60 y 120 cuadros/s: la mano dibujada en los mismos instantes.
const fpsDif = {};
if (listaFps.length > 1) {
  for (const glosa of glosas) {
    const L = lineas(av, glosa);
    const mapas = listaFps.map((f) => {
      const mapa = new Map();
      for (const c of medirLinea(av, L.sola, f)) mapa.set(Math.round(c.t * 120), c);
      return mapa;
    });
    let peorMm = 0, peorGrados = 0;
    for (const [k, c] of mapas[0]) for (const otro of mapas.slice(1)) {
      const d = otro.get(k);
      if (!d) continue;
      c.brazos.forEach((b, i) => {
        if (!b || !d.brazos[i]) return;
        peorGrados = Math.max(peorGrados, anguloEntreMarcos(b.marco, d.brazos[i].marco));
        b.puntos.forEach((q, j) => { peorMm = Math.max(peorMm, 1000 * distancia(q, d.brazos[i].puntos[j])); });
      });
    }
    fpsDif[glosa] = { mano_mm: +peorMm.toFixed(2), mano_grados: +peorGrados.toFixed(2) };
  }
}

const q = (arr, p) => { const o = arr.filter((x) => x !== null && x !== undefined).sort((a, b) => a - b); return o.length ? +o[Math.min(o.length - 1, Math.floor(p * o.length))].toFixed(3) : null; };
function resumen(salidaGlosas) {
  const brazos = (fase) => Object.values(salidaGlosas).flatMap((x) => [x.izq[fase], x.der[fase]]).filter(Boolean);
  const media = (arr) => +(arr.reduce((s, x) => s + x, 0) / Math.max(arr.length, 1)).toFixed(4);
  const porFase = (fase) => {
    const b = brazos(fase);
    return {
      brazos: b.length, imposibles: b.filter(imposible).length,
      amplitud_mas_180: b.filter((x) => x.giro_amplitud > 180).length, fuera_10pct: b.filter((x) => x.giro_frac_fuera > 0.1).length,
      giro_vel_mas_720: b.filter((x) => x.giro_vel_max > VEL_GIRO).length, giro_vel_p95: q(b.map((x) => x.giro_vel_max), 0.95),
      rot_vel_p95: q(b.map((x) => x.rot_vel_max), 0.95), rot_vel_mas_2000: b.filter((x) => x.rot_vel_max > 2000).length,
      frac_palma: media(b.map((x) => x.frac_palma)), frac_dorso: media(b.map((x) => x.frac_dorso)),
      frac_pulgar: media(b.map((x) => x.frac_pulgar)), frac_menique: media(b.map((x) => x.frac_menique)),
      frac_giro_tope: media(b.map((x) => x.frac_giro_tope)), frac_doblez70: media(b.map((x) => x.frac_doblez70)),
      brazos_exceso_5: b.filter((x) => x.exceso_max > 5).length, exceso_p95: q(b.map((x) => x.exceso_max), 0.95),
      dedo_vel_p50: q(b.map((x) => x.dedo_vel_max), 0.5), dedo_vel_p95: q(b.map((x) => x.dedo_vel_max), 0.95),
      dedo_vel_mas_720: b.filter((x) => x.dedo_vel_max > VEL_DEDO).length, dedo_seg_rapido: +b.reduce((s, x) => s + x.dedo_seg_rapido, 0).toFixed(2),
    };
  };
  return Object.fromEntries(["toda", "clip", "desde_reposo", "a_reposo", "a_letra", "de_letra"].map((f) => [f, porFase(f)]));
}
const total = { glosas: glosas.length, segundos: +((Date.now() - t0) / 1000).toFixed(1), topes: TOPES, despues: resumen(salida) };
const conConfianza = Object.values(salida).filter((x) => x.dedos_poco_confiables !== undefined);
if (conConfianza.length) {
  const fuenteDe = (x) => x.origen.split("/")[0].replace(/-.*$/, "");
  total.dedos_poco_confiables = Object.fromEntries([...new Set(conConfianza.map(fuenteDe))].map((f) => {
    const d = conConfianza.filter((x) => fuenteDe(x) === f);
    return [f, +(d.reduce((s, x) => s + x.dedos_poco_confiables, 0) / d.length).toFixed(3)];
  }));
}
if (avAntes) {
  total.antes = resumen(Object.fromEntries(Object.entries(comparar).map(([g, c]) => [g, c.antes])));
  const c = Object.values(comparar);
  const fuente = (x) => (x.origen.startsWith("canal") ? "canal" : "otros");
  total.comparar = {
    letra_mm_max: Math.max(0, ...c.map((x) => x.letra_mm)), letra_forma_mm_max: Math.max(0, ...c.map((x) => x.letra_forma_mm)),
    letras_sostenidas: c.reduce((s, x) => s + x.letras_sostenidas, 0),
    ...Object.fromEntries(["canal", "otros"].map((f) => {
      const d = c.filter((x) => fuente(x) === f);
      return [`dedos_${f}`, { glosas: d.length, cambio_mediana_p50: q(d.map((x) => x.dedos_cambio_mediana), 0.5), frac_cambio_15_media: +(d.reduce((s, x) => s + x.dedos_frac_cambio_15, 0) / Math.max(d.length, 1)).toFixed(3) }];
    })),
  };
}
if (listaFps.length > 1) {
  const v = Object.values(fpsDif);
  total.fps = { comparados: listaFps, mano_mm_max: Math.max(...v.map((x) => x.mano_mm)), mano_mm_p95: q(v.map((x) => x.mano_mm), 0.95), mano_grados_max: Math.max(...v.map((x) => x.mano_grados)) };
}
writeFileSync(rutaSalida, JSON.stringify({ resumen: total, glosas: salida, comparar, fps: fpsDif, series }, null, 1));
console.log(JSON.stringify(total, null, 1));
