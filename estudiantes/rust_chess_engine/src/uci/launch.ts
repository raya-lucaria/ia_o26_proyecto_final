import type { EngineConfig } from "../game/setup.ts";
import { bridge } from "./bridge.ts";
import { UciEngine, newEngineId } from "./engine.ts";
import { engineLog } from "./log.ts";
import type { Info } from "./protocol.ts";

interface Launch {
  /** Key of this engine in the UCI log ("w", "b", "perft"). */
  label: string;
  /** How messages refer to it, e.g. "White engine". */
  title: string;
  cfg: EngineConfig;
  onInfo?(info: Info): void;
  /** The process ended on its own (a crash); `text` says so in words. */
  onCrash?(text: string): void;
}

/** Spawn an engine, do the handshake, apply the option values the user set, and start a fresh game in it. */
export async function launchEngine({ label, title, cfg, onInfo, onCrash }: Launch): Promise<UciEngine> {
  const engine = new UciEngine(newEngineId(label), bridge(), {
    onLog: (dir, text) => engineLog.push(label, dir, text),
    onInfo,
    onExit: (code) => onCrash?.(`${title} (${engine.name || cfg.path}) exited unexpectedly (code ${code ?? "none"})`),
  });
  try {
    await engine.start(cfg.path);
    for (const [name, value] of Object.entries(cfg.values)) await engine.setOption(name, value);
    await engine.newGame();
    return engine;
  } catch (e) {
    engine.kill();
    throw e;
  }
}
