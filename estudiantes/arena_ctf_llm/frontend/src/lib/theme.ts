import * as React from "react";

export type Theme = "light" | "dark" | "system";
export const THEME_KEY = "arena-theme"; // same key as the reference mockup

export function readTheme(): Theme {
  try {
    const t = localStorage.getItem(THEME_KEY);
    return t === "light" || t === "dark" ? t : "system";
  } catch {
    return "system";
  }
}

export function applyTheme(theme: Theme) {
  const root = document.documentElement;
  if (theme === "system") root.removeAttribute("data-theme");
  else root.setAttribute("data-theme", theme);
}

export function useTheme() {
  const [theme, setThemeState] = React.useState<Theme>(readTheme);
  React.useEffect(() => applyTheme(theme), [theme]);
  const setTheme = React.useCallback((t: Theme) => {
    setThemeState(t);
    try {
      localStorage.setItem(THEME_KEY, t);
    } catch {
      /* storage blocked: the theme still applies for this visit */
    }
  }, []);
  return [theme, setTheme] as const;
}
