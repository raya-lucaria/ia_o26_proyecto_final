import * as React from "react";
import { Copy } from "lucide-react";
import { cn } from "@/lib/utils";
import { Button } from "./button";

/** .v3-cmd — a CLI command in a code block with a copy button. The result is announced
 *  in a polite status region. */
export function CopyCommand({ command, className }: { command: string; className?: string }) {
  const [msg, setMsg] = React.useState("");
  const copiar = () =>
    navigator.clipboard
      ? navigator.clipboard.writeText(command).then(() => setMsg("Comando copiado"), () => setMsg("No se pudo copiar; selecciona el texto"))
      : setMsg("No se pudo copiar; selecciona el texto");
  return (
    <div className={cn("flex items-start gap-1.5 min-w-0", className)}>
      <pre className="flex-1 min-w-0 m-0 px-3 py-2.5 whitespace-pre-wrap wrap-anywhere bg-surface-2 border border-border rounded-lg font-mono text-sm leading-normal text-text">
        {command}
      </pre>
      <Button size="icon-sm" aria-label={`Copiar comando: ${command.slice(0, 60)}`} title="Copiar" onClick={copiar}>
        <Copy aria-hidden />
      </Button>
      <span role="status" className="sr-only">{msg}</span>
    </div>
  );
}
