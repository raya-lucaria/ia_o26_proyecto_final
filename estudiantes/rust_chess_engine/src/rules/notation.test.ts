import { expect, it } from "vitest";
import { loadFen, makeMove, moveToLan, parseUciMove, startPosition } from "./index.ts";
import type { Position } from "./index.ts";

/** LAN of each UCI move in sequence, starting from `pos`. */
function lans(pos: Position, moves: string): string[] {
  return moves.split(" ").map((text) => {
    const m = parseUciMove(pos, text)!;
    const lan = moveToLan(pos, m);
    pos = makeMove(pos, m);
    return lan;
  });
}

it("writes pawn, piece, capture and en passant moves", () => {
  expect(lans(startPosition(), "e2e4 d7d5 e4d5 g8f6 b1c3")).toEqual(["e2-e4", "d7-d5", "e4xd5", "Ng8-f6", "Nb1-c3"]);
  expect(lans(startPosition(), "e2e4 a7a6 e4e5 d7d5 e5d6")[4]).toBe("e5xd6");
});

it("writes castling, promotion, check and mate", () => {
  expect(lans(loadFen("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1"), "e1g1 e8c8")).toEqual(["O-O", "O-O-O"]);
  expect(lans(loadFen("7k/4P3/8/8/8/8/8/K7 w - - 0 1"), "e7e8q")).toEqual(["e7-e8=Q+"]);
  expect(lans(startPosition(), "f2f3 e7e5 g2g4 d8h4")[3]).toBe("Qd8-h4#");
});
