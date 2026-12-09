# Rust UCI Chess Engine

A chess engine written from scratch in Rust, and a desktop board to play against it and watch it think.

- **The engine** (`engine/`) is a UCI program with no dependencies: adversarial search (negamax with alpha-beta pruning,
  quiescence search and iterative deepening) over a hand-written move generator and a heuristic evaluation.
- **The frontend** (the rest of the repo) is a desktop chess board for testing UCI engines. It plays human vs human,
  human vs engine and engine vs engine, checks every move an engine makes against its own rules, and shows what the
  engine says while it thinks. It is Tauri v2 (Rust shell) + React + TypeScript + Vite; the board, the pieces and the
  rules (move generation, check, mate, draws, FEN, perft) are written from scratch. **No engine is bundled in the app**:
  you choose an executable, such as ours.

Team: [Lankonk](https://github.com/Lankonk) and [JuliaRojasPe](https://github.com/JuliaRojasPe).

## The engine

- **Board and moves:** an 8×8 mailbox board, copy-make, moves packed into 32 bits. Pseudo-legal move generation (castling,
  en passant, promotions) followed by a legality filter, verified with perft against known node counts.
- **Search:** negamax with fail-hard alpha-beta and iterative deepening. A quiescence search follows captures and
  promotions past the horizon (with stand pat; all legal moves when in check). Checks are extended by one ply.
- **Move ordering:** the previous iteration's best move first at the root, then captures and promotions by MVV-LVA, then
  two killer moves per ply, then the history heuristic.
- **Evaluation:** material plus piece-square tables, with a separate king table for the endgame (switched by the
  material left on the board). Scores are relative to the side to move.
- **Results:** checkmate and stalemate, mate scores reported as `score mate N` (shortest mate preferred), the 50-move
  rule and repetition (a position that already occurred in the game or the search counts as a draw).
- **Time:** `go movetime`, `go wtime/btime/winc/binc/movestogo`, `go depth`, `go infinite` and `stop`. The search runs in
  its own thread; a soft limit decides whether to start another depth and a hard limit aborts the current one.
- **Opening book:** 67 short lines, looked up by a Zobrist hash of the position, with a weighted random choice. It is
  skipped during `go infinite`.
- **UCI options:** `OwnBook` (on by default) turns the book on or off. `Hash` is accepted but has no effect yet: the
  transposition table is not implemented.
- **Also:** `go perft N` (move-by-move counts, used by the frontend's *Debug → Perft*).

At about 2 million nodes per second it reaches depth 7–8 in a few seconds in the middlegame and deeper in the endgame.
Each extra ply costs about 5–7 times more time, so in the GUI a time limit (*Time per move* or a clock) gives more
predictable waits than *Fixed depth*.

## On the board

- Move by clicking or dragging (a drag starts after 3 px; dropping off the board returns the piece). Touch works too.
- **Right-click** a square to draw a circle, right-drag to draw an arrow (draw it again to remove it). A left click on an
  empty square, or any move, clears them. The engine's best move is shown as a different, thicker blue arrow.
- **Premoves:** against an engine, choose a move while it is thinking. It is played as soon as it is your turn, if it is still
  legal. *Cancel premove* removes it.
- **Edit position** opens the board editor: place and remove pieces, set the side to move and castling rights, and start a
  game from the result. Illegal setups are refused with a reason.
- *Appearance* has six board color themes and the animation settings (off, or 0 to 800 ms per move). Themes are only CSS
  variables in `src/themes.css`, so adding one is a block of colors plus one line in `src/ui/settings.ts`.

## Cómo correrlo

**The engine** (`engine/`, a UCI program with no dependencies) needs only [Rust](https://rustup.rs):

```bash
cd engine
cargo build --release          # builds engine/target/release/engine
```

Or with Docker, without installing Rust. The engine speaks UCI on stdin/stdout, so run it interactively and type
UCI commands such as `uci`, `isready`, `position startpos`, `go depth 5`, `quit`:

```bash
docker compose build
docker compose run --rm engine
```

**The frontend** (the desktop board) needs [Node.js](https://nodejs.org) 22.18 or newer, Rust, and the Tauri
prerequisites for your system (on macOS: the Xcode command line tools; on Windows: the Visual Studio C++ build tools).
In *Game setup*, pick `engine/target/release/engine` (`engine.exe` on Windows) as the engine:

```bash
npm install
npm run tauri dev
```

## Try it without your engine

`mock-engine/mock-engine.ts` is a small UCI program that plays random legal moves (it is a test stub, not a real engine).
In *Game setup*, choose *Human vs engine* and enter its path (or use Browse). Its options include `Misbehave`
(`illegal`, `nullmove`, `crash`, `hang`) and `PerftBug`, which let you see how the frontend reports a faulty engine.
It starts with `#!/usr/bin/env node`, so `node` must be on the PATH of the app (start the app from a terminal).

## Use your engine

Any executable that speaks UCI over stdin/stdout works. Pick it in *Game setup*, press *Load options* to see the options it
reports (they are sent with `setoption` when a game starts), and choose a think limit: time per move, fixed depth, or a
clock with increment. If the engine plays an illegal move, crashes, or does not answer in time, the game stops and the
details (what was sent and what came back) are shown. *Debug → Perft* counts a position with the built-in move generator
and compares it with your engine's `go perft N`, move by move. See [ARCHITECTURE.md](ARCHITECTURE.md) for how the
frontend and the engine talk.

## Tests

```bash
cd engine && cargo test       # the engine: board and FEN, move generation and perft, evaluation, book, time, UCI
npm test                      # rules (including perft against known counts), UCI client, clocks, license data
cd src-tauri && cargo test    # the Rust process manager
npm run licenses:check        # THIRD_PARTY.md and the About screen are up to date
```

## License

The code in this repository is under the [MIT license](LICENSE).

The program has no network access and bundles no font, image, sound or engine from anyone else; the piece drawings and the
app icon are original. It depends on third-party packages, all under MIT, Apache-2.0, BSD or ISC (a few permissive extras
and seven MPL-2.0 packages are named and explained). They are listed with their versions, licenses and URLs in
[THIRD_PARTY.md](THIRD_PARTY.md) and in the app's *About* screen. After changing a dependency, run `npm run licenses`.
