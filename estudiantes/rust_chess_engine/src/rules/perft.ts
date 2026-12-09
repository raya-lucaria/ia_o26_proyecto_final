import { legalMoves, makeMove } from "./movegen.ts";
import { moveToUci } from "./types.ts";
import type { Position } from "./types.ts";

/** Number of leaf nodes reachable in exactly `depth` plies. */
export function perft(pos: Position, depth: number): number {
  if (depth === 0) return 1;
  const moves = legalMoves(pos);
  if (depth === 1) return moves.length;
  let total = 0;
  for (const m of moves) total += perft(makeMove(pos, m), depth - 1);
  return total;
}

/** Per-move counts ("divide"), one root move at a time: the breakdown a UCI engine prints for `go perft N`. */
export function* divideEach(pos: Position, depth: number): Generator<[move: string, count: number]> {
  for (const m of legalMoves(pos)) yield [moveToUci(m), depth <= 1 ? 1 : perft(makeMove(pos, m), depth - 1)];
}

export const divide = (pos: Position, depth: number) => [...divideEach(pos, depth)];
