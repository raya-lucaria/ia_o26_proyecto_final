import { describe, expect, it } from "vitest";
import {
  getStatus, insufficientMaterial, legalMoves, loadFen, makeMove, moveToUci, parseFen, parseUciMove,
  START_FEN, startPosition, toFen,
} from "./index.ts";
import type { Position } from "./index.ts";

const ucis = (pos: Position) => legalMoves(pos).map(moveToUci).sort();
/** Play a list of UCI moves from `pos`, returning every position reached (including `pos`). */
function play(pos: Position, moves: string): Position[] {
  const history = [pos];
  for (const text of moves.split(" ").filter(Boolean)) {
    const m = parseUciMove(history.at(-1)!, text);
    if (!m) throw new Error(`illegal move ${text}`);
    history.push(makeMove(history.at(-1)!, m));
  }
  return history;
}

describe("FEN", () => {
  it("round-trips", () => {
    for (const fen of [START_FEN, "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 3 17",
      "rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq e6 0 2"]) {
      expect(toFen(parseFen(fen))).toBe(fen);
    }
  });
  it("accepts missing counters and normalises castling order", () => {
    expect(toFen(parseFen("4k2r/8/8/8/8/8/8/R3K3 w qQ -"))).toBe("4k2r/8/8/8/8/8/8/R3K3 w Qq - 0 1");
  });
  it("rejects bad syntax", () => {
    for (const bad of ["", "8/8/8/8/8/8/8 w - - 0 1", "9/8/8/8/8/8/8/8 w - - 0 1", "8/8/8/8/8/8/8/8 x - - 0 1",
      "4k3/8/8/8/8/8/8/4K3 w KK - 0 1", "4k3/8/8/8/8/8/8/4K3 w - e4 0 1"]) {
      expect(() => parseFen(bad), bad).toThrow();
    }
  });
  it("rejects illegal positions", () => {
    for (const bad of [
      "4k3/8/8/8/8/8/8/8 w - - 0 1", // no white king
      "4k3/8/8/8/8/8/8/3KK3 w - - 0 1", // two white kings
      "4k2P/8/8/8/8/8/8/4K3 w - - 0 1", // pawn on the last rank
      "4k3/8/8/8/8/8/8/R3K3 w k - 0 1", // castling right without rook
      "4k3/8/8/8/4R3/8/8/4K3 w - - 0 1", // side not to move is in check
      "4k3/8/8/8/8/8/8/4K3 w - e6 0 1", // en passant with no pawn
    ]) {
      expect(() => loadFen(bad), bad).toThrow();
    }
  });
});

describe("move generation", () => {
  it("has 20 moves at the start", () => expect(legalMoves(startPosition())).toHaveLength(20));

  it("generates all four promotions", () => {
    expect(ucis(loadFen("k7/7P/8/8/8/8/8/K7 w - - 0 1")).filter((m) => m.startsWith("h7"))).toEqual(
      ["h7h8b", "h7h8n", "h7h8q", "h7h8r"]);
  });

  it("castles both ways and moves the rook", () => {
    const pos = loadFen("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1");
    expect(ucis(pos)).toEqual(expect.arrayContaining(["e1g1", "e1c1"]));
    expect(toFen(makeMove(pos, parseUciMove(pos, "e1g1")!))).toBe("r3k2r/8/8/8/8/8/8/R4RK1 b kq - 1 1");
    expect(toFen(makeMove(pos, parseUciMove(pos, "e1c1")!))).toBe("r3k2r/8/8/8/8/8/8/2KR3R b kq - 1 1");
  });

  it("forbids castling out of, through, or into check, and without the right", () => {
    expect(ucis(loadFen("r3k2r/8/8/8/8/8/8/R3K2R w - - 0 1"))).not.toContain("e1g1");
    expect(ucis(loadFen("4k3/8/8/8/8/5r2/8/R3K2R w KQ - 0 1"))).not.toContain("e1g1"); // f1 attacked
    expect(ucis(loadFen("4k3/8/8/8/8/6r1/8/R3K2R w KQ - 0 1"))).not.toContain("e1g1"); // g1 attacked
    expect(ucis(loadFen("4k3/8/8/8/8/4r3/8/R3K2R w KQ - 0 1"))).not.toContain("e1c1"); // in check
    expect(ucis(loadFen("4k3/8/8/8/8/1r6/8/R3K2R w KQ - 0 1"))).toContain("e1c1"); // b1 attacked is fine
  });

  it("loses castling rights when the rook moves or is captured", () => {
    const pos = loadFen("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1");
    expect(toFen(makeMove(pos, parseUciMove(pos, "h1h8")!)).split(" ")[2]).toBe("Qq");
  });

  it("handles en passant, including the horizontal pin", () => {
    const pos = play(startPosition(), "e2e4 a7a6 e4e5 d7d5").at(-1)!;
    expect(ucis(pos)).toContain("e5d6");
    const after = makeMove(pos, parseUciMove(pos, "e5d6")!);
    expect(toFen(after)).toBe("rnbqkbnr/1pp1pppp/p2P4/8/8/8/PPPP1PPP/RNBQKBNR b KQkq - 0 3");
    expect(ucis(loadFen("8/8/8/KPp4r/8/8/8/7k w - c6 0 1"))).not.toContain("b5c6");
  });

  it("only allows moves that resolve a check", () => {
    // Rook on e2 checks the king: capture it or step off the rook's lines; d2/f2 stay attacked.
    expect(ucis(loadFen("4k3/8/8/8/8/8/4r3/4K3 w - - 0 1"))).toEqual(["e1d1", "e1e2", "e1f1"]);
    expect(ucis(loadFen("4k3/8/8/8/8/8/8/r3K2R w K - 0 1")).filter((m) => m.startsWith("h1"))).toEqual([]);
  });

  it("parseUciMove rejects illegal text", () => {
    const pos = startPosition();
    for (const bad of ["e2e5", "e7e5", "0000", "e2e4q", "zz", ""]) expect(parseUciMove(pos, bad), bad).toBeNull();
  });
});

describe("game status", () => {
  it("detects checkmate (fool's mate)", () => {
    const h = play(startPosition(), "f2f3 e7e5 g2g4 d8h4");
    expect(getStatus(h)).toEqual({ kind: "checkmate", winner: "b" });
  });
  it("reports check", () => {
    expect(getStatus(play(startPosition(), "e2e4 f7f5 d1h5"))).toEqual({ kind: "ongoing", check: true });
  });
  it("detects stalemate", () => {
    expect(getStatus([loadFen("7k/5Q2/6K1/8/8/8/8/8 b - - 0 1")])).toEqual({ kind: "draw", reason: "stalemate" });
  });
  it("detects threefold repetition", () => {
    const h = play(startPosition(), "g1f3 g8f6 f3g1 f6g8 g1f3 g8f6 f3g1");
    expect(getStatus(h)).toEqual({ kind: "ongoing", check: false });
    h.push(...play(h.at(-1)!, "f6g8").slice(1));
    expect(getStatus(h)).toEqual({ kind: "draw", reason: "threefold repetition" });
  });
  it("does not repeat across a change of castling rights", () => {
    const h = play(loadFen("r3k3/8/8/8/8/8/8/R3K3 w Qq - 0 1"), "a1b1 a8b8 b1a1 b8a8 a1b1 a8b8 b1a1 b8a8");
    expect(getStatus(h).kind).toBe("ongoing"); // rights are gone, so the start position never recurs
  });
  it("applies the fifty-move rule", () => {
    expect(getStatus([loadFen("4k3/8/8/8/8/8/R7/4K3 w - - 99 80")]).kind).toBe("ongoing");
    expect(getStatus([loadFen("4k3/8/8/8/8/8/R7/4K3 w - - 100 80")])).toEqual({ kind: "draw", reason: "fifty-move rule" });
  });
  it("prefers checkmate over the fifty-move rule", () => {
    expect(getStatus([loadFen("R6k/6pp/8/8/8/8/8/4K3 b - - 100 80")]).kind).toBe("checkmate");
  });
  it("detects insufficient material", () => {
    const dead = ["8/8/4k3/8/8/3K4/8/8 w - - 0 1", "8/8/4k3/8/8/3KN3/8/8 w - - 0 1", "8/8/4k3/8/8/3KB3/8/8 w - - 0 1",
      "8/8/4kb2/8/8/3KB3/8/8 w - - 0 1"]; // last: bishops on the same colour
    const alive = ["8/8/4k3/8/8/3KP3/8/8 w - - 0 1", "8/8/4k3/8/8/3KR3/8/8 w - - 0 1",
      "8/8/4kb2/8/8/3K1B2/8/8 w - - 0 1", "8/8/4kn2/8/8/3KN3/8/8 w - - 0 1"]; // opposite bishops; KN v KN
    for (const f of dead) expect(insufficientMaterial(parseFen(f)), f).toBe(true);
    for (const f of alive) expect(insufficientMaterial(parseFen(f)), f).toBe(false);
  });
});
