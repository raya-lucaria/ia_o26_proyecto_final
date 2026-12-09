import { expect, it } from "vitest";
import { compact } from "./log.ts";
import type { LogEntry } from "./log.ts";

const line = (dir: LogEntry["dir"], text: string): LogEntry => ({ engine: "w", dir, text, time: 0 });

it("leaves a short log alone", () => {
  const list = [line("tx", "uci"), line("rx", "uciok")];
  expect(compact(list, 10, 2)).toBe(list);
});

it("drops the oldest info lines first and keeps the conversation", () => {
  const list = [
    line("tx", "uci"), line("rx", "uciok"), line("tx", "go"),
    ...Array.from({ length: 10 }, (_, i) => line("rx", `info depth ${i}`)),
    line("rx", "bestmove e2e4"),
  ];
  const out = compact(list, 8, 3);
  expect(out).toHaveLength(8);
  expect(out.map((e) => e.text)).toEqual(["uci", "uciok", "go", "info depth 6", "info depth 7", "info depth 8", "info depth 9", "bestmove e2e4"]);
});

it("drops the oldest lines of any kind once info lines are down to their minimum", () => {
  const list = Array.from({ length: 10 }, (_, i) => line("tx", `cmd ${i}`));
  expect(compact(list, 4, 3).map((e) => e.text)).toEqual(["cmd 6", "cmd 7", "cmd 8", "cmd 9"]);
});
