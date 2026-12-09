import { launchEngine } from "./launch.ts";
import type { UciOption } from "./protocol.ts";

/** Start an engine just long enough to read its name and options, then quit it. It shows in the UCI log as "probe". */
export async function probeEngine(path: string): Promise<{ name: string; options: UciOption[] }> {
  const cfg = { path, name: "", options: [], values: {}, limit: { kind: "movetime" as const, ms: 1000 } };
  const engine = await launchEngine({ label: "probe", title: "Engine", cfg });
  await engine.quit();
  return { name: engine.name, options: engine.options };
}
