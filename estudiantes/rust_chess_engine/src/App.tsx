import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Board } from "./board/Board.tsx";
import type { BoardApi, Highlight } from "./board/Board.tsx";
import { place } from "./game/editor.ts";
import type { Tool } from "./game/editor.ts";
import { premoveCandidates } from "./game/premove.ts";
import { loadSetup, saveSetup } from "./game/setup.ts";
import { useGame } from "./game/useGame.ts";
import { engineSeats, humanVsEngine, useMatch } from "./game/useMatch.ts";
import { usePremove } from "./game/usePremove.ts";
import { loadFen, moveToUci, parseUciMove, startPosition, validatePosition } from "./rules/index.ts";
import type { Move, Position } from "./rules/index.ts";
import { whiteScore } from "./uci/format.ts";
import { About } from "./ui/About.tsx";
import { AppearanceSettings } from "./ui/AppearanceSettings.tsx";
import { DebugPanel } from "./ui/DebugPanel.tsx";
import { Editor } from "./ui/Editor.tsx";
import { EnginePanel } from "./ui/EnginePanel.tsx";
import { EvalBar } from "./ui/EvalBar.tsx";
import { MatchSetup } from "./ui/MatchSetup.tsx";
import { useSettings } from "./ui/settings.ts";
import { SidePanel } from "./ui/SidePanel.tsx";

const START = startPosition();
const NO_MOVES: Move[] = [];

export default function App() {
  const game = useGame();
  const board = useRef<BoardApi>(null);
  const [setup, setSetup] = useState(loadSetup);
  const [settings, changeSettings] = useSettings();
  const animationMs = settings.animate ? settings.animationMs : 0;
  const [flipped, setFlipped] = useState(false);
  const [showArrow, setShowArrow] = useState(true);
  const [aboutOpen, setAboutOpen] = useState(false);
  const [editing, setEditing] = useState<{ pos: Position; tool: Tool } | null>(null);
  useEffect(() => saveSetup(setup), [setup]);

  // Every move that is actually played, human or engine, goes through here.
  const playMove = (m: Move) => {
    if (!match.moved(game.position.turn)) return; // the mover's flag had already fallen
    board.current?.move(m);
    game.play(m);
  };
  const match = useMatch(game, playMove);

  // A human playing against an engine may queue one premove while the engine thinks.
  const humanColor = humanVsEngine(match.players);
  const waitingForEngine = humanColor !== null && game.status.kind === "ongoing" && !match.halt && !match.starting && game.position.turn !== humanColor;
  const pm = usePremove({ waiting: waitingForEngine, myTurn: match.canHumanMove, position: game.position, play: playMove, delayMs: animationMs });
  const premoves = useMemo(
    () => (waitingForEngine ? premoveCandidates(game.position, humanColor!) : []),
    [waitingForEngine, game.position, humanColor],
  );

  // Last-move, check, error and premove highlights follow the game record.
  useEffect(() => {
    if (editing) return board.current?.setHighlights([]);
    const last = game.moves.at(-1);
    const marks: Highlight[] = last ? [{ square: last.from, kind: "last" }, { square: last.to, kind: "last" }] : [];
    const inCheck = game.status.kind === "checkmate" || (game.status.kind === "ongoing" && game.status.check);
    if (inCheck) marks.push({ square: game.position.board.indexOf(game.position.turn === "w" ? "K" : "k"), kind: "check" });
    for (const square of match.halt?.marks ?? []) marks.push({ square, kind: "error" });
    if (pm.premove) marks.push({ square: pm.premove.from, kind: "premove" }, { square: pm.premove.to, kind: "premove" });
    board.current?.setHighlights(marks);
  }, [game.moves, game.status, game.position, match.halt, pm.premove, editing]);

  // The engine's current best move, as an arrow. Only for the position it is searching right now. Engines report
  // many times a second, so the board is only told when the arrow actually changes.
  const shownArrow = useRef("");
  useEffect(() => {
    const search = match.searches[game.position.turn];
    const best = !editing && showArrow && search?.pos === game.position ? parseUciMove(game.position, search.info.pv?.[0] ?? "") : null;
    const key = best ? moveToUci(best) : "";
    if (key === shownArrow.current) return;
    shownArrow.current = key;
    board.current?.setArrows(best ? [{ from: best.from, to: best.to, kind: "engine" }] : []);
  }, [match.searches, game.position, showArrow, editing]);

  // Never leave engines running when the page goes away.
  useEffect(() => () => match.quitEngines(), []);

  const newGame = (pos: Position = startPosition()) => {
    setEditing(null);
    pm.cancel();
    board.current?.setPosition(pos);
    if (setup.mode === "hve") board.current?.setOrientation(setup.humanSide);
    void match.begin(setup, pos);
  };

  // On launch, start the game the saved setup describes, so what is shown in Game setup is what is played.
  useEffect(() => {
    if (setup.mode !== "hvh") newGame();
  }, []);
  /** Start a game from FEN text. Returns an error message, or null when it worked. */
  const newGameFromFen = (fen: string) => {
    try {
      newGame(loadFen(fen));
      return null;
    } catch (e) {
      return (e as Error).message;
    }
  };

  /** How many half-moves to take back so that a human is to move (0 = nothing to undo). */
  const undoPlies = () => {
    for (let k = 1; k < game.positions.length; k++) {
      if (match.players[game.positions[game.positions.length - 1 - k].turn].kind === "human") return k;
    }
    return 0;
  };
  const undo = () => {
    const k = undoPlies();
    const target = game.positions[game.positions.length - 1 - k];
    pm.cancel();
    game.undo(k);
    board.current?.setPosition(target);
    match.afterUndo(target.turn);
  };

  // The board editor: the board shows the position being edited; clicking a square places the chosen piece.
  const engineGame = engineSeats(match.players).length > 0;
  const edit = (pos: Position) => {
    setEditing((e) => e && { ...e, pos });
    board.current?.setPosition(pos);
  };
  const openEditor = () => {
    if (engineGame) match.stop(); // a game with an engine ends; a human game just waits
    pm.cancel();
    const pos = { ...game.position, ep: null, halfmove: 0, fullmove: 1 }; // same pieces, counters reset
    setEditing({ pos, tool: "P" });
    board.current?.setPosition(pos);
  };
  const closeEditor = () => {
    setEditing(null);
    board.current?.setPosition(game.position);
  };

  // The eval bar follows whichever engine spoke last; scores are shown from White's point of view.
  const latest = match.newest ? match.searches[match.newest] : undefined;
  const evalScore = latest?.info.score ? whiteScore(latest.info.score, latest.pos.turn) : null;

  // The board re-renders only when its own props change, so its move handler must keep one identity. It reads the
  // newest state through a ref, and plays nothing that is not legal right now (a promotion picked from a dialog
  // that was opened for an earlier position, for example).
  const onBoardMove = useRef<(m: Move) => void>(() => {});
  onBoardMove.current = (m: Move) => {
    if (waitingForEngine) return pm.queue(m);
    pm.cancel();
    const legal = match.canHumanMove ? parseUciMove(game.position, moveToUci(m)) : null;
    if (legal) playMove(legal);
  };
  const handleBoardMove = useCallback((m: Move) => onBoardMove.current(m), []);
  const legalForBoard = editing ? NO_MOVES : match.canHumanMove ? game.legal : premoves;

  return (
    <main className="app">
      <div className="board-col">
        <div className="board-row">
          {engineGame && <EvalBar score={evalScore} flipped={flipped} />}
          <Board
            ref={board}
            initialPosition={START}
            onOrientationChange={setFlipped}
            animationMs={animationMs}
            premove={waitingForEngine}
            legalMoves={legalForBoard}
            onMove={handleBoardMove}
            onSquareClick={editing ? (s) => edit(place(editing.pos, editing.tool, s)) : undefined}
          />
        </div>
      </div>
      <SidePanel
        start={game.positions[0]}
        position={game.position}
        status={game.status}
        lans={game.lans}
        players={match.players}
        halt={match.halt}
        starting={match.starting}
        thinking={match.thinking}
        paused={match.paused}
        clocks={match.clocks}
        canUndo={undoPlies() > 0 && !match.halt && !match.starting}
        setup={<MatchSetup setup={setup} onChange={setSetup} />}
        settings={<AppearanceSettings settings={settings} onChange={changeSettings} />}
        engine={<EnginePanel players={match.players} searches={match.searches} showArrow={showArrow} onShowArrow={setShowArrow} />}
        debug={<DebugPanel position={game.position} setup={setup} onDive={newGameFromFen} />}
        editor={editing && (
          <Editor
            pos={editing.pos}
            tool={editing.tool}
            onTool={(tool) => setEditing((e) => e && { ...e, tool })}
            onChange={edit}
            onStart={() => !validatePosition(editing.pos) && newGame(editing.pos)}
            onCancel={closeEditor}
          />
        )}
        editing={editing !== null}
        premove={pm.premove && moveToUci(pm.premove)}
        onCancelPremove={pm.cancel}
        onEdit={openEditor}
        onNew={() => newGame()}
        onUndo={undo}
        onFlip={() => board.current?.flip()}
        onStop={match.stop}
        onTogglePause={match.togglePause}
        onLoadFen={newGameFromFen}
        onToggleTheme={() => changeSettings({ theme: settings.theme === "dark" ? "light" : "dark" })}
        onAbout={() => setAboutOpen(true)}
      />
      <About open={aboutOpen} onClose={() => setAboutOpen(false)} />
    </main>
  );
}
