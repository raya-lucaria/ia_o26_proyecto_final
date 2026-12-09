// Audits the license of every dependency (npm and cargo) and writes THIRD_PARTY.md and src/credits.json.
//
//   node scripts/licenses.ts           write the files
//   node scripts/licenses.ts --check   exit 1 if the files are out of date
//
// Needs `cargo` and `rustc` on PATH and `npm install` already done. Exits 1 if a package has a license outside
// the policy (see spdx.ts) that is not listed, with a reason, in EXCEPTIONS below.

import { execFileSync } from "node:child_process";
import { existsSync, readdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import type { Credit } from "../src/credits.ts";
import { ALLOWED, EXTRA, classify } from "./spdx.ts";
import type { Status } from "./spdx.ts";

const MPL = "MPL-2.0 is a file-level copyleft; the code is used unmodified, so it does not change the license of this project's code.";
const VIA_TAURI_UTILS = `${MPL} Reached through Tauri (tauri-utils → dom_query) for build-time HTML handling; no symbols of it are in the built app binary (checked with nm on the macOS arm64 debug build).`;

/** Packages whose license is outside the policy and were reviewed by hand, keyed "ecosystem:name". */
const EXCEPTIONS: Record<string, string> = {
  "cargo:cssparser": VIA_TAURI_UTILS,
  "cargo:cssparser-macros": VIA_TAURI_UTILS,
  "cargo:dtoa-short": VIA_TAURI_UTILS,
  "cargo:selectors": VIA_TAURI_UTILS,
  "cargo:option-ext": `${MPL} Reached through Tauri (tauri → dirs → dirs-sys). It is a tiny generic helper that the compiler inlines, so it is treated as linked.`,
  "npm:lightningcss": `${MPL} Vite's CSS tooling: a build tool only, never part of the app.`,
  "npm:lightningcss-darwin-arm64": `${MPL} The macOS binary of lightningcss, used by Vite at build time only.`,
};

const root = new URL("..", import.meta.url).pathname;

// ---------- reading the dependencies ----------

function repoUrl(repo: unknown): string | undefined {
  let url = typeof repo === "string" ? repo : (repo as { url?: string } | undefined)?.url;
  if (!url) return undefined;
  url = url.replace(/^git\+/, "").replace(/^git:\/\//, "https://").replace(/^ssh:\/\/git@/, "https://").replace(/\.git$/, "");
  if (url.startsWith("github:")) url = `https://github.com/${url.slice(7)}`;
  else if (/^[\w.-]+\/[\w.-]+$/.test(url)) url = `https://github.com/${url}`;
  return url.startsWith("http") ? url : undefined;
}

function npmLicense(pkg: { license?: unknown; licenses?: unknown }): string {
  const one = (l: unknown) => (typeof l === "string" ? l : (l as { type?: string } | undefined)?.type ?? "");
  if (Array.isArray(pkg.licenses)) return pkg.licenses.map(one).join(" OR ");
  return one(pkg.license);
}

interface Raw extends Credit { dir: string }

function npmPackages(): Raw[] {
  const lock = JSON.parse(readFileSync(join(root, "package-lock.json"), "utf8")) as {
    packages: Record<string, { dev?: boolean; devOptional?: boolean; dependencies?: object; devDependencies?: object }>;
  };
  const top = lock.packages[""];
  const direct = new Set([...Object.keys(top.dependencies ?? {}), ...Object.keys(top.devDependencies ?? {})]);
  const out: Raw[] = [];
  for (const [path, entry] of Object.entries(lock.packages)) {
    const dir = join(root, path);
    if (path === "" || !existsSync(join(dir, "package.json"))) continue; // not installed here (another platform's binary)
    const pkg = JSON.parse(readFileSync(join(dir, "package.json"), "utf8"));
    const license = npmLicense(pkg);
    out.push({
      name: pkg.name, version: pkg.version, license, ecosystem: "npm", dir,
      url: repoUrl(pkg.repository) ?? pkg.homepage ?? `https://www.npmjs.com/package/${pkg.name}`,
      group: entry.dev || entry.devOptional ? "tools" : "app",
      direct: direct.has(pkg.name), status: classify(license),
    });
  }
  return out;
}

interface CargoPackage { id: string; name: string; version: string; license: string | null; license_file: string | null; repository: string | null; homepage: string | null; manifest_path: string; dependencies: { name: string; kind: string | null }[] }
interface CargoMetadata { packages: CargoPackage[]; resolve: { root: string; nodes: { id: string; deps: { pkg: string; dep_kinds: { kind: string | null }[] }[] }[] } }

function cargoPackages(): Raw[] {
  const host = /host: (\S+)/.exec(execFileSync("rustc", ["-vV"], { encoding: "utf8" }))![1];
  const meta: CargoMetadata = JSON.parse(execFileSync(
    "cargo", ["metadata", "--format-version", "1", "--manifest-path", join(root, "src-tauri/Cargo.toml"), "--filter-platform", host],
    { encoding: "utf8", maxBuffer: 1 << 28 }));
  const nodes = new Map(meta.resolve.nodes.map((n) => [n.id, n]));
  /** Every package reachable from our crate through dependencies of the given kinds (null = normal). */
  const reach = (kinds: (string | null)[]) => {
    const seen = new Set<string>(), stack = [meta.resolve.root];
    while (stack.length) {
      for (const dep of nodes.get(stack.pop()!)!.deps) {
        if (!dep.dep_kinds.some((k) => kinds.includes(k.kind)) || seen.has(dep.pkg)) continue;
        seen.add(dep.pkg);
        stack.push(dep.pkg);
      }
    }
    return seen;
  };
  const compiled = reach([null]), withBuild = reach([null, "build"]);
  const self = meta.packages.find((p) => p.id === meta.resolve.root)!;
  const direct = new Set(self.dependencies.filter((d) => d.kind !== "dev").map((d) => d.name));

  return meta.packages.filter((p) => withBuild.has(p.id)).map((p) => {
    const license = (p.license ?? (p.license_file ? `SEE ${p.license_file}` : "")).replace(/\s*\/\s*/g, " OR ").replace(/\s+/g, " ");
    return {
      name: p.name, version: p.version, license, ecosystem: "cargo" as const, dir: dirname(p.manifest_path),
      url: p.repository ?? p.homepage ?? `https://crates.io/crates/${p.name}`,
      group: compiled.has(p.id) ? "app" as const : "tools" as const,
      direct: direct.has(p.name), status: classify(license),
    };
  });
}

// ---------- cross-checking the declared license against the license text in the package ----------

const FAMILIES: [family: string, text: RegExp][] = [
  ["Unicode-3.0", /unicode license v3/i],
  ["MIT", /^(?![\s\S]*unicode license v3)[\s\S]*permission is hereby granted, free of charge/i], // Unicode's wording is similar
  ["Apache-2.0", /apache license[\s\S]{0,60}version 2\.0/i],
  ["BSD", /redistribution and use in source and binary forms/i],
  ["ISC", /permission to use, copy, modify, and\/or distribute this software for any purpose/i],
  ["MPL-2.0", /mozilla public license/i],
];
const declaredFamilies = (license: string) => new Set(
  license.match(/[A-Za-z0-9.+-]+/g)?.map((id) => (id.startsWith("BSD-") ? "BSD" : id === "0BSD" ? "ISC" : id)) ?? []);

/**
 * What the license files in a package directory say: how many there are, and which license families they match.
 * Only the start of each file counts (many append notices for bundled code), and third-party notice files are skipped.
 */
function inspectLicenseFiles(dir: string) {
  const files = readdirSync(dir).filter((f) => /^(licen[cs]e|copying|unlicense)/i.test(f) && !/third/i.test(f));
  const families = new Set<string>();
  for (const file of files) {
    const text = readFileSync(join(dir, file), "utf8").slice(0, 1500);
    for (const [family, pattern] of FAMILIES) if (pattern.test(text)) families.add(family);
  }
  return { files: files.length, families };
}

// ---------- main ----------

const packages = [...npmPackages(), ...cargoPackages()];
const notes: string[] = [];
let noLicenseFile = 0, textConsistent = 0;
const credits: Credit[] = packages.map(({ dir, ...credit }) => {
  const { files, families } = inspectLicenseFiles(dir);
  if (files === 0) noLicenseFile++;
  else {
    const declared = declaredFamilies(credit.license);
    const mismatch = [...families].filter((f) => !declared.has(f));
    if (mismatch.length) notes.push(`${credit.name} ${credit.version} declares "${credit.license}" but its license file looks like ${mismatch.join(", ")}`);
    else textConsistent++;
  }
  if (credit.status !== "exception") return credit;
  const reason = EXCEPTIONS[`${credit.ecosystem}:${credit.name}`];
  return reason ? { ...credit, note: reason } : credit;
}).sort((a, b) => a.name.localeCompare(b.name) || a.version.localeCompare(b.version, undefined, { numeric: true }));

const exceptions = credits.filter((c) => c.status === "exception");
const unreviewed = exceptions.filter((c) => !c.note);
const staleKeys = Object.keys(EXCEPTIONS).filter((k) => !exceptions.some((c) => `${c.ecosystem}:${c.name}` === k));

const row = (c: Credit) => `| ${c.name} | ${c.version} | ${c.license || "(none declared)"} | ${c.url} |`;
const table = (list: Credit[]) =>
  list.length ? ["| Name | Version | License | URL |", "| --- | --- | --- | --- |", ...list.map(row), ""].join("\n") : "None.\n";
const of = (ecosystem: Credit["ecosystem"], group: Credit["group"]) => credits.filter((c) => c.ecosystem === ecosystem && c.group === group);
const count = (list: Credit[], status: Status) => list.filter((c) => c.status === status).length;

const markdown = `# Third-party software

This file is generated by \`npm run licenses\` from the installed packages and the Cargo dependency graph. Do not edit it by hand.

The project's own code is under the MIT license (see [LICENSE](LICENSE)). It includes no chess engine, font, image or sound
from anyone else: the piece drawings and the app icon are original. The engine is a program you choose at run time.

## Policy

Every dependency must be under ${ALLOWED.join(", ")}. Where a package offers a choice ("MIT OR Apache-2.0") one allowed
license is enough. ${EXTRA.join(", ")} are accepted as well, because Tauri's Rust dependency tree needs them. Any other
license is listed under Exceptions, with the reason it was accepted.

## Summary

| | Packages | Allowed | Also accepted | Exceptions |
| --- | ---: | ---: | ---: | ---: |
| App dependencies | ${credits.filter((c) => c.group === "app").length} | ${count(credits.filter((c) => c.group === "app"), "allowed")} | ${count(credits.filter((c) => c.group === "app"), "extra")} | ${count(credits.filter((c) => c.group === "app"), "exception")} |
| Build and development tools only | ${credits.filter((c) => c.group === "tools").length} | ${count(credits.filter((c) => c.group === "tools"), "allowed")} | ${count(credits.filter((c) => c.group === "tools"), "extra")} | ${count(credits.filter((c) => c.group === "tools"), "exception")} |

## Exceptions

${exceptions.length ? ["| Name | Version | License | Group | Why accepted |", "| --- | --- | --- | --- | --- |",
  ...exceptions.map((c) => `| ${c.name} | ${c.version} | ${c.license || "(none declared)"} | ${c.group === "app" ? "app dependency" : "tools only"} | ${c.note ?? "**NOT REVIEWED**"} |`), ""].join("\n") : "None.\n"}
## Direct dependencies

${table(credits.filter((c) => c.direct))}
## App dependencies

Everything the app is built from. The npm packages are bundled into the frontend. Rust crates are listed here if they are
reachable through normal dependencies, which includes a few that only run at compile time inside Tauri.

### npm packages

${table(of("npm", "app"))}
### Rust crates

${table(of("cargo", "app"))}
## Build and development tools (not shipped)

### npm packages

${table(of("npm", "tools"))}
### Rust crates (build scripts)

${table(of("cargo", "tools"))}
## How this was checked

- npm: every package installed for this platform, from \`package-lock.json\`; the license is read from each package's \`package.json\`.
- Rust: \`cargo metadata\` for this platform's target; the license is read from each crate's manifest. Dev-only crates are left out.
- Each package's license file was compared with its declared license: ${textConsistent} agree, ${noLicenseFile} ship no license file${notes.length ? `, ${notes.length} disagree (see the script output)` : ""}.
- Other platforms' optional binaries are not listed because they are not installed here; they come from the same projects.
`;

const json = `${JSON.stringify(credits, null, 1)}\n`;
const files: [string, string][] = [[join(root, "THIRD_PARTY.md"), markdown], [join(root, "src/credits.json"), json]];

if (process.argv.includes("--check")) {
  const stale = files.filter(([path, text]) => !existsSync(path) || readFileSync(path, "utf8") !== text);
  if (stale.length) console.error(`Out of date: ${stale.map(([p]) => p.replace(root, "")).join(", ")}. Run: npm run licenses`);
  else console.log("License files are up to date.");
  if (stale.length) process.exitCode = 1;
} else {
  for (const [path, text] of files) writeFileSync(path, text);
}

console.log(`${credits.length} packages: ${count(credits, "allowed")} allowed, ${count(credits, "extra")} also accepted, ${exceptions.length} exceptions.`);
if (exceptions.length) {
  for (const c of exceptions) console.log(`  ${c.note ? "accepted" : "UNREVIEWED"}  ${c.ecosystem}:${c.name} ${c.version}  ${c.license || "(none)"}  [${c.group}]`);
}
for (const note of notes) console.log(`  license text: ${note}`);
for (const key of staleKeys) console.log(`  stale exception entry (no longer needed): ${key}`);
if (unreviewed.length) {
  console.error(`${unreviewed.length} package(s) have a license outside the policy that is not listed in EXCEPTIONS.`);
  process.exitCode = 1;
}
