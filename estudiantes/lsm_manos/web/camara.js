// Cámara y detectores de MediaPipe compartidos por la página de señas y la de grabación,
// para que las dos produzcan exactamente los mismos cuadros.

import { FilesetResolver, HandLandmarker, PoseLandmarker } from "https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@1.2.3/vision_bundle.mjs";
import { asignarManos, decisionRecortes, enAlgunBrazo, manosEnRecortes, sinManosFantasma } from "./manos.js";

export { HandLandmarker };

const WASM = "https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@1.2.3/wasm";
const MODELO_MANOS = "../modelos/hand_landmarker.task";
const MODELO_CUERPO = "../modelos/pose_landmarker_full.task";

const OPCIONES_MANOS = { numHands: 2, minHandDetectionConfidence: 0.1, minHandPresenceConfidence: 0.1 }; // = extraer.py (P7)

/**
 * [detector de manos, detector de cuerpo], con GPU si se puede. Con `recortes`, un tercero:
 * el de manos en modo imagen, para buscar en recortes las manos que falten (como
 * extraer.py --recortes; el modelo de la página se entrenó también con esa extracción).
 */
export async function cargarDetectores({ recortes = false } = {}) {
  const archivos = await FilesetResolver.forVisionTasks(WASM);
  const crear = async (Clase, opciones) => {
    try {
      return await Clase.createFromOptions(archivos, { ...opciones, baseOptions: { ...opciones.baseOptions, delegate: "GPU" } });
    } catch {
      return Clase.createFromOptions(archivos, { ...opciones, baseOptions: { ...opciones.baseOptions, delegate: "CPU" } });
    }
  };
  return Promise.all([
    crear(HandLandmarker, { baseOptions: { modelAssetPath: MODELO_MANOS }, runningMode: "VIDEO", ...OPCIONES_MANOS }),
    crear(PoseLandmarker, { baseOptions: { modelAssetPath: MODELO_CUERPO }, runningMode: "VIDEO",
      minPoseDetectionConfidence: 0.3, minPosePresenceConfidence: 0.3 }),
    ...(recortes ? [crear(HandLandmarker, { baseOptions: { modelAssetPath: MODELO_MANOS }, runningMode: "IMAGE",
      ...OPCIONES_MANOS })] : []),
  ]);
}

const aArreglos = (lm) => lm.map(({ x, y, z }) => [x, y, z]);

/**
 * Resultados de MediaPipe → cuadro { cuerpo, manos, cuerpo3d, manos3d }, con cada mano
 * en su brazo como en extraer.py (las «3d» son las coordenadas world, en metros).
 */
export function cuadroDe(rManos, rCuerpo, aspecto = 1) {
  const cuerpo = rCuerpo.landmarks[0]?.map(({ x, y, z, visibility }) => [x, y, z, visibility ?? 1]) ?? null;
  const cuerpo3d = rCuerpo.worldLandmarks?.[0] ? aArreglos(rCuerpo.worldLandmarks[0]) : null;
  const manos = sinManosFantasma(rManos.landmarks.map(aArreglos), cuerpo, aspecto);
  const asignadas = asignarManos(manos, cuerpo);
  const manos3d = asignadas.map((m) => {
    const i = m ? rManos.landmarks.findIndex((l) => l[0].x === m[0][0] && l[0].y === m[0][1]) : -1;
    return i >= 0 && rManos.worldLandmarks?.[i] ? aArreglos(rManos.worldLandmarks[i]) : null;
  });
  return { cuerpo, manos: asignadas, cuerpo3d, manos3d };
}

/**
 * Las manos del cuadro más las que se hallen en recortes si faltan (manosRecortes del
 * cuadro), asignadas a los brazos en el mismo orden que extraer.py: primero las de la
 * imagen completa, luego las nuevas. Cuesta hasta 6 detecciones más, así que solo se
 * busca cuando falta una mano cuya muñeca sí se ve (ver faltaManoVisible).
 */
function manosConRecortes(detector, video, rManos, cuadro, lienzo, enSena, alDecidirRecortes,
  decidirRecortes) {
  const aspecto = video.videoWidth / video.videoHeight;
  const completas = sinManosFantasma(rManos.landmarks.map(aArreglos), cuadro.cuerpo, aspecto);
  const decision = decidirRecortes(cuadro, enSena, aspecto);
  alDecidirRecortes?.(decision);
  if (!decision.buscar) return cuadro.manos;
  const [ancho, alto] = [video.videoWidth, video.videoHeight];
  const detectar = (x0, y0, lado) => {
    if (lienzo.width !== lado) [lienzo.width, lienzo.height] = [lado, lado];
    lienzo.getContext("2d").drawImage(video, x0, y0, lado, lado, 0, 0, lado, lado);
    return detector.detect(lienzo).landmarks.map(aArreglos);
  };
  const nuevas = manosEnRecortes(detectar, ancho, alto, completas, (m) => enAlgunBrazo(m, cuadro.cuerpo, aspecto));
  return asignarManos([...completas, ...nuevas], cuadro.cuerpo);
}

export async function encenderCamara(video, lienzo) {
  video.srcObject = await navigator.mediaDevices.getUserMedia({ video: { width: 640, height: 480 } });
  await video.play();
  lienzo.width = video.videoWidth;
  lienzo.height = video.videoHeight;
}

/**
 * Llama a alCuadro(cuadro) con cada cuadro nuevo del video. El cuadro va sin espejo,
 * igual que las fotos y videos del entrenamiento; el espejo es solo CSS.
 */
export function cicloDeVideo(video, [detectorManos, detectorCuerpo, detectorRecortes], alCuadro, alError,
  { enSena = () => false, alDecidirRecortes = null, decidirRecortes = decisionRecortes } = {}) {
  let ultimoTiempo = -1;
  const lienzoRecorte = detectorRecortes ? document.createElement("canvas") : null;
  const paso = () => {
    if (video.currentTime !== ultimoTiempo) { // no repetir el mismo cuadro del video
      ultimoTiempo = video.currentTime;
      try {
        const t = performance.now();
        const rManos = detectorManos.detectForVideo(video, t);
        const cuadro = cuadroDe(rManos, detectorCuerpo.detectForVideo(video, t), video.videoWidth / video.videoHeight);
        cuadro.t = t; // ms (performance.now): el ritmo real, que la cámara no garantiza a 30 fps
        if (detectorRecortes) {
          cuadro.manosRecortes = manosConRecortes(detectorRecortes, video, rManos, cuadro, lienzoRecorte,
            enSena(), alDecidirRecortes, decidirRecortes);
        }
        alCuadro(cuadro);
      } catch (error) { // un cuadro con error no debe detener la página
        alError(error);
      }
    }
    requestAnimationFrame(paso);
  };
  requestAnimationFrame(paso);
}
