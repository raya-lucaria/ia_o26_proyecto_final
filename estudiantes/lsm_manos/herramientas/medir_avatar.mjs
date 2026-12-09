// N12: mide el avatar tal como lo dibuja el navegador, sin navegador. Usa las funciones reales de
// web/avatar.js (de la carpeta que se le pase, así se pueden comparar dos versiones; ver
// avatar_sin_navegador.mjs) con stubs de three.js, a 60 cuadros por segundo, con la línea de tiempo
// de la página: reposo -(TRANSICION)-> clip -(A_REPOSO)-> reposo. Por glosa y brazo mide la velocidad
// de giro de la mano dibujada (°/s y segundos a más de 450 °/s), la velocidad del codo y de la
// muñeca, y la fracción de cuadros en que hubo que limitar la muñeca porque los datos la doblaban
// más de 70° (la «mano caída»; antes de limitarla, en todas las fases de la línea de tiempo).
//
// N17 (tabla para señalar, web/senalar.js): además mide si algo se hunde en la cabeza, y para las
// glosas de la tabla, en los cuadros de la ventana (peso 1): a cuántos mm de la piel queda el punto
// que toca, o cuántos grados se desvía el índice del lugar al que apunta. La ventana es la del plan con
// que se corrigió el clip; en una versión sin tabla, la de planearTabla sobre el clip sin corregir. Solo
// se miden las glosas cuyo clip es de un origen con que se probó la tabla (origenProbado).
// Y mide frases con la línea de tiempo real (construirLinea): una huella de las letras dibujadas dice
// si cambiaron, y una frase de glosas de la tabla seguidas mide el paso de una a otra.
//
// Revisión de N17: las velocidades se miden en las tres fases (TRANSICION, clip y A_REPOSO, aparte),
// con el largo del antebrazo dibujado contra el de los datos; y las glosas de la tabla se dibujan
// también a 30 y 120 cuadros/s para ver si la muñeca cambia con los fps.
//
// Uso (desde estudiantes/lsm_manos):
//   node herramientas/medir_avatar.mjs . modelos/animaciones.json salida.json [GLOSA ...]
//   (la primera ruta es la carpeta lsm_manos cuyo web/ se mide; las glosas listadas se vuelcan cuadro a cuadro)
//   ACTIVAR=OREJAS,TU elige qué glosas corrige la tabla (por omisión, las de ACTIVAS; vacío = ninguna);
//   PIEZAS=0 usa el elipsoide único de antes para la cabeza; ORIENTAR=0 no gira la mano para tocar la cara;
//   CUALQUIER_ORIGEN=1 corrige con la tabla clips de cualquier origen (no solo los probados).
import { createHash } from "node:crypto";
import { readFileSync, writeFileSync } from "node:fs";
import { cargarAvatar, dibujarLinea, partesStub } from "./avatar_sin_navegador.mjs";

const [raiz, rutaDatos, rutaSalida, ...volcar] = process.argv.slice(2);
const REG = {};
const { C, S, M, tieneTabla } = await cargarAvatar(raiz, { REG });
const TABLA = new Set(S.ACTIVAS); // las glosas cuya corrección se mide (también en una versión sin tabla)
if (process.env.ACTIVAR !== undefined) {
  S.ACTIVAS.clear();
  for (const g of process.env.ACTIVAR.split(",").filter(Boolean)) S.ACTIVAS.add(g);
}
if (!tieneTabla) S.ACTIVAS.clear(); // el avatar medido no conoce la tabla
if (process.env.PIEZAS === "0") S.OPCIONES_SENALAR.piezas = false;
if (process.env.ORIENTAR === "0") S.OPCIONES_SENALAR.orientar = false;
if (process.env.CABEZA_AL_FINAL === "0") S.OPCIONES_SENALAR.cabezaAlFinal = false;
if (process.env.CUALQUIER_ORIGEN === "1") S.OPCIONES_SENALAR.cualquierOrigen = true;

const datos = JSON.parse(readFileSync(rutaDatos, "utf8"));
const avatar = M.crear(datos);
const esq = avatar.esqueleto;
const reposo = avatar.reposo.pose;
const RADIOS = S.radiosDeMuestras(M.PALMA_AVATAR);
const fps = datos.fps, DT = 1 / 60, G = 180 / Math.PI;
const ang = (A, B) => G * Math.acos(Math.min(1, Math.max(-1, (C.punto(A[0], B[0]) + C.punto(A[1], B[1]) + C.punto(A[2], B[2]) - 1) / 2)));
const med = (a) => { const o = [...a].sort((u, v) => u - v); return o.length ? o[Math.floor(o.length / 2)] : null; };
const mm = (v) => +(1000 * v).toFixed(1);
const marcosDe = (pose) => {
  const p = (mp) => esq.p(pose, mp);
  return { cabeza: S.marcoCabeza(p), torso: S.marcoTorso(p) };
};
/**
 * El plan de la tabla para una glosa: el que guardó prepararClip al corregirla o, en una versión sin
 * tabla (o con la glosa apagada), el de planearTabla sobre el clip sin corregir, para medir lo mismo.
 */
function planDe(glosa) {
  const g = datos.glosas[glosa];
  const entrada = S.TABLA_SENALAR[glosa];
  if (!TABLA.has(glosa) || !entrada || !S.origenProbado(entrada, g.origen)) return null;
  if (avatar.clips.get(glosa).plan) return avatar.clips.get(glosa).plan;
  const clip = M.prepararClip(g, esq, avatar.relajada);
  const visibles = g.cuadros.map((c) => c.manos.map(Boolean));
  return S.planearTabla(clip, entrada, { p: esq.p, brazos: esq.brazos, palma: M.PALMA_AVATAR, fps, visibles });
}
/** Largo del antebrazo de los datos en la pose (la versión vieja de la tabla cambiaba la muñeca del cuerpo de NOSOTROS). */
// El largo con que se compara el antebrazo dibujado: el fijo del esqueleto (N18, si la versión lo tiene; las poses
// mezcladas de una transición lo encogen) o, si no, el de los datos de la pose.
const antebrazoDe = (pose, br) => {
  const lado = Object.entries(esq.brazos).find(([, b]) => b === br)?.[0];
  return esq.largos?.[lado]?.antebrazo ?? C.norma(C.restar(pose.cuerpo[br.muneca], pose.cuerpo[br.codo]));
};
/** Valor de una serie por cuadro del clip en el tiempo t del clip (interpolado). */
const enTiempo = (serie, t) => {
  const f = Math.min(t * fps, serie.length - 1);
  const i = Math.floor(f);
  const [a, b] = [serie[i], serie[Math.min(i + 1, serie.length - 1)]];
  return a + (b - a) * (f - i);
};

const salida = {}; const series = {};
for (const [glosa] of Object.entries(datos.glosas)) {
  const clip = avatar.clips.get(glosa);
  const plan = planDe(glosa);
  const dur = Math.max(clip.length - 1, 1) / fps;
  const segs = [{ dur: M.TRANSICION, pose: (t) => M.mezclarPoses(reposo, clip[0], M.suave(t / M.TRANSICION)), fase: 0 },
    { dur, pose: (t) => avatar.poseDeClip(clip, t), fase: 1 }, { dur: M.A_REPOSO, pose: (t) => M.mezclarPoses(clip.at(-1), reposo, M.suave(t / M.A_REPOSO)), fase: 2 }];
  const reg = [[], []];
  const dob = [];
  const fases = plan ? plan.fases.map(() => []) : [];
  dibujarLinea(M, esq, segs, ({ pose, segmento, en, brazos, doblez }) => {
    dob.push(doblez.filter((d) => d !== null).map((d) => d * G));
    const marcos = marcosDe(pose);
    const piezas = S.piezasEnMundo(marcos.cabeza);
    const k = marcos.torso.k;
    const sobreCabeza = (q) => Math.min(...Object.values(piezas).map((pz) => S.distanciaAPieza(q, pz)));
    brazos.forEach(({ codo, muneca, mano }, i) => {
      const r = { fase: segmento.fase, codo, muneca, M: mano ? C.marcoMano(mano.puntos) : null };
      r.estira = C.norma(C.restar(muneca, codo)) / antebrazoDe(pose, Object.values(esq.brazos)[i]); // dibujado ÷ fijo (o el de los datos)
      if (mano) r.hunde = S.hundimiento(mano.puntos, piezas, RADIOS);
      // el antebrazo (cápsula del codo a la muñeca) contra la cabeza
      r.antebrazo = Math.min(...Array.from({ length: 11 }, (_, j) => sobreCabeza(C.mezclar(codo, muneca, j / 10)))) - M.RADIO_ANTEBRAZO * k;
      if (plan && i === plan.mano && mano) {
        // la mano de la tabla contra el torso (las muestras de la mano con su grosor), y si el cuadro es de la ventana
        r.torso = S.hundimientoEnTorso(mano.puntos, marcos.torso, RADIOS);
        r.enVentana = segmento.fase === 1 && plan.fases.some((f) => enTiempo(f.pesos, en) >= 0.99);
      }
      reg[i].push(r);
    });
    if (!plan || segmento.fase !== 1) return;
    const mano = brazos[plan.mano].mano;
    if (!mano) return;
    plan.fases.forEach((f, k2) => {
      const peso = enTiempo(f.pesos, en);
      if (peso < 0.99) return;
      const u = enTiempo(f.avance, en);
      const e = f.entrada;
      if (e.tipo === "barrido" || (e.tipo === "señalar" && S.esEspacio(e.parte))) {
        const lugar = e.trazo ? S.puntoDeTrazo(e.trazo, u, marcos).punto : S.puntoDelCuerpo(e.parte, marcos).punto;
        fases[k2].push({ error: S.errorDeApuntado(mano.puntos, lugar) });
        return;
      }
      let objetivo = S.objetivoDeContacto(e, marcos, M.PALMA_AVATAR, u);
      if (f.desvio?.[Math.round(en * fps)]) objetivo = C.sumar(objetivo, f.desvio[Math.round(en * fps)]);
      const q = S.puntoDeContacto(mano.puntos, e.con);
      const enCara = e.trazo ? e.trazo.every((n) => S.PUNTOS_CUERPO[n].rayo) : Boolean(S.PUNTOS_CUERPO[e.parte].rayo);
      // de la piel de la punta a la piel del cuerpo (negativo = se hunde)
      const piel = (enCara ? sobreCabeza(q) : S.distanciaATorso(q, marcos.torso)) - S.radioDeContacto(e.con, M.PALMA_AVATAR);
      fases[k2].push({ piel, al_objetivo: C.norma(C.restar(q, objetivo)) });
    });
  }, { REG });
  const m = {};
  [0, 1].forEach((i) => {
    const r = reg[i];
    const rot = (k) => (r[k].M && r[k - 1].M ? ang(r[k - 1].M, r[k].M) / DT : 0);
    const v = (k, c) => C.norma(C.restar(r[k][c], r[k - 1][c])) / DT;
    // por fase: 0 = TRANSICION desde el reposo, 1 = el clip, 2 = A_REPOSO (el primer cuadro de cada fase cuenta en ella)
    const deFase = (fase) => {
      const ks = r.map((_, k) => k).filter((k) => k > 0 && r[k].fase === fase);
      const rv = ks.map(rot);
      return {
        rot_vel_max: Math.max(0, ...rv), seg_rot_450: rv.filter((x) => x > 450).length * DT,
        codo_vel_max: Math.max(0, ...ks.map((k) => v(k, "codo"))), muneca_vel_max: Math.max(0, ...ks.map((k) => v(k, "muneca"))),
      };
    };
    const redondear = (o) => Object.fromEntries(Object.entries(o).map(([k, x]) => [k, +x.toFixed(k === "rot_vel_max" ? 0 : 3)]));
    m[i ? "der" : "izq"] = {
      ...deFase(1), transicion: redondear(deFase(0)), a_reposo: redondear(deFase(2)),
      estira_max: +Math.max(...r.map((x) => x.estira)).toFixed(3), // antebrazo dibujado ÷ el fijo (o el de los datos), en toda la línea
    };
  });
  // Hundimiento en la cabeza de las dos manos (mm) y antebrazo contra la cabeza, en toda la línea de tiempo.
  const hundes = [0, 1].flatMap((i) => reg[i].map((x) => x.hunde ?? 0));
  m.hunde_max_mm = 1000 * Math.max(0, ...hundes);
  m.frac_hunde_3mm = hundes.filter((h) => h > 0.003).length / hundes.length;
  m.antebrazo_min_mm = 1000 * Math.min(...[0, 1].flatMap((i) => reg[i].map((x) => x.antebrazo)));
  if (plan) {
    const torso = reg[plan.mano].filter((x) => x.torso !== undefined);
    const maximo = (a) => (a.length ? mm(Math.max(...a.map((x) => x.torso))) : null);
    m.tabla = {
      brazo: plan.lado, reflejada: Boolean(plan.entrada.reflejada),
      // cuánto se mete la mano en el torso en la ventana (peso 1) y en toda la línea (con el reposo y las transiciones)
      torso_ventana_mm: maximo(torso.filter((x) => x.enVentana)), torso_toda_mm: maximo(torso),
      fases: plan.fases.map((f, k) => {
        const x = fases[k];
        const base = { tipo: f.entrada.tipo, parte: f.entrada.parte ?? f.entrada.trazo.join("→"), ventana: f.ventana, cuadros: x.length };
        if (!x.length) return base;
        if (x[0].error !== undefined) {
          const e = x.map((y) => y.error);
          return { ...base, error_grados: [Math.min(...e), med(e), Math.max(...e)].map((v) => +v.toFixed(1)), frac_menos_15: +(e.filter((v) => v < 15).length / e.length).toFixed(2) };
        }
        const p = x.map((y) => y.piel);
        return { ...base, piel_mm: [Math.min(...p), med(p), Math.max(...p)].map(mm), al_objetivo_mm: mm(Math.max(...x.map((y) => y.al_objetivo))) };
      }),
    };
  }
  const dobs = dob.flat();
  m.frac_doblez70 = dobs.length ? dobs.filter((d) => d > 70).length / dobs.length : 0;
  salida[glosa] = m;
  if (volcar.includes(glosa)) series[glosa] = reg[1].map((x, k) => ({ k, fase: x.fase,
    rot: k && x.M && reg[1][k - 1].M ? +ang(reg[1][k - 1].M, x.M).toFixed(1) : 0,
    codo_v: k ? +(C.norma(C.restar(x.codo, reg[1][k - 1].codo)) / DT).toFixed(2) : 0,
    muneca_v: k ? +(C.norma(C.restar(x.muneca, reg[1][k - 1].muneca)) / DT).toFixed(2) : 0,
    doblez: dob[k]?.map((d) => +d.toFixed(0)), hunde_mm: x.hunde !== undefined ? mm(x.hunde) : undefined,
    muneca: x.muneca.map((v) => +v.toFixed(3)) }));
}

// Frases con deletreo, con la línea de tiempo real de la página. Por tipo de segmento (glosa, letra
// y regreso al reposo) el giro máximo de la mano y la velocidad del codo y la muñeca; la huella de
// las letras (posiciones dibujadas redondeadas a 0.1 mm) dice si una versión las cambia.
const glosa = (g) => ({ tipo: "glosa", glosa: g });
const deletreo = (palabra) => ({ tipo: "deletreo", letras: [...palabra] });
const FRASES = {
  deletreo_y_tabla: [deletreo("HOLA"), glosa("YO"), glosa("TU"), deletreo("ANA"), glosa("OREJAS"), glosa("ELLA"), deletreo("SI")],
  control: [glosa("GRACIAS"), deletreo("LSM"), glosa("AYUDAR"), glosa("CASA"), glosa("HACER")],
  // glosas de la tabla una tras otra (los pares que brincaban) y que termina en OJOS
  pares_tabla: [glosa("NARIZ"), glosa("YO"), glosa("OJOS"), glosa("NOSOTROS"), glosa("ELLA"), glosa("YO"), glosa("NARIZ"), glosa("ELLA"), glosa("OJOS")],
};
const frases = {};
for (const [nombre, tokens] of Object.entries(FRASES)) {
  const usados = tokens.filter((t) => t.tipo !== "glosa" || avatar.clips.has(t.glosa));
  avatar.fijarVisible(reposo);
  const linea = avatar.construirLinea(usados);
  const r = {};
  const hash = { letras: createHash("sha1"), todo: createHash("sha1") };
  let previo = null;
  dibujarLinea(M, esq, linea, (c) => {
    const tipo = c.segmento.letra ? "letra" : c.segmento.token === null ? "a_reposo" : c.segmento.dur === M.TRANSICION ? "transicion" : "glosa";
    const x = (r[tipo] ??= { cuadros: 0, rot_max: 0, codo_v: 0, muneca_v: 0 });
    x.cuadros++;
    const huella = JSON.stringify(c.brazos.map((b) => [b.codo, b.muneca, b.mano?.puntos ?? null]), (k, v) => (typeof v === "number" ? Math.round(v * 1e4) : v));
    hash.todo.update(huella);
    if (tipo === "letra") hash.letras.update(huella);
    if (previo) c.brazos.forEach((b, i) => {
      const a = previo.brazos[i];
      x.codo_v = Math.max(x.codo_v, C.norma(C.restar(b.codo, a.codo)) / DT);
      x.muneca_v = Math.max(x.muneca_v, C.norma(C.restar(b.muneca, a.muneca)) / DT);
      if (a.mano && b.mano) x.rot_max = Math.max(x.rot_max, ang(C.marcoMano(a.mano.puntos), C.marcoMano(b.mano.puntos)) / DT);
    });
    previo = c;
  }, { partes: partesStub() });
  for (const x of Object.values(r)) for (const k of ["rot_max", "codo_v", "muneca_v"]) x[k] = +x[k].toFixed(k === "rot_max" ? 0 : 2);
  frases[nombre] = { glosas: usados.filter((t) => t.tipo === "glosa").map((t) => t.glosa), ...r,
    huella_letras: hash.letras.digest("hex").slice(0, 16), huella_todo: hash.todo.digest("hex").slice(0, 16) };
}

// Las glosas de la tabla a 30 y 120 cuadros/s (un teléfono lento y 0.5×): la muñeca dibujada en los
// mismos instantes que a 60 no debe cambiar (antes el contacto se resolvía con el codo del cuadro dibujado anterior).
for (const glosa of TABLA) {
  if (!datos.glosas[glosa] || !salida[glosa]?.tabla) continue;
  const clip = avatar.clips.get(glosa);
  const dur = Math.max(clip.length - 1, 1) / fps;
  const segs = [{ dur: M.TRANSICION, pose: (t) => M.mezclarPoses(reposo, clip[0], M.suave(t / M.TRANSICION)) },
    { dur, pose: (t) => avatar.poseDeClip(clip, t) }, { dur: M.A_REPOSO, pose: (t) => M.mezclarPoses(clip.at(-1), reposo, M.suave(t / M.A_REPOSO)) }];
  const munecas = [30, 60, 120].map((f) => {
    const mapa = new Map();
    dibujarLinea(M, esq, segs, (c) => mapa.set(Math.round(c.t * 120), c.brazos[1].muneca), { fps: f });
    return mapa;
  });
  const diferencia = (a, b) => Math.max(0, ...[...a].filter(([k]) => b.has(k)).map(([k, w]) => C.norma(C.restar(w, b.get(k)))));
  salida[glosa].tabla.muneca_fps_mm = { "30_vs_120": mm(diferencia(munecas[0], munecas[2])), "60_vs_120": mm(diferencia(munecas[1], munecas[2])) };
}

const v = Object.values(salida);
const brazos = v.flatMap((x) => [x.izq, x.der]);
const q = (arr, p) => { const o = [...arr].sort((a, b) => a - b); return o[Math.min(o.length - 1, Math.floor(p * o.length))]; };
const resumen = {
  glosas: v.length,
  frac_doblez70_media: v.reduce((s, x) => s + x.frac_doblez70, 0) / v.length,
  glosas_con_doblez70_mas_10pct: v.filter((x) => x.frac_doblez70 > 0.1).length,
  seg_rot_450_total: brazos.reduce((s, b) => s + b.seg_rot_450, 0),
  rot_vel_max_p50: q(brazos.map((b) => b.rot_vel_max), 0.5), rot_vel_max_p95: q(brazos.map((b) => b.rot_vel_max), 0.95),
  brazos_codo_mas_3ms: brazos.filter((b) => b.codo_vel_max > 3).length,
  codo_vel_max_p95: q(brazos.map((b) => b.codo_vel_max), 0.95),
  brazos_muneca_mas_3ms: brazos.filter((b) => b.muneca_vel_max > 3).length,
  brazos_muneca_mas_5ms: brazos.filter((b) => b.muneca_vel_max > 5).length,
  muneca_vel_max_p95: q(brazos.map((b) => b.muneca_vel_max), 0.95),
  glosas_hunde_3mm: v.filter((x) => x.hunde_max_mm > 3).length,
  frac_hunde_3mm_media: v.reduce((s, x) => s + x.frac_hunde_3mm, 0) / v.length,
  glosas_antebrazo_en_cabeza: v.filter((x) => x.antebrazo_min_mm < -3).length,
  // las tres fases aparte: [TRANSICION, clip, A_REPOSO]
  brazos_codo_mas_3ms_fases: [brazos.filter((b) => b.transicion.codo_vel_max > 3).length, brazos.filter((b) => b.codo_vel_max > 3).length, brazos.filter((b) => b.a_reposo.codo_vel_max > 3).length],
  brazos_muneca_mas_3ms_fases: [brazos.filter((b) => b.transicion.muneca_vel_max > 3).length, brazos.filter((b) => b.muneca_vel_max > 3).length, brazos.filter((b) => b.a_reposo.muneca_vel_max > 3).length],
  brazos_rot_mas_3000_fases: [brazos.filter((b) => b.transicion.rot_vel_max > 3000).length, brazos.filter((b) => b.rot_vel_max > 3000).length, brazos.filter((b) => b.a_reposo.rot_vel_max > 3000).length],
  brazos_antebrazo_estirado_2pct: brazos.filter((b) => b.estira_max > 1.02).length,
  tabla_activa: [...S.ACTIVAS].filter((g) => datos.glosas[g]),
};
writeFileSync(rutaSalida, JSON.stringify({ resumen, glosas: salida, frases, series }, null, 1));
console.log(JSON.stringify(resumen));
const corto = (x) => JSON.stringify(x, (k, y) => (typeof y === "number" ? +y.toFixed(2) : y));
for (const g of ["HACER", "GRACIAS", "TAXI", "AYUDAR", ...TABLA]) if (salida[g]) console.log(g, corto(salida[g]));
for (const [nombre, f] of Object.entries(frases)) console.log("frase", nombre, corto(f));
