import { describe, expect, it } from "vitest";
import { loadFen, makeMove, parseUciMove, startPosition } from "../rules/index.ts";
import { ANSWER_GRACE_MS, DEPTH_SAFETY_MS, answerTimeoutMs, goCommand } from "./limit.ts";
import { bestMoveOf, parseInfo, parseOption, positionCommand } from "./protocol.ts";

describe("parseInfo", () => {
  it("reads a typical search line", () => {
    expect(parseInfo("info depth 12 seldepth 18 multipv 1 score cp -34 nodes 1234567 nps 1500000 hashfull 12 time 823 pv e2e4 e7e5 g1f3")).toEqual({
      depth: 12, seldepth: 18, multipv: 1, score: { kind: "cp", value: -34 }, nodes: 1234567, nps: 1500000,
      hashfull: 12, time: 823, pv: ["e2e4", "e7e5", "g1f3"],
    });
  });
  it("reads mate scores and bounds", () => {
    expect(parseInfo("info depth 5 score mate -3 pv a1a2").score).toEqual({ kind: "mate", value: -3 });
    expect(parseInfo("info depth 5 score cp 20 lowerbound nodes 10")).toMatchObject({ score: { kind: "cp", value: 20, bound: "lower" }, nodes: 10 });
    expect(parseInfo("info score cp 7 upperbound").score?.bound).toBe("upper");
  });
  it("keeps `info string` text whole and ignores words inside it", () => {
    expect(parseInfo("info string NNUE depth 5 loaded")).toEqual({ string: "NNUE depth 5 loaded" });
  });
  it("skips fields it does not know", () => {
    expect(parseInfo("info currmove e2e4 currmovenumber 1 depth 3")).toEqual({ depth: 3 });
    expect(parseInfo("info")).toEqual({});
  });
});

describe("parseOption", () => {
  it("reads spin, check, combo, string and button options", () => {
    expect(parseOption("option name Hash type spin default 16 min 1 max 33554432")).toEqual(
      { name: "Hash", type: "spin", default: "16", min: 1, max: 33554432, vars: [] });
    expect(parseOption("option name Ponder type check default false")).toMatchObject({ type: "check", default: "false" });
    expect(parseOption("option name Style type combo default Normal var Solid var Normal var Very Risky")).toMatchObject(
      { type: "combo", default: "Normal", vars: ["Solid", "Normal", "Very Risky"] });
    expect(parseOption("option name Clear Hash type button")).toMatchObject({ name: "Clear Hash", type: "button", default: "" });
  });
  it("allows spaces in names and default values", () => {
    expect(parseOption("option name Debug Log File type string default <empty>")).toMatchObject(
      { name: "Debug Log File", default: "<empty>" });
    expect(parseOption("option name Book File type string default my book.bin")).toMatchObject({ default: "my book.bin" });
  });
  it("rejects lines it cannot use", () => {
    expect(parseOption("option name X type weird")).toBeNull();
    expect(parseOption("option type spin")).toBeNull();
  });
});

it("bestMoveOf", () => {
  expect(bestMoveOf("bestmove e2e4")).toBe("e2e4");
  expect(bestMoveOf("bestmove e2e4 ponder e7e5")).toBe("e2e4");
  expect(bestMoveOf("bestmove (none)")).toBe("(none)");
  expect(bestMoveOf("bestmove")).toBe("");
});

describe("positionCommand", () => {
  it("uses startpos for the standard start", () => {
    const start = startPosition();
    expect(positionCommand(start, [])).toBe("position startpos");
    const e4 = parseUciMove(start, "e2e4")!;
    const e5 = parseUciMove(makeMove(start, e4), "e7e5")!;
    expect(positionCommand(start, [e4, e5])).toBe("position startpos moves e2e4 e7e5");
  });
  it("uses the FEN for any other start", () => {
    const start = loadFen("4k3/8/8/8/8/8/4P3/4K3 w - - 0 1");
    expect(positionCommand(start, [parseUciMove(start, "e2e4")!])).toBe("position fen 4k3/8/8/8/8/8/4P3/4K3 w - - 0 1 moves e2e4");
  });
});

describe("think limits", () => {
  it("builds go commands", () => {
    expect(goCommand({ kind: "movetime", ms: 500 })).toBe("go movetime 500");
    expect(goCommand({ kind: "depth", depth: 9 })).toBe("go depth 9");
    expect(goCommand({ kind: "clock", baseMs: 60000, incMs: 2000 }, { w: 59000.4, b: 0 })).toBe("go wtime 59000 btime 1 winc 2000 binc 2000");
    // an opponent without a clock is reported as having a day left
    expect(goCommand({ kind: "clock", baseMs: 60000, incMs: 0 }, { w: 1000, b: Infinity })).toBe("go wtime 1000 btime 86400000 winc 0 binc 0");
  });
  it("gives each limit a sensible answer timeout", () => {
    expect(answerTimeoutMs({ kind: "movetime", ms: 500 }, undefined, "w")).toBe(500 + ANSWER_GRACE_MS);
    expect(answerTimeoutMs({ kind: "depth", depth: 9 }, undefined, "w")).toBe(DEPTH_SAFETY_MS);
    expect(answerTimeoutMs({ kind: "clock", baseMs: 1, incMs: 0 }, { w: 1000, b: 2000 }, "b")).toBe(2000 + ANSWER_GRACE_MS);
  });
});
