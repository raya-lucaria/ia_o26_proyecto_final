// El avatar de web/avatar.js sin navegador ni three.js, para medirlo (medir_avatar.mjs) y probarlo
// (tests/web/senalar.test.mjs, tests/web/mano_avatar.test.mjs, medir_mano.mjs). Copia por nombre las funciones reales de avatar.js de la carpeta que
// se le pase (así se comparan dos versiones) y las corre con stubs de three.js. También arma la línea
// de tiempo de la página (construirLinea, con letras y transiciones), que vive dentro de crearAvatar.
// N18, Parte 8: desde que lo que no dibuja pasó a web/preparar.js (también lo usa el worker), las funciones se buscan
// en avatar.js y en preparar.js juntos, y crear() es crearPreparacion de preparar.js si existe.
//
// Uso: const A = await cargarAvatar(".", { REG }); const avatar = A.crear(datos);
import { existsSync, readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";

const SENALAR_DE_AQUI = new URL("../web/senalar.js", import.meta.url).href;

// Las que no existen en todas las versiones de avatar.js (para poder medir main o una copia vieja).
// N18 (cruces): calcularBrazo, fijarCodos, contextoCruces, resolverTransicion… solo existen desde la parte de cruces.
// (girarConAntebrazo solo existió antes de la revisión de N18: se copia si está, para medir esa versión)
const NUEVAS_N18 = ["resolverClip", "calcularBrazo", "girarConAntebrazo", "actualizarBrazosAntes", "fijarCodos", "contextoCruces", "resolverTransicion", "conPlanDeTransicion",
  "transicionGuardada", "alfaEn", "rampasDe", "mezclarEscalonado", "brazosSencillos", "choqueEnCamino", "brazoQueCruza", "escalonDeTransicion", "reglaAlDibujar", "resolverTransicionCon",
  "orientarSinRuido"]; // (ronda 5)
const OPCIONALES = new Set(["crearPreparacion", "promedioMovilManos", "RADIO_ANTEBRAZO", "mezclarManos", "prepararClips", "RADIOS_MUESTRAS", "FINO", "planearSiFalta", "planearClip",
  "MUESTRAS_TRANSICION", "MOVIMIENTO_PARA_MEDIO", "VARIACION_DE_LARGO", "TRANSICIONES", "MUESTRAS_LETRA", "RETRASOS", "CHOQUE_EN_CAMINO", "MUESTRAS_ESCALON", "AREA_PARA_ESCALONAR", "CONTEXTOS", "REGLA_AL_DIBUJAR", ...NUEVAS_N18]);
const FUNCS = ["mediana", "mezclarManos", "mezclarPoses", "copiarPose", "orientarMano", "codoIK", "puntoDeTrazo", "crearEsqueleto",
  "crearReposo", "rellenarManos", "promedioMovil", "promedioMovilManos", "suavizar", "prepararClip", "planearSiFalta", "planearClip", "prepararClips",
  "actualizarCabeza", "actualizarCuerpo", ...NUEVAS_N18, "crearPreparacion"];
const CONSTS = ["PALMA_AVATAR", "RADIOS_MUESTRAS", "RADIO_ANTEBRAZO", "TRANSICION", "CAMBIO_LETRA", "LETRA", "LETRA_CON_TRAZO", "A_REPOSO",
  "BASE_DE_MOVIMIENTO", "TRAZOS", "DIGRAFOS", "ESPACIO_DELETREO", "POLO_CODO", "TORSO_CODO", "PESOS", "suave", "FINO", "mezclarManos", "MUESTRAS_TRANSICION", "MOVIMIENTO_PARA_MEDIO", "VARIACION_DE_LARGO", "TRANSICIONES", "MUESTRAS_LETRA",
  "RETRASOS", "CHOQUE_EN_CAMINO", "MUESTRAS_ESCALON", "AREA_PARA_ESCALONAR", "CONTEXTOS", "REGLA_AL_DIBUJAR"];
const ANIDADAS = ["poseDeLetra", "piezasDeLetra", "construirLinea", "recorrerCorrida", "poseDeClip"]; // dentro de crearAvatar

/** Stubs de las piezas de three.js: cada segmento guarda sus extremos en `__seg`. */
export function partesStub() {
  const o = () => ({ position: { set() {}, copy() {} }, scale: { set() {}, copy() {}, setScalar() {} }, quaternion: { copy() {} } });
  const pos = [0, 0, 0];
  const cabeza = { position: { set: (...v) => pos.splice(0, 3, ...v), toArray: () => [...pos], copy() {} }, scale: { setScalar() {} }, quaternion: { copy() {} } };
  const brazos = [0, 1].map(() => ({ hombro: o(), brazo: o(), codo: o(), antebrazo: o(), muneca: o(), puno: o() }));
  return new Proxy({ cabeza, cuello: o(), torso: o(), pantalon: o(), brazos, manos: [{}, {}], alfasCodo: [null, null], empujesCapsula: [null, null] },
    { get: (t, k) => (k in t ? t[k] : (t[k] = o())) });
}

/**
 * Carga avatar.js de `raiz` (carpeta con web/). `REG`: objeto donde quedan, por cuadro, el doblez de
 * la muñeca de cada brazo antes de limitarla (REG.porBrazo) para medir la «mano caída».
 */
export async function cargarAvatar(raiz, { REG = {} } = {}) {
  const C = await import(pathToFileURL(`${raiz}/web/cinematica.js`).href);
  const rutaS = `${raiz}/web/senalar.js`;
  const tieneTabla = existsSync(rutaS);
  // Sin senalar.js (una versión anterior) se usa el de esta carpeta, solo para medir.
  const S = await import(tieneTabla ? pathToFileURL(rutaS).href : SENALAR_DE_AQUI);
  const rutaK = `${raiz}/web/cuerpo.js`;
  const K = existsSync(rutaK) ? await import(pathToFileURL(rutaK).href) : {}; // medidas del cuerpo (desde la revisión de N17)
  const rutaL = `${raiz}/web/limites.js`;
  const L = existsSync(rutaL) ? await import(pathToFileURL(rutaL).href) : {}; // límites de la mano (desde N18)
  const rutaX = `${raiz}/web/colision.js`;
  const X = existsSync(rutaX) ? await import(pathToFileURL(rutaX).href) : {}; // choques (desde N18, parte de cruces)
  // (Parte 8: lo que no dibuja está en preparar.js; las versiones de antes lo tienen todo en avatar.js)
  const rutaP = `${raiz}/web/preparar.js`;
  const SRC = readFileSync(`${raiz}/web/avatar.js`, "utf8") + (existsSync(rutaP) ? `\n${readFileSync(rutaP, "utf8")}` : "");
  const funcion = (nombre, sangria = "") => {
    const i = SRC.indexOf(`\n${sangria}function ${nombre}(`);
    if (i < 0) {
      if (OPCIONALES.has(nombre) || sangria) return "";
      throw new Error(`no encontré la función ${nombre} en avatar.js`);
    }
    const j = SRC.indexOf("{", SRC.indexOf(")", i));
    let prof = 0;
    for (let k = j; k < SRC.length; k++) {
      if (SRC[k] === "{") prof++;
      else if (SRC[k] === "}" && --prof === 0) return SRC.slice(i, k + 1);
    }
    throw new Error(`función ${nombre} sin cerrar`);
  };
  const constante = (nombre) => {
    const m = SRC.match(new RegExp(`\\nconst ${nombre} = [^;]*;`));
    if (!m && !OPCIONALES.has(nombre) && !["CAMBIO_LETRA", "LETRA", "LETRA_CON_TRAZO", "BASE_DE_MOVIMIENTO", "TRAZOS", "DIGRAFOS", "ESPACIO_DELETREO"].includes(nombre)) {
      throw new Error(`no encontré la constante ${nombre} en avatar.js`);
    }
    return m ? m[0] : "";
  };
  // Solo los nombres que avatar.js importa de senalar.js: senalar.js también exporta un puntoDeTrazo,
  // distinto del de las letras de avatar.js.
  // (de todos los import del módulo, en avatar.js y en preparar.js, sin repetir)
  const importados = (modulo) => [...new Set([...SRC.matchAll(new RegExp(`import\\s*\\{([^}]*)\\}\\s*from\\s*"\\./${modulo}\\.js"`, "g"))]
    .flatMap((m) => m[1].split(",").map((x) => x.trim()).filter(Boolean)))];
  const nombresS = importados("senalar");
  const nombresK = importados("cuerpo");
  const nombresL = importados("limites").filter((x) => x !== "limitarMano");
  const nombresX = importados("colision");
  const envueltas = ["limitarMuneca", "codoNatural"];
  const nombresC = Object.keys(C).filter((k) => !envueltas.includes(k));
  const cuerpo = `
const { ${nombresC.join(", ")} } = C;
${nombresS.length ? `const { ${nombresS.join(", ")} } = S;` : ""}
${nombresK.length ? `const { ${nombresK.join(", ")} } = K;` : ""}
${nombresL.length ? `const { ${nombresL.join(", ")} } = L;` : ""}
${nombresX.length ? `const { ${nombresX.join(", ")} } = X;` : ""}
// La tabla llama varias veces a codoNatural y limitarMuneca por brazo y cuadro: se guarda el doblez
// de la última llamada de cada brazo (el lado sale del polo del codo).
const codoNatural = (args) => { REG.lado = args.polo[0] > 0 ? 0 : 1; return C.codoNatural(args); };
const limitarMuneca = (mano, codo, muneca) => {
  if (REG.porBrazo) {
    REG.porBrazo[REG.lado] = Math.acos(Math.max(-1, Math.min(1, punto(unitario(restar(muneca, codo)), unitario(restar(mano.puntos[9], mano.puntos[0]))))));
  }
  return C.limitarMuneca(mano, codo, muneca);
};
// N18: el doblez antes de limitar, también con limitarMano (limites.js)
const limitarMano = (mano, args) => {
  if (REG.porBrazo) {
    REG.porBrazo[REG.lado] = Math.acos(Math.max(-1, Math.min(1, punto(unitario(restar(args.muneca, args.codo)), unitario(restar(mano.puntos[9], mano.puntos[0]))))));
  }
  return L.limitarMano(mano, args);
};
const colocarSegmento = (m, a, b) => { m.__seg = [a, b]; };
const colocarEsfera = () => {}; const orientarObjeto = () => {};
const actualizarMano = (m, anatomica) => { m.ultima = anatomica; };
${CONSTS.map(constante).join("\n")}
${FUNCS.map((f) => funcion(f)).join("\n")}
const M = { mediana, mezclarPoses, copiarPose, crearEsqueleto, crearReposo, prepararClip, actualizarCuerpo, PALMA_AVATAR, TRANSICION, A_REPOSO, suave,
  RADIO_ANTEBRAZO: typeof RADIO_ANTEBRAZO === "undefined" ? 0.041 : RADIO_ANTEBRAZO,
  calcularBrazo: typeof calcularBrazo === "function" ? calcularBrazo : null, contextoCruces: typeof contextoCruces === "function" ? contextoCruces : null,
  escalonDeTransicion: typeof escalonDeTransicion === "function" ? escalonDeTransicion : null, choqueEnCamino: typeof choqueEnCamino === "function" ? choqueEnCamino : null,
  brazosSencillos: typeof brazosSencillos === "function" ? brazosSencillos : null,
  REGLA_AL_DIBUJAR: typeof REGLA_AL_DIBUJAR === "object" ? REGLA_AL_DIBUJAR : null,
  prepararClips: typeof prepararClips === "function" ? prepararClips
    : (datos, esqueleto, relajada) => new Map(Object.entries(datos.glosas).map(([g, glosa]) => [g, prepararClip(glosa, esqueleto, relajada)])) };
/** Lo que crearAvatar arma antes de la escena, más su línea de tiempo (construirLinea). */
M.crear = typeof crearPreparacion === "function" ? crearPreparacion : function crear(datos) {
  const esqueleto = crearEsqueleto(datos);
  const letras = datos.letras ?? {};
  const conMovimiento = new Set(datos.letras_con_movimiento ?? []);
  const manoGenerica = (letras.B ?? Object.values(letras)[0])?.mano ?? null;
  const relajada = manoRelajada(PALMA_AVATAR);
  const reposo = crearReposo(datos, esqueleto, relajada);
  const clips = M.prepararClips(datos, esqueleto, relajada);
  const fps = datos.fps;
  let poseVisible = reposo.pose;
  ${ANIDADAS.map((f) => funcion(f, "  ")).join("\n")}
  return { esqueleto, reposo, relajada, clips, construirLinea, poseDeClip, fijarVisible: (p) => { poseVisible = p; } };
};
return M;`;
  const M = new Function("C", "S", "K", "L", "X", "REG", cuerpo)(C, S, K, L, X, REG);
  return { C, S, K, L, X, M, tieneTabla, REG, fuente: SRC };
}

/**
 * Dibuja una línea de tiempo (segmentos {dur, pose(t), ...}) a `fps` cuadros/s, como poseEnTiempo
 * y cuadro() de la página, y llama a `alDibujar(cuadro)` con la pose, el segmento y lo dibujado.
 */
export function dibujarLinea(M, esqueleto, linea, alDibujar, { fps = 60, partes = partesStub(), REG = null } = {}) {
  const total = linea.reduce((s, x) => s + x.dur, 0);
  const dt = 1 / fps;
  for (let t = 0; t <= total + 1e-9; t += dt) {
    let tt = t;
    let k = 0;
    for (k = 0; k < linea.length - 1 && tt > linea[k].dur; k++) tt -= linea[k].dur;
    const s = linea[k];
    const pose = s.pose(Math.min(tt, s.dur));
    if (REG) REG.porBrazo = [null, null];
    M.actualizarCuerpo(partes, pose, esqueleto);
    alDibujar({
      t, pose, segmento: s, indice: k, en: tt,
      brazos: [0, 1].map((i) => ({ codo: partes.brazos[i].antebrazo.__seg[0], muneca: partes.brazos[i].antebrazo.__seg[1], mano: partes.manos[i].ultima ?? null })),
      doblez: REG ? [...REG.porBrazo] : null,
    });
  }
  return partes;
}
