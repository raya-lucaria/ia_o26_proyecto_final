import { describe, expect, it } from 'vitest';
import {
  TOUCH_MIN_PHYSICAL_BUTTON_PX,
  buildRaycastTouchButtonSpecs,
  buildRaycastTouchLayout,
  isRaycastTouchPrimaryDevice
} from '../game/systems/RaycastTouchInput';

type Box = { x: number; y: number; width: number; height: number };

function boxesOverlap(a: Box, b: Box): boolean {
  return (
    Math.abs(a.x - b.x) < (a.width + b.width) / 2 && Math.abs(a.y - b.y) < (a.height + b.height) / 2
  );
}

describe('controles táctiles en celular', () => {
  it('solo cuenta como celular o tableta si el puntero principal es táctil', () => {
    expect(isRaycastTouchPrimaryDevice({ maxTouchPoints: 5, coarsePointer: true, hoverCapable: false })).toBe(true);
    // Navegador móvil que no reporta puntero grueso pero tampoco tiene hover.
    expect(isRaycastTouchPrimaryDevice({ maxTouchPoints: 5, coarsePointer: false, hoverCapable: false })).toBe(true);
    // Laptop con pantalla táctil y mouse: no se le ponen botones encima.
    expect(isRaycastTouchPrimaryDevice({ maxTouchPoints: 10, coarsePointer: false, hoverCapable: true })).toBe(false);
    // Escritorio sin pantalla táctil.
    expect(isRaycastTouchPrimaryDevice({ maxTouchPoints: 0, coarsePointer: false, hoverCapable: true })).toBe(false);
  });

  it('usa la orientación real de la ventana y no la del lienzo lógico', () => {
    expect(buildRaycastTouchLayout(960, 540, 1).portraitPrompt).toBe(false);
    expect(buildRaycastTouchLayout(960, 540, 1, { portrait: true }).portraitPrompt).toBe(true);
    expect(buildRaycastTouchLayout(768, 1024, 1, { portrait: false }).portraitPrompt).toBe(false);
  });

  it('agranda los botones cuando el lienzo se ve más chico que su tamaño lógico', () => {
    const normal = buildRaycastTouchLayout(960, 540, 1);
    const phone = buildRaycastTouchLayout(960, 540, 1, { pixelRatio: 0.72 });

    expect(phone.buttonSize).toBeGreaterThan(normal.buttonSize);
    expect(phone.buttonSize).toBeLessThanOrEqual(86);
    expect(phone.buttonSize * 0.72).toBeGreaterThanOrEqual(TOUCH_MIN_PHYSICAL_BUTTON_PX - 1);
    // Con el lienzo a tamaño completo todo queda como estaba.
    expect(buildRaycastTouchLayout(960, 540, 1, { pixelRatio: 1 }).buttonSize).toBe(normal.buttonSize);
  });

  it.each([1, 0.72, 0.55])('todos los botones caben en la pantalla y no se encimen (escala %s)', (pixelRatio) => {
    const width = 960;
    const height = 540;
    const layout = buildRaycastTouchLayout(width, height, 1, { pixelRatio });

    for (const mode of ['gameplay', 'ui'] as const) {
      const specs = buildRaycastTouchButtonSpecs(layout, mode);
      for (const button of specs) {
        expect(button.x - button.width / 2, `${mode} ${button.action} izquierda`).toBeGreaterThanOrEqual(0);
        expect(button.x + button.width / 2, `${mode} ${button.action} derecha`).toBeLessThanOrEqual(width);
        expect(button.y - button.height / 2, `${mode} ${button.action} arriba`).toBeGreaterThanOrEqual(0);
        expect(button.y + button.height / 2, `${mode} ${button.action} abajo`).toBeLessThanOrEqual(height);
      }
      for (let i = 0; i < specs.length; i += 1) {
        for (let j = i + 1; j < specs.length; j += 1) {
          expect(boxesOverlap(specs[i], specs[j]), `${mode}: ${specs[i].action} con ${specs[j].action}`).toBe(false);
        }
      }
    }
  });

  it('ningún botón de combate tapa el joystick', () => {
    const layout = buildRaycastTouchLayout(960, 540, 1, { pixelRatio: 0.72 });
    for (const button of buildRaycastTouchButtonSpecs(layout, 'gameplay')) {
      const dx = Math.max(Math.abs(layout.joystickCenterX - button.x) - button.width / 2, 0);
      const dy = Math.max(Math.abs(layout.joystickCenterY - button.y) - button.height / 2, 0);
      expect(Math.hypot(dx, dy), button.action).toBeGreaterThanOrEqual(layout.joystickRadius);
    }
  });
});
