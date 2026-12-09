/**
 * Red neuronal de combate para los enemigos: entrenamiento con CMA-ES separable y medición.
 *
 *   npm run bench:red                       # versión 2: 40 generaciones + prueba con 100 semillas (unos 45 minutos)
 *   npm run bench:red -- --gens 5 --test 10 # prueba rápida
 *   npm run bench:red -- --episodes 4 --val 12 --test-start 10001 --tag v1   # reproduce la versión 1
 *
 * Versión 1 (28 nov): 4 episodios por nivel y candidato (12 en total), validación con 12 semillas, prueba con
 * 10001-10100. Resultado neutro con una aptitud muy ruidosa. Versión 2 (28 nov, protocolo fijado antes de correrla):
 * 12 episodios por nivel y candidato (36), validación con 24 semillas (72 episodios) y prueba con semillas NUEVAS
 * 20001-20100, porque las de la versión 1 ya se habían visto. Misma red, mismo escenario, mismas 40 generaciones.
 * Se decidió de antemano que el juego usa los pesos de la versión 2.
 *
 * Escenario (el mismo para entrenar y probar): jugador invulnerable 60 s, enemigos con navegación A*, alertados cada
 * 2 s (saben dónde está el jugador) y oleadas del director del juego. Sin oleadas, el bot guionado mata a los
 * enemigos del nivel sin recibir daño y no hay nada que aprender.
 *
 * Aptitud = daño medio que los enemigos le hacen al jugador (más es mejor para los enemigos).
 *
 * Semillas separadas, como en la unidad de aprendizaje de máquina:
 *  - Entrenamiento: en cada generación, semillas nuevas (por omisión 12 por nivel de entrenamiento), las mismas para todos los
 *    candidatos de esa generación.
 *  - Validación: semillas 5001 en adelante (por omisión 24) en los tres niveles; se evalúa la media de la distribución en cada generación y
 *    se elige la generación con mejor validación.
 *  - Prueba: semillas 20001 en adelante (versión 1: 10001), una sola vez, en los tres niveles de entrenamiento y en uno que la red no vio
 *    (shard-vault), contra el bot guionado (el del entrenamiento) y contra uno de habilidad 0.5 (que no vio).
 *
 * Escribe src/ai/neural/red-pesos.json (los pesos que usa el juego), resultados/red-curva.csv, bench-red.md y bench-red.csv.
 */
import { mkdirSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createAStarNavigator } from '../src/ai/astar/navigator';
import { createSepCmaes } from '../src/ai/neural/cmaes';
import { NN_MANEUVERS, NN_PARAMS } from '../src/ai/neural/mlp';
import { createNeuralCombatSteer } from '../src/ai/neural/steer';
import { scriptedBotFactory, skilledBotFactory } from '../src/ai/sim/bots';
import { createSeededRng } from '../src/ai/sim/rng';
import { runEpisode, type EpisodeOptions } from '../src/ai/sim/runEpisode';
import { summarize } from '../src/ai/sim/stats';
import type { SimBotFactory } from '../src/ai/types';

function arg(name: string, fallback: number): number {
  const index = process.argv.indexOf(`--${name}`);
  return index >= 0 && process.argv[index + 1] ? Number(process.argv[index + 1]) : fallback;
}

const GENERATIONS = arg('gens', 40);
const TEST_START = arg('test-start', 20001);
const TEST_SEEDS = Array.from({ length: arg('test', 100) }, (_, i) => TEST_START + i);
const VALIDATION_SEEDS = Array.from({ length: arg('val', 24) }, (_, i) => 5001 + i);
const TRAIN_LEVELS = ['access-node', 'glass-cistern', 'relay-catacomb'];
const UNSEEN_LEVEL = 'shard-vault';
const TRAIN_PER_LEVEL = arg('episodes', 12);
if (TRAIN_PER_LEVEL * TRAIN_LEVELS.length > 40) throw new Error('Máximo 13 episodios por nivel (40 semillas por generación)');
const tagIndex = process.argv.indexOf('--tag');
const TAG = tagIndex >= 0 ? process.argv[tagIndex + 1] : 'v2';
const SUFFIX = TAG === 'v2' ? '' : `-${TAG}`;
const WAVES = {
  maxEnemiesAlive: 8,
  maxTotalSpawns: 40,
  openingSpawnCount: 4,
  baseSpawnCooldownMs: 2500,
  buildUpSpawnCooldownMs: 2000,
  ambushSpawnCooldownMs: 1200,
  highIntensitySpawnCooldownMs: 1500
};

type Steer = NonNullable<EpisodeOptions['combatSteerFactory']>;

function episode(levelId: string, seed: number, bot: SimBotFactory, steer: Steer | undefined) {
  return runEpisode({
    levelId,
    seed,
    bot,
    invulnerable: true,
    maxMs: 60_000,
    alertRefreshMs: 2000,
    directorConfig: WAVES,
    navigatorFactory: () => createAStarNavigator(),
    combatSteerFactory: steer
  });
}

function netSteer(weights: ArrayLike<number>): Steer {
  return () => createNeuralCombatSteer(weights).steer;
}

function meanDamage(weights: ArrayLike<number>, pairs: Array<[string, number]>): number {
  let sum = 0;
  for (const [level, seed] of pairs) sum += episode(level, seed, scriptedBotFactory, netSteer(weights)).damageTaken;
  return sum / pairs.length;
}

// ---------- 1. Entrenamiento ----------
const rng = createSeededRng(20261128);
const cma = createSepCmaes({ dimension: NN_PARAMS, sigma: 0.5, rng });
const validationPairs: Array<[string, number]> = TRAIN_LEVELS.flatMap((level) => VALIDATION_SEEDS.map((seed): [string, number] => [level, seed]));
const curve = ['generation,train_best,train_mean,validation_mean_vector,sigma'];
let best = { generation: -1, validation: -Infinity, weights: new Float64Array(NN_PARAMS) };
const started = Date.now();
for (let g = 0; g < GENERATIONS; g += 1) {
  const trainPairs: Array<[string, number]> = TRAIN_LEVELS.flatMap((level, li) =>
    Array.from({ length: TRAIN_PER_LEVEL }, (_, k): [string, number] => [level, 100 + g * 40 + li * TRAIN_PER_LEVEL + k])
  );
  const candidates = cma.ask();
  const fitness = candidates.map((w) => meanDamage(w, trainPairs));
  cma.tell(candidates, fitness);
  const validation = meanDamage(cma.mean, validationPairs);
  if (validation > best.validation) best = { generation: g, validation, weights: Float64Array.from(cma.mean) };
  const trainMean = fitness.reduce((a, b) => a + b, 0) / fitness.length;
  curve.push([g, Math.max(...fitness).toFixed(2), trainMean.toFixed(2), validation.toFixed(2), cma.sigma.toFixed(4)].join(','));
  console.log(
    `gen ${g}: mejor ${Math.max(...fitness).toFixed(1)}, media ${trainMean.toFixed(1)}, validación ${validation.toFixed(1)} (σ ${cma.sigma.toFixed(3)}, ${((Date.now() - started) / 1000).toFixed(0)} s)`
  );
}

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
writeFileSync(
  TAG === 'v2' ? join(root, 'src', 'ai', 'neural', 'red-pesos.json') : join(root, 'resultados', `red-pesos${SUFFIX}.json`),
  `${JSON.stringify({
    version: TAG,
    generation: best.generation,
    validationDamage: Number(best.validation.toFixed(3)),
    params: NN_PARAMS,
    weights: Array.from(best.weights, (w) => Number(w.toFixed(6)))
  })}\n`
);

// ---------- 2. Prueba (una sola vez) ----------
const randomWeights = Float64Array.from({ length: NN_PARAMS }, () => rng() * 2 - 1);
const always = (k: number): Steer => () => (enemy, context) => {
  const dx = context.player.x - enemy.x;
  const dy = context.player.y - enemy.y;
  const l = Math.hypot(dx, dy) || 1;
  const ux = dx / l;
  const uy = dy / l;
  return [{ x: ux, y: uy }, { x: -uy, y: ux }, { x: uy, y: -ux }, { x: -ux, y: -uy }][k];
};
const POLICIES: Array<[string, Steer | undefined]> = [
  ['táctica original', undefined],
  ['siempre acercarse', always(0)],
  ['red al azar (sin entrenar)', netSteer(randomWeights)],
  ['red entrenada', netSteer(best.weights)]
];
const BOTS: Array<[string, SimBotFactory]> = [
  ['guionado (el del entrenamiento)', scriptedBotFactory],
  ['habilidad 0.5 (no visto)', skilledBotFactory(0.5)]
];

const csv = ['level,bot,policy,seed,damage,enemies_killed,director_spawns'];
const rows = ['| Nivel | Jugador | Política | Daño al jugador en 60 s | Enemigos que mató el jugador |', '|---|---|---|---|---|'];
const paired: string[] = [];
for (const level of [...TRAIN_LEVELS, UNSEEN_LEVEL]) {
  for (const [botName, bot] of BOTS) {
    const damageBy = new Map<string, number[]>();
    for (const [policyName, steer] of POLICIES) {
      const results = TEST_SEEDS.map((seed) => episode(level, seed, bot, steer));
      damageBy.set(policyName, results.map((r) => r.damageTaken));
      results.forEach((r, i) => csv.push([level, botName, policyName, TEST_SEEDS[i], r.damageTaken.toFixed(1), r.enemiesKilled, r.directorSpawns].join(',')));
      const d = summarize(results.map((r) => r.damageTaken));
      const k = summarize(results.map((r) => r.enemiesKilled));
      rows.push(`| ${level}${level === UNSEEN_LEVEL ? ' (no visto)' : ''} | ${botName} | ${policyName} | ${d.mean.toFixed(1)} ± ${d.ci95.toFixed(1)} | ${k.mean.toFixed(1)} ± ${k.ci95.toFixed(1)} |`);
    }
    const net = damageBy.get('red entrenada')!;
    const diffAgainst = (name: string) => {
      const base = damageBy.get(name)!;
      const s = summarize(net.map((v, i) => v - base[i]));
      return `${s.mean.toFixed(1)} ± ${s.ci95.toFixed(1)}`;
    };
    paired.push(`| ${level} | ${botName} | ${diffAgainst('táctica original')} | ${diffAgainst('siempre acercarse')} | ${diffAgainst('red al azar (sin entrenar)')} |`);
    console.log(`${level} / ${botName} listo`);
  }
}

// Qué maniobras usa la red entrenada (un episodio por nivel de prueba con el bot guionado).
const usage = createNeuralCombatSteer(best.weights);
for (const level of [...TRAIN_LEVELS, UNSEEN_LEVEL]) {
  for (const seed of TEST_SEEDS.slice(0, 10)) episode(level, seed, scriptedBotFactory, () => usage.steer);
}
const totalUse = usage.counts.reduce((a, b) => a + b, 0) || 1;
const usageLine = NN_MANEUVERS.map((name, i) => `${name} ${((usage.counts[i] / totalUse) * 100).toFixed(0)} %`).join(', ');

const outDir = join(root, 'resultados');
mkdirSync(outDir, { recursive: true });
writeFileSync(join(outDir, `red-curva${SUFFIX}.csv`), `${curve.join('\n')}\n`);
writeFileSync(join(outDir, `bench-red${SUFFIX}.csv`), `${csv.join('\n')}\n`);
writeFileSync(
  join(outDir, `bench-red${SUFFIX}.md`),
  `# Red neuronal de combate (CMA-ES separable), versión ${TAG.replace('v', '')}

Red: ${NN_PARAMS} pesos (12 entradas, 8 ocultas con tanh, 4 maniobras). Entrenamiento: ${GENERATIONS} generaciones de
sep-CMA-ES (λ = ${cma.lambda}, σ inicial 0.5), aptitud = daño medio al bot guionado en ${TRAIN_PER_LEVEL * TRAIN_LEVELS.length} episodios nuevos por generación.
Generación elegida por validación (semillas 5001-${5000 + VALIDATION_SEEDS.length}, ${VALIDATION_SEEDS.length * TRAIN_LEVELS.length} episodios): **${best.generation}**, con ${best.validation.toFixed(2)} de daño medio en validación.
Curva completa: \`red-curva${SUFFIX}.csv\`.

Escenario: jugador invulnerable 60 s, enemigos con A*, alertados cada 2 s y oleadas del director.
Prueba: semillas ${TEST_SEEDS[0]} a ${TEST_SEEDS[TEST_SEEDS.length - 1]} (${TEST_SEEDS.length}), una sola vez. Media ± IC95.

${rows.join('\n')}

## Diferencia pareada: red entrenada menos cada alternativa (daño al jugador, mismas semillas)

| Nivel | Jugador | − táctica original | − siempre acercarse | − red al azar |
|---|---|---|---|---|
${paired.join('\n')}

Maniobras que elige la red entrenada (10 episodios por nivel, bot guionado): ${usageLine}.
`
);
console.log('Listo.');
