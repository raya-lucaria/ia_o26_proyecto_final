// Tests the UCI client against the real mock engine, running as a child process.
import { mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { afterEach, describe, expect, it } from "vitest";
import { comparePerft, rowsDiffer } from "../debug/perft.ts";
import { divide, loadFen, makeMove, parseUciMove, startPosition } from "../rules/index.ts";
import { CancelledError, EngineError, TimeoutError, UciEngine } from "./engine.ts";
import type { Bridge, EngineEvent } from "./bridge.ts";
import type { LogDir } from "./engine.ts";
import type { Info } from "./protocol.ts";
import { bestMoveOf } from "./protocol.ts";
import { MOCK_ENGINE, NodeBridge } from "./testing.ts";

const bridge = new NodeBridge();
afterEach(() => bridge.killAll());

let counter = 0;
/** A started engine plus everything its hooks reported. */
async function started(options: Record<string, string> = {}) {
  const seen = { log: [] as [LogDir, string][], infos: [] as Info[], exits: [] as (number | null)[] };
  const engine = new UciEngine(`mock-${counter++}`, bridge, {
    onLog: (dir, text) => seen.log.push([dir, text]),
    onInfo: (info) => seen.infos.push(info),
    onExit: (code) => seen.exits.push(code),
  });
  await engine.start(MOCK_ENGINE);
  for (const [name, value] of Object.entries({ Delay: "30", ...options })) await engine.setOption(name, value);
  await engine.ready();
  return { engine, seen };
}

const START = "position startpos";

describe("handshake", () => {
  it("reads id and options", async () => {
    const { engine, seen } = await started();
    expect(engine.name).toBe("MockEngine");
    expect(engine.author).toContain("chess frontend");
    expect(engine.options.map((o) => o.name)).toEqual(
      ["Delay", "Seed", "Style", "Misbehave", "MisbehaveAfter", "PerftBug", "Debug Log", "Label", "Clear Hash"]);
    expect(engine.options.find((o) => o.name === "Misbehave")?.vars).toContain("illegal");
    expect(engine.alive).toBe(true);
    expect(seen.log).toContainEqual(["tx", "uci"]);
    expect(seen.log).toContainEqual(["rx", "uciok"]);
    expect(seen.log).toContainEqual(["tx", "isready"]);
    expect(seen.log).toContainEqual(["rx", "readyok"]);
  });

  it("times out when the engine never says uciok", async () => {
    const engine = new UciEngine("cat", bridge);
    await expect(engine.start("/bin/cat", 300)).rejects.toBeInstanceOf(TimeoutError);
  });

  it("fails clearly when the program cannot start", async () => {
    const engine = new UciEngine("missing", bridge);
    await expect(engine.start("/no/such/engine")).rejects.toBeInstanceOf(EngineError);
    expect(engine.alive).toBe(false);
  });

  it("sends setoption and rejects line breaks", async () => {
    const { engine, seen } = await started();
    await engine.setOption("Debug Log", "true");
    expect(seen.log).toContainEqual(["tx", "setoption name Debug Log value true"]);
    await engine.setOption("Clear Hash");
    expect(seen.log).toContainEqual(["tx", "setoption name Clear Hash"]);
    await expect(engine.setOption("Label", "x\nquit")).rejects.toBeInstanceOf(EngineError);
  });
});

describe("search", () => {
  it("returns a legal move and reports info while thinking", async () => {
    const { engine, seen } = await started({ Seed: "5" });
    const line = await engine.search(`${START} moves e2e4`, "go depth 3", 5000);
    const move = bestMoveOf(line);
    const start = startPosition();
    const afterE4 = makeMove(start, parseUciMove(start, "e2e4")!);
    expect(parseUciMove(afterE4, move)).not.toBeNull(); // a legal reply for Black
    expect(seen.infos.length).toBeGreaterThan(0);
    expect(seen.infos.at(-1)).toMatchObject({ depth: 3, score: { kind: "cp" }, multipv: 1 });
    expect(seen.infos.at(-1)?.pv?.[0]).toBe(move);
  });

  it("is repeatable with a seed", async () => {
    const a = await started({ Seed: "9" });
    const b = await started({ Seed: "9" });
    expect(await a.engine.search(START, "go movetime 50", 5000)).toBe(await b.engine.search(START, "go movetime 50", 5000));
  });

  it("cancel() stops an infinite search promptly", async () => {
    const { engine } = await started();
    const pending = engine.search(START, "go infinite", 10_000);
    await new Promise((r) => setTimeout(r, 150));
    const t0 = Date.now();
    engine.cancel();
    expect(await pending).toMatch(/^bestmove /);
    expect(Date.now() - t0).toBeLessThan(1000);
  });

  it("waits for a cancelled search before starting the next one", async () => {
    const { engine } = await started();
    const first = engine.search(START, "go infinite", 10_000);
    await new Promise((r) => setTimeout(r, 100));
    engine.cancel();
    const second = engine.search(`${START} moves e2e4`, "go movetime 50", 5000);
    const [a, b] = await Promise.all([first, second]);
    expect(a).toMatch(/^bestmove /);
    expect(b).toMatch(/^bestmove /);
  });

  it("returns an illegal move as plain text, for the caller to catch", async () => {
    const { engine } = await started({ Misbehave: "illegal" });
    const move = bestMoveOf(await engine.search(START, "go movetime 50", 5000));
    expect(parseUciMove(startPosition(), move)).toBeNull();
  });

  it("returns 0000 for a null move", async () => {
    const { engine } = await started({ Misbehave: "nullmove" });
    expect(bestMoveOf(await engine.search(START, "go movetime 50", 5000))).toBe("0000");
  });

  it("answers normally until MisbehaveAfter searches have passed", async () => {
    const { engine } = await started({ Misbehave: "nullmove", MisbehaveAfter: "1" });
    expect(bestMoveOf(await engine.search(START, "go movetime 20", 5000))).not.toBe("0000");
    expect(bestMoveOf(await engine.search(START, "go movetime 20", 5000))).toBe("0000");
  });
});

describe("perft", () => {
  const KIWIPETE = "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1";

  it("collects the per-move counts and total from `go perft`", async () => {
    const { engine } = await started();
    const out = await engine.perft(KIWIPETE, 2, 20_000);
    expect(out.total).toBe(2039);
    expect(out.moves).toHaveLength(48);
    expect(out.moves.reduce((sum, [, n]) => sum + n, 0)).toBe(2039);
    expect(out.moves).toEqual(divide(loadFen(KIWIPETE), 2));
  });

  it("matches our own divide, and a buggy engine shows up as a difference", async () => {
    const fen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";
    const ours = divide(loadFen(fen), 3);
    const good = await (await started()).engine.perft(fen, 3, 20_000);
    expect(good.moves).toEqual(ours);
    expect(good.total).toBe(8902);

    const buggy = await (await started({ PerftBug: "true" })).engine.perft(fen, 3, 20_000);
    expect(buggy.moves).toHaveLength(ours.length - 1);
    const diff = comparePerft(ours, buggy.moves).filter(rowsDiffer);
    expect(diff.map((r) => r.move)).toEqual([ours[0][0], ours[1][0]]); // the dropped move and the miscounted one
    expect(diff[0].theirs).toBeNull();
    expect(diff[1].theirs).toBe(ours[1][1] + 1);
  });

  it("times out if the engine never prints a total", async () => {
    const { engine } = await started({ Misbehave: "hang" });
    await engine.search(START, "go movetime 10", 100, 100).catch(() => {}); // hang the engine first
    await expect(engine.perft(KIWIPETE, 1, 300)).rejects.toBeInstanceOf(EngineError);
  });
});

describe("failures", () => {
  it("reports a crash during search", async () => {
    const { engine, seen } = await started({ Misbehave: "crash" });
    await expect(engine.search(START, "go movetime 50", 5000)).rejects.toThrow(/exited \(code 1\)/);
    expect(engine.alive).toBe(false);
    expect(seen.exits).toEqual([1]);
    await expect(engine.search(START, "go movetime 50", 5000)).rejects.toBeInstanceOf(EngineError);
  });

  it("gives up on an engine that hangs, after trying stop", async () => {
    const { engine, seen } = await started({ Misbehave: "hang" });
    const t0 = Date.now();
    await expect(engine.search(START, "go movetime 50", 200, 200)).rejects.toBeInstanceOf(TimeoutError);
    expect(Date.now() - t0).toBeGreaterThanOrEqual(400);
    expect(seen.log).toContainEqual(["tx", "stop"]);
  });
});

describe("quitting", () => {
  it("quit() ends the process without calling onExit", async () => {
    const { engine, seen } = await started();
    await engine.quit();
    expect(engine.alive).toBe(false);
    expect(seen.exits).toEqual([]);
    expect(seen.log).toContainEqual(["sys", "exited (code 0)"]);
  });

  it("quit() kills an engine that ignores it", async () => {
    const dir = mkdtempSync(join(tmpdir(), "stubborn-"));
    const script = join(dir, "stubborn.sh"); // answers the handshake, then never quits
    writeFileSync(script, '#!/bin/sh\nwhile read l; do case "$l" in uci) echo uciok;; isready) echo readyok;; esac; done\n', { mode: 0o755 });
    const engine = new UciEngine("stubborn", bridge);
    await engine.start(script);
    const t0 = Date.now();
    await engine.quit();
    expect(engine.alive).toBe(false);
    expect(Date.now() - t0).toBeGreaterThanOrEqual(450); // waited its grace period first
    rmSync(dir, { recursive: true });
  });

  it("kill() ends the process at once", async () => {
    const { engine } = await started();
    engine.kill();
    await new Promise((r) => setTimeout(r, 200));
    expect(engine.alive).toBe(false);
  });
});

/** A bridge whose `position` command only goes through when the test says so (a slow IPC call). */
class SlowPositionBridge implements Bridge {
  sent: string[] = [];
  holdPosition = true;
  private onEvent: (e: EngineEvent) => void = () => {};
  private release: (() => void) | null = null;
  async start(_id: string, _path: string, onEvent: (e: EngineEvent) => void) { this.onEvent = onEvent; }
  async send(_id: string, line: string) {
    this.sent.push(line);
    const reply = (text: string) => setTimeout(() => this.onEvent({ kind: "line", text }), 1);
    if (line === "uci") reply("uciok");
    if (line === "isready") reply("readyok");
    if (line.startsWith("position") && this.holdPosition) await new Promise<void>((r) => { this.release = r; });
    if (line.startsWith("go")) reply("bestmove e2e4");
    if (line === "stop") reply("bestmove e2e4");
  }
  async stop() {}
  letPositionThrough() { this.release?.(); }
}

describe("cancel before go", () => {
  it("never sends go (or a useless stop) when cancelled while position is still being sent", async () => {
    const slow = new SlowPositionBridge();
    const engine = new UciEngine("slow", slow);
    await engine.start("/fake");
    const search = engine.search(START, "go movetime 1000", 5_000);
    await new Promise((r) => setTimeout(r, 5));
    engine.cancel(); // `position` has not finished sending yet
    slow.letPositionThrough();
    await expect(search).rejects.toBeInstanceOf(CancelledError);
    expect(slow.sent).not.toContain("go movetime 1000");
    expect(slow.sent).not.toContain("stop");

    slow.holdPosition = false; // the next search runs normally
    await expect(engine.search(START, "go movetime 50", 5_000)).resolves.toBe("bestmove e2e4");
    expect(slow.sent.filter((l) => l.startsWith("go"))).toEqual(["go movetime 50"]);
  });
});
