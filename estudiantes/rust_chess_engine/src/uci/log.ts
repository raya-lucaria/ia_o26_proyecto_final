import { useSyncExternalStore } from "react";

/** One line of the raw UCI conversation: sent (tx), received (rx), engine stderr (err) or our own notes (sys). */
export interface LogEntry { engine: string; dir: "tx" | "rx" | "err" | "sys"; text: string; time: number }

const MAX_ENTRIES = 2000;
/** When the log is full, `info` lines are dropped first, down to this many of them. */
const MIN_INFO = 300;
let entries: LogEntry[] = []; // appended in place: an engine can print thousands of lines a second
let snapshot: LogEntry[] = []; // what the viewer sees, refreshed at most 20 times a second
let snapshotStale = false;
const listeners = new Set<() => void>();
let notifyScheduled = false;

const isInfo = (e: LogEntry) => e.dir === "rx" && e.text.startsWith("info");

/**
 * Keep the log within MAX_ENTRIES. Engines print hundreds of `info` lines a second, which would quickly push out the
 * lines the log is really for (the handshake, `position`/`go`, `bestmove`, errors), so the oldest `info` lines go
 * first, then the oldest lines of any kind.
 */
export function compact(list: LogEntry[], max = MAX_ENTRIES, minInfo = MIN_INFO): LogEntry[] {
  if (list.length <= max) return list;
  let excess = list.length - max;
  const infos = list.reduce((n, e) => n + (isInfo(e) ? 1 : 0), 0);
  let dropInfo = Math.min(excess, Math.max(0, infos - minInfo));
  excess -= dropInfo;
  const kept = dropInfo > 0 ? list.filter((e) => !(isInfo(e) && dropInfo-- > 0)) : list;
  return excess > 0 ? kept.slice(excess) : kept;
}

function notify() {
  if (notifyScheduled) return;
  notifyScheduled = true;
  setTimeout(() => {
    notifyScheduled = false;
    entries = compact(entries);
    snapshotStale = true; // copied only when a viewer actually reads it
    listeners.forEach((l) => l());
  }, 50);
}

function getSnapshot() {
  if (snapshotStale) {
    snapshot = entries.slice();
    snapshotStale = false;
  }
  return snapshot;
}

export const engineLog = {
  push(engine: string, dir: LogEntry["dir"], text: string) {
    entries.push({ engine, dir, text, time: Date.now() });
    notify();
  },
  clear() {
    entries = [];
    notify();
  },
};

export const useEngineLog = () =>
  useSyncExternalStore((l) => (listeners.add(l), () => void listeners.delete(l)), getSnapshot);
