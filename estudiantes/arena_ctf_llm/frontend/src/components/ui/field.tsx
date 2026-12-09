import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

/** Label + control + help + error. The control (one child: Input, Textarea…) gets `id`,
 *  `aria-invalid` and `aria-describedby` (help and error) from here. When the control is nested
 *  (a Select, whose trigger is the focusable part), pass a function that spreads those props. */
export const fieldVariants = cva("grid gap-1 min-w-0", {
  variants: { layout: { stack: "", inline: "grid-cols-[auto_minmax(0,1fr)] items-center gap-x-2" } },
  defaultVariants: { layout: "stack" },
});

export type ControlProps = { id: string; "aria-invalid"?: true; "aria-describedby"?: string };

export function Field({
  id,
  label,
  help,
  error,
  aside,
  layout,
  className,
  children,
}: {
  id: string;
  label: React.ReactNode;
  help?: React.ReactNode;
  error?: string;
  /** goes to the right of the label (a character counter) */
  aside?: React.ReactNode;
  className?: string;
  children: React.ReactElement<Record<string, unknown>> | ((control: ControlProps) => React.ReactNode);
} & VariantProps<typeof fieldVariants>) {
  const describedBy = [help && `${id}-ayuda`, error && `${id}-error`].filter(Boolean).join(" ") || undefined;
  const props: ControlProps = { id, "aria-invalid": error ? true : undefined, "aria-describedby": describedBy };
  const control = typeof children === "function" ? children(props) : React.cloneElement(children, props);
  return (
    <div className={cn(fieldVariants({ layout }), className)}>
      <span className="flex flex-wrap items-baseline justify-between gap-x-2 min-w-0">
        <label htmlFor={id} className="text-sm font-medium text-text-2">{label}</label>
        {aside && <span className="text-2xs text-text-3 tabular-nums">{aside}</span>}
      </span>
      {control}
      {help && <p id={`${id}-ayuda`} className="m-0 text-2xs text-text-3">{help}</p>}
      {error && <p id={`${id}-error`} className="m-0 text-xs text-red-ink">{error}</p>}
    </div>
  );
}
