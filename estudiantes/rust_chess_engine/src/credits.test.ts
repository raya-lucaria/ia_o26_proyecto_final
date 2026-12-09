// Guards the generated src/credits.json (rebuilt by `npm run licenses`): it must agree with the license policy.
import { expect, it } from "vitest";
import { classify } from "../scripts/spdx.ts";
import credits from "./credits.json";
import { summarize } from "./credits.ts";
import type { Credit } from "./credits.ts";

const list = credits as Credit[];

it("lists the direct dependencies", () => {
  const direct = list.filter((c) => c.direct).map((c) => c.name);
  for (const name of ["react", "react-dom", "tauri", "typescript", "vite", "vitest", "@tauri-apps/api"]) expect(direct).toContain(name);
});

it("gives every package a version, license and URL", () => {
  for (const c of list) {
    expect(c.version, c.name).toBeTruthy();
    expect(c.license, c.name).toBeTruthy();
    expect(c.url, c.name).toMatch(/^https:\/\//);
  }
});

it("agrees with the classifier for every package", () => {
  for (const c of list) expect(classify(c.license), `${c.name} ${c.license}`).toBe(c.status);
});

it("has a recorded reason for every license outside the policy", () => {
  const exceptions = list.filter((c) => c.status === "exception");
  expect(exceptions.length).toBeGreaterThan(0);
  for (const c of exceptions) expect(c.note, c.name).toMatch(/MPL-2\.0/);
});

it("summarises", () => {
  const s = summarize(list);
  expect(s.allowed + s.extra + s.exceptions).toBe(s.total);
  expect(s.total).toBe(list.length);
});
