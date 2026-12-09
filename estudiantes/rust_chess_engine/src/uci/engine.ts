import type { Bridge, EngineEvent } from "./bridge.ts";
import { isPerftTotal, parseInfo, parseOption, parsePerftOutput } from "./protocol.ts";
import type { Info, PerftOutput, UciOption } from "./protocol.ts";

export type LogDir = "tx" | "rx" | "err" | "sys";

export interface EngineHooks {
  onLog?(dir: LogDir, text: string): void;
  onInfo?(info: Info): void;
  /** The process ended although we did not ask it to quit (a crash). */
  onExit?(code: number | null): void;
}

export class EngineError extends Error {}
export class TimeoutError extends EngineError {}
/** A search was cancelled before its `go` was sent, so no `bestmove` will come. */
export class CancelledError extends EngineError {}

let engineCount = 0;
/** A process id that has never been used before, e.g. "white#3". Never reuse an id after quit/kill. */
export const newEngineId = (label: string) => `${label}#${++engineCount}`;

export const HANDSHAKE_TIMEOUT_MS = 10_000;
/** A deep perft can take a while; wait this long for the total before giving up. */
export const PERFT_TIMEOUT_MS = 120_000;
/** After a late `bestmove` deadline we send `stop` and wait this long once more. */
export const STOP_GRACE_MS = 2_000;
const QUIT_GRACE_MS = 500;

interface Waiter {
  test(line: string): boolean;
  resolve(line: string): void;
  reject(error: Error): void;
  timer: ReturnType<typeof setTimeout>;
}

/**
 * One UCI engine process, spoken to through a Bridge. Every wait has a timeout and fails
 * if the process dies. Process ids must be unique (never reuse one after quit/kill).
 */
export class UciEngine {
  readonly id: string;
  name = "";
  author = "";
  options: UciOption[] = [];
  /** False once the process has exited (or before it started). */
  alive = false;

  private readonly bridge: Bridge;
  private readonly hooks: EngineHooks;
  private readonly waiters = new Set<Waiter>();
  private searching: Promise<unknown> | null = null;
  /** The current search's `go` has been sent (so `stop` means something to the engine). */
  private goSent = false;
  /** cancel() was called before `go` went out: do not send it. */
  private cancelBeforeGo = false;
  private quitting = false;
  private markExited!: () => void;
  private readonly exited = new Promise<void>((resolve) => { this.markExited = resolve; });

  constructor(id: string, bridge: Bridge, hooks: EngineHooks = {}) {
    this.id = id;
    this.bridge = bridge;
    this.hooks = hooks;
  }

  /** Start the process and do the handshake: `uci` → `uciok`, then `isready` → `readyok`. */
  async start(path: string, timeoutMs = HANDSHAKE_TIMEOUT_MS) {
    this.hooks.onLog?.("sys", `starting ${path}`);
    this.options = [];
    this.alive = true; // events can arrive before start() resolves
    try {
      await this.bridge.start(this.id, path, (e) => this.onEvent(e));
    } catch (e) {
      this.alive = false;
      throw new EngineError(String(e));
    }
    await this.request(["uci"], (l) => l === "uciok", timeoutMs, "uciok");
    await this.ready(timeoutMs);
  }

  async ready(timeoutMs = HANDSHAKE_TIMEOUT_MS) {
    await this.request(["isready"], (l) => l === "readyok", timeoutMs, "readyok");
  }

  async newGame() {
    await this.sendAll("ucinewgame");
    await this.ready();
  }

  async setOption(name: string, value?: string) {
    if (/[\r\n]/.test(name + (value ?? ""))) throw new EngineError("option names and values cannot contain line breaks");
    await this.sendAll(`setoption name ${name}${value === undefined ? "" : ` value ${value}`}`);
  }

  /**
   * Send `position` and `go`, and resolve with the engine's raw `bestmove` line. If no answer comes within
   * `timeoutMs` we send `stop` and wait `stopGraceMs` more; then it rejects with a TimeoutError.
   */
  async search(position: string, go: string, timeoutMs: number, stopGraceMs = STOP_GRACE_MS): Promise<string> {
    while (this.searching) await this.searching.catch(() => {}); // a cancelled search must finish first
    const run = this.runSearch(position, go, timeoutMs, stopGraceMs);
    this.searching = run;
    try {
      return await run;
    } finally {
      if (this.searching === run) this.searching = null;
    }
  }

  /** Run `go perft <depth>` on `fen` and return the per-move counts and total the engine printed. */
  async perft(fen: string, depth: number, timeoutMs = PERFT_TIMEOUT_MS): Promise<PerftOutput> {
    const lines: string[] = [];
    const collect = (line: string) => { lines.push(line); return isPerftTotal(line); };
    await this.request([`position fen ${fen}`, `go perft ${depth}`], collect, timeoutMs, "perft total");
    return parsePerftOutput(lines);
  }

  /**
   * Ask a running search to stop now. Its `bestmove` still arrives and settles the pending search(). If `go` has not
   * been sent yet, it never is: a `stop` sent before `go` would be ignored and the engine would then search in full.
   */
  cancel() {
    if (!this.searching) return;
    if (this.goSent) this.sendAll("stop").catch(() => {});
    else this.cancelBeforeGo = true;
  }

  /** `quit`, then kill the process if it has not left within a moment. Resolves once it is gone. */
  async quit() {
    if (!this.alive) return;
    this.quitting = true;
    await this.sendAll("quit").catch(() => {});
    if (await this.exitsWithin(QUIT_GRACE_MS)) return;
    await this.bridge.stop(this.id).catch(() => {});
    await this.exitsWithin(QUIT_GRACE_MS);
  }

  private async exitsWithin(ms: number): Promise<boolean> {
    let timer: ReturnType<typeof setTimeout> | undefined;
    const timeout = new Promise<false>((resolve) => { timer = setTimeout(() => resolve(false), ms); });
    const result = await Promise.race([this.exited.then(() => true as const), timeout]);
    clearTimeout(timer);
    return result;
  }

  /** Kill the process immediately. */
  kill() {
    this.quitting = true;
    this.bridge.stop(this.id).catch(() => {});
  }

  private async runSearch(position: string, go: string, timeoutMs: number, stopGraceMs: number): Promise<string> {
    const isBestMove = (line: string) => line.startsWith("bestmove");
    this.goSent = false;
    this.cancelBeforeGo = false;
    const reply = this.waitFor(isBestMove, timeoutMs, "bestmove");
    reply.promise.catch(() => {}); // reported below
    try {
      await this.sendAll(position);
      if (this.cancelBeforeGo) {
        this.hooks.onLog?.("sys", "search cancelled before go: not sending it");
        reply.abandon(new CancelledError("search cancelled before go"));
        return await reply.promise;
      }
      this.goSent = true;
      await this.sendAll(go);
      return await reply.promise;
    } catch (e) {
      if (!(e instanceof TimeoutError)) throw e;
      this.hooks.onLog?.("sys", `no bestmove within ${timeoutMs} ms: sending stop`);
      return await this.request(["stop"], isBestMove, stopGraceMs, "bestmove after stop");
    } finally {
      this.goSent = false;
      this.cancelBeforeGo = false;
    }
  }

  /** Send `commands` and wait for the line that answers them. The wait starts BEFORE sending, so a fast reply is not missed. */
  private async request(commands: string[], test: (line: string) => boolean, timeoutMs: number, what: string) {
    const reply = this.expect(test, timeoutMs, what);
    reply.catch(() => {}); // reported by whoever awaits the result
    await this.sendAll(...commands);
    return reply;
  }

  private expect(test: (line: string) => boolean, timeoutMs: number, what: string): Promise<string> {
    return this.waitFor(test, timeoutMs, what).promise;
  }

  /** Wait for a line, with a way to stop waiting early (`abandon` rejects the promise with `error`). */
  private waitFor(test: (line: string) => boolean, timeoutMs: number, what: string) {
    let waiter: Waiter | undefined;
    const promise = new Promise<string>((resolve, reject) => {
      if (!this.alive) return reject(new EngineError("engine is not running"));
      const w: Waiter = {
        test,
        resolve,
        reject,
        timer: setTimeout(() => {
          this.waiters.delete(w);
          reject(new TimeoutError(`no ${what} within ${timeoutMs} ms`));
        }, timeoutMs),
      };
      waiter = w;
      this.waiters.add(w);
    });
    const abandon = (error: Error) => {
      if (!waiter || !this.waiters.has(waiter)) return;
      clearTimeout(waiter.timer);
      this.waiters.delete(waiter);
      waiter.reject(error);
    };
    return { promise, abandon };
  }

  private async sendAll(...lines: string[]) {
    try {
      for (const line of lines) {
        if (!this.alive) throw new EngineError("engine is not running");
        this.hooks.onLog?.("tx", line);
        await this.bridge.send(this.id, line).catch((e) => { throw new EngineError(String(e)); });
      }
    } catch (e) {
      this.failWaiters(e as Error); // nobody should keep waiting for a reply that cannot come
      throw e;
    }
  }

  private failWaiters(error: Error) {
    for (const waiter of this.waiters) {
      clearTimeout(waiter.timer);
      waiter.reject(error);
    }
    this.waiters.clear();
  }

  private onEvent(e: EngineEvent) {
    if (e.kind === "line") return this.onLine(e.text);
    if (e.kind === "stderr") return this.hooks.onLog?.("err", e.text);
    this.alive = false;
    this.hooks.onLog?.("sys", `exited (code ${e.code ?? "none"})`);
    this.failWaiters(new EngineError(`engine exited (code ${e.code ?? "none"})`));
    this.markExited();
    if (!this.quitting) this.hooks.onExit?.(e.code);
  }

  private onLine(raw: string) {
    this.hooks.onLog?.("rx", raw);
    const line = raw.trim();
    if (line.startsWith("id name ")) this.name = line.slice(8);
    else if (line.startsWith("id author ")) this.author = line.slice(10);
    else if (line.startsWith("option ")) {
      const option = parseOption(line);
      if (option) this.options.push(option);
    } else if (line.startsWith("info ")) this.hooks.onInfo?.(parseInfo(line));
    for (const waiter of this.waiters) {
      if (!waiter.test(line)) continue;
      clearTimeout(waiter.timer);
      this.waiters.delete(waiter);
      waiter.resolve(line);
      break;
    }
  }
}
