import type { ReactNode } from "react";
import { colorOf, typeOf } from "../rules/index.ts";
import type { Piece } from "../rules/index.ts";

// Original piece drawings on a 100x100 grid. Colours come from CSS variables (see board.css).
const detail = { stroke: "var(--detail)" };
const base = <rect x="26" y="82" width="48" height="9" rx="3" />;

const SHAPES: Record<Lowercase<Piece>, ReactNode> = {
  p: (
    <>
      <path d="M50 20C57 20 62 25 62 32C62 37 59 41 55 43C61 49 65 60 65 82H35C35 60 39 49 45 43C41 41 38 37 38 32C38 25 43 20 50 20Z" />
      {base}
    </>
  ),
  r: (
    <>
      <path d="M30 82L33 46H29V22H40V30H46V22H54V30H60V22H71V46H67L70 82Z" />
      <path d="M33 46H67" fill="none" />
      {base}
    </>
  ),
  n: (
    <>
      <path d="M28 82C28 70 32 62 40 56L24 52C22 50 22 46 25 44L40 28L44 18L52 26C54 26 56 24 58 22L60 34C72 44 74 62 72 82Z" />
      <circle cx="42" cy="38" r="2.6" style={{ fill: "var(--detail)", stroke: "none" }} />
      {base}
    </>
  ),
  b: (
    <>
      <path d="M50 16C60 26 66 36 60 46C58 49 56 51 57 54C61 62 64 70 64 82H36C36 70 39 62 43 54C44 51 42 49 40 46C34 36 40 26 50 16Z" />
      <circle cx="50" cy="12" r="4.5" />
      <path d="M44 38L56 30" fill="none" style={detail} />
      {base}
    </>
  ),
  q: (
    <>
      <path d="M28 82L20 32L32 56L35 26L43 54L50 22L57 54L65 26L68 56L80 32L72 82Z" />
      {[[20, 28], [35, 22], [50, 18], [65, 22], [80, 28]].map(([x, y]) => <circle key={x} cx={x} cy={y} r="4" />)}
      {base}
    </>
  ),
  k: (
    <>
      <path d="M46 8H54V14H60V22H54V28C62 32 64 38 60 44C68 52 70 66 67 82H33C30 66 32 52 40 44C36 38 38 32 46 28V22H40V14H46Z" />
      <path d="M38 62H62" fill="none" style={detail} />
      {base}
    </>
  ),
};

/** Put once inside every <svg> that draws pieces. */
export function PieceDefs() {
  return (
    <defs>
      {(Object.keys(SHAPES) as Lowercase<Piece>[]).map((t) => (
        <symbol key={t} id={`shape-${t}`} viewBox="0 0 100 100">{SHAPES[t]}</symbol>
      ))}
    </defs>
  );
}

/** A piece filling one board unit at the origin of the current coordinate system. */
export function PieceShape({ piece }: { piece: Piece }) {
  return (
    <g className={`piece ${colorOf(piece)}`}>
      <use href={`#shape-${typeOf(piece)}`} width="1" height="1" />
    </g>
  );
}
