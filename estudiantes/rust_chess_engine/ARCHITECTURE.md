# Architecture: the UCI boundary

The frontend never links to an engine. An engine is a separate program that speaks UCI over stdin and stdout, and
everything that crosses the boundary is **a line of text**.

```
React UI ── useMatch ── UciEngine ── Bridge ══ Tauri IPC ══ Rust Engines ── engine process
 panels    game flow    UCI client   3 calls                 pipes only      (your engine)
```

## Who knows what

- **Rust** (`src-tauri/src/engine.rs`): starts the program at the path chosen in the UI (no shell, no arguments), writes
  lines to its stdin, reads its stdout and stderr, and reports when it exits. It does not parse UCI. It kills engines on
  stop, window close, page reload and app exit.
- **Bridge** (`src/uci/bridge.ts`): `start(id, path, onEvent)`, `send(id, line)`, `stop(id)`. Events are `line`, `stderr`
  and `exit`, delivered in order over one Tauri Channel per engine.
- **UciEngine** (`src/uci/engine.ts`): the protocol. Handshake (`uci`→`uciok`, `isready`→`readyok`), `ucinewgame`,
  `setoption`, `position`/`go`/`stop`/`quit`, and parsing of `id`, `option`, `info`, `bestmove` (`protocol.ts`). Every
  wait has a timeout, and a dead process fails every pending wait.
- **Match** (`src/game/useMatch.ts`): who plays which side, clocks, think limits. On an engine's turn it sends the position
  and `go`, then checks the reply.
- **Rules** (`src/rules`): the only judge of legality, for humans and engines alike.

## Rules of the boundary

- **Trust nothing.** Every `bestmove` is checked with `parseUciMove` against our own legal-move generator. An illegal move
  (or `0000`) stops the game and shows the raw reply, the exact commands sent, the FEN and the legal moves.
- **Stateless engine.** Each search is preceded by the full position: `position startpos moves …` or `position fen …`.
- **Bounded waits.** `bestmove` gets the move time plus 5 s (depth searches: 120 s); then we send `stop` and wait 2 s more.
  After that, or on a crash, the game halts with the reason. A flagged clock ends the game too.
- **Process hygiene.** One process per engine, with an id that is never reused. Engines are quit when a game ends and
  killed if they ignore `quit`.

## Seams for testing

`mock-engine/mock-engine.ts` is a stand-in engine. `NodeBridge` (`src/uci/testing.ts`) runs real processes without Tauri,
and a page outside Tauri can provide a bridge as `window.__chessBridge`.
