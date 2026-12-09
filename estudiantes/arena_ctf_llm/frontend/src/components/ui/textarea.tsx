import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

/** .input for several lines: same border, focus and invalid state as `Input`; grows vertically. */
export const textareaVariants = cva(
  "block w-full min-w-0 px-2 py-1.5 border border-border-control rounded-ctl bg-surface text-text leading-normal resize-y placeholder:text-text-3 disabled:cursor-not-allowed disabled:opacity-50 aria-invalid:border-red aria-invalid:bg-red-soft",
  {
    variants: {
      size: { md: "min-h-32 text-ui", sm: "min-h-14 text-sm" },
      mono: { false: "font-sans", true: "font-mono" },
    },
    defaultVariants: { size: "md", mono: false },
  },
);

export function Textarea({ className, size, mono, ...props }: React.ComponentProps<"textarea"> & VariantProps<typeof textareaVariants>) {
  return <textarea className={cn(textareaVariants({ size, mono }), className)} {...props} />;
}
