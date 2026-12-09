import { evalFraction, formatScore } from "../uci/format.ts";
import type { Score } from "../uci/protocol.ts";

/** A vertical bar showing who is ahead. `score` is from White's point of view; the bar turns with the board. */
export function EvalBar({ score, flipped }: { score: Score | null; flipped: boolean }) {
  const white = score ? evalFraction(score) : 0.5;
  const label = score ? formatScore(score) : "";
  return (
    <div className={`evalbar${flipped ? " flipped" : ""}`} role="img" aria-label={score ? `Evaluation ${label} for White` : "No evaluation yet"}>
      <div className="black" style={{ flexBasis: `${(1 - white) * 100}%` }}>{score && white < 0.5 && <span>{label}</span>}</div>
      <div className="white" style={{ flexBasis: `${white * 100}%` }}>{score && white >= 0.5 && <span>{label}</span>}</div>
    </div>
  );
}
