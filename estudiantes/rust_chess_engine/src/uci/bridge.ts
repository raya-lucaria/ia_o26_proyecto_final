import { Channel, invoke } from "@tauri-apps/api/core";

/** What the Rust side sends for each engine (see src-tauri/src/engine.rs). */
export type EngineEvent =
  | { kind: "line"; text: string }
  | { kind: "stderr"; text: string }
  | { kind: "exit"; code: number | null };

/** The three things the frontend can ask of an engine process. */
export interface Bridge {
  start(id: string, path: string, onEvent: (e: EngineEvent) => void): Promise<void>;
  send(id: string, line: string): Promise<void>;
  /** Kill the process. */
  stop(id: string): Promise<void>;
}

const tauriBridge: Bridge = {
  async start(id, path, onEvent) {
    const channel = new Channel<EngineEvent>();
    channel.onmessage = onEvent;
    await invoke("engine_start", { id, path, onEvent: channel });
  },
  send: (id, line) => invoke("engine_send", { id, line }),
  stop: (id) => invoke("engine_stop", { id }),
};

/** The real bridge inside Tauri. A plain browser (tests, dev tools) can supply one as `window.__chessBridge`. */
export const bridge = (): Bridge => (window as unknown as { __chessBridge?: Bridge }).__chessBridge ?? tauriBridge;
