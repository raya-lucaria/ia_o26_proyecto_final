import { cva } from "class-variance-authority";
import { cn } from "@/lib/utils";

/** .pa2-team — 10 px team square; the referee is gray. Decorative: the team name goes next to it. */
export const teamSquareVariants = cva("inline-block flex-none size-2.5 rounded-2xs", {
  variants: { team: { rojo: "bg-red", azul: "bg-accent", arbitro: "bg-text-3" } },
  defaultVariants: { team: "arbitro" },
});

export function TeamSquare({ team, className }: { team: string; className?: string }) {
  const t = team === "rojo" || team === "azul" ? team : "arbitro";
  return <span aria-hidden className={cn(teamSquareVariants({ team: t }), className)} />;
}
