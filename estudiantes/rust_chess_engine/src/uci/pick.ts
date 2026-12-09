import { open } from "@tauri-apps/plugin-dialog";

/** Ask the user for an engine executable with the system file dialog (desktop app only). */
export async function pickExecutable(): Promise<string | null> {
  return open({ multiple: false, directory: false, title: "Choose a UCI engine" });
}
