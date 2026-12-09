import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

/** .btn — use `buttonVariants` on an <a> when the action is a link. */
export const buttonVariants = cva(
  "inline-flex items-center justify-center gap-1.5 border border-transparent rounded-ctl font-sans font-medium leading-none whitespace-nowrap no-underline cursor-pointer [&_svg]:size-3.5 [&_svg]:shrink-0 disabled:cursor-not-allowed disabled:opacity-70 aria-disabled:cursor-not-allowed aria-disabled:opacity-50 aria-disabled:filter-none max-md:min-h-11",
  {
    variants: {
      variant: {
        primary: "bg-accent text-on-accent hover:bg-accent-hover",
        secondary: "bg-surface text-text border-border-strong hover:bg-surface-2",
        ghost: "bg-transparent text-text-2 hover:bg-gray-soft hover:text-text",
      },
      size: {
        md: "h-7 px-2.5 text-ui",
        sm: "h-6 px-2 text-sm",
        icon: "size-7 p-0 text-ui max-md:min-w-11",
        "icon-sm": "size-6 p-0 text-sm max-md:min-w-11",
      },
    },
    defaultVariants: { variant: "secondary", size: "md" },
  },
);

export type ButtonProps = React.ComponentProps<"button"> & VariantProps<typeof buttonVariants>;

export function Button({ className, variant, size, type = "button", ...props }: ButtonProps) {
  return <button type={type} className={cn(buttonVariants({ variant, size }), className)} {...props} />;
}
