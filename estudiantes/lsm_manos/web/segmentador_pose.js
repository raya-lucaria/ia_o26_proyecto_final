// Experimento B6: una muñeca del cuerpo visible arriba veta el reposo cuando
// falta su mano. No inicia señas ni rellena los puntos de entrada de la red.
import { Segmentador as Base } from "./segmentador.js";

export class Segmentador extends Base {
  enReposo(cuadro, marco, ys) {
    return ys.every((y, brazo) => {
      if (cuadro.manos[brazo]) return y > this.regla.bajar;
      const p = cuadro.cuerpo?.[15 + brazo];
      const visible = p && p.every(Number.isFinite) && p[3] >= 0.5
        && p[0] >= 0 && p[0] <= 1 && p[1] >= 0 && p[1] <= 1;
      return !visible || (p[1] - marco.centro[1]) / marco.escala > this.regla.bajar;
    });
  }
}
