import * as React from "react";
import { cn } from "@/lib/utils";
import { DevNote } from "./pill";

/** .v3-pagehead — title, the question the page answers, and its data source as a «nota dev». */
export function PageHead({
  title,
  question,
  source,
  className,
}: { title: React.ReactNode; question: React.ReactNode; source?: string; className?: string }) {
  return (
    <div className={cn("grid gap-0.5 min-w-0", className)}>
      <h1 className="m-0 text-h3 font-semibold">{title}</h1>
      <p className="m-0 text-sm text-text-2">{question}</p>
      {source && (
        <span className="text-xs text-text-3 wrap-anywhere">
          <DevNote /> fuente: <code className="bg-transparent p-0">{source}</code>
        </span>
      )}
    </div>
  );
}
