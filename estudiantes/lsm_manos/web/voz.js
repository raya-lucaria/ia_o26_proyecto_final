// Voz (o texto) → texto_a_glosas.js → avatar.js.
//
// Las animaciones reales salen de Python (modelos/animaciones.json, no se sube a
// git); si faltan, la página usa las sintéticas de fixtures/ y lo avisa.
// N18, Parte 8: las señas se preparan en un worker (segundo_plano.js); en cuanto se conoce el texto (mientras se
// escribe o se dicta) se le piden sus glosas, para que al darle «Señar» ya estén.

import { crearAvatar } from "./avatar.js";
import { crearDiccionario, deletrearSinAnimacion, glosasALinea, textoAGlosas } from "./texto_a_glosas.js";

const ANIMACIONES = "../modelos/animaciones.json";
const ANIMACIONES_PRUEBA = "fixtures/animaciones_prueba.json";
const VOCABULARIO = "vocabulario.json";

const $ = (id) => document.getElementById(id);
const estado = $("estado");
const listaGlosas = $("glosas");
const botonMicrofono = $("microfono");
const botonRepetir = $("repetir");
const parcial = $("parcial");

async function leerJSON(ruta) {
  const respuesta = await fetch(ruta, { cache: "no-cache" }); // ver cargarJSON en senas.js
  if (!respuesta.ok) throw new Error(`no encontré ${ruta} (${respuesta.status})`);
  return respuesta.json();
}

/** Las animaciones y su dirección completa (el worker del avatar las lee él mismo de ahí). */
async function cargarAnimaciones() {
  const con = async (ruta) => ({ datos: await leerJSON(ruta), fuente: new URL(ruta, location.href).href });
  try {
    return await con(ANIMACIONES);
  } catch {
    $("aviso-sintetico").hidden = false;
    return con(ANIMACIONES_PRUEBA);
  }
}

function chip(token) {
  const li = document.createElement("li");
  li.className = token.tipo;
  if (token.tipo === "glosa") {
    li.textContent = token.glosa;
    return li;
  }
  li.textContent = token.letras.join("");
  const detalle = document.createElement("small");
  detalle.textContent = token.glosa ? ` (${token.glosa}, sin animación)` : " (deletreo)";
  li.append(detalle);
  return li;
}

function mostrarGlosas(tokens) {
  listaGlosas.replaceChildren(...tokens.map(chip));
  $("linea").textContent = glosasALinea(tokens);
}

function resaltar(indice) {
  [...listaGlosas.children].forEach((li, i) => li.classList.toggle("actual", i === indice));
}

function mostrarLetra(letra, nota) {
  $("letra").textContent = letra ?? "";
  $("nota-letra").textContent = nota ?? "";
}

/** Frases pendientes: la voz continua puede dictar otra mientras el avatar seña. */
function crearCola(avatar, diccionario) {
  const pendientes = [];
  let ocupado = false;
  let ultimos = [];
  let mensaje = "";

  function reproducir(tokens) {
    ultimos = tokens;
    ocupado = true;
    mostrarGlosas(tokens);
    botonRepetir.disabled = false;
    mensaje = `Señando ${tokens.length} ${tokens.length === 1 ? "glosa" : "glosas"}.`;
    estado.textContent = mensaje;
    avatar.reproducir(tokens);
  }

  const tokensDe = (texto) => deletrearSinAnimacion(textoAGlosas(texto, diccionario), avatar.glosasDisponibles);
  /** (Parte 8) Que el worker vaya preparando las glosas de un texto que todavía no se manda. */
  const anticipar = (texto) => avatar.prepararGlosas(tokensDe(texto).filter((t) => t.tipo === "glosa").map((t) => t.glosa));

  return {
    anticipar,
    /** (Parte 8) El avatar espera lo que prepara el worker, o ya siguió. */
    alPreparar(esperando) {
      if (ocupado) estado.textContent = esperando ? "Preparando las señas…" : mensaje;
    },
    agregar(texto) {
      const tokens = tokensDe(texto);
      if (tokens.length === 0) {
        estado.textContent = "No encontré nada que señar en ese texto.";
        return;
      }
      if (ocupado) {
        pendientes.push(tokens);
        anticipar(texto); // (Parte 8: la frase que espera turno se va preparando)
      } else {
        reproducir(tokens);
      }
    },
    repetir: () => reproducir(ultimos),
    alTerminar() {
      ocupado = false;
      resaltar(null);
      if (pendientes.length) reproducir(pendientes.shift());
      else estado.textContent = "Listo. Habla o escribe otra frase.";
    },
  };
}

function prepararMicrofono(alDecir, alOir = null, alEscuchar = null) {
  const Reconocimiento = window.SpeechRecognition ?? window.webkitSpeechRecognition;
  if (!Reconocimiento) {
    botonMicrofono.disabled = true;
    botonMicrofono.textContent = "Voz no disponible";
    $("nota-voz").textContent = "Este navegador no tiene reconocimiento de voz: escribe el texto abajo.";
    return;
  }
  const reconocimiento = Object.assign(new Reconocimiento(), { lang: "es-MX", interimResults: true, continuous: true });
  let escuchando = false;

  const cambiar = (activo) => {
    escuchando = activo;
    alEscuchar?.(activo);
    botonMicrofono.setAttribute("aria-pressed", String(activo));
    botonMicrofono.textContent = activo ? "Dejar de escuchar" : "Hablar";
  };

  reconocimiento.addEventListener("result", (evento) => {
    let provisional = "";
    for (let i = evento.resultIndex; i < evento.results.length; i++) {
      const texto = evento.results[i][0].transcript;
      if (evento.results[i].isFinal) alDecir(texto);
      else provisional += texto;
    }
    parcial.textContent = provisional;
    if (provisional) alOir?.(provisional); // (Parte 8: lo que se va oyendo, para ir preparando sus señas)
  });
  reconocimiento.addEventListener("end", () => cambiar(false));
  reconocimiento.addEventListener("error", (evento) => {
    estado.textContent = `El reconocimiento de voz falló: ${evento.error}. Puedes escribir el texto.`;
  });

  botonMicrofono.addEventListener("click", () => {
    if (escuchando) {
      reconocimiento.stop();
      return;
    }
    reconocimiento.start();
    cambiar(true);
    estado.textContent = "Escuchando…";
  });
}

async function main() {
  let cola = null;
  // (Parte 8) el avatar se arma en trozos y la página responde mientras carga: «Señar» antes de tiempo no recarga la
  // página, y lo pedido se seña en cuanto el avatar está listo
  let pedidoAlCargar = null;
  $("formulario").addEventListener("submit", (evento) => {
    evento.preventDefault();
    if (cola) cola.agregar($("texto").value);
    else pedidoAlCargar = $("texto").value;
  });
  const [vocabulario, { datos: animaciones, fuente }] = await Promise.all([leerJSON(VOCABULARIO), cargarAnimaciones()]);
  const diccionario = crearDiccionario(vocabulario);
  // (Parte 8) en ratos libres el worker prepara las glosas en orden de uso probable: las del ejemplo de la caja de texto
  // y luego las del vocabulario en su orden (saludos primero)
  const ejemplo = textoAGlosas($("texto").placeholder, diccionario).filter((t) => t.tipo === "glosa").map((t) => t.glosa);
  const orden = [...new Set([...ejemplo, ...Object.keys(vocabulario.glosas)])];
  const avatar = await crearAvatar($("lienzo"), animaciones, {
    alCambiarToken: resaltar,
    alCambiarLetra: mostrarLetra,
    alTerminar: () => cola.alTerminar(),
    alPreparar: (esperando) => cola.alPreparar(esperando),
  }, { fuente, orden });
  cola = crearCola(avatar, diccionario);

  botonRepetir.addEventListener("click", () => cola.repetir());
  // (Parte 8) Mientras se escribe, el worker prepara las glosas de lo escrito y no otras en sus ratos libres
  let anticipo = null;
  $("texto").addEventListener("input", (evento) => {
    clearTimeout(anticipo);
    const texto = evento.target.value;
    // cada palabra completa en cuanto se teclea el espacio (si solo se esperaran 250 ms sin teclear, escribiendo seguido
    // no se pediría nada hasta el final); la última, 250 ms después de la última tecla
    if (/\s$/.test(texto)) cola.anticipar(texto);
    else anticipo = setTimeout(() => cola.anticipar(texto), 250);
  });
  $("texto").addEventListener("focus", () => avatar.prepararEnRatosLibres(false));
  $("texto").addEventListener("blur", () => avatar.prepararEnRatosLibres(true));
  $("velocidad").addEventListener("input", (evento) => {
    avatar.velocidad = Number(evento.target.value);
    $("valor-velocidad").textContent = `${Number(evento.target.value).toFixed(1)}×`;
  });
  prepararMicrofono((texto) => {
    $("texto").value = texto.trim();
    cola.agregar(texto);
  }, (provisional) => cola.anticipar(provisional), (escuchando) => avatar.prepararEnRatosLibres(!escuchando));

  const conSena = avatar.glosasDisponibles.size;
  estado.textContent = `Listo: ${Object.keys(vocabulario.glosas).length} glosas en el vocabulario, ${conSena} con animación.`;
  if (pedidoAlCargar !== null) cola.agregar(pedidoAlCargar);
}

main().catch((error) => {
  estado.textContent = `Error al cargar: ${error.message}`;
  console.error(error);
});
