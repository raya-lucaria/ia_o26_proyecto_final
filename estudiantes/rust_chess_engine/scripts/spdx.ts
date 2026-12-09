// Classifies SPDX license expressions against this project's license policy.

/** The licenses the project allows for every dependency. */
export const ALLOWED = ["MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "ISC"];
/** Permissive licenses accepted in addition (Tauri's dependency tree needs them). */
export const EXTRA = ["Unicode-3.0", "Zlib", "0BSD", "CC0-1.0"];

/** allowed: only licenses on the allowed list; extra: also relies on an accepted extra one; exception: needs a named review. */
export type Status = "allowed" | "extra" | "exception";
const RANK: Status[] = ["allowed", "extra", "exception"];

const rankOf = (id: string) => (ALLOWED.includes(id) ? 0 : EXTRA.includes(id) ? 1 : 2);

/**
 * Classify an SPDX expression such as "MIT OR Apache-2.0" or "(MIT OR Apache-2.0) AND Unicode-3.0".
 * OR picks the best alternative, AND needs all parts, "WITH exception" counts as its base license.
 * Cargo's old "MIT/Apache-2.0" form is read as OR. Anything unrecognised is an exception.
 */
export function classify(expression: string): Status {
  const tokens = expression.replace(/\//g, " OR ").match(/\(|\)|[^\s()]+/g) ?? [];
  let at = 0;
  const peek = () => tokens[at];

  const parseOr = (): number => {
    let rank = parseAnd();
    while (peek() === "OR") { at++; rank = Math.min(rank, parseAnd()); }
    return rank;
  };
  const parseAnd = (): number => {
    let rank = parseAtom();
    while (peek() === "AND") { at++; rank = Math.max(rank, parseAtom()); }
    return rank;
  };
  const parseAtom = (): number => {
    const token = tokens[at++];
    if (token === "(") {
      const rank = parseOr();
      if (tokens[at++] !== ")") return 2; // unbalanced
      return rank;
    }
    if (token === undefined || token === ")" || token === "OR" || token === "AND") return 2;
    if (peek() === "WITH") at += 2; // skip "WITH <exception>"
    return rankOf(token);
  };

  if (tokens.length === 0) return "exception";
  const rank = parseOr();
  return at < tokens.length ? "exception" : RANK[rank]; // leftover tokens: not a valid expression
}
