// Candidato experimental B6. No lo importa ninguna página de producción.
// Cinco segundos desde el inicio detectado; no cambia inicio ni cierre por reposo.
import { Segmentador as Base } from "./segmentador.js";
export class Segmentador extends Base {
  constructor(regla = {}) { super({ ...regla, maximoMs: 5000 }); }
}
