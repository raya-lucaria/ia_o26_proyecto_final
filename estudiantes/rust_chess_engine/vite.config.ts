import { defineConfig } from "vitest/config";

// Tauri expects a fixed dev port; the Rust crate must not trigger reloads.
export default defineConfig({
  clearScreen: false,
  server: { port: 5173, strictPort: true, watch: { ignored: ["**/src-tauri/**"] } },
  test: { environment: "node", testTimeout: 60_000 },
});
