import { isAttacked } from "./movegen.ts";
import { row, squareFromName, squareName, sq } from "./types.ts";
import type { Board, Piece, Position } from "./types.ts";

export const START_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";

/** Parse the FEN syntax. The result may still be an illegal position; see validatePosition. */
export function parseFen(fen: string): Position {
  const f = fen.trim().split(/\s+/);
  if (f.length < 4 || f.length > 6) throw new Error("FEN needs 4 to 6 fields");
  const [placement, turn, castlingText, epText, half = "0", full = "1"] = f;
  const ranks = placement.split("/");
  if (ranks.length !== 8) throw new Error("FEN needs 8 ranks");
  const board: Board = [];
  ranks.forEach((rank, i) => {
    let n = 0;
    for (const ch of rank) {
      if (/[1-8]/.test(ch)) {
        for (let k = 0; k < Number(ch); k++) board.push(null);
        n += Number(ch);
      } else if ("PNBRQKpnbrqk".includes(ch)) {
        board.push(ch as Piece);
        n++;
      } else throw new Error(`Bad character '${ch}' in FEN`);
    }
    if (n !== 8) throw new Error(`Rank ${8 - i} does not have 8 squares`);
  });
  if (turn !== "w" && turn !== "b") throw new Error("Side to move must be w or b");
  if (!/^(-|[KQkq]+)$/.test(castlingText) || new Set(castlingText).size !== castlingText.length) {
    throw new Error("Bad castling field");
  }
  const castling = [..."KQkq"].filter((ch) => castlingText.includes(ch)).join("");
  const ep = epText === "-" ? null : squareFromName(epText);
  if (epText !== "-" && (ep === null || row(ep) !== (turn === "w" ? 2 : 5))) {
    throw new Error("Bad en passant square");
  }
  if (!/^\d+$/.test(half) || !/^\d+$/.test(full) || Number(full) < 1) throw new Error("Bad move counters");
  return { board, turn, castling, ep, halfmove: Number(half), fullmove: Number(full) };
}

export function toFen(pos: Position): string {
  const ranks: string[] = [];
  for (let r = 0; r < 8; r++) {
    let text = "", empty = 0;
    for (let c = 0; c < 8; c++) {
      const p = pos.board[sq(r, c)];
      if (p) {
        text += (empty || "") + p;
        empty = 0;
      } else empty++;
    }
    ranks.push(text + (empty || ""));
  }
  const ep = pos.ep === null ? "-" : squareName(pos.ep);
  return `${ranks.join("/")} ${pos.turn} ${pos.castling || "-"} ${ep} ${pos.halfmove} ${pos.fullmove}`;
}

/** Why this position cannot occur in a legal game, or null if it is fine. */
export function validatePosition(pos: Position): string | null {
  const b = pos.board;
  const count = (p: Piece) => b.filter((x) => x === p).length;
  for (const [name, pieces] of [["White", "PNBRQK"], ["Black", "pnbrqk"]] as const) {
    const [P, N, B, R, Q, K] = pieces.split("") as Piece[];
    if (count(K) !== 1) return `${name} needs exactly one king`;
    const extra = Math.max(0, count(Q) - 1) + Math.max(0, count(R) - 2) +
      Math.max(0, count(B) - 2) + Math.max(0, count(N) - 2);
    if (count(P) + extra > 8) return `${name} has too many pieces`;
  }
  if (b.some((p, s) => (p === "P" || p === "p") && (row(s) === 0 || row(s) === 7))) {
    return "Pawns cannot stand on the first or last rank";
  }
  const rights = [["K", 60, "K", 63, "R"], ["Q", 60, "K", 56, "R"], ["k", 4, "k", 7, "r"], ["q", 4, "k", 0, "r"]] as const;
  for (const [right, kingSq, king, rookSq, rook] of rights) {
    if (pos.castling.includes(right) && (b[kingSq] !== king || b[rookSq] !== rook)) {
      return `Castling right '${right}' needs the king and rook on their home squares`;
    }
  }
  if (pos.ep !== null) {
    const step = pos.turn === "w" ? 8 : -8; // from the ep square to the pawn that just double-pushed
    const pawn = pos.turn === "w" ? "p" : "P";
    if (b[pos.ep] || b[pos.ep + step] !== pawn || b[pos.ep - step]) return "En passant square does not match the pawns";
  }
  const kingSq = b.indexOf(pos.turn === "w" ? "k" : "K"); // the side NOT to move
  if (isAttacked(b, kingSq, pos.turn)) return "The side not to move is in check";
  return null;
}

/** parseFen + validatePosition: the one entry point for FEN text typed or pasted by a user. */
export function loadFen(fen: string): Position {
  const pos = parseFen(fen);
  const problem = validatePosition(pos);
  if (problem) throw new Error(problem);
  return pos;
}

export const startPosition = () => parseFen(START_FEN);
