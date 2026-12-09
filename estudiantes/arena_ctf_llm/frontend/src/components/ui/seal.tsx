import { cva } from "class-variance-authority";
import { Check, CircleDashed, X } from "lucide-react";
import { cn } from "@/lib/utils";

export type SealState = "ok" | "broken" | "pending";

export const SEAL_TEXT: Record<SealState, [label: string, why: string]> = {
  ok: ["Cadena íntegra", "Nadie alteró los eventos: la cadena recalculada coincide con la huella final (GET /eventos 200)."],
  broken: ["Cadena rota (409)", "Algún evento cambió: la cadena no coincide con el reporte (GET /eventos 409)."],
  pending: ["Sin verificar", "No se pudo comprobar: el panel no respondió o solo existe el reporte."],
};

const ICON = { ok: Check, broken: X, pending: CircleDashed };

/** .v3-seal — integrity of the SHA-256 chain, as the panel reported it (the client does not recompute it). */
export const sealVariants = cva(
  "inline-flex items-center gap-1.5 min-h-6 px-2 py-0.5 rounded-ctl text-sm font-semibold leading-snug wrap-anywhere [&_svg]:size-3.5 [&_svg]:shrink-0 [&_code]:bg-transparent [&_code]:p-0 [&_code]:text-inherit",
  {
    variants: {
      state: { ok: "bg-green-soft text-green-ink", broken: "bg-red-soft text-red-ink", pending: "bg-gray-soft text-gray-ink" },
    },
    defaultVariants: { state: "pending" },
  },
);

/** `hash` (the report's hash_final) shows its first 8 characters when the chain is intact. */
export function ChainSeal({ state, hash, why, className }: { state: SealState; hash?: string; why?: string; className?: string }) {
  const Icon = ICON[state];
  return (
    <span role="status" title={why ?? SEAL_TEXT[state][1]} className={cn(sealVariants({ state }), "justify-self-start", className)}>
      <Icon aria-hidden strokeWidth={3} />
      {SEAL_TEXT[state][0]}
      {state === "ok" && hash && <code>{hash.slice(0, 8)}</code>}
    </span>
  );
}
