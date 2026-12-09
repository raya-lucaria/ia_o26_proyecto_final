import { useLayoutEffect, useState } from "react";
import { readStored, writeStored } from "../storage.ts";

/** Built-in board colour themes. Each id needs a `:root[data-board="id"]` block in themes.css. */
export const BOARD_THEMES = [
  { id: "seafoam", label: "Seafoam" },
  { id: "dusk", label: "Dusk" },
  { id: "terracotta", label: "Terracotta" },
  { id: "graphite", label: "Graphite" },
  { id: "ocean", label: "Ocean" },
  { id: "contrast", label: "High contrast" },
] as const;

export interface Settings {
  /** Light or dark app colours. */
  theme: "light" | "dark";
  boardTheme: string;
  /** Animate piece moves and captures. */
  animate: boolean;
  /** How long a move takes, in milliseconds. */
  animationMs: number;
}

export const MAX_ANIMATION_MS = 800;
const KEY = "settings";
const prefers = (query: string) => typeof matchMedia === "function" && matchMedia(query).matches;

export const defaultSettings = (): Settings => ({
  theme: prefers("(prefers-color-scheme: dark)") ? "dark" : "light",
  boardTheme: BOARD_THEMES[0].id,
  animate: !prefers("(prefers-reduced-motion: reduce)"),
  animationMs: 200,
});

export function loadSettings(): Settings {
  const d = defaultSettings();
  const saved = (readStored(KEY) ?? {}) as Partial<Settings>;
  return {
    theme: saved.theme === "light" || saved.theme === "dark" ? saved.theme : d.theme,
    boardTheme: BOARD_THEMES.some((t) => t.id === saved.boardTheme) ? saved.boardTheme! : d.boardTheme,
    animate: typeof saved.animate === "boolean" ? saved.animate : d.animate,
    animationMs: Number.isFinite(saved.animationMs) ? Math.min(MAX_ANIMATION_MS, Math.max(0, saved.animationMs!)) : d.animationMs,
  };
}

/** Appearance settings, remembered between runs. Applies the themes to the page before it is painted. */
export function useSettings(): [Settings, (change: Partial<Settings>) => void] {
  const [settings, setSettings] = useState(loadSettings);
  useLayoutEffect(() => {
    document.documentElement.dataset.theme = settings.theme;
    document.documentElement.dataset.board = settings.boardTheme;
    writeStored(KEY, settings);
  }, [settings]);
  return [settings, (change) => setSettings((s) => ({ ...s, ...change }))];
}
