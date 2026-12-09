// Página señas → texto: cámara → MediaPipe (cuerpo y dos manos) → en_vivo.js → pantalla.
// Dos modos sobre la misma cámara: traducir en vivo (aquí) y practicar con guía (practicar.js).
//
// La página se sirve desde la carpeta del proyecto (make demo); los modelos se leen de
// modelos/, que no se sube a git (el README dice cómo generarlos).

import { Adaptacion } from "./adaptar.js";
import { cargarDetectores, cicloDeVideo, encenderCamara, HandLandmarker } from "./camara.js";
import { TraductorEnVivo } from "./en_vivo.js";
import { dibujarEscena, pintarMatriz } from "./dibujo.js";
import { glosasATexto } from "./glosas_a_texto.js";
import { descompactar } from "./gru.js";
import { AVISO_SIN_HOMBROS } from "./secuencias.js";
import { crearPractica } from "./practicar.js";
import { cuadrosDeSesion, reproducir, sesionReservada } from "./reproducir.js";

const RUTAS = {
  palabras: "../modelos/palabras.json",
  letras: "../modelos/pesos.json",
  vocabulario: "vocabulario.json",
};

const $ = (id) => document.getElementById(id);
const video = $("video");
const lienzo = $("puntos");
const estado = $("estado");

const reconocidos = []; // [{ tipo: "glosa", glosa, opciones, resumen } | { tipo: "letra", letra }]
let traductor;
let vocabulario;
let adaptacion;
let practica;
let practicando = false;
let camaraEncendida = false;
let detenerGrabacion = null; // mientras se reproduce una grabación, la función que la detiene

// «no-cache» revalida con el servidor: los modelos se regeneran con el mismo nombre, y una
// copia vieja en caché (p. ej. el palabras.json de antes del ensamble) rompería la página.
async function cargarJSON(ruta) {
  const r = await fetch(ruta, { cache: "no-cache" });
  if (!r.ok) throw new Error(`no encontré ${ruta} (ver «Cómo correrlo» en el README)`);
  return r.json();
}

// ---- Pantalla ----

function frase() {
  return glosasATexto(reconocidos.filter((r) => r.tipo !== "no_se"), vocabulario);
}

function mostrarFrase() {
  const texto = frase();
  $("frase").textContent = texto || "—";
  $("subtitulo").textContent = texto;
}

function mostrarReconocidos() {
  $("reconocidas").replaceChildren(...reconocidos.map((r, i) => {
    const li = document.createElement("li");
    const boton = document.createElement("button");
    boton.className = `ficha ${r.tipo}`;
    boton.textContent = r.tipo === "letra" ? r.letra : r.tipo === "no_se" ? "¿?" : r.glosa;
    boton.title = r.tipo === "letra" ? "Letra deletreada" : "Toca para corregir";
    boton.disabled = r.tipo === "letra";
    boton.addEventListener("click", () => mostrarOpciones(i));
    li.append(boton);
    return li;
  }));
  mostrarFrase();
}

function mostrarOpciones(i) {
  const r = reconocidos[i];
  const lista = $("mejores");
  lista.replaceChildren(...r.opciones.map(({ glosa, probabilidad }) => {
    const li = document.createElement("li");
    const boton = document.createElement("button");
    boton.className = "opcion";
    boton.innerHTML = `<span>${glosa}</span><span class="barra"><span style="width:${(100 * probabilidad).toFixed(0)}%"></span></span>
      <span class="porcentaje">${(100 * probabilidad).toFixed(0)} %</span>`;
    boton.addEventListener("click", () => confirmar(i, glosa));
    li.append(boton);
    return li;
  }));
}

function mostrarAdaptacion() {
  const n = adaptacion.ejemplos.length;
  $("adaptacion").textContent = n === 0 ? "La red todavía no ha aprendido de ti."
    : `La red se adaptó a ti con ${n} ${n === 1 ? "seña tuya" : "señas tuyas"} (de tus correcciones y de la práctica).`;
  $("olvidar").disabled = n === 0;
  practica.mostrarProgreso();
}

/**
 * La persona eligió la glosa correcta: se corrige y la red se adapta a ella. Si ya había
 * corregido esta misma ficha, su ejemplo anterior se reemplaza: una seña, un ejemplo (N11).
 */
function confirmar(i, glosa) {
  const r = reconocidos[i];
  const ejemplo = adaptacion.reemplazar(r.ejemplo ?? null, r.resumen, glosa, "traducir");
  reconocidos[i] = { ...r, tipo: "glosa", glosa, ejemplo };
  mostrarAdaptacion();
  $("mejores").replaceChildren();
  mostrarReconocidos();
}

function olvidar() {
  adaptacion.olvidar();
  mostrarAdaptacion();
}

function atenderEvento(evento) {
  if (evento.tipo !== "letra") {
    pintarMatriz($("entrada"), evento.x, 2);
    pintarMatriz($("estados"), evento.estados, 2);
  }
  if (practicando) {
    practica.recibir(evento);
    return;
  }
  reconocidos.push(evento);
  if (evento.tipo !== "letra") mostrarOpciones(reconocidos.length - 1);
  mostrarReconocidos();
}

function cambiarModo(practicar) {
  practicando = practicar;
  for (const [tab, panel, activo] of [["tab-traducir", "panel-traducir", !practicar], ["tab-practicar", "panel-practicar", practicar]]) {
    $(tab).setAttribute("aria-selected", String(activo));
    $(panel).hidden = !activo;
  }
  $("subtitulo").hidden = practicar;
  if (practicar) practica.activar();
  else practica.desactivar();
}

function mostrarFase() {
  const fase = traductor.letraActual ? `deletreando (${traductor.letraActual})`
    : traductor.segmentador.enSena ? "señando" : "en reposo";
  $("fase").textContent = fase;
  $("fase").dataset.fase = traductor.segmentador.enSena ? "activa" : "reposo";
}

// ---- Ciclo de video ----

function alCuadro(cuadro, aspecto = video.videoWidth / video.videoHeight) {
  dibujarEscena(lienzo, cuadro, HandLandmarker.HAND_CONNECTIONS, traductor.dominante);
  const evento = traductor.agregar(cuadro, aspecto);
  if (evento) atenderEvento(evento);
  mostrarFase();
  $("aviso-encuadre").hidden = !traductor.faltanHombros;
}

/** Pasa los cuadros de una sesión de grabar.html por el traductor, en lugar de la cámara. */
async function reproducirGrabacion(archivo) {
  if (camaraEncendida) {
    estado.textContent = "Con la cámara encendida no se puede reproducir: recarga la página.";
    return;
  }
  const sesion = JSON.parse(await archivo.text());
  if (!Array.isArray(sesion.muestras) || !sesion.aspecto) throw new Error("no es una sesión de grabar.html");
  if (sesionReservada(sesion, archivo.name)) throw new Error("la sesión p4 está reservada para la prueba final");
  terminarGrabacion();
  traductor.reiniciarSena();
  lienzo.parentElement.classList.add("grabacion");
  lienzo.width = 640;
  lienzo.height = Math.round(640 / sesion.aspecto);
  const cuadros = cuadrosDeSesion(sesion);
  $("iniciar").disabled = true;
  $("detener").hidden = false;
  detenerGrabacion = reproducir(cuadros, (cuadro, glosa, indice) => {
    estado.textContent = `Grabación de ${sesion.alias}: seña ${indice + 1} de ${sesion.muestras.length}, se grabó ${glosa}`;
    alCuadro(cuadro, sesion.aspecto);
  }, { alTerminar: terminarGrabacion });
}

function terminarGrabacion() {
  detenerGrabacion?.();
  detenerGrabacion = null;
  $("detener").hidden = true;
  $("iniciar").disabled = false;
}

function alError(error) {
  estado.textContent = `Error en este cuadro: ${error.message}`;
  console.error(error);
}

async function main() {
  const [detectores, modelo, letras, vocab] = await Promise.all([
    cargarDetectores({ recortes: true }), cargarJSON(RUTAS.palabras).then(descompactar), cargarJSON(RUTAS.letras),
    cargarJSON(RUTAS.vocabulario),
  ]);
  if (modelo.tipo !== "ensamble") {
    throw new Error("modelos/palabras.json tiene el formato viejo (una sola GRU): vuelve a exportarlo (LEEME, 2.2)");
  }
  vocabulario = vocab;
  adaptacion = new Adaptacion(modelo);
  traductor = new TraductorEnVivo(modelo, letras);
  $("deletrear").addEventListener("change", (e) => { traductor.deletreoPedido = e.target.checked; });
  practica = crearPractica({
    traductor, adaptacion, vocabulario,
    camaraEncendida: () => camaraEncendida,
    alCambiarAdaptacion: mostrarAdaptacion,
    avisar: (texto) => { estado.textContent = texto; },
  });
  $("tab-traducir").addEventListener("click", () => cambiarModo(false));
  $("tab-practicar").addEventListener("click", () => cambiarModo(true));
  estado.textContent = `Listo: ${modelo.glosas.length} palabras y ${letras.letras.length} letras. Enciende la cámara.`;

  $("aviso-encuadre").textContent = AVISO_SIN_HOMBROS;
  const boton = $("iniciar");
  boton.disabled = false;
  boton.addEventListener("click", async () => {
    boton.disabled = true;
    try {
      await encenderCamara(video, lienzo);
    } catch (error) {
      estado.textContent = `No pude abrir la cámara: ${error.message}`;
      boton.disabled = false;
      return;
    }
    camaraEncendida = true;
    estado.textContent = "Manos abajo para empezar; súbelas para señar.";
    cicloDeVideo(video, detectores, alCuadro, alError,
      { enSena: () => traductor.segmentador.enSena });
  });
  $("grabacion").addEventListener("change", (e) => {
    const archivo = e.target.files[0];
    e.target.value = ""; // para poder elegir el mismo archivo otra vez
    if (archivo) reproducirGrabacion(archivo).catch((error) => { estado.textContent = `No pude leer la grabación: ${error.message}`; });
  });
  $("detener").addEventListener("click", terminarGrabacion);
  $("leer").addEventListener("click", () => {
    const texto = frase();
    if (texto && "speechSynthesis" in window) {
      const voz = new SpeechSynthesisUtterance(texto);
      voz.lang = "es-MX";
      speechSynthesis.speak(voz);
    }
  });
  $("borrar").addEventListener("click", () => {
    reconocidos.length = 0;
    $("mejores").replaceChildren();
    mostrarReconocidos();
  });
  $("olvidar").addEventListener("click", olvidar);
}

$("iniciar").disabled = true;
main().catch((error) => {
  estado.textContent = `Error al cargar: ${error.message}`;
});
