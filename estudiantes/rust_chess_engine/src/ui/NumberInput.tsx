import { useState } from "react";

/**
 * A number box that only reports values within [min, max]; with a whole-number step the value is rounded.
 * While the box has focus, whatever is typed is kept as text (an empty box, "0.", a number still being typed) and
 * only a complete value inside the range is reported. On blur or Enter the box shows the value in effect again.
 */
export function NumberInput({ value, min, max = Infinity, step = 1, onChange }: {
  value: number;
  min: number;
  max?: number;
  step?: number;
  onChange(value: number): void;
}) {
  const [draft, setDraft] = useState<string | null>(null);
  const shape = (n: number) => Math.min(max, Math.max(min, step >= 1 ? Math.round(n) : n));
  const parse = (text: string) => (text.trim() === "" ? null : Number(text));

  /** Report the final value of the box (clamped into range) and go back to showing `value`. */
  const finish = () => {
    if (draft === null) return;
    const n = parse(draft);
    if (n !== null && Number.isFinite(n) && shape(n) !== value) onChange(shape(n));
    setDraft(null);
  };

  return (
    <input
      type="number" min={min} max={max === Infinity ? undefined : max} step={step}
      value={draft ?? String(value)}
      onChange={(e) => {
        const text = e.target.value;
        setDraft(text);
        const n = parse(text);
        if (n !== null && Number.isFinite(n) && n >= min && n <= max) onChange(shape(n));
      }}
      onBlur={finish}
      onKeyDown={(e) => { if (e.key === "Enter") e.currentTarget.blur(); }}
    />
  );
}
