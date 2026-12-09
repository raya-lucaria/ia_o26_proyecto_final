import { memo, useEffect, useImperativeHandle, useReducer, useRef, useState } from "react";
import type { CSSProperties, PointerEvent, Ref } from "react";
import { col, colorOf, isCastle, isEnPassant, row, sq } from "../rules/index.ts";
import type { Board as BoardArray, Color, Move, Piece, Position, Promo, Square } from "../rules/index.ts";
import { PieceDefs, PieceShape } from "./pieces.tsx";
import "./board.css";

export type HighlightKind = "last" | "check" | "error" | "premove";
export interface Highlight { square: Square; kind: HighlightKind }
/** An arrow between two squares. "engine" is the engine's best move; "user" is for arrows the player draws. */
export interface Arrow { from: Square; to: Square; kind: "engine" | "user" }

/** Commands the game logic can send to the board. The board itself knows nothing about game state. */
export interface BoardApi {
  /** Replace the whole position (no animation). */
  setPosition(pos: Position): void;
  /** Show a move that was just played (animated). Handles captures, castling, en passant, promotion. */
  move(m: Move): void;
  flip(): void;
  /** Put this colour at the bottom. */
  setOrientation(color: Color): void;
  setHighlights(h: Highlight[]): void;
  setArrows(a: Arrow[]): void;
}

export interface BoardProps {
  ref?: Ref<BoardApi>;
  initialPosition: Position;
  /** Called whenever the board is turned (true = Black at the bottom). */
  onOrientationChange?(flipped: boolean): void;
  /** Moves the user may play right now. Empty = the board ignores input. */
  legalMoves: Move[];
  /** The user chose a move (click, drag, or promotion dialog). Call `move()` to show it. */
  onMove(m: Move): void;
  /** How long a move takes to slide, in ms. 0 turns animation off. */
  animationMs?: number;
  /** The moves in `legalMoves` are premoves (queued, not played now): they are drawn in another colour. */
  premove?: boolean;
  /** Every left click on a square, before anything else happens (the board editor uses it). */
  onSquareClick?(s: Square): void;
}

interface Item { id: number; piece: Piece; sq: Square; instant: boolean; /** captured, fading out */ gone?: boolean }
interface Drag { from: Square; startX: number; startY: number; x: number; y: number; active: boolean; wasSelected: boolean }
/** What the player drew with the right mouse button. */
interface Marks { arrows: [from: Square, to: Square][]; circles: Square[] }

const DRAG_THRESHOLD_PX = 3;
const PROMOS: Promo[] = ["q", "r", "b", "n"];
/** The promotion dialog: four cells in a row, in board units (used for drawing and for clicks). */
const DIALOG = { x: 0.8, y: 3.2, cell: 1.6 };
const NO_MARKS: Marks = { arrows: [], circles: [] };
let nextId = 0;

/** The pieces still on the board, as a 64-square array (what the rules functions take). */
const boardOf = (items: Item[]): BoardArray => {
  const b: BoardArray = Array(64).fill(null);
  for (const i of items) if (!i.gone) b[i.sq] = i.piece;
  return b;
};

const itemsOf = (pos: Position): Item[] =>
  pos.board.flatMap((piece, s) => (piece ? [{ id: nextId++, piece, sq: s, instant: true }] : []));

/**
 * Move pieces on the screen. A captured piece is marked `gone` (it fades out and is swept away later) or, without
 * `fade`, removed at once. The castling rook slides along with the king.
 */
function applyMove(items: Item[], m: Move, instant: boolean, fade: boolean): Item[] {
  const mover = items.find((i) => !i.gone && i.sq === m.from);
  if (!mover) return items;
  const board = boardOf(items), r = row(m.from);
  const enPassant = isEnPassant(board, m), castle = isCastle(board, m);
  const kingside = col(m.to) === 6;
  const captured = enPassant ? sq(r, col(m.to)) : m.to;
  return items.flatMap((i): Item[] => {
    if (i.gone) return [i];
    if (i.sq === captured) return fade ? [{ ...i, gone: true }] : [];
    if (i === mover) {
      const piece = m.promo ? ((colorOf(i.piece) === "w" ? m.promo.toUpperCase() : m.promo) as Piece) : i.piece;
      return [{ ...i, sq: m.to, piece, instant }];
    }
    if (castle && i.sq === sq(r, kingside ? 7 : 0)) return [{ ...i, sq: sq(r, kingside ? 5 : 3), instant }];
    return [i.instant ? { ...i, instant: false } : i];
  });
}

/** Add `item` to the list, or take it out if it is already there. */
const toggled = <T,>(list: T[], item: T, same: (a: T, b: T) => boolean) =>
  list.some((x) => same(x, item)) ? list.filter((x) => !same(x, item)) : [...list, item];

const sameArrows = (a: Arrow[], b: Arrow[]) =>
  a.length === b.length && a.every((x, i) => x.from === b[i].from && x.to === b[i].to && x.kind === b[i].kind);

const FILES = "abcdefgh";

/** A straight arrow from (x1, y1) to (x2, y2) in board units, with a triangular head. */
function ArrowShape({ x1, y1, x2, y2, kind, preview }: { x1: number; y1: number; x2: number; y2: number; kind: Arrow["kind"]; preview?: boolean }) {
  const length = Math.hypot(x2 - x1, y2 - y1) || 1;
  const ux = (x2 - x1) / length, uy = (y2 - y1) / length;
  const head = 0.4, half = 0.22;
  const bx = x2 - ux * head, by = y2 - uy * head; // where the shaft meets the head
  return (
    <g className={`arrow ${kind}${preview ? " preview" : ""}`}>
      <line x1={x1} y1={y1} x2={bx} y2={by} />
      <polygon points={`${x2},${y2} ${bx - uy * half},${by + ux * half} ${bx + uy * half},${by - ux * half}`} />
    </g>
  );
}

function BoardView({ ref, initialPosition, onOrientationChange, legalMoves, onMove, animationMs = 200, premove = false, onSquareClick }: BoardProps) {
  const svg = useRef<SVGSVGElement>(null);
  const [items, setItems] = useState(() => itemsOf(initialPosition));
  const [flipped, setFlipped] = useState(false);
  const [highlights, setHighlights] = useState<Highlight[]>([]);
  const [arrows, setArrows] = useState<Arrow[]>([]);
  const [marks, setMarks] = useState<Marks>(NO_MARKS);
  const [rightDrag, setRightDrag] = useState<{ from: Square; to: Square } | null>(null);
  const [selected, setSelected] = useState<Square | null>(null);
  const [drag, setDrag] = useState<Drag | null>(null);
  const [promo, setPromo] = useState<{ from: Square; to: Square; color: Color; dragged: boolean } | null>(null);
  const instantNext = useRef(false); // the next move() should not animate (the piece was already dragged there)
  const sweepTimer = useRef<ReturnType<typeof setTimeout>>(undefined); // removes captured pieces once they have faded
  const animation = useRef(animationMs);
  animation.current = animationMs;
  const [, redraw] = useReducer((n: number) => n + 1, 0);

  const clearMarks = () => setMarks((m) => (m.arrows.length || m.circles.length ? NO_MARKS : m));

  useImperativeHandle(ref, () => ({
    setPosition(pos) {
      clearTimeout(sweepTimer.current);
      setItems(itemsOf(pos));
      setSelected(null);
      setDrag(null);
      setPromo(null);
      clearMarks();
    },
    move(m) {
      const instant = instantNext.current;
      instantNext.current = false;
      const fade = !instant && animation.current > 0;
      setItems((cur) => applyMove(cur, m, instant, fade));
      if (fade) {
        clearTimeout(sweepTimer.current);
        sweepTimer.current = setTimeout(() => setItems((cur) => cur.filter((i) => !i.gone)), animation.current);
      }
      setSelected(null);
      setDrag(null);
      setPromo(null); // a promotion dialog belongs to the old position too
      clearMarks(); // the player's arrows belong to the old position
    },
    flip: () => setFlipped((f) => !f),
    setOrientation: (color) => setFlipped(color === "b"),
    setHighlights,
    // Keep the current array when nothing changed, so an identical update does not re-render the board.
    setArrows: (next: Arrow[]) => setArrows((cur) => (sameArrows(cur, next) ? cur : next)),
  }), []);

  useEffect(() => onOrientationChange?.(flipped), [flipped]);
  useEffect(() => () => clearTimeout(sweepTimer.current), []);

  // Pointer positions are always converted with the SVG's current size, so resizing never breaks anything.
  // Re-render on resize so a piece being dragged keeps following the pointer.
  useEffect(() => {
    const observer = new ResizeObserver(redraw);
    observer.observe(svg.current!);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    if (!promo) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setPromo(null);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [promo]);

  /** Client pixels → board units (0..8, y down). */
  const toBoard = (clientX: number, clientY: number) => {
    const rect = svg.current!.getBoundingClientRect();
    return { x: ((clientX - rect.left) / rect.width) * 8, y: ((clientY - rect.top) / rect.height) * 8 };
  };
  const squareAt = (p: { x: number; y: number }): Square | null => {
    if (p.x < 0 || p.x >= 8 || p.y < 0 || p.y >= 8) return null;
    const c = Math.floor(p.x), r = Math.floor(p.y);
    return flipped ? sq(7 - r, 7 - c) : sq(r, c);
  };
  const place = (s: Square) => ({ x: flipped ? 7 - col(s) : col(s), y: flipped ? 7 - row(s) : row(s) });
  const centre = (s: Square) => ({ x: place(s).x + 0.5, y: place(s).y + 0.5 });
  const pieceAt = (s: Square | null) => items.find((i) => !i.gone && i.sq === s);
  /** Squares the piece on `from` can go to (a promotion has four moves to one square). */
  const targetsOf = (from: Square) => [...new Set(legalMoves.filter((m) => m.from === from).map((m) => m.to))];

  function choose(from: Square, to: Square, dragged: boolean) {
    const options = legalMoves.filter((m) => m.from === from && m.to === to);
    if (options.length === 0) return;
    if (options[0].promo) setPromo({ from, to, color: colorOf(pieceAt(from)!.piece), dragged });
    else commit(options[0], dragged);
  }

  function commit(m: Move, dragged: boolean) {
    instantNext.current = dragged && !premove; // a premove is not shown now, so it must not make the next shown move instant
    setSelected(null);
    setPromo(null);
    onMove(m);
  }

  /** The right button went up: a circle if it never left its square, otherwise an arrow. Drawing it again removes it. */
  function finishRightDrag({ from, to }: { from: Square; to: Square }) {
    setMarks((m) => from === to
      ? { ...m, circles: toggled(m.circles, from, (a, b) => a === b) }
      : { ...m, arrows: toggled(m.arrows, [from, to], (a, b) => a[0] === b[0] && a[1] === b[1]) });
  }

  function onPointerDown(e: PointerEvent<SVGSVGElement>) {
    const p = toBoard(e.clientX, e.clientY);
    if (e.button === 2) {
      const start = promo ? null : squareAt(p);
      if (start !== null) {
        e.currentTarget.setPointerCapture(e.pointerId);
        setRightDrag({ from: start, to: start });
      }
      return;
    }
    if (e.button !== 0) return;
    if (promo) {
      const index = Math.floor((p.x - DIALOG.x) / DIALOG.cell);
      if (p.y >= DIALOG.y && p.y < DIALOG.y + DIALOG.cell && index >= 0 && index < 4) commit({ from: promo.from, to: promo.to, promo: PROMOS[index] }, promo.dragged);
      else setPromo(null);
      return;
    }
    const s = squareAt(p);
    if (s === null) return;
    onSquareClick?.(s);
    if (selected !== null && selected !== s && targetsOf(selected).includes(s)) {
      choose(selected, s, false);
    } else if (targetsOf(s).length > 0) {
      e.currentTarget.setPointerCapture(e.pointerId); // keep receiving events outside the board
      setDrag({ from: s, startX: e.clientX, startY: e.clientY, x: e.clientX, y: e.clientY, active: false, wasSelected: selected === s });
      setSelected(s);
    } else {
      setSelected(null);
      clearMarks(); // a click on a plain square wipes the player's arrows and circles
    }
  }

  function onPointerMove(e: PointerEvent<SVGSVGElement>) {
    if (rightDrag) {
      const over = squareAt(toBoard(e.clientX, e.clientY));
      if (over !== null && over !== rightDrag.to) setRightDrag({ ...rightDrag, to: over });
      return;
    }
    if (!drag) return;
    const far = Math.hypot(e.clientX - drag.startX, e.clientY - drag.startY) >= DRAG_THRESHOLD_PX;
    setDrag({ ...drag, x: e.clientX, y: e.clientY, active: drag.active || far });
  }

  function onPointerUp(e: PointerEvent<SVGSVGElement>) {
    if (rightDrag) {
      if (e.button === 2) {
        finishRightDrag({ from: rightDrag.from, to: squareAt(toBoard(e.clientX, e.clientY)) ?? rightDrag.to });
        setRightDrag(null);
      }
      return;
    }
    if (!drag) return;
    setDrag(null);
    if (!drag.active) {
      if (drag.wasSelected) setSelected(null); // a plain click on the selected piece deselects it
      return;
    }
    const s = squareAt(toBoard(e.clientX, e.clientY));
    if (s !== null && s !== drag.from && targetsOf(drag.from).includes(s)) choose(drag.from, s, true);
    // Anywhere else (including outside the board): the piece simply returns.
  }

  const targets = selected === null ? [] : targetsOf(selected);
  const board = boardOf(items);
  const dragPoint = drag?.active ? toBoard(drag.x, drag.y) : null;
  const dragItem = drag?.active ? pieceAt(drag.from) : undefined;
  const cells = Array.from({ length: 64 }, (_, s) => s);
  const arrowShape = (from: Square, to: Square, kind: Arrow["kind"], key: string, preview = false) => (
    <ArrowShape key={key} x1={centre(from).x} y1={centre(from).y} x2={centre(to).x} y2={centre(to).y} kind={kind} preview={preview} />
  );

  return (
    <svg
      ref={svg}
      className="board"
      style={{ "--move-ms": `${animationMs}ms` } as CSSProperties}
      viewBox="0 0 8 8"
      role="img"
      aria-label="Chess board"
      onPointerDown={onPointerDown}
      onPointerMove={onPointerMove}
      onPointerUp={onPointerUp}
      onPointerCancel={() => { setDrag(null); setRightDrag(null); }}
      onContextMenu={(e) => e.preventDefault()}
    >
      <PieceDefs />
      {cells.map((s) => {
        const { x, y } = place(s);
        return <rect key={s} x={x} y={y} width="1" height="1" className={(row(s) + col(s)) % 2 ? "sq dark" : "sq light"} />;
      })}
      {highlights.map((h) => {
        const { x, y } = place(h.square);
        return <rect key={`${h.kind}${h.square}`} x={x} y={y} width="1" height="1" className={`hl hl-${h.kind}`} />;
      })}
      {selected !== null && <rect x={place(selected).x} y={place(selected).y} width="1" height="1" className="hl hl-select" />}

      {[0, 1, 2, 3, 4, 5, 6, 7].map((i) => (
        <g key={i} className="coords">
          <text x={i + 0.94} y="7.96" textAnchor="end" className={(i + 7) % 2 ? "on-dark" : "on-light"}>{FILES[flipped ? 7 - i : i]}</text>
          <text x="0.06" y={i + 0.24} className={i % 2 ? "on-dark" : "on-light"}>{flipped ? i + 1 : 8 - i}</text>
        </g>
      ))}

      {marks.circles.map((s) => <circle key={`c${s}`} cx={centre(s).x} cy={centre(s).y} r="0.45" className="circle user" />)}
      {rightDrag && rightDrag.from === rightDrag.to && <circle cx={centre(rightDrag.from).x} cy={centre(rightDrag.from).y} r="0.45" className="circle user preview" />}

      {targets.map((t) => {
        const { x, y } = place(t);
        const capture = board[t] !== null || isEnPassant(board, { from: selected!, to: t });
        const kind = `${premove ? " premove" : ""}`;
        return capture
          ? <circle key={t} cx={x + 0.5} cy={y + 0.5} r="0.44" className={`target ring${kind}`} />
          : <circle key={t} cx={x + 0.5} cy={y + 0.5} r="0.16" className={`target dot${kind}`} />;
      })}

      {items.map((item) => {
        const { x, y } = place(item.sq);
        const ghost = dragItem?.id === item.id;
        return (
          <g key={item.id} className={`item${item.instant ? " instant" : ""}${ghost ? " ghost" : ""}${item.gone ? " gone" : ""}`} style={{ transform: `translate(${x}px, ${y}px)` }}>
            <PieceShape piece={item.piece} />
          </g>
        );
      })}

      {arrows.map((a) => arrowShape(a.from, a.to, a.kind, `${a.kind}${a.from}${a.to}`))}
      {marks.arrows.map(([from, to]) => arrowShape(from, to, "user", `u${from}-${to}`))}
      {rightDrag && rightDrag.from !== rightDrag.to && arrowShape(rightDrag.from, rightDrag.to, "user", "drawing", true)}

      {dragItem && dragPoint && (
        <g className="item instant dragged" style={{ transform: `translate(${dragPoint.x - 0.5}px, ${dragPoint.y - 0.5}px)` }}>
          <PieceShape piece={dragItem.piece} />
        </g>
      )}

      {promo && (
        <g className="promotion">
          <rect x="0" y="0" width="8" height="8" className="shade" />
          {PROMOS.map((p, i) => (
            <g key={p} transform={`translate(${DIALOG.x + i * DIALOG.cell} ${DIALOG.y})`}>
              <rect width={DIALOG.cell} height={DIALOG.cell} className="choice" />
              <g transform="translate(0.1 0.1) scale(1.4)">
                <PieceShape piece={(promo.color === "w" ? p.toUpperCase() : p) as Piece} />
              </g>
            </g>
          ))}
        </g>
      )}
    </svg>
  );
}

/** The board only re-renders when its own props change (not on every clock tick or engine report of the app). */
export const Board = memo(BoardView);
