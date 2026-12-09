// Registro manual de resultados de la demo. No lee video ni envía datos a un servidor.
const normalizar = (valor) => valor.trim().toUpperCase().replace(/\s+/g, "-");

export function intento(valores) {
  const alias = valores.alias.trim();
  const esperada = normalizar(valores.esperada);
  const noSe = Boolean(valores.noSe);
  const predicha = noSe ? null : normalizar(valores.predicha);
  const opciones = valores.opciones.split(",").map(normalizar).filter(Boolean).slice(0, 3);
  if (!/^[a-zA-Z0-9_-]+$/.test(alias)) throw new Error("Usa un alias sin espacios ni nombre real.");
  if (!esperada) throw new Error("Escribe la glosa esperada.");
  if (!noSe && !predicha) throw new Error("Escribe la predicción o marca «no sé».");
  const latencia = valores.latencia === "" ? null : Number(valores.latencia);
  if (latencia !== null && (!Number.isFinite(latencia) || latencia < 0)) throw new Error("La latencia debe ser positiva.");
  const sha = (valores.modeloSha ?? "").trim().toLowerCase();
  const umbralTexto = (valores.modeloUmbral ?? "").trim();
  const umbral = umbralTexto === "" ? null : Number(umbralTexto);
  let modelo = null;
  if (sha || umbralTexto !== "") {
    if (!/^[0-9a-f]{64}$/.test(sha) || umbral === null || !Number.isFinite(umbral) || umbral < 0 || umbral > 1) {
      throw new Error("Para identificar el modelo, escribe su SHA-256 completo y el umbral efectivo entre 0 y 1.");
    }
    modelo = { sha256: sha, umbral_efectivo: umbral };
  }
  return { alias, fase: valores.fase, esperada, predicha, noSe, opciones,
    modelo, adaptacionPrevia: valores.adaptacionPrevia === "si" ? true : valores.adaptacionPrevia === "no" ? false : null,
    registradoUtc: new Date().toISOString(),
    luz: valores.luz, encuadre: valores.encuadre, latenciaMs: latencia,
    nota: valores.nota.trim(), top1: predicha === esperada,
    top3: predicha === esperada || opciones.includes(esperada) };
}

export function resumen(registros) {
  const n = registros.length;
  return { intentos: n, top1: n ? registros.filter((r) => r.top1).length / n : null,
    top3: n ? registros.filter((r) => r.top3).length / n : null,
    noSe: n ? registros.filter((r) => r.noSe).length / n : null };
}

if (typeof document !== "undefined") {
  const $ = (id) => document.getElementById(id);
  const registros = [];
  let descargados = 0;
  function pintar() {
    const r = resumen(registros);
    $("estado").textContent = r.intentos
      ? `${r.intentos} intentos · top-1 ${(100 * r.top1).toFixed(1)} % · top-3 ${(100 * r.top3).toFixed(1)} % · «no sé» ${(100 * r.noSe).toFixed(1)} %`
      : "Aún no hay intentos registrados.";
    $("filas").replaceChildren(...registros.map((dato, i) => {
      const fila = document.createElement("tr");
      for (const valor of [i + 1, dato.fase, dato.esperada, dato.predicha ?? "no sé", dato.top1 ? "sí" : "no"]) {
        const celda = document.createElement("td");
        celda.textContent = valor;
        fila.append(celda);
      }
      return fila;
    }));
    $("descargar").disabled = !r.intentos;
    $("deshacer").disabled = !r.intentos;
  }
  $("registro").addEventListener("submit", (evento) => {
    evento.preventDefault();
    try {
      registros.push(intento({
        alias: $("alias").value, fase: $("fase").value, luz: $("luz").value,
        encuadre: $("encuadre").value, esperada: $("esperada").value,
        predicha: $("predicha").value, noSe: $("no-se").checked,
        opciones: $("opciones").value, latencia: $("latencia").value, nota: $("nota").value,
        modeloSha: $("modelo-sha").value, modeloUmbral: $("modelo-umbral").value,
        adaptacionPrevia: $("adaptacion-previa").value,
      }));
      $("esperada").value = "";
      $("predicha").value = "";
      $("no-se").checked = false;
      $("opciones").value = "";
      $("latencia").value = "";
      $("nota").value = "";
      pintar();
      $("esperada").focus();
    } catch (error) {
      $("estado").textContent = error.message;
    }
  });
  $("deshacer").addEventListener("click", () => { registros.pop(); pintar(); });
  $("descargar").addEventListener("click", () => {
    const archivo = new Blob([JSON.stringify({ version: 1, tipo: "evaluacion_en_vivo_manual",
      registros, resumen: resumen(registros) }, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(archivo);
    const enlace = document.createElement("a");
    enlace.href = url;
    enlace.download = `evaluacion_${registros[0].alias}_${new Date().toISOString().slice(0, 10)}.json`;
    enlace.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    descargados = registros.length;
  });
  window.addEventListener("beforeunload", (evento) => {
    if (registros.length === descargados) return;
    evento.preventDefault();
  });
}
