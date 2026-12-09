// N18, Parte 8: web/preparar_worker.js corriendo en un hilo de node (worker_threads), como el Web Worker de la página:
// los mensajes se copian igual (el mismo algoritmo de copia estructurada). Lo usa tests/web/segundo_plano.test.mjs con
// WorkerNodo (abajo), que se porta como el Worker del navegador.
import { isMainThread, parentPort, Worker } from "node:worker_threads";

if (!isMainThread) {
  const { atenderPedidos } = await import("../../web/preparar_worker.js");
  const atender = atenderPedidos((m) => parentPort.postMessage(m));
  parentPort.on("message", atender);
}

/** Un Worker como el del navegador (onmessage, onerror, postMessage, terminate) sobre worker_threads. */
export class WorkerNodo {
  constructor() {
    this.hilo = new Worker(new URL(import.meta.url));
    this.hilo.on("message", (data) => this.onmessage?.({ data }));
    this.hilo.on("error", (error) => this.onerror?.({ message: error.message, preventDefault() {} }));
    this.hilo.on("messageerror", (error) => this.onmessageerror?.(error));
  }

  postMessage(mensaje) {
    this.hilo.postMessage(mensaje);
  }

  terminate() {
    this.hilo.terminate();
  }
}
