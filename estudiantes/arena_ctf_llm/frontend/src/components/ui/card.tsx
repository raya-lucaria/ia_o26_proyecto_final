import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

/** .card / __head / __body */
export function Card({ className, ...props }: React.ComponentProps<"div">) {
  return <div className={cn("bg-surface border border-border rounded-lg min-w-0", className)} {...props} />;
}

export function CardHeader({ className, ...props }: React.ComponentProps<"div">) {
  return (
    <div
      className={cn("flex flex-wrap items-center justify-between gap-2 px-3 py-2 border-b border-border font-semibold", className)}
      {...props}
    />
  );
}

export const cardBodyVariants = cva("grid gap-2.5 min-w-0", {
  variants: { flush: { false: "p-3", true: "p-0" } },
  defaultVariants: { flush: false },
});

export function CardBody({ className, flush, ...props }: React.ComponentProps<"div"> & VariantProps<typeof cardBodyVariants>) {
  return <div className={cn(cardBodyVariants({ flush }), className)} {...props} />;
}
