import * as React from "react";
import { cn } from "@/lib/utils";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { KeyValue } from "@/components/ui/key-value";
import { Pill } from "@/components/ui/pill";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { TeamSquare } from "@/components/ui/team-square";
import type { FuncionApi } from "@/lib/api";
import { filasDeSchema } from "@/lib/funciones";

/** details.v3-fold — a file copied literally (prompt or config), folded, with its path in gray.
 *  `children` go above the text (the parameters of a function); without `path` the summary is alone. */
export function SourceFold({ summary, path, text, className, children }: {
  summary: React.ReactNode; path?: string; text: string; className?: string; children?: React.ReactNode;
}) {
  return (
    <details className={cn("group/fold border border-border rounded-lg bg-surface px-3 py-2 min-w-0", className)}>
      <summary className="font-semibold cursor-pointer group-open/fold:mb-2 max-md:min-h-11">
        {summary}
        {path && <> · <code className="bg-transparent p-0 font-mono text-2xs text-text-3 font-normal wrap-anywhere">{path}</code></>}
      </summary>
      {children}
      {text && (
        <pre className="m-0 px-3 py-2.5 whitespace-pre-wrap wrap-anywhere bg-surface-2 border border-border rounded-lg font-mono text-sm leading-normal text-text">
          {text}
        </pre>
      )}
    </details>
  );
}

/** The parameters of a function as a compact table (Parámetro · Tipo · Valores · Req.), from its
 *  JSON Schema (`filasDeSchema`); nothing when the schema has no properties. */
export function ParamTable({ nombre, parametros }: { nombre: string; parametros?: unknown }) {
  const filas = filasDeSchema(parametros);
  if (!filas.length) return null;
  return (
    <Table>
      <caption className="sr-only">Parámetros de {nombre}</caption>
      <TableHeader>
        <tr><TableHead>Parámetro</TableHead><TableHead>Tipo</TableHead><TableHead>Valores</TableHead><TableHead>Req.</TableHead></tr>
      </TableHeader>
      <TableBody>
        {filas.map((p) => (
          <TableRow key={p.nombre}>
            <TableCell className="font-mono">{p.nombre}</TableCell>
            <TableCell className="font-mono">{p.tipo}</TableCell>
            <TableCell wrap className="font-mono">{p.valores || "—"}</TableCell>
            <TableCell>{p.requerido ? "sí" : "no"}</TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}

/** The functions of an agent (actions or tools): name (mono) and description always visible;
 *  folded, the parameters (from the JSON Schema) and the code that runs it. */
export function FunctionList({ title, items, className }: { title: React.ReactNode; items: FuncionApi[]; className?: string }) {
  return (
    <div className={cn("grid gap-1.5 min-w-0", className)}>
      <span className="text-2xs font-semibold text-text-3 uppercase tracking-caps">{title}</span>
      <ul className="grid gap-1.5 m-0 p-0 list-none min-w-0">
        {items.map((f) => {
          const filas = filasDeSchema(f.parametros);
          const cabeza = (
            <>
              <code className="bg-transparent p-0 font-mono text-sm">{f.nombre}</code>
              {f.descripcion && <span className="block font-normal text-text-2">{f.descripcion}</span>}
            </>
          );
          return (
            <li key={f.nombre} className="min-w-0">
              {!filas.length && !f.definicion ? (
                <span className="block border border-border rounded-lg bg-surface px-3 py-2">{cabeza}</span>
              ) : (
                <SourceFold summary={cabeza} text={f.definicion ?? ""}>
                  <div className="grid gap-2 mb-2 min-w-0">
                  <ParamTable nombre={f.nombre} parametros={f.parametros} />
                  {f.fuente && <code className="bg-transparent p-0 font-mono text-2xs text-text-3 wrap-anywhere">{f.fuente}</code>}
                  </div>
                </SourceFold>
              )}
            </li>
          );
        })}
      </ul>
    </div>
  );
}

/** Agent card (.v3-ag): team, name and type (LLM in blue), an optional plain summary (what, why,
 *  how), facts in KeyValue, then whatever goes below (sample output, folded prompt, sources). `id` is the target of «Ver definición →». */
export function AgentCard({
  team,
  name,
  type,
  items,
  summary,
  children,
  className,
  ...props
}: Omit<React.ComponentProps<"div">, "children"> & {
  team: "rojo" | "azul";
  name: React.ReactNode;
  type?: string | null;
  items: Array<[React.ReactNode, React.ReactNode]>;
  summary?: { que: React.ReactNode; porque: React.ReactNode; como: React.ReactNode };
  children?: React.ReactNode;
}) {
  return (
    <Card tabIndex={-1} className={cn("scroll-mt-16", className)} {...props}>
      <CardHeader>
        <span className="flex flex-wrap items-center gap-2"><TeamSquare team={team} />{name}</span>
        {type && <Pill tone={type === "LLM" ? "blue" : "gray"}>{type}</Pill>}
      </CardHeader>
      <CardBody>
        {summary && (
          <dl className="grid gap-1.5 m-0 min-w-0">
            {([["Qué hace", summary.que], ["Por qué", summary.porque], ["Cómo", summary.como]] as const).map(([k, v]) => (
              <div key={k} className="min-w-0">
                <dt className="text-2xs font-semibold text-text-3 uppercase tracking-caps">{k}</dt>
                <dd className="m-0 text-base text-text">{v}</dd>
              </div>
            ))}
          </dl>
        )}
        <KeyValue items={items} />
        {children}
      </CardBody>
    </Card>
  );
}
