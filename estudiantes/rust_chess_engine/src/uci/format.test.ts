import { describe, expect, it } from "vitest";
import { loadFen, startPosition } from "../rules/index.ts";
import { evalFraction, formatCount, formatPv, formatScore, whiteScore } from "./format.ts";

it("shows scores from White's point of view", () => {
  expect(whiteScore({ kind: "cp", value: 35 }, "w")).toEqual({ kind: "cp", value: 35 });
  expect(whiteScore({ kind: "cp", value: 35 }, "b")).toEqual({ kind: "cp", value: -35 });
  expect(whiteScore({ kind: "mate", value: 3, bound: "lower" }, "b")).toEqual({ kind: "mate", value: -3, bound: "lower" });
});

it("formats scores", () => {
  expect(formatScore({ kind: "cp", value: 31 })).toBe("+0.31");
  expect(formatScore({ kind: "cp", value: -120 })).toBe("-1.20");
  expect(formatScore({ kind: "cp", value: 0 })).toBe("0.00");
  expect(formatScore({ kind: "mate", value: 3 })).toBe("M3");
  expect(formatScore({ kind: "mate", value: -2 })).toBe("-M2");
  expect(formatScore({ kind: "cp", value: 50, bound: "lower" })).toBe("≥+0.50");
  expect(formatScore({ kind: "cp", value: 50, bound: "upper" })).toBe("≤+0.50");
});

it("maps scores to the eval bar", () => {
  expect(evalFraction({ kind: "cp", value: 0 })).toBe(0.5);
  expect(evalFraction({ kind: "cp", value: 200 })).toBeGreaterThan(0.6);
  expect(evalFraction({ kind: "cp", value: -200 })).toBeLessThan(0.4);
  expect(evalFraction({ kind: "cp", value: 99_999 })).toBeLessThanOrEqual(0.97);
  expect(evalFraction({ kind: "mate", value: 2 })).toBe(1);
  expect(evalFraction({ kind: "mate", value: -2 })).toBe(0);
});

it("abbreviates node counts", () => {
  expect(formatCount(999)).toBe("999");
  expect(formatCount(1500)).toBe("1.5k");
  expect(formatCount(4_865_609)).toBe("4.87M");
  expect(formatCount(2_500_000_000)).toBe("2.50G");
});

describe("formatPv", () => {
  it("numbers the moves and plays them out", () => {
    expect(formatPv(startPosition(), ["e2e4", "e7e5", "g1f3"])).toEqual({ moves: ["1.e2-e4", "e7-e5", "2.Ng1-f3"], illegal: null });
  });
  it("starts with an ellipsis when Black is to move", () => {
    const pos = loadFen("rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1");
    expect(formatPv(pos, ["e7e5", "g1f3"]).moves).toEqual(["1...e7-e5", "2.Ng1-f3"]);
  });
  it("stops at the first illegal move and reports it", () => {
    expect(formatPv(startPosition(), ["e2e4", "e2e4", "g1f3"])).toEqual({ moves: ["1.e2-e4"], illegal: "e2e4" });
  });
  it("copes with an empty line", () => {
    expect(formatPv(startPosition(), [])).toEqual({ moves: [], illegal: null });
  });
});
