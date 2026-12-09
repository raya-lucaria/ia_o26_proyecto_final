import { BOARD_THEMES, MAX_ANIMATION_MS } from "./settings.ts";
import type { Settings } from "./settings.ts";
import { NumberInput } from "./NumberInput.tsx";

export function AppearanceSettings({ settings, onChange }: { settings: Settings; onChange(change: Partial<Settings>): void }) {
  return (
    <div className="setup">
      <label className="row">
        Board colors
        <select value={settings.boardTheme} onChange={(e) => onChange({ boardTheme: e.target.value })}>
          {BOARD_THEMES.map((t) => <option key={t.id} value={t.id}>{t.label}</option>)}
        </select>
      </label>
      <label className="row">
        <input type="checkbox" checked={settings.animate} onChange={(e) => onChange({ animate: e.target.checked })} />
        Animate moves and captures
      </label>
      {settings.animate && (
        <label className="row">
          Duration (ms)
          <NumberInput min={0} max={MAX_ANIMATION_MS} step={50} value={settings.animationMs} onChange={(animationMs) => onChange({ animationMs })} />
        </label>
      )}
    </div>
  );
}
