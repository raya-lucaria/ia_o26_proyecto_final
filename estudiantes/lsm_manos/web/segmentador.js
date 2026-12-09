// Corta el video en vivo en señas: de «manos abajo» a «manos abajo».
//
// En UAEMex cada seña empieza y termina con las manos en reposo. En el marco de
// los hombros (y hacia abajo, en anchos de hombro), la muñeca dominante en reposo
// está en y ≈ 1.5 (mediana del primer y último cuadro), y durante la seña sube
// hasta y ≈ 0 (mediana del punto más alto). Por eso:
// - empieza una seña cuando alguna muñeca sube de SUBIR durante 2 cuadros;
// - termina cuando las dos están abajo (o fuera de cuadro) durante 5 cuadros.
// Los umbrales distintos (histéresis) evitan cortes por temblor cerca de la línea.
// Se guardan unos cuadros de reposo antes y después, como en los datos.

export const SUBIR = 1.1;
export const BAJAR = 1.15;
const CUADROS_PARA_EMPEZAR = 2;
const CUADROS_PARA_TERMINAR = 5;
const MARGEN = 3; // cuadros de reposo que se guardan alrededor de la seña
const MAXIMO = 150; // una seña de más de ~5 s a 30 fps se corta

/** Altura de cada muñeca en el marco de los hombros; Infinity si no se ve. */
export function alturas(cuadro, marco) {
  return cuadro.manos.map((m) => (m ? (m[0][1] - marco.centro[1]) / marco.escala : Infinity));
}

export class Segmentador {
  /** Punto de extensión para ensayos de reposo; producción usa solo las manos. */
  enReposo(cuadro, marco, ys) {
    return ys.every((y) => y > this.regla.bajar);
  }

  constructor({ subir = SUBIR, subirEnUnCuadro = 0.6, cuadrosFuertes = 1, bajar = BAJAR, cuadrosParaEmpezar = CUADROS_PARA_EMPEZAR,
    cuadrosParaTerminar = CUADROS_PARA_TERMINAR, margen = MARGEN, maximoMs = null } = {}) {
    if (maximoMs !== null && (!Number.isFinite(maximoMs) || maximoMs <= 0)) throw new Error("maximoMs debe ser positivo");
    this.regla = { subir, subirEnUnCuadro, cuadrosFuertes, bajar, cuadrosParaEmpezar, cuadrosParaTerminar, margen };
    this.maximoMs = maximoMs; // null conserva la regla de producción de 150 cuadros
    this.ultimoTiempo = null;
    this.inicioTiempo = null;
    this.previos = [];
    this.actual = null;
    this.arriba = 0;
    this.fuertes = [];
    this.abajo = 0;
    this.cortadaPorTiempo = false; // ¿la última seña se cortó por MAXIMO y no por reposo?
    this.esperarReposo = false; // tras MAXIMO, la cola no puede empezar otra seña
  }

  /**
   * Agrega un cuadro. Devuelve los cuadros de una seña completa cuando termina,
   * o null. `marco` es { centro, escala } del cuerpo (en coordenadas de imagen
   * ya corregidas por la proporción, igual que las manos del cuadro).
   */
  agregar(cuadro, marco) {
    if (this.maximoMs !== null) {
      if (!Number.isFinite(cuadro.t) || (this.ultimoTiempo !== null && cuadro.t <= this.ultimoTiempo)) {
        throw new Error("El modo temporal requiere tiempos finitos y estrictamente crecientes");
      }
      this.ultimoTiempo = cuadro.t;
    }
    const ys = alturas(cuadro, marco);
    const { subir, subirEnUnCuadro, cuadrosFuertes, bajar, cuadrosParaEmpezar, cuadrosParaTerminar, margen } = this.regla;
    const algunaArriba = ys.some((y) => y < subir);
    const todasAbajo = this.enReposo(cuadro, marco, ys);

    if (this.esperarReposo) {
      this.abajo = todasAbajo ? this.abajo + 1 : 0;
      this.previos = todasAbajo ? [...this.previos, cuadro].slice(-margen - cuadrosParaEmpezar) : [];
      if (this.abajo >= cuadrosParaTerminar) {
        this.esperarReposo = false;
        this.abajo = 0;
      }
      return null;
    }

    if (!this.actual) {
      this.previos = [...this.previos, cuadro].slice(-margen - cuadrosParaEmpezar);
      this.arriba = algunaArriba ? this.arriba + 1 : 0;
      this.fuertes.push(ys.some((y) => y < subirEnUnCuadro));
      this.fuertes = this.fuertes.slice(-cuadrosFuertes);
      const ascensoFuerte = this.fuertes.filter(Boolean).length >= cuadrosFuertes;
      if (this.arriba >= cuadrosParaEmpezar || ascensoFuerte) {
        this.actual = this.previos;
        this.inicioTiempo = cuadro.t;
        this.abajo = 0;
        this.fuertes = [];
      }
      return null;
    }
    this.actual.push(cuadro);
    this.abajo = todasAbajo ? this.abajo + 1 : 0;
    const excedeMaximo = this.maximoMs === null ? this.actual.length >= MAXIMO
      : cuadro.t - this.inicioTiempo >= this.maximoMs;
    if (this.abajo >= cuadrosParaTerminar || excedeMaximo) {
      this.cortadaPorTiempo = this.abajo < cuadrosParaTerminar;
      this.esperarReposo = this.cortadaPorTiempo;
      const sena = this.actual.slice(0, this.actual.length - Math.max(0, this.abajo - margen));
      this.actual = null;
      this.previos = [];
      this.arriba = 0;
      this.fuertes = [];
      this.abajo = 0;
      return sena;
    }
    return null;
  }

  get enSena() {
    return this.actual !== null;
  }
}
