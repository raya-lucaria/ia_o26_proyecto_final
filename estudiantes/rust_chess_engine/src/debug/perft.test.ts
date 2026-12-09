import { describe, expect, it } from "vitest";
import { isPerftTotal, parsePerftOutput } from "../uci/protocol.ts";
import { comparePerft, rowsDiffer } from "./perft.ts";

describe("parsePerftOutput", () => {
  it("reads Stockfish-style output", () => {
    const out = parsePerftOutput(["a2a3: 1", "a2a4: 1", "e7e8q: 3", "", "Nodes searched: 5", ""]);
    expect(out).toEqual({ moves: [["a2a3", 1], ["a2a4", 1], ["e7e8q", 3]], total: 5 });
  });
  it("reads other common shapes", () => {
    expect(parsePerftOutput(["e2e4 20", "d2d4 20", "nodes 40"])).toEqual({ moves: [["e2e4", 20], ["d2d4", 20]], total: 40 });
    expect(parsePerftOutput(["Total nodes: 7", "e2e4:7"])).toEqual({ moves: [["e2e4", 7]], total: 7 });
  });
  it("ignores everything else, and reports a missing total as null", () => {
    expect(parsePerftOutput(["info string hello", "readyok", "e2e4: 1"])).toEqual({ moves: [["e2e4", 1]], total: null });
  });
  it("recognises the total line", () => {
    expect(isPerftTotal("Nodes searched: 20")).toBe(true);
    expect(isPerftTotal("  nodes searched : 20  ")).toBe(true);
    expect(isPerftTotal("e2e4: 20")).toBe(false);
    expect(isPerftTotal("info nodes 20")).toBe(false);
  });
});

describe("comparePerft", () => {
  it("lines up moves and spots differences", () => {
    const rows = comparePerft([["e2e4", 20], ["d2d4", 20], ["a2a3", 20]], [["d2d4", 20], ["e2e4", 19], ["h2h4", 20]]);
    expect(rows).toEqual([
      { move: "a2a3", ours: 20, theirs: null },
      { move: "d2d4", ours: 20, theirs: 20 },
      { move: "e2e4", ours: 20, theirs: 19 },
      { move: "h2h4", ours: null, theirs: 20 },
    ]);
    expect(rows.filter(rowsDiffer).map((r) => r.move)).toEqual(["a2a3", "e2e4", "h2h4"]);
  });
  it("is empty for empty input", () => expect(comparePerft([], [])).toEqual([]));
});
