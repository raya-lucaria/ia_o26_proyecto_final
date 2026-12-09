// Probabilidades del modelo de la página (web/gru.js) para señas ya cortadas, sin navegador.
// Lo usa src/lsm/palabras/simulacion_vivo.py para separar qué parte de la diferencia entre
// la página en vivo y Python viene de los puntos, del corte de las señas o del modelo.
//
// Entrada (JSON): { senas: [{ aspecto, dominante, respaldo, cuadros | extracciones }] }
// (ver probabilidades_sena.js). Salida: una lista de probabilidades por seña.
//
// Uso: node herramientas/evaluar_senas.mjs palabras.json entrada.json salida.json

import { readFileSync, writeFileSync } from "node:fs";
import { descompactar } from "../web/gru.js";
import { probabilidadesDeSena } from "./probabilidades_sena.js";

const [rutaModelo, rutaEntrada, rutaSalida] = process.argv.slice(2);
const modelo = descompactar(JSON.parse(readFileSync(rutaModelo, "utf8")));
const { senas } = JSON.parse(readFileSync(rutaEntrada, "utf8"));
writeFileSync(rutaSalida, JSON.stringify(senas.map((s) => probabilidadesDeSena(modelo, s))));
