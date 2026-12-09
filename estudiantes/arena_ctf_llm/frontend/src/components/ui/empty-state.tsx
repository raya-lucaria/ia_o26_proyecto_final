import * as React from "react";
import { Inbox } from "lucide-react";
import { cn } from "@/lib/utils";

/** .empty — solid box with icon, title, text and optional action. */
export function EmptyState({
  icon,
  title,
  children,
  action,
  className,
}: { icon?: React.ReactNode; title: React.ReactNode; children?: React.ReactNode; action?: React.ReactNode; className?: string }) {
  return (
    <div
      className={cn(
        "grid justify-items-center gap-1.5 px-4 py-6 text-center text-text-2 bg-surface-2 border border-border-strong rounded-lg [&_svg]:size-6 [&_svg]:text-text-3",
        className,
      )}
    >
      {icon ?? <Inbox aria-hidden />}
      <span className="font-semibold text-text">{title}</span>
      {children && <span className="text-sm">{children}</span>}
      {action}
    </div>
  );
}
