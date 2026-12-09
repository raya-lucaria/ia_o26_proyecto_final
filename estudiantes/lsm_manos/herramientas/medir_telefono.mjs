// N18, Parte 8: mide la página del avatar (web/voz.html) en Chrome sin ventana, como en un teléfono lento: la CPU
// frenada con el protocolo de depuración (Emulation.setCPUThrottlingRate). Chrome no deja frenar así un worker («Operation
// is only supported for pages»): para medir con el worker frenado, se sirve una copia de web/ preparada con
// herramientas/frenar_worker.mjs. En tres
// momentos (cargar la página, decir una frase con glosas que aún no están preparadas y darle «Repetir») mide:
//   - la tarea más larga del hilo principal y cuántas pasan de 50 ms (del registro de Chrome: RunTask);
//   - los cuadros perdidos (requestAnimationFrame que no llegó a 60 por segundo);
//   - el tiempo hasta que empieza la primera seña (desde «Señar» hasta el primer cuadro con la glosa resaltada);
//   - las pausas a media frase: cuántas veces, ya empezada la frase, el avatar se quedó quieto esperando al worker
//     (la página dice «Preparando las señas…») y cuánto tiempo en total.
//
// Uso (desde estudiantes/lsm_manos, con la página servida, p. ej. python3 -m http.server en una carpeta con web/ y
// modelos/animaciones.json):
//   node herramientas/medir_telefono.mjs http://127.0.0.1:8765/web/voz.html [--frenos 1,4,6] [--frase "…"] [--salida x.json]
//     [--escribir]  (la frase se escribe en la caja letra por letra, 150 ms cada una, y luego «Señar»: así la página puede
//                    ir pidiendo sus glosas; sin esto se pone de golpe, el peor caso)
// Se pueden dar varias páginas (p. ej. antes y ahora): se miden alternadas.
import { spawn } from "node:child_process";
import { mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const CHROME = process.env.CHROME ?? "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const args = process.argv.slice(2);
const opcion = (nombre, porOmision) => {
  const i = args.indexOf(nombre);
  if (i < 0) return porOmision;
  const [valor] = args.splice(i, 2).slice(1);
  return valor;
};
const frenos = opcion("--frenos", "1,4,6").split(",").map(Number);
const frase = opcion("--frase", "deporte construir ayudar brazo");
const salida = opcion("--salida", null);
const vueltas = Number(opcion("--vueltas", "1"));
const escribir = args.includes("--escribir");
if (escribir) args.splice(args.indexOf("--escribir"), 1);
const paginas = args;
if (!paginas.length) throw new Error("falta la dirección de voz.html");

const espera = (ms) => new Promise((r) => setTimeout(r, ms));

// ---------- Chrome y el protocolo de depuración ----------

async function abrirChrome() {
  const perfil = mkdtempSync(join(tmpdir(), "medir-telefono-"));
  const puerto = 9400 + Math.floor(Math.random() * 400);
  const proceso = spawn(CHROME, ["--headless=new", `--remote-debugging-port=${puerto}`, `--user-data-dir=${perfil}`, "--no-first-run", "--no-default-browser-check",
    "--window-size=1280,900", "--autoplay-policy=no-user-gesture-required", "about:blank"], { stdio: "ignore" });
  let version = null;
  for (let i = 0; i < 100 && !version; i++) {
    await espera(100);
    version = await fetch(`http://127.0.0.1:${puerto}/json/version`).then((r) => r.json()).catch(() => null);
  }
  if (!version) throw new Error("Chrome no abrió el puerto de depuración");
  const ws = new WebSocket(version.webSocketDebuggerUrl);
  await new Promise((r, e) => { ws.addEventListener("open", r, { once: true }); ws.addEventListener("error", e, { once: true }); });
  let id = 0;
  const pendientes = new Map();
  const oyentes = new Set();
  ws.addEventListener("message", (e) => {
    const m = JSON.parse(e.data);
    if (m.id && pendientes.has(m.id)) {
      const { resolver, rechazar } = pendientes.get(m.id);
      pendientes.delete(m.id);
      if (m.error) rechazar(new Error(`${m.error.message} (${m.error.code})`));
      else resolver(m.result);
      return;
    }
    for (const f of oyentes) f(m);
  });
  const enviar = (method, params = {}, sessionId = undefined) => new Promise((resolver, rechazar) => {
    const i = ++id;
    pendientes.set(i, { resolver, rechazar });
    ws.send(JSON.stringify({ id: i, method, params, ...(sessionId ? { sessionId } : {}) }));
  });
  return {
    enviar,
    oir: (f) => { oyentes.add(f); return () => oyentes.delete(f); },
    cerrar: async () => { ws.close(); proceso.kill(); await espera(300); rmSync(perfil, { recursive: true, force: true }); },
  };
}

// Lo que se inyecta en la página antes de que cargue: los cuadros que de verdad se dibujan (requestAnimationFrame).
const GRABADORA = `
window.__cuadros = [];
const __rafCuadro = (t) => { window.__cuadros.push(t); requestAnimationFrame(__rafCuadro); };
requestAnimationFrame(__rafCuadro);
`;

/** Del registro de Chrome: las tareas del hilo principal de la página (RunTask de nivel superior), en ms. */
function tareasPrincipales(eventos) {
  const nombres = new Map();
  for (const e of eventos) if (e.ph === "M" && e.name === "thread_name") nombres.set(`${e.pid}:${e.tid}`, e.args.name);
  // el renderer de la página: el CrRendererMain con más tiempo en tareas
  const porHilo = new Map();
  for (const e of eventos) {
    if (e.ph !== "X" || !(e.name === "RunTask" || e.name === "ThreadControllerImpl::RunTask")) continue;
    const clave = `${e.pid}:${e.tid}`;
    if (!porHilo.has(clave)) porHilo.set(clave, []);
    porHilo.get(clave).push(e);
  }
  const hilos = [...porHilo.entries()].map(([clave, lista]) => ({ clave, nombre: nombres.get(clave) ?? "?", lista, total: lista.reduce((s, e) => s + (e.dur ?? 0), 0) }));
  const principal = hilos.filter((h) => h.nombre === "CrRendererMain").sort((a, b) => b.total - a.total)[0];
  const worker = hilos.filter((h) => /Worker/.test(h.nombre) && h.clave.split(":")[0] === principal?.clave.split(":")[0]).sort((a, b) => b.total - a.total)[0];
  const deNivelSuperior = (lista) => {
    const orden = [...lista].sort((a, b) => a.ts - b.ts || b.dur - a.dur);
    const salida = [];
    let fin = -Infinity;
    for (const e of orden) {
      if (e.ts < fin) continue; // anidada en otra
      salida.push(e);
      fin = e.ts + (e.dur ?? 0);
    }
    return salida;
  };
  const tareas = principal ? deNivelSuperior(principal.lista).map((e) => (e.dur ?? 0) / 1000) : [];
  return {
    larga: tareas.length ? Math.max(...tareas) : 0,
    mas50: tareas.filter((d) => d > 50).length,
    tiempoMas50: tareas.filter((d) => d > 50).reduce((s, d) => s + d, 0),
    worker: worker ? deNivelSuperior(worker.lista).reduce((s, e) => s + (e.dur ?? 0) / 1000, 0) : 0,
  };
}

/** Cuadros perdidos entre t0 y t1 (ms de la página): los que faltan para 60 por segundo. */
function cuadrosPerdidos(cuadros, t0, t1) {
  const dentro = cuadros.filter((t) => t >= t0 && t <= t1);
  if (dentro.length < 2) return { perdidos: null, peorHueco: null };
  let perdidos = 0;
  let peor = 0;
  for (let i = 1; i < dentro.length; i++) {
    const hueco = dentro[i] - dentro[i - 1];
    peor = Math.max(peor, hueco);
    perdidos += Math.max(0, Math.round(hueco / (1000 / 60)) - 1);
  }
  let donde = 0;
  for (let i = 1; i < dentro.length; i++) if (dentro[i] - dentro[i - 1] === peor) donde = dentro[i - 1] - t0;
  return { perdidos, peorHueco: peor, peorEn: donde, dibujados: dentro.length };
}

async function medirPagina(cdp, url, freno) {
  const { targetId } = await cdp.enviar("Target.createTarget", { url: "about:blank" });
  const { sessionId } = await cdp.enviar("Target.attachToTarget", { targetId, flatten: true });
  const en = (method, params = {}) => cdp.enviar(method, params, sessionId);
  const avisos = [];
  const workers = [];
  const dejarDeOir = cdp.oir((m) => {
    if (m.method === "Runtime.exceptionThrown" && m.sessionId === sessionId) avisos.push(m.params.exceptionDetails?.exception?.description ?? m.params.exceptionDetails?.text);
    if (m.method === "Runtime.consoleAPICalled" && m.sessionId === sessionId && ["error", "warning"].includes(m.params.type)) avisos.push(m.params.args.map((a) => a.value ?? a.description).join(" "));
    if (m.method === "Target.attachedToTarget" && m.sessionId === sessionId) {
      const s = m.params.sessionId;
      // el worker también se frena (si Chrome lo permite) y luego arranca
      cdp.enviar("Emulation.setCPUThrottlingRate", { rate: freno }, s).then(() => workers.push({ tipo: m.params.targetInfo.type, frenado: true }))
        .catch((e) => workers.push({ tipo: m.params.targetInfo.type, frenado: false, error: e.message }))
        .finally(() => cdp.enviar("Runtime.runIfWaitingForDebugger", {}, s).catch(() => {}));
    }
  });
  await en("Page.enable");
  await en("Runtime.enable");
  await en("Page.bringToFront");
  await en("Emulation.setFocusEmulationEnabled", { enabled: true });
  await en("Target.setAutoAttach", { autoAttach: true, waitForDebuggerOnStart: true, flatten: true });
  await en("Emulation.setCPUThrottlingRate", { rate: freno });
  await en("Page.addScriptToEvaluateOnNewDocument", { source: GRABADORA });
  const evaluar = async (expression) => (await en("Runtime.evaluate", { expression, returnByValue: true, awaitPromise: true })).result.value;

  async function conRegistro(accion) {
    const eventos = [];
    const quitar = cdp.oir((m) => { if (m.method === "Tracing.dataCollected") eventos.push(...m.params.value); });
    await cdp.enviar("Tracing.start", { traceConfig: { includedCategories: ["devtools.timeline", "disabled-by-default-devtools.timeline", "toplevel", "__metadata"] }, transferMode: "ReportEvents" });
    const resultado = await accion();
    const completo = new Promise((r) => { const q = cdp.oir((m) => { if (m.method === "Tracing.tracingComplete") { q(); r(); } }); });
    await cdp.enviar("Tracing.end");
    await completo;
    quitar();
    return { ...resultado, ...tareasPrincipales(eventos) };
  }
  const esperarTexto = async (prueba, limite = 300000) => {
    const t0 = Date.now();
    for (;;) {
      const texto = await evaluar("document.getElementById('estado')?.textContent ?? ''");
      if (prueba(texto)) return texto;
      if (/^Error/.test(texto)) throw new Error(texto);
      if (Date.now() - t0 > limite) throw new Error(`se acabó el tiempo esperando; estado: ${texto}`);
      await espera(150);
    }
  };

  const carga = await conRegistro(async () => {
    const t0 = Date.now();
    await en("Page.navigate", { url });
    await esperarTexto((t) => t.startsWith("Listo:"));
    const listo = Date.now() - t0;
    await espera(1500);
    const [inicio, fin, cuadros] = await evaluar("[0, performance.now(), window.__cuadros]");
    return { listo, ...cuadrosPerdidos(cuadros, inicio + 0, fin) };
  });

  // Decir la frase y darle «Repetir»: desde que se pide hasta que termina.
  const reproducir = (como, antes = null) => conRegistro(async () => {
    if (antes) await antes();
    const t0 = await evaluar(`(() => {
      window.__inicio = null;
      window.__estados = [];
      const estado = document.getElementById('estado');
      new MutationObserver(() => window.__estados.push([performance.now(), estado.textContent])).observe(estado, { childList: true, characterData: true, subtree: true });
      const primera = () => document.querySelector('#glosas li.actual');
      const obs = new MutationObserver(() => {
        if (window.__inicio === null && primera()) { window.__inicio = -1; requestAnimationFrame((t) => { window.__inicio = t; }); obs.disconnect(); }
      });
      obs.observe(document.getElementById('glosas'), { subtree: true, attributes: true, childList: true });
      const t = performance.now();
      ${como}
      return t;
    })()`);
    await espera(300);
    await esperarTexto((t) => t.startsWith("Listo."));
    const [t1, inicio, cuadros, estados] = await evaluar("[performance.now(), window.__inicio, window.__cuadros, window.__estados]");
    // pausas a media frase: de «Preparando las señas…» al siguiente cambio, después de la primera seña
    const pausas = [];
    estados.forEach(([t, texto], i) => {
      if (texto.startsWith("Preparando") && inicio > 0 && t > inicio) pausas.push((estados[i + 1]?.[0] ?? t1) - t);
    });
    return { primeraSena: inicio > 0 ? inicio - t0 : null, duracion: t1 - t0, pausas: pausas.length, tiempoPausas: pausas.reduce((a, b) => a + b, 0),
      ...cuadrosPerdidos(cuadros, t0, t1) };
  });
  const teclear = async () => {
    await evaluar("(() => { const caja = document.getElementById('texto'); caja.value = ''; caja.focus(); return true; })()");
    for (const letra of frase) {
      await en("Input.insertText", { text: letra });
      await espera(150);
    }
    await espera(300);
  };
  const enFrase = escribir
    ? await reproducir("document.getElementById('formulario').requestSubmit();", teclear)
    : await reproducir(`document.getElementById('texto').value = ${JSON.stringify(frase)}; document.getElementById('formulario').requestSubmit();`);
  await espera(500);
  const repetir = await reproducir("document.getElementById('repetir').click();");
  dejarDeOir();
  await cdp.enviar("Target.closeTarget", { targetId });
  return { url, freno, escribir, carga, frase: enFrase, repetir, workers, avisos: avisos.slice(0, 5) };
}

const cdp = await abrirChrome();
const resultados = [];
try {
  for (let v = 0; v < vueltas; v++) {
    for (const freno of frenos) {
      for (const url of paginas) {
        const r = await medirPagina(cdp, url, freno);
        resultados.push(r);
        const f = (x) => (x === null || x === undefined ? "—" : Math.round(x));
        console.log(`${url} · CPU ${freno}×`);
        for (const fase of ["carga", "frase", "repetir"]) {
          const m = r[fase];
          console.log(`  ${fase.padEnd(8)} tarea más larga ${f(m.larga)} ms, de más de 50 ms: ${m.mas50} (${f(m.tiempoMas50)} ms), cuadros perdidos ${f(m.perdidos)} de ${f((m.perdidos ?? 0) + (m.dibujados ?? 0))} (peor hueco ${f(m.peorHueco)} ms a los ${f(m.peorEn)} ms)`
            + (m.primeraSena !== undefined ? `, primera seña a los ${f(m.primeraSena)} ms, dura ${f(m.duracion)} ms, pausas a media frase ${m.pausas} (${f(m.tiempoPausas)} ms)` : `, lista a los ${f(m.listo)} ms`)
            + (m.worker ? `, worker ocupado ${f(m.worker)} ms` : ""));
        }
        if (r.workers.length) console.log("  workers:", JSON.stringify(r.workers));
        if (r.avisos.length) console.log("  avisos:", r.avisos.join(" | ").slice(0, 400));
      }
    }
  }
} finally {
  await cdp.cerrar();
}
if (salida) writeFileSync(salida, `${JSON.stringify(resultados, null, 1)}\n`);
