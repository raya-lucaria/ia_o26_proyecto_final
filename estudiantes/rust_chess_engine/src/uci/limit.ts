import type { Color } from "../rules/index.ts";

/** How long an engine may think: fixed time per move, fixed depth, or a clock with increment. */
export type ThinkLimit =
  | { kind: "movetime"; ms: number }
  | { kind: "depth"; depth: number }
  | { kind: "clock"; baseMs: number; incMs: number };

export interface Clocks { w: number; b: number }

/** How long past its allowance we wait for an answer before sending `stop`. */
export const ANSWER_GRACE_MS = 5_000;
/** A depth-limited search has no time bound, so give up after this long. */
export const DEPTH_SAFETY_MS = 120_000;

/** UCI has no "no clock", so a side without one is reported as having a day left. */
const MAX_CLOCK_MS = 86_400_000;

/**
 * The `go` command for an engine with this limit. With a clock, `clocks` is the time left and `increments` the
 * increment of each side, as the game's clock really has them (the two sides may differ); without `increments`
 * both sides are assumed to use this limit's increment.
 */
export function goCommand(limit: ThinkLimit, clocks?: Clocks, increments?: Clocks): string {
  switch (limit.kind) {
    case "movetime": return `go movetime ${limit.ms}`;
    case "depth": return `go depth ${limit.depth}`;
    case "clock": {
      const ms = (t: number) => Math.min(MAX_CLOCK_MS, Math.max(1, Math.round(t)));
      const inc = (t: number | undefined) => Math.max(0, Math.round(t ?? limit.incMs));
      return `go wtime ${ms(clocks!.w)} btime ${ms(clocks!.b)} winc ${inc(increments?.w)} binc ${inc(increments?.b)}`;
    }
  }
}

/** The longest we wait for `bestmove` after `go` before treating the engine as stuck. */
export function answerTimeoutMs(limit: ThinkLimit, clocks: Clocks | undefined, side: Color): number {
  switch (limit.kind) {
    case "movetime": return limit.ms + ANSWER_GRACE_MS;
    case "depth": return DEPTH_SAFETY_MS;
    case "clock": return Math.max(0, clocks![side]) + ANSWER_GRACE_MS;
  }
}
