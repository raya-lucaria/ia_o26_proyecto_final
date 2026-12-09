import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { defaultSetup, loadSetup } from "./setup.ts";

let store: Record<string, string> = {};
beforeEach(() => {
  store = {};
  vi.stubGlobal("localStorage", {
    getItem: (k: string) => store[k] ?? null,
    setItem: (k: string, v: string) => { store[k] = v; },
  });
});
afterEach(() => vi.unstubAllGlobals());

const save = (v: unknown) => { store.setup = JSON.stringify(v); };

it("uses the defaults when nothing or garbage is stored", () => {
  expect(loadSetup()).toEqual(defaultSetup());
  store.setup = "{not json";
  expect(loadSetup()).toEqual(defaultSetup());
  save([1, 2, 3]);
  expect(loadSetup()).toEqual(defaultSetup());
});

it("repairs engine entries saved without limit, options or values", () => {
  save({ mode: "hve", humanSide: "b", engines: [{ path: "/e" }, null], delayMs: 250 });
  const s = loadSetup();
  expect(s.mode).toBe("hve");
  expect(s.humanSide).toBe("b");
  expect(s.delayMs).toBe(250);
  expect(s.engines[0]).toEqual({ path: "/e", name: "", options: [], values: {}, limit: { kind: "movetime", ms: 1000 } });
  expect(s.engines[1]).toEqual(defaultSetup().engines[1]);
});

it("rejects unknown modes, sides and malformed limits", () => {
  save({ mode: "chaos", humanSide: "x", engines: [{ path: "/e", limit: { kind: "clock", baseMs: -5, incMs: 0 } }], delayMs: "slow" });
  const s = loadSetup();
  expect(s.mode).toBe("hvh");
  expect(s.humanSide).toBe("w");
  expect(s.delayMs).toBe(500);
  expect(s.engines[0].limit).toEqual({ kind: "movetime", ms: 1000 });
});

it("keeps a valid saved setup as it was", () => {
  const good = {
    mode: "eve", humanSide: "w", delayMs: 0,
    engines: [
      { path: "/a", name: "A", options: [{ name: "Hash", type: "spin", default: "16", min: 1, max: 64, vars: [] }], values: { Hash: "32" }, limit: { kind: "clock", baseMs: 180_000, incMs: 2_000 } },
      { path: "/b", name: "B", options: [], values: {}, limit: { kind: "depth", depth: 6 } },
    ],
  };
  save(good);
  expect(loadSetup()).toEqual(good);
});
