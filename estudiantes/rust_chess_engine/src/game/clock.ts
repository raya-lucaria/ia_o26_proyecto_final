import { other } from "../rules/index.ts";
import type { Color } from "../rules/index.ts";
import type { Clocks } from "../uci/limit.ts";

/**
 * A chess clock with a base time and increment per side. A side with `Infinity` base time has no clock.
 * Pure bookkeeping: whoever uses it decides when to look at it.
 */
export class ChessClock {
  private left: Clocks;
  private running: Color | null = null;
  private since = 0;
  private readonly incMs: Clocks;
  private readonly now: () => number;

  constructor(baseMs: Clocks, incMs: Clocks, now: () => number = () => performance.now()) {
    this.left = { ...baseMs };
    this.incMs = incMs;
    this.now = now;
  }

  /** Time left for both sides right now. */
  read(): Clocks {
    const left = { ...this.left };
    if (this.running) left[this.running] -= this.now() - this.since;
    return left;
  }

  /** Run `side`'s clock (and stop whichever was running). Calling it again for the same side loses no time. */
  start(side: Color) {
    this.stop();
    this.running = side;
    this.since = this.now();
  }

  stop() {
    this.left = this.read();
    this.running = null;
  }

  /**
   * `side` has just moved: its clock stops and gets its increment, and the opponent's starts. Returns false, and
   * changes nothing more, if `side` had already run out of time: a flag is never undone by the increment.
   */
  moved(side: Color): boolean {
    this.stop();
    if (this.left[side] <= 0) return false;
    this.left[side] += this.incMs[side];
    this.start(other(side));
    return true;
  }

  /** Each side's increment (0 for a side without a clock). */
  increments(): Clocks {
    return { ...this.incMs };
  }

  /** The side that has run out of time, if any. */
  flagged(): Color | null {
    const t = this.read();
    return t.w <= 0 ? "w" : t.b <= 0 ? "b" : null;
  }
}

export function formatClock(ms: number): string {
  if (ms === Infinity) return "∞";
  const total = Math.max(0, ms);
  const minutes = Math.floor(total / 60_000), seconds = Math.floor((total % 60_000) / 1000);
  const text = `${minutes}:${String(seconds).padStart(2, "0")}`;
  return total < 10_000 ? `${text}.${Math.floor((total % 1000) / 100)}` : text;
}
