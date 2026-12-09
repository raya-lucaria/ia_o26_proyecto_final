import { useEffect, useRef, useState } from "react";
import { legalMoves, moveToUci, other, parseUciMove, squareFromName, toFen } from "../rules/index.ts";
import type { Color, Move, Position } from "../rules/index.ts";
import type { UciEngine } from "../uci/engine.ts";
import { launchEngine } from "../uci/launch.ts";
import { answerTimeoutMs, goCommand } from "../uci/limit.ts";
import type { Clocks } from "../uci/limit.ts";
import { engineLog } from "../uci/log.ts";
import { bestMoveOf, positionCommand } from "../uci/protocol.ts";
import type { Info } from "../uci/protocol.ts";
import { ChessClock, formatClock } from "./clock.ts";
import type { EngineConfig, Setup } from "./setup.ts";
import type { Game } from "./useGame.ts";

export type Player = { kind: "human" } | { kind: "engine"; cfg: EngineConfig; engine: UciEngine };
export type Players = Record<Color, Player>;

/** Why the game stopped even though the rules say it could go on. */
export interface Halt {
  kind: "result" | "error";
  text: string;
  /** Extra lines for debugging an engine (what was sent, what came back). */
  detail?: string[];
  /** Squares to mark on the board (e.g. the illegal move). */
  marks?: number[];
}

const HUMANS: Players = { w: { kind: "human" }, b: { kind: "human" } };
export const sideName = (c: Color) => (c === "w" ? "White" : "Black");
/** The colours an engine plays. */
export const engineSeats = (players: Players): Color[] => (["w", "b"] as const).filter((c) => players[c].kind === "engine");
/** The colour a human plays against an engine, if this is such a game. */
export const humanVsEngine = (players: Players): Color | null => {
  const seats = engineSeats(players);
  return seats.length === 1 && players[other(seats[0])].kind === "human" ? other(seats[0]) : null;
};

/** What an engine has reported while thinking about `pos` (its latest value for each field). */
export interface Search { pos: Position; info: Info }
export type Searches = Partial<Record<Color, Search>>;

function illegalMoveHalt(color: Color, engine: UciEngine, reply: string, pos: Position, sent: string[]): Halt {
  const text = bestMoveOf(reply);
  const legal = legalMoves(pos).map(moveToUci);
  const noMove = text === "0000" || text === "(none)" || text === "";
  const marks = [squareFromName(text.slice(0, 2)), squareFromName(text.slice(2, 4))].filter((s) => s !== null);
  return {
    kind: "error",
    text: noMove
      ? `${sideName(color)} engine returned no move ("${text}") but ${legal.length} legal moves exist`
      : `${sideName(color)} engine played an illegal move: ${text}`,
    detail: [
      `Engine: ${engine.name}`,
      `Reply: ${reply}`,
      ...sent.map((line) => `Sent: ${line}`),
      `Position: ${toFen(pos)}`,
      `Legal moves: ${legal.join(" ")}`,
    ],
    marks,
  };
}

/**
 * The clock for a game, or null if nobody plays on one. An engine on a clock limit uses it; a human
 * facing a clock engine gets the same clock; a side on a fixed time or depth has no clock.
 */
function makeClock(players: Players): ChessClock | null {
  const own = (c: Color) => {
    const p = players[c];
    return p.kind === "engine" && p.cfg.limit.kind === "clock" ? p.cfg.limit : null;
  };
  const side = (c: Color) => own(c) ?? (players[c].kind === "human" ? own(other(c)) : null);
  const [w, b] = [side("w"), side("b")];
  if (!w && !b) return null;
  return new ChessClock({ w: w?.baseMs ?? Infinity, b: b?.baseMs ?? Infinity }, { w: w?.incMs ?? 0, b: b?.incMs ?? 0 });
}

/**
 * Runs a game between the players: starts and stops engines, asks the engine for its move on its turn,
 * checks every engine move against the rules, and keeps the clock. The game record itself lives in `game`.
 */
export function useMatch(game: Game, playMove: (m: Move) => void) {
  const [players, setPlayers] = useState<Players>(HUMANS);
  const [halt, setHalt] = useState<Halt | null>(null);
  const [starting, setStarting] = useState(false);
  const [thinking, setThinking] = useState(false);
  const [paused, setPaused] = useState(false);
  const [clocks, setClocks] = useState<Clocks | null>(null);
  // What each engine has said, and whose search reported last. Engines can send hundreds of info lines a
  // second, so they are collected in `latest` and published to React at most ten times a second.
  const [view, setView] = useState<{ searches: Searches; newest: Color | null }>({ searches: {}, newest: null });
  const latest = useRef({ ...view });
  const publishTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const clock = useRef<ChessClock | null>(null);
  const delayMs = useRef(0); // engine vs engine: how long to hold each move back
  const generation = useRef(0); // bumped by every new game, so late async results can be dropped
  const reviving = useRef(false);
  const playersRef = useRef(players);
  playersRef.current = players;
  const playMoveRef = useRef(playMove);
  playMoveRef.current = playMove;

  const ongoing = game.status.kind === "ongoing" && halt === null;
  const running = ongoing && !paused; // engines think and clocks tick only while running
  const stopGame = (h: Halt) => setHalt((current) => current ?? h);
  const quitEngines = () => {
    for (const p of Object.values(playersRef.current)) if (p.kind === "engine") void p.engine.quit();
  };

  const publish = () => {
    publishTimer.current ??= setTimeout(() => {
      publishTimer.current = null;
      setView({ ...latest.current });
    }, 100);
  };
  /** Forget the searches shown so far (`pos` given: a new search of that position is starting for `color`). */
  const resetSearch = (color?: Color, pos?: Position) => {
    const l = latest.current;
    l.searches = color && pos ? { ...l.searches, [color]: { pos, info: {} } } : {};
    if (!color) l.newest = null;
    publish();
  };
  /** An `info` line from the engine playing `color`: keep the newest value of each field of its main line. */
  const report = (color: Color, info: Info) => {
    const l = latest.current, current = l.searches[color];
    if (!current || info.string !== undefined || (info.multipv ?? 1) !== 1) return;
    l.searches = { ...l.searches, [color]: { pos: current.pos, info: { ...current.info, ...info } } };
    l.newest = color;
    publish();
  };
  const launch = (color: Color, cfg: EngineConfig) =>
    launchEngine({
      label: color,
      title: `${sideName(color)} engine`,
      cfg,
      onInfo: (info) => report(color, info),
      onCrash: (text) => stopGame({ kind: "error", text }),
    });

  /**
   * Start engines for these colours, all at once. Resolves to null if a newer game began meanwhile; rejects if any
   * failed. Either way no engine is left running.
   */
  async function launchSeats(seats: Color[], configFor: (c: Color) => EngineConfig, nameSides: boolean) {
    const gen = generation.current;
    const results = await Promise.allSettled(seats.map((c) =>
      launch(c, configFor(c)).catch((e: Error) => {
        throw new Error(nameSides ? `${sideName(c)} engine: ${e.message}` : e.message);
      })));
    const engines = results.flatMap((r) => (r.status === "fulfilled" ? [r.value] : []));
    const failure = results.find((r) => r.status === "rejected");
    if (!failure && gen === generation.current) return engines;
    engines.forEach((e) => e.kill());
    if (failure && gen === generation.current) throw failure.reason;
    return null;
  }

  /** Start a new game from `start` with the players described by `setup`. */
  async function begin(setup: Setup, start: Position) {
    const gen = ++generation.current;
    quitEngines();
    clock.current = null;
    setClocks(null);
    setHalt(null);
    setThinking(false);
    setStarting(false); // an engine launch still pending from an earlier game no longer counts
    setPlayers(HUMANS);
    setPaused(false);
    resetSearch();
    engineLog.clear();
    delayMs.current = setup.mode === "eve" ? setup.delayMs : 0;
    game.reset(start);
    if (setup.mode === "hvh") return;

    // Which colours the engines play, and which configuration each uses.
    const seats: Color[] = setup.mode === "eve" ? ["w", "b"] : [setup.humanSide === "w" ? "b" : "w"];
    const configFor = (c: Color) => (setup.mode === "eve" && c === "b" ? setup.engines[1] : setup.engines[0]);
    const missing = seats.filter((c) => !configFor(c).path.trim());
    if (missing.length > 0) {
      const which = setup.mode === "eve" ? missing.map((c) => `the ${sideName(c)} engine`).join(" and ") : "the engine";
      stopGame({ kind: "error", text: `Choose a path for ${which} in Game setup, then press New game.` });
      return;
    }
    setStarting(true);
    try {
      const engines = await launchSeats(seats, configFor, setup.mode === "eve");
      if (!engines) return;
      const next: Players = { ...HUMANS };
      seats.forEach((c, i) => { next[c] = { kind: "engine", cfg: configFor(c), engine: engines[i] }; });
      clock.current = makeClock(next);
      setPlayers(next);
      setPaused(setup.mode === "eve"); // engine vs engine waits for the Start button
    } catch (e) {
      if (gen === generation.current) stopGame({ kind: "error", text: `Could not start the engine: ${(e as Error).message}` });
    } finally {
      if (gen === generation.current) setStarting(false);
    }
  }

  /** An engine's process ended (the game finished and we quit it); start it again so play can continue. */
  async function revive(color: Color) {
    const player = playersRef.current[color];
    if (player.kind !== "engine" || reviving.current) return;
    reviving.current = true;
    try {
      const [engine] = (await launchSeats([color], () => player.cfg, false)) ?? [];
      if (engine) setPlayers((current) => ({ ...current, [color]: { ...player, engine } }));
    } catch (e) {
      stopGame({ kind: "error", text: `Could not restart the engine: ${(e as Error).message}` });
    } finally {
      reviving.current = false;
    }
  }

  // The game is over (or halted): shut the engines down.
  useEffect(() => {
    if (!ongoing) quitEngines();
  }, [ongoing]);

  // Run the clock while the game is running (also starts it when a new game's engines are ready), and notice a flag.
  useEffect(() => {
    const c = clock.current;
    if (!c) return;
    if (!running) {
      c.stop();
      setClocks(c.read());
      return;
    }
    c.start(game.position.turn);
    const tick = () => {
      const now = c.read();
      // Only re-render when the clock text changes: once a second, ten times a second below ten seconds.
      setClocks((shown) => (shown && formatClock(shown.w) === formatClock(now.w) && formatClock(shown.b) === formatClock(now.b) ? shown : now));
      const flagged = c.flagged();
      if (flagged) stopGame({ kind: "result", text: `${sideName(flagged)} loses on time` });
    };
    tick();
    const timer = setInterval(tick, 100);
    return () => clearInterval(timer);
  }, [running, players]);

  // When it is an engine's turn, ask it for a move and check that the move is legal.
  useEffect(() => {
    const pos = game.position, color = pos.turn, player = players[color];
    if (!running || player.kind !== "engine") return;
    if (!player.engine.alive) {
      void revive(color);
      return;
    }
    const { engine, cfg } = player;
    const times = clock.current?.read();
    const sent = [positionCommand(game.positions[0], game.moves), goCommand(cfg.limit, times, clock.current?.increments())];
    let cancelled = false;
    let hold: ReturnType<typeof setTimeout> | undefined;
    resetSearch(color, pos);
    setThinking(true);
    engine.search(sent[0], sent[1], answerTimeoutMs(cfg.limit, times, color)).then(
      (reply) => {
        if (cancelled) return;
        const move = parseUciMove(pos, bestMoveOf(reply));
        if (!move) return stopGame(illegalMoveHalt(color, engine, reply, pos, sent));
        clock.current?.stop(); // holding the move back is not thinking time
        hold = setTimeout(() => playMoveRef.current(move), delayMs.current);
      },
      (e: Error) => {
        if (!cancelled) stopGame({ kind: "error", text: `${sideName(color)} engine (${engine.name}) failed: ${e.message}` });
      },
    );
    return () => {
      cancelled = true;
      clearTimeout(hold);
      setThinking(false);
      engine.cancel();
    };
  }, [game.position, running, players]);

  return {
    players,
    halt,
    starting,
    thinking,
    paused,
    clocks,
    /** What each engine has said while thinking, and which of them spoke last. */
    searches: view.searches,
    newest: view.newest,
    begin,
    /** Engine vs engine: start, pause or resume. */
    togglePause: () => setPaused((p) => !p),
    /** The user may move now: the game is on, and it is a human's turn. */
    canHumanMove: ongoing && !starting && players[game.position.turn].kind === "human",
    stop: () => stopGame({ kind: "result", text: "Game stopped" }),
    /**
     * Call before playing every move: the mover's clock stops and gets its increment. Returns false (and ends the
     * game) if the mover had already run out of time, in which case the move must not be played.
     */
    moved: (mover: Color) => {
      if (clock.current?.moved(mover) === false) {
        stopGame({ kind: "result", text: `${sideName(mover)} loses on time` });
        return false;
      }
      return true;
    },
    /** After taking moves back: the clock keeps its time but runs for the side to move. */
    afterUndo: (turn: Color) => clock.current?.start(turn),
    /** Kill every engine (call when the app's window goes away). */
    quitEngines,
  };
}
