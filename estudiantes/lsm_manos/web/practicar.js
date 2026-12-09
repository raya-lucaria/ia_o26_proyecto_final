// Pantalla de la práctica guiada: une practica.js (la lógica), el avatar (cómo se hace la
// seña), la descripción sacada del clip y la adaptación de la capa de salida.

import { describirSena } from "./descripcion_sena.js";
import { glosasPracticables, SesionDePractica, textoDeProgreso } from "./practica.js";

const ANIMACIONES = "../modelos/animaciones.json";
const ANIMACIONES_PRUEBA = "fixtures/animaciones_prueba.json";
const SEGUNDOS_DE_CUENTA = 3;
const ESPERA_SENA_MS = 10000; // tiempo para empezar la seña después de «¡Ahora!»
const ESPERA_EXTRA_MS = 1500; // si a la hora la persona sigue señando, se le da un poco más
const VELOCIDAD_LENTA = 0.6;
const FASES = ["elegir", "mirar", "cuenta", "resultado"];
const PASO_DE_FASE = { elegir: "paso-elegir", mirar: "paso-mirar", cuenta: "paso-hacer", haciendo: "paso-hacer", resultado: "paso-resultado" };

const $ = (id) => document.getElementById(id);

async function leerJSON(ruta) {
  const r = await fetch(ruta, { cache: "no-cache" }); // ver cargarJSON en senas.js
  if (!r.ok) throw new Error(`no encontré ${ruta} (${r.status})`);
  return r.json();
}

/** Las animaciones y su dirección completa (el worker del avatar las lee él mismo de ahí; N18, Parte 8). */
async function cargarAnimaciones() {
  const con = async (ruta) => ({ datos: await leerJSON(ruta), fuente: new URL(ruta, location.href).href });
  try {
    return await con(ANIMACIONES);
  } catch {
    $("aviso-sintetico").hidden = false;
    return con(ANIMACIONES_PRUEBA);
  }
}

function porcentaje(p) {
  return `${(100 * p).toFixed(0)} %`;
}

/**
 * traductor: TraductorEnVivo; adaptacion: Adaptacion (compartida con el modo libre);
 * camaraEncendida(): bool; alCambiarAdaptacion(): avisa al resto de la página.
 */
export function crearPractica({ traductor, adaptacion, vocabulario, camaraEncendida, alCambiarAdaptacion, avisar }) {
  let sesion = null;
  let avatar = null;
  let animaciones = null;
  let preparando = null;
  let temporizadores = [];
  const significado = (glosa) => sesion.lista.find((p) => p.glosa === glosa)?.significado ?? glosa;

  function cancelarTemporizadores() {
    temporizadores.forEach(clearTimeout);
    temporizadores = [];
    $("cuenta").hidden = true;
    $("pedido").hidden = true;
  }

  function despues(ms, accion) {
    temporizadores.push(setTimeout(accion, ms));
  }

  // ---- Pantalla ----

  function mostrarPasos() {
    const actual = FASES.indexOf(sesion.fase === "haciendo" ? "cuenta" : sesion.fase);
    for (const [fase, id] of Object.entries(PASO_DE_FASE)) {
      if (fase !== "haciendo") $(id).classList.toggle("inactivo", FASES.indexOf(fase) > Math.max(actual, 2));
    }
    const ocupado = sesion.fase === "cuenta" || sesion.fase === "haciendo";
    $("listo").disabled = ocupado || !sesion.objetivo;
    $("listo").textContent = ocupado ? "Haz la seña…" : "Estoy listo";
    $("palabra").disabled = ocupado;
    $("sugerir").disabled = ocupado;
    $("ver").disabled = !sesion.objetivo;
    $("siguiente").disabled = sesion.fase !== "resultado";
    $("repetir").disabled = sesion.fase !== "resultado";
    $("deshacer").disabled = sesion.fase !== "resultado";
  }

  function mostrarProgreso() {
    const progreso = sesion.progreso;
    const { avance, medida } = textoDeProgreso(progreso, adaptacion.ejemplos.length);
    $("avance").textContent = avance;
    $("medida").textContent = medida;
    $("barra-avance").max = progreso.meta;
    $("barra-avance").value = Math.min(progreso.practicadas, progreso.meta);
  }

  function llenarSelect() {
    const grupos = new Map();
    for (const p of sesion.lista) {
      if (!grupos.has(p.tema)) grupos.set(p.tema, []);
      grupos.get(p.tema).push(p);
    }
    $("palabra").replaceChildren(...[...grupos].map(([tema, palabras]) => {
      const grupo = document.createElement("optgroup");
      grupo.label = tema;
      grupo.append(...palabras.map((p) => new Option(`${p.significado} (${p.glosa})`, p.glosa)));
      return grupo;
    }));
  }

  function fila(titulo, texto) {
    const dt = document.createElement("dt");
    dt.textContent = titulo;
    const dd = document.createElement("dd");
    dd.textContent = texto;
    return [dt, dd];
  }

  function mostrarDescripcion(glosa) {
    const clip = animaciones.glosas[glosa];
    const d = describirSena(clip, { cuerpoIndices: animaciones.cuerpo_indices, letras: animaciones.letras ?? {} });
    const forma = d.letra ? `${d.forma} Se parece a la letra «${d.letra}» del alfabeto.` : d.forma;
    $("descripcion").replaceChildren(
      ...fila("Significa", vocabulario.glosas[glosa]?.sinonimos?.join(", ") ?? significado(glosa)),
      ...fila("Manos", d.manos),
      ...fila("Forma de la mano", forma),
      ...fila("Lugar", d.lugar),
      ...fila("Movimiento", d.movimiento),
    );
    $("credito").textContent = `${animaciones.sintetico ? "Animación sintética, no es una seña real." : d.credito} `
      + "Descripción automática a partir de esa grabación: es aproximada; fíjate sobre todo en el avatar.";
  }

  function demostrar() {
    avatar.velocidad = $("lento").checked ? VELOCIDAD_LENTA : 1;
    avatar.reproducir([{ tipo: "glosa", glosa: sesion.objetivo }]);
  }

  function mostrarObjetivo() {
    const glosa = sesion.objetivo;
    $("palabra").value = glosa;
    $("objetivo").textContent = `«${significado(glosa)}» (${glosa})`;
    $("veredicto").textContent = "Aquí verás qué palabra creyó ver la red.";
    delete $("veredicto").dataset.resultado;
    $("opciones-practica").replaceChildren();
    $("aprendio").textContent = "";
    mostrarDescripcion(glosa);
    demostrar();
    mostrarPasos();
  }

  function mostrarResultado(intento, tipo) {
    const objetivo = `«${significado(intento.glosa)}»`;
    const primera = `«${significado(intento.opciones[0].glosa)}»`;
    const veredicto = $("veredicto");
    if (intento.acierto) {
      veredicto.textContent = `¡Acertó! La red reconoció ${objetivo}.`;
      veredicto.dataset.resultado = "acierto";
    } else if (intento.puesto) {
      veredicto.textContent = `Casi: creyó ver ${primera}; ${objetivo} fue su opción n.º ${intento.puesto}.`;
      veredicto.dataset.resultado = "cerca";
    } else {
      veredicto.textContent = `No la reconoció: creyó ver ${primera}.`;
      veredicto.dataset.resultado = "fallo";
    }
    if (tipo === "no_se") veredicto.textContent += " No estaba segura.";
    $("opciones-practica").replaceChildren(...intento.opciones.map(({ glosa, probabilidad }) => {
      const li = document.createElement("li");
      const caja = document.createElement("div");
      caja.className = `opcion${glosa === intento.glosa ? " correcta" : ""}`;
      const nombre = document.createElement("span");
      nombre.textContent = significado(glosa);
      const barra = document.createElement("span");
      barra.className = "barra";
      const relleno = document.createElement("span");
      relleno.style.width = `${(100 * probabilidad).toFixed(0)}%`;
      barra.append(relleno);
      const valor = document.createElement("span");
      valor.className = "porcentaje";
      valor.textContent = porcentaje(probabilidad);
      caja.append(nombre, barra, valor);
      li.append(caja);
      return li;
    }));
    $("aprendio").textContent = `Guardé este intento como un ejemplo tuyo de ${objetivo} y la red reajustó su `
      + "última capa con todos tus ejemplos. Si el intento salió mal (por ejemplo, hiciste otra seña), deshazlo.";
    mostrarPasos();
  }

  // ---- Acciones ----

  function esperarSena(ms) {
    despues(ms, () => {
      if (sesion.fase !== "haciendo") return;
      if (traductor.segmentador.enSena) {
        esperarSena(ESPERA_EXTRA_MS);
        return;
      }
      sesion.sinSena();
      cancelarTemporizadores();
      avisar("No vi una seña completa. Empieza con las manos abajo, súbelas para señar y bájalas al terminar.");
      mostrarPasos();
    });
  }

  function hacer() {
    if (!camaraEncendida()) {
      avisar("Primero enciende la cámara (botón debajo del video).");
      return;
    }
    if (!sesion.empezarCuenta()) return;
    cancelarTemporizadores();
    $("pedido").textContent = `Haz: «${significado(sesion.objetivo)}»`;
    $("pedido").hidden = false;
    $("cuenta").hidden = false;
    for (let s = SEGUNDOS_DE_CUENTA; s > 0; s--) {
      despues((SEGUNDOS_DE_CUENTA - s) * 1000, () => { $("cuenta").textContent = String(s); });
    }
    despues(SEGUNDOS_DE_CUENTA * 1000, () => {
      traductor.reiniciarSena();
      sesion.empezarAHacer();
      $("cuenta").textContent = "¡Ahora!";
      avisar("Haz la seña y baja las manos al terminar.");
      despues(1000, () => { $("cuenta").hidden = true; });
      esperarSena(ESPERA_SENA_MS);
    });
    mostrarPasos();
  }

  function recibir(evento) {
    if (!sesion) return;
    const intento = sesion.recibir(evento);
    if (!intento) return;
    cancelarTemporizadores();
    intento.ejemplo = adaptacion.agregar(evento.resumen, intento.glosa, "practica");
    alCambiarAdaptacion();
    avisar("Listo. Mira abajo lo que entendió la red.");
    mostrarResultado(intento, evento.tipo);
  }

  function deshacer() {
    const intento = sesion.deshacer();
    if (intento?.ejemplo) adaptacion.quitar(intento.ejemplo);
    alCambiarAdaptacion();
    mostrarObjetivo();
  }

  // Reinicia solo la práctica: las correcciones del modo de traducir se quedan (N11).
  function reiniciar() {
    cancelarTemporizadores();
    sesion.reiniciar();
    adaptacion.olvidar("practica");
    alCambiarAdaptacion();
    sesion.sugerir();
    mostrarObjetivo();
  }

  async function preparar() {
    const { datos, fuente } = await cargarAnimaciones();
    animaciones = datos;
    const { crearAvatar } = await import("./avatar.js");
    avatar = await crearAvatar($("avatar"), animaciones, {}, { fuente, orden: [] });
    const practicables = glosasPracticables(traductor.modelo.glosas, avatar.glosasDisponibles, vocabulario);
    sesion = new SesionDePractica(practicables);
    avatar.prepararGlosas(practicables.map((p) => p.glosa)); // (N18, Parte 8: las de la práctica, en segundo plano)
    llenarSelect();
    $("palabra").addEventListener("change", (e) => {
      sesion.elegir(e.target.value);
      mostrarObjetivo();
    });
    $("sugerir").addEventListener("click", () => {
      sesion.sugerir();
      mostrarObjetivo();
    });
    $("ver").addEventListener("click", demostrar);
    $("lento").addEventListener("change", () => { avatar.velocidad = $("lento").checked ? VELOCIDAD_LENTA : 1; });
    $("listo").addEventListener("click", hacer);
    $("repetir").addEventListener("click", hacer);
    $("siguiente").addEventListener("click", () => {
      sesion.sugerir();
      mostrarObjetivo();
    });
    $("deshacer").addEventListener("click", deshacer);
    $("reiniciar").addEventListener("click", reiniciar);
    sesion.sugerir();
    mostrarObjetivo();
    mostrarProgreso();
  }

  return {
    /** Se abre la pestaña: toda seña va a la GRU (sin deletreo) y se carga el avatar una vez. */
    activar() {
      traductor.deletrear = false;
      preparando ??= preparar().catch((error) => {
        avisar(`No pude preparar la práctica: ${error.message}`);
        console.error(error);
      });
      return preparando;
    },
    desactivar() {
      traductor.deletrear = true;
      if (!sesion) return;
      cancelarTemporizadores();
      sesion.sinSena();
      mostrarPasos();
    },
    recibir,
    mostrarProgreso: () => sesion && mostrarProgreso(),
  };
}
