import type Phaser from 'phaser';
import { isTouchPrimaryEnvironment } from './dimensions';

/**
 * En el navegador de un celular la barra de direcciones y la barra inferior le quitan espacio a la página, y `100vh`
 * cuenta el espacio que esas barras tapan. Aquí se mide el área realmente visible (`visualViewport`) y se le pasa a
 * la hoja de estilos como `--app-height`, para que el lienzo se acomode dentro de lo que sí se ve.
 *
 * Solo actúa en dispositivos táctiles; en escritorio no hace nada y se queda el comportamiento de siempre.
 */
export function initVisibleViewportSync(game: Phaser.Game): void {
  if (typeof window === 'undefined' || !isTouchPrimaryEnvironment()) return;
  const viewport = window.visualViewport;
  if (!viewport) return;

  const root = document.documentElement;
  let frame = 0;

  const apply = (): void => {
    frame = 0;
    const height = Math.round(viewport.height);
    if (height <= 0) return;
    root.style.setProperty('--app-height', `${height}px`);
    game.scale.refresh();
  };

  const schedule = (): void => {
    if (frame) return;
    frame = window.requestAnimationFrame(apply);
  };

  viewport.addEventListener('resize', schedule);
  viewport.addEventListener('scroll', schedule);
  window.addEventListener('orientationchange', () => {
    // Al girar, el navegador tarda un momento en reportar el tamaño nuevo.
    window.setTimeout(schedule, 150);
    window.setTimeout(schedule, 500);
  });
  schedule();
}
