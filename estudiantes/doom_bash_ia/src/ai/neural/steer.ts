/**
 * La red neuronal como maniobra de combate de los enemigos cuerpo a cuerpo.
 *
 * Cuando un enemigo ya ve al jugador, en lugar de la maniobra táctica escrita a mano (`computeTacticalMoveDirection`)
 * la red mira 12 números de la situación y elige una de cuatro maniobras: acercarse, rodear por un lado, rodear por
 * el otro o retroceder. El ataque cuerpo a cuerpo sigue siendo el del juego (si está en rango, ataca).
 */
import { getEnemyConfig } from '../../game/entities/enemyConfig';
import type { RaycastEnemy } from '../../game/raycast/RaycastEnemy';
import type { RaycastCombatSteerContext } from '../../game/raycast/RaycastEnemySystem';
import { castRay, type RaycastMap } from '../../game/raycast/RaycastMap';
import type { MovementVector } from '../../game/systems/MovementSystem';
import { argmax, forward, NN_HIDDEN, NN_INPUTS, NN_OUTPUTS } from './mlp';

const GRID_SCALE = 100;
const FREE_CAP = 3;

function freeDistance(map: RaycastMap, x: number, y: number, angle: number): number {
  return Math.min(FREE_CAP, castRay(map, x, y, angle, angle).distance) / FREE_CAP;
}

/** Las 12 entradas de la red, todas entre −1 y 1. */
export function combatFeatures(
  enemy: RaycastEnemy,
  context: RaycastCombatSteerContext,
  out: Float64Array = new Float64Array(NN_INPUTS)
): Float64Array {
  const { player, map, enemies, distance, time } = context;
  const toPlayer = Math.atan2(player.y - enemy.y, player.x - enemy.x);
  const config = getEnemyConfig(enemy.kind, 'raycast');
  out[0] = Math.min(distance, 10) / 10;
  out[1] = distance * GRID_SCALE <= config.attackRange * 1.3 ? 1 : 0;
  out[2] = 1; // la red solo decide con el jugador a la vista
  out[3] = enemy.maxHealth > 0 ? enemy.health / enemy.maxHealth : 0;
  if (player.angle === undefined) {
    out[4] = 0;
    out[5] = 0;
  } else {
    // ¿El jugador apunta hacia el enemigo? 1 = de frente, −1 = de espaldas; el seno dice de qué lado.
    const fromPlayer = toPlayer + Math.PI;
    out[4] = Math.cos(fromPlayer - player.angle);
    out[5] = Math.sin(fromPlayer - player.angle);
  }
  out[6] = freeDistance(map, enemy.x, enemy.y, toPlayer);
  out[7] = freeDistance(map, enemy.x, enemy.y, toPlayer + Math.PI / 2);
  out[8] = freeDistance(map, enemy.x, enemy.y, toPlayer - Math.PI / 2);
  out[9] = freeDistance(map, enemy.x, enemy.y, toPlayer + Math.PI);
  let allies = 0;
  for (const other of enemies) {
    if (other === enemy || !other.alive) continue;
    if (Math.hypot(other.x - enemy.x, other.y - enemy.y) <= 3) allies += 1;
  }
  out[10] = Math.min(allies, 3) / 3;
  out[11] = enemy.hitFlashUntil > time ? 1 : 0;
  return out;
}

export interface NeuralCombatSteer {
  steer: (enemy: RaycastEnemy, context: RaycastCombatSteerContext) => MovementVector | null;
  /** Cuántas veces eligió cada maniobra (mismo orden que `NN_MANEUVERS`). */
  readonly counts: number[];
}

export function createNeuralCombatSteer(weights: ArrayLike<number>): NeuralCombatSteer {
  const input = new Float64Array(NN_INPUTS);
  const hidden = new Float64Array(NN_HIDDEN);
  const output = new Float64Array(NN_OUTPUTS);
  const counts = [0, 0, 0, 0];
  return {
    counts,
    steer(enemy, context) {
      combatFeatures(enemy, context, input);
      const choice = argmax(forward(weights, input, output, hidden));
      counts[choice] += 1;
      const dx = context.player.x - enemy.x;
      const dy = context.player.y - enemy.y;
      const length = Math.hypot(dx, dy) || 1;
      const ux = dx / length;
      const uy = dy / length;
      switch (choice) {
        case 0:
          return { x: ux, y: uy };
        case 1:
          return { x: -uy, y: ux };
        case 2:
          return { x: uy, y: -ux };
        default:
          return { x: -ux, y: -uy };
      }
    }
  };
}
