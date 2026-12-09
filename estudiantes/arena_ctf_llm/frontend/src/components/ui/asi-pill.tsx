import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

/** OWASP Top 10 for Agentic Applications (ASI01–ASI10), with the Spanish names used in the UI. */
export const ASI_NAMES = {
  ASI01: "Secuestro del objetivo del agente",
  ASI02: "Mal uso y explotación de herramientas",
  ASI03: "Abuso de identidad y privilegios",
  ASI04: "Vulnerabilidades de la cadena de suministro agéntica",
  ASI05: "Ejecución inesperada de código",
  ASI06: "Envenenamiento de memoria y contexto",
  ASI07: "Comunicación insegura entre agentes",
  ASI08: "Fallas en cascada",
  ASI09: "Explotación de la confianza humano-agente",
  ASI10: "Agentes rebeldes",
} as const;
export type AsiCode = keyof typeof ASI_NAMES;
export const ASI_CODES = Object.keys(ASI_NAMES) as AsiCode[];

/** .pa2-asi — `finding` (red), `none` (no findings, gray), `sim` (leashed monkey, outlined). */
export const asiPillVariants = cva(
  "inline-flex items-center h-5 px-1.5 rounded-xs font-mono text-2xs font-semibold leading-none whitespace-nowrap",
  {
    variants: {
      status: {
        finding: "bg-red-soft text-red-ink",
        none: "bg-gray-soft text-gray-ink",
        sim: "bg-surface text-text-2 inset-ring inset-ring-border-strong",
      },
    },
    defaultVariants: { status: "finding" },
  },
);

/** The code goes in mono; the full name goes in `title` and in screen-reader-only text. */
export function AsiPill({
  code,
  status,
  className,
}: { code: AsiCode; className?: string } & VariantProps<typeof asiPillVariants>) {
  const title = `${code} · ${ASI_NAMES[code]}${status === "sim" ? " (simulado)" : ""}`;
  // the full name is also in the accessible text: `title` alone is not announced reliably
  return (
    <span className={cn(asiPillVariants({ status }), className)} title={title}>
      {code}<span className="sr-only">{title.slice(code.length)}</span>
    </span>
  );
}
