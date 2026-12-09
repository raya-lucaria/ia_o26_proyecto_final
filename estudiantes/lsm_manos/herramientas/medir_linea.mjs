// N18 · La línea de tiempo completa de la página, sin navegador (adaptado de la revisión del plan del
// avatar, linea_completa): el reposo quieto, una interrupción a media seña («Repetir» o «Demostrar», que
// arma otra línea desde la pose que se está dibujando) y frases con letras. Con --antes <carpeta> compara
// el reposo con otra versión.
//
// Uso (desde estudiantes/lsm_manos):
//   node herramientas/medir_linea.mjs <carpeta con web/> <animaciones.json> <salida.json> [--antes <carpeta>]
import { readFileSync, writeFileSync } from "node:fs";
import { cargarAvatar, dibujarLinea, partesStub } from "./avatar_sin_navegador.mjs";
import { anguloEntreMarcos, anguloMano, desenrollar, distancia, flexionCodo } from "./mano_medidas.mjs";
import { marcoMano } from "../web/cinematica.js";

const args = process.argv.slice(2);
const i = args.indexOf("--antes");
const raizAntes = i >= 0 ? args.splice(i, 2)[1] : null;
const [raiz, rutaDatos, rutaSalida] = args;
const datos = JSON.parse(readFileSync(rutaDatos, "utf8"));
const DT = 1 / 60;

async function avatarDe(carpeta) {
  const A = await cargarAvatar(carpeta);
  return { A, avatar: A.M.crear(datos) };
}

/** Dibuja `linea` a 60 cuadros/s con `partes` (el codo recuerda el cuadro anterior) y devuelve lo dibujado. */
function dibujar({ A, avatar }, linea, partes = partesStub()) {
  const salida = [];
  const brazos = Object.values(avatar.esqueleto.brazos);
  dibujarLinea(A.M, avatar.esqueleto, linea, ({ t, pose, segmento, indice, en, brazos: b }) => {
    salida.push({ t, pose, indice, en, letra: segmento.letra ?? null, dur: segmento.dur, brazos: b.map((x, k) => (x.mano ? {
      ...x, marco: marcoMano(x.mano.puntos), ...anguloMano(x.mano.puntos, pose.cuerpo[brazos[k].hombro], x.codo, x.muneca, k === 1),
      flex: flexionCodo(pose.cuerpo[brazos[k].hombro], x.codo, x.muneca),
    } : null)) });
  }, { partes });
  return salida;
}

const resultado = {};
const av = await avatarDe(raiz);

// 1. Reposo: 2 s sin línea. ¿Se mueve? ¿Es el de la otra versión?
const reposo = (x) => dibujar(x, [{ dur: 2, pose: () => x.avatar.reposo.pose }]);
const quieto = reposo(av);
const mueve = Math.max(...quieto.slice(1).flatMap((c, k) => c.brazos.map((b, j) => 1000 * Math.max(...b.mano.puntos.map((q, n) => distancia(q, quieto[k].brazos[j].mano.puntos[n]))))));
resultado.reposo = { se_mueve_mm: +mueve.toFixed(3) };
if (raizAntes) {
  const antes = reposo(await avatarDe(raizAntes));
  const c = quieto.at(-1);
  const d = antes.at(-1);
  resultado.reposo.vs_antes_mm = +Math.max(...c.brazos.map((b, j) => 1000 * Math.max(...b.mano.puntos.map((q, n) => distancia(q, d.brazos[j].mano.puntos[n]))))).toFixed(2);
  resultado.reposo.vs_antes_codo_mm = +Math.max(...c.brazos.map((b, j) => 1000 * distancia(b.codo, d.brazos[j].codo))).toFixed(2);
}

// 2. Interrupción: a 40 % de la primera glosa se arma otra línea desde la pose dibujada (como reproducir()).
const glosas = Object.keys(datos.glosas);
const muestra = glosas.filter((_, k) => k % 7 === 0);
let peorMm = 0, peorGrados = 0, peorGiro = 0;
for (const g of muestra) {
  const otra = glosas[(glosas.indexOf(g) + 3) % glosas.length];
  const { avatar } = av;
  avatar.fijarVisible(avatar.reposo.pose);
  const linea = avatar.construirLinea([{ tipo: "glosa", glosa: g }]);
  const partes = partesStub();
  const antes = dibujar(av, linea.map((s, k) => (k === 1 ? { ...s, dur: 0.4 * s.dur } : s)).slice(0, 2), partes);
  avatar.fijarVisible(antes.at(-1).pose);
  const despues = dibujar(av, avatar.construirLinea([{ tipo: "glosa", glosa: otra }]).slice(0, 1), partes);
  const [a, b] = [antes.at(-1), despues[1]];
  a.brazos.forEach((x, j) => {
    const y = b.brazos[j];
    if (!x || !y) return;
    peorMm = Math.max(peorMm, 1000 * distancia(x.muneca, y.muneca));
    peorGrados = Math.max(peorGrados, anguloEntreMarcos(x.marco, y.marco));
    const giros = desenrollar([...antes.slice(-3), ...despues.slice(1, 4)].map((c) => (c.brazos[j] && c.brazos[j].flex >= 25 ? c.brazos[j].giroST : null)));
    for (let k = 1; k < giros.length; k++) if (giros[k] !== null && giros[k - 1] !== null) peorGiro = Math.max(peorGiro, Math.abs(giros[k] - giros[k - 1]) / DT);
  });
}
resultado.interrupcion = { glosas: muestra.length, brinco_muneca_mm: +peorMm.toFixed(1), brinco_mano_grados: +peorGrados.toFixed(1), giro_vel_max: Math.round(peorGiro) };

// 3. Frases con letras: velocidad del giro y de la mano por tipo de tramo; forma de las letras sostenidas.
const g = (n) => ({ tipo: "glosa", glosa: n });
const d = (letras) => ({ tipo: "deletreo", letras });
const FRASES = {
  frase_mixta: [g("NOSOTROS"), d(["H", "O", "L", "A"]), g("OREJAS"), d(["J", "Z"]), g("BRAZO")],
  solo_letras: [d(["A", "B", "C", "LL", "Ñ", "K", "Q", "X", "R", "S", "T"])],
  glosas_seguidas: [g("TU"), g("PIES"), g("HACER"), g("YO"), g("USTEDES")],
  letra_a_glosa: [d(["M", "A"]), g("OREJAS"), d(["E"])],
};
resultado.frases = {};
for (const [nombre, tokens] of Object.entries(FRASES)) {
  const ok = tokens.filter((t) => t.tipo !== "glosa" || datos.glosas[t.glosa]);
  av.avatar.fijarVisible(av.avatar.reposo.pose);
  const cuadros = dibujar(av, av.avatar.construirLinea(ok));
  const r = {};
  for (let k = 1; k < cuadros.length; k++) {
    const [a, b] = [cuadros[k - 1], cuadros[k]];
    const tipo = b.letra ? (b.dur >= 0.35 ? "letra" : "cambio_letra") : b.indice === cuadros.at(-1).indice ? "a_reposo" : "glosa";
    const x = (r[tipo] ??= { rot_max: 0, giro_vel_max: 0 });
    b.brazos.forEach((y, j) => {
      const z = a.brazos[j];
      if (!y || !z) return;
      x.rot_max = Math.max(x.rot_max, anguloEntreMarcos(z.marco, y.marco) / DT);
      if (y.flex >= 25 && z.flex >= 25) x.giro_vel_max = Math.max(x.giro_vel_max, Math.abs(((y.giroST - z.giroST + 540) % 360) - 180) / DT);
    });
  }
  for (const x of Object.values(r)) { x.rot_max = Math.round(x.rot_max); x.giro_vel_max = Math.round(x.giro_vel_max); }
  resultado.frases[nombre] = r;
}
writeFileSync(rutaSalida, JSON.stringify(resultado, null, 1));
console.log(JSON.stringify(resultado, null, 1));
