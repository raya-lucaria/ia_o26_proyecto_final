// Runs in a Web Worker: counts perft for one position and reports each root move as it finishes.
import { divideEach, loadFen } from "../rules/index.ts";
import type { PerftMessage } from "./perft.ts";

const worker = self as unknown as {
  onmessage: ((e: MessageEvent<{ fen: string; depth: number }>) => void) | null;
  postMessage(message: PerftMessage): void;
};

worker.onmessage = ({ data: { fen, depth } }) => {
  try {
    let total = 0;
    for (const [move, count] of divideEach(loadFen(fen), depth)) {
      total += count;
      worker.postMessage({ kind: "row", move, count });
    }
    worker.postMessage({ kind: "done", total });
  } catch (e) {
    worker.postMessage({ kind: "error", message: (e as Error).message });
  }
};
