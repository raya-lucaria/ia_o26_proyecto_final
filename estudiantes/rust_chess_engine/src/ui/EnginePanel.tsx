import { engineSeats, sideName } from "../game/useMatch.ts";
import type { Players, Search } from "../game/useMatch.ts";
import type { Color } from "../rules/index.ts";
import { formatCount, formatPv, formatScore, whiteScore } from "../uci/format.ts";

const dash = "–";

function Stats({ color, name, search }: { color: Color; name: string; search?: Search }) {
  const info = search?.info;
  const score = info?.score ? whiteScore(info.score, color) : null;
  const pv = search && info?.pv ? formatPv(search.pos, info.pv) : null;
  return (
    <section className="engine-stats">
      <h3>{sideName(color)} engine · {name || "engine"}</h3>
      <dl>
        <div><dt>Depth</dt><dd>{info?.depth ?? dash}{info?.seldepth ? `/${info.seldepth}` : ""}</dd></div>
        <div><dt>Score</dt><dd>{score ? formatScore(score) : dash}</dd></div>
        <div><dt>Nodes</dt><dd>{info?.nodes === undefined ? dash : formatCount(info.nodes)}</dd></div>
        <div><dt>NPS</dt><dd>{info?.nps === undefined ? dash : formatCount(info.nps)}</dd></div>
        <div><dt>Time</dt><dd>{info?.time === undefined ? dash : `${(info.time / 1000).toFixed(1)}s`}</dd></div>
      </dl>
      <div className="pv">
        {pv && pv.moves.length > 0 ? pv.moves.join(" ") : dash}
        {pv?.illegal && <span className="error"> ⚠ illegal move in PV: {pv.illegal}</span>}
      </div>
    </section>
  );
}

/** What each engine reports while it thinks. Scores are shown from White's point of view. */
export function EnginePanel({ players, searches, showArrow, onShowArrow }: {
  players: Players;
  searches: Partial<Record<Color, Search>>;
  showArrow: boolean;
  onShowArrow(show: boolean): void;
}) {
  const seats = engineSeats(players);
  if (seats.length === 0) return null;
  return (
    <div className="engine-panel">
      {seats.map((c) => {
        const p = players[c];
        return <Stats key={c} color={c} name={p.kind === "engine" ? p.engine.name : ""} search={searches[c]} />;
      })}
      <label className="muted">
        <input type="checkbox" checked={showArrow} onChange={(e) => onShowArrow(e.target.checked)} /> Show the best-move arrow
      </label>
    </div>
  );
}
