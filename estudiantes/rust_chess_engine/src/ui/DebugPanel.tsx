import { useEffect, useRef, useState } from "react";
import { comparePerft, rowsDiffer, runOwnPerft } from "../debug/perft.ts";
import type { PerftRow } from "../debug/perft.ts";
import type { Setup } from "../game/setup.ts";
import { makeMove, parseUciMove, toFen } from "../rules/index.ts";
import type { Position } from "../rules/index.ts";
import type { UciEngine } from "../uci/engine.ts";
import { launchEngine } from "../uci/launch.ts";
import { NumberInput } from "./NumberInput.tsx";
import { engineLog, useEngineLog } from "../uci/log.ts";
import type { LogEntry } from "../uci/log.ts";
import type { PerftOutput } from "../uci/protocol.ts";

const NAMES: Record<string, string> = { w: "White engine", b: "Black engine", perft: "Perft engine", probe: "Load options" };
const ARROWS: Record<LogEntry["dir"], string> = { tx: "→", rx: "←", err: "!", sys: "#" };
const formatLine = (e: LogEntry) => `${new Date(e.time).toISOString().slice(14, 23)} ${ARROWS[e.dir]} ${e.text}`;

/** The raw UCI conversation with each engine: → sent, ← received, ! stderr, # our own notes. */
function LogView() {
  const entries = useEngineLog();
  const [tab, setTab] = useState("");
  const [hideInfo, setHideInfo] = useState(true);
  const box = useRef<HTMLDivElement>(null);
  const stuck = useRef(true); // keep showing the newest line unless the user scrolled up

  const engines = Object.keys(NAMES).filter((key) => entries.some((e) => e.engine === key));
  const active = engines.includes(tab) ? tab : engines[0];
  const lines = entries.filter((e) => e.engine === active && !(hideInfo && e.dir === "rx" && e.text.startsWith("info ")));
  useEffect(() => {
    const el = box.current;
    if (el && stuck.current) el.scrollTop = el.scrollHeight;
  });

  if (engines.length === 0) return <div className="muted">Nothing yet. Start a game with an engine.</div>;
  return (
    <div className="log-view">
      <div className="row">
        {engines.map((key) => (
          <button key={key} className={key === active ? "on" : ""} onClick={() => setTab(key)}>{NAMES[key]}</button>
        ))}
      </div>
      <div
        ref={box}
        className="log"
        onScroll={(e) => { stuck.current = e.currentTarget.scrollHeight - e.currentTarget.scrollTop - e.currentTarget.clientHeight < 24; }}
      >
        {lines.slice(-400).map((e, i) => <div key={i} className={e.dir}>{formatLine(e)}</div>)}
      </div>
      <div className="row">
        <label className="muted"><input type="checkbox" checked={hideInfo} onChange={(e) => setHideInfo(e.target.checked)} /> Hide info lines</label>
        <button onClick={() => navigator.clipboard.writeText(lines.map(formatLine).join("\n"))}>Copy</button>
        <button onClick={() => engineLog.clear()}>Clear</button>
      </div>
    </div>
  );
}

interface PerftResult {
  fen: string;
  depth: number;
  ours: PerftOutput["moves"];
  oursTotal: number | null;
  theirs: PerftOutput | null;
  engineName?: string;
  error?: string;
}

/** Count the current position with our own move generator and, if an engine is chosen, with `go perft`; compare. */
function PerftTool({ position, setup, onDive }: { position: Position; setup: Setup; onDive(fen: string): string | null }) {
  const [depth, setDepth] = useState(3);
  const [choice, setChoice] = useState("none");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<PerftResult | null>(null);
  const job = useRef({ cancelled: false, stop() {} }); // the run in progress
  const cancel = () => {
    job.current.cancelled = true;
    job.current.stop();
    setBusy(false);
  };
  useEffect(() => cancel, []); // closing the panel cancels a run

  const engines = setup.engines.map((cfg, i) => ({ cfg, i })).filter(({ cfg }) => cfg.path);

  async function run() {
    const fen = toFen(position);
    let engine: UciEngine | null = null;
    let own: ReturnType<typeof runOwnPerft> | null = null;
    const me = (job.current = { cancelled: false, stop: () => { own?.cancel(); engine?.kill(); } });
    const current = () => !me.cancelled;
    setBusy(true);
    setResult({ fen, depth, ours: [], oursTotal: null, theirs: null });
    try {
      const rows: PerftOutput["moves"] = [];
      own = runOwnPerft(fen, depth, (move, count) => {
        rows.push([move, count]);
        if (current()) setResult((r) => r && { ...r, ours: [...rows] });
      });
      const total = await own.done;
      if (!current()) return;
      setResult((r) => r && { ...r, oursTotal: total });
      if (choice !== "none") {
        engine = await launchEngine({ label: "perft", title: "Perft engine", cfg: setup.engines[Number(choice)] });
        const theirs = await engine.perft(fen, depth);
        if (current()) setResult((r) => r && { ...r, theirs, engineName: engine?.name });
      }
    } catch (e) {
      if (current()) setResult((r) => r && { ...r, error: (e as Error).message });
    } finally {
      void engine?.quit();
      if (current()) setBusy(false);
    }
  }

  /** Move into a differing root move: load the position after it, and count one ply less. */
  function dive(move: string) {
    const m = parseUciMove(position, move);
    if (!m || onDive(toFen(makeMove(position, m))) !== null) return;
    setDepth((d) => Math.max(1, d - 1));
    setResult(null);
  }

  const rows: PerftRow[] = !result ? [] : result.theirs
    ? comparePerft(result.ours, result.theirs.moves)
    : result.ours.map(([move, ours]) => ({ move, ours, theirs: null }));
  const differing = rows.filter(rowsDiffer).length;
  const totalsDiffer = result?.theirs && result.oursTotal !== null && result.theirs.total !== result.oursTotal;

  return (
    <div className="perft-tool">
      <div className="muted">Position: {toFen(position)}</div>
      <div className="row">
        <label>Depth <NumberInput min={1} max={6} value={depth} onChange={setDepth} /></label>
        <select value={choice} aria-label="Compare with" onChange={(e) => setChoice(e.target.value)}>
          <option value="none">Our count only</option>
          {engines.map(({ cfg, i }) => <option key={i} value={i}>Compare with engine {i + 1}: {cfg.name || cfg.path.split("/").pop()}</option>)}
        </select>
        {busy ? <button onClick={cancel}>Cancel</button> : <button onClick={run}>Run perft</button>}
      </div>
      {result?.error && <div className="error" role="alert">{result.error}</div>}
      {result && (
        <>
          <div className="perft-summary">
            Total: ours {result.oursTotal ?? "…"}
            {result.theirs && <> · engine {result.theirs.total ?? "not reported"} {totalsDiffer || differing ? "✗" : "✓"}</>}
            {result.theirs && differing > 0 && <> · {differing} move{differing === 1 ? "" : "s"} differ</>}
            {result.theirs && result.engineName && <span className="muted"> ({result.engineName})</span>}
          </div>
          <div className="perft-table">
            <table>
              <thead><tr><th>Move</th><th>Ours</th>{result.theirs && <th>Engine</th>}<th /></tr></thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={r.move} className={result.theirs && rowsDiffer(r) ? "differs" : ""}>
                    <td>{r.move}</td>
                    <td>{r.ours ?? "illegal for us"}</td>
                    {result.theirs && <td>{r.theirs ?? "missing"}</td>}
                    <td>{result.theirs && rowsDiffer(r) && r.ours !== null && r.theirs !== null && depth > 1 && <button onClick={() => dive(r.move)}>Dive</button>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}

export function DebugPanel({ position, setup, onDive }: { position: Position; setup: Setup; onDive(fen: string): string | null }) {
  return (
    <div className="debug">
      <h4>UCI log</h4>
      <LogView />
      <h4>Perft</h4>
      <PerftTool position={position} setup={setup} onDive={onDive} />
    </div>
  );
}
