// P4 sobre el ensamble de la página, con las sesiones propias (webcam real, cortes del grabador).
//
// Para cada persona: top-1 del modelo tal cual (k = 0) y después de adaptar su capa de salida
// con k repeticiones por glosa, con la misma función que usa la página (adaptarSalida). Se
// evalúa en las repeticiones restantes de esa persona; se repite con varias semillas.
// Solo cuentan las glosas que el modelo conoce. Como la adaptación solo ve las glosas de la
// persona, se reporta también el top-1 compitiendo solo entre ellas (la referencia justa).
// Además, entre personas: adaptar con una y evaluar a otra en las glosas comunes.
//
// Uso (desde estudiantes/lsm_manos):
//   node herramientas/adaptacion_propios.mjs modelos/palabras.json salida.json sesion1.json ... \
//     --persona p3t1=bernardo --persona p3t2=bernardo ...
// Sin --persona, la persona es el alias de la sesión.

import { readFileSync, writeFileSync } from "node:fs";
import { basename } from "node:path";
import { pathToFileURL } from "node:url";

import { adaptarSalida } from "../web/adaptar.js";
import { adelanteExtracciones, descompactar, salida } from "../web/gru.js";
import { cuadrosAEntrada, extraccionesDeSena, secuencia } from "../web/secuencias.js";

export const KS = [0, 1, 2, 5];
const SEMILLAS = 5;

/** Generador congruencial: el sorteo de ejemplos se repite igual en cada corrida. */
function azar(semilla) {
  let s = semilla * 2654435761 + 1;
  return () => {
    s = (s * 1103515245 + 12345) % 2147483648;
    return s / 2147483648;
  };
}

function barajar(lista, r) {
  const a = [...lista];
  for (let i = a.length - 1; i > 0; i--) {
    const j = Math.floor(r() * (i + 1));
    [a[i], a[j]] = [a[j], a[i]];
  }
  return a;
}

/** Mano dominante de la persona: la que más se mueve en la mayoría de sus muestras. */
function dominanteDe(muestras) {
  const votos = [0, 0];
  for (const m of muestras) votos[cuadrosAEntrada(m.cuadros, m.aspecto).dominante] += 1;
  return votos[1] >= votos[0] ? 1 : 0;
}

/** {resumen, k} de cada muestra, como la página al cerrar una seña (TraductorEnVivo.cerrarSena). */
export function representar(modelo, muestras, dominante) {
  return muestras.map((m) => {
    const vistas = (modelo.extracciones?.length ?? 1) > 1 ? extraccionesDeSena(m.cuadros) : [m.cuadros];
    const xs = vistas.map((c) => secuencia(c, m.aspecto, dominante));
    return { resumen: adelanteExtracciones(modelo, xs).resumen, k: modelo.glosas.indexOf(m.glosa), glosa: m.glosa };
  });
}

const top = (p, k, n) => p.map((v, i) => [v, i]).sort((a, b) => b[0] - a[0]).slice(0, n).some(([, i]) => i === k);

/** Proporción de aciertos en el top-n; con `glosas`, solo compiten esas clases. */
function exactitud(params, tau, ejemplos, n, glosas = null) {
  const recortar = (p) => (glosas ? p.map((v, i) => (glosas.has(i) ? v : -1)) : p);
  const aciertos = ejemplos.filter((e) => top(recortar(salida(params.V, params.c, e.resumen, tau)), e.k, n));
  return ejemplos.length ? aciertos.length / ejemplos.length : null;
}

/** Top-1 y top-5 medios por k: adapta con k repeticiones por glosa y evalúa en el resto. */
export function curvaDeAdaptacion(modelo, ejemplos, { ks = KS, semillas = SEMILLAS } = {}) {
  const porGlosa = new Map();
  for (const e of ejemplos) porGlosa.set(e.k, [...(porGlosa.get(e.k) ?? []), e]);
  const tau = modelo.temperatura ?? 1;
  // Adaptar solo con las glosas de la persona las favorece frente a las demás; la referencia
  // justa es el modelo sin adaptar compitiendo únicamente entre esas mismas glosas.
  const suyas = new Set(porGlosa.keys());
  const curva = {};
  for (const k of ks) {
    const corridas = [];
    for (let s = 0; s < (k === 0 ? 1 : semillas); s++) {
      const r = azar(s);
      const adaptar = [];
      const evaluar = [];
      for (const lista of porGlosa.values()) {
        if (lista.length <= k) continue; // sin repeticiones de sobra para evaluar
        const orden = barajar(lista, r);
        adaptar.push(...orden.slice(0, k));
        evaluar.push(...orden.slice(k));
      }
      const params = k === 0 ? modelo.params : adaptarSalida(modelo, adaptar);
      corridas.push({
        top1: exactitud(params, tau, evaluar, 1),
        top5: exactitud(params, tau, evaluar, 5),
        top1_solo_sus_glosas: exactitud(params, tau, evaluar, 1, suyas),
        n: evaluar.length,
      });
    }
    if (!corridas[0].n) { curva[k] = null; continue; } // nadie tiene más de k repeticiones
    const media = (campo) => corridas.reduce((s, c) => s + c[campo], 0) / corridas.length;
    curva[k] = {
      top1: media("top1"), top5: media("top5"), top1_solo_sus_glosas: media("top1_solo_sus_glosas"),
      senas_evaluadas: media("n"), semillas: corridas.length,
    };
  }
  return curva;
}

/**
 * Adapta con todas las muestras de una persona y evalúa a otra en las glosas que ambas
 * grabaron: mide si lo aprendido de una webcam le sirve a alguien más (brecha de dominio
 * fotos de UAEMex → webcam) y no solo a quien lo grabó.
 */
export function transferencia(modelo, deQuien, aQuien) {
  const suyas = new Set(deQuien.map((e) => e.k));
  const evaluar = aQuien.filter((e) => suyas.has(e.k));
  if (!evaluar.length) return null;
  const tau = modelo.temperatura ?? 1;
  const params = adaptarSalida(modelo, deQuien);
  return {
    glosas_comunes: new Set(evaluar.map((e) => e.k)).size,
    senas_evaluadas: evaluar.length,
    top1_sin_adaptar: exactitud(modelo.params, tau, evaluar, 1),
    top1_adaptado: exactitud(params, tau, evaluar, 1),
    top1_sin_adaptar_solo_glosas_adaptadas: exactitud(modelo.params, tau, evaluar, 1, suyas),
    top1_adaptado_solo_glosas_adaptadas: exactitud(params, tau, evaluar, 1, suyas),
  };
}

function leerArgumentos(argv) {
  const [modeloRuta, salidaRuta, ...resto] = argv;
  const sesiones = [];
  const personas = {};
  for (let i = 0; i < resto.length; i++) {
    if (resto[i] === "--persona") {
      const [alias, persona] = resto[++i].split("=");
      personas[alias] = persona;
    } else sesiones.push(resto[i]);
  }
  return { modeloRuta, salidaRuta, sesiones, personas };
}

function principal() {
  const { modeloRuta, salidaRuta, sesiones, personas } = leerArgumentos(process.argv.slice(2));
  const modelo = descompactar(JSON.parse(readFileSync(modeloRuta)));
  const porPersona = new Map();
  const fuera = new Set();
  for (const ruta of sesiones) {
    const sesion = JSON.parse(readFileSync(ruta));
    const persona = personas[sesion.alias] ?? sesion.alias;
    for (const m of sesion.muestras) {
      if (!modelo.glosas.includes(m.glosa)) { fuera.add(m.glosa); continue; }
      porPersona.set(persona, [...(porPersona.get(persona) ?? []), { ...m, aspecto: sesion.aspecto }]);
    }
  }
  const resultado = {
    que_es: "P4 sobre el ensamble de la página: top-1 con sesiones propias antes y después de adaptar "
      + "la capa de salida con k repeticiones por glosa (web/adaptar.js), evaluado en las demás repeticiones.",
    modelo: basename(modeloRuta),
    sesiones: sesiones.map((s) => basename(s)),
    glosas_fuera_del_modelo: [...fuera].sort(),
    por_persona: {},
  };
  const representados = new Map();
  for (const [persona, muestras] of porPersona) {
    const ejemplos = representar(modelo, muestras, dominanteDe(muestras));
    representados.set(persona, ejemplos);
    resultado.por_persona[persona] = {
      muestras: ejemplos.length,
      glosas: new Set(ejemplos.map((e) => e.glosa)).size,
      curva: curvaDeAdaptacion(modelo, ejemplos),
    };
    console.log(persona, JSON.stringify(resultado.por_persona[persona]));
  }
  resultado.entre_personas = {};
  for (const [a, deQuien] of representados) {
    for (const [b, aQuien] of representados) {
      if (a === b) continue;
      const t = transferencia(modelo, deQuien, aQuien);
      if (t) resultado.entre_personas[`${a}->${b}`] = t;
    }
  }
  console.log(JSON.stringify(resultado.entre_personas));
  writeFileSync(salidaRuta, JSON.stringify(resultado, null, 2));
}

if (import.meta.url === pathToFileURL(process.argv[1]).href) principal();
