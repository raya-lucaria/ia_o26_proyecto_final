// N18, Parte 8 · Preparar las señas en segundo plano (del lado de la página).
//
// Planear un clip (la mano, los dedos, la regla del cuerpo) y resolver una transición tarda de 0.1 a 1.3 s en node; en
// un teléfono lento, hecho en el hilo principal, trababa la animación. Aquí la página arma su línea de tiempo como
// siempre (preparar.js) y le pide a un Web Worker (preparar_worker.js) que la prepare: el worker arma la misma línea
// (los mismos tokens, desde la misma pose), prepara cada segmento en orden y manda lo que calculó; la página solo lo
// pone en su línea (instalar) y al dibujar interpola. Mientras un segmento no llega, avatar.js deja quieto al avatar
// (listo). Sin Worker, o si el worker falla, todo se prepara en el hilo principal como antes (enSegundoPlano: false).
// Al cargar, la página arma sus clips sin planear en trozos (crearSegundoPlanoPorPartes): de corrido tardaba 1 s en un
// teléfono lento.

import { OPCIONES_CRUCES } from "./colision.js";
import { OPCIONES_MANO } from "./limites.js";
import { crearPreparacion, crearPreparacionPorPartes, huellaDeDatos } from "./preparar.js";
import { ACTIVAS, OPCIONES_SENALAR } from "./senalar.js";

const URL_WORKER = new URL("./preparar_worker.js", import.meta.url);

/** Los interruptores de los módulos tal como están en la página, para que el worker prepare con los mismos. */
export function opcionesDeModulos() {
  return { mano: { ...OPCIONES_MANO }, cruces: { ...OPCIONES_CRUCES }, senalar: { ...OPCIONES_SENALAR }, activas: [...ACTIVAS] };
}

/**
 * Lo de crearPreparacion (esqueleto, reposo, clips…) más quién prepara. `opciones`: {fuente (dirección de las
 * animaciones: el worker las lee él mismo; sin ella se le mandan los datos), orden (glosas en orden de uso probable, para
 * los ratos libres), segundoPlano (false: sin worker), Worker (el constructor; por omisión el del navegador), urlWorker,
 * alFallar(motivo) (el worker falló y se sigue en el hilo principal)}.
 * Devuelve {…, construirLinea(tokens, visible), listo(segmento), prepararGlosas(glosas), enEspera(activa), cuentas(),
 * cerrar(), enSegundoPlano}.
 */
export function crearSegundoPlano(datos, opciones = {}) {
  return abrir(datos, opciones)(crearPreparacion(datos));
}

/** Lo mismo, pero la página arma sus clips en trozos (crearPreparacionPorPartes) mientras el worker ya empieza. */
export async function crearSegundoPlanoPorPartes(datos, opciones = {}) {
  const con = abrir(datos, opciones);
  return con(await crearPreparacionPorPartes(datos, opciones.porPartes));
}

/** Abre el worker (si se puede) y devuelve con(prep): lo de arriba, ya con la preparación de la página. */
function abrir(datos, opciones) {
  const { fuente = null, orden = null, Worker = globalThis.Worker, urlWorker = URL_WORKER, alFallar = null } = opciones;
  let prep = null;
  let worker = null;
  let linea = null;
  let siguienteId = 0;
  const guardadas = new Map(); // transiciones entre poses de siempre que ya mandó el worker, por su nombre (segmento.clave)
  const esperanCuentas = [];

  function sinWorker(motivo) {
    if (!worker) return;
    try {
      worker.terminate();
    } catch {
      // (ya estaba cerrado)
    }
    worker = null;
    for (const r of esperanCuentas.splice(0)) r(null);
    alFallar?.(motivo);
  }

  function recibir(m) {
    if (!worker || !m) return;
    if (m.tipo === "error") {
      sinWorker(m.mensaje);
      return;
    }
    if (m.tipo === "cuentas") {
      esperanCuentas.shift()?.(m.cuentas);
      return;
    }
    if (m.tipo !== "segmento" || !prep) return;
    if (m.clave && m.transicion !== undefined) guardadas.set(m.clave, m.transicion);
    // El clip planeado sirve aunque la frase ya no sea esta: es el mismo para cualquier frase.
    if (m.clip && prep.clips.has(m.clip.glosa) && !prep.clips.listo(m.clip.glosa)) prep.clips.instalar(m.clip.glosa, m.clip.clip);
    if (!linea || m.id !== linea.id) return; // (de una frase anterior)
    const s = linea[m.k];
    if (m.n !== linea.length || !s || m.dur !== s.dur) {
      sinWorker("el worker armó otra línea de tiempo");
      return;
    }
    if (m.transicion !== undefined && s.resultado?.() === null) s.instalar(m.transicion);
    if (m.muestras !== undefined && s.corrida && !s.corrida.muestras) s.corrida.muestras = m.muestras;
  }

  if (opciones.segundoPlano !== false && typeof Worker === "function") {
    try {
      worker = new Worker(urlWorker, { type: "module" });
      worker.onmessage = (e) => recibir(e.data);
      worker.onerror = (e) => {
        e?.preventDefault?.();
        sinWorker(`el worker falló: ${e?.message || "no pude cargar preparar_worker.js (o falló al empezar)"}`);
      };
      worker.onmessageerror = () => sinWorker("no pude leer un mensaje del worker");
      worker.postMessage({
        tipo: "iniciar", ...(fuente ? { fuente } : { datos }), huella: huellaDeDatos(datos),
        orden: (orden ?? Object.keys(datos.glosas)).filter((g) => g in datos.glosas), opciones: opcionesDeModulos(),
      });
    } catch (error) {
      worker = null;
      alFallar?.(`no pude abrir el worker: ${error?.message ?? error}`);
    }
  }

  return (preparacion) => ({
    ...(prep = preparacion),
    get enSegundoPlano() {
      return worker !== null;
    },
    /** La línea de tiempo de `tokens` desde la pose `visible` (la que el avatar tiene en pantalla); el worker la prepara. */
    construirLinea(tokens, visible = prep.reposo.pose) {
      prep.fijarVisible(visible);
      linea = prep.construirLinea(tokens);
      linea.id = ++siguienteId;
      if (!worker) return linea;
      // las transiciones que ya llegaron en otra frase se ponen ya, y el worker no las vuelve a preparar
      const yaListos = [];
      linea.forEach((s, k) => {
        if (s.clave && guardadas.has(s.clave)) {
          s.instalar(guardadas.get(s.clave));
          yaListos.push(k);
        }
      });
      worker.postMessage({ tipo: "frase", id: linea.id, tokens, inicio: visible === prep.reposo.pose ? null : visible, yaListos });
      return linea;
    },
    /** Si dibujar el segmento no espera al worker. Sin worker, siempre: se prepara aquí al dibujarlo (como antes). */
    listo: (segmento) => worker === null || segmento.listo(),
    /** Que el worker vaya planeando estas glosas (p. ej. las de lo que se está escribiendo), después de la frase actual. */
    prepararGlosas(glosas) {
      worker?.postMessage({ tipo: "glosas", glosas: glosas.filter((g) => prep.clips.has(g)) });
    },
    /** Que el worker planee o no las demás glosas en sus ratos libres (no mientras la página no se ve). */
    enEspera(activa) {
      worker?.postMessage({ tipo: "espera", activa: Boolean(activa) });
    },
    /** (Para las pruebas) cuántas veces el worker planeó cada clip y preparó segmentos; null sin worker. */
    cuentas() {
      if (!worker) return Promise.resolve(null);
      return new Promise((r) => {
        esperanCuentas.push(r);
        worker.postMessage({ tipo: "cuentas" });
      });
    },
    cerrar() {
      const w = worker;
      worker = null;
      w?.terminate();
    },
  });
}
