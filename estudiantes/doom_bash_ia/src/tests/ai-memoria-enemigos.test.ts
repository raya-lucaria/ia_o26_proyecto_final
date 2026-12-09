import { describe, expect, it, vi } from 'vitest';
import { MemoriaEnemigos } from '../ai/memoria/memoriaEnemigos';
import { createRaycastEnemy } from '../game/raycast/RaycastEnemy';
import { updateRaycastEnemies } from '../game/raycast/RaycastEnemySystem';
import type { RaycastEnemyNavigator } from '../game/raycast/RaycastEnemyNavigator';
import type { RaycastMap } from '../game/raycast/RaycastMap';

describe('memoria independiente de los enemigos', () => {
  // Tres casillas libres en una fila.
  const mapa = [
    [1, 1, 1, 1, 1],
    [1, 0, 0, 0, 1],
    [1, 1, 1, 1, 1]
  ];

  it('devuelve null si el enemigo todavía no observó al jugador', () => {
    const memoria = new MemoriaEnemigos();

    expect(memoria.objetivo('enemigo-1', mapa)).toBeNull();
    expect(memoria.avanzar('enemigo-1', mapa)).toBe(false);
  });

  it('guarda una posición distinta para cada enemigo', () => {
    const memoria = new MemoriaEnemigos();

    memoria.observar('enemigo-1', mapa, 1, 1);
    memoria.observar('enemigo-2', mapa, 3, 1);

    expect(memoria.objetivo('enemigo-1', mapa)).toEqual({
      x: 1,
      y: 1,
      probabilidad: 1
    });

    expect(memoria.objetivo('enemigo-2', mapa)).toEqual({
      x: 3,
      y: 1,
      probabilidad: 1
    });
  });

  it('actualiza solo la memoria del enemigo indicado', () => {
    const memoria = new MemoriaEnemigos();

    memoria.observar('enemigo-1', mapa, 1, 1);
    memoria.observar('enemigo-2', mapa, 3, 1);

    memoria.observar('enemigo-1', mapa, 2, 1);

    expect(memoria.objetivo('enemigo-1', mapa)).toEqual({
      x: 2,
      y: 1,
      probabilidad: 1
    });

    expect(memoria.objetivo('enemigo-2', mapa)).toEqual({
      x: 3,
      y: 1,
      probabilidad: 1
    });
  });

  it('permite revisar una casilla y buscar otra', () => {
    const memoria = new MemoriaEnemigos();

    memoria.observar('enemigo-1', mapa, 2, 1);
    memoria.avanzar('enemigo-1', mapa);
    memoria.avanzar('enemigo-1', mapa);

    // El enemigo revisó el centro y no encontró al jugador.
    expect(memoria.revisar('enemigo-1', 2, 1)).toBe(true);

    // Las dos casillas restantes empatan; se elige la primera.
    expect(memoria.objetivo('enemigo-1', mapa)).toEqual({
      x: 1,
      y: 1,
      probabilidad: 0.5
    });
  });

  it('puede olvidar la memoria de un enemigo', () => {
    const memoria = new MemoriaEnemigos();

    memoria.observar('enemigo-1', mapa, 2, 1);
    memoria.olvidar('enemigo-1');

    expect(memoria.objetivo('enemigo-1', mapa)).toBeNull();
  });

  it('restablece la certeza al volver a observar la misma casilla', () => {
  const memoria = new MemoriaEnemigos();

  // El enemigo ve al jugador en el centro.
  memoria.observar('enemigo-1', mapa, 2, 1);

  // Pierde la visión y la probabilidad se distribuye.
  memoria.avanzar('enemigo-1', mapa);

  const antes = memoria.objetivo('enemigo-1', mapa);

  // Después de avanzar, ninguna de las tres casillas tiene
  // probabilidad 1.
  expect(antes?.probabilidad).toBeLessThan(1);

  // Lo vuelve a observar en la misma casilla.
  memoria.observar('enemigo-1', mapa, 2, 1);

  expect(memoria.objetivo('enemigo-1', mapa)).toEqual({
    x: 2,
    y: 1,
    probabilidad: 1
  });
});

it('avanza la creencia solo cuando pasa el intervalo', () => {
  const memoria = new MemoriaEnemigos();

  memoria.observar('enemigo-1', mapa, 2, 1);

  // La primera llamada inicia el reloj, pero no avanza.
  expect(memoria.avanzarConTiempo('enemigo-1', mapa, 0)).toBe(false);

  // Todavía no ha pasado un segundo.
  expect(memoria.avanzarConTiempo('enemigo-1', mapa, 999)).toBe(false);

  expect(memoria.objetivo('enemigo-1', mapa)).toEqual({
    x: 2,
    y: 1,
    probabilidad: 1
  });

  // Al llegar a un segundo, la creencia sí avanza.
  expect(memoria.avanzarConTiempo('enemigo-1', mapa, 1000)).toBe(true);

  expect(
    memoria.objetivo('enemigo-1', mapa)?.probabilidad
  ).toBeCloseTo(1 / 3);

  // Una llamada inmediatamente después no vuelve a avanzar.
  expect(memoria.avanzarConTiempo('enemigo-1', mapa, 1001)).toBe(false);
});

it('registra la casilla cuando un enemigo real ve al jugador', () => {
  const memoria = new MemoriaEnemigos();

  const mapaJuego: RaycastMap = {
    tileSize: 1,
    grid: [
      [1, 1, 1, 1, 1],
      [1, 0, 0, 0, 1],
      [1, 1, 1, 1, 1]
    ]
  };

  const enemigo = createRaycastEnemy({
    id: 'enemigo-prueba',
    kind: 'GRUNT',
    x: 1.5,
    y: 1.5
  });

  const jugador = {
    x: 2.5,
    y: 1.5,
    alive: true
  };

  updateRaycastEnemies(
    mapaJuego,
    [enemigo],
    jugador,
    1000, // tiempo de juego en milisegundos
    16,   // duración de esta actualización
    { memoria }
  );

  expect(memoria.objetivo(enemigo.id, mapaJuego.grid)).toEqual({
    x: 2,
    y: 1,
    probabilidad: 1
  });
});

it('conserva la última observación cuando el jugador se oculta', () => {
  const memoria = new MemoriaEnemigos();

  // El muro divide el mapa; hay una abertura por abajo.
  const mapaJuego: RaycastMap = {
    tileSize: 1,
    grid: [
      [1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1],
      [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1],
      [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1],
      [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1],
      [1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1],
      [1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1]
    ]
  };

  const enemigo = createRaycastEnemy({
    id: 'enemigo-prueba',
    kind: 'GRUNT',
    x: 1.5,
    y: 1.5
  });

  // Primero el enemigo ve al jugador.
  const jugadorVisible = { x: 2.5, y: 1.5, alive: true };

  updateRaycastEnemies(
    mapaJuego,
    [enemigo],
    jugadorVisible,
    1000,
    0,
    { memoria }
  );

  expect(memoria.objetivo(enemigo.id, mapaJuego.grid)).toEqual({
    x: 2,
    y: 1,
    probabilidad: 1
  });

  // Después el jugador está al otro lado del muro.
  const jugadorOculto = { x: 8.5, y: 1.5, alive: true };
  const navegadorPrueba = {
    steer: vi.fn<RaycastEnemyNavigator['steer']>(() => null)
  };

  updateRaycastEnemies(
    mapaJuego,
    [enemigo],
    jugadorOculto,
    2000,
    0,
    { memoria, navigator: navegadorPrueba }
  );
  // El navegador debe recibir la última casilla observada,
  // no la posición real del jugador que está detrás del muro.
  expect(navegadorPrueba.steer).toHaveBeenCalled();

  const llamada = navegadorPrueba.steer.mock.calls[0];

  expect(llamada[3]).toBe(2.5);
  expect(llamada[4]).toBe(1.5);



  // El destino guardado no debe copiar la posición oculta.
  expect(enemigo.lastKnownPlayerX).not.toBe(jugadorOculto.x);

  // Pasa un segundo adicional sin detectarlo.
  updateRaycastEnemies(
    mapaJuego,
    [enemigo],
    jugadorOculto,
    3000,
    0,
    { memoria }
  );

  // La creencia ya no debe estar concentrada por completo.
  const objetivo = memoria.objetivo(enemigo.id, mapaJuego.grid);

  expect(objetivo).not.toBeNull();
  expect(objetivo!.probabilidad).toBeLessThan(1);

  // El enemigo todavía no debe conocer la posición oculta.
  expect(enemigo.lastKnownPlayerX).not.toBe(jugadorOculto.x);
});

it('descarta la casilla investigada y elige otra cuando no encuentra al jugador', () => {
  const memoria = new MemoriaEnemigos();

  // El enemigo y las primeras tres casillas están a la izquierda.
  // El jugador oculto está detrás de una pared.
  const mapaJuego: RaycastMap = {
  tileSize: 1,
  grid: [
    [1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1],
    [1, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 1],
    [1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1]
  ]
};
  const enemigo = createRaycastEnemy({
    id: 'enemigo-busqueda',
    kind: 'GRUNT',
    x: 2.5,
    y: 1.5
  });

  // Simulamos que antes vio al jugador en la casilla central.
  memoria.observar(enemigo.id, mapaJuego.grid, 2, 1);

  // Dejamos que la creencia se disperse.
  memoria.avanzar(enemigo.id, mapaJuego.grid);
  memoria.avanzar(enemigo.id, mapaJuego.grid);

  // Mantenemos activa la búsqueda del enemigo.
  enemigo.lastKnownPlayerX = 2.5;
  enemigo.lastKnownPlayerY = 1.5;
  enemigo.lastSeenPlayerAt = 1000;
  enemigo.alertUntilTime = 10000;

  const jugadorOculto = {
    x: 10.5,
    y: 1.5,
    alive: true
  };

  updateRaycastEnemies(
    mapaJuego,
    [enemigo],
    jugadorOculto,
    2000,
    0,
    { memoria }
  );

  // La casilla central ya se revisó; la siguiente debe ser
  // una de las otras dos casillas libres.
  const siguiente = memoria.objetivo(enemigo.id, mapaJuego.grid);

  expect(siguiente).not.toBeNull();
  expect(siguiente!.x).not.toBe(2);
  expect(siguiente!.y).toBe(1);

  // El destino guardado debe corresponder al centro
  // de la casilla elegida.
  expect(enemigo.lastKnownPlayerX).toBe(siguiente!.x + 0.5);
  expect(enemigo.lastKnownPlayerY).toBe(siguiente!.y + 0.5);
  // En la siguiente actualización debe pedir una ruta
// hacia la nueva casilla seleccionada.
const navegadorPrueba = {
  steer: vi.fn<RaycastEnemyNavigator['steer']>(() => null)
};

updateRaycastEnemies(
  mapaJuego,
  [enemigo],
  jugadorOculto,
  2016,
  0,
  { memoria, navigator: navegadorPrueba }
);

expect(navegadorPrueba.steer).toHaveBeenCalled();

const llamada = navegadorPrueba.steer.mock.calls[0];

expect(llamada[3]).toBe(siguiente!.x + 0.5);
expect(llamada[4]).toBe(siguiente!.y + 0.5);
});
it('termina la búsqueda si ya no queda una casilla probable', () => {
  const memoria = new MemoriaEnemigos();

  const mapaJuego: RaycastMap = {
    tileSize: 1,
    grid: [
      [1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1],
      [1, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 1],
      [1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1]
    ]
  };

  const enemigo = createRaycastEnemy({
    id: 'enemigo-sin-objetivo',
    kind: 'GRUNT',
    x: 1.5,
    y: 1.5
  });

  memoria.observar(enemigo.id, mapaJuego.grid, 3, 1);

  enemigo.lastKnownPlayerX = 3.5;
  enemigo.lastKnownPlayerY = 1.5;
  enemigo.lastSeenPlayerAt = 1000;
  enemigo.alertUntilTime = 10000;

  // Se bloquea la única casilla que tenía probabilidad.
  mapaJuego.grid[1][3] = 4;
  memoria.avanzar(enemigo.id, mapaJuego.grid);

  expect(memoria.objetivo(enemigo.id, mapaJuego.grid)).toBeNull();

  const jugadorOculto = {
    x: 10.5,
    y: 1.5,
    alive: true
  };

  updateRaycastEnemies(
    mapaJuego,
    [enemigo],
    jugadorOculto,
    2000,
    0,
    { memoria }
  );

  expect(enemigo.alertUntilTime).toBe(0);
  expect(enemigo.lastSeenPlayerAt).toBe(0);
});
});