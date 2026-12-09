import type { Status } from "../scripts/spdx.ts";

/** One third-party package, as written to src/credits.json by `npm run licenses`. */
export interface Credit {
  name: string;
  version: string;
  license: string;
  url: string;
  ecosystem: "npm" | "cargo";
  /** app: part of what the app is built from. tools: only used to build, test or develop it. */
  group: "app" | "tools";
  direct: boolean;
  status: Status;
  /** Why an exception was accepted. */
  note?: string;
}

export function summarize(credits: Credit[]) {
  const count = (status: Status) => credits.filter((c) => c.status === status).length;
  return { total: credits.length, allowed: count("allowed"), extra: count("extra"), exceptions: count("exception") };
}
