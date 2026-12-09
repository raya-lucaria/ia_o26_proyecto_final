import { inCheck, isEnPassant, legalMoves } from "./movegen.ts";
import { col, other, row, typeOf } from "./types.ts";
import type { Color, Position } from "./types.ts";

export type DrawReason = "stalemate" | "threefold repetition" | "fifty-move rule" | "insufficient material";
export type Status =
  | { kind: "ongoing"; check: boolean }
  | { kind: "checkmate"; winner: Color }
  | { kind: "draw"; reason: DrawReason };

/** No sequence of legal moves can checkmate: bare kings, one minor piece, or bishops all on one colour. */
export function insufficientMaterial(pos: Position): boolean {
  const rest = pos.board.flatMap((p, s) => (p && typeOf(p) !== "k" ? [{ type: typeOf(p), shade: (row(s) + col(s)) % 2 }] : []));
  if (rest.length === 0) return true;
  if (rest.length === 1) return rest[0].type === "n" || rest[0].type === "b";
  return rest.every((x) => x.type === "b" && x.shade === rest[0].shade);
}

/** Identity of a position for repetition: pieces, side, castling, and an en passant square only if usable. */
export function positionKey(pos: Position): string {
  const epUsable = pos.ep !== null && legalMoves(pos).some((m) => isEnPassant(pos.board, m));
  return pos.board.map((p) => p ?? "1").join("") + pos.turn + pos.castling + (epUsable ? pos.ep : "");
}

/**
 * Status after the last position of `history` (every position since the game began, oldest first).
 * Threefold repetition and the fifty-move rule end the game automatically.
 */
export function getStatus(history: Position[]): Status {
  const pos = history[history.length - 1];
  const check = inCheck(pos);
  if (legalMoves(pos).length === 0) {
    return check ? { kind: "checkmate", winner: other(pos.turn) } : { kind: "draw", reason: "stalemate" };
  }
  if (insufficientMaterial(pos)) return { kind: "draw", reason: "insufficient material" };
  if (pos.halfmove >= 100) return { kind: "draw", reason: "fifty-move rule" };
  // Only positions since the last capture or pawn move (the halfmove clock) can repeat this one.
  const key = positionKey(pos);
  if (history.slice(-pos.halfmove - 1).filter((p) => positionKey(p) === key).length >= 3) return { kind: "draw", reason: "threefold repetition" };
  return { kind: "ongoing", check };
}
