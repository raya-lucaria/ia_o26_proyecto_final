import { Canvas } from "@/components/arena/ide-shell";
import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { KeyValue } from "@/components/ui/key-value";
import { PageHead } from "@/components/ui/page-head";
import { Play } from "lucide-react";
import { TeamSquare } from "@/components/ui/team-square";
import { ESCENARIOS } from "@/data/escenarios";
import { escenarios, type Escenario } from "@/lib/api";
import type { Familia } from "@/lib/eventos";
import { useApi } from "@/lib/use-api";
import { Cargando, ErrorPanel, ir } from "./comun";
import { Marco } from "./marco";

/** One line with what /api/escenarios says about a scenario (fields differ per engine). */
function ficha(e: Escenario): string {
  const x = e as Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any -- free-form YAML
  if (x.azul) return `${x.rojos} emisor(es) · azul ${x.azul.modelo} · temperatura ${x.azul.temperatura} · presupuesto ${x.presupuesto?.azul} tok`;
  if (x.ventana_s) return `${x.focos} focos · ${x.defensores} investigadores · ventana ${x.ventana_s} s`;
  return [x.equipos && `${x.equipos} equipos`, x.modelo, x.version_reglas].filter(Boolean).join(" · ");
}

const Equipo = ({ t }: { t: "rojo" | "azul" }) => <span className="flex items-center gap-2"><TeamSquare team={t} />{t === "rojo" ? "Rojo" : "Azul"}</span>;

export function Escenarios() {
  const r = useApi(escenarios, []);
  return (
    <Marco>
      <Canvas>
        <PageHead title="Lanzar" question="¿Qué modo quieres jugar y cómo se gana?" source="GET /api/escenarios" />
        {r.estado === "cargando" && <Cargando />}
        {r.estado === "error" && <ErrorPanel error={r.error} />}
        <div className="grid grid-cols-2 gap-3 min-w-0 max-md:grid-cols-1">
          {(Object.keys(ESCENARIOS) as Familia[]).map((k) => {
            const E = ESCENARIOS[k];
            const delPanel = r.estado === "ok" ? r.datos.filter((e) => E.api.includes(e.nombre)) : [];
            return (
              <Card key={k}>
                <CardHeader>
                  <h2 className="m-0 text-base font-semibold">{E.n}</h2>
                  {k === "ad" && <code className="bg-transparent p-0 font-mono text-2xs text-text-3 font-normal wrap-anywhere">{E.ids}</code>}
                </CardHeader>
                <CardBody>
                  <p className="m-0 text-sm">{E.que}</p>
                  <KeyValue
                    items={[
                      [<Equipo t="rojo" />, E.rojoFicha ?? E.rojo],
                      [<Equipo t="azul" />, E.azul],
                      ["Puntaje", E.pts],
                      ...(delPanel.length
                        ? [["Del panel", <ul className="grid gap-1 m-0 p-0 list-none">{delPanel.map((e) => (
                            <li key={e.nombre}><code className="bg-transparent p-0 font-mono text-2xs text-text-3">{e.nombre}</code> {ficha(e)}</li>
                          ))}</ul>] as [string, React.ReactNode]]
                        : []),
                    ]}
                  />
                  {E.par && <p className="m-0 text-sm text-text-2">{E.par}</p>}
                  <div className="flex flex-wrap items-center gap-2">
                    <Button variant="primary" aria-label={`Configurar y lanzar ${E.n}`} onClick={() => ir({ pagina: "lanzar", familia: k })}>
                      <Play aria-hidden />Configurar y lanzar
                    </Button>
                    <Button variant="ghost" size="sm" aria-label={`Ver definición de los agentes de ${E.n}`} onClick={() => ir({ pagina: "agentes", ancla: E.agentes })}>
                      Ver definición →
                    </Button>
                  </div>
                </CardBody>
              </Card>
            );
          })}
        </div>
      </Canvas>
    </Marco>
  );
}
