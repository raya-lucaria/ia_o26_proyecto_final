import { useEffect, useState } from "react";
import { moveToUci, parseUciMove } from "../rules/index.ts";
import type { Move, Position } from "../rules/index.ts";

/**
 * One queued premove. It is played as soon as it is the player's turn (after a short pause, so the opponent's move
 * can be seen first) if it is still legal then; otherwise it is dropped.
 */
export function usePremove({ waiting, myTurn, position, play, delayMs }: {
  /** The opponent is thinking and the player may queue a move. */
  waiting: boolean;
  /** It is the player's turn. */
  myTurn: boolean;
  position: Position;
  play(m: Move): void;
  delayMs: number;
}) {
  const [premove, setPremove] = useState<Move | null>(null);

  useEffect(() => {
    if (!premove) return;
    if (!waiting && !myTurn) return setPremove(null); // the game ended, stopped or was reset
    if (!myTurn) return;
    const timer = setTimeout(() => {
      setPremove(null);
      const move = parseUciMove(position, moveToUci(premove));
      if (move) play(move);
    }, Math.max(150, delayMs));
    return () => clearTimeout(timer);
  }, [premove, waiting, myTurn, position]);

  return { premove, queue: setPremove, cancel: () => setPremove(null) };
}
