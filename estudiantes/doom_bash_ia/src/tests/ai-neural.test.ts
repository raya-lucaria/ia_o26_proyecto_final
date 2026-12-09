import { describe, expect, it } from 'vitest';
import { createSepCmaes } from '../ai/neural/cmaes';
import { argmax, forward, NN_INPUTS, NN_OUTPUTS, NN_PARAMS } from '../ai/neural/mlp';
import trainedNet from '../ai/neural/red-pesos.json';
import { combatFeatures, createNeuralCombatSteer } from '../ai/neural/steer';
import { createAiRuntime } from '../ai/runtime/AiRuntime';
import { createSeededRng } from '../ai/sim/rng';
import { createRaycastEnemy } from '../game/raycast/RaycastEnemy';
import { updateRaycastEnemies } from '../game/raycast/RaycastEnemySystem';
import type { RaycastMap } from '../game/raycast/RaycastMap';

const ROOM: RaycastMap = {
  tileSize: 1,
  grid: ['#########', '#.......#', '#.......#', '#.......#', '#.......#', '#########'].map((row) =>
    Array.from(row, (ch) => (ch === '#' ? 1 : 0))
  )
};

describe('perceptrón', () => {
  it('tiene el número de pesos declarado y con pesos en cero empata (elige la primera maniobra)', () => {
    expect(NN_PARAMS).toBe(8 * 13 + 4 * 9);
    const out = forward(new Float64Array(NN_PARAMS), new Float64Array(NN_INPUTS));
    expect(out.length).toBe(NN_OUTPUTS);
    expect(argmax(out)).toBe(0);
    expect(() => forward(new Float64Array(3), new Float64Array(NN_INPUTS))).toThrow();
  });

  it('el sesgo de una salida decide cuando las entradas son cero', () => {
    const w = new Float64Array(NN_PARAMS);
    // Sesgo de la tercera salida (rodear por el otro lado): último peso de su renglón.
    w[8 * 13 + 2 * 9 + 8] = 1;
    expect(argmax(forward(w, new Float64Array(NN_INPUTS)))).toBe(2);
  });
});

describe('CMA-ES separable', () => {
  it('encuentra el máximo de una función cuadrática en 10 dimensiones', () => {
    const cma = createSepCmaes({ dimension: 10, sigma: 1, rng: createSeededRng(3) });
    const f = (x: Float64Array) => -x.reduce((s, v, i) => s + (v - (i % 3)) ** 2, 0);
    for (let g = 0; g < 200; g += 1) {
      const xs = cma.ask();
      cma.tell(xs, xs.map(f));
    }
    for (let i = 0; i < 10; i += 1) expect(cma.mean[i]).toBeCloseTo(i % 3, 1);
    expect(cma.sigma).toBeLessThan(0.1);
  });
});

describe('red de combate en el juego', () => {
  it('las entradas están entre −1 y 1 y cada maniobra es un vector unitario', () => {
    const enemy = createRaycastEnemy({ id: 'g', kind: 'GRUNT', x: 2.5, y: 2.5 });
    const context = { map: ROOM, enemies: [enemy], player: { x: 5.5, y: 2.5, alive: true, angle: Math.PI }, distance: 3, time: 0 };
    const features = combatFeatures(enemy, context);
    expect(features.length).toBe(NN_INPUTS);
    for (const v of features) expect(Math.abs(v)).toBeLessThanOrEqual(1);
    expect(features[4]).toBeCloseTo(1, 6); // el jugador mira hacia el enemigo
    const rng = createSeededRng(1);
    const steer = createNeuralCombatSteer(Float64Array.from({ length: NN_PARAMS }, () => rng() * 2 - 1));
    for (let k = 0; k < 20; k += 1) {
      const v = steer.steer(enemy, { ...context, time: k * 100 })!;
      expect(Math.hypot(v.x, v.y)).toBeCloseTo(1, 6);
    }
    expect(steer.counts.reduce((a, b) => a + b, 0)).toBe(20);
  });

  it('el sistema de enemigos usa la red solo con enemigos cuerpo a cuerpo que ven al jugador', () => {
    let calls = 0;
    const combatSteer = () => {
      calls += 1;
      return { x: 0, y: 1 };
    };
    const grunt = createRaycastEnemy({ id: 'g1', kind: 'GRUNT', x: 2.5, y: 1.5 });
    const ranged = createRaycastEnemy({ id: 'r1', kind: 'RANGED', x: 2.5, y: 4.5 });
    updateRaycastEnemies(ROOM, [grunt, ranged], { x: 6.5, y: 1.5, alive: true, angle: 0 }, 1000, 100, { combatSteer });
    expect(calls).toBe(1);
    // La red dijo "hacia abajo": el GRUNT bajó en lugar de ir hacia el jugador (a la derecha).
    expect(grunt.y).toBeGreaterThan(1.5);
    expect(grunt.x).toBeCloseTo(2.5, 6);
  });

  it('los pesos entrenados tienen el tamaño de la red y el runtime solo los usa en el modo red', () => {
    expect(trainedNet.params).toBe(NN_PARAMS);
    expect(trainedNet.weights.length).toBe(NN_PARAMS);
    expect(trainedNet.weights.every((w) => Number.isFinite(w))).toBe(true);
    const runtime = createAiRuntime({ seed: 1, query: '?ia=red' });
    expect(runtime.navigationMode).toBe('red');
    expect(runtime.combatNet()).toBeDefined();
    expect(runtime.navigator()).toBeDefined();
    expect(runtime.panelLines({ nowMs: 0, bossAlive: false, playerAlive: true, health: 100, maxHealth: 100 }).join('\n')).toContain('red de combate');
    expect(createAiRuntime({ seed: 1, query: '?ia=astar' }).combatNet()).toBeUndefined();
  });
});
