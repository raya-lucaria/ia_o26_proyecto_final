/**
 * Perceptrón de una capa oculta, sin librerías: la "red neuronal pequeña" de los enemigos.
 *
 *   h = tanh(W1 · x + b1)        (x: NN_INPUTS entradas, h: NN_HIDDEN neuronas)
 *   y = W2 · h + b2              (y: un puntaje por maniobra; se elige la de mayor puntaje)
 *
 * Los pesos viven en un solo vector plano (el que optimiza CMA-ES): primero W1 por renglones con su sesgo al final
 * de cada renglón, luego W2 igual.
 */
export const NN_INPUTS = 12;
export const NN_HIDDEN = 8;
export const NN_OUTPUTS = 4;
export const NN_PARAMS = NN_HIDDEN * (NN_INPUTS + 1) + NN_OUTPUTS * (NN_HIDDEN + 1);

/** Maniobras que puede elegir la red, en el orden de sus salidas. */
export const NN_MANEUVERS = ['acercarse', 'rodear_izq', 'rodear_der', 'retroceder'] as const;
export type NnManeuver = (typeof NN_MANEUVERS)[number];

/** Puntajes de las cuatro maniobras. `hidden` es un búfer opcional para no reservar memoria en cada llamada. */
export function forward(
  weights: ArrayLike<number>,
  input: ArrayLike<number>,
  out: Float64Array = new Float64Array(NN_OUTPUTS),
  hidden: Float64Array = new Float64Array(NN_HIDDEN)
): Float64Array {
  if (weights.length !== NN_PARAMS) throw new Error(`La red espera ${NN_PARAMS} pesos y recibió ${weights.length}`);
  let k = 0;
  for (let h = 0; h < NN_HIDDEN; h += 1) {
    let sum = 0;
    for (let i = 0; i < NN_INPUTS; i += 1) sum += weights[k++] * input[i];
    sum += weights[k++];
    hidden[h] = Math.tanh(sum);
  }
  for (let o = 0; o < NN_OUTPUTS; o += 1) {
    let sum = 0;
    for (let h = 0; h < NN_HIDDEN; h += 1) sum += weights[k++] * hidden[h];
    sum += weights[k++];
    out[o] = sum;
  }
  return out;
}

export function argmax(values: ArrayLike<number>): number {
  let best = 0;
  for (let i = 1; i < values.length; i += 1) if (values[i] > values[best]) best = i;
  return best;
}
