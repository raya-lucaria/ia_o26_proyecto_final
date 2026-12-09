// Corre herramientas/simulacion_vivo.html en Chrome sin cabeza y guarda lo que detectó la
// página. Dos modos (src/lsm/palabras/simulacion_vivo.py explica cuándo sirve cada uno):
// - cuadros: cada foto del índice pasa por la página exactamente una vez;
// - camara: la cámara falsa de Chrome lee video_x{repetir}.mjpeg en tiempo real y la página
//   se salta los cuadros que no alcanza a procesar, como con una cámara de verdad.
// Sin dependencias: servidor estático de node y el protocolo de depuración por WebSocket.
//
// Uso (desde estudiantes/lsm_manos):
//   node herramientas/simulacion_vivo.mjs uaemex-07 cuadros --recortes anterior [--fotos N]
//   node herramientas/simulacion_vivo.mjs uaemex-07 camara --repetir 2 --recortes actual [--fotos N]

import { spawn } from "node:child_process";
import { createReadStream, existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { createServer } from "node:http";
import { tmpdir } from "node:os";
import { extname, join, normalize, resolve } from "node:path";
import { parseArgs } from "node:util";

const CHROME = process.env.CHROME ?? "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const RAIZ = resolve(".");
const TIPOS = { ".html": "text/html", ".js": "text/javascript", ".mjs": "text/javascript", ".json": "application/json",
  ".css": "text/css", ".task": "application/octet-stream" };
const PEDAZO = 4_000_000; // caracteres por llamada al leer el resultado
const espera = (ms) => new Promise((listo) => setTimeout(listo, ms));

function servidorEstatico() {
  const servidor = createServer((pedido, respuesta) => {
    const ruta = normalize(join(RAIZ, decodeURIComponent(new URL(pedido.url, "http://x").pathname)));
    if (!ruta.startsWith(RAIZ) || !existsSync(ruta)) {
      respuesta.writeHead(404).end();
      return;
    }
    respuesta.writeHead(200, { "Content-Type": TIPOS[extname(ruta)] ?? "application/octet-stream" });
    createReadStream(ruta).pipe(respuesta);
  });
  return new Promise((listo) => servidor.listen(0, "127.0.0.1", () => listo(servidor)));
}

function abrirChrome(mjpeg, perfil) {
  const camara = mjpeg ? ["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream",
    `--use-file-for-fake-video-capture=${mjpeg}`] : [];
  const chrome = spawn(CHROME, [
    "--headless=new", "--remote-debugging-port=0", `--user-data-dir=${perfil}`, "--no-first-run",
    "--no-default-browser-check", ...camara, "--autoplay-policy=no-user-gesture-required",
    // Sin esto Chrome frena requestAnimationFrame en pestañas que no se ven.
    "--disable-background-timer-throttling", "--disable-renderer-backgrounding",
    "--disable-backgrounding-occluded-windows", "about:blank",
  ], { stdio: ["ignore", "ignore", "pipe"] });
  const puerto = new Promise((listo, falla) => {
    let texto = "";
    chrome.stderr.on("data", (d) => {
      texto += d;
      const m = texto.match(/DevTools listening on ws:\/\/[^:]+:(\d+)\//);
      if (m) listo(Number(m[1]));
    });
    chrome.on("exit", () => falla(new Error(`Chrome se cerró:\n${texto}`)));
  });
  return { chrome, puerto };
}

async function conectar(puerto) {
  const paginas = await (await fetch(`http://127.0.0.1:${puerto}/json/list`)).json();
  const ws = new WebSocket(paginas.find((p) => p.type === "page").webSocketDebuggerUrl);
  await new Promise((listo) => ws.addEventListener("open", listo, { once: true }));
  let siguiente = 0;
  const pendientes = new Map();
  ws.addEventListener("message", ({ data }) => {
    const m = JSON.parse(data);
    if (pendientes.has(m.id)) pendientes.get(m.id)(m);
  });
  const evaluar = (expresion) => new Promise((listo, falla) => {
    const id = ++siguiente;
    pendientes.set(id, (m) => (m.error || m.result.exceptionDetails ? falla(new Error(JSON.stringify(m))) : listo(m.result.result.value)));
    ws.send(JSON.stringify({ id, method: "Runtime.evaluate", params: { expression: expresion, returnByValue: true } }));
  });
  return { ws, evaluar };
}

/** URL de la página, archivo de la cámara falsa (o null), segundos máximos y nombre de la salida. */
function plan(carpeta, modo, repetir, fotos, recortes) {
  const indice = JSON.parse(readFileSync(join(carpeta, "indice.json"), "utf8"));
  const n = Math.min(fotos ?? Infinity, indice.fotos.length);
  const comun = { modelo: `../${carpeta}/palabras.json`, modo, fotos: n, recortes };
  if (modo === "cuadros") {
    return { parametros: { ...comun, indice: `../${carpeta}/indice.json` }, mjpeg: null, segundos: n + 300,
      salida: `vivo_cuadros_${recortes}.json` };
  }
  const duracion = (n * repetir) / 30;
  return { parametros: { ...comun, duracion, fotos_por_segundo: 30 / repetir },
    mjpeg: resolve(carpeta, `video_x${repetir}.mjpeg`), segundos: 2 * duracion + 300,
    salida: `vivo_camara_x${repetir}_${recortes}.json` };
}

async function simular(persona, modo, repetir, fotos, recortes) {
  const carpeta = join("datos/simulacion_vivo", persona);
  const { parametros, mjpeg, segundos, salida } = plan(carpeta, modo, repetir, fotos, recortes);
  const servidor = await servidorEstatico();
  const perfil = mkdtempSync(join(tmpdir(), "simulacion_vivo-"));
  const { chrome, puerto } = abrirChrome(mjpeg, perfil);
  // Si a este proceso lo matan, que no quede un Chrome huérfano.
  for (const senal of ["SIGINT", "SIGTERM"]) process.once(senal, () => { chrome.kill("SIGKILL"); process.exit(1); });
  try {
    const { ws, evaluar } = await conectar(await puerto);
    const url = `http://127.0.0.1:${servidor.address().port}/herramientas/simulacion_vivo.html?${new URLSearchParams(parametros)}`;
    await evaluar(`location.href = ${JSON.stringify(url)}`);
    const limite = Date.now() + segundos * 1000;
    let fase = "";
    while (fase !== "terminado") {
      if (Date.now() > limite) throw new Error(`se acabó el tiempo en la fase «${fase}»`);
      await espera(2000);
      const e = await evaluar("window.simulacion && [simulacion.fase, simulacion.error, simulacion.senas.length]").catch(() => null);
      if (!e) continue;
      if (e[0] === "error") throw new Error(e[1]);
      if (e[0] !== fase || e[0] === "corriendo") process.stdout.write(`\r${persona}: ${e[0]}, ${e[2]} señas `);
      fase = e[0];
    }
    const largo = await evaluar("(window.__resultado = JSON.stringify(simulacion)).length");
    let texto = "";
    for (let i = 0; i < largo; i += PEDAZO) texto += await evaluar(`__resultado.slice(${i}, ${i + PEDAZO})`);
    writeFileSync(join(carpeta, salida), texto);
    console.log(`\nescrito ${join(carpeta, salida)} (${(largo / 1e6).toFixed(1)} MB)`);
    ws.close();
  } finally {
    chrome.kill("SIGTERM");
    await espera(1000);
    if (chrome.exitCode === null) chrome.kill("SIGKILL");
    servidor.close();
    rmSync(perfil, { recursive: true, force: true });
  }
}

const { positionals: [persona, modo], values } = parseArgs({ allowPositionals: true,
  options: { repetir: { type: "string", default: "2" }, fotos: { type: "string" },
    recortes: { type: "string", default: "actual" } } });
if (!["cuadros", "camara"].includes(modo)) throw new Error("modo: cuadros o camara");
if (!["anterior", "actual"].includes(values.recortes)) throw new Error("recortes: anterior o actual");
await simular(persona, modo, Number(values.repetir), values.fotos && Number(values.fotos), values.recortes);
