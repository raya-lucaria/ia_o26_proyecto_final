export type Color = "w" | "b";
/** FEN letters: uppercase = white, lowercase = black. */
export type Piece = "P" | "N" | "B" | "R" | "Q" | "K" | "p" | "n" | "b" | "r" | "q" | "k";
export type Promo = "q" | "r" | "b" | "n";
/** Square index 0..63 in reading order: a8 = 0, h8 = 7, a1 = 56, h1 = 63. */
export type Square = number;
export type Board = (Piece | null)[];

export interface Move {
  from: Square;
  to: Square;
  promo?: Promo;
}

/** Treat as immutable: every move produces a new Position. */
export interface Position {
  board: Board;
  turn: Color;
  /** Subset of "KQkq" in that order, or "". */
  castling: string;
  /** En passant target square (set after every double pawn push, as in FEN). */
  ep: Square | null;
  halfmove: number;
  fullmove: number;
}

export const row = (s: Square) => s >> 3; // 0 = rank 8
export const col = (s: Square) => s & 7; // 0 = file a
export const sq = (r: number, c: number): Square => r * 8 + c;
export const colorOf = (p: Piece): Color => (p < "a" ? "w" : "b");
export const typeOf = (p: Piece) => p.toLowerCase() as Lowercase<Piece>;
export const other = (c: Color): Color => (c === "w" ? "b" : "w");

export const squareName = (s: Square) => "abcdefgh"[col(s)] + (8 - row(s));
export const squareFromName = (n: string): Square | null =>
  /^[a-h][1-8]$/.test(n) ? sq(8 - Number(n[1]), n.charCodeAt(0) - 97) : null;

/** Long algebraic as used by UCI: "e2e4", "e7e8q". Castling is the king's two-square move. */
export const moveToUci = (m: Move) => squareName(m.from) + squareName(m.to) + (m.promo ?? "");
