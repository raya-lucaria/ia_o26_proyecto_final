import * as React from "react";
import { cn } from "@/lib/utils";

/** .kv — property/value pairs. */
export function KeyValue({
  items,
  className,
}: { items: Array<[React.ReactNode, React.ReactNode]>; className?: string }) {
  return (
    <dl className={cn("grid grid-cols-[minmax(var(--spacing-kv-label),38%)_minmax(0,1fr)] gap-x-2 gap-y-1.5 items-center m-0", className)}>
      {items.map(([k, v], i) => (
        <React.Fragment key={i}>
          <dt className="text-text-2">{k}</dt>
          <dd className="m-0 min-w-0 wrap-anywhere">{v}</dd>
        </React.Fragment>
      ))}
    </dl>
  );
}
