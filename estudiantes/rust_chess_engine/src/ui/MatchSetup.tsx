import { useState } from "react";
import type { EngineConfig, Mode, Setup } from "../game/setup.ts";
import type { ThinkLimit } from "../uci/limit.ts";
import { pickExecutable } from "../uci/pick.ts";
import { probeEngine } from "../uci/probe.ts";
import type { UciOption } from "../uci/protocol.ts";
import { NumberInput } from "./NumberInput.tsx";

/** Changes are passed as updaters, so a slow async result never overwrites edits made meanwhile. */
type Update<T> = (change: (current: T) => T) => void;

function OptionControl({ option, value, onChange }: { option: UciOption; value: string; onChange(v: string): void }) {
  switch (option.type) {
    case "check":
      return <input type="checkbox" checked={value === "true"} onChange={(e) => onChange(String(e.target.checked))} />;
    case "spin":
      return <input type="number" min={option.min} max={option.max} value={value} onChange={(e) => onChange(e.target.value)} />;
    case "combo":
      return (
        <select value={value} onChange={(e) => onChange(e.target.value)}>
          {option.vars.map((v) => <option key={v}>{v}</option>)}
        </select>
      );
    case "string":
      return <input type="text" value={value} onChange={(e) => onChange(e.target.value)} />;
    case "button":
      return null; // a button only means something to a running engine
  }
}

const FRESH: Record<ThinkLimit["kind"], ThinkLimit> = {
  movetime: { kind: "movetime", ms: 1000 },
  depth: { kind: "depth", depth: 8 },
  clock: { kind: "clock", baseMs: 300_000, incMs: 3000 },
};

function LimitEditor({ limit, onChange }: { limit: ThinkLimit; onChange(l: ThinkLimit): void }) {
  return (
    <div className="row">
      <select value={limit.kind} aria-label="Think limit" onChange={(e) => onChange(FRESH[e.target.value as ThinkLimit["kind"]])}>
        <option value="movetime">Time per move</option>
        <option value="depth">Fixed depth</option>
        <option value="clock">Clock + increment</option>
      </select>
      {limit.kind === "movetime" && <label>ms <NumberInput min={1} value={limit.ms} onChange={(ms) => onChange({ ...limit, ms })} /></label>}
      {limit.kind === "depth" && <label>plies <NumberInput min={1} value={limit.depth} onChange={(depth) => onChange({ ...limit, depth })} /></label>}
      {limit.kind === "clock" && (
        <>
          <label>min <NumberInput min={0.05} step={0.05} value={limit.baseMs / 60_000} onChange={(m) => onChange({ ...limit, baseMs: m * 60_000 })} /></label>
          <label>+ s <NumberInput min={0} step={0.5} value={limit.incMs / 1000} onChange={(s) => onChange({ ...limit, incMs: s * 1000 })} /></label>
        </>
      )}
    </div>
  );
}

function EngineSetup({ title, cfg, update }: { title: string; cfg: EngineConfig; update: Update<EngineConfig> }) {
  const [note, setNote] = useState<{ ok: boolean; text: string } | null>(null);
  const [busy, setBusy] = useState(false);
  // A different engine has different options, so nothing learned about the old one carries over.
  const setPath = (path: string) => update((c) => ({ ...c, path, name: "", options: [], values: {} }));
  const set = (change: Partial<EngineConfig>) => update((c) => ({ ...c, ...change }));

  async function browse() {
    try {
      const path = await pickExecutable();
      if (path) setPath(path);
    } catch {
      setNote({ ok: false, text: "The file dialog only works in the desktop app. Type the path instead." });
    }
  }

  async function loadOptions() {
    const path = cfg.path;
    setBusy(true);
    setNote(null);
    try {
      const { name, options } = await probeEngine(path);
      update((c) => (c.path === path ? { ...c, name, options } : c)); // ignore it if the path changed meanwhile
      setNote({ ok: true, text: `${name}: ${options.length} options` });
    } catch (e) {
      setNote({ ok: false, text: (e as Error).message });
    } finally {
      setBusy(false);
    }
  }

  const shown = cfg.options.filter((o) => o.type !== "button");
  return (
    <div className="engine-setup">
      <strong>{title}</strong>
      <div className="row">
        <input
          type="text" className="grow" placeholder="Path to a UCI engine" aria-label={`${title} path`}
          value={cfg.path} spellCheck={false} onChange={(e) => setPath(e.target.value)}
        />
        <button onClick={browse}>Browse…</button>
        <button onClick={loadOptions} disabled={busy || !cfg.path}>{busy ? "Loading…" : "Load options"}</button>
      </div>
      {note && <div className={note.ok ? "muted" : "error"}>{note.text}</div>}
      {shown.length > 0 && (
        <details className="options">
          <summary>{cfg.name || title} options ({shown.length})</summary>
          {shown.map((o) => (
            <label key={o.name} className="option">
              <span>{o.name}</span>
              <OptionControl option={o} value={cfg.values[o.name] ?? o.default} onChange={(v) => update((c) => ({ ...c, values: { ...c.values, [o.name]: v } }))} />
            </label>
          ))}
        </details>
      )}
      <LimitEditor limit={cfg.limit} onChange={(limit) => set({ limit })} />
    </div>
  );
}

export function MatchSetup({ setup, onChange }: { setup: Setup; onChange: Update<Setup> }) {
  const set = (change: Partial<Setup>) => onChange((s) => ({ ...s, ...change }));
  const engine = (i: 0 | 1): Update<EngineConfig> => (change) =>
    onChange((s) => ({ ...s, engines: i === 0 ? [change(s.engines[0]), s.engines[1]] : [s.engines[0], change(s.engines[1])] }));
  return (
    <div className="setup">
      <div className="row">
        <select value={setup.mode} aria-label="Mode" onChange={(e) => set({ mode: e.target.value as Mode })}>
          <option value="hvh">Human vs human</option>
          <option value="hve">Human vs engine</option>
          <option value="eve">Engine vs engine</option>
        </select>
        {setup.mode === "hve" && (
          <select value={setup.humanSide} aria-label="Your side" onChange={(e) => set({ humanSide: e.target.value as "w" | "b" })}>
            <option value="w">You play White</option>
            <option value="b">You play Black</option>
          </select>
        )}
      </div>
      {setup.mode === "hve" && <EngineSetup title="Engine" cfg={setup.engines[0]} update={engine(0)} />}
      {setup.mode === "eve" && (
        <>
          <EngineSetup title="White engine" cfg={setup.engines[0]} update={engine(0)} />
          <EngineSetup title="Black engine" cfg={setup.engines[1]} update={engine(1)} />
          <label className="row">
            Delay between moves (ms) <NumberInput min={0} step={100} value={setup.delayMs} onChange={(delayMs) => set({ delayMs })} />
          </label>
        </>
      )}
      <div className="muted">Changes apply to the next new game.</div>
    </div>
  );
}
