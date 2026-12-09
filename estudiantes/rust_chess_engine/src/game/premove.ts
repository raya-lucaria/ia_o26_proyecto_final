import { legalMoves } from "../rules/index.ts";
import type { Color, Move, Position } from "../rules/index.ts";

/**
 * The moves `color` could play in `pos` if it were its turn: what a premove can be chosen from while the opponent
 * is still thinking. En passant is left out, because whether it is possible depends on the opponent's reply.
 */
export const premoveCandidates = (pos: Position, color: Color): Move[] => legalMoves({ ...pos, turn: color, ep: null });
