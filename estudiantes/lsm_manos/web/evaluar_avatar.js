// Registro manual de comprensión del avatar; solo memoria del navegador hasta descargar.
const normalizar = (valor) => valor.trim().toUpperCase().replace(/\s+/g, "-");

export function respuesta(valores) {
  const alias = valores.alias.trim();
  const esperada = normalizar(valores.esperada);
  const entendida = normalizar(valores.entendida);
  const naturalidad = Number(valores.naturalidad);
  if (!/^[a-zA-Z0-9_-]+$/.test(alias)) throw new Error("Usa un alias sin espacios ni nombre real.");
  if (!esperada) throw new Error("Falta la glosa o palabra esperada.");
  if (!["glosa", "deletreo"].includes(valores.tipo)) throw new Error("Tipo de clip inválido.");
  if (!Number.isInteger(naturalidad) || naturalidad < 1 || naturalidad > 5) {
    throw new Error("Califica la naturalidad de 1 a 5.");
  }
  return { alias, tipo: valores.tipo, esperada, entendida: entendida || null,
    naturalidad, comentario: valores.comentario.trim(), acierto: entendida === esperada };
}

export function resumen(respuestas) {
  const porTipo = {};
  for (const tipo of ["glosa", "deletreo"]) {
    const filas = respuestas.filter((r) => r.tipo === tipo);
    porTipo[tipo] = { respuestas: filas.length,
      comprension: filas.length ? filas.filter((r) => r.acierto).length / filas.length : null,
      naturalidadMedia: filas.length ? filas.reduce((s, r) => s + r.naturalidad, 0) / filas.length : null };
  }
  return porTipo;
}

if (typeof document !== "undefined") {
  const $ = (id) => document.getElementById(id);
  const respuestas = [];
  let descargadas = 0;
  function pintar() {
    const porTipo = resumen(respuestas);
    $("estado").textContent = respuestas.length
      ? Object.entries(porTipo).map(([tipo, r]) => `${tipo}: ${r.respuestas} respuestas, comprensión ${r.comprension === null ? "—" : `${(100 * r.comprension).toFixed(1)} %`}`).join(" · ")
      : "Aún no hay respuestas.";
    $("filas").replaceChildren(...respuestas.map((r, i) => {
      const fila = document.createElement("tr");
      for (const valor of [i + 1, r.tipo, r.esperada, r.entendida ?? "no entendió", r.acierto ? "sí" : "no"]) {
        const celda = document.createElement("td");
        celda.textContent = valor;
        fila.append(celda);
      }
      return fila;
    }));
    $("descargar").disabled = !respuestas.length;
    $("deshacer").disabled = !respuestas.length;
  }
  $("registro").addEventListener("submit", (evento) => {
    evento.preventDefault();
    try {
      respuestas.push(respuesta({ alias: $("alias").value, tipo: $("tipo").value,
        esperada: $("esperada").value, entendida: $("entendida").value,
        naturalidad: $("naturalidad").value, comentario: $("comentario").value }));
      for (const id of ["esperada", "entendida", "naturalidad", "comentario"]) $(id).value = "";
      pintar();
      $("esperada").focus();
    } catch (error) { $("estado").textContent = error.message; }
  });
  $("deshacer").addEventListener("click", () => { respuestas.pop(); pintar(); });
  $("descargar").addEventListener("click", () => {
    const archivo = new Blob([JSON.stringify({ version: 1, tipo: "evaluacion_avatar_manual",
      respuestas, resumen: resumen(respuestas) }, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(archivo);
    const enlace = document.createElement("a");
    enlace.href = url;
    enlace.download = `avatar_${respuestas[0].alias}_${new Date().toISOString().slice(0, 10)}.json`;
    enlace.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    descargadas = respuestas.length;
  });
  window.addEventListener("beforeunload", (evento) => {
    if (respuestas.length !== descargadas) evento.preventDefault();
  });
}
