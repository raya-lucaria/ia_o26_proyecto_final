// La página en vivo sin la interfaz, para la simulación con la cámara falsa de Chrome
// (src/lsm/palabras/simulacion_vivo.py). Usa las mismas piezas que web/senas.js: detectores
// con recortes, cicloDeVideo, TraductorEnVivo (segmentador, secuencias.js, gru.js) y el
// dibujo del esqueleto, para que el costo por cuadro sea el de la página.

import { cargarDetectores, cicloDeVideo, encenderCamara, HandLandmarker } from "../web/camara.js";
import { dibujarEscena } from "../web/dibujo.js";
import { TraductorEnVivo } from "../web/en_vivo.js";
import { descompactar } from "../web/gru.js";
import { probabilidadesDeSena } from "./probabilidades_sena.js";
import { decisionRecortesAnterior } from "../web/manos.js";

const parametros = new URLSearchParams(location.search);
// cuadros: [tiempo, ms] de cada cuadro procesado; puntos: lo que detectó MediaPipe en cada uno.
const estado = { fase: "cargando", cuadros: [], puntos: [], senas: [], letras: [], recortesBuscados: 0,
  decisionesRecortes: {}, fotosSaltadas: [],
  errores: [] };
window.simulacion = estado;

async function cargarJSON(ruta) {
  const r = await fetch(ruta, { cache: "no-cache" });
  if (!r.ok) throw new Error(`no encontré ${ruta}`);
  return r.json();
}

/** Guarda cada seña cerrada con lo necesario para recalcular sus probabilidades al final (sin prisa). */
class TraductorMedido extends TraductorEnVivo {
  constructor(modelo, letras, video) {
    super(modelo, letras);
    this.video = video;
  }

  cerrarSena(sena, aspecto) {
    const inicio = performance.now();
    const evento = super.cerrarSena(sena, aspecto);
    estado.senas.push({
      tiempo: this.video.currentTime, ms: performance.now() - inicio, sena, aspecto,
      dominante: this.dominante, centro: this.centro, cuadros: sena.length,
      tipo: evento?.tipo ?? "deletreo", glosa: evento?.opciones?.[0]?.glosa ?? null,
    });
    return evento;
  }
}

/** Cronometra cada cuadro: empieza en la detección de manos y termina al salir del traductor. */
function medirDetectores([manos, cuerpo, recortes]) {
  const medido = Object.create(manos);
  medido.detectForVideo = (...args) => {
    estado.inicioCuadro = performance.now();
    return manos.detectForVideo(...args);
  };
  const recortesContados = Object.create(recortes);
  recortesContados.detect = (...args) => {
    estado.recortesBuscados += 1;
    return recortes.detect(...args);
  };
  return [medido, cuerpo, recortesContados];
}

/**
 * La primera detección tarda segundos (compila el modelo); se hace antes de abrir la cámara
 * para no perder el principio del video. En la página esa espera cae antes de la primera seña.
 */
function calentar([manos, cuerpo, recortes]) {
  const lienzo = Object.assign(document.createElement("canvas"), { width: 640, height: 480 });
  lienzo.getContext("2d").fillRect(0, 0, 640, 480);
  manos.detectForVideo(lienzo, 1);
  cuerpo.detectForVideo(lienzo, 1);
  recortes.detect(lienzo);
}

/** Qué tarjeta gráfica ve WebGL: MediaPipe usa la GPU si puede y si no, la CPU. */
function tarjetaGrafica() {
  const gl = document.createElement("canvas").getContext("webgl2");
  return gl?.getParameter(gl.getExtension("WEBGL_debug_renderer_info")?.UNMASKED_RENDERER_WEBGL ?? gl.RENDERER) ?? null;
}

/**
 * Modo «cuadros»: un lienzo que se hace pasar por el video. cicloDeVideo procesa cada vez que
 * cambia currentTime, y aquí la foto siguiente se pinta solo cuando el traductor terminó con
 * la anterior: cada foto se procesa exactamente una vez, sin importar cuánto tarde.
 */
class FotosComoVideo {
  constructor(urls, fotosPorSegundo) {
    this.urls = urls;
    this.fotosPorSegundo = fotosPorSegundo;
    this.lienzo = Object.assign(document.createElement("canvas"), { width: 640, height: 480 });
    Object.assign(this.lienzo, { videoWidth: 640, videoHeight: 480, currentTime: -1 });
    this.siguiente = 0;
    this.pendientes = new Map();
  }

  cargar(i) {
    if (i < this.urls.length && !this.pendientes.has(i)) {
      // Una foto que el navegador no lee se cuenta en vez de detener todo.
      const foto = fetch(this.urls[i]).then((r) => r.blob()).then((b) => createImageBitmap(b)).catch(() => {
        estado.fotosSaltadas.push(this.urls[i]);
        return null;
      });
      this.pendientes.set(i, foto);
    }
  }

  get terminado() {
    return this.siguiente >= this.urls.length;
  }

  async avanzar() {
    const i = this.siguiente;
    for (let k = i; k < i + 30; k++) this.cargar(k);
    const foto = await this.pendientes.get(i);
    this.pendientes.delete(i);
    this.siguiente = i + 1;
    if (foto) { // si no se pudo leer, la página vuelve a ver la foto anterior
      this.lienzo.getContext("2d").drawImage(foto, 0, 0);
      foto.close();
    }
    this.lienzo.currentTime = i / this.fotosPorSegundo;
  }
}

const lienzo = document.getElementById("puntos");

/** La fuente de cuadros y la condición de fin según el modo de la URL. */
async function abrirFuente() {
  if (parametros.get("modo") === "cuadros") {
    const indice = await cargarJSON(parametros.get("indice"));
    const urls = indice.fotos.slice(0, Number(parametros.get("fotos"))).map((f) => `../${f}`);
    const fotos = new FotosComoVideo(urls, indice.fotos_por_segundo);
    [lienzo.width, lienzo.height] = [640, 480];
    await fotos.avanzar();
    return { video: fotos.lienzo, fotosPorSegundo: fotos.fotosPorSegundo, despues: () => fotos.avanzar(),
      terminado: () => fotos.terminado };
  }
  const video = document.getElementById("video");
  await encenderCamara(video, lienzo);
  const duracion = Number(parametros.get("duracion"));
  return { video, fotosPorSegundo: Number(parametros.get("fotos_por_segundo")), despues: () => {},
    terminado: () => video.currentTime >= duracion, detener: () => video.pause() };
}

async function main() {
  const [detectores, modelo, letras] = await Promise.all([
    cargarDetectores({ recortes: true }), cargarJSON(parametros.get("modelo")).then(descompactar),
    cargarJSON("../modelos/pesos.json"),
  ]);
  estado.tarjetaGrafica = tarjetaGrafica();
  calentar(detectores);
  const fuente = await abrirFuente();
  const traductor = new TraductorMedido(modelo, letras, fuente.video);
  Object.assign(estado, { modo: parametros.get("modo"), fotosPorSegundo: fuente.fotosPorSegundo, fase: "corriendo",
    inicio: performance.now() });
  const { video } = fuente;
  const alCuadro = (cuadro) => {
    cuadro.tiempo = video.currentTime;
    dibujarEscena(lienzo, cuadro, HandLandmarker.HAND_CONNECTIONS, traductor.dominante);
    const evento = traductor.agregar(cuadro, video.videoWidth / video.videoHeight);
    if (evento?.tipo === "letra") estado.letras.push({ tiempo: video.currentTime, letra: evento.letra });
    estado.cuadros.push([video.currentTime, performance.now() - estado.inicioCuadro]);
    estado.puntos.push({ cuerpo: cuadro.cuerpo, manos: cuadro.manos, manosRecortes: cuadro.manosRecortes });
    siguiente();
  };
  const siguiente = () => {
    if (estado.fase !== "corriendo") return;
    if (fuente.terminado()) terminar(modelo, fuente);
    else fuente.despues();
  };
  // Un cuadro con error no llega a alCuadro; en el modo «cuadros» hay que avanzar igual.
  const alError = (error) => {
    estado.errores.push(String(error?.stack ?? error));
    siguiente();
  };
  cicloDeVideo(video, medirDetectores(detectores), alCuadro, alError,
    { enSena: () => traductor.segmentador.enSena,
      decidirRecortes: parametros.get("recortes") === "anterior" ? decisionRecortesAnterior : undefined,
      alDecidirRecortes: ({ buscar, motivo }) => {
        const r = estado.decisionesRecortes[motivo] ??= { cuadros: 0, busquedas: 0 };
        r.cuadros++;
        r.busquedas += Number(buscar);
      } });
}

function terminar(modelo, fuente) {
  estado.fase = "calculando";
  estado.fin = performance.now();
  fuente.detener?.();
  for (const s of estado.senas) {
    s.probabilidades = probabilidadesDeSena(modelo, { ...s, cuadros: s.sena, respaldo: s.centro });
    s.tiempos = s.sena.map((c) => c.tiempo);
    delete s.sena;
  }
  estado.glosas = modelo.glosas;
  estado.fase = "terminado";
}

main().catch((error) => {
  estado.fase = "error";
  estado.error = String(error?.stack ?? error);
});
