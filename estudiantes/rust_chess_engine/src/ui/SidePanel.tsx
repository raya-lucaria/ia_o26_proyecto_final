import { useEffect, useMemo, useRef, useState } from "react";
import type { ReactNode } from "react";
import { formatClock } from "../game/clock.ts";
import { Section } from "./Section.tsx";
import { engineSeats, sideName } from "../game/useMatch.ts";
import type { Halt, Players } from "../game/useMatch.ts";
import { toFen } from "../rules/index.ts";
import type { Color, Position, Status } from "../rules/index.ts";
import type { Clocks } from "../uci/limit.ts";

function statusText(status: Status, turn: Color): string {
  switch (status.kind) {
    case "ongoing": return `${sideName(turn)} to move${status.check ? " (check)" : ""}`;
    case "checkmate": return `Checkmate: ${sideName(status.winner)} wins`;
    case "draw": return `Draw: ${status.reason}`;
  }
}

interface Props {
  start: Position;
  position: Position;
  status: Status;
  lans: string[];
  players: Players;
  halt: Halt | null;
  starting: boolean;
  thinking: boolean;
  /** Engine vs engine only: the game is waiting for Start / Resume. */
  paused: boolean;
  clocks: Clocks | null;
  canUndo: boolean;
  /** The setup form, appearance settings, engine statistics, debug tools and (while editing) the editor, placed by the app. */
  setup: ReactNode;
  settings: ReactNode;
  engine: ReactNode;
  debug: ReactNode;
  editor: ReactNode;
  /** The board editor is open: playing is switched off. */
  editing: boolean;
  /** A queued premove in UCI notation, if any. */
  premove: string | null;
  onCancelPremove(): void;
  onEdit(): void;
  onNew(): void;
  onUndo(): void;
  onFlip(): void;
  onStop(): void;
  onTogglePause(): void;
  /** Returns an error message, or null when the FEN was loaded. */
  onLoadFen(fen: string): string | null;
  onToggleTheme(): void;
  onAbout(): void;
}

const who = (p: Players[Color]) => (p.kind === "human" ? "Human" : p.engine.name || "Engine");

export function SidePanel(p: Props) {
  const fen = toFen(p.position);
  const [fenText, setFenText] = useState(fen);
  const [fenError, setFenError] = useState<string | null>(null);
  // Resync whenever the game's position object changes (move, undo, new game), even to an identical FEN.
  useEffect(() => { setFenText(fen); setFenError(null); }, [p.position]);

  // Pair moves into numbered rows; the first row has an empty white cell if the game starts with Black to move.
  const rows = useMemo(() => {
    const offset = p.start.turn === "b" ? 1 : 0;
    return Array.from({ length: p.lans.length === 0 ? 0 : Math.ceil((p.lans.length + offset) / 2) }, (_, i) => ({
      number: p.start.fullmove + i,
      white: i === 0 && offset ? "…" : p.lans[2 * i - offset],
      black: p.lans[2 * i + 1 - offset],
    }));
  }, [p.lans, p.start]);

  // Keep the newest move in view, unless the player has scrolled up to look at earlier ones.
  const moveList = useRef<HTMLOListElement>(null);
  const followLatest = useRef(true);
  useEffect(() => {
    const el = moveList.current;
    if (el && followLatest.current) el.scrollTop = el.scrollHeight;
  }, [p.lans.length]);

  const seats = engineSeats(p.players).length;
  const engineGame = seats > 0, bothEngines = seats === 2;
  const ongoing = p.status.kind === "ongoing" && !p.halt;
  const notStarted = p.paused && p.lans.length === 0;
  const note = p.starting ? "Starting engines…"
    : ongoing && p.paused ? (notStarted ? "Ready, press Start" : "Paused")
    : p.thinking ? "Engine is thinking…" : "";

  return (
    <aside className="panel">
      {p.clocks && (
        <div className="clocks">
          {(["b", "w"] as const).map((c) => (
            <div key={c} className={`clock${ongoing && p.position.turn === c ? " active" : ""}`}>
              <span>{sideName(c)} · {who(p.players[c])}</span>
              <strong>{formatClock(p.clocks![c])}</strong>
            </div>
          ))}
        </div>
      )}
      {engineGame && !p.clocks && (
        <div className="muted">White: {who(p.players.w)} · Black: {who(p.players.b)}</div>
      )}
      <div className="status" role="status">{statusText(p.status, p.position.turn)}{note && <span className="muted"> · {note}</span>}</div>
      {p.premove && (
        <div className="row muted">
          Premove {p.premove}: it will be played on your turn if it is still legal.
          <button onClick={p.onCancelPremove}>Cancel premove</button>
        </div>
      )}
      {p.halt && (
        <div className={`halt ${p.halt.kind}`} role="alert">
          <strong>{p.halt.text}</strong>
          {p.halt.detail && (
            <>
              <pre>{p.halt.detail.join("\n")}</pre>
              <button onClick={() => navigator.clipboard.writeText([p.halt!.text, ...p.halt!.detail!].join("\n"))}>Copy details</button>
            </>
          )}
        </div>
      )}
      <div className="buttons">
        <button onClick={p.onNew} disabled={p.starting || p.editing}>New game</button>
        <button onClick={p.onUndo} disabled={!p.canUndo || p.editing}>Undo</button>
        <button onClick={p.onFlip}>Flip board</button>
        <button onClick={p.onEdit} disabled={p.starting || p.editing}>Edit position</button>
        {bothEngines && (
          <button onClick={p.onTogglePause} disabled={!ongoing || p.starting}>
            {notStarted ? "Start" : p.paused ? "Resume" : "Pause"}
          </button>
        )}
        {engineGame && <button onClick={p.onStop} disabled={!ongoing}>Stop game</button>}
        <button onClick={p.onToggleTheme}>Light/dark</button>
        <button onClick={p.onAbout}>About</button>
      </div>
      {p.editor}
      {p.engine}
      <Section title="Game setup">{p.setup}</Section>
      <Section title="Appearance">{p.settings}</Section>
      <ol
        className="moves" aria-label="Moves" ref={moveList}
        onScroll={(e) => { const el = e.currentTarget; followLatest.current = el.scrollHeight - el.scrollTop - el.clientHeight < 24; }}
      >
        {rows.map((r) => (
          <li key={r.number}><span className="num">{r.number}.</span><span>{r.white}</span><span>{r.black}</span></li>
        ))}
      </ol>
      <div className="fen">
        <label htmlFor="fen">FEN</label>
        <input id="fen" value={fenText} spellCheck={false} onChange={(e) => setFenText(e.target.value)} />
        <div className="buttons">
          <button onClick={() => navigator.clipboard.writeText(fen)}>Copy</button>
          <button onClick={() => setFenError(p.onLoadFen(fenText))} disabled={p.starting || p.editing}>Load</button>
        </div>
        {fenError && <div className="error" role="alert">{fenError}</div>}
      </div>
      <Section title="Debug">{p.debug}</Section>
    </aside>
  );
}
