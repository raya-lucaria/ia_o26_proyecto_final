import * as React from "react";
import { cn } from "@/lib/utils";
import { Pill } from "@/components/ui/pill";
import { TeamSquare } from "@/components/ui/team-square";

/** .v3-duo — two columns ROJO | AZUL; stacked at 760 px or less. */
export function Lanes({ className, ...props }: React.ComponentProps<"div">) {
  return <div className={cn("grid grid-cols-2 gap-4 items-start min-w-0 max-md:grid-cols-1", className)} {...props} />;
}

const NAME = { rojo: "Rojo", azul: "Azul" } as const;

/** .pa-lane — head = team square + uppercase name + tokens pill; then the team's role in one line
 *  (`role`, with its «Ver definición →» in `action`) and the 2–3 cards of the scenario. */
export function Lane({
  team,
  tokens,
  role,
  action,
  className,
  children,
  ...props
}: Omit<React.ComponentProps<"div">, "role"> & { team: "rojo" | "azul"; tokens?: React.ReactNode; role?: React.ReactNode; action?: React.ReactNode }) {
  return (
    <div role="group" aria-label={NAME[team]} {...props} className={cn("grid gap-2 content-start min-w-0", className)}>
      <div className="flex flex-wrap items-center gap-1.5 text-ui font-bold text-text uppercase tracking-caps">
        <TeamSquare team={team} />
        <span>{NAME[team]}</span>
        {tokens !== undefined && <Pill tone="count" className="normal-case tracking-normal">{tokens}</Pill>}
      </div>
      {(role || action) && <p className="m-0 text-sm text-text-2">{role} {action}</p>}
      {children}
    </div>
  );
}
