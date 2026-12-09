import * as React from "react";
import { cn } from "@/lib/utils";
import { pillVariants } from "./pill";

/** Origin of the data (.v3-real · .v3-interp): «real» in green; anything else (e.g. «evidencia»)
 *  in the info tone — amber stays for warnings. With `onClick` it is a button that opens the detail. */
export function OriginChip({
  real = false,
  children,
  title,
  onClick,
  className,
}: { real?: boolean; children: React.ReactNode; title?: string; onClick?: () => void; className?: string }) {
  const cls = cn(pillVariants({ tone: real ? "green" : "blue" }), className);
  if (!onClick) return <span className={cls} title={title}>{children}</span>;
  return (
    <button type="button" title={title} onClick={onClick} className={cn(cls, "border-0 font-sans cursor-pointer hover:inset-ring hover:inset-ring-accent")}>
      {children}
    </button>
  );
}
