import { emptyPosition, toggleCastling } from "../game/editor.ts";
import type { Tool } from "../game/editor.ts";
import { PieceShape } from "../board/pieces.tsx";
import { startPosition, toFen, validatePosition } from "../rules/index.ts";
import type { Piece, Position } from "../rules/index.ts";

const PIECES: Piece[] = ["K", "Q", "R", "B", "N", "P", "k", "q", "r", "b", "n", "p"];
const NAMES: Record<string, string> = { k: "king", q: "queen", r: "rook", b: "bishop", n: "knight", p: "pawn" };
const RIGHTS = [["K", "White O-O"], ["Q", "White O-O-O"], ["k", "Black O-O"], ["q", "Black O-O-O"]] as const;

/** The board editor's controls. The board itself shows the position; clicking its squares places the chosen piece. */
export function Editor({ pos, tool, onTool, onChange, onStart, onCancel }: {
  pos: Position;
  tool: Tool;
  onTool(tool: Tool): void;
  onChange(pos: Position): void;
  onStart(): void;
  onCancel(): void;
}) {
  const problem = validatePosition(pos);
  return (
    <section className="editor">
      <h3>Edit position</h3>
      <div className="muted">Choose a piece, then click squares to place it. Click a piece again, or use Erase, to remove it.</div>
      <div className="palette">
        {PIECES.map((p) => (
          <button key={p} className={tool === p ? "on" : ""} aria-pressed={tool === p} aria-label={`${p === p.toUpperCase() ? "White" : "Black"} ${NAMES[p.toLowerCase()]}`} onClick={() => onTool(p)}>
            <svg viewBox="0 0 1 1" width="34" height="34"><PieceShape piece={p} /></svg>
          </button>
        ))}
        <button className={tool === "erase" ? "on" : ""} aria-pressed={tool === "erase"} onClick={() => onTool("erase")}>Erase</button>
      </div>
      <div className="row">
        Side to move
        {(["w", "b"] as const).map((c) => (
          <label key={c}><input type="radio" name="turn" checked={pos.turn === c} onChange={() => onChange({ ...pos, turn: c })} /> {c === "w" ? "White" : "Black"}</label>
        ))}
      </div>
      <div className="row">
        Castling
        {RIGHTS.map(([right, label]) => (
          <label key={right}><input type="checkbox" checked={pos.castling.includes(right)} onChange={() => onChange(toggleCastling(pos, right))} /> {label}</label>
        ))}
      </div>
      <div className="row">
        <button onClick={() => onChange({ ...emptyPosition(), turn: pos.turn })}>Clear board</button>
        <button onClick={() => onChange({ ...startPosition(), turn: pos.turn })}>Start position</button>
      </div>
      <div className="muted">{toFen(pos)}</div>
      {problem && <div className="error" role="alert">{problem}</div>}
      <div className="row">
        <button onClick={onStart} disabled={problem !== null}>Start game from here</button>
        <button onClick={onCancel}>Cancel</button>
      </div>
    </section>
  );
}
