import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

/** Native checkbox tinted with the accent (keyboard, form and screen readers for free). Pair it
 *  with a <label>; the global focus outline applies. */
export const checkboxVariants = cva(
  "shrink-0 m-0 accent-accent cursor-pointer disabled:cursor-not-allowed disabled:opacity-60",
  {
    variants: { size: { md: "size-4 max-md:size-5", sm: "size-3.5 max-md:size-5" } },
    defaultVariants: { size: "md" },
  },
);

export function Checkbox({ className, size, ...props }: Omit<React.ComponentProps<"input">, "type" | "size"> & VariantProps<typeof checkboxVariants>) {
  return <input type="checkbox" className={cn(checkboxVariants({ size }), className)} {...props} />;
}
