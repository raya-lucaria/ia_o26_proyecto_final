import { makeMove, moveToLan, parseUciMove } from "../rules/index.ts";
import type { Color, Position } from "../rules/index.ts";
import type { Score } from "./protocol.ts";

/** Engines report scores from their own side's point of view; this turns one into White's point of view. */
export const whiteScore = (score: Score, engineColor: Color): Score =>
  engineColor === "w" ? score : { ...score, value: -score.value };

/** "+0.31", "-1.20", "M3" (mate in 3), "-M2"; a bound is shown as ≥ or ≤. */
export function formatScore(score: Score): string {
  const bound = score.bound === "lower" ? "≥" : score.bound === "upper" ? "≤" : "";
  if (score.kind === "mate") return `${bound}${score.value < 0 ? "-" : ""}M${Math.abs(score.value)}`;
  const pawns = score.value / 100;
  return `${bound}${pawns > 0 ? "+" : ""}${pawns.toFixed(2)}`;
}

/** How much of the eval bar is White's (0..1) for a score from White's point of view. */
export function evalFraction(score: Score): number {
  if (score.kind === "mate") return score.value > 0 ? 1 : 0;
  return Math.min(0.97, Math.max(0.03, 1 / (1 + Math.exp(-score.value / 250))));
}

export function formatCount(n: number): string {
  if (n >= 1e9) return `${(n / 1e9).toFixed(2)}G`;
  if (n >= 1e6) return `${(n / 1e6).toFixed(2)}M`;
  if (n >= 1e3) return `${(n / 1e3).toFixed(1)}k`;
  return String(n);
}

/**
 * A principal variation as numbered long-algebraic moves ("1.e2-e4", "e7-e5", "2.Ng1-f3"), played out from `pos`.
 * If the engine sends a move that is not legal, `illegal` holds it and `moves` stops just before it.
 */
export function formatPv(pos: Position, pv: string[]): { moves: string[]; illegal: string | null } {
  const moves: string[] = [];
  for (const text of pv) {
    const move = parseUciMove(pos, text);
    if (!move) return { moves, illegal: text };
    const number = pos.turn === "w" ? `${pos.fullmove}.` : moves.length === 0 ? `${pos.fullmove}...` : "";
    moves.push(number + moveToLan(pos, move));
    pos = makeMove(pos, move);
  }
  return { moves, illegal: null };
}
