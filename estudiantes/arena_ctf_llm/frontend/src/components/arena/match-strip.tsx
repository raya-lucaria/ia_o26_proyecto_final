import * as React from "react";
import { cn } from "@/lib/utils";

/** .pa2-strip__item — small uppercase key over its value. */
export function StripItem({ k, children, className }: { k: React.ReactNode; children: React.ReactNode; className?: string }) {
  return (
    <div className={cn("grid gap-0.75 min-w-0", className)}>
      <span className="text-2xs font-semibold text-text-3 uppercase tracking-caps">{k}</span>
      <div className="font-semibold tabular-nums whitespace-nowrap max-md:whitespace-normal">{children}</div>
    </div>
  );
}

/** .pa2-strip — the «Resultado» step: scenario, winner, score and the chain seal, read left to
 *  right; `end` (the LivePill of a match in progress) always goes on the right. */
export function MatchStrip({ children, end, className }: { children: React.ReactNode; end?: React.ReactNode; className?: string }) {
  return (
    <div
      role="group"
      aria-label="Resultado"
      className={cn("flex flex-wrap items-center gap-x-5 gap-y-2 px-3 py-2 bg-surface border border-border rounded-lg min-w-0", className)}
    >
      {children}
      {end && <div className="ml-auto flex flex-wrap items-center gap-2 min-w-0">{end}</div>}
    </div>
  );
}
