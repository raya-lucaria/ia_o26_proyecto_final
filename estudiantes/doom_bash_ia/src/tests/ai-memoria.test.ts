import { describe, expect, it } from 'vitest';
import {
  avanzarCreencia,
  casillaMasProbable,
  crearCreenciaInicial,
  descartarCasilla
} from '../ai/memoria/creencia';

describe('memoria probabilística del jugador', () => {
  // 0 = casilla libre; 1 = pared.
  //
  // Hay tres casillas libres en una fila:
  //     x=1  x=2  x=3
  //       .    .    .
  const mapa = [
    [1, 1, 1, 1, 1],
    [1, 0, 0, 0, 1],
    [1, 1, 1, 1, 1]
  ];

  it('coloca toda la probabilidad en la última posición observada', () => {
    const creencia = crearCreenciaInicial(mapa, 2, 1);

    expect(creencia[1][2]).toBe(1);
    expect(creencia[1][1]).toBe(0);
    expect(creencia[1][3]).toBe(0);
  });

  it('reparte la probabilidad entre quedarse, ir a izquierda o derecha', () => {
    const inicial = crearCreenciaInicial(mapa, 2, 1);
    const siguiente = avanzarCreencia(mapa, inicial);

    expect(siguiente[1][1]).toBeCloseTo(1 / 3);
    expect(siguiente[1][2]).toBeCloseTo(1 / 3);
    expect(siguiente[1][3]).toBeCloseTo(1 / 3);
  });

  it('no asigna probabilidad a las paredes', () => {
    const inicial = crearCreenciaInicial(mapa, 2, 1);
    const siguiente = avanzarCreencia(mapa, inicial);

    expect(siguiente[0][2]).toBe(0);
    expect(siguiente[2][2]).toBe(0);
  });

  it('conserva probabilidad total 1 durante varios pasos', () => {
    let creencia = crearCreenciaInicial(mapa, 2, 1);

    for (let paso = 0; paso < 5; paso += 1) {
      creencia = avanzarCreencia(mapa, creencia);
    }

    const total = creencia.reduce(
      (sumaFilas, fila) =>
        sumaFilas + fila.reduce((suma, valor) => suma + valor, 0),
      0
    );

    expect(total).toBeCloseTo(1);
  });

  it('rechaza una posición inicial sobre una pared', () => {
    expect(() => crearCreenciaInicial(mapa, 0, 0)).toThrow();
  });
    it('encuentra la casilla libre con mayor probabilidad', () => {
    const creencia = [
      [0, 0, 0, 0, 0],
      [0, 0.2, 0.5, 0.3, 0],
      [0, 0, 0, 0, 0]
    ];

    expect(casillaMasProbable(mapa, creencia)).toEqual({
      x: 2,
      y: 1,
      probabilidad: 0.5
    });
  });

  it('devuelve null si no hay probabilidad en casillas libres', () => {
    const creencia = mapa.map((fila) => fila.map(() => 0));

    expect(casillaMasProbable(mapa, creencia)).toBeNull();
  });

  it('calcula la creencia después de dos pasos desde el centro', () => {
  const inicial = crearCreenciaInicial(mapa, 2, 1);

  const paso1 = avanzarCreencia(mapa, inicial);
  const paso2 = avanzarCreencia(mapa, paso1);

  expect(paso2[1][1]).toBeCloseTo(5 / 18);
  expect(paso2[1][2]).toBeCloseTo(4 / 9);
  expect(paso2[1][3]).toBeCloseTo(5 / 18);

  expect(casillaMasProbable(mapa, paso2)).toEqual({
    x: 2,
    y: 1,
    probabilidad: expect.closeTo(4 / 9)
  });
  });

  it('descarta una casilla revisada y normaliza las demás', () => {
  const inicial = crearCreenciaInicial(mapa, 2, 1);
  const paso1 = avanzarCreencia(mapa, inicial);
  const paso2 = avanzarCreencia(mapa, paso1);

  const actualizada = descartarCasilla(paso2, 2, 1);

  expect(actualizada).not.toBeNull();

  if (actualizada === null) {
    throw new Error('Se esperaba una creencia válida.');
  }

  expect(actualizada[1][1]).toBeCloseTo(0.5);
  expect(actualizada[1][2]).toBe(0);
  expect(actualizada[1][3]).toBeCloseTo(0.5);

  // La función no debe modificar la creencia original.
  expect(paso2[1][2]).toBeCloseTo(4 / 9);
    });

it('devuelve null si se descarta la única casilla posible', () => {
  const inicial = crearCreenciaInicial(mapa, 2, 1);

  expect(descartarCasilla(inicial, 2, 1)).toBeNull();
});

it('no deja pasar probabilidad a paredes ni puertas cerradas', () => {
  // 0 = libre; 1, 2 y 3 = paredes; 4 = puerta cerrada.
  const mapaConObstaculos = [
    [1, 2, 3],
    [4, 0, 0],
    [1, 1, 1]
  ];

  const inicial = crearCreenciaInicial(mapaConObstaculos, 1, 1);
  const siguiente = avanzarCreencia(mapaConObstaculos, inicial);

  // Solo puede quedarse o moverse a la derecha.
  expect(siguiente[1][1]).toBeCloseTo(0.5);
  expect(siguiente[1][2]).toBeCloseTo(0.5);

  // No debe pasar probabilidad a la puerta ni a la pared.
  expect(siguiente[1][0]).toBe(0);
  expect(siguiente[0][1]).toBe(0);
});

it('conserva la probabilidad si una casilla se bloquea', () => {
  const mapaAbierto = [
    [1, 1, 1, 1, 1],
    [1, 0, 0, 0, 1],
    [1, 1, 1, 1, 1]
  ];

  // La casilla central se bloquea después de crear la creencia.
  const mapaBloqueado = [
    [1, 1, 1, 1, 1],
    [1, 0, 4, 0, 1],
    [1, 1, 1, 1, 1]
  ];

  const inicial = crearCreenciaInicial(mapaAbierto, 2, 1);
  const antesDelCambio = avanzarCreencia(mapaAbierto, inicial);

  const despuesDelCambio = avanzarCreencia(mapaBloqueado, antesDelCambio);

  const total = despuesDelCambio.reduce(
    (sumaFilas, fila) =>
      sumaFilas + fila.reduce((suma, valor) => suma + valor, 0),
    0
  );

  expect(despuesDelCambio[1][2]).toBe(0);
  expect(total).toBeCloseTo(1);
});

it('no inventa una ubicación si toda la probabilidad queda bloqueada', () => {
  const mapaAbierto = [
    [1, 1, 1, 1, 1],
    [1, 0, 0, 0, 1],
    [1, 1, 1, 1, 1]
  ];

  const mapaBloqueado = [
    [1, 1, 1, 1, 1],
    [1, 0, 4, 0, 1],
    [1, 1, 1, 1, 1]
  ];

  // Toda la probabilidad está en el centro.
  const inicial = crearCreenciaInicial(mapaAbierto, 2, 1);

  // La casilla central se bloquea antes del siguiente paso.
  const siguiente = avanzarCreencia(mapaBloqueado, inicial);

  const total = siguiente.reduce(
    (sumaFilas, fila) =>
      sumaFilas + fila.reduce((suma, valor) => suma + valor, 0),
    0
  );

  expect(total).toBe(0);
  expect(casillaMasProbable(mapaBloqueado, siguiente)).toBeNull();
});

});