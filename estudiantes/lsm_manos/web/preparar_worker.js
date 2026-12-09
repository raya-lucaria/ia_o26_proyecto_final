// N18, Parte 8 · El Web Worker que prepara las señas (la página habla con él desde segundo_plano.js). Mensajes:
//   {tipo: "iniciar", fuente | datos, huella, orden, opciones}: lee las animaciones él mismo (fetch: ni la lectura ni la
//      copia pasan por el hilo principal), revisa que sean las de la página (huella) y arma lo mismo que ella
//      (crearPreparacion), con los mismos interruptores;
//   {tipo: "frase", id, tokens, inicio}: arma la misma línea que la página (desde `inicio`, o el reposo si es null) y
//      prepara sus segmentos en orden; de cada uno manda {tipo: "segmento", id, k, n, dur} con lo calculado: la
//      transición (`transicion`), el clip planeado la primera vez que sale una glosa (`clip`) y el codo de una corrida de
//      letras (`muestras`); una transición entre poses de siempre lleva su nombre (`clave`) y no se prepara si la página ya
//      la tiene (`yaListos`). Una frase nueva deja la anterior; lo ya planeado se queda;
//   {tipo: "glosas", glosas}: planea esos clips después de la frase (p. ej. las glosas de lo que se está escribiendo);
//   {tipo: "espera", activa}: en ratos libres planea las demás glosas en el orden de `orden` (la página lo apaga cuando
//      no se ve);
//   {tipo: "cuentas"}: cuántas veces planeó cada clip y cuántos segmentos preparó (para las pruebas).
// Cada paso (un segmento o un clip) es una tarea: entre uno y otro se atienden los mensajes que llegaron.

import { OPCIONES_CRUCES } from "./colision.js";
import { OPCIONES_MANO } from "./limites.js";
import { crearPreparacion, huellaDeDatos } from "./preparar.js";
import { ACTIVAS, OPCIONES_SENALAR } from "./senalar.js";

async function leerJSON(ruta) {
  const respuesta = await fetch(ruta, { cache: "no-cache" }); // (la misma que leyó la página: viene del caché)
  if (!respuesta.ok) throw new Error(`el worker no encontró ${ruta} (${respuesta.status})`);
  return respuesta.json();
}

/** Los interruptores de la página (opcionesDeModulos de segundo_plano.js). */
function aplicarOpciones(opciones) {
  if (!opciones) return;
  Object.assign(OPCIONES_MANO, opciones.mano);
  Object.assign(OPCIONES_CRUCES, opciones.cruces);
  Object.assign(OPCIONES_SENALAR, opciones.senalar);
  if (opciones.activas) {
    ACTIVAS.clear();
    for (const g of opciones.activas) ACTIVAS.add(g);
  }
}

/**
 * Atiende los mensajes de la página; `enviar(mensaje)` responde. `programar(f)`: cómo se agenda el siguiente paso
 * (por omisión setTimeout 0); `leer(fuente)`: cómo se leen las animaciones. Devuelve atender(mensaje).
 */
export function atenderPedidos(enviar, { programar = (f) => setTimeout(f, 0), leer = leerJSON } = {}) {
  let prep = null;
  let frase = null; // {id, linea, k}
  let pedidas = [];
  let orden = [];
  let enEspera = true;
  let programado = false;
  let fallo = false;
  const antesDeCargar = [];
  const enviados = new Set(); // glosas cuyo clip ya se mandó
  const cuentas = { clips: {}, segmentos: 0 };

  const fallar = (error) => {
    fallo = true;
    enviar({ tipo: "error", mensaje: String(error?.stack ?? error) });
  };

  /** Planea el clip de `glosa` si hace falta; true si lo planeó. */
  function planear(glosa) {
    if (!prep.clips.has(glosa) || prep.clips.listo(glosa)) return false;
    prep.clips.get(glosa);
    return true;
  }

  function prepararSegmento() {
    const { id, linea, yaListos } = frase;
    const k = frase.k++;
    const s = linea[k];
    if (yaListos.has(k)) { // (una transición que la página ya tiene de otra frase)
      if (frase.k >= linea.length) frase = null;
      return;
    }
    s.preparar?.();
    cuentas.segmentos++;
    const m = { tipo: "segmento", id, k, n: linea.length, dur: s.dur };
    if (s.resultado) Object.assign(m, { transicion: s.resultado(), clave: s.clave });
    if (s.glosa && !enviados.has(s.glosa)) {
      m.clip = { glosa: s.glosa, clip: prep.clips.get(s.glosa) };
      enviados.add(s.glosa);
    }
    if (s.corrida?.primero === k) m.muestras = s.corrida.muestras;
    if (frase.k >= linea.length) frase = null;
    enviar(m);
  }

  function paso() {
    programado = false;
    if (!prep || fallo) return;
    try {
      if (frase) prepararSegmento();
      else {
        let hizo = false;
        while (!hizo && pedidas.length) hizo = planear(pedidas.shift());
        while (!hizo && enEspera && orden.length) hizo = planear(orden.shift());
        if (!hizo) return;
      }
    } catch (error) {
      fallar(error);
      return;
    }
    seguir();
  }

  function seguir() {
    if (programado || !prep || fallo) return;
    programado = true;
    programar(paso);
  }

  async function iniciar(m) {
    const datos = m.datos ?? (await leer(m.fuente));
    const huella = huellaDeDatos(datos);
    if (m.huella && ["glosas", "cuadros", "fps"].some((k) => huella[k] !== m.huella[k])) {
      throw new Error(`las animaciones del worker no son las de la página (${JSON.stringify(huella)} y ${JSON.stringify(m.huella)})`);
    }
    aplicarOpciones(m.opciones);
    prep = crearPreparacion(datos);
    // (para las pruebas: cada vez que de verdad se planea un clip)
    const pedir = prep.clips.get;
    prep.clips.get = (glosa) => {
      if (!prep.clips.listo(glosa)) cuentas.clips[glosa] = (cuentas.clips[glosa] ?? 0) + 1;
      return pedir(glosa);
    };
    orden = [...(m.orden ?? Object.keys(datos.glosas))];
    enviar({ tipo: "listo", ...huella });
  }

  function atender(m) {
    if (fallo) return;
    if (m.tipo === "iniciar") {
      iniciar(m).then(() => {
        for (const x of antesDeCargar.splice(0)) atender(x);
        seguir();
      }, fallar);
      return;
    }
    if (!prep) {
      antesDeCargar.push(m);
      return;
    }
    if (m.tipo === "frase") {
      prep.fijarVisible(m.inicio ?? prep.reposo.pose);
      frase = { id: m.id, linea: prep.construirLinea(m.tokens), k: 0, yaListos: new Set(m.yaListos ?? []) };
    } else if (m.tipo === "glosas") {
      pedidas = [...m.glosas]; // (las de lo último que se escribió)
    } else if (m.tipo === "espera") {
      enEspera = m.activa;
    } else if (m.tipo === "cuentas") {
      enviar({ tipo: "cuentas", cuentas: structuredClone(cuentas) });
      return;
    }
    seguir();
  }
  return atender;
}

// En un worker de verdad (no cuando las pruebas lo importan desde node).
if (typeof WorkerGlobalScope !== "undefined" && globalThis instanceof WorkerGlobalScope) {
  const atender = atenderPedidos((m) => globalThis.postMessage(m));
  globalThis.addEventListener("message", (e) => atender(e.data));
}
