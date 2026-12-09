// Experimento B6: una desaparición de ambas manos necesita 200 ms antes de
// contar como reposo; las manos vistas abajo conservan la regla de producción.
import { Segmentador as Base } from "./segmentador.js";
export class Segmentador extends Base {
  constructor(regla = {}) {
    super(regla);
    this.sinManosDesde = null;
    this.reloj = null;
  }
  agregar(cuadro, marco) {
    if (!Number.isFinite(cuadro.t) || (this.reloj !== null && cuadro.t <= this.reloj)) {
      throw Error("El ensayo de ausencia requiere tiempos finitos y crecientes");
    }
    this.reloj = cuadro.t;
    this.sinManosDesde = cuadro.manos.every((m) => !m) ? this.sinManosDesde ?? cuadro.t : null;
    return super.agregar(cuadro, marco);
  }
  enReposo(cuadro, marco, ys) {
    if (this.sinManosDesde !== null && cuadro.t - this.sinManosDesde < 200) return false;
    return super.enReposo(cuadro, marco, ys);
  }
}
