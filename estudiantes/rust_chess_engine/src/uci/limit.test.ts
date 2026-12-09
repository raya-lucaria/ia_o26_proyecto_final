import { expect, it } from "vitest";
import { goCommand } from "./limit.ts";

const clock = { kind: "clock", baseMs: 60_000, incMs: 3_000 } as const;

it("sends each side's real increment", () => {
  expect(goCommand(clock, { w: 50_000, b: 40_000 }, { w: 3_000, b: 0 })).toBe("go wtime 50000 btime 40000 winc 3000 binc 0");
});

it("falls back to the limit's increment for both sides when the increments are unknown", () => {
  expect(goCommand(clock, { w: 50_000, b: 40_000 })).toBe("go wtime 50000 btime 40000 winc 3000 binc 3000");
});

it("reports a side without a clock as a day", () => {
  expect(goCommand(clock, { w: 50_000, b: Infinity }, { w: 3_000, b: 0 })).toBe("go wtime 50000 btime 86400000 winc 3000 binc 0");
});
