import * as React from "react";
import { cn } from "@/lib/utils";
import { Pill } from "@/components/ui/pill";

/** .pa-inspector — right panel of the IDE with collapsible sections. */
export function Inspector({
  tag,
  title,
  className,
  children,
  ...props
}: Omit<React.ComponentProps<"aside">, "title"> & { tag?: React.ReactNode; title?: React.ReactNode }) {
  return (
    <aside className={cn("bg-surface border-l border-border text-ui min-w-0", className)} {...props}>
      {/* Desde 1101 px el contenido se queda a la vista bajo la barra fija (44 px) al bajar por la partida. */}
      <div className="lg:sticky lg:top-11 lg:max-h-[calc(100dvh-2.75rem)] lg:overflow-y-auto min-w-0">
      {(tag || title) && (
        <div className="flex items-center gap-1.5 px-2.5 py-2 border-b border-border font-semibold min-w-0">
          {tag && <Pill shape="tag">{tag}</Pill>}
          <span className="truncate">{title}</span>
        </div>
      )}
      {children}
      </div>
    </aside>
  );
}

/** .pa-insp — native <details>, so it works with keyboard (Enter/Space on the summary). */
export function InspectorSection({
  title,
  defaultOpen = true,
  className,
  children,
}: { title: React.ReactNode; defaultOpen?: boolean; className?: string; children: React.ReactNode }) {
  return (
    <details open={defaultOpen} className={cn("group border-b border-border", className)}>
      <summary className="flex justify-between items-center px-2.5 py-2 font-semibold cursor-pointer list-none [&::-webkit-details-marker]:hidden focus-visible:-outline-offset-2 max-md:min-h-11">
        {title}
        <span aria-hidden className="text-text-3">
          <span className="group-open:hidden">▸</span>
          <span className="hidden group-open:inline">▾</span>
        </span>
      </summary>
      <div className="grid gap-2 px-2.5 pb-2.5">{children}</div>
    </details>
  );
}
