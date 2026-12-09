import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

export const progressBarVariants = cva("h-full rounded-[inherit]", {
  variants: {
    tone: { blue: "bg-accent", green: "bg-green", amber: "bg-amber", red: "bg-red", purple: "bg-purple" },
  },
  defaultVariants: { tone: "blue" },
});

/** .progress — value from 0 to `max` (100 by default). */
export function Progress({
  value,
  max = 100,
  label,
  tone,
  className,
}: { value: number; max?: number; label: string; className?: string } & VariantProps<typeof progressBarVariants>) {
  const v = Math.min(max, Math.max(0, value));
  return (
    <div
      role="progressbar"
      aria-label={label}
      aria-valuenow={v}
      aria-valuemin={0}
      aria-valuemax={max}
      className={cn("h-1.5 rounded-full bg-gray-soft overflow-hidden min-w-progress", className)}
    >
      <div className={progressBarVariants({ tone })} style={{ width: `${max > 0 ? (v / max) * 100 : 0}%` }} />
    </div>
  );
}
