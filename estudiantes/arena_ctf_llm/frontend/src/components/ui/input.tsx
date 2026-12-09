import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

/** .input — the same box as .select: 28 px, control border, accent focus, red border when invalid. */
export const inputVariants = cva(
  "h-7 px-2 border border-border-control rounded-ctl bg-surface text-text text-ui placeholder:text-text-3 disabled:cursor-not-allowed disabled:opacity-50 aria-invalid:border-red aria-invalid:bg-red-soft max-md:min-h-11",
  {
    variants: {
      width: { full: "w-full min-w-0", auto: "w-auto" },
      mono: { false: "font-sans", true: "font-mono" },
    },
    defaultVariants: { width: "full", mono: false },
  },
);

export function Input({ className, width, mono, ...props }: React.ComponentProps<"input"> & VariantProps<typeof inputVariants>) {
  return <input className={cn(inputVariants({ width, mono }), className)} {...props} />;
}
