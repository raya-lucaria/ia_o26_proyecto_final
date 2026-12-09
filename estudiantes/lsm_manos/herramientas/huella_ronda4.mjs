// N18 (ronda 5) · Huella de lo que dibuja el avatar (codo, muñeca y los 21 puntos de cada mano, redondeados a 1 µm) en los clips
// sintéticos de las rondas 4 y 5 (tests/web/clips_ronda4.mjs y clips_ronda5.mjs), cada uno con la línea de la página (reposo → glosa
// → reposo) a 60 cuadros/s, y una frase de dos glosas. tests/web/forma_inicial.test.mjs compara la de esta rama, con lo nuevo de la
// ronda 5 apagado, con la guardada de la ronda 4 (tests/web/fixtures/huella_ronda4.json): así «con lo nuevo apagado se dibuja como
// en la ronda 4» se compara con el avatar de la ronda 4 y no consigo mismo.
//
// Uso (desde estudiantes/lsm_manos): node herramientas/huella_ronda4.mjs <carpeta con web/> [salida.json]
// La guardada se hizo con una copia de web/ de 36131f5 (la ronda 4: git show 36131f5:estudiantes/lsm_manos/web/…).
import { createHash } from "node:crypto";
import { writeFileSync } from "node:fs";
import { cargarAvatar, dibujarLinea } from "./avatar_sin_navegador.mjs";
import { CLIPS_HUELLA, datosCon } from "../tests/web/clips_ronda4.mjs";
import { CLIPS_HUELLA_R5 } from "../tests/web/clips_ronda5.mjs";

// Lo nuevo de la ronda 5: con esto en false se dibuja como en la ronda 4 (la forma que se queda como empieza; el volteo por ruido,
// que en la ronda 4 existía apagado).
export const NUEVO_RONDA5 = { mano: ["formaInicial", "orientacionCoherente"], cruces: [] };

/** {nombre: {cuadros, huella}} de lo dibujado por el avatar de `raiz` (con lo nuevo de la ronda 5 apagado, si lo tiene). */
export async function huellaRonda4(raiz) {
  const { M, L, X } = await cargarAvatar(raiz);
  const guardado = { ...L.OPCIONES_MANO, ...X.OPCIONES_CRUCES };
  for (const k of NUEVO_RONDA5.mano) if (k in (L.OPCIONES_MANO ?? {})) L.OPCIONES_MANO[k] = false;
  for (const k of NUEVO_RONDA5.cruces) if (k in (X.OPCIONES_CRUCES ?? {})) X.OPCIONES_CRUCES[k] = false;
  try {
    const clips = { ...CLIPS_HUELLA(), ...CLIPS_HUELLA_R5() };
    const avatar = M.crear(datosCon(clips));
    const glosa = (g) => ({ tipo: "glosa", glosa: g });
    const frases = Object.fromEntries(Object.keys(clips).map((g) => [g, [glosa(g)]]));
    frases.frase = [glosa("INTENTO"), glosa("RACHA")];
    const r = (v) => v.map((x) => Math.round(x * 1e6));
    const salida = {};
    for (const [nombre, tokens] of Object.entries(frases)) {
      avatar.fijarVisible(avatar.reposo.pose);
      const valores = [];
      dibujarLinea(M, avatar.esqueleto, avatar.construirLinea(tokens), ({ brazos }) => {
        valores.push(brazos.map((b) => [r(b.codo), r(b.muneca), b.mano ? b.mano.puntos.map(r) : null]));
      }, { fps: 60 });
      salida[nombre] = { cuadros: valores.length, huella: createHash("sha256").update(JSON.stringify(valores)).digest("hex") };
    }
    return salida;
  } finally {
    for (const k of NUEVO_RONDA5.mano) if (k in (L.OPCIONES_MANO ?? {})) L.OPCIONES_MANO[k] = guardado[k];
    for (const k of NUEVO_RONDA5.cruces) if (k in (X.OPCIONES_CRUCES ?? {})) X.OPCIONES_CRUCES[k] = guardado[k];
  }
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const [raiz = ".", salida] = process.argv.slice(2);
  const h = await huellaRonda4(raiz);
  const texto = JSON.stringify(h, null, 1);
  if (salida) writeFileSync(salida, texto + "\n");
  console.log(texto);
}
