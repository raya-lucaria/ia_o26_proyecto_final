import type { MemoriaEnemigos } from '../../ai/memoria/memoriaEnemigos';
import { getEnemyConfig } from '../entities/enemyConfig';
import { getDirection } from '../systems/EnemyBehaviorSystem';
import type { MovementVector } from '../systems/MovementSystem';
import { decayEnemyFlinch } from './RaycastCombatFeel';
import { castRay, type RaycastMap } from './RaycastMap';
import { collides } from './RaycastMovement';
import { isRaycastEnemyTelegraphing, type RaycastEnemy, type RaycastPlayerTarget } from './RaycastEnemy';
import type { RaycastEnemyNavigator } from './RaycastEnemyNavigator';
import {
  RAYCAST_ALERT_AFTER_LOSS_MS,
  RAYCAST_ALERT_ARRIVE_EPSILON,
  RAYCAST_PATROL_WAYPOINT_EPSILON,
  advancePatrolWaypointIndex,
  hashStringToSeed
} from './RaycastPatrol';
import {
  accumulateRoamStuck,
  pickOpenRoamHeadingToward,
  pickPatrolRetargetNearHome,
  RAYCAST_ROAM_REDIRECT_MIN_MS,
  RAYCAST_ROAM_REDIRECT_VAR_MS,
  RAYCAST_ROAM_STUCK_THRESHOLD_MS
} from './RaycastEnemyRoam';
import {
  accumulateTacticalStuck,
  computeTacticalMoveDirection,
  decideRaycastEnemyBehavior,
  getRaycastTacticProfile,
  isRaycastMemoryActive,
  markRaycastPlayerSeen,
  notifyRaycastEnemyDamaged,
  notifyRaycastGunfire
} from './RaycastEnemyTactics';

const GRID_SCALE = 100;
/** Hearing radius as a fraction of detection (grid units); no LOS required. */
export const RAYCAST_HEARING_RANGE_FACTOR = 0.68;
const PROJECTILE_RADIUS = 0.08;
const PROJECTILE_LIFETIME_MS = 1800;
const RANGED_MUZZLE_OFFSET = 0.16;

export interface RaycastEnemyProjectile {
  x: number;
  y: number;
  vx: number;
  vy: number;
  damage: number;
  radius: number;
  alive: boolean;
  color: number;
  createdAt: number;
}

export interface RaycastEnemyUpdateResult {
  meleeDamage: number;
  spawnedProjectiles: RaycastEnemyProjectile[];
  flashActivations: { enemyId: string; baseDurationMs: number }[];
}

export type { RaycastPlayerTarget } from './RaycastEnemy';

export interface RaycastEnemyRuntimeModifiers {
  speedMultiplier?: number;
  projectileSpeedMultiplier?: number;
  /** Opcional: navegación por rutas. Sin él, los enemigos se mueven con la regla original. */
  navigator?: RaycastEnemyNavigator;
  /**
   * Opcional: a dónde ir cuando el enemigo NO tiene al jugador detectado (lo usa el acechador estilo Alien).
   * Si devuelve un punto, sustituye a la memoria de "última posición conocida" y a la patrulla. Con
   * `ignorePlayer`, el enemigo se comporta como si no detectara al jugador (retirada del director).
   * Sin él, o si devuelve null, todo funciona exactamente como antes.
   */
  searchGoal?: (enemy: RaycastEnemy, time: number) => RaycastSearchGoal | null;
  /**
   * Opcional: hacia dónde moverse en combate cuando un enemigo cuerpo a cuerpo ya ve al jugador (lo usa la red
   * neuronal). Si devuelve un vector, sustituye a la maniobra táctica de siempre; el ataque no cambia.
   * Sin él, o si devuelve null, todo funciona exactamente como antes.
   */
  combatSteer?: (enemy: RaycastEnemy, context: RaycastCombatSteerContext) => MovementVector | null;
  /** Memoria probabilística opcional para los enemigos. */
  memoria?: MemoriaEnemigos;
}

export interface RaycastCombatSteerContext {
  map: RaycastMap;
  enemies: readonly RaycastEnemy[];
  player: RaycastPlayerTarget;
  distance: number;
  time: number;
}

export interface RaycastSearchGoal {
  x: number;
  y: number;
  ignorePlayer?: boolean;
  /** Fracción de la velocidad de persecución (por omisión 0.7). */
  speedFactor?: number;
}

export function computeRaycastEnemyPlayerAwareness(
  hasSight: boolean,
  distanceWorld: number,
  detectionRangeGrid: number
): { sees: boolean; hears: boolean; aware: boolean } {
  const distGrid = distanceWorld * GRID_SCALE;
  const sees = hasSight && distGrid <= detectionRangeGrid;
  const hears = !hasSight && distGrid <= detectionRangeGrid * RAYCAST_HEARING_RANGE_FACTOR;
  return { sees, hears, aware: sees || hears };
}

function createEnemySaltedRng(enemyId: string, salt: number): () => number {
  let s = (hashStringToSeed(enemyId) ^ (salt >>> 0)) >>> 0;
  return () => {
    s = (Math.imul(s, 1664525) + 1013904223) >>> 0;
    return (s >>> 8) / 0x1000000;
  };
}

export { notifyRaycastEnemyDamaged, notifyRaycastGunfire };

export function updateRaycastEnemies(
  map: RaycastMap,
  enemies: RaycastEnemy[],
  player: RaycastPlayerTarget,
  time: number,
  deltaMs: number,
  modifiers: RaycastEnemyRuntimeModifiers = {}
): RaycastEnemyUpdateResult {
  let meleeDamage = 0;
  const spawnedProjectiles: RaycastEnemyProjectile[] = [];
  const flashActivations: { enemyId: string; baseDurationMs: number }[] = [];

  const deltaSeconds = deltaMs / 1000;
  enemies.forEach((enemy) => {
    decayEnemyFlinch(enemy, deltaSeconds);
    if (!enemy.alive || !player.alive) return;
    if (isRaycastEnemyTelegraphing(enemy, time)) return;
    if ((enemy.staggerUntil ?? 0) > time) {
      enemy.attackWindupStartedAt = 0;
      enemy.attackWindupUntil = 0;
      return;
    }
    if (enemy.spawnTelegraphUntil > 0) {
      enemy.spawnTelegraphStartedAt = 0;
      enemy.spawnTelegraphUntil = 0;
    }

    const config = getEnemyConfig(enemy.kind, 'raycast');
    const profile = getRaycastTacticProfile(enemy.kind);
    const distance = Math.hypot(player.x - enemy.x, player.y - enemy.y);
    const hasSight = hasLineOfSight(map, enemy, player);

    if (enemy.kind !== 'RANGED' && enemy.attackWindupUntil > 0) {
      if (time < enemy.attackWindupUntil) return;
      enemy.attackWindupStartedAt = 0;
      enemy.attackWindupUntil = 0;
      if (distance * GRID_SCALE <= config.attackRange && hasSight) {
        enemy.lastAttack = time;
        meleeDamage += Math.max(1, Math.round(config.damage * (enemy.damageMultiplier ?? 1)));
      }
      return;
    }

    const search = modifiers.searchGoal?.(enemy, time) ?? null;
    const awareness = computeRaycastEnemyPlayerAwareness(hasSight, distance, config.detectionRange);
    const aware = search?.ignorePlayer ? false : awareness.aware;
    const { sees } = awareness;
    // Si el enemigo ve al jugador, registra su casilla.
    if (modifiers.memoria) {
      if (sees) {
        // Ver al jugador cuenta como una observación exacta.
        const x = Math.floor(player.x);
        const y = Math.floor(player.y);

        if (map.grid[y]?.[x] === 0) {
          modifiers.memoria.observar(enemy.id, map.grid, x, y);
        }
      }

      if (aware) {
        // Mientras lo ve o lo escucha, no avanza el reloj.
        modifiers.memoria.pausarAvance(enemy.id);
      } else {
        // Si ya no lo detecta, empieza o continúa la espera.
        modifiers.memoria.avanzarConTiempo(enemy.id, map.grid, time);
      }
    }
    if (enemy.kind === 'FLASHER' && aware && hasSight && distance <= 3.1) {
      const nextFlashAt = enemy.flashCooldownUntil ?? 0;
      if (time >= nextFlashAt) {
        enemy.flashCooldownUntil = time + 3600;
        flashActivations.push({ enemyId: enemy.id, baseDurationMs: 1000 });
      }
    }

    let decision = decideRaycastEnemyBehavior(distance, enemy.alive, player.alive && aware, config, profile);

    if (decision.action === 'RANGED_ATTACK' && !hasSight) {
      decision = { action: 'CHASE', speedMultiplier: 0.82 };
    }

    if (decision.action !== 'IDLE') {
      markRaycastPlayerSeen(enemy, player, time);
    } else if (
      (!modifiers.memoria || aware) &&
      (isRaycastMemoryActive(enemy, time) || time < enemy.alertUntilTime)
    ) {
      enemy.lastKnownPlayerX = player.x;
      enemy.lastKnownPlayerY = player.y;
    }

    if (enemy.wasCombatActiveLastTick && decision.action === 'IDLE') {
      enemy.alertUntilTime = time + RAYCAST_ALERT_AFTER_LOSS_MS;
    }
    enemy.wasCombatActiveLastTick = decision.action !== 'IDLE';

    if (decision.action === 'IDLE') {
      enemy.attackWindupStartedAt = 0;
      enemy.attackWindupUntil = 0;

      if (search) {
        const searchSpeed = (config.speed / GRID_SCALE) * (search.speedFactor ?? 0.7);
        const plannedSearch = modifiers.navigator?.steer(map, enemy, enemies, search.x, search.y, time);
        const searchHeading = plannedSearch
          ? 0
          : pickOpenRoamHeadingToward(map, enemy.x, enemy.y, enemy.radius, search.x, search.y);
        moveEnemy(
          map,
          enemy,
          plannedSearch ?? { x: Math.cos(searchHeading), y: Math.sin(searchHeading) },
          searchSpeed * (modifiers.speedMultiplier ?? 1) * (enemy.speedMultiplier ?? 1),
          deltaMs
        );
        return;
      }

      // Si perdió al jugador, usa la casilla más probable
      // de su memoria como destino de búsqueda.
      if (!aware && modifiers.memoria) {
        const objetivo = modifiers.memoria.objetivo(enemy.id, map.grid);

        if (objetivo) {
          enemy.lastKnownPlayerX = objetivo.x + 0.5;
          enemy.lastKnownPlayerY = objetivo.y + 0.5;
        } else {
          // Sin una casilla probable, termina la búsqueda actual.
          enemy.alertUntilTime = 0;
          enemy.lastSeenPlayerAt = 0;
        }
      }
      if (time < enemy.alertUntilTime || isRaycastMemoryActive(enemy, time)) {
        const distLK = Math.hypot(enemy.lastKnownPlayerX - enemy.x, enemy.lastKnownPlayerY - enemy.y);
        if (distLK < RAYCAST_ALERT_ARRIVE_EPSILON) {
          const objetivo = !aware
            ? modifiers.memoria?.objetivo(enemy.id, map.grid)
            : null;

          if (objetivo && modifiers.memoria) {
            // La casilla se revisó sin detectar al jugador.
            const quedanOpciones = modifiers.memoria.revisar(
              enemy.id,
              objetivo.x,
              objetivo.y
            );

            const siguiente = quedanOpciones
              ? modifiers.memoria.objetivo(enemy.id, map.grid)
              : null;

            if (siguiente) {
              // En la siguiente actualización buscará esta casilla.
              enemy.lastKnownPlayerX = siguiente.x + 0.5;
              enemy.lastKnownPlayerY = siguiente.y + 0.5;
            } else {
              enemy.alertUntilTime = 0;
              enemy.lastSeenPlayerAt = 0;
            }
          } else {
            // Conserva la finalización original si no hay objetivo.
            enemy.alertUntilTime = 0;
            enemy.lastSeenPlayerAt = 0;
          }
        } else {
          const alertSpeed = (config.speed / GRID_SCALE) * 0.5;
          const plannedSteer = modifiers.navigator?.steer(
            map,
            enemy,
            enemies,
            enemy.lastKnownPlayerX,
            enemy.lastKnownPlayerY,
            time
          );
          const alertSteer = plannedSteer
            ? 0
            : pickOpenRoamHeadingToward(
                map,
                enemy.x,
                enemy.y,
                enemy.radius,
                enemy.lastKnownPlayerX,
                enemy.lastKnownPlayerY
              );
          moveEnemy(
            map,
            enemy,
            plannedSteer ?? { x: Math.cos(alertSteer), y: Math.sin(alertSteer) },
            alertSpeed * (modifiers.speedMultiplier ?? 1) * (enemy.speedMultiplier ?? 1),
            deltaMs
          );
        }
        return;
      }

      const home = enemy.patrolWaypoints[0] ?? { x: enemy.x, y: enemy.y };
      let targetWp = enemy.patrolWaypoints[enemy.patrolWaypointIndex] ?? home;
      const distWp = Math.hypot(targetWp.x - enemy.x, targetWp.y - enemy.y);

      if (distWp < RAYCAST_PATROL_WAYPOINT_EPSILON) {
        enemy.patrolWaypointIndex = advancePatrolWaypointIndex(
          enemy.patrolWaypointIndex,
          enemy.patrolWaypoints.length,
          true
        );
        enemy.roamStuckMs = Math.max(0, enemy.roamStuckMs - deltaMs * 0.85);
        return;
      }

      const patrolSpeed = (config.speed / GRID_SCALE) * (enemy.kind === 'STALKER' ? 0.54 : 0.47);
      const beforeX = enemy.x;
      const beforeY = enemy.y;

      if (time >= enemy.roamNextRedirectAt || enemy.roamStuckMs >= RAYCAST_ROAM_STUCK_THRESHOLD_MS) {
        const stuck = enemy.roamStuckMs >= RAYCAST_ROAM_STUCK_THRESHOLD_MS;
        if (stuck && enemy.patrolWaypoints.length > 1) {
          const idx = enemy.patrolWaypointIndex <= 0 ? 1 : enemy.patrolWaypointIndex;
          const rng = createEnemySaltedRng(enemy.id, Math.floor(time));
          enemy.patrolWaypoints[idx] = pickPatrolRetargetNearHome(map, home.x, home.y, enemy.radius, rng);
          enemy.patrolWaypointIndex = idx;
        } else {
          let next = (enemy.patrolWaypointIndex + 1) % enemy.patrolWaypoints.length;
          if (next === 0) next = 1;
          enemy.patrolWaypointIndex = next;
        }
        const stagger = (enemy.id.charCodeAt(0) + enemy.id.length * 17) % RAYCAST_ROAM_REDIRECT_VAR_MS;
        enemy.roamNextRedirectAt = time + RAYCAST_ROAM_REDIRECT_MIN_MS + stagger;
        enemy.roamStuckMs = stuck ? 0 : enemy.roamStuckMs * 0.38;
        targetWp = enemy.patrolWaypoints[enemy.patrolWaypointIndex] ?? home;
      }

      const steer = pickOpenRoamHeadingToward(map, enemy.x, enemy.y, enemy.radius, targetWp.x, targetWp.y);
      enemy.roamHeadingRad = steer;
      moveEnemy(
        map,
        enemy,
        { x: Math.cos(steer), y: Math.sin(steer) },
        patrolSpeed * (modifiers.speedMultiplier ?? 1) * (enemy.speedMultiplier ?? 1),
        deltaMs
      );

      const moved = Math.hypot(enemy.x - beforeX, enemy.y - beforeY);
      enemy.roamStuckMs = accumulateRoamStuck(moved, deltaMs, enemy.roamStuckMs);
      return;
    }

    if (decision.action === 'CHASE' || decision.action === 'RETREAT') {
      enemy.attackWindupStartedAt = 0;
      enemy.attackWindupUntil = 0;
      const beforeX = enemy.x;
      const beforeY = enemy.y;
      // Sin línea de visión la recta al jugador atraviesa paredes: con navegador se sigue una ruta planeada.
      const plannedPrimary =
        decision.action === 'CHASE' && !hasSight
          ? modifiers.navigator?.steer(map, enemy, enemies, player.x, player.y, time) ?? undefined
          : undefined;
      const learnedSteer =
        hasSight && enemy.kind !== 'RANGED'
          ? modifiers.combatSteer?.(enemy, { map, enemies, player, distance, time }) ?? null
          : null;
      const steer = learnedSteer ?? computeTacticalMoveDirection({
        enemy,
        enemies,
        player,
        map,
        config,
        profile,
        decision,
        time,
        deltaMs,
        primaryOverride: plannedPrimary
      });
      moveEnemy(
        map,
        enemy,
        steer,
        (config.speed / GRID_SCALE) * decision.speedMultiplier * (modifiers.speedMultiplier ?? 1) * (enemy.speedMultiplier ?? 1),
        deltaMs
      );
      const moved = Math.hypot(enemy.x - beforeX, enemy.y - beforeY);
      enemy.tacticalStuckMs = accumulateTacticalStuck(moved, deltaMs, enemy.tacticalStuckMs);
    }

    if (decision.action === 'MELEE_ATTACK' && canAttack(enemy, time)) {
      enemy.attackWindupStartedAt = time;
      enemy.attackWindupUntil = time + config.attackWindupMs;
      return;
    }

    if (decision.action === 'RANGED_ATTACK') {
      if (!canAttack(enemy, time)) {
        enemy.attackWindupStartedAt = 0;
        enemy.attackWindupUntil = 0;
        return;
      }

      if (enemy.attackWindupUntil === 0) {
        enemy.attackWindupStartedAt = time;
        enemy.attackWindupUntil = time + config.attackWindupMs;
        return;
      }

      if (time >= enemy.attackWindupUntil) {
        enemy.lastAttack = time;
        enemy.attackWindupStartedAt = 0;
        enemy.attackWindupUntil = 0;
        spawnedProjectiles.push(createRaycastEnemyProjectile(enemy, player, time, modifiers));
      }
    }
  });

  return { meleeDamage, spawnedProjectiles, flashActivations };
}

export function updateRaycastEnemyProjectiles(
  map: RaycastMap,
  projectiles: RaycastEnemyProjectile[],
  player: RaycastPlayerTarget,
  time: number,
  deltaMs: number
): number {
  let damage = 0;
  const deltaSeconds = deltaMs / 1000;

  projectiles.forEach((projectile) => {
    if (!projectile.alive) return;

    projectile.x += projectile.vx * deltaSeconds;
    projectile.y += projectile.vy * deltaSeconds;

    if (time - projectile.createdAt > PROJECTILE_LIFETIME_MS || collides(map, projectile.x, projectile.y, projectile.radius)) {
      projectile.alive = false;
      return;
    }

    if (player.alive && Math.hypot(projectile.x - player.x, projectile.y - player.y) <= 0.28) {
      projectile.alive = false;
      damage += projectile.damage;
    }
  });

  return damage;
}

export function hasLineOfSight(map: RaycastMap, from: MovementVector, to: MovementVector): boolean {
  const distance = Math.hypot(to.x - from.x, to.y - from.y);
  const angle = Math.atan2(to.y - from.y, to.x - from.x);
  const hit = castRay(map, from.x, from.y, angle, angle);
  return hit.distance + 0.08 >= distance;
}

function canAttack(enemy: RaycastEnemy, time: number): boolean {
  return time - enemy.lastAttack >= getEnemyConfig(enemy.kind, 'raycast').attackCooldownMs;
}

function moveEnemy(map: RaycastMap, enemy: RaycastEnemy, direction: MovementVector, speed: number, deltaMs: number): void {
  const deltaSeconds = deltaMs / 1000;
  const nextX = enemy.x + direction.x * speed * deltaSeconds;
  const nextY = enemy.y + direction.y * speed * deltaSeconds;

  if (!collides(map, nextX, enemy.y, enemy.radius)) enemy.x = nextX;
  if (!collides(map, enemy.x, nextY, enemy.radius)) enemy.y = nextY;
}

function createRaycastEnemyProjectile(
  enemy: RaycastEnemy,
  player: RaycastPlayerTarget,
  time: number,
  modifiers: RaycastEnemyRuntimeModifiers
): RaycastEnemyProjectile {
  const config = getEnemyConfig(enemy.kind, 'raycast');
  const direction = getDirection(enemy, player);
  const speed =
    ((config.projectileSpeed ?? 320) / GRID_SCALE) *
    (modifiers.projectileSpeedMultiplier ?? 1) *
    (enemy.projectileSpeedMultiplier ?? 1);

  return {
    x: enemy.x + direction.x * (enemy.radius + RANGED_MUZZLE_OFFSET),
    y: enemy.y + direction.y * (enemy.radius + RANGED_MUZZLE_OFFSET),
    vx: direction.x * speed,
    vy: direction.y * speed,
    damage: Math.max(1, Math.round(config.damage * (enemy.damageMultiplier ?? 1))),
    radius: PROJECTILE_RADIUS,
    alive: true,
    color: config.color,
    createdAt: time
  };
}
