/** Fixed game viewport — isolated from `config.ts` to avoid circular imports with scene classes. */

/** Ancho base del diseño (escritorio y tabletas). */
export const BASE_GAME_WIDTH = 960;
export const GAME_HEIGHT = 540;

/** Relación de aspecto máxima que se acepta en celular (20:9 ≈ 2.22). Más ancho que eso ya no se ensancha el lienzo. */
export const MAX_PHONE_ASPECT = 2.22;

export interface GameWidthInputs {
  touchPrimary: boolean;
  screenWidth: number;
  screenHeight: number;
}

/**
 * Ancho lógico del lienzo. En escritorio es siempre 960. En un dispositivo táctil se ensancha para que el juego llene
 * la pantalla del celular en horizontal (sin marcos negros a los lados), con un tope de 20:9.
 *
 * Se usa la pantalla física (no la ventana) y el lado largo entre el corto, así el resultado es el mismo si la
 * página se abre con el celular en vertical y se gira después.
 */
export function computeGameWidth({ touchPrimary, screenWidth, screenHeight }: GameWidthInputs): number {
  if (!touchPrimary) return BASE_GAME_WIDTH;
  const longSide = Math.max(screenWidth, screenHeight);
  const shortSide = Math.min(screenWidth, screenHeight);
  if (!(shortSide > 0) || !(longSide > 0)) return BASE_GAME_WIDTH;
  const aspect = Math.min(longSide / shortSide, MAX_PHONE_ASPECT);
  const width = Math.round((GAME_HEIGHT * aspect) / 2) * 2;
  return Math.max(BASE_GAME_WIDTH, width);
}

/** True en un celular o tableta (puntero grueso, o táctil sin ratón). Falso fuera del navegador y en escritorio. */
export function isTouchPrimaryEnvironment(): boolean {
  if (typeof window === 'undefined' || typeof navigator === 'undefined') return false;
  try {
    const query = (q: string): boolean => (typeof window.matchMedia === 'function' ? window.matchMedia(q).matches : false);
    const coarse = query('(pointer: coarse)');
    const hover = query('(hover: hover)');
    return coarse || ((navigator.maxTouchPoints ?? 0) > 0 && !hover);
  } catch {
    return false;
  }
}

function detectGameWidth(): number {
  if (typeof window === 'undefined') return BASE_GAME_WIDTH;
  return computeGameWidth({
    touchPrimary: isTouchPrimaryEnvironment(),
    screenWidth: window.screen?.width ?? 0,
    screenHeight: window.screen?.height ?? 0
  });
}

export const GAME_WIDTH = detectGameWidth();
