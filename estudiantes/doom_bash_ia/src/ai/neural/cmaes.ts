/**
 * CMA-ES separable (sep-CMA-ES, Ros y Hansen 2008), sin librerías.
 *
 * Es la "estrategia evolutiva con adaptación de la matriz de covarianza" con la matriz restringida a la diagonal:
 * cada peso tiene su propia escala de búsqueda, pero no se aprenden correlaciones entre pesos. Esa restricción es la
 * variante recomendada cuando hay muchas dimensiones (aquí ~140), porque el costo por generación es lineal en la
 * dimensión y aprende la diagonal mucho más rápido que la matriz completa.
 *
 * Una generación: muestrear λ candidatos x = m + σ · D · z (z normal estándar), evaluarlos, ordenar por aptitud, y
 * actualizar con los μ mejores: la media m, el camino de evolución de σ (p_σ) y su paso, y el camino de la covarianza
 * (p_c) y la diagonal D². Aquí se MAXIMIZA la aptitud.
 */
import type { Rng } from '../sim/rng';

export interface SepCmaesOptions {
  dimension: number;
  /** Media inicial (por omisión, ceros). */
  mean?: ArrayLike<number>;
  /** Paso inicial σ. */
  sigma: number;
  /** Tamaño de población λ (por omisión 4 + ⌊3 ln n⌋). */
  lambda?: number;
  rng: Rng;
}

export interface SepCmaes {
  readonly dimension: number;
  readonly lambda: number;
  readonly mean: Float64Array;
  readonly sigma: number;
  readonly generation: number;
  /** Genera los λ candidatos de esta generación. */
  ask(): Float64Array[];
  /** Recibe la aptitud de cada candidato (mismo orden que `ask`) y actualiza la distribución. */
  tell(candidates: readonly Float64Array[], fitness: readonly number[]): void;
}

function gaussian(rng: Rng): number {
  // Box-Muller.
  let u = 0;
  while (u <= Number.EPSILON) u = rng();
  return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * rng());
}

export function createSepCmaes(options: SepCmaesOptions): SepCmaes {
  const n = options.dimension;
  const lambda = options.lambda ?? 4 + Math.floor(3 * Math.log(n));
  const mu = Math.floor(lambda / 2);
  const rawWeights = Array.from({ length: mu }, (_, i) => Math.log(mu + 0.5) - Math.log(i + 1));
  const weightSum = rawWeights.reduce((a, b) => a + b, 0);
  const weights = rawWeights.map((w) => w / weightSum);
  const muEff = 1 / weights.reduce((a, w) => a + w * w, 0);

  // Constantes estándar; la tasa de la covarianza se multiplica por (n + 2) / 3 en la versión separable.
  const cSigma = (muEff + 2) / (n + muEff + 5);
  const dSigma = 1 + 2 * Math.max(0, Math.sqrt((muEff - 1) / (n + 1)) - 1) + cSigma;
  const cc = (4 + muEff / n) / (n + 4 + (2 * muEff) / n);
  const c1 = Math.min(1, ((2 / ((n + 1.3) ** 2 + muEff)) * (n + 2)) / 3);
  const cMu = Math.min(1 - c1, (((2 * (muEff - 2 + 1 / muEff)) / ((n + 2) ** 2 + muEff)) * (n + 2)) / 3);
  const chiN = Math.sqrt(n) * (1 - 1 / (4 * n) + 1 / (21 * n * n));

  const mean = new Float64Array(n);
  if (options.mean) for (let i = 0; i < n; i += 1) mean[i] = options.mean[i];
  const diag = new Float64Array(n).fill(1); // D² (varianzas por coordenada)
  const pSigma = new Float64Array(n);
  const pc = new Float64Array(n);
  let sigma = options.sigma;
  let generation = 0;

  return {
    dimension: n,
    lambda,
    mean,
    get sigma() {
      return sigma;
    },
    get generation() {
      return generation;
    },
    ask() {
      const out: Float64Array[] = [];
      for (let k = 0; k < lambda; k += 1) {
        const z = new Float64Array(n);
        const x = new Float64Array(n);
        for (let i = 0; i < n; i += 1) {
          z[i] = gaussian(options.rng);
          x[i] = mean[i] + sigma * Math.sqrt(diag[i]) * z[i];
        }
        out.push(x);
      }
      return out;
    },
    tell(candidates, fitness) {
      if (candidates.length !== lambda || fitness.length !== lambda) throw new Error('tell: se esperaban λ candidatos');
      const order = fitness.map((f, i) => [f, i] as const).sort((a, b) => b[0] - a[0]).map(([, i]) => i);
      const oldMean = Float64Array.from(mean);
      for (let i = 0; i < n; i += 1) {
        let m = 0;
        for (let j = 0; j < mu; j += 1) m += weights[j] * candidates[order[j]][i];
        mean[i] = m;
      }
      // Paso de la media en coordenadas de z (y_w / D): para la versión diagonal C^{-1/2} es 1/sqrt(D²).
      let normPs = 0;
      for (let i = 0; i < n; i += 1) {
        const yw = (mean[i] - oldMean[i]) / sigma;
        pSigma[i] = (1 - cSigma) * pSigma[i] + Math.sqrt(cSigma * (2 - cSigma) * muEff) * (yw / Math.sqrt(diag[i]));
        normPs += pSigma[i] * pSigma[i];
      }
      normPs = Math.sqrt(normPs);
      const hSigma = normPs / Math.sqrt(1 - (1 - cSigma) ** (2 * (generation + 1))) / chiN < 1.4 + 2 / (n + 1) ? 1 : 0;
      for (let i = 0; i < n; i += 1) {
        const yw = (mean[i] - oldMean[i]) / sigma;
        pc[i] = (1 - cc) * pc[i] + hSigma * Math.sqrt(cc * (2 - cc) * muEff) * yw;
        let rankMu = 0;
        for (let j = 0; j < mu; j += 1) {
          const y = (candidates[order[j]][i] - oldMean[i]) / sigma;
          rankMu += weights[j] * y * y;
        }
        diag[i] =
          (1 - c1 - cMu) * diag[i] + c1 * (pc[i] * pc[i] + (1 - hSigma) * cc * (2 - cc) * diag[i]) + cMu * rankMu;
        diag[i] = Math.max(1e-12, diag[i]);
      }
      sigma *= Math.exp((cSigma / dSigma) * (normPs / chiN - 1));
      generation += 1;
    }
  };
}
