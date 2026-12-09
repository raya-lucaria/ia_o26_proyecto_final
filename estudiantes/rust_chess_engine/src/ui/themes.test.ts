import { readFileSync } from "node:fs";
import { afterEach, describe, expect, it } from "vitest";
import { BOARD_THEMES, loadSettings } from "./settings.ts";

const css = readFileSync(new URL("../themes.css", import.meta.url), "utf8");
const block = (id: string) => new RegExp(`data-board="${id}"\\]\\s*\\{([^}]*)\\}`).exec(css)?.[1] ?? "";
const vars = (text: string) => Object.fromEntries([...text.matchAll(/(--[\w-]+):\s*([^;]+);/g)].map((m) => [m[1], m[2].trim()]));

const REQUIRED = ["--board-light", "--board-dark", "--piece-w-fill", "--piece-w-stroke", "--piece-w-detail", "--piece-b-fill", "--piece-b-stroke", "--piece-b-detail"];

type Rgb = [number, number, number];
const rgb = (hex: string): Rgb => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16)) as Rgb;
const mixWithBlack = (c: Rgb, keep: number): Rgb => c.map((v) => v * keep) as Rgb; // what color-mix(in srgb, c keep%, black) does
const luminance = (c: Rgb) => {
  const [r, g, b] = c.map((v) => { const s = v / 255; return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4; });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
};
const contrast = (a: Rgb, b: Rgb) => { const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x); return (hi + 0.05) / (lo + 0.05); };

describe.each(BOARD_THEMES.map((t) => t.id))("board theme %s", (id) => {
  const v = vars(block(id));

  it("defines every variable a theme needs, as plain hex colours", () => {
    for (const name of REQUIRED) expect(v[name], name).toMatch(/^#[0-9a-f]{6}$/i);
  });

  it("keeps piece outlines visible on both square colours, in light and dark mode", () => {
    const light = rgb(v["--board-light"]), dark = rgb(v["--board-dark"]);
    const modes: [string, Rgb, Rgb][] = [["light mode", light, dark], ["dark mode", mixWithBlack(light, 0.76), mixWithBlack(dark, 0.8)]];
    for (const [mode, lightSquare, darkSquare] of modes) {
      for (const stroke of ["--piece-w-stroke", "--piece-b-stroke"]) {
        for (const [square, color] of [["light", lightSquare], ["dark", darkSquare]] as const) {
          expect(contrast(rgb(v[stroke]), color), `${stroke} on a ${square} square, ${mode}`).toBeGreaterThanOrEqual(3);
        }
      }
    }
  });

  it("tells the two sides' pieces apart", () => {
    expect(contrast(rgb(v["--piece-w-fill"]), rgb(v["--piece-b-fill"]))).toBeGreaterThanOrEqual(5);
  });
});

it("has a block in themes.css only for listed themes", () => {
  const ids = [...css.matchAll(/data-board="([\w-]+)"/g)].map((m) => m[1]);
  expect([...new Set(ids)].sort()).toEqual(BOARD_THEMES.map((t) => t.id).sort());
});

describe("loadSettings", () => {
  const original = globalThis.localStorage;
  const store = (value: string | null) => Object.defineProperty(globalThis, "localStorage", { configurable: true, value: { getItem: () => value, setItem: () => {} } });
  afterEach(() => Object.defineProperty(globalThis, "localStorage", { configurable: true, value: original }));

  it("falls back to defaults", () => {
    store(null);
    expect(loadSettings()).toEqual({ theme: "light", boardTheme: "seafoam", animate: true, animationMs: 200 });
  });
  it("restores saved values", () => {
    store(JSON.stringify({ theme: "dark", boardTheme: "dusk", animate: false, animationMs: 350 }));
    expect(loadSettings()).toEqual({ theme: "dark", boardTheme: "dusk", animate: false, animationMs: 350 });
  });
  it("ignores unknown themes, bad types and silly durations", () => {
    store(JSON.stringify({ theme: "blue", boardTheme: "nope", animate: "yes", animationMs: 99999 }));
    expect(loadSettings()).toEqual({ theme: "light", boardTheme: "seafoam", animate: true, animationMs: 800 });
    store("not json");
    expect(loadSettings().boardTheme).toBe("seafoam");
  });
});
