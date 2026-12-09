// N18, ronda 4 · Lo que la integrante pidió en la revisión de la ronda 3, con el avatar real (avatar.js sin navegador) y
// clips sintéticos (tests/web/clips_ronda4.mjs):
//   - una lectura corta de los dedos que va y regresa a media seña, con cuadros raros, no le quita a la mano su forma (LIMPIAR
//     perdía la L a la mitad); una forma real (bien vista, entre la mano que llega y la que se va, que se repite o que se queda
//     hasta el final, como la de algo femenino) no se toca (revisión de la ronda 4: la primera versión las borraba);
//   - la mano no se voltea de ida y vuelta por una lectura mala de MediaPipe (METRO; hecho pero apagado por defecto: la prueba lo
//     prende);
//   - las manos que en el clip se apoyan una en otra se tocan también en lo dibujado (AYUDAR, CARPINTERO), y no se pegan las que
//     solo se rozan un instante o quedan lejos;
//   - con todo lo nuevo apagado, el avatar dibuja exactamente como el de la ronda 3 (su huella guardada), y lo aprobado casi no
//     cambia.
// Las de lo nuevo revisan también que con lo de la ronda 3 (la opción apagada) fallan: así se ve que prueban lo nuevo.
// Con LSM_ANIMACIONES=<animaciones.json> corren también las de datos de verdad.
import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";

import { createHash } from "node:crypto";

import { angulosDeMano, marcoMano, medio, norma, restar, sumar } from "../../web/cinematica.js";
import * as K from "../../web/colision.js";
import { cargarAvatar, dibujarLinea } from "../../herramientas/avatar_sin_navegador.mjs";
import { huellaRonda3, NUEVO_RONDA4 } from "../../herramientas/huella_ronda3.mjs";
import { idaYVuelta } from "../../herramientas/medir_forma.mjs";
import { RELAJADA, UNO, ejes } from "./sinteticos.mjs";
import {
  ABIERTA, L_FORMA, PUNO, RARA, W, apoyada, ayudar, clipDeFormas, cortar, datosCon, forma, limpiar, medio3, medioDe, metro,
} from "./clips_ronda4.mjs";

const RAIZ = process.env.AVATAR_RAIZ ?? new URL("../..", import.meta.url).pathname;
const RUTA_REAL = process.env.LSM_ANIMACIONES;
const A = await cargarAvatar(RAIZ);
const PALMA = A.M.PALMA_AVATAR;
const G = 180 / Math.PI;
const mm = (v) => (1000 * v).toFixed(1);
const TODO_NUEVO = [...NUEVO_RONDA4.mano, ...NUEVO_RONDA4.cruces];

/** Corre `f` con las opciones de la ronda 4 dadas apagadas (y las vuelve a prender). */
function conApagado(nombres, f) {
  const guardado = { ...A.L.OPCIONES_MANO, ...A.X.OPCIONES_CRUCES };
  for (const k of nombres) (k in A.L.OPCIONES_MANO ? A.L.OPCIONES_MANO : A.X.OPCIONES_CRUCES)[k] = false;
  try { return f(); } finally {
    for (const k of nombres) (k in A.L.OPCIONES_MANO ? A.L.OPCIONES_MANO : A.X.OPCIONES_CRUCES)[k] = guardado[k];
  }
}
/** Corre `f` con ACERCAR cambiado (y lo deja como estaba). */
function conAcercar(cambios, f) {
  const guardado = { ...A.X.ACERCAR };
  Object.assign(A.X.ACERCAR, cambios);
  try { return f(); } finally { Object.assign(A.X.ACERCAR, guardado); }
}

// ---------- Forma estable ----------

// (ronda 5: estas pruebas son de la forma estable de la ronda 4 sola; la forma que se queda como empieza, `inicial`, tiene las suyas
// en forma_inicial.test.mjs. «La ronda 3» es sin las dos.)
const SIN_FORMA = ["formaEstable", "formaInicial"];
const planearClip = (formas, opciones = {}) => { const clip = clipDeFormas(formas); A.L.planearDedos(clip, { fps: 15, inicial: false, ...opciones }); return clip; };
const planear = (formas) => medio3(planearClip(formas));
const enL = medioDe(L_FORMA);
const repetir = (mano, n) => Array.from({ length: n }, () => mano);
// la L 0.8 s; 0.4 s en que MediaPipe la lee abierta, con dos cuadros raros (poco confiables, como en LIMPIAR); la L otra vez
const LECTURA_MALA = [...repetir(L_FORMA, 12), ABIERTA, RARA, ABIERTA, ABIERTA, RARA, ABIERTA, ...repetir(L_FORMA, 12)];

test("forma estable: una lectura mala que va y regresa a media seña (0.4 s abierta, con cuadros raros) no le quita la L", () => {
  const ahora = planear(LECTURA_MALA);
  const peor = Math.min(...ahora.slice(12, 18));
  assert.ok(peor >= enL - 20, `el medio se estira a ${peor.toFixed(0)}° (en la L: ${enL.toFixed(0)}°)`);
  // (la ronda 3: los cuadros abiertos salen bien vistos y la mano se abría a media seña)
  const antes = conApagado(SIN_FORMA, () => planear(LECTURA_MALA));
  assert.ok(Math.min(...antes.slice(12, 18)) < enL - 60, `con la ronda 3 el medio llega a ${Math.min(...antes.slice(12, 18)).toFixed(0)}°`);
  // (fuera de la lectura mala, todo queda exactamente como en la ronda 3: nada se aplana)
  for (const f of [...Array(10).keys(), ...Array.from({ length: 10 }, (_, k) => 20 + k)]) assert.equal(ahora[f], antes[f], `cuadro ${f}`);
  // (y con `regla`, los dedos de sin la forma estable quedan para la regla del cuerpo, idénticos a los de la ronda 3)
  const clip = planearClip(LECTURA_MALA, { regla: true });
  assert.deepEqual(medio3(clip, "dedosRegla"), antes);
  assert.equal(clip[0].dedosRegla[0], null, "la mano izquierda no cambió: su dedosRegla es null (son los mismos dedos)");
});

test("forma estable: una forma real bien vista entre la mano que llega y la que se va se queda (formarse, seña, relajarse)", () => {
  // (la primera versión de la ronda 4 dejaba la forma de los primeros 0.2 s, la mano todavía formándose, y borraba la de en
  // medio: el puño de TLAXCALA, la mano plana de CONSTRUIR, el índice de PRIMO)
  for (const [nombre, borde] of [["relajada", RELAJADA.map((q) => sumar(q, W))], ["puño", PUNO], ["abierta", ABIERTA]]) {
    const formas = [...repetir(borde, 5), ...repetir(L_FORMA, 9), ...repetir(borde, 6)];
    assert.deepEqual(planear(formas), conApagado(SIN_FORMA, () => planear(formas)), `entre la mano ${nombre}`);
  }
});

test("forma estable: una forma real con ruido, una que se repite y una que dura más de FORMA_ESTABLE.corto se quedan", () => {
  // (la L 0.6 s con un temblor de ±15° y un cuadro raro, entre dos puños: casi todos sus cuadros son confiables)
  const temblor = Array.from({ length: 9 }, (_, k) => (k === 4 ? RARA : forma([k % 2 ? 15 : 0, 0, 0], [80 + (k % 3) * 8, 95, 60])));
  const conRuido = [...repetir(PUNO, 6), ...temblor, ...repetir(PUNO, 6)];
  assert.deepEqual(planear(conRuido), conApagado(SIN_FORMA, () => planear(conRuido)), "con ruido");
  // (la L 0.4 s, con un cuadro raro, dos veces entre puños: una forma que se repite es parte de la seña, como el índice de TÍA)
  const corta = [L_FORMA, L_FORMA, RARA, L_FORMA, L_FORMA, L_FORMA];
  const repite = [...repetir(PUNO, 5), ...corta, ...repetir(PUNO, 5), ...corta, ...repetir(PUNO, 5)];
  assert.deepEqual(planear(repite), conApagado(SIN_FORMA, () => planear(repite)), "la que se repite");
  // (1.2 s abierta, con cinco cuadros raros, entre dos L: más que FORMA_ESTABLE.corto)
  const raros = [ABIERTA, ABIERTA, RARA];
  const larga = [...repetir(L_FORMA, 10), ...raros, ...raros, ...raros, ...raros, ...raros, ABIERTA, ABIERTA, ABIERTA, ...repetir(L_FORMA, 12)];
  assert.deepEqual(planear(larga), conApagado(SIN_FORMA, () => planear(larga)), "la que dura 1.2 s");
});

test("forma estable: no cambia si la forma de antes es la relajada, si la de después es otra o si el hueco dura más que los dos lados", () => {
  const lectura = [ABIERTA, RARA, ABIERTA, ABIERTA, RARA, ABIERTA];
  const igualQueRonda3 = (formas, nombre) => assert.deepEqual(planear(formas), conApagado(SIN_FORMA, () => planear(formas)), nombre);
  // (la L con dos cuadros raros entre la mano relajada que llega y la que se va: la de entrar y salir no se impone)
  const relajada = RELAJADA.map((q) => sumar(q, W));
  igualQueRonda3([...repetir(relajada, 6), L_FORMA, RARA, L_FORMA, L_FORMA, RARA, L_FORMA, ...repetir(relajada, 6)], "entre la relajada");
  // (antes la L y después otra L con los dedos 45° menos doblados: ya no es «la misma»)
  const otraL = forma([0, 0, 0], [60, 75, 55]);
  igualQueRonda3([...repetir(L_FORMA, 10), ...lectura, ...repetir(otraL, 10)], "la de después es otra");
  // (0.2 s de L a cada lado de una lectura de 0.6 s, entre puños)
  const hueco = [ABIERTA, RARA, ABIERTA, ABIERTA, RARA, ABIERTA, ABIERTA, RARA, ABIERTA];
  igualQueRonda3([...repetir(PUNO, 5), ...repetir(L_FORMA, 3), ...hueco, ...repetir(L_FORMA, 3), ...repetir(PUNO, 5)], "hueco más largo que los lados");
});

test("forma estable: un cambio de forma sostenido hasta el final (como el de algo femenino) se respeta", () => {
  const formas = [...repetir(L_FORMA, 15), ABIERTA, RARA, ...repetir(ABIERTA, 13)];
  const ahora = planear(formas);
  const abierto = medioDe(ABIERTA);
  for (let f = 20; f < 30; f++) assert.ok(Math.abs(ahora[f] - abierto) <= 10, `cuadro ${f}: el medio en ${ahora[f].toFixed(0)}° (abierta: ${abierto.toFixed(0)}°)`);
});

test("forma estable: una forma bien vista, las letras y la tabla para señalar no cambian", () => {
  // (sin lecturas malas, los dedos planeados son los de la ronda 3, idénticos)
  const formas = Array.from({ length: 24 }, (_, f) => (f < 12 ? UNO : RELAJADA).map((q) => sumar(q, W)));
  assert.deepEqual(planear(formas), conApagado(SIN_FORMA, () => planear(formas)));
  // (en la mano que corrige la tabla no se usa: ahí la forma la deja la tabla)
  const fijos = [[], LECTURA_MALA.map((_, f) => f === 2)];
  const conTabla = planearClip(LECTURA_MALA, { fijos });
  const sinEstable = conApagado(SIN_FORMA, () => planearClip(LECTURA_MALA, { fijos }));
  assert.deepEqual(medio3(conTabla), medio3(sinEstable));
});

test("forma estable en el avatar: la L sobre la palma no se abre a media seña, y la regla del cuerpo resuelve con los dedos de antes", () => {
  const datos = datosCon({ LIMPIAR: limpiar() });
  const clipDe = () => {
    const avatar = A.M.crear(datos);
    avatar.fijarVisible(avatar.reposo.pose);
    for (const s of avatar.construirLinea([{ tipo: "glosa", glosa: "LIMPIAR" }])) s.preparar?.();
    return { avatar, clip: avatar.clips.get("LIMPIAR") };
  };
  const { avatar, clip } = conApagado(["formaInicial"], clipDe);
  const antes = conApagado(SIN_FORMA, () => clipDe().clip);
  const [ahora, ronda3] = [medio3(clip), medio3(antes)];
  const peor = Math.min(...ahora.slice(10, 15));
  assert.ok(peor >= enL - 30, `el medio dibujado llega a ${peor.toFixed(0)}° (en la L: ${enL.toFixed(0)}°)`);
  assert.ok(Math.min(...ronda3.slice(10, 15)) < enL - 60, `con la ronda 3 ya no se abría (${Math.min(...ronda3.slice(10, 15)).toFixed(0)}°)`);
  // (los dedos para la regla son los de la ronda 3)
  assert.deepEqual(medio3(clip, "dedosRegla"), ronda3);
  // La regla (contextoCruces → calcularBrazo) usa `dedosRegla`, y lo que se revisa como se dibuja (`dibujo`), `dedos`: con los
  // dedos estables en la regla, cambios chicos de la mano la hacían elegir otra cosa (TAXI brincaba 16 cm).
  const ctx = A.M.contextoCruces(avatar.esqueleto);
  const f = 12;
  const medioMano = (b) => { const a = angulosDeMano(b.mano.puntos, true).angulos[9]; return G * (a[0] + a[2] + a[3]); };
  const regla = ctx.brazo(clip[f], 1, { buscar: true });
  const dibujo = ctx.brazo(clip[f], 1, { buscar: true, dibujo: true });
  assert.ok(Math.abs(medioMano(regla) - ronda3[f]) <= 3, `la regla ve el medio a ${medioMano(regla).toFixed(0)}° (sin forma estable: ${ronda3[f].toFixed(0)}°)`);
  assert.ok(Math.abs(medioMano(dibujo) - ahora[f]) <= 3, `lo dibujado tiene el medio a ${medioMano(dibujo).toFixed(0)}° (con forma estable: ${ahora[f].toFixed(0)}°)`);
  // (y al mezclar dos cuadros, los dedos para la regla se mezclan también)
  const pose = A.M.copiarPose(clip[f]);
  A.L.mezclarPlan(pose, clip[f], clip[f + 1], 0.5);
  assert.ok(pose.dedosRegla?.[1], "mezclarPlan no dejó dedosRegla");
  const m = G * (pose.dedosRegla[1].angulos[9][0] + pose.dedosRegla[1].angulos[9][2] + pose.dedosRegla[1].angulos[9][3]);
  assert.ok(Math.abs(m - (ronda3[f] + ronda3[f + 1]) / 2) <= 3, `dedosRegla mezclado: ${m.toFixed(0)}°`);
});

// ---------- El avatar entero, con brazos de largo fijo ----------

/** Dibuja una línea a 60 cuadros/s; por cuadro: la separación entre las manos (mano fina; negativa si se hunden), lo más hondo entre los brazos y contra el cuerpo, el marco de cada mano y las muñecas. */
function dibujar(datos, glosa, tokens = [{ tipo: "glosa", glosa }]) {
  const avatar = A.M.crear(datos);
  avatar.fijarVisible(avatar.reposo.pose);
  const esq = avatar.esqueleto;
  const brazos = Object.values(esq.brazos);
  const salida = [];
  dibujarLinea(A.M, esq, avatar.construirLinea(tokens), ({ pose, indice, en, brazos: dib }) => {
    const p = (mp) => esq.p(pose, mp);
    const hombros = medio(p(11), p(12));
    const k = norma(restar(p(11), p(12))) / 0.36;
    const pz = brazos.map((br, i) => ({ ...K.piezasDelBrazo({ hombro: pose.cuerpo[br.hombro], hombros, codo: dib[i].codo, muneca: dib[i].muneca, k }), mano: dib[i].mano ? K.piezaDeMano(dib[i].mano, i === 0, PALMA) : null }));
    const fijo = K.cuerpoFijo(p, A.S.marcoCabeza(p), true);
    let entre = -Infinity;
    for (const a of ["brazo", "antebrazo", "mano"]) for (const b of ["brazo", "antebrazo", "mano"]) if (pz[0][a] && pz[1][b]) entre = Math.max(entre, K.profundidadPiezas(pz[0][a], pz[1][b]));
    let cuerpo = -Infinity;
    for (const i of [0, 1]) for (const a of ["brazoBajo", "antebrazo", "mano"]) for (const f of ["torso", "pantalon", "cuello", "cabeza"]) if (pz[i][a]) cuerpo = Math.max(cuerpo, K.profundidadEnSdf(pz[i][a], fijo[f]));
    salida.push({ indice, en, entre, cuerpo, manos: pz[0].mano && pz[1].mano ? -K.profundidadPiezas(pz[0].mano, pz[1].mano) : Infinity, marcos: dib.map((b) => (b.mano ? marcoMano(b.mano.puntos) : null)), munecas: dib.map((b) => b.muneca) });
  }, { fps: 60 });
  return salida;
}
const tocando = (c) => c.manos <= K.TOLERANCIA_CRUCES && c.manos >= -K.TOLERANCIA_CRUCES;
const delClip = (cs) => cs.filter((c) => c.indice === 1);

/** En qué fracción de los cuadros del clip las manos quedan tocándose, ahora y con la ronda 3 (sin acercar); y lo más hondo entre los brazos ahora. */
function contacto(clip, glosa) {
  const datos = datosCon({ [glosa]: clip });
  const ahora = delClip(dibujar(datos, glosa));
  const antes = conApagado(["acercar"], () => delClip(dibujar(datos, glosa)));
  const parte = (xs) => xs.filter(tocando).length / xs.length;
  return { ahora: parte(ahora), antes: parte(antes), hondo: Math.max(...ahora.map((c) => c.entre)), cuadros: [ahora, antes] };
}

test("manos que se tocan: el puño que se apoya en la palma y sube con ella queda apoyado, sin meterse", () => {
  const r = contacto(ayudar(), "AYUDAR");
  assert.ok(r.ahora >= 0.9, `se tocan en ${(100 * r.ahora).toFixed(0)} % de los cuadros del clip`);
  assert.ok(r.hondo <= K.TOLERANCIA_CRUCES, `se atraviesan ${mm(r.hondo)} mm`);
  // (la ronda 3 solo separaba: el puño quedaba flotando hasta 1.5 cm sobre la palma)
  assert.ok(r.antes <= 0.6, `con la ronda 3 ya se tocaban en ${(100 * r.antes).toFixed(0)} %`);
});

test("manos que se tocan: la mano que corta o cepilla sobre la otra se desliza tocándola, sin meterse", () => {
  const r = contacto(cortar(), "CORTAR");
  assert.ok(r.ahora >= 0.9, `se tocan en ${(100 * r.ahora).toFixed(0)} % de los cuadros del clip`);
  assert.ok(r.hondo <= K.TOLERANCIA_CRUCES, `se atraviesan ${mm(r.hondo)} mm`);
  assert.ok(r.antes <= 0.75, `con la ronda 3 ya se tocaban en ${(100 * r.antes).toFixed(0)} %`);
});

test("manos que se tocan: las que en el clip nunca se tocan, o se tocan menos de ACERCAR.tocaMinimo, no se pegan", () => {
  // (el mismo corte sin bajar, 4 cm más arriba: en el clip nunca se tocan)
  const r = delClip(dibujar(datosCon({ LEJOS: apoyada(ABIERTA, ejes([0, 0, 1], [1, 0, 0]), { y0: -0.155, baja: 0, vaiven: 0.008 }) }), "LEJOS"));
  assert.ok(Math.min(...r.map((c) => c.manos)) > 0.01, `quedan a ${mm(Math.min(...r.map((c) => c.manos)))} mm`);
  // (la mano de canto a 1–2 cm de la palma, que baja a tocarla un instante: con el suavizado del avatar se tocan en dos cuadros
  // del clip, 0.13 s. Si ACERCAR.tocaMinimo pide más, todo el episodio queda como en la ronda 3, sin pegarse; antes de la
  // revisión, con un solo cuadro tocándose se pegaba el episodio entero)
  const datos = datosCon({ ROCE: apoyada(ABIERTA, ejes([0, 0, 1], [1, 0, 0]), { y0: -0.16, baja: 0.03, bajan: [11] }) });
  const antes = conApagado(["acercar"], () => delClip(dibujar(datos, "ROCE")));
  const ahora = conAcercar({ tocaMinimo: 0.2 }, () => delClip(dibujar(datos, "ROCE")));
  ahora.forEach((c, k) => assert.ok(c.manos === antes[k].manos || Math.abs(c.manos - antes[k].manos) < 1e-9, `cuadro ${k}: ${mm(c.manos)} mm (ronda 3: ${mm(antes[k].manos)})`));
  const pegados = delClip(dibujar(datos, "ROCE")).filter(tocando).length;
  assert.ok(pegados > antes.filter(tocando).length + 10, `con tocaMinimo de 0.1 s se tocan en ${pegados} cuadros (ronda 3: ${antes.filter(tocando).length})`);
});

test("manos que se tocan: solo cerca (ACERCAR.casi) y a lo más ACERCAR.maximo", () => {
  // (la mano de canto a 2–2.2 cm de la palma, un poco más que ACERCAR.casi, que baja a tocarla en los cuadros 10 a 12: solo esos
  // se acercan; los demás quedan como en la ronda 3)
  const datos = datosCon({ ALTO: apoyada(ABIERTA, ejes([0, 0, 1], [1, 0, 0]), { y0: -0.154, baja: 0.045, bajan: [11] }) });
  const ahora = delClip(dibujar(datos, "ALTO"));
  const antes = conApagado(["acercar"], () => delClip(dibujar(datos, "ALTO")));
  assert.ok(ahora.some((c, k) => tocando(c) && !tocando(antes[k])), "no se acercó nada");
  for (const [k, c] of ahora.entries()) {
    const f = Math.round(c.en * 15);
    if ((f <= 7 || f >= 15) && Number.isFinite(c.manos)) assert.ok(Math.abs(c.manos - antes[k].manos) < 1e-6, `cuadro ${f} del clip: ${mm(c.manos)} mm (ronda 3: ${mm(antes[k].manos)})`);
  }
  // (con la mano de canto a 1.5–1.9 cm después de bajar a tocar: con ACERCAR.casi de 2 cm esos cuadros se acercan; con 1.2 cm,
  // no, y quedan como en la ronda 3)
  const cerca = datosCon({ CERCA: apoyada(ABIERTA, ejes([0, 0, 1], [1, 0, 0]), { y0: -0.157, baja: 0.05, bajan: [11] }) });
  const sinCerca = conApagado(["acercar"], () => delClip(dibujar(cerca, "CERCA")));
  const despues = (cs) => cs.filter((c) => Math.round(c.en * 15) >= 15);
  assert.ok(despues(delClip(dibujar(cerca, "CERCA"))).some((c, k) => tocando(c) && !tocando(despues(sinCerca)[k])), "con casi de 2 cm no se acercó nada después de bajar");
  const conCasi = conAcercar({ casi: 0.012 }, () => despues(delClip(dibujar(cerca, "CERCA"))));
  conCasi.forEach((c, k) => assert.ok(Math.abs(c.manos - despues(sinCerca)[k].manos) < 1e-6, `con casi de 1.2 cm: ${mm(c.manos)} mm (ronda 3: ${mm(despues(sinCerca)[k].manos)})`));
  // (con un máximo de 3 mm, ninguna muñeca se mueve más que eso por acercar)
  const conTope = conAcercar({ maximo: 0.003 }, () => delClip(dibujar(datosCon({ AYUDAR: ayudar() }), "AYUDAR")));
  const sinAcercar = conApagado(["acercar"], () => delClip(dibujar(datosCon({ AYUDAR: ayudar() }), "AYUDAR")));
  const mas = Math.max(...conTope.flatMap((c, k) => c.munecas.map((w, i) => norma(restar(w, sinAcercar[k].munecas[i])))));
  assert.ok(mas <= 0.0035, `con maximo 3 mm una muñeca se mueve ${mm(mas)} mm`);
});

test("manos que se tocan: en las transiciones no se acerca nada", () => {
  const vistas = [];
  const previo = A.X._interno.depurar;
  A.X._interno.depurar = (x) => vistas.push({ transicion: x.transicion, acercadas: x.acercadas });
  try { dibujar(datosCon({ AYUDAR: ayudar() }), null, [{ tipo: "glosa", glosa: "AYUDAR" }, { tipo: "glosa", glosa: "AYUDAR" }]); } finally { A.X._interno.depurar = previo; }
  assert.ok(vistas.some((v) => v.transicion), "no se resolvió ninguna transición");
  assert.ok(vistas.some((v) => !v.transicion && v.acercadas?.length), "no se acercó nada en el clip");
  assert.deepEqual(vistas.filter((v) => v.transicion && v.acercadas), []);
});

test("sin voltear la mano: una lectura que va y regresa más rápido de lo que gira una mano no voltea la dibujada", () => {
  // (en la ronda 4 OPCIONES_MANO.orientacionCoherente estaba apagada; desde la ronda 5 está prendida: ver forma_inicial.test.mjs.
  // Aquí se prende de todos modos, para probar lo de la ronda 4 con cualquier valor por omisión)
  const datos = datosCon({ METRO: metro() });
  const marcos = (c) => delClip(c).map((x) => x.marcos[1]);
  if (!("orientacionCoherente" in A.L.OPCIONES_MANO)) assert.fail("esta versión no tiene la opción orientacionCoherente");
  const previo = A.L.OPCIONES_MANO.orientacionCoherente;
  A.L.OPCIONES_MANO.orientacionCoherente = true;
  let ahora;
  try { ahora = idaYVuelta(marcos(dibujar(datos, "METRO")), 24); } finally { A.L.OPCIONES_MANO.orientacionCoherente = previo; }
  assert.ok(ahora.max <= 50, `la mano gira ${ahora.max}° de ida y vuelta en 0.4 s`);
  // (la ronda 3 seguía la lectura a 720 °/s: la mano iba y venía)
  const antes = conApagado(["orientacionCoherente"], () => idaYVuelta(marcos(dibujar(datos, "METRO")), 24));
  assert.ok(antes.max > ahora.max + 60, `con la ronda 3: ${antes.max}° (ahora ${ahora.max}°)`);
});

test("con todo lo nuevo apagado, el avatar dibuja exactamente como el de la ronda 3 (su huella guardada); con lo nuevo, no", async () => {
  // (tests/web/fixtures/huella_ronda3.json: herramientas/huella_ronda3.mjs con una copia de web/ de 5bd537d)
  const guardada = JSON.parse(readFileSync(new URL("./fixtures/huella_ronda3.json", import.meta.url), "utf8"));
  const ahora = await huellaRonda3(RAIZ);
  assert.deepEqual(ahora, guardada);
  // (y lo nuevo sí cambia los clips en que actúa: el puño apoyado, el corte y la L que se abría)
  for (const [g, clip] of Object.entries({ AYUDAR: ayudar(), CORTAR: cortar(), LIMPIAR: limpiar() })) {
    const avatar = A.M.crear(datosCon({ [g]: clip }));
    avatar.fijarVisible(avatar.reposo.pose);
    const r = (v) => v.map((x) => Math.round(x * 1e6));
    const valores = [];
    dibujarLinea(A.M, avatar.esqueleto, avatar.construirLinea([{ tipo: "glosa", glosa: g }]), ({ brazos }) => valores.push(brazos.map((b) => [r(b.codo), r(b.muneca), b.mano ? b.mano.puntos.map(r) : null])), { fps: 60 });
    assert.notEqual(createHash("sha256").update(JSON.stringify(valores)).digest("hex"), guardada[g].huella, `${g} se dibuja igual que en la ronda 3`);
  }
});

// ---------- Con los datos de verdad ----------

const conDatos = { skip: !(RUTA_REAL && existsSync(RUTA_REAL)) && "sin LSM_ANIMACIONES" };

/**
 * Lo más que se apartan, entre lo de ahora y la ronda 3 (todo lo nuevo apagado), en toda la línea: la muñeca y el codo, y los
 * 21 puntos de cada mano respecto a su muñeca (la forma y el giro de la mano, sin lo que se mueve el brazo). En metros.
 */
function diferenciaConRonda3(datos, tokens) {
  const trazar = () => {
    const avatar = A.M.crear(datos);
    avatar.fijarVisible(avatar.reposo.pose);
    const salida = [];
    dibujarLinea(A.M, avatar.esqueleto, avatar.construirLinea(tokens), ({ brazos }) => salida.push(brazos.map((b) => [b.muneca, b.codo, b.mano?.puntos ?? null])), { fps: 60 });
    return salida;
  };
  const [a, b] = [trazar(), conApagado(TODO_NUEVO, trazar)];
  let [brazo, mano] = [0, 0];
  a.forEach((par, k) => par.forEach(([w, c, pts], i) => {
    const [w2, c2, pts2] = b[k][i];
    brazo = Math.max(brazo, norma(restar(w, w2)), norma(restar(c, c2)));
    if (pts && pts2) pts.forEach((q, j) => { mano = Math.max(mano, norma(restar(restar(q, w), restar(pts2[j], w2)))); });
  }));
  return { brazo, mano };
}

test("con los datos de verdad, lo aprobado casi no cambia: brazo y dedos de BRAZO, CABEZA, POR-FAVOR, ABRAZAR, ACTOR, AÑO, GUANTE, AYUDAR y el deletreo", conDatos, () => {
  const datos = JSON.parse(readFileSync(RUTA_REAL, "utf8"));
  // (lo más que se apartan la muñeca o el codo, y la mano respecto a su muñeca, de la ronda 3: BRAZO, ACTOR, AÑO y AYUDAR cambian
  // unos milímetros porque sus manos se acercan donde en el clip se apoyan; ver NOTAS_ESTUDIO, N18, Parte 6. Medido, brazo/mano:
  // BRAZO 4/2.3 mm en la vista previa y 0 en la publicada, ACTOR 9/4.2, AÑO 7.7/1.4 y 0, AYUDAR 17.4/4.2 y 20/1.9, las demás 0)
  const TOPES = {
    BRAZO: [0.006, 0.004], CABEZA: [0.001, 0.001], "POR-FAVOR": [0.001, 0.001], ABRAZAR: [0.001, 0.001], ACTOR: [0.011, 0.006],
    "AÑO": [0.01, 0.003], GUANTE: [0.001, 0.001], AYUDAR: [0.022, 0.006],
  };
  const malas = [];
  for (const [g, [tBrazo, tMano]] of Object.entries(TOPES)) {
    if (!datos.glosas[g]) continue;
    const d = diferenciaConRonda3(datos, [{ tipo: "glosa", glosa: g }]);
    if (d.brazo > tBrazo) malas.push(`${g}: el brazo ${mm(d.brazo)} mm (tope ${mm(tBrazo)})`);
    if (d.mano > tMano) malas.push(`${g}: la mano ${mm(d.mano)} mm (tope ${mm(tMano)})`);
  }
  const letras = ["H", "O", "L", "A"].filter((l) => datos.letras?.[l]);
  if (letras.length === 4) {
    const d = diferenciaConRonda3(datos, [{ tipo: "deletreo", letras }]);
    if (d.brazo > 0 || d.mano > 0) malas.push(`HOLA: ${mm(d.brazo)} / ${mm(d.mano)} mm`);
  }
  assert.deepEqual(malas, []);
});

test("con los datos de verdad, la forma estable no borra formas reales: solo cambia lecturas cortas y dudosas", conDatos, () => {
  // (la revisión de la ronda 4: la primera versión borraba la mano plana de CONSTRUIR, el puño de TLAXCALA y la mano abierta de
  // BOCA. Ahora, en esas, los dedos dibujados son los de la ronda 3; y en todas, lo que se cambia dura FORMA_ESTABLE.corto o menos)
  // (ronda 5: la forma estable de la ronda 4 sola; la que se queda como empieza quita a propósito los intentos de TÍA)
  const datos = JSON.parse(readFileSync(RUTA_REAL, "utf8"));
  const malas = conApagado(["formaInicial"], () => {
    const avatar = A.M.crear(datos);
    const salida = [];
    for (const g of ["CONSTRUIR", "TLAXCALA", "BOCA", "PRIMO", "SAN-LUIS-POTOSI", "FAMILIA", "CLASE", "MAESTRO", "ORDENAR", "TIA", "AYUDAR"]) {
      if (!datos.glosas[g]) continue;
      avatar.fijarVisible(avatar.reposo.pose);
      for (const s of avatar.construirLinea([{ tipo: "glosa", glosa: g }])) s.preparar?.();
      const clip = avatar.clips.get(g);
      for (const m of [0, 1]) if (clip.some((c) => c.dedosRegla?.[m])) salida.push(`${g} ${m ? "der" : "izq"}`);
    }
    return salida;
  });
  assert.deepEqual(malas, [], "la forma estable cambió los dedos de una forma real");
});
