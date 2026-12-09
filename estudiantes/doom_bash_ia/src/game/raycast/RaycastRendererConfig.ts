import { BASE_GAME_WIDTH, GAME_WIDTH } from '../dimensions';

export interface RaycastRendererConfig {
  fovRadians: number;
  rayCount: number;
  maxWallHeight: number;
}

/** Proporción entre el ancho real del lienzo y el diseño base (1 en escritorio; mayor en celulares largos). */
const WIDTH_RATIO = GAME_WIDTH / BASE_GAME_WIDTH;

/**
 * El mapeo de ángulo a pantalla es lineal, así que al ensanchar el lienzo se amplía el campo de visión y el número de
 * rayos en la misma proporción: los píxeles por grado y por rayo quedan igual y nada se ve estirado.
 */
export const RAYCAST_RENDERER_CONFIG: RaycastRendererConfig = {
  fovRadians: ((108.24 * Math.PI) / 180) * WIDTH_RATIO,
  rayCount: Math.round(640 * WIDTH_RATIO),
  maxWallHeight: 620
};
