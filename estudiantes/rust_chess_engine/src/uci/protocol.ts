// Parsing and formatting of UCI text. No I/O here.
import { START_FEN, moveToUci, toFen } from "../rules/index.ts";
import type { Move, Position } from "../rules/index.ts";

export interface Score { kind: "cp" | "mate"; value: number; bound?: "lower" | "upper" }

/** What an engine reports while searching. Missing fields were not in the line. */
export interface Info {
  depth?: number;
  seldepth?: number;
  multipv?: number;
  score?: Score;
  nodes?: number;
  nps?: number;
  time?: number;
  hashfull?: number;
  /** Principal variation in UCI move notation. */
  pv?: string[];
  string?: string;
}

export interface UciOption {
  name: string;
  type: "check" | "spin" | "combo" | "button" | "string";
  default: string;
  min?: number;
  max?: number;
  vars: string[];
}

const NUMERIC = ["depth", "seldepth", "multipv", "nodes", "nps", "time", "hashfull"] as const;

/** Parse an "info ..." line. `pv` and `string` run to the end of the line. */
export function parseInfo(line: string): Info {
  const tokens = line.trim().split(/\s+/).slice(1);
  const info: Info = {};
  for (let i = 0; i < tokens.length; i++) {
    const key = tokens[i];
    if ((NUMERIC as readonly string[]).includes(key)) {
      info[key as (typeof NUMERIC)[number]] = Number(tokens[++i]);
    } else if (key === "score") {
      const kind = tokens[++i], value = Number(tokens[++i]);
      if ((kind === "cp" || kind === "mate") && !Number.isNaN(value)) {
        info.score = { kind, value };
        const bound = tokens[i + 1];
        if (bound === "lowerbound" || bound === "upperbound") {
          info.score.bound = bound === "lowerbound" ? "lower" : "upper";
          i++;
        }
      }
    } else if (key === "pv") {
      info.pv = tokens.slice(i + 1);
      break;
    } else if (key === "string") {
      info.string = tokens.slice(i + 1).join(" ");
      break;
    }
  }
  return info;
}

const OPTION_KEYS = ["name", "type", "default", "min", "max", "var"];
const OPTION_TYPES = ["check", "spin", "combo", "button", "string"];

/** Parse an "option name <id> type <t> [default <x>] [min <x>] [max <x>] [var <x>]..." line. Names may contain spaces. */
export function parseOption(line: string): UciOption | null {
  const parts: [key: string, value: string][] = [];
  for (const token of line.trim().split(/\s+/).slice(1)) {
    if (OPTION_KEYS.includes(token)) parts.push([token, ""]);
    else if (parts.length) parts[parts.length - 1][1] += (parts[parts.length - 1][1] ? " " : "") + token;
  }
  const get = (key: string) => parts.find(([k]) => k === key)?.[1];
  const name = get("name"), type = get("type");
  if (!name || !type || !OPTION_TYPES.includes(type)) return null;
  const number = (key: string) => (get(key) === undefined ? undefined : Number(get(key)));
  return {
    name,
    type: type as UciOption["type"],
    default: get("default") ?? "",
    min: number("min"),
    max: number("max"),
    vars: parts.filter(([k]) => k === "var").map(([, v]) => v),
  };
}

/** The move in a "bestmove e2e4 [ponder e7e5]" line ("" if there is none). */
export const bestMoveOf = (line: string) => line.trim().split(/\s+/)[1] ?? "";

export interface PerftOutput {
  /** Per-move counts, in the order the engine printed them. */
  moves: [move: string, count: number][];
  total: number | null;
}

const PERFT_MOVE = /^\s*([a-h][1-8][a-h][1-8][qrbn]?)\s*:?\s*(\d+)\s*$/;
const PERFT_TOTAL = /^\s*(?:nodes(?:\s+searched)?|total(?:\s+nodes)?)\s*[:=]?\s*(\d+)\s*$/i;

/** True for the line that ends `go perft` output: "Nodes searched: 4865609" and common variants. */
export const isPerftTotal = (line: string) => PERFT_TOTAL.test(line);

/** Read `go perft N` output: "e2e4: 20" / "e2e4 20" lines and a total line; everything else is ignored. */
export function parsePerftOutput(lines: string[]): PerftOutput {
  const moves: PerftOutput["moves"] = [];
  let total: number | null = null;
  for (const line of lines) {
    const move = PERFT_MOVE.exec(line), sum = PERFT_TOTAL.exec(line);
    if (move) moves.push([move[1], Number(move[2])]);
    else if (sum) total = Number(sum[1]);
  }
  return { moves, total };
}

/** The `position` command for a game that began at `start` and continued with `moves`. */
export function positionCommand(start: Position, moves: Move[]): string {
  const fen = toFen(start);
  const base = fen === START_FEN ? "position startpos" : `position fen ${fen}`;
  return moves.length ? `${base} moves ${moves.map(moveToUci).join(" ")}` : base;
}
