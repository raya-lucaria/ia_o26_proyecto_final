// Práctica guiada, sin DOM: elegir una palabra, verla, hacerla y ver qué entendió la red.
//
// Fases: "elegir" → "mirar" (el avatar la muestra) → "cuenta" (3, 2, 1) → "haciendo"
// (se espera una seña completa) → "resultado". Cada intento se califica ANTES de que la
// red aprenda de él; por eso los aciertos que se muestran son una medida honesta de
// cómo reconoce a esta persona (no se evalúa sobre lo que ya aprendió de ese intento).

export const META = 10;

/**
 * Las glosas que se pueden practicar: las que la red reconoce y el avatar sabe mostrar,
 * en el orden del vocabulario (empieza por saludos). Devuelve [{ glosa, tema, significado }].
 */
export function glosasPracticables(glosasModelo, glosasConClip, vocabulario) {
  const reconocidas = new Set(glosasModelo);
  const enVocabulario = Object.keys(vocabulario.glosas);
  const resto = glosasModelo.filter((g) => !vocabulario.glosas[g]);
  return [...enVocabulario, ...resto]
    .filter((g) => reconocidas.has(g) && glosasConClip.has(g))
    .map((glosa) => {
      const info = vocabulario.glosas[glosa];
      return { glosa, tema: info?.tema ?? "otras", significado: info?.sinonimos?.[0] ?? glosa.toLowerCase() };
    });
}

/** opciones: las 3 mejores de la red. puesto = 1, 2, 3 o null si no estaba entre ellas. */
export function evaluarIntento(objetivo, opciones) {
  const i = opciones.findIndex((o) => o.glosa === objetivo);
  return { acierto: i === 0, puesto: i >= 0 ? i + 1 : null };
}

export class SesionDePractica {
  constructor(lista, meta = META) {
    this.lista = lista;
    this.meta = meta;
    this.reiniciar();
  }

  reiniciar() {
    this.fase = "elegir";
    this.objetivo = null;
    this.intentos = []; // [{ glosa, acierto, puesto, opciones, ejemplo }]
  }

  elegir(glosa) {
    if (!this.lista.some((p) => p.glosa === glosa)) throw new Error(`no se puede practicar ${glosa}`);
    this.objetivo = glosa;
    this.fase = "mirar";
  }

  /** La siguiente palabra que todavía no se practica (en orden); si ya todas, la primera. */
  sugerir() {
    const hechas = this.practicadas;
    const siguiente = this.lista.find((p) => !hechas.has(p.glosa) && p.glosa !== this.objetivo) ?? this.lista[0];
    this.elegir(siguiente.glosa);
    return siguiente;
  }

  empezarCuenta() {
    if (this.fase !== "mirar" && this.fase !== "resultado") return false;
    this.fase = "cuenta";
    return true;
  }

  empezarAHacer() {
    if (this.fase === "cuenta") this.fase = "haciendo";
  }

  /** No llegó una seña completa a tiempo: se vuelve a mirar la palabra. */
  sinSena() {
    if (this.fase === "haciendo" || this.fase === "cuenta") this.fase = "mirar";
  }

  /**
   * Un evento del traductor en vivo. Solo cuenta si se está esperando la seña y la red
   * la clasificó (glosa o «no sé»). Devuelve el intento calificado o null.
   */
  recibir(evento) {
    if (this.fase !== "haciendo" || !evento?.opciones) return null;
    const intento = { glosa: this.objetivo, ...evaluarIntento(this.objetivo, evento.opciones), opciones: evento.opciones, ejemplo: null };
    this.intentos.push(intento);
    this.fase = "resultado";
    return intento;
  }

  /** Quita el último intento y lo devuelve (para quitar también su ejemplo de la adaptación). */
  deshacer() {
    const intento = this.intentos.pop() ?? null;
    if (intento) this.fase = "mirar";
    return intento;
  }

  get practicadas() {
    return new Set(this.intentos.map((i) => i.glosa));
  }

  get progreso() {
    return {
      practicadas: this.practicadas.size,
      meta: this.meta,
      intentos: this.intentos.length,
      aciertos: this.intentos.filter((i) => i.acierto).length,
      enTop3: this.intentos.filter((i) => i.puesto !== null).length,
    };
  }
}

const plural = (n, uno, varios) => `${n} ${n === 1 ? uno : varios}`;

/** Frases para la pantalla; `ejemplos` = cuántas señas tuyas usa la adaptación. */
export function textoDeProgreso({ practicadas, meta, intentos, aciertos, enTop3 }, ejemplos) {
  const avance = `${practicadas} de ${meta} palabras practicadas`;
  const red = ejemplos === 0
    ? "la red todavía no ha aprendido de ti"
    : `la red ya se adaptó a ti con ${plural(ejemplos, "seña tuya", "señas tuyas")}`;
  const medida = intentos === 0 ? ""
    : `Acertó a la primera en ${aciertos} de ${plural(intentos, "intento", "intentos")} (y la tenía entre sus 3 opciones en ${enTop3}), calificando cada intento antes de aprender de él.`;
  return { avance: `${avance}; ${red}.`, medida };
}
