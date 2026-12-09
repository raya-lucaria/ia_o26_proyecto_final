import { describe, expect, it } from "vitest";
import { legalMoves, makeMove, moveToUci, parseUciMove, squareFromName, startPosition, toFen, validatePosition } from "../rules/index.ts";
import type { Position } from "../rules/index.ts";
import { emptyPosition, place, toggleCastling } from "./editor.ts";
import { premoveCandidates } from "./premove.ts";

const at = (name: string) => squareFromName(name)!;

describe("editing a position", () => {
  it("places, replaces, toggles and erases pieces", () => {
    let pos = place(emptyPosition(), "K", at("e1"));
    expect(toFen(pos)).toBe("8/8/8/8/8/8/8/4K3 w - - 0 1");
    pos = place(pos, "q", at("e1")); // replaces
    expect(pos.board[at("e1")]).toBe("q");
    pos = place(pos, "q", at("e1")); // the same piece again removes it
    expect(pos.board[at("e1")]).toBeNull();
    pos = place(place(pos, "P", at("a2")), "erase", at("a2"));
    expect(pos.board.every((p) => p === null)).toBe(true);
  });

  it("does not change the position it was given", () => {
    const before = startPosition();
    const copy = toFen(before);
    place(before, "erase", at("e2"));
    expect(toFen(before)).toBe(copy);
  });

  it("toggles castling rights in KQkq order", () => {
    let pos = toggleCastling(startPosition(), "K");
    expect(pos.castling).toBe("Qkq");
    pos = toggleCastling(toggleCastling(pos, "k"), "K");
    expect(pos.castling).toBe("KQq"); // K back on, k off
    expect(toggleCastling(emptyPosition(), "q").castling).toBe("q");
  });
});

describe("legality checks on an edited position", () => {
  const build = (...placed: [string, string][]): Position => placed.reduce((p, [piece, sq]) => place(p, piece as never, at(sq)), emptyPosition());

  it("rejects an empty board and a board with a missing king", () => {
    expect(validatePosition(emptyPosition())).toMatch(/exactly one king/);
    expect(validatePosition(build(["K", "e1"]))).toMatch(/Black needs exactly one king/);
  });

  it("accepts two kings and the start position", () => {
    expect(validatePosition(build(["K", "e1"], ["k", "e8"]))).toBeNull();
    expect(validatePosition(startPosition())).toBeNull();
  });

  it("rejects pawns on the first or last rank, and a side that can already capture the other's king", () => {
    expect(validatePosition(build(["K", "e1"], ["k", "e8"], ["P", "a8"]))).toMatch(/first or last rank/);
    expect(validatePosition(build(["K", "e1"], ["k", "e8"], ["R", "e4"]))).toMatch(/not to move is in check/);
  });

  it("explains a castling right that cannot be", () => {
    const pos = toggleCastling(build(["K", "e1"], ["k", "e8"]), "K");
    expect(validatePosition(pos)).toMatch(/Castling right 'K'/);
    expect(validatePosition(toggleCastling(build(["K", "e1"], ["R", "h1"], ["k", "e8"]), "K"))).toBeNull();
  });

  it("an accepted position can really be played", () => {
    const pos = toggleCastling(build(["K", "e1"], ["R", "h1"], ["k", "e8"]), "K");
    expect(parseUciMove(pos, "e1g1")).not.toBeNull();
    expect(legalMoves(pos).length).toBeGreaterThan(0);
  });
});

describe("premove candidates", () => {
  it("are the moves the player could make if it were their turn", () => {
    const afterE4 = makeMove(startPosition(), parseUciMove(startPosition(), "e2e4")!); // Black to move
    const moves = premoveCandidates(afterE4, "w").map(moveToUci);
    expect(moves).toContain("e4e5");
    expect(moves).toContain("d2d4");
    expect(moves).not.toContain("e2e4"); // already played
    expect(moves.some((m) => m.startsWith("a7"))).toBe(false); // never the opponent's pieces
  });

  it("can stop being legal once the opponent has replied, which is why they are re-checked before playing", () => {
    // 1.e4 d5 2.exd5 (Black to move): pushing the d5 pawn is a fine premove...
    let pos = startPosition();
    for (const m of ["e2e4", "d7d5", "e4d5"]) pos = makeMove(pos, parseUciMove(pos, m)!);
    expect(premoveCandidates(pos, "w").map(moveToUci)).toContain("d5d6");
    // ...but if Black replies Qxd5, the pawn is gone and the same move is no longer legal.
    const after = makeMove(pos, parseUciMove(pos, "d8d5")!);
    expect(parseUciMove(after, "d5d6")).toBeNull();
  });

  it("do not depend on whose turn it is", () => {
    const start = startPosition();
    expect(premoveCandidates({ ...start, turn: "b" }, "w").map(moveToUci).sort()).toEqual(legalMoves(start).map(moveToUci).sort());
  });
});
