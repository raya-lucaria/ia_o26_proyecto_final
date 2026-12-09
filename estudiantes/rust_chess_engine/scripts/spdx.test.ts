import { expect, it } from "vitest";
import { classify } from "./spdx.ts";

it("accepts the allowed licenses", () => {
  for (const id of ["MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "ISC"]) expect(classify(id)).toBe("allowed");
});

it("picks the best alternative of an OR", () => {
  expect(classify("MIT OR Apache-2.0")).toBe("allowed");
  expect(classify("(MIT OR Apache-2.0)")).toBe("allowed");
  expect(classify("Apache-2.0 OR MPL-2.0")).toBe("allowed");
  expect(classify("Zlib OR MPL-2.0")).toBe("extra");
});

it("reads cargo's old slash form as OR", () => {
  expect(classify("MIT/Apache-2.0")).toBe("allowed");
  expect(classify("Unlicense/MIT")).toBe("allowed");
});

it("needs every part of an AND", () => {
  expect(classify("MIT AND BSD-3-Clause")).toBe("allowed");
  expect(classify("(MIT OR Apache-2.0) AND Unicode-3.0")).toBe("extra");
  expect(classify("MIT AND MPL-2.0")).toBe("exception");
});

it("treats WITH as its base license", () => {
  expect(classify("Apache-2.0 WITH LLVM-exception")).toBe("allowed");
  expect(classify("MIT OR Apache-2.0 OR Apache-2.0 WITH LLVM-exception")).toBe("allowed");
});

it("accepts the extra permissive licenses", () => {
  for (const id of ["Unicode-3.0", "Zlib", "0BSD", "CC0-1.0"]) expect(classify(id)).toBe("extra");
});

it("flags everything else", () => {
  for (const id of ["MPL-2.0", "GPL-3.0-only", "BSD", "UNLICENSED", "SEE LICENSE IN LICENSE.md", "", "MIT AND", "(MIT", "OR MIT"]) {
    expect(classify(id), id).toBe("exception");
  }
});
