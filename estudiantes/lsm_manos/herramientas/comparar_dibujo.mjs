// N18 (ronda 4) · ¿Cambia el dibujo? Dibuja la línea de la página (reposo → glosa → reposo, a 60 cuadros por segundo) de dos
// versiones del avatar (avatar_sin_navegador.mjs) y da, por glosa, lo más que se apartan la muñeca, el codo y los 21 puntos de
// cada mano (mm) de una a otra, y en qué fase (0 transición, 1 clip, 2 regreso). Para revisar que lo aprobado no cambie.
//
// Uso (desde estudiantes/lsm_manos):
//   node herramientas/comparar_dibujo.mjs <carpeta antes> <carpeta ahora> <animaciones.json> <salida.json> [GLOSA ...]
//   (las letras: la glosa «deletreo:HOLA» dibuja H O L A)
import { readFileSync, writeFileSync } from "node:fs";
import { cargarAvatar, dibujarLinea } from "./avatar_sin_navegador.mjs";
import { norma, restar } from "../web/cinematica.js";

const [antes, ahora, rutaDatos, rutaSalida, ...solo] = process.argv.slice(2);
const datos = JSON.parse(readFileSync(rutaDatos, "utf8"));
const glosas = solo.length ? solo : Object.keys(datos.glosas);
const tokens = (g) => (g.startsWith("deletreo:") ? [{ tipo: "deletreo", letras: [...g.slice(9)] }] : [{ tipo: "glosa", glosa: g }]);

// OPCIONES="formaEstable=false,acercar=false" cambia las opciones (OPCIONES_MANO u OPCIONES_CRUCES) de la versión «ahora»
async function dibujar(raiz, opciones = "") {
  const A = await cargarAvatar(raiz);
  for (const par of opciones.split(",").filter(Boolean)) {
    const [k, v] = par.split("=");
    const destino = k in (A.L.OPCIONES_MANO ?? {}) ? A.L.OPCIONES_MANO : A.X.OPCIONES_CRUCES;
    destino[k] = v === "true";
  }
  const av = A.M.crear(datos);
  const salida = {};
  for (const g of glosas) {
    av.fijarVisible(av.reposo.pose);
    const linea = av.construirLinea(tokens(g));
    for (const s of linea) s.preparar?.();
    const cuadros = [];
    dibujarLinea(A.M, av.esqueleto, linea, ({ indice, brazos }) => {
      cuadros.push({ fase: Math.min(indice, 2), brazos: brazos.map((b) => ({ muneca: b.muneca, codo: b.codo, mano: b.mano?.puntos ?? null })) });
    }, { fps: 60 });
    salida[g] = cuadros;
  }
  return salida;
}

const [a, b] = [await dibujar(antes), await dibujar(ahora, process.env.OPCIONES ?? "")];
const mm = (x) => +(1000 * x).toFixed(1);
const resultado = {};
for (const g of glosas) {
  const [ca, cb] = [a[g], b[g]];
  const r = { cuadros: [ca.length, cb.length], muneca: 0, codo: 0, mano: 0, fase: null };
  for (let k = 0; k < Math.min(ca.length, cb.length); k++) {
    for (const i of [0, 1]) {
      const [x, y] = [ca[k].brazos[i], cb[k].brazos[i]];
      const dm = norma(restar(x.muneca, y.muneca));
      const dc = norma(restar(x.codo, y.codo));
      const dh = x.mano && y.mano ? Math.max(...x.mano.map((p, j) => norma(restar(p, y.mano[j])))) : 0;
      if (Math.max(dm, dc, dh) > Math.max(r.muneca, r.codo, r.mano) / 1000) r.fase = ca[k].fase;
      r.muneca = Math.max(r.muneca, mm(dm));
      r.codo = Math.max(r.codo, mm(dc));
      r.mano = Math.max(r.mano, mm(dh));
    }
  }
  resultado[g] = r;
  console.log(g.padEnd(16), `muñeca ${r.muneca} mm, codo ${r.codo} mm, mano ${r.mano} mm (fase ${r.fase})${ca.length !== cb.length ? ` cuadros ${ca.length}/${cb.length}` : ""}`);
}
writeFileSync(rutaSalida, JSON.stringify(resultado, null, 1));
