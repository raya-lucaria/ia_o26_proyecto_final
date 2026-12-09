import {
  avanzarCreencia,
  casillaMasProbable,
  crearCreenciaInicial,
  descartarCasilla,
  type Creencia,
  type Cuadricula
} from './creencia';

type Objetivo = {
  x: number;
  y: number;
  probabilidad: number;
};

/**
 * Guarda una distribución de probabilidad para cada enemigo.
 *
 * Esta primera versión recibe identificadores de texto para
 * que podamos probarla sin depender todavía del juego.
 */
export class MemoriaEnemigos {
  private creencias = new Map<string, Creencia>();
  private ultimasObservaciones = new Map<string, string>();
  private proximoAvance = new Map<string, number>();

  /**
   * Registra la casilla donde un enemigo observó al jugador.
   * Si ya tenía una creencia, se reemplaza por la observación.
   */
  observar(
    enemigoId: string,
    mapa: Cuadricula,
    x: number,
    y: number
    ): void {
    const casilla = `${x},${y}`;

    // Si el jugador sigue en la misma casilla y la memoria
    // no ha cambiado, no necesitamos crearla de nuevo.
    if (this.ultimasObservaciones.get(enemigoId) === casilla) {
        return;
    }

    const creencia = crearCreenciaInicial(mapa, x, y);

    this.creencias.set(enemigoId, creencia);
    this.ultimasObservaciones.set(enemigoId, casilla);
    this.proximoAvance.delete(enemigoId);
    }

  /**
   * Actualiza la creencia de un enemigo durante un paso.
   * Devuelve false si ese enemigo aún no tiene memoria.
   */
  avanzar(enemigoId: string, mapa: Cuadricula): boolean {
    const actual = this.creencias.get(enemigoId);

    if (!actual) return false;

    this.creencias.set(enemigoId, avanzarCreencia(mapa, actual));
    this.ultimasObservaciones.delete(enemigoId);
    return true;
  }
 /**
     * Avanza como máximo una vez cuando llega el momento indicado.
     * La primera llamada solo prepara el reloj.
     *
     * Devuelve true si avanzó y false si todavía no correspondía
     * o si el enemigo no tiene una creencia.
     */
    avanzarConTiempo(
    enemigoId: string,
    mapa: Cuadricula,
    tiempoMs: number,
    intervaloMs = 1000
    ): boolean {
    if (!this.creencias.has(enemigoId)) return false;

    const proximo = this.proximoAvance.get(enemigoId);

    if (proximo === undefined) {
        this.proximoAvance.set(enemigoId, tiempoMs + intervaloMs);
        return false;
    }

    if (tiempoMs < proximo) return false;

    this.avanzar(enemigoId, mapa);
    this.proximoAvance.set(enemigoId, tiempoMs + intervaloMs);

    return true;
    }

  /**
   * Devuelve la casilla más probable para investigar.
   */
  objetivo(enemigoId: string, mapa: Cuadricula): Objetivo | null {
    const actual = this.creencias.get(enemigoId);

    if (!actual) return null;

    return casillaMasProbable(mapa, actual);
  }

  /**
   * Descarta una casilla después de revisarla sin encontrar
   * al jugador. Si no quedan opciones, borra esa memoria.
   */
  revisar(enemigoId: string, x: number, y: number): boolean {
    const actual = this.creencias.get(enemigoId);

    if (!actual) return false;

    const actualizada = descartarCasilla(actual, x, y);
    this.ultimasObservaciones.delete(enemigoId);

    if (actualizada === null) {
      this.creencias.delete(enemigoId);
      return false;
    }

    this.creencias.set(enemigoId, actualizada);
    return true;
  }

  /**
   * Borra la memoria de un enemigo.
   */
  olvidar(enemigoId: string): void {
  this.creencias.delete(enemigoId);
  this.ultimasObservaciones.delete(enemigoId);
  this.proximoAvance.delete(enemigoId);
    }
    /**
     * Reinicia el reloj de pérdida de detección.
     * La próxima vez que se pierda al jugador,
     * comenzará una nueva espera.
     */
    pausarAvance(enemigoId: string): void {
    this.proximoAvance.delete(enemigoId);
    }
}