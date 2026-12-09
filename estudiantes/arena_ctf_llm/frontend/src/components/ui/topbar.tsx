import * as React from "react";
import { cn } from "@/lib/utils";

/** .topbar — app title and actions. The match state never goes here: it lives in the MatchStrip. */
export function Topbar({
  title,
  children,
  className,
  sticky,
}: {
  title: React.ReactNode;
  children?: React.ReactNode;
  className?: string;
  /** fixed on top from 761 px */
  sticky?: boolean;
}) {
  return (
    <header
      className={cn(
        "flex items-center gap-2 min-h-11 px-2.5 py-1.5 bg-surface border-b border-border min-w-0 max-md:flex-wrap",
        sticky && "md:sticky md:top-0 z-10",
        className,
      )}
    >
      <span className="text-base font-semibold whitespace-nowrap overflow-hidden text-ellipsis min-w-0">{title}</span>
      {children && <div className="flex items-center gap-1.5 flex-wrap ml-auto">{children}</div>}
    </header>
  );
}
