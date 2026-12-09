import type { PerftOutput } from "../uci/protocol.ts";

export interface PerftRow { move: string; ours: number | null; theirs: number | null }

/** Line up our per-move counts with an engine's. A move only one side printed has `null` for the other. */
export function comparePerft(ours: PerftOutput["moves"], theirs: PerftOutput["moves"]): PerftRow[] {
  const rows = new Map<string, PerftRow>();
  for (const [move, count] of ours) rows.set(move, { move, ours: count, theirs: null });
  for (const [move, count] of theirs) rows.set(move, { move, ours: rows.get(move)?.ours ?? null, theirs: count });
  return [...rows.values()].sort((a, b) => a.move.localeCompare(b.move));
}

export const rowsDiffer = (r: PerftRow) => r.ours !== r.theirs;

/** What the perft worker sends back while it counts. */
export type PerftMessage =
  | { kind: "row"; move: string; count: number }
  | { kind: "done"; total: number }
  | { kind: "error"; message: string };

/**
 * Count `fen` to `depth` with our own move generator, off the main thread so the window stays responsive.
 * `onRow` is called as each root move finishes; `cancel()` stops the work.
 */
export function runOwnPerft(fen: string, depth: number, onRow: (move: string, count: number) => void) {
  const worker = new Worker(new URL("./perftWorker.ts", import.meta.url), { type: "module" });
  const done = new Promise<number>((resolve, reject) => {
    worker.onmessage = (e: MessageEvent<PerftMessage>) => {
      if (e.data.kind === "row") onRow(e.data.move, e.data.count);
      else if (e.data.kind === "done") resolve(e.data.total);
      else reject(new Error(e.data.message));
      if (e.data.kind !== "row") worker.terminate();
    };
    worker.onerror = (e) => reject(new Error(e.message));
  });
  worker.postMessage({ fen, depth });
  return { done, cancel: () => worker.terminate() };
}
