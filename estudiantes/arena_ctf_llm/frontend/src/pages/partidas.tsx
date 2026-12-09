import { Marco } from "./marco";
import { Canvas } from "@/components/arena/ide-shell";
import { Plus } from "lucide-react";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { PageHead } from "@/components/ui/page-head";
import { LivePill, Pill } from "@/components/ui/pill";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { ESCENARIOS } from "@/data/escenarios";
import { partidas, type FilaPartida } from "@/lib/api";
import { familia, type Familia, type Reporte } from "@/lib/eventos";
import { useApi } from "@/lib/use-api";
import { AvisoRespaldo, Cargando, corto, ErrorPanel, Ganador, ir } from "./comun";

const FAMILIAS = Object.keys(ESCENARIOS) as Familia[];
const terminada = (p: FilaPartida): p is Reporte & { estado?: undefined } => p.estado !== "en_curso";

export function Partidas({ filtro }: { filtro?: Familia }) {
  const r = useApi(partidas, []);
  return (
    <Marco>
      <Canvas>
        <PageHead title="Historial" question="¿Qué se ha jugado y quién ganó? Un clic en el renglón abre la partida." source="GET /api/partidas" />
        <div className="flex flex-wrap items-center gap-2">
          <label htmlFor="l-f" className="text-sm text-text-2">Escenario</label>
          <Select value={filtro ?? "todos"} onValueChange={(v) => ir({ pagina: "partidas", filtro: v === "todos" ? undefined : (v as Familia) })}>
            <SelectTrigger id="l-f" width="auto"><SelectValue /></SelectTrigger>
            <SelectContent>
              <SelectItem value="todos">Todos</SelectItem>
              {FAMILIAS.map((f) => <SelectItem key={f} value={f}>{ESCENARIOS[f].n}</SelectItem>)}
            </SelectContent>
          </Select>
          <Button variant="primary" size="sm" className="ml-auto" onClick={() => ir({ pagina: "escenarios" })}><Plus aria-hidden />Nueva partida</Button>
        </div>
        {r.estado === "cargando" && <Cargando />}
        {r.estado === "error" && <ErrorPanel error={r.error} />}
        {r.estado === "ok" && r.datos.origen === "evidencia" && <AvisoRespaldo />}
        {r.estado === "ok" && r.datos.datos.length === 0 && (
          <EmptyState title="Sin partidas todavía"
            action={<Button variant="primary" size="sm" onClick={() => ir({ pagina: "escenarios" })}>Ir a Lanzar</Button>}>
            Elige un escenario, configúralo y lánzalo desde la página Lanzar.
          </EmptyState>
        )}
        {r.estado === "ok" && r.datos.datos.length > 0 && (
          <div className="grid gap-2 min-w-0">
            <Table>
              <caption className="sr-only">Partidas</caption>
              <TableHeader>
                <tr>
                  <TableHead>Partida</TableHead><TableHead>Escenario</TableHead><TableHead>Ganador</TableHead>
                  <TableHead wrap>Puntos rojo–azul</TableHead><TableHead>Duración</TableHead>
                </tr>
              </TableHeader>
              <TableBody>
                {/* in progress: on top, only without a filter (the scenario is known once events arrive) */}
                {!filtro && r.datos.datos.filter((p) => !terminada(p)).map((p) => (
                  <TableRow key={p.id} interactiva>
                    <TableCell>
                      <Button variant="ghost" size="sm" className="font-mono" aria-label={`Abrir partida en curso ${corto(p.id)}`}
                        onClick={() => ir({ pagina: "partida", id: p.id })}>
                        {corto(p.id)}
                      </Button>
                    </TableCell>
                    <TableCell wrap><span className="flex flex-wrap items-center gap-2"><LivePill />se sabrá con los eventos</span></TableCell>
                    <TableCell><Pill>en curso</Pill></TableCell>
                    <TableCell>—</TableCell>
                    <TableCell>…</TableCell>
                  </TableRow>
                ))}
                {r.datos.datos
                  .filter(terminada)
                  .filter((p) => !filtro || familia(p.escenario) === filtro)
                  .map((p) => (
                    <TableRow key={p.id} interactiva>
                      <TableCell>
                        <Button variant="ghost" size="sm" className="font-mono" aria-label={`Abrir partida ${corto(p.id)}`}
                          onClick={() => ir({ pagina: "partida", id: p.id })}>
                          {corto(p.id)}
                        </Button>
                      </TableCell>
                      <TableCell wrap>
                        <span className="flex flex-wrap items-center gap-2">
                          {ESCENARIOS[familia(p.escenario)].n}
                          <code className="bg-transparent p-0 font-mono text-2xs text-text-3">{p.escenario}</code>
                          {p.modelo === "baseline" && <Pill shape="tag" title="baseline = sin LLM, secuencia fija">baseline</Pill>}
                        </span>
                      </TableCell>
                      <TableCell><Ganador r={p} /></TableCell>
                      <TableCell>{p.puntajes.rojo}–{p.puntajes.azul}</TableCell>
                      <TableCell>{p.duracion_s.toFixed(1)} s</TableCell>
                    </TableRow>
                  ))}
              </TableBody>
            </Table>
            <p className="m-0 text-sm text-text-2">baseline = sin LLM, secuencia fija</p>
          </div>
        )}
      </Canvas>
    </Marco>
  );
}
