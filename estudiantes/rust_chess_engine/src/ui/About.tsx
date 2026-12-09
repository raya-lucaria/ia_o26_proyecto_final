import { useEffect, useRef, useState } from "react";
import pkg from "../../package.json";
import { summarize } from "../credits.ts";
import type { Credit } from "../credits.ts";

const Rows = ({ list }: { list: Credit[] }) => (
  <table>
    <thead><tr><th>Name</th><th>Version</th><th>License</th></tr></thead>
    <tbody>
      {list.map((c) => (
        <tr key={`${c.ecosystem}${c.name}${c.version}`} title={c.url}>
          <td>{c.name}</td><td>{c.version}</td><td>{c.license}</td>
        </tr>
      ))}
    </tbody>
  </table>
);

/** The third-party licenses, from src/credits.json (made by `npm run licenses`). URLs are text: a link would navigate the app away. */
function ThirdParty() {
  const [credits, setCredits] = useState<Credit[] | null>(null);
  useEffect(() => { void import("../credits.json").then((m) => setCredits(m.default as Credit[])); }, []);
  if (!credits) return <p className="muted">Loading…</p>;
  const s = summarize(credits);
  return (
    <>
      <p>
        {s.total} packages: {s.allowed} under MIT, Apache-2.0, BSD or ISC; {s.extra} under other permissive licenses
        (Unicode-3.0, Zlib); {s.exceptions} exceptions, explained below. Hover a row to see where the package comes from.
        THIRD_PARTY.md in the source has the same list with URLs.
      </p>
      <h4>Exceptions</h4>
      <ul>
        {credits.filter((c) => c.status === "exception").map((c) => (
          <li key={`${c.ecosystem}${c.name}`}><strong>{c.name} {c.version}</strong> ({c.license}): {c.note}</li>
        ))}
      </ul>
      <h4>Direct dependencies</h4>
      <Rows list={credits.filter((c) => c.direct)} />
      <details>
        <summary>All {s.total} packages</summary>
        <Rows list={credits} />
      </details>
    </>
  );
}

/** A modal dialog with the program's own license and credits. */
export function About({ open, onClose }: { open: boolean; onClose(): void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const d = dialog.current!;
    if (open && !d.open) d.showModal();
    if (!open && d.open) d.close();
  }, [open]);

  return (
    <dialog ref={dialog} className="about" onClose={onClose} onClick={(e) => e.target === e.currentTarget && onClose()}>
      {open && (
        <div className="about-body">
          <div className="row">
            <h2 className="grow">Chess Frontend <span className="muted">v{pkg.version}</span></h2>
            <button onClick={onClose}>Close</button>
          </div>
          <p>A desktop board for testing UCI chess engines.</p>
          <ul>
            <li>The code of this program is under the MIT license. Copyright (c) 2026 the team members (see proyecto.toml).</li>
            <li>No chess engine is included: you choose the program to run.</li>
            <li>The board, the pieces, the rules and the app icon were written and drawn for this program.</li>
            <li>It uses only your system's fonts, makes no network connections and sends no data anywhere.</li>
            <li>Your settings are kept on this computer, in the app's local storage.</li>
          </ul>
          <h3>Third-party software</h3>
          <ThirdParty />
        </div>
      )}
    </dialog>
  );
}
