import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

/** .dot — decorative unless `label` is given. */
export const statusDotVariants = cva("inline-block flex-none size-2 rounded-full", {
  variants: {
    status: {
      idle: "bg-text-3",
      ok: "bg-green",
      warn: "bg-amber",
      err: "bg-red",
      live: "bg-accent ring-3 ring-accent-soft",
    },
  },
  defaultVariants: { status: "idle" },
});

export function StatusDot({
  status,
  label,
  className,
}: VariantProps<typeof statusDotVariants> & { label?: string; className?: string }) {
  return (
    <span
      className={cn(statusDotVariants({ status }), className)}
      {...(label ? { role: "img", "aria-label": label } : { "aria-hidden": true })}
    />
  );
}
