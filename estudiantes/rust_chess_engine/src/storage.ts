/** The JSON value saved under `key`, or null if there is none or storage is unavailable. */
export function readStored(key: string): unknown {
  try {
    return JSON.parse(localStorage.getItem(key) ?? "null");
  } catch {
    return null;
  }
}

/** Save a JSON value under `key`. If storage is unavailable it is simply not remembered. */
export function writeStored(key: string, value: unknown) {
  try { localStorage.setItem(key, JSON.stringify(value)); } catch { /* not remembered */ }
}
