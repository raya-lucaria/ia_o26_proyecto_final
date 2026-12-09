import * as React from "react";
import { cva } from "class-variance-authority";
import { cn } from "@/lib/utils";

/** .rail — navigation bar; becomes a wrapping row below 760 px. */
export function Rail({ className, ...props }: React.ComponentProps<"nav">) {
  return (
    <nav
      className={cn(
        "flex flex-col items-stretch gap-1 px-1.5 py-2 bg-surface border-r border-border max-md:flex-row max-md:flex-wrap max-md:border-r-0 max-md:border-b",
        className,
      )}
      {...props}
    />
  );
}

/** `labeled` (default, 3.0 rail) shows the icon and the label; `icon` is the 32 px square with the
 *  label only in aria-label and title. */
export const railButtonVariants = cva(
  "flex-none border-0 rounded-ctl cursor-pointer [&_svg]:size-4 [&_svg]:shrink-0",
  {
    variants: {
      current: {
        true: "bg-accent-soft text-accent-ink",
        false: "bg-transparent text-text-2 hover:bg-gray-soft hover:text-text",
      },
      layout: {
        labeled: "flex items-center gap-2 min-h-8 px-2 py-1.5 font-sans font-medium text-ui text-left max-md:min-h-11",
        icon: "size-8 grid place-items-center max-md:size-11",
      },
    },
    defaultVariants: { current: false, layout: "labeled" },
  },
);

export function RailButton({
  label,
  current,
  layout = "labeled",
  className,
  children,
  ...props
}: React.ComponentProps<"button"> & { label: string; current?: boolean; layout?: "labeled" | "icon" }) {
  return (
    <button
      type="button"
      aria-label={layout === "icon" ? label : undefined}
      title={layout === "icon" ? label : undefined}
      aria-current={current ? "page" : undefined}
      className={cn(railButtonVariants({ current: !!current, layout }), className)}
      {...props}
    >
      {children}
      {layout === "labeled" && label}
    </button>
  );
}
