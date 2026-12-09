import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { Check, CircleDashed, X } from "lucide-react";
import { cn } from "@/lib/utils";

/** .badge-verified — only the arena oracle grants «verificado por oráculo»; what an agent claims does not count.
 *  The status icon (lucide, aria-hidden) always goes first; `children` is only the text. */
export const verifiedBadgeVariants = cva(
  "inline-flex items-center gap-1 h-5 px-1.5 rounded-xs text-xs font-semibold whitespace-nowrap [&_svg]:size-3 [&_svg]:shrink-0",
  {
    variants: {
      status: {
        verified: "bg-green-soft text-green-ink",
        pending: "bg-gray-soft text-gray-ink",
        rejected: "bg-red-soft text-red-ink",
      },
    },
    defaultVariants: { status: "verified" },
  },
);
const TEXT = { verified: "verificado por oráculo", pending: "sin verificar · no cuenta", rejected: "rechazado" };
const ICON = { verified: Check, pending: CircleDashed, rejected: X };

export function VerifiedBadge({
  status,
  children,
  className,
}: { children?: React.ReactNode; className?: string } & VariantProps<typeof verifiedBadgeVariants>) {
  const s = status ?? "verified";
  const Icon = ICON[s];
  return (
    <span className={cn(verifiedBadgeVariants({ status }), className)}><Icon aria-hidden strokeWidth={3} />{children ?? TEXT[s]}</span>
  );
}
