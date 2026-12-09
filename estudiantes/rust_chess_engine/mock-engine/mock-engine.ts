#!/usr/bin/env node
// A tiny UCI engine for testing the frontend. It plays random legal moves; it is not a real engine.
// It reuses the frontend's rules module and runs directly with Node's built-in TypeScript support.
//
// Handy options: Delay (thinking time), Seed (repeatable games), and Misbehave
// (illegal | nullmove | crash | hang) with MisbehaveAfter (answer N searches normally first).

import { createInterface } from "node:readline";
import { divide, getStatus, legalMoves, loadFen, makeMove, moveToUci, parseUciMove, squareName, startPosition } from "../src/rules/index.ts";
import type { Move, Position } from "../src/rules/index.ts";

const OPTIONS = [
  { name: "Delay", def: "100", line: "type spin default 100 min 0 max 10000" },
  { name: "Seed", def: "0", line: "type spin default 0 min 0 max 1000000" },
  { name: "Style", def: "random", line: "type combo default random var random var first var last" },
  { name: "Misbehave", def: "none", line: "type combo default none var none var illegal var nullmove var crash var hang" },
  { name: "MisbehaveAfter", def: "0", line: "type spin default 0 min 0 max 500" },
  { name: "PerftBug", def: "false", line: "type check default false" }, // makes `go perft` wrong, to test the comparison
  { name: "Debug Log", def: "false", line: "type check default false" },
  { name: "Label", def: "mock", line: "type string default mock" },
  { name: "Clear Hash", def: "", line: "type button" },
];
const opts: Record<string, string> = Object.fromEntries(OPTIONS.map((o) => [o.name, o.def]));

let pos: Position | null = startPosition();
let searches = 0; // searches started since ucinewgame
let hung = false;
let stopSearch: (() => void) | null = null; // set while a search is running
let seed = 0;

const send = (line: string) => console.log(line);
const info = (text: string) => send(`info string ${text}`);
const rand = () => (seed ? (seed = (seed * 1664525 + 1013904223) >>> 0) / 2 ** 32 : Math.random());
const pick = <T>(items: T[]): T => items[Math.floor(rand() * items.length)];

function setPosition(tokens: string[]) {
  const movesAt = tokens.indexOf("moves");
  const head = movesAt < 0 ? tokens : tokens.slice(0, movesAt);
  try {
    pos = head[0] === "startpos" ? startPosition() : loadFen(head.slice(1).join(" "));
    for (const text of movesAt < 0 ? [] : tokens.slice(movesAt + 1)) {
      const move = parseUciMove(pos, text);
      if (!move) throw new Error(`illegal move ${text}`);
      pos = makeMove(pos, move);
    }
  } catch (e) {
    info(`error: ${(e as Error).message}`);
    pos = null;
  }
}

function perft(depth: number) {
  if (!pos) return info("error: no position");
  let rows = divide(pos, depth);
  if (opts["PerftBug"] === "true") { // forget the first move and miscount the second
    rows = rows.slice(1).map(([move, count], i): [string, number] => [move, i === 0 ? count + 1 : count]);
  }
  for (const [move, count] of rows) send(`${move}: ${count}`);
  send("");
  send(`Nodes searched: ${rows.reduce((sum, [, n]) => sum + n, 0)}`);
  send("");
}

/** A destination the piece on `move.from` cannot legally reach. */
function illegalMove(moves: Move[], move: Move): string {
  const to = [...Array(64).keys()].find((s) => s !== move.from && !moves.some((m) => m.from === move.from && m.to === s))!;
  return squareName(move.from) + squareName(to);
}

function go(tokens: string[]) {
  const arg = (key: string) => Number(tokens[tokens.indexOf(key) + 1]);
  if (tokens[0] === "perft") return perft(arg("perft"));
  if (!pos) {
    info("error: no position");
    return send("bestmove 0000");
  }
  const board = pos;
  searches++;
  const misbehave = opts["Misbehave"] !== "none" && searches > Number(opts["MisbehaveAfter"]);
  if (misbehave && opts["Misbehave"] === "crash") process.exit(1);
  if (misbehave && opts["Misbehave"] === "hang") return void (hung = true);

  const moves = legalMoves(board);
  if (moves.length === 0) {
    info("no legal moves");
    return send("bestmove 0000");
  }
  // Prefer a move that mates; otherwise pick by Style.
  const mate = moves.find((m) => getStatus([makeMove(board, m)]).kind === "checkmate");
  const style = opts["Style"];
  const best = mate ?? (style === "first" ? moves[0] : style === "last" ? moves[moves.length - 1] : pick(moves));
  const reply = mate ? undefined : pick(legalMoves(makeMove(board, best)));
  const pv = [moveToUci(best), ...(reply ? [moveToUci(reply)] : [])].join(" ");

  const maxDepth = tokens.includes("depth") ? Math.min(arg("depth"), 8) : 4;
  const delay = tokens.includes("movetime") ? Math.min(arg("movetime"), Number(opts["Delay"])) : Number(opts["Delay"]);
  const infinite = tokens.includes("infinite");
  const step = delay / (maxDepth + 1);
  const started = Date.now();
  let depth = 0, nodes = 20, score = Math.round(rand() * 120 - 60);

  const finish = () => {
    stopSearch = null;
    clearTimeout(timer);
    const text = !misbehave ? moveToUci(best)
      : opts["Misbehave"] === "illegal" ? illegalMove(moves, best)
      : "0000";
    send(`bestmove ${text}${reply && !misbehave ? ` ponder ${moveToUci(reply)}` : ""}`);
  };
  const tick = () => {
    depth++;
    nodes = Math.round(nodes * (2 + rand() * 2));
    score += Math.round(rand() * 20 - 10);
    const time = Math.max(1, Date.now() - started);
    const result = mate ? "mate 1" : `cp ${score}`;
    send(`info depth ${depth} seldepth ${depth + 1} multipv 1 score ${result} nodes ${nodes} nps ${Math.round((nodes * 1000) / time)} time ${time} pv ${pv}`);
    // "go infinite" keeps deepening until "stop"
    timer = infinite ? setTimeout(tick, Math.max(step, 100)) : setTimeout(depth < maxDepth ? tick : finish, step);
  };
  let timer = setTimeout(tick, 0);
  stopSearch = finish;
}

function setOption(tokens: string[]) {
  const valueAt = tokens.indexOf("value");
  const name = tokens.slice(1, valueAt < 0 ? undefined : valueAt).join(" ");
  const option = OPTIONS.find((o) => o.name.toLowerCase() === name.toLowerCase());
  if (!option) return info(`unknown option ${name}`);
  if (valueAt >= 0) opts[option.name] = tokens.slice(valueAt + 1).join(" ");
  if (option.name === "Seed") seed = Number(opts["Seed"]);
  info(`${option.name} = ${opts[option.name]}`);
}

createInterface({ input: process.stdin }).on("line", (raw) => {
  const [command, ...tokens] = raw.trim().split(/\s+/);
  if (command === "quit") process.exit(0);
  if (hung) return; // a hung engine ignores everything except quit
  switch (command) {
    case "uci":
      send("id name MockEngine");
      send("id author the chess frontend project");
      for (const o of OPTIONS) send(`option name ${o.name} ${o.line}`);
      send("uciok");
      break;
    case "isready": send("readyok"); break;
    case "ucinewgame": searches = 0; pos = startPosition(); break;
    case "setoption": setOption(tokens); break;
    case "position": setPosition(tokens); break;
    case "go": go(tokens); break;
    case "stop": stopSearch?.(); break;
  }
}).on("close", () => process.exit(0)); // the app went away: stdin closed
