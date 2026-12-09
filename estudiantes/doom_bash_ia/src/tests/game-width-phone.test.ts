import { describe, expect, it } from 'vitest';
import { BASE_GAME_WIDTH, GAME_HEIGHT, GAME_WIDTH, MAX_PHONE_ASPECT, computeGameWidth } from '../game/dimensions';
import { RAYCAST_RENDERER_CONFIG } from '../game/raycast/RaycastRendererConfig';
import {
  buildRaycastTouchButtonSpecs,
  buildRaycastTouchLayout,
  resolveRaycastTouchPromptHost
} from '../game/systems/RaycastTouchInput';

describe('ancho del lienzo en celular', () => {
  it('en escritorio (o sin navegador) el lienzo es el de siempre, 960 x 540', () => {
    expect(GAME_WIDTH).toBe(BASE_GAME_WIDTH);
    expect(GAME_HEIGHT).toBe(540);
    expect(computeGameWidth({ touchPrimary: false, screenWidth: 2560, screenHeight: 1080 })).toBe(960);
  });

  it('en un celular largo se ensancha según la pantalla física, en vertical o en horizontal', () => {
    const horizontal = computeGameWidth({ touchPrimary: true, screenWidth: 852, screenHeight: 393 });
    const vertical = computeGameWidth({ touchPrimary: true, screenWidth: 393, screenHeight: 852 });
    expect(horizontal).toBe(vertical);
    expect(horizontal).toBeGreaterThan(960);
    expect(horizontal).toBe(1170);
  });

  it('no se ensancha más allá de 20:9 ni se encoge por debajo del diseño base', () => {
    const wide = computeGameWidth({ touchPrimary: true, screenWidth: 2400, screenHeight: 600 });
    expect(wide).toBe(Math.round((540 * MAX_PHONE_ASPECT) / 2) * 2);
    // Tableta 4:3 y pantalla 16:9: ya caben en 960.
    expect(computeGameWidth({ touchPrimary: true, screenWidth: 1024, screenHeight: 768 })).toBe(960);
    expect(computeGameWidth({ touchPrimary: true, screenWidth: 1920, screenHeight: 1080 })).toBe(960);
    // Datos de pantalla inválidos.
    expect(computeGameWidth({ touchPrimary: true, screenWidth: 0, screenHeight: 0 })).toBe(960);
  });

  it('el ancho siempre es par, para que el centrado no caiga en medio píxel', () => {
    for (const [w, h] of [
      [915, 412],
      [844, 390],
      [932, 430],
      [851, 393],
      [780, 360]
    ] as const) {
      expect(computeGameWidth({ touchPrimary: true, screenWidth: w, screenHeight: h }) % 2).toBe(0);
    }
  });

  it('el campo de visión y los rayos escalan con el ancho (1 en escritorio)', () => {
    const ratio = GAME_WIDTH / BASE_GAME_WIDTH;
    expect(RAYCAST_RENDERER_CONFIG.rayCount).toBe(Math.round(640 * ratio));
    expect((RAYCAST_RENDERER_CONFIG.fovRadians * 180) / Math.PI).toBeCloseTo(108.24 * ratio, 5);
  });

  it('los controles táctiles caben en un lienzo ancho y no se encima ninguno', () => {
    for (const width of [960, 1170, 1198]) {
      for (const ratio of [1, 0.72, 0.55]) {
        const layout = buildRaycastTouchLayout(width, 540, 1, { pixelRatio: ratio });
        expect(layout.width).toBe(width);
        for (const mode of ['gameplay', 'ui'] as const) {
          const specs = buildRaycastTouchButtonSpecs(layout, mode);
          for (const b of specs) {
            expect(b.x - b.width / 2, `${width} ${mode} ${b.action} izquierda`).toBeGreaterThanOrEqual(0);
            expect(b.x + b.width / 2, `${width} ${mode} ${b.action} derecha`).toBeLessThanOrEqual(width);
            expect(b.y - b.height / 2, `${width} ${mode} ${b.action} arriba`).toBeGreaterThanOrEqual(0);
            expect(b.y + b.height / 2, `${width} ${mode} ${b.action} abajo`).toBeLessThanOrEqual(540);
          }
          for (let i = 0; i < specs.length; i += 1) {
            for (let j = i + 1; j < specs.length; j += 1) {
              const a = specs[i];
              const c = specs[j];
              const overlap =
                Math.abs(a.x - c.x) < (a.width + c.width) / 2 && Math.abs(a.y - c.y) < (a.height + c.height) / 2;
              expect(overlap, `${width} ${mode}: ${a.action} con ${c.action}`).toBe(false);
            }
          }
        }
      }
    }
  });
});

describe('aviso de girar el celular', () => {
  it('se cuelga de body normalmente y del elemento en pantalla completa cuando lo hay', () => {
    const body = { id: 'body' } as unknown as HTMLElement;
    const app = { id: 'app' } as unknown as HTMLElement;
    expect(resolveRaycastTouchPromptHost({ body, fullscreenElement: null } as unknown as Document)).toBe(body);
    expect(resolveRaycastTouchPromptHost({ body, fullscreenElement: app } as unknown as Document)).toBe(app);
    expect(
      resolveRaycastTouchPromptHost({ body, fullscreenElement: null, webkitFullscreenElement: app } as unknown as Document)
    ).toBe(app);
  });
});
