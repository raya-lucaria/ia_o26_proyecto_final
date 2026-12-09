import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "./select";
import { useTheme, type Theme } from "@/lib/theme";

const OPTIONS: Array<[Theme, string]> = [
  ["system", "Tema: sistema"],
  ["light", "Tema: claro"],
  ["dark", "Tema: oscuro"],
];

export function ThemeSelect({ className }: { className?: string }) {
  const [theme, setTheme] = useTheme();
  return (
    <Select value={theme} onValueChange={(v) => setTheme(v as Theme)}>
      <SelectTrigger width="auto" aria-label="Tema" className={className}>
        <SelectValue />
      </SelectTrigger>
      <SelectContent>
        {OPTIONS.map(([v, label]) => (
          <SelectItem key={v} value={v}>{label}</SelectItem>
        ))}
      </SelectContent>
    </Select>
  );
}
