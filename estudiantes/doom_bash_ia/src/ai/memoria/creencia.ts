/**
 * Memoria probabilística de la posición del jugador.
 *
 * El mapa se representa con una cuadrícula:
 * 0 = casilla libre
 * 1 = pared
 *
 * En cada paso, el jugador puede quedarse en su casilla
 * o moverse a una casilla libre vecina.
 */

export type Cuadricula = number[][];
export type Creencia = number[][];

/**
 * Crea una distribución donde toda la probabilidad está
 * en la última casilla donde se observó al jugador.
 */
export function crearCreenciaInicial(
  mapa: Cuadricula,
  x: number,
  y: number
): Creencia {
  const altura = mapa.length;
  const anchura = mapa[0]?.length ?? 0;

  const posicionValida =
    Number.isInteger(x) &&
    Number.isInteger(y) &&
    y >= 0 &&
    y < altura &&
    x >= 0 &&
    x < anchura &&
    mapa[y][x] === 0;

  if (!posicionValida) {throw new Error('La posición inicial debe ser una casilla libre del mapa.');}

  const creencia = mapa.map((fila) => fila.map(() => 0));
  creencia[y][x] = 1;

  return creencia;
}

/**
 * Calcula la distribución de probabilidades después de un paso.
 *
 * Para cada casilla con probabilidad, la reparte en partes
 * iguales entre quedarse quieto y moverse a vecinos libres.
 */
export function avanzarCreencia(
  mapa: Cuadricula,
  creencia: Creencia
): Creencia {
  const siguiente = mapa.map((fila) => fila.map(() => 0));

  const movimientos = [
    [0, 0],  // quedarse
    [0, -1], // arriba
    [0, 1],  // abajo
    [-1, 0], // izquierda
    [1, 0]   // derecha
  ];

  for (let y = 0; y < mapa.length; y += 1) {
    for (let x = 0; x < mapa[y].length; x += 1) {
      if (mapa[y][x] !== 0) continue;

      const probabilidad = creencia[y][x];

      const destinos = movimientos
        .map(([dx, dy]) => ({ x: x + dx, y: y + dy }))
        .filter((destino) => mapa[destino.y]?.[destino.x] === 0);

      const parte = probabilidad / destinos.length;

      for (const destino of destinos) {
        siguiente[destino.y][destino.x] += parte;
      }
    }
  }

  // Si el mapa cambió y alguna casilla quedó bloqueada,
  // ajustamos la probabilidad que permanece en casillas libres.
  const total = siguiente.reduce(
    (sumaFilas, fila) =>
      sumaFilas + fila.reduce((suma, valor) => suma + valor, 0),
    0
  );

  // No inventamos una distribución si toda la probabilidad
  // quedó en casillas que ahora están bloqueadas.
  if (total <= 0) return siguiente;

  return siguiente.map((fila) =>
    fila.map((probabilidad) => probabilidad / total)
  );
}

/**
 * Busca la casilla libre con mayor probabilidad.
 *
 * Devuelve null si ninguna casilla libre tiene
 * una probabilidad mayor que cero.
 *
 * En caso de empate, conserva la primera casilla
 * encontrada al recorrer el mapa por filas.
 */
export function casillaMasProbable(
  mapa: Cuadricula,
  creencia: Creencia
): { x: number; y: number; probabilidad: number } | null {
  let mejor: { x: number; y: number; probabilidad: number } | null = null;

  for (let y = 0; y < mapa.length; y += 1) {
    for (let x = 0; x < mapa[y].length; x += 1) {
      if (mapa[y][x] !== 0) continue;

      const probabilidad = creencia[y][x];

      if (probabilidad > 0 && (mejor === null || probabilidad > mejor.probabilidad)) {
        mejor = { x, y, probabilidad };
      }
    }
  }

  return mejor;
}

/**
 * Actualiza la creencia cuando se revisa una casilla
 * y se confirma que el jugador no está allí.
 *
 * Devuelve null si no queda probabilidad en otras casillas:
 * en ese caso, la observación contradice la creencia actual.
 */
export function descartarCasilla(
  creencia: Creencia,
  x: number,
  y: number
): Creencia | null {
  const existeCasilla =
    Number.isInteger(x) &&
    Number.isInteger(y) &&
    y >= 0 &&
    y < creencia.length &&
    x >= 0 &&
    x < creencia[y].length;

  if (!existeCasilla) {
    throw new Error('La casilla está fuera de la creencia.');
  }

  const actualizada = creencia.map((fila) => [...fila]);
  actualizada[y][x] = 0;

  const total = actualizada.reduce(
    (sumaFilas, fila) =>
      sumaFilas + fila.reduce((suma, valor) => suma + valor, 0),
    0
  );

  if (total <= 0) return null;

  return actualizada.map((fila) =>
    fila.map((probabilidad) => probabilidad / total)
  );
}