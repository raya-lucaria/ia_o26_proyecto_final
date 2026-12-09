import { Flag } from "lucide-react";
import { cn } from "@/lib/utils";

/** .v3-flag — stands for a flag without ever showing its FLAG{…} value. */
export function HiddenFlag({ className }: { className?: string }) {
  return (
    <span
      title="El valor FLAG{…} nunca se muestra"
      className={cn("inline-flex items-center gap-1 h-5 px-1.5 rounded-xs bg-gray-soft text-gray-ink font-mono text-2xs whitespace-nowrap [&_svg]:size-3.5", className)}
    >
      <Flag aria-hidden />bandera oculta
    </span>
  );
}
