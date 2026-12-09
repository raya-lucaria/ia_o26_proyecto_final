import * as React from "react";
import { cva } from "class-variance-authority";
import { cn } from "@/lib/utils";

/** .seg / .seg__opt — one pressed option; arrows, Home and End move and select. A `disabled`
 *  option stays focusable (aria-disabled) so its reason (`title`, `describedBy`) can be read,
 *  but it is never chosen. */
export const segOptionVariants = cva(
  "px-2.5 py-0.75 border-0 rounded-xs font-sans font-medium text-sm leading-4.5 whitespace-nowrap cursor-pointer focus-visible:-outline-offset-2 max-md:min-h-11 max-md:min-w-11 aria-disabled:opacity-55 aria-disabled:cursor-not-allowed",
  {
    variants: {
      pressed: {
        true: "bg-surface text-accent-ink ring-1 ring-accent",
        false: "bg-transparent text-text-2 hover:text-text",
      },
    },
  },
);

export type SegmentOption<T extends string> = {
  value: T;
  label: React.ReactNode;
  ariaLabel?: string;
  disabled?: boolean;
  title?: string;
  /** id of the element that explains why the option is disabled */
  describedBy?: string;
};

export type SegmentedControlProps<T extends string> = Omit<React.ComponentProps<"div">, "onChange" | "defaultValue"> & {
  options: SegmentOption<T>[];
  value?: T;
  defaultValue?: T;
  onValueChange?: (value: T) => void;
};

export function SegmentedControl<T extends string>({
  options,
  value,
  defaultValue,
  onValueChange,
  className,
  ...props
}: SegmentedControlProps<T>) {
  const [inner, setInner] = React.useState<T | undefined>(defaultValue ?? options[0]?.value);
  const current = value ?? inner;
  // keep one tab stop even if the value is not among the options
  const focusable = options.some((o) => o.value === current) ? current : options[0]?.value;
  const refs = React.useRef<(HTMLButtonElement | null)[]>([]);

  const choose = (v: T) => {
    if (options.find((o) => o.value === v)?.disabled) return;
    setInner(v);
    onValueChange?.(v);
  };

  const onKeyDown = (e: React.KeyboardEvent, i: number) => {
    const n = options.length;
    const next = { ArrowRight: i + 1, ArrowDown: i + 1, ArrowLeft: i - 1, ArrowUp: i - 1, Home: 0, End: n - 1 }[e.key];
    if (next === undefined) return;
    e.preventDefault();
    const j = (next + n) % n;
    choose(options[j].value);
    refs.current[j]?.focus();
  };

  return (
    <div
      role="group"
      className={cn("inline-flex gap-0.5 p-0.5 bg-gray-soft rounded-ctl max-w-full overflow-x-auto", className)}
      {...props}
    >
      {options.map((o, i) => {
        const on = o.value === current;
        return (
          <button
            key={o.value}
            ref={(el) => { refs.current[i] = el; }}
            type="button"
            aria-pressed={on}
            aria-label={o.ariaLabel}
            aria-disabled={o.disabled || undefined}
            aria-describedby={o.describedBy}
            title={o.title}
            tabIndex={o.value === focusable ? 0 : -1}
            className={segOptionVariants({ pressed: on })}
            onClick={() => choose(o.value)}
            onKeyDown={(e) => onKeyDown(e, i)}
          >
            {o.label}
          </button>
        );
      })}
    </div>
  );
}
