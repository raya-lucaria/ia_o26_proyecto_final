import * as React from "react";
import { cn } from "@/lib/utils";

/** .canvas — dotted editor background. */
export function Canvas({ className, ...props }: React.ComponentProps<"div">) {
  return <div className={cn("grid gap-3 content-start p-4 min-w-0 bg-canvas-dots", className)} {...props} />;
}

/** .pa-shell.v3-shell — rail 124 (with text) · screen. The screen is the canvas on top and, below it,
 *  the bottom panel: the console with, when given, the 280 px inspector (an <aside>) on its right, which
 *  drops below the console at 1100 px or less. At 760 px or less the rail becomes a wrapping row on top. */
export function IdeShell({
  topbar,
  rail,
  console: consolePanel,
  inspector,
  children,
  className,
}: {
  topbar?: React.ReactNode;
  rail: React.ReactNode;
  console?: React.ReactNode;
  inspector?: React.ReactNode;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <div className={cn("min-h-screen flex flex-col bg-surface min-w-0", className)}>
      {topbar}
      <div className="flex-1 grid grid-cols-[var(--spacing-rail)_minmax(0,1fr)] max-md:grid-cols-1 min-w-0">
        {rail}
        <div className="flex flex-col min-w-0 min-h-pane [&>:first-child]:flex-1">
          {children}
          {(consolePanel || inspector) && (
            <div
              className={cn(
                "grid min-w-0",
                inspector && "grid-cols-[minmax(0,1fr)_var(--spacing-inspector)] max-lg:grid-cols-1 max-lg:[&>aside]:border-l-0 max-lg:[&>aside]:border-t",
              )}
            >
              {consolePanel}
              {inspector}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
