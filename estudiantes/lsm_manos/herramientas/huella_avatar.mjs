// Huella del avatar SIN la tabla para señalar: lo que dibuja avatar.js (codo, muñeca y mano de los dos
// brazos, redondeados a 1 µm) en los clips sintéticos de tests/web/sinteticos.mjs, cada glosa con la
// línea de tiempo de la página (reposo → glosa → reposo) y una frase con deletreo, a 60 cuadros/s.
// tests/web/senalar.test.mjs compara la de esta rama, con la tabla apagada y el elipsoide único de la
// cara, con la guardada de main (tests/web/fixtures/huella_avatar_sin_tabla.json): así «con peso 0
// queda igual que antes» se compara con el avatar de antes y no consigo mismo (revisión de N17).
//
// Uso (desde estudiantes/lsm_manos): node herramientas/huella_avatar.mjs <carpeta con web/> [salida.json]
// Para regenerar la guardada, se corre con una copia de web/ de main (git show main:…/web/avatar.js).
import { createHash } from "node:crypto";
import { writeFileSync } from "node:fs";
import { cargarAvatar, dibujarLinea } from "./avatar_sin_navegador.mjs";
import { datosSinteticos } from "../tests/web/sinteticos.mjs";

/** {nombre: huella} de lo dibujado por el avatar de `raiz` con la tabla apagada y piezas = false. */
export async function huellaSinTabla(raiz) {
  const { M, S, L, X } = await cargarAvatar(raiz);
  const [activas, opciones] = [new Set(S.ACTIVAS), { ...S.OPCIONES_SENALAR }];
  const mano = L.OPCIONES_MANO ? { ...L.OPCIONES_MANO } : null;
  const cruces = X.OPCIONES_CRUCES ? { ...X.OPCIONES_CRUCES } : null;
  S.ACTIVAS.clear();
  S.OPCIONES_SENALAR.piezas = false;
  if (L.OPCIONES_MANO) L.OPCIONES_MANO.activo = false; // N18 apagado: los límites de la mano cambian lo dibujado a propósito
  if (X.OPCIONES_CRUCES) X.OPCIONES_CRUCES.activo = false; // N18 (cruces y largos fijos) apagado, por lo mismo
  try {
    const datos = datosSinteticos();
    const avatar = M.crear(datos);
    const glosa = (g) => ({ tipo: "glosa", glosa: g });
    const frases = Object.fromEntries(Object.keys(datos.glosas).map((g) => [g, [glosa(g)]]));
    frases.frase = [{ tipo: "deletreo", letras: ["D", "A"] }, glosa("HACER"), glosa("OREJAS"), { tipo: "deletreo", letras: ["B"] }, glosa("TU")];
    const huellas = {};
    for (const [nombre, tokens] of Object.entries(frases)) {
      avatar.fijarVisible(avatar.reposo.pose);
      const hash = createHash("sha1");
      let cuadros = 0;
      dibujarLinea(M, avatar.esqueleto, avatar.construirLinea(tokens), (c) => {
        cuadros++;
        hash.update(JSON.stringify(c.brazos.map((b) => [b.codo, b.muneca, b.mano?.puntos ?? null]), (k, v) => (typeof v === "number" ? Math.round(v * 1e6) : v)));
      });
      huellas[nombre] = `${cuadros}:${hash.digest("hex").slice(0, 16)}`;
    }
    return huellas;
  } finally {
    for (const g of activas) S.ACTIVAS.add(g);
    Object.assign(S.OPCIONES_SENALAR, opciones);
    if (mano) Object.assign(L.OPCIONES_MANO, mano);
    if (cruces) Object.assign(X.OPCIONES_CRUCES, cruces);
  }
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const [raiz, salida] = process.argv.slice(2);
  const huellas = await huellaSinTabla(raiz);
  if (salida) writeFileSync(salida, `${JSON.stringify(huellas, null, 1)}\n`);
  console.log(huellas);
}
