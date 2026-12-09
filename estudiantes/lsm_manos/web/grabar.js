// Página para grabar el dataset propio: corta cada repetición con el mismo segmentador de
// la página en vivo y guarda solo los puntos (nada de video) en un .json que la persona
// descarga. lsm.palabras.importar_propios lo convierte al formato de extraer.py.

import { cargarDetectores, cicloDeVideo, encenderCamara, HandLandmarker } from "./camara.js";
import { dibujarEscena } from "./dibujo.js";
import { leerGlosas } from "./lista_glosas.js";
import { AVISO_SIN_HOMBROS, faltanHombros, marcoEnVivo } from "./secuencias.js";
import { BAJAR, Segmentador, alturas } from "./segmentador.js";

// La lista del equipo (T5, cambiada el 2026-12-03): lo que ya grabamos (pronombre, verbos,
// familia, meses y días) más saludos y adjetivos. Todas están en el modelo; HOLA no, y
// COMO-PREGUNTA solo viene de ITESO.
const PREDETERMINADAS = `BUENOS-DIAS BUENAS-TARDES BUENAS-NOCHES GRACIAS POR-FAVOR NOS-VEMOS ADIOS
YO COMO-PREGUNTA COMER DORMIR
MAMA PAPA HERMANO ABUELO
SORDO BONITO ALTO GORDO DELGADO
ENERO FEBRERO MARZO ABRIL MAYO JUNIO JULIO AGOSTO SEPTIEMBRE OCTUBRE NOVIEMBRE DICIEMBRE
LUNES MARTES MIERCOLES JUEVES VIERNES SABADO DOMINGO`;
const MARCO_VENTANA = 90;
const AVISO_MS = 4000;

const $ = (id) => document.getElementById(id);
const video = $("video");
const lienzo = $("puntos");
const estado = $("estado");

const sesion = { version: 1, alias: "", inicio: new Date().toISOString(), aspecto: 4 / 3, muestras: [] };
let cola = []; // glosas pendientes, con repetición
let segmentador = new Segmentador();
let esperarReposo = false; // tras saltar o descartar, no escuchar hasta que bajen las manos
let recientes = [];
let centro = null; // último centro medido en hombros creíbles (respaldo), o null
let grabando = false;
let guardada = true; // ¿ya se descargó todo lo grabado?
let temporizadorAviso = null;
let metas = new Map(); // glosa → repeticiones elegidas al empezar

const redondear = (filas) => filas && filas.map((p) => p.map((v) => Math.round(v * 1e5) / 1e5));

/** { t }: ms desde el primer cuadro de la muestra (para el ritmo real), o nada si no hay tiempo. */
const tiempoDesde = (primero, cuadro) =>
  (Number.isFinite(cuadro.t) && Number.isFinite(primero.t) ? { t: Math.round(cuadro.t - primero.t) } : {});

/** Las glosas de la lista, o null (y el porqué en pantalla) si hay que corregirla. */
function leerLista(glosasValidas) {
  const { validas, desconocidas } = leerGlosas($("lista").value, glosasValidas);
  const error = $("error-lista");
  if (desconocidas.length) {
    error.textContent = `No están en el vocabulario: ${desconocidas.join(", ")}. Corrígelas o bórralas. `
      + "Si es una seña de varias palabras, van unidas con guion (BUENOS-DIAS); la lista que trae "
      + "la página ya está bien escrita.";
  } else if (!validas.length) {
    error.textContent = "La lista está vacía.";
  } else {
    error.textContent = "";
    return validas;
  }
  return null;
}

const leerAlias = () => $("alias").value.toLowerCase().replace(/[^a-z0-9]/g, "");

function avisar(texto) {
  const aviso = $("aviso");
  aviso.textContent = texto;
  clearTimeout(temporizadorAviso);
  temporizadorAviso = setTimeout(() => { aviso.textContent = ""; }, AVISO_MS);
}

function mostrarProgreso() {
  const total = sesion.muestras.length;
  if (metas.size) {
    $("resumen-glosas").textContent = [...metas].map(([glosa, meta]) => {
      const hechas = sesion.muestras.filter((m) => m.glosa === glosa).length;
      return `${glosa}: ${hechas}/${meta}${hechas < meta ? " · faltan " + (meta - hechas) : " · lista"}`;
    }).join("\n");
  }
  if (!cola.length) {
    $("indicacion").textContent = grabando ? "¡Listo! Descarga la sesión." : "";
    $("progreso").textContent = `${total} repeticiones grabadas.`;
    grabando = false;
    return;
  }
  const glosa = cola[0];
  const hechas = sesion.muestras.filter((m) => m.glosa === glosa).length;
  const meta = Number($("repeticiones").value);
  $("indicacion").textContent = `${glosa}  (${hechas + 1}/${meta})`;
  $("progreso").textContent = `${total} grabadas · faltan ${cola.length}`;
}

function alCuadro(cuadro) {
  const aspecto = video.videoWidth / video.videoHeight;
  sesion.aspecto = aspecto;
  dibujarEscena(lienzo, cuadro, HandLandmarker.HAND_CONNECTIONS, 1);
  if (!grabando) return;
  recientes = [...recientes, cuadro].slice(-MARCO_VENTANA);
  const marco = marcoEnVivo(recientes, aspecto, centro);
  // Igual que en en_vivo.js: solo los hombros cuentan como centro bueno. La estimación sin
  // cuerpo de una ventana sin manos es [0.5, 0.5] y, guardada como respaldo, desplazaba las
  // señas siguientes. Con un centro bueno ya guardado no hace falta avisar.
  centro = marco.hombros ?? centro;
  if (!centro && faltanHombros(recientes, marco)) avisar(AVISO_SIN_HOMBROS);
  if (esperarReposo) {
    // Si se saltó o descartó a media seña, su final no debe empezar la siguiente.
    if (!alturas(cuadro, marco).every((y) => y > BAJAR)) return;
    esperarReposo = false;
  }
  const sena = segmentador.agregar(cuadro, marco);
  $("indicacion").dataset.fase = segmentador.enSena ? "activa" : "reposo";
  if (!sena) return;
  if (segmentador.cortadaPorTiempo) {
    // Sin reposo no se sabe dónde empieza ni dónde acaba la seña: la etiqueta no sería confiable.
    avisar("No vi que bajaras las dos manos: esta repetición no cuenta. Baja las manos (o sácalas "
      + "de la cámara) entre seña y seña.");
    return;
  }
  sesion.muestras.push({
    glosa: cola.shift(),
    cuadros: sena.map((c) => ({
      cuerpo: redondear(c.cuerpo), manos: c.manos.map(redondear),
      cuerpo3d: redondear(c.cuerpo3d), manos3d: c.manos3d.map(redondear),
      ...tiempoDesde(sena[0], c),
    })),
  });
  guardada = false;
  $("descargar").disabled = false;
  $("descartar").disabled = false;
  mostrarProgreso();
}

function descartarUltima() {
  const ultima = sesion.muestras.pop();
  if (!ultima) return;
  cola.unshift(ultima.glosa);
  // El ciclo de cámara sigue activo aunque la cola haya terminado. Reanudarlo
  // desde una seña nueva evita mezclar cuadros de la palabra que se estaba haciendo.
  reiniciarSegmentador();
  grabando = true;
  guardada = false;
  $("descartar").disabled = !sesion.muestras.length;
  mostrarProgreso();
}

/** Olvida la seña en curso y espera a que bajen las manos para escuchar la siguiente. */
function reiniciarSegmentador() {
  segmentador = new Segmentador();
  esperarReposo = true;
}

function saltar() {
  const glosa = cola[0];
  cola = cola.filter((g) => g !== glosa);
  reiniciarSegmentador();
  mostrarProgreso();
}

function descargar() {
  const incompletas = [...metas].filter(([glosa, meta]) =>
    sesion.muestras.filter((m) => m.glosa === glosa).length < meta);
  if (incompletas.length && !window.confirm(
    `${incompletas.length} palabras aún no llegan a las repeticiones elegidas. `
    + "¿Descargar la sesión incompleta de todos modos? Puedes continuar en otra sesión.")) return;
  sesion.alias = leerAlias();
  const archivo = new Blob([JSON.stringify(sesion)], { type: "application/json" });
  const enlace = document.createElement("a");
  enlace.href = URL.createObjectURL(archivo);
  enlace.download = `sesion_${sesion.alias}_${sesion.inicio.slice(0, 16).replace(/[:T]/g, "-")}.json`;
  enlace.click();
  guardada = true;
  URL.revokeObjectURL(enlace.href);
}

async function main() {
  const [detectores, vocabulario] = await Promise.all([
    cargarDetectores(), fetch("vocabulario.json").then((r) => r.json()),
  ]);
  const glosasValidas = new Set(Object.keys(vocabulario.glosas));
  $("lista").value = PREDETERMINADAS;
  estado.textContent = "Listo. Elige alias y palabras, y empieza.";
  $("empezar").disabled = false;

  $("empezar").addEventListener("click", async () => {
    $("error-alias").textContent = leerAlias() ? "" : "Escribe tu alias antes de empezar.";
    const glosas = leerLista(glosasValidas);
    if (!glosas || !leerAlias()) return;
    $("alias").disabled = true; // el alias es de toda la sesión
    const meta = Number($("repeticiones").value);
    metas = new Map(glosas.map((glosa) => [glosa, meta]));
    // Intercaladas (todas las palabras una vez, luego otra vuelta…) para que el cansancio
    // y la luz no se concentren en una sola palabra.
    cola = Array.from({ length: meta }, () => glosas).flat();
    $("empezar").disabled = true;
    try {
      await encenderCamara(video, lienzo);
    } catch (error) {
      estado.textContent = `No pude abrir la cámara: ${error.message}`;
      $("empezar").disabled = false;
      $("alias").disabled = false;
      return;
    }
    grabando = true;
    $("saltar").disabled = false;
    mostrarProgreso();
    cicloDeVideo(video, detectores, alCuadro, (error) => { estado.textContent = `Error: ${error.message}`; });
  });
  $("descartar").addEventListener("click", descartarUltima);
  $("saltar").addEventListener("click", saltar);
  $("descargar").addEventListener("click", descargar);
  window.addEventListener("beforeunload", (e) => {
    if (!guardada) e.preventDefault(); // avisar antes de perder lo grabado
  });
}

main().catch((error) => { estado.textContent = `Error al cargar: ${error.message}`; });
