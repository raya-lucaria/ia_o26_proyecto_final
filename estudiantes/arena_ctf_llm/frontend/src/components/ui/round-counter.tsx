import { cn } from "@/lib/utils";
import { Progress } from "./progress";

/** .pa2-round — «16/16 arriba» over a thin bar: an N/M counter (in 3.0, checker availability).
 *  The bar is green when value = max and amber otherwise; `label` names the bar. */
export function RoundCounter({
  value,
  max,
  text,
  label,
  className,
}: { value: number; max: number; text: string; label: string; className?: string }) {
  return (
    <div className={cn("inline-grid gap-1 min-w-round", className)}>
      <span className="font-semibold tabular-nums whitespace-nowrap">{text}</span>
      <Progress value={value} max={max} label={label} tone={max > 0 && value === max ? "green" : "amber"} className="h-1 min-w-0" />
    </div>
  );
}
