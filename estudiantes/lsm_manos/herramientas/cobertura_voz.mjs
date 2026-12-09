// N9: ¿cuántas palabras dichas salen con seña y cuántas se deletrean? (voz → señas, web/texto_a_glosas.js)
//
// Mide las 40 frases de desarrollo y las 20 reservadas de tests/web/fixtures/frases_voz.json, antes de N9
// (`lematizar: false`, lo mismo que hacía la página) y después. Las reservadas no se usaron para corregir nada:
// su cifra es la que se reporta. Supone la transcripción perfecta: no mide el reconocimiento de voz.
//
// Uso: node herramientas/cobertura_voz.mjs [modelos/animaciones.json] [resultados/cobertura_voz.json]

import { createHash } from "node:crypto";
import { readFileSync, writeFileSync } from "node:fs";
import { crearDiccionario, deletrearSinAnimacion, palabras, textoAGlosas } from "../web/texto_a_glosas.js";

const raiz = new URL("../", import.meta.url);
const leer = (ruta) => readFileSync(new URL(ruta, raiz));
const huella = (bytes) => createHash("sha256").update(bytes).digest("hex");
const [rutaAnimaciones = "modelos/animaciones.json", rutaSalida = "resultados/cobertura_voz.json"] = process.argv.slice(2);

const bytesVocabulario = leer("web/vocabulario.json");
const diccionario = crearDiccionario(JSON.parse(bytesVocabulario));
const bytesAnimaciones = readFileSync(rutaAnimaciones);
const conAnimacion = new Set(Object.keys(JSON.parse(bytesAnimaciones).glosas));
const frases = JSON.parse(leer("tests/web/fixtures/frases_voz.json"));
const esperado = {
  desarrollo: JSON.parse(leer("tests/web/fixtures/frases_voz_desarrollo_esperado.json")).esperado,
  reservadas: JSON.parse(leer("tests/web/fixtures/frases_voz_reservadas_esperado.json")).esperado,
};

const nombre = (t) => t.glosa ?? `${t.texto}?`;
const esGlosa = (s) => s === s.toUpperCase() && !s.endsWith("?");
const redondo = (x) => Math.round(x * 1000) / 1000;

/** Cuenta una versión (antes o después) sobre una lista de frases. */
function medir(lista, opciones, esperadas) {
  const c = { frases: lista.length, palabras: 0, quitadas: 0, con_glosa: 0, con_sena_en_el_avatar: 0, con_sena_correcta: 0,
    frases_exactas: 0, tokens_correctos: 0, tokens_esperados: 0 };
  const errores = { deletreada_habiendo_sena: [], sena_equivocada: [], sena_donde_no_hay: [] };
  const salidas = {};
  for (const frase of lista) {
    const tokens = textoAGlosas(frase, diccionario, opciones);
    const vistos = deletrearSinAnimacion(tokens, conAnimacion);
    c.palabras += palabras(frase).length;
    c.quitadas += palabras(frase).length - tokens.reduce((n, t) => n + t.texto.split(" ").length, 0);
    c.con_glosa += tokens.filter((t) => t.tipo === "glosa").reduce((n, t) => n + t.texto.split(" ").length, 0);
    c.con_sena_en_el_avatar += vistos.filter((t) => t.tipo === "glosa").reduce((n, t) => n + t.texto.split(" ").length, 0);
    const sale = tokens.map(nombre);
    salidas[frase] = sale.join(" ");
    const quiero = esperadas[frase];
    if (sale.length !== quiero.length) throw new Error(`«${frase}»: ${sale.length} tokens y se esperaban ${quiero.length}`);
    c.tokens_esperados += quiero.length;
    sale.forEach((s, i) => {
      if (s === quiero[i] && esGlosa(s)) c.con_sena_correcta += tokens[i].texto.split(" ").length;
      if (s === quiero[i]) return c.tokens_correctos++;
      const caso = `${frase} → «${tokens[i].texto}»: sale ${s}, debía ${quiero[i]}`;
      if (!esGlosa(s)) errores.deletreada_habiendo_sena.push(caso);
      else if (esGlosa(quiero[i])) errores.sena_equivocada.push(caso);
      else errores.sena_donde_no_hay.push(caso);
    });
    if (sale.join(" ") === quiero.join(" ")) c.frases_exactas++;
  }
  const porSenar = c.palabras - c.quitadas;
  return {
    ...c,
    por_senar: porSenar,
    deletreadas: porSenar - c.con_sena_en_el_avatar,
    pct_con_glosa: redondo(c.con_glosa / porSenar),
    pct_con_sena_en_el_avatar: redondo(c.con_sena_en_el_avatar / porSenar),
    pct_con_sena_correcta: redondo(c.con_sena_correcta / porSenar),
    acierto_por_token: redondo(c.tokens_correctos / c.tokens_esperados),
    errores,
    salidas,
  };
}

const resultado = {
  experimento: "N9: voz → señas, cuántas palabras salen con seña y cuántas se deletrean",
  como: "node herramientas/cobertura_voz.mjs <animaciones.json> resultados/cobertura_voz.json",
  frases_fijadas: "tests/web/fixtures/frases_voz.json (commit 1bb7dc6) y lo esperado de las reservadas "
    + "(frases_voz_reservadas_esperado.json, commit 4a9fecc), los dos antes de medir",
  antes: "texto_a_glosas.js con lematizar: false (idéntico a la página antes de N9 en las 60 frases)",
  despues: "con la lematización de N9: plurales, verbos conjugados y pronombre pegado al verbo",
  definiciones: {
    por_senar: "palabras menos las vacías que se quitan (artículos, «de», «y», «es»…)",
    con_glosa: "palabras que el vocabulario convierte en una glosa (las de una frase de varias palabras cuentan todas)",
    con_sena_en_el_avatar: "de esas, las que tienen animación; las demás el avatar las deletrea",
    con_sena_correcta: "las que salen con la glosa esperada (no cuenta SAL por «sales» ni AMAR por el «quiero» de desear). "
      + "Se agregó después de la primera corrida, para no contar como seña las equivocadas; no cambia lo que se mide",
    acierto_por_token: "tokens iguales a lo esperado escrito a mano (glosa correcta o deletreo cuando no hay seña)",
  },
  vocabulario: { sha256: huella(bytesVocabulario), glosas: Object.keys(JSON.parse(bytesVocabulario).glosas).length },
  animaciones: { sha256: huella(bytesAnimaciones), glosas_con_animacion: conAnimacion.size },
  limites: [
    "transcripción perfecta: no mide los errores del reconocimiento de voz del navegador",
    "palabra por palabra, sin gramática: no hay orden de la LSM, ni clasificadores, ni expresión de la cara",
    "las frases las escribió una sola persona del equipo; 60 frases es poco y no representan toda el habla",
  ],
};
for (const conjunto of ["desarrollo", "reservadas"]) {
  resultado[conjunto] = {
    antes: medir(frases[conjunto], { lematizar: false }, esperado[conjunto]),
    despues: medir(frases[conjunto], { lematizar: true }, esperado[conjunto]),
  };
}
writeFileSync(rutaSalida, JSON.stringify(resultado, null, 1) + "\n");
for (const conjunto of ["desarrollo", "reservadas"]) {
  for (const version of ["antes", "despues"]) {
    const r = resultado[conjunto][version];
    console.log(`${conjunto.padEnd(10)} ${version.padEnd(7)} con seña ${r.con_sena_en_el_avatar}/${r.por_senar} `
      + `(${r.pct_con_sena_en_el_avatar}), correcta ${r.con_sena_correcta} (${r.pct_con_sena_correcta}), `
      + `acierto ${r.acierto_por_token}, exactas ${r.frases_exactas}/${r.frases}`);
  }
}
