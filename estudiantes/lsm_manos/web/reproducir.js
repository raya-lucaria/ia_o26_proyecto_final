// Reproduce una sesión de grabar.html como si fuera la cámara: los mismos cuadros que guardó
// MediaPipe pasan por el traductor en vivo, al ritmo de la grabación. Sirve de respaldo para
// mostrar la red cuando no hay cámara, luz o permiso.

const FPS = 30; // grabar.html graba a la velocidad de la cámara, ~30 cuadros/s
// Cada repetición de la sesión ya empieza y termina sin manos, pero el segmentador necesita 5
// cuadros abajo seguidos para cerrar la seña: se agregan unos de reposo entre una y otra.
export const CUADROS_DE_REPOSO = 8;

// B1: las sesiones p4 son la prueba final. No reproducirlas en la demo antes de congelar
// el modelo, ni siquiera si alguien les cambió solo el alias o solo el nombre del archivo.
export function sesionReservada(sesion, nombreArchivo = "") {
  return String(sesion.alias).toLowerCase() === "p4" || /^sesion_p4_/i.test(nombreArchivo);
}

/**
 * Los cuadros de la sesión en orden, con reposo (el cuerpo quieto, sin manos) entre repeticiones.
 * Devuelve [{ cuadro, glosa, indice }], donde indice es la repetición de la que sale el cuadro.
 */
export function cuadrosDeSesion(sesion, reposo = CUADROS_DE_REPOSO) {
  return sesion.muestras.flatMap(({ glosa, cuadros }, indice) => {
    const ultimo = cuadros[cuadros.length - 1];
    const quieto = { ...ultimo, manos: [null, null], manos3d: [null, null] };
    return [...cuadros, ...Array(reposo).fill(quieto)].map((cuadro) => ({ cuadro, glosa, indice }));
  });
}

/**
 * Llama alCuadro(cuadro, glosa, indice) con cada cuadro a `fps` cuadros por segundo y alTerminar()
 * al final. Devuelve una función que detiene la reproducción.
 */
export function reproducir(cuadros, alCuadro, { fps = FPS, alTerminar = () => {} } = {}) {
  let siguiente = 0;
  const reloj = setInterval(() => {
    if (siguiente >= cuadros.length) {
      clearInterval(reloj);
      alTerminar();
      return;
    }
    const { cuadro, glosa, indice } = cuadros[siguiente++];
    alCuadro(cuadro, glosa, indice);
  }, 1000 / fps);
  return () => clearInterval(reloj);
}
