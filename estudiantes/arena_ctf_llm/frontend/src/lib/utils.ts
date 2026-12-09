import { clsx, type ClassValue } from "clsx";
import { extendTailwindMerge } from "tailwind-merge";

// tailwind-merge only knows Tailwind's default scales; these are the names defined in
// the @theme of tokens.css, so conflicting classes (rounded-ctl vs rounded-full) resolve.
const twMerge = extendTailwindMerge({
  extend: {
    theme: {
      text: ["3xs", "2xs", "xs", "sm", "ui", "base", "lede", "h3", "h1", "h2"],
      radius: ["3xs", "2xs", "xs", "ctl", "lg", "xl", "full"],
      shadow: ["node", "card"],
      "text-shadow": ["halo"],
      leading: ["console"],
      tracking: ["tight", "caps"],
      spacing: [
        "rail", "inspector", "pane", "gantt", "gantt-label", "kv-label", "page", "wrap-cell", "progress", "round",
      ],
    },
  },
});

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}
