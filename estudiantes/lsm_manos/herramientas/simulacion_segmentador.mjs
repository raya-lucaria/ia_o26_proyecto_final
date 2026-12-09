// Diagnóstico de cortes sobre puntos ya extraídos. Entrada JSON por stdin desde
// simulacion_segmentador.py; solo recibe las personas 01–06.
import fs from "node:fs";
import { Segmentador } from "../web/segmentador.js";

const clips = JSON.parse(fs.readFileSync(0, "utf8"));
const marco = { centro: [0, 0], escala: 1 };
const MARGEN_REPOSO = 15; // igual que simulacion_vivo.py

function medir(regla, clipsEvaluados = clips) {
  let detectadas = 0;
  let eventosExtra = 0;
  const errores = [];
  const porPersona = {};
  for (const { persona, alturas } of clipsEvaluados) {
    const segmentador = new Segmentador(regla);
    const cuadros = [...Array(MARGEN_REPOSO).fill(alturas[0]), ...alturas,
      ...Array(MARGEN_REPOSO).fill(alturas.at(-1))];
    const eventos = [];
    for (let i = 0; i < cuadros.length; i++) {
      const manos = cuadros[i].map((y) => y === null ? null : [[0, y, 0]]);
      const evento = segmentador.agregar({ manos, i }, marco);
      if (evento) eventos.push(evento);
    }
    const validos = eventos.filter((e) => e.some((f) => f.i >= MARGEN_REPOSO &&
      f.i < MARGEN_REPOSO + alturas.length));
    const detectada = validos.length > 0;
    detectadas += Number(detectada);
    eventosExtra += Math.max(0, eventos.length - 1);
    const grupo = porPersona[persona] ??= { senas: 0, cortadas: 0 };
    grupo.senas++;
    grupo.cortadas += Number(detectada);
    if (detectada) {
      const e = validos[0];
      errores.push(Math.abs(e[0].i - MARGEN_REPOSO) +
        Math.abs(e.at(-1).i - (MARGEN_REPOSO + alturas.length - 1)));
    }
  }
  errores.sort((a, b) => a - b);
  return { senas: clipsEvaluados.length, cortadas: detectadas, cobertura: detectadas / clipsEvaluados.length,
    eventos_extra: eventosExtra, error_mediano_de_bordes_en_cuadros: errores[Math.floor(errores.length / 2)],
    por_persona: porPersona };
}

const seleccion = clips.filter(({ persona }) => ["01", "02", "03", "04"].includes(persona));
const validacion = clips.filter(({ persona }) => ["05", "06"].includes(persona));
const reglas = [
  { nombre: "actual", regla: { subirEnUnCuadro: 0.3 } },
  { nombre: "dos_fuertes", regla: { subirEnUnCuadro: 0.3, cuadrosFuertes: 2 } },
  { nombre: "subida_menos_alta", regla: { subirEnUnCuadro: 0.5 } },
  { nombre: "dos_fuertes_y_menos_alta", regla: { subirEnUnCuadro: 0.5, cuadrosFuertes: 2 } },
];
const candidatas = reglas.map(({ nombre, regla }) => ({ nombre, regla,
  seleccion: medir(regla, seleccion), validacion: medir(regla, validacion) }));
const elegida = [...candidatas].sort((a, b) =>
  (b.seleccion.cobertura - 0.15 * b.seleccion.eventos_extra / b.seleccion.senas) -
  (a.seleccion.cobertura - 0.15 * a.seleccion.eventos_extra / a.seleccion.senas))[0];
const anterior = medir({ subirEnUnCuadro: -Infinity });
const nuevo = medir(elegida.regla);
console.log(JSON.stringify({
  protocolo: "Puntos UAEMex; 01–04 para elegir, 05–06 para comprobación exploratoria (05–06 ya se usaron antes); 15 copias de reposo; marco de hombros fijo. No incluye MediaPipe en Chrome ni la red.",
  criterio: "maximizar cobertura - 0.15 × eventos extra / señas en 01–04; las mismas reglas se comparan sin reajuste en 05–06.",
  regla_seleccionada: elegida.nombre, candidatas, regla: elegida.regla, anterior, nuevo,
}));
