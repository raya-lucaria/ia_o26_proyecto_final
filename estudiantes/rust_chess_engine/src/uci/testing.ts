// Test support: a Bridge made of Node child processes, so the UCI client can be tested against
// real engines (the mock engine) without Tauri. Not used by the app itself.
import { spawn } from "node:child_process";
import type { ChildProcess } from "node:child_process";
import { createInterface } from "node:readline";
import type { Bridge, EngineEvent } from "./bridge.ts";

export const MOCK_ENGINE = new URL("../../mock-engine/mock-engine.ts", import.meta.url).pathname;

export class NodeBridge implements Bridge {
  private readonly procs = new Map<string, ChildProcess>();

  async start(id: string, path: string, onEvent: (e: EngineEvent) => void) {
    const child = spawn(path, [], { stdio: ["pipe", "pipe", "pipe"] });
    await new Promise<void>((resolve, reject) => {
      child.once("spawn", resolve);
      child.once("error", reject);
    });
    this.procs.set(id, child);
    createInterface({ input: child.stdout! }).on("line", (text) => onEvent({ kind: "line", text }));
    createInterface({ input: child.stderr! }).on("line", (text) => onEvent({ kind: "stderr", text }));
    child.once("close", (code) => {
      this.procs.delete(id);
      onEvent({ kind: "exit", code });
    });
  }

  send(id: string, line: string) {
    const child = this.procs.get(id);
    if (!child) return Promise.reject(new Error(`engine '${id}' is not running`));
    return new Promise<void>((resolve, reject) => child.stdin!.write(line + "\n", (e) => (e ? reject(e) : resolve())));
  }

  async stop(id: string) {
    this.procs.get(id)?.kill("SIGKILL");
  }

  /** Kill everything still running (call from afterEach). */
  killAll() {
    for (const child of this.procs.values()) child.kill("SIGKILL");
  }
}
