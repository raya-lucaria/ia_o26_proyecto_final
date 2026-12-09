// Lee la lista de glosas que la persona escribe en grabar.html. Tolera lo que la gente
// escribe naturalmente (minúsculas, comas, acentos) y devuelve aparte lo que no está en el
// vocabulario, para que la página no empiece a grabar con una lista distinta a la pedida.

/** «Mamá,» → «MAMA»; la Ñ se conserva porque el vocabulario la usa (BAÑO, NIÑO). */
export function normalizarGlosa(palabra) {
  return palabra
    .toUpperCase()
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, (marca) => (marca === "̃" ? marca : ""))
    .normalize("NFC")
    .replace(/[^A-ZÑ0-9-]/g, "");
}

/** { validas, desconocidas } en el orden escrito, sin repetir. */
export function leerGlosas(texto, glosasValidas) {
  const pedidas = [...new Set(texto.split(/[\s,;]+/).map(normalizarGlosa).filter(Boolean))];
  return {
    validas: pedidas.filter((g) => glosasValidas.has(g)),
    desconocidas: pedidas.filter((g) => !glosasValidas.has(g)),
  };
}
