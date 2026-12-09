import * as React from "react";
import { cn } from "@/lib/utils";
import { EventPill } from "./pill";
import { TeamSquare } from "./team-square";

/** .console — head (title and filters) + mono body that scrolls on its own. */
export function Console({ className, ...props }: React.ComponentProps<"div">) {
  return <div className={cn("bg-surface border-t border-border min-w-0", className)} {...props} />;
}

export function ConsoleHead({ className, ...props }: React.ComponentProps<"div">) {
  return (
    <div
      className={cn("flex flex-wrap items-center justify-between gap-2 px-2 border-b border-border min-w-0", className)}
      {...props}
    />
  );
}

/** .pa2-filters — label + select pairs («Quién», «Tipo»). */
export function ConsoleFilters({ className, ...props }: React.ComponentProps<"div">) {
  return <div className={cn("flex flex-wrap items-center gap-x-2.5 gap-y-1.5 py-1.5 text-sm", className)} {...props} />;
}

export function ConsoleBody({ className, ...props }: React.ComponentProps<"div">) {
  return (
    <div
      className={cn("relative px-2.5 py-1.5 max-h-60 overflow-auto font-mono text-sm leading-console", className)}
      {...props}
    />
  );
}

/** .v3-ev — envelope of one event: number and second (or turn), type, team, who and summary,
 *  then `extra` (ASI pills, origin chip). It is a real button: clicking it moves the player to
 *  that event; `pressed` marks the event open in the inspector. The summary wraps. */
export function EventLine({
  n,
  t,
  type,
  team,
  who,
  children,
  extra,
  pressed = false,
  onClick,
  className,
}: {
  n: number;
  t: string;
  type: string;
  team: string;
  who: string;
  children: React.ReactNode;
  extra?: React.ReactNode;
  pressed?: boolean;
  onClick?: () => void;
  className?: string;
}) {
  return (
    <button
      type="button"
      aria-pressed={pressed}
      onClick={onClick}
      className={cn(
        "flex flex-wrap items-baseline gap-x-2 gap-y-0.5 w-full px-1 py-0.5 border-0 rounded-ctl bg-transparent text-left cursor-pointer hover:bg-surface-2 aria-pressed:bg-accent-soft max-md:min-h-11",
        className,
      )}
    >
      <span className="text-text-3 whitespace-nowrap">#{n} · {t}</span>
      <EventPill type={type} />
      <TeamSquare team={team} />
      <span className="text-accent-ink whitespace-nowrap">{who}</span>
      <span className="flex-[1_1_var(--spacing-wrap-cell)] min-w-0 wrap-break-word text-text">{children}</span>
      {extra}
    </button>
  );
}
