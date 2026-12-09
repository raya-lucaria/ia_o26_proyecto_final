import type { Piece, Position, Square } from "../rules/index.ts";

/** What a click on the board does in the editor: put this piece down, or erase. */
export type Tool = Piece | "erase";

export const emptyPosition = (): Position => ({ board: Array(64).fill(null), turn: "w", castling: "", ep: null, halfmove: 0, fullmove: 1 });

/** Put a piece on a square, replacing what is there. Clicking the same piece again, or using the eraser, removes it. */
export function place(pos: Position, tool: Tool, s: Square): Position {
  const board = pos.board.slice();
  board[s] = tool === "erase" || board[s] === tool ? null : tool;
  return { ...pos, board, ep: null };
}

/** Switch one castling right on or off ("K", "Q", "k" or "q"), keeping the usual KQkq order. */
export const toggleCastling = (pos: Position, right: string): Position => ({
  ...pos,
  castling: [..."KQkq"].filter((r) => (r === right) !== pos.castling.includes(r)).join(""),
});
