import { ExternalLink } from "lucide-react";
import { Canvas } from "@/components/arena/ide-shell";
import { buttonVariants } from "@/components/ui/button";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { KeyValue } from "@/components/ui/key-value";
import { PageHead } from "@/components/ui/page-head";
import { Pill } from "@/components/ui/pill";
import { StatusDot } from "@/components/ui/status-dot";
import { estado, metricas } from "@/lib/api";
import { useApi } from "@/lib/use-api";
import { Cargando, ErrorPanel } from "./comun";
import { Marco } from "./marco";

const SERVICIOS: Record<string, string> = {
  panel: "Panel", litellm: "Proxy de modelos", prometheus: "Métricas", grafana: "Tableros", nats: "Bus de eventos",
};
const METRICAS: Array<[key: "tokens_por_segundo" | "cache_kv", humano: string, consulta: string, vacio: string]> = [
  ["tokens_por_segundo", "Tokens por segundo", "sum(rate(litellm_output_tokens_metric_total[5m]))", "sin muestra (normal en reposo)"],
  ["cache_kv", "Uso de caché del modelo", "vllm:kv_cache_usage_perc", "sin muestra (Ollama no la publica)"],
];

/** Human name, with the technical name in gray. */
const Tecnico = ({ h, t }: { h: string; t: string }) => (
  <span>{h} <code className="bg-transparent p-0 font-mono text-2xs text-text-3">{t}</code></span>
);

export function Sandbox() {
  const e = useApi(estado, []);
  const m = useApi(metricas, []);
  const caidos = e.estado === "ok" ? Object.values(e.datos.servicios).filter((v) => !v).length : 0;
  return (
    <Marco>
      <Canvas>
        <PageHead title="Estado" question="¿Está todo funcionando?" source="GET /api/estado · /api/metricas" />
        <div className="grid grid-cols-2 gap-3 items-start min-w-0 max-md:grid-cols-1">
          <Card>
            <CardHeader>{e.estado !== "ok" ? "Servicios" : caidos ? `Servicios: ${caidos} caído${caidos > 1 ? "s" : ""}` : "Servicios: todos arriba"}</CardHeader>
            <CardBody>
              {e.estado === "cargando" && <Cargando />}
              {e.estado === "error" && <ErrorPanel error={e.error} />}
              {e.estado === "ok" && (
                <>
                  <ul className="grid gap-1 m-0 p-0 list-none text-ui">
                    {Object.entries(e.datos.servicios).map(([k, ok]) => (
                      <li key={k} className="flex flex-wrap items-center gap-2">
                        <StatusDot status={ok ? "ok" : "err"} />
                        <Tecnico h={SERVICIOS[k] ?? k} t={k} />
                        <span className={ok ? "text-text-2" : "text-red-ink"}>{ok ? "arriba" : "caído"}</span>
                      </li>
                    ))}
                  </ul>
                  <KeyValue items={[
                    [<Tecnico h="Modelo" t="modelo" />, e.datos.modelo],
                    [<Tecnico h="Reglas" t="version_reglas" />, e.datos.version_reglas],
                    [<Tecnico h="Alias" t="alias" />, e.datos.alias.join(" · ")],
                  ]} />
                </>
              )}
            </CardBody>
          </Card>
          <Card>
            <CardHeader>Métricas</CardHeader>
            <CardBody>
              {m.estado === "cargando" && <Cargando />}
              {m.estado === "error" && <ErrorPanel error={m.error} />}
              {m.estado === "ok" && (
                <ul className="grid gap-1 m-0 p-0 list-none text-ui">
                  {METRICAS.map(([k, h, q, vacio]) => (
                    <li key={k} className="flex flex-wrap items-center gap-2" title={`${k}: ${m.datos[k] ?? "null"} · ${q}`}>
                      <Tecnico h={h} t={k} />
                      {m.datos[k] == null ? <Pill>{vacio}</Pill> : <strong className="tabular-nums">{m.datos[k]!.toFixed(2)}</strong>}
                    </li>
                  ))}
                </ul>
              )}
              <div>
                <a className={buttonVariants({ size: "sm" })} href="http://localhost:3000" target="_blank" rel="noopener">
                  <ExternalLink aria-hidden />Grafana
                </a>
              </div>
            </CardBody>
          </Card>
        </div>
      </Canvas>
    </Marco>
  );
}
