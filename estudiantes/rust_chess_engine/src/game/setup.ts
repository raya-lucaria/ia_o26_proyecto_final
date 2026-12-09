import type { Color } from "../rules/index.ts";
import { readStored, writeStored } from "../storage.ts";
import type { ThinkLimit } from "../uci/limit.ts";
import type { UciOption } from "../uci/protocol.ts";

export interface EngineConfig {
  path: string;
  /** Name and options learned by "Load options", kept so values can be edited without a running engine. */
  name: string;
  options: UciOption[];
  /** Option values the user set, by option name. */
  values: Record<string, string>;
  limit: ThinkLimit;
}

export type Mode = "hvh" | "hve" | "eve";

export interface Setup {
  mode: Mode;
  /** Which colour the human plays against the engine. */
  humanSide: Color;
  /** Human vs engine uses the first. Engine vs engine: the first plays White, the second Black. */
  engines: [EngineConfig, EngineConfig];
  /** Engine vs engine: how long to hold each move back so the game can be followed by eye. */
  delayMs: number;
}

const emptyEngine = (): EngineConfig => ({
  path: "", name: "", options: [], values: {}, limit: { kind: "movetime", ms: 1000 },
});

export const defaultSetup = (): Setup => ({
  mode: "hvh", humanSide: "w", engines: [emptyEngine(), emptyEngine()], delayMs: 500,
});

const KEY = "setup";

const isObject = (v: unknown): v is Record<string, unknown> => typeof v === "object" && v !== null && !Array.isArray(v);
const positive = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v) && v > 0;
const OPTION_TYPES: readonly string[] = ["check", "spin", "combo", "button", "string"];

/** A saved think limit, or the default one if it is missing or malformed. */
function loadLimit(v: unknown): ThinkLimit {
  if (isObject(v)) {
    if (v.kind === "movetime" && positive(v.ms)) return { kind: "movetime", ms: v.ms };
    if (v.kind === "depth" && positive(v.depth)) return { kind: "depth", depth: Math.round(v.depth) };
    if (v.kind === "clock" && positive(v.baseMs) && typeof v.incMs === "number" && Number.isFinite(v.incMs) && v.incMs >= 0)
      return { kind: "clock", baseMs: v.baseMs, incMs: v.incMs };
  }
  return emptyEngine().limit;
}

/** A saved engine configuration, field by field: anything missing or malformed gets its default. */
function loadEngine(v: unknown): EngineConfig {
  const d = emptyEngine();
  if (!isObject(v)) return d;
  const values: Record<string, string> = {};
  if (isObject(v.values)) for (const [k, x] of Object.entries(v.values)) if (typeof x === "string") values[k] = x;
  const options = Array.isArray(v.options)
    ? (v.options as unknown[]).filter((o): o is UciOption =>
        isObject(o) && typeof o.name === "string" && OPTION_TYPES.includes(o.type as string) && typeof o.default === "string" && Array.isArray(o.vars))
    : d.options;
  return {
    path: typeof v.path === "string" ? v.path : d.path,
    name: typeof v.name === "string" ? v.name : d.name,
    options,
    values,
    limit: loadLimit(v.limit),
  };
}

/**
 * The setup saved last time. Every field is checked on its own, so data saved by an older version (or edited by
 * hand) can never make the app fail to start; whatever is unusable falls back to its default.
 */
export function loadSetup(): Setup {
  const d = defaultSetup();
  const saved = readStored(KEY);
  if (!isObject(saved)) return d;
  const engines = Array.isArray(saved.engines) ? saved.engines : [];
  return {
    mode: saved.mode === "hvh" || saved.mode === "hve" || saved.mode === "eve" ? saved.mode : d.mode,
    humanSide: saved.humanSide === "w" || saved.humanSide === "b" ? saved.humanSide : d.humanSide,
    engines: [loadEngine(engines[0]), loadEngine(engines[1])],
    delayMs: typeof saved.delayMs === "number" && Number.isFinite(saved.delayMs) && saved.delayMs >= 0 ? saved.delayMs : d.delayMs,
  };
}

export const saveSetup = (setup: Setup) => writeStored(KEY, setup);
