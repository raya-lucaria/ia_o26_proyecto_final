import { useMemo, useState } from "react";
import { getStatus, legalMoves, makeMove, moveToLan, startPosition } from "../rules/index.ts";
import type { Move, Position } from "../rules/index.ts";

interface GameState {
  /** Every position since the start, oldest first (needed for repetition). */
  positions: Position[];
  moves: Move[];
}

const fresh = (pos: Position): GameState => ({ positions: [pos], moves: [] });

export type Game = ReturnType<typeof useGame>;

/** The game record: positions, moves, status. It never touches the board; callers keep the two in step. */
export function useGame() {
  const [state, setState] = useState(() => fresh(startPosition()));
  const position = state.positions[state.positions.length - 1];
  const status = useMemo(() => getStatus(state.positions), [state.positions]);
  const legal = useMemo(() => (status.kind === "ongoing" ? legalMoves(position) : []), [position, status]);
  // The move list, in long algebraic notation.
  const lans = useMemo(() => state.moves.map((m, i) => moveToLan(state.positions[i], m)), [state.moves]);

  return {
    ...state,
    lans,
    position,
    status,
    legal,
    play: (m: Move) =>
      setState((s) => ({ positions: [...s.positions, makeMove(s.positions[s.positions.length - 1], m)], moves: [...s.moves, m] })),
    /** Take back `plies` half-moves. */
    undo: (plies = 1) =>
      setState((s) => {
        const n = Math.min(plies, s.moves.length);
        return n === 0 ? s : { positions: s.positions.slice(0, -n), moves: s.moves.slice(0, -n) };
      }),
    reset: (pos: Position = startPosition()) => setState(fresh(pos)),
  };
}
