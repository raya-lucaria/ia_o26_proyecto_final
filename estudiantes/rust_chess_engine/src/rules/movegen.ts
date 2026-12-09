import { col, colorOf, other, row, squareFromName, sq, typeOf } from "./types.ts";
import type { Board, Color, Move, Piece, Position, Square } from "./types.ts";

type Dir = readonly [number, number]; // [row step, col step]
const KNIGHT: readonly Dir[] = [[-2, -1], [-2, 1], [-1, -2], [-1, 2], [1, -2], [1, 2], [2, -1], [2, 1]];
const ORTHO: readonly Dir[] = [[-1, 0], [1, 0], [0, -1], [0, 1]];
const DIAG: readonly Dir[] = [[-1, -1], [-1, 1], [1, -1], [1, 1]];
const ALL8: readonly Dir[] = [...ORTHO, ...DIAG];
const PROMOS = ["q", "r", "b", "n"] as const;
const WHITE = ["P", "N", "B", "R", "Q", "K"] as const;
const BLACK = ["p", "n", "b", "r", "q", "k"] as const;
/** Castling rights lost when a piece moves from or to these squares. */
const RIGHTS_LOST: Record<number, string> = { 60: "KQ", 63: "K", 56: "Q", 4: "kq", 7: "k", 0: "q" };

const inside = (r: number, c: number) => r >= 0 && r < 8 && c >= 0 && c < 8;

/** First piece met walking from (r, c) in direction (dr, dc). */
function ray(b: Board, r: number, c: number, dr: number, dc: number): Piece | null {
  for (r += dr, c += dc; inside(r, c); r += dr, c += dc) {
    const p = b[sq(r, c)];
    if (p) return p;
  }
  return null;
}

/** Is square `s` attacked by any piece of colour `by`? */
export function isAttacked(b: Board, s: Square, by: Color): boolean {
  const r = row(s), c = col(s);
  const [P, N, B, R, Q, K] = by === "w" ? WHITE : BLACK;
  const pr = r + (by === "w" ? 1 : -1); // row the attacking pawn stands on
  if (inside(pr, c - 1) && b[sq(pr, c - 1)] === P) return true;
  if (inside(pr, c + 1) && b[sq(pr, c + 1)] === P) return true;
  for (const [dr, dc] of KNIGHT) if (inside(r + dr, c + dc) && b[sq(r + dr, c + dc)] === N) return true;
  for (const [dr, dc] of ALL8) if (inside(r + dr, c + dc) && b[sq(r + dr, c + dc)] === K) return true;
  for (const [dr, dc] of ORTHO) {
    const p = ray(b, r, c, dr, dc);
    if (p === R || p === Q) return true;
  }
  for (const [dr, dc] of DIAG) {
    const p = ray(b, r, c, dr, dc);
    if (p === B || p === Q) return true;
  }
  return false;
}

const kingOf = (c: Color): Piece => (c === "w" ? "K" : "k");

export const inCheck = (pos: Position) =>
  isAttacked(pos.board, pos.board.indexOf(kingOf(pos.turn)), other(pos.turn));

function stepMoves(pos: Position, s: Square, dirs: readonly Dir[], out: Move[]) {
  for (const [dr, dc] of dirs) {
    const r = row(s) + dr, c = col(s) + dc;
    if (!inside(r, c)) continue;
    const q = pos.board[sq(r, c)];
    if (!q || colorOf(q) !== pos.turn) out.push({ from: s, to: sq(r, c) });
  }
}

function slideMoves(pos: Position, s: Square, dirs: readonly Dir[], out: Move[]) {
  for (const [dr, dc] of dirs) {
    for (let r = row(s) + dr, c = col(s) + dc; inside(r, c); r += dr, c += dc) {
      const q = pos.board[sq(r, c)];
      if (!q || colorOf(q) !== pos.turn) out.push({ from: s, to: sq(r, c) });
      if (q) break;
    }
  }
}

function pawnMoves(pos: Position, s: Square, out: Move[]) {
  const b = pos.board, white = pos.turn === "w";
  const dir = white ? -1 : 1, r = row(s), c = col(s), r1 = r + dir;
  const add = (to: Square) => {
    if (row(to) === 0 || row(to) === 7) for (const promo of PROMOS) out.push({ from: s, to, promo });
    else out.push({ from: s, to });
  };
  if (!b[sq(r1, c)]) {
    add(sq(r1, c));
    if (r === (white ? 6 : 1) && !b[sq(r1 + dir, c)]) out.push({ from: s, to: sq(r1 + dir, c) });
  }
  for (const dc of [-1, 1]) {
    if (c + dc < 0 || c + dc > 7) continue;
    const t = sq(r1, c + dc), q = b[t];
    if ((q && colorOf(q) !== pos.turn) || t === pos.ep) add(t);
  }
}

/** Castling: rights, empty squares, and the king not in/through check. Destination is checked later. */
function castleMoves(pos: Position, out: Move[]) {
  const b = pos.board, white = pos.turn === "w", enemy = other(pos.turn);
  const [k, q] = white ? ["K", "Q"] : ["k", "q"];
  if (!pos.castling.includes(k) && !pos.castling.includes(q)) return;
  const home = white ? 60 : 4, rook = white ? "R" : "r";
  if (isAttacked(b, home, enemy)) return;
  if (pos.castling.includes(k) && b[home + 3] === rook && !b[home + 1] && !b[home + 2] &&
      !isAttacked(b, home + 1, enemy) && !isAttacked(b, home + 2, enemy)) {
    out.push({ from: home, to: home + 2 });
  }
  if (pos.castling.includes(q) && b[home - 4] === rook && !b[home - 1] && !b[home - 2] && !b[home - 3] &&
      !isAttacked(b, home - 1, enemy) && !isAttacked(b, home - 2, enemy)) {
    out.push({ from: home, to: home - 2 });
  }
}

function pseudoMoves(pos: Position): Move[] {
  const out: Move[] = [];
  for (let s = 0; s < 64; s++) {
    const p = pos.board[s];
    if (!p || colorOf(p) !== pos.turn) continue;
    switch (typeOf(p)) {
      case "p": pawnMoves(pos, s, out); break;
      case "n": stepMoves(pos, s, KNIGHT, out); break;
      case "b": slideMoves(pos, s, DIAG, out); break;
      case "r": slideMoves(pos, s, ORTHO, out); break;
      case "q": slideMoves(pos, s, ALL8, out); break;
      case "k": stepMoves(pos, s, ALL8, out); castleMoves(pos, out); break;
    }
  }
  return out;
}

/** A legal pawn move to an empty square on another file is en passant. */
export const isEnPassant = (b: Board, m: Move) => b[m.from]?.toLowerCase() === "p" && col(m.from) !== col(m.to) && !b[m.to];
/** A legal king move of two files is castling. */
export const isCastle = (b: Board, m: Move) => b[m.from]?.toLowerCase() === "k" && Math.abs(col(m.to) - col(m.from)) === 2;

/** All legal moves: pseudo-legal moves that do not leave our own king attacked. */
export function legalMoves(pos: Position): Move[] {
  const b = pos.board.slice(); // scratch copy: each move is tried in place, then undone
  const king = b.indexOf(kingOf(pos.turn)), enemy = other(pos.turn);
  return pseudoMoves(pos).filter((m) => {
    const p = b[m.from]!, taken = b[m.to];
    const epIdx = isEnPassant(b, m) ? sq(row(m.from), col(m.to)) : -1;
    const epPawn = epIdx >= 0 ? b[epIdx] : null;
    b[m.to] = p;
    b[m.from] = null;
    if (epIdx >= 0) b[epIdx] = null;
    const safe = !isAttacked(b, typeOf(p) === "k" ? m.to : king, enemy);
    b[m.from] = p;
    b[m.to] = taken;
    if (epIdx >= 0) b[epIdx] = epPawn;
    return safe;
  });
}

/** Play a legal move and return the new position. Does not validate. */
export function makeMove(pos: Position, m: Move): Position {
  const board = pos.board.slice();
  const p = board[m.from]!, type = typeOf(p);
  const enPassant = isEnPassant(board, m), castle = isCastle(board, m);
  let capture = board[m.to] !== null;
  board[m.from] = null;
  board[m.to] = m.promo ? (pos.turn === "w" ? m.promo.toUpperCase() : m.promo) as Piece : p;
  if (enPassant) {
    board[sq(row(m.from), col(m.to))] = null;
    capture = true;
  }
  if (castle) { // move the rook too
    const r = row(m.from), kingside = col(m.to) === 6;
    board[sq(r, kingside ? 5 : 3)] = board[sq(r, kingside ? 7 : 0)];
    board[sq(r, kingside ? 7 : 0)] = null;
  }
  const lost = (RIGHTS_LOST[m.from] ?? "") + (RIGHTS_LOST[m.to] ?? "");
  return {
    board,
    turn: other(pos.turn),
    castling: [...pos.castling].filter((ch) => !lost.includes(ch)).join(""),
    ep: type === "p" && Math.abs(m.to - m.from) === 16 ? (m.from + m.to) / 2 : null,
    halfmove: type === "p" || capture ? 0 : pos.halfmove + 1,
    fullmove: pos.fullmove + (pos.turn === "b" ? 1 : 0),
  };
}

/** Find the legal move written as UCI text ("e2e4", "e7e8q"), or null if it is not legal here. */
export function parseUciMove(pos: Position, text: string): Move | null {
  const from = squareFromName(text.slice(0, 2)), to = squareFromName(text.slice(2, 4));
  return legalMoves(pos).find((m) => m.from === from && m.to === to && (m.promo ?? "") === text.slice(4)) ?? null;
}
