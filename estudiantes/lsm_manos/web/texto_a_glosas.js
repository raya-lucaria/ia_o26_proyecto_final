// Texto en español → secuencia de glosas de la LSM (palabra por palabra, sin gramática).
//
// Módulo puro (sin DOM) para poder probarlo con node. Recibe web/vocabulario.json.
// Cada token es {tipo: "glosa", glosa, texto} o {tipo: "deletreo", texto, letras}.

const MAX_PALABRAS = 4; // el sinónimo más largo del vocabulario tiene 4 palabras

// Palabras funcionales que la LSM no seña. Solo se quitan si no están en el
// vocabulario: «él» (pronombre) es la glosa EL, «el» (artículo) se quita.
const PALABRAS_VACIAS = new Set([
  "el", "la", "los", "las", "lo", "un", "una", "unos", "unas",
  "de", "del", "a", "al", "que", "y", "e", "o", "u", "en", "es", "son", "se",
]);

const DIGRAFOS = ["ll", "rr", "ch"]; // en la LSM son letras propias

// N9: palabras de uso gramatical que nunca se lematizan. Sin esta lista, «para» saldría como el verbo PARAR,
// «entre» como ENTRAR y «esto» como ESTAR. tests/web/frases.test.mjs revisa que ninguna palabra funcional común dé una glosa.
const NO_LEMATIZAR = new Set([
  "para", "pero", "sobre", "entre", "contra", "hasta", "desde", "durante", "mientras", "segun", "según",
  "nada", "cada", "toda", "todo", "todas", "todos", "otra", "otro", "otras", "otros", "misma", "mismo",
  "esta", "este", "esto", "estas", "estos", "esa", "ese", "eso", "esas", "esos", "aquella", "aquel", "aquello",
  "aquellas", "aquellos", "ello",
  "alguna", "alguno", "algunas", "algunos", "nos", "les", "mas", "más", "menos", "tras", "pues", "entonces",
]);

// N9: terminaciones de verbos regulares → infinitivos posibles. Se buscan sobre la palabra con sus acentos,
// para no confundir «calle» con «callé» (CALLAR); las de 3 letras o más también valen sin acento, porque
// al escribir a veces se omiten. No se incluye el subjuntivo («cosa» sería COSER) ni el participio en femenino o
// plural, que casi siempre es adjetivo o sustantivo («estados» sería ESTAR); sí «ado»/«ido» («he comido»).
const TERMINACIONES = [
  ["aríamos", "ar"], ["eríamos", "er"], ["iríamos", "ir"], ["ábamos", "ar"], ["íamos", "er ir"],
  ["asteis", "ar"], ["isteis", "er ir"], ["aremos", "ar"], ["eremos", "er"], ["iremos", "ir"],
  ["arías", "ar"], ["erías", "er"], ["irías", "ir"], ["arían", "ar"], ["erían", "er"], ["irían", "ir"],
  ["ieron", "er ir"], ["iendo", "er ir"], ["yendo", "er ir"],
  ["aría", "ar"], ["ería", "er"], ["iría", "ir"], ["arás", "ar"], ["erás", "er"], ["irás", "ir"],
  ["arán", "ar"], ["erán", "er"], ["irán", "ir"], ["aron", "ar"], ["aste", "ar"], ["iste", "er ir"],
  ["abas", "ar"], ["aban", "ar"], ["ando", "ar"], ["amos", "ar"], ["emos", "er"], ["imos", "er ir"],
  ["aré", "ar"], ["eré", "er"], ["iré", "ir"], ["ará", "ar"], ["erá", "er"], ["irá", "ir"],
  ["aba", "ar"], ["ías", "er ir"], ["ían", "er ir"], ["ado", "ar"], ["ido", "er ir"],
  ["ía", "er ir"], ["ió", "er ir"], ["as", "ar"], ["an", "ar"], ["es", "er ir"], ["en", "er ir"],
  ["é", "ar"], ["ó", "ar"], ["í", "er ir"], ["o", "ar er ir"], ["a", "ar"], ["e", "er ir"],
].flatMap(([fin, infinitivos]) => {
  const lista = infinitivos.split(" ");
  const sinAcento = sinAcentos(fin);
  return sinAcento !== fin && fin.length >= 3 ? [[fin, lista], [sinAcento, lista]] : [[fin, lista]];
});
const PRESENTE = new Set(["o", "as", "a", "an", "es", "e", "en"]); // donde la raíz cambia: juegan → jugar
const CLITICOS = ["nos", "los", "las", "les", "me", "te", "se", "lo", "la", "le"];

/** Quita acentos y diéresis pero no la tilde de la ñ (año ≠ ano). */
export function sinAcentos(texto) {
  return texto.normalize("NFD").replace(/[́̈]/g, "").normalize("NFC");
}

/** Minúsculas y palabras sueltas; la puntuación se descarta. */
export function palabras(texto) {
  return texto.toLowerCase().normalize("NFC").match(/[\p{L}\p{N}]+/gu) ?? [];
}

function agregarSinPisar(mapa, clave, glosa) {
  if (!mapa.has(clave)) mapa.set(clave, glosa);
}

/**
 * Dos búsquedas: exacta (con acentos) y sin acentos. Si un sinónimo está en
 * varias glosas gana la primera del vocabulario.
 */
export function crearDiccionario(vocabulario) {
  const exacto = new Map();
  const relajado = new Map();
  for (const [glosa, { sinonimos }] of Object.entries(vocabulario.glosas)) {
    for (const sinonimo of sinonimos) {
      const clave = palabras(sinonimo).join(" ");
      agregarSinPisar(exacto, clave, glosa);
      agregarSinPisar(relajado, sinAcentos(clave), glosa);
    }
  }
  return { exacto, relajado };
}

/** Letras del alfabeto manual: «llorar» → LL, O, R, A, R; «niño» → N, I, Ñ, O. */
export function letrasDeletreo(palabra) {
  const limpia = sinAcentos(palabra.toLowerCase()).replace(/[^a-zñ0-9]/g, "");
  const letras = [];
  for (let i = 0; i < limpia.length; i++) {
    const par = limpia.slice(i, i + 2);
    if (DIGRAFOS.includes(par)) {
      letras.push(par.toUpperCase());
      i++;
    } else {
      letras.push(limpia[i].toUpperCase());
    }
  }
  return letras;
}

/** La glosa de una sola palabra, tal cual o sin acentos (como ya buscaba la página). */
function buscarPalabra(palabra, diccionario) {
  return diccionario.exacto.get(palabra) ?? diccionario.relajado.get(sinAcentos(palabra));
}

/** Raíces a probar: la misma y, en presente, sin el cambio de vocal (juegu → jug, duerm → dorm, cierr → cerr). */
function raices(raiz, presente) {
  const lista = [raiz];
  if (!presente) return lista;
  for (const [de, a] of [["ue", "o"], ["ue", "u"], ["ie", "e"], ["i", "e"]]) {
    const i = raiz.lastIndexOf(de);
    if (i > 0) lista.push(raiz.slice(0, i) + a + raiz.slice(i + de.length));
  }
  if (raiz.endsWith("y")) lista.push(raiz.slice(0, -1)); // construyen → constru(ir)
  return lista;
}

/** Infinitivo de un verbo conjugado que sí está en el vocabulario: «comimos» → comer. */
function verbo(palabra, diccionario) {
  for (const [fin, infinitivos] of TERMINACIONES) {
    if (!palabra.endsWith(fin) || palabra.length - fin.length < 2) continue;
    for (const raiz of raices(palabra.slice(0, -fin.length), PRESENTE.has(fin))) {
      for (const inf of infinitivos) {
        const base = sinAcentos(raiz) + inf;
        const glosa = diccionario.relajado.get(base);
        if (glosa) return { glosa, lema: base };
      }
    }
  }
  return null;
}

/**
 * N9: lematización ligera para las palabras que no están en el vocabulario. En orden:
 * 1. plural → singular («papás» → papá, «mis» → mi, «lápices» → lápiz);
 * 2. verbo conjugado → infinitivo, con los cambios de raíz del presente («juegan» → jugar);
 * 3. infinitivo o gerundio con pronombre pegado → el verbo («ayudarte» → ayudar).
 * Solo se acepta si la forma base es un sinónimo del vocabulario; si no, la palabra se deletrea como antes.
 */
export function lematizar(palabra, diccionario) {
  if (NO_LEMATIZAR.has(palabra)) return null;
  const plurales = [];
  if (palabra.endsWith("ces")) plurales.push(palabra.slice(0, -3) + "z");
  if (palabra.endsWith("es")) plurales.push(palabra.slice(0, -2));
  if (palabra.endsWith("s")) plurales.push(palabra.slice(0, -1));
  for (const singular of plurales) {
    const glosa = singular.length >= 2 && buscarPalabra(singular, diccionario);
    if (glosa) return { glosa, lema: singular };
  }
  const conjugado = verbo(palabra, diccionario);
  if (conjugado) return conjugado;
  for (const cl of CLITICOS) {
    const resto = sinAcentos(palabra.slice(0, -cl.length));
    if (palabra.endsWith(cl) && /(ar|er|ir|ando|iendo)$/.test(resto)) {
      const glosa = diccionario.relajado.get(resto);
      if (glosa) return { glosa, lema: resto };
      const gerundio = verbo(resto, diccionario);
      if (gerundio) return gerundio;
    }
  }
  return null;
}

function deletreo(texto) {
  return { tipo: "deletreo", texto, letras: letrasDeletreo(texto) };
}

// Primero la frase más larga que exista; a igual largo, la exacta antes que la sin acentos.
function frasePrefijo(lista, i, diccionario) {
  for (let n = Math.min(MAX_PALABRAS, lista.length - i); n >= 2; n--) {
    const frase = lista.slice(i, i + n).join(" ");
    const glosa = diccionario.exacto.get(frase) ?? diccionario.relajado.get(sinAcentos(frase));
    if (glosa) return { glosa, texto: frase, n };
  }
  return null;
}

/**
 * Español → tokens de glosa o de deletreo. Con `lematizar: false` hace exactamente lo de antes de N9 (sirve para
 * medir el antes y el después en resultados/cobertura_voz.json).
 */
export function textoAGlosas(texto, diccionario, { lematizar: conLema = true } = {}) {
  const lista = palabras(texto);
  const tokens = [];
  let i = 0;
  while (i < lista.length) {
    const frase = frasePrefijo(lista, i, diccionario);
    if (frase) {
      tokens.push({ tipo: "glosa", glosa: frase.glosa, texto: frase.texto });
      i += frase.n;
      continue;
    }
    const palabra = lista[i++];
    const exacta = diccionario.exacto.get(palabra);
    if (exacta) tokens.push({ tipo: "glosa", glosa: exacta, texto: palabra });
    else if (PALABRAS_VACIAS.has(palabra)) continue;
    else {
      const relajada = diccionario.relajado.get(sinAcentos(palabra));
      const lema = !relajada && conLema ? lematizar(palabra, diccionario) : null;
      if (relajada) tokens.push({ tipo: "glosa", glosa: relajada, texto: palabra });
      else if (lema) tokens.push({ tipo: "glosa", glosa: lema.glosa, texto: palabra, lema: lema.lema });
      else tokens.push(deletreo(palabra));
    }
  }
  return tokens;
}

/** Las glosas sin animación se deletrean; se conserva la glosa para mostrarla. */
export function deletrearSinAnimacion(tokens, glosasDisponibles) {
  return tokens.map((token) =>
    token.tipo === "glosa" && !glosasDisponibles.has(token.glosa)
      ? { ...deletreo(token.texto), glosa: token.glosa }
      : token,
  );
}

/** Una línea legible: «YO COMER MANZANA(deletreo)». */
export function glosasALinea(tokens) {
  return tokens
    .map((t) => (t.tipo === "glosa" ? t.glosa : `${t.letras.join("")}(deletreo)`))
    .join(" ");
}
