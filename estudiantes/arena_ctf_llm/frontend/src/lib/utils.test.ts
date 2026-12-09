import { cn } from "./utils";

describe("cn() con los tokens de tokens.css", () => {
  it.each([
    [["rounded-ctl", "rounded-full"], "rounded-full"],
    [["rounded-xs", "rounded-lg"], "rounded-lg"],
    [["shadow-node", "shadow-card"], "shadow-card"],
    [["leading-normal", "leading-console"], "leading-console"],
    [["text-sm", "text-ui"], "text-ui"],
    [["w-rail", "w-inspector"], "w-inspector"],
    [["text-3xs", "text-xs"], "text-xs"],
    [["tracking-tight", "tracking-caps"], "tracking-caps"],
  ])("%j → %s", (input, out) => {
    expect(cn(...input)).toBe(out);
  });

  it("no confunde tamaño de texto con color", () => {
    expect(cn("text-ui", "text-text-2")).toBe("text-ui text-text-2");
    expect(cn("text-text-2", "text-accent-ink")).toBe("text-accent-ink");
  });
});
