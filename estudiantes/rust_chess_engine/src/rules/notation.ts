import { inCheck, isCastle, isEnPassant, legalMoves, makeMove } from "./movegen.ts";
import { col, squareName, typeOf } from "./types.ts";
import type { Move, Position } from "./types.ts";

/** Long algebraic notation for the move list: "e2-e4", "Ng1-f3", "e4xd5", "O-O", "e7-e8=Q+". */
export function moveToLan(pos: Position, m: Move): string {
  const type = typeOf(pos.board[m.from]!);
  let text: string;
  if (isCastle(pos.board, m)) {
    text = col(m.to) === 6 ? "O-O" : "O-O-O";
  } else {
    const capture = pos.board[m.to] !== null || isEnPassant(pos.board, m);
    text = (type === "p" ? "" : type.toUpperCase()) + squareName(m.from) + (capture ? "x" : "-") +
      squareName(m.to) + (m.promo ? "=" + m.promo.toUpperCase() : "");
  }
  const next = makeMove(pos, m);
  return text + (inCheck(next) ? (legalMoves(next).length ? "+" : "#") : "");
}
