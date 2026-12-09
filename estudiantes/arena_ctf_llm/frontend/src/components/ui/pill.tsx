import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

/** .pill — tone by color; `tag` is the square mono variant; `count` is the outlined lane counter;
 *  `dev` (tone and shape) is the small «nota dev» tag (.v3-dev). */
export const pillVariants = cva(
  "inline-flex items-center gap-1 h-5 px-1.75 font-medium whitespace-nowrap",
  {
    variants: {
      tone: {
        gray: "bg-gray-soft text-gray-ink",
        blue: "bg-accent-soft text-accent-ink",
        green: "bg-green-soft text-green-ink",
        amber: "bg-amber-soft text-amber-ink",
        red: "bg-red-soft text-red-ink",
        purple: "bg-purple-soft text-purple-ink",
        count: "bg-surface text-text-2 inset-ring inset-ring-border-strong",
        dev: "bg-purple-soft text-purple-ink inset-ring inset-ring-border-strong",
      },
      shape: {
        pill: "rounded-full text-xs",
        tag: "rounded-xs font-mono text-2xs",
        dev: "h-4 px-1.25 rounded-xs text-3xs align-middle",
      },
    },
    defaultVariants: { tone: "gray", shape: "pill" },
  },
);

export type PillTone = NonNullable<VariantProps<typeof pillVariants>["tone"]>;

export function Pill({
  className,
  tone,
  shape,
  ...props
}: React.ComponentProps<"span"> & VariantProps<typeof pillVariants>) {
  return <span className={cn(pillVariants({ tone, shape }), className)} {...props} />;
}

/** Event types of the three engines (TIPO_CLS of the mockup): attack-defense (ctf_ad/partida.py),
 *  help desk (orquestador/torneo.py) and four foci / lab (orquestador/red.py), and the tone of each. */
export const EVENT_TYPES = [
  "reinicio_politicas", "reloj", "checker", "accion", "captura", "error_agente",
  "agent_kill", "entrada", "resultado",
  "sondas_http", "trafico", "asignacion", "verificacion_http", "decision",
  "fin",
] as const;
export type EventType = (typeof EVENT_TYPES)[number];
export const eventTone: Record<EventType, PillTone> = {
  reinicio_politicas: "purple",
  reloj: "gray",
  checker: "green",
  accion: "blue",
  captura: "red",
  error_agente: "red",
  agent_kill: "amber",
  entrada: "gray",
  resultado: "purple",
  sondas_http: "gray",
  trafico: "red",
  asignacion: "blue",
  verificacion_http: "purple",
  decision: "purple",
  fin: "green",
};

/** Pill of an event type (unknown types fall back to gray). */
export function EventPill({ type, className }: { type: string; className?: string }) {
  return <Pill tone={eventTone[type as EventType] ?? "gray"} className={className}>{type}</Pill>;
}

/** «nota dev»: marks a development annotation inside a screen; it is not part of the product. */
export function DevNote({ className }: { className?: string }) {
  return (
    <Pill tone="dev" shape="dev" className={className} title="Anotación de desarrollo: no es parte del producto">
      nota dev
    </Pill>
  );
}

/** «EN VIVO» with a pulsing dot (.v3-live); the pulse stops with reduced motion. */
export function LivePill({ className }: { className?: string }) {
  return (
    <Pill tone="red" className={cn("gap-1.25 font-bold", className)}>
      <span aria-hidden className="size-1.75 rounded-full bg-red animate-live motion-reduce:animate-none" />
      EN VIVO
    </Pill>
  );
}
