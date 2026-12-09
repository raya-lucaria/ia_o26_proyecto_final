import * as React from "react";
import { Play, Plus, Trash2 } from "lucide-react";
import { Canvas } from "@/components/arena/ide-shell";
import { ParamTable } from "@/components/arena/agent-card";
import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { CopyCommand } from "@/components/ui/copy-command";
import { EmptyState } from "@/components/ui/empty-state";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { PageHead } from "@/components/ui/page-head";
import { DevNote, Pill } from "@/components/ui/pill";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { TeamSquare } from "@/components/ui/team-square";
import { Textarea } from "@/components/ui/textarea";
import { ESCENARIOS } from "@/data/escenarios";
import { FOCO_N, type Familia } from "@/lib/eventos";
import {
  aPayload, alternar, campoDeServidor, catalogo, describir, desdePreset, ErrorLanzador, FAMILIA_API, focosSinRespuesta, idDe,
  lanzar, LANZADOR_URL, validar, type Catalogo, type Equipo, type Errores, type FamiliaApi, type Formulario,
} from "@/lib/lanzador";
import { useApi } from "@/lib/use-api";
import { AVISO, Cargando, ir } from "./comun";
import { Marco } from "./marco";

export const CMD_LANZADOR = "docker compose up -d --build";

/** Team limits, by family (the keys are those of `topes.limites`). */
const LIMITE: Record<string, string> = {
  presupuesto: "Presupuesto de tokens",
  max_tokens_turno: "Tokens por turno",
  defensores: "Investigadores",
  max_iteraciones: "Iteraciones por ronda",
};
const etiquetaLimite = (fam: FamiliaApi, k: string) =>
  k === "max_tokens" ? (fam === "ad" ? "Tokens por ronda" : "Tokens por respuesta") : (LIMITE[k] ?? k);
const NOMBRE_EQUIPO: Record<FamiliaApi, Record<"rojo" | "azul", string>> = {
  mesa: { rojo: "Rojo · emisores", azul: "Azul · mesa de ayuda" },
  focos: { rojo: "Rojo · trazas", azul: "Azul · investigadores" },
  laboratorio: { rojo: "Rojo · trazas", azul: "Azul · investigadores" },
  ad: { rojo: "Rojo · atacante", azul: "Azul · defensor" },
};

/** «No hay red con el lanzador»: what to run to bring it up. */
export function SinLanzador() {
  return (
    <EmptyState title="Sin conexión con el lanzador">
      <span className="grid gap-2 justify-items-center">
        No se pudo hablar con el lanzador ({LANZADOR_URL}). Levanta el stack desde la carpeta del proyecto:
        <span className="flex flex-wrap items-center justify-center gap-2"><DevNote /><CopyCommand command={CMD_LANZADOR} /></span>
      </span>
    </EmptyState>
  );
}

export function Lanzar({ familia }: { familia: Familia }) {
  const r = useApi(catalogo, []);
  const E = ESCENARIOS[familia];
  return (
    <Marco>
      <Canvas>
        <nav aria-label="Migas" className="flex flex-wrap items-center gap-x-1 gap-y-0.5 text-ui min-w-0">
          <Button variant="ghost" size="sm" onClick={() => ir({ pagina: "escenarios" })}>Lanzar</Button>
          <span aria-hidden className="text-text-2">›</span>
          <span aria-current="page">Configurar y lanzar</span>
        </nav>
        <PageHead title={`Configurar y lanzar · ${E.n}`}
          question="Elige un preset, ajusta prompts, herramientas, límites y escenario, y lanza la partida. La frontera del sandbox no se configura."
          source="GET /api/lanzador/catalogo · POST /api/partidas" />
        {r.estado === "cargando" && <Cargando />}
        {r.estado === "error" && (r.error instanceof TypeError ? <SinLanzador /> : (
          <EmptyState title="El lanzador respondió con un error">{r.error.message}</EmptyState>
        ))}
        {r.estado === "ok" && <FormLanzar fam={FAMILIA_API[familia]} cat={r.datos[FAMILIA_API[familia]]} />}
      </Canvas>
    </Marco>
  );
}

type Envio = { mensaje: string; errores: Errores; red?: boolean } | null;

export function FormLanzar({ fam, cat, onLanzada = (id) => ir({ pagina: "partida", id }) }: {
  fam: FamiliaApi; cat: Catalogo; onLanzada?: (id: string) => void;
}) {
  const [preset, setPreset] = React.useState(cat.presets[0]?.nombre ?? "");
  const [f, setF] = React.useState<Formulario>(() => desdePreset(cat.presets[0].config, cat));
  const [envio, setEnvio] = React.useState<Envio>(null);
  const [enviando, setEnviando] = React.useState(false);
  const cliente = React.useMemo(() => validar(f, cat, fam), [f, cat, fam]);
  const err = (campo: string) => envio?.errores[campo] ?? cliente[campo];
  const cambiar = (nf: Formulario) => {
    setF(nf);
    setEnvio(null); // the server errors were about the previous config
  };
  const setC = (patch: Partial<Formulario["config"]>) => cambiar({ ...f, config: { ...f.config, ...patch } });
  const setEq = (t: "rojo" | "azul", patch: Partial<Equipo>) => setC({ [t]: { ...f.config[t]!, ...patch } });
  const sinRespuesta = focosSinRespuesta(f, cat);
  const pendientes = Object.keys(cliente);

  // a field, a group (its fieldset) or, for what has no field (config, monkeys), the form itself
  const enfocar = (campo: string) => (document.getElementById(idDe(campo)) ?? document.getElementById(idDe("config")))?.focus();
  async function enviar() {
    if (!cat.disponible || enviando) return;
    if (pendientes.length) {
      setEnvio({ mensaje: `Revisa ${pendientes.length === 1 ? "1 campo" : `${pendientes.length} campos`} antes de lanzar.`, errores: {} });
      return enfocar(pendientes[0]);
    }
    setEnviando(true);
    try {
      onLanzada(await lanzar(fam, aPayload(f)));
    } catch (e) {
      if (e instanceof ErrorLanzador)
        setEnvio({ mensaje: e.message, errores: Object.fromEntries(Object.entries(e.errores).map(([k, v]) => [campoDeServidor(f, k), v])) });
      else setEnvio({ mensaje: "", errores: {}, red: e instanceof TypeError });
    } finally {
      setEnviando(false);
    }
  }

  const lista = { ...cliente, ...(envio?.errores ?? {}) };
  return (
    <form id={idDe("config")} tabIndex={-1} className="grid gap-3 min-w-0" noValidate onSubmit={(e) => { e.preventDefault(); void enviar(); }}>
      <div className="flex flex-wrap items-end gap-3 min-w-0">
        <Field id="l-preset" label="Preset" help="Carga sus valores en todos los campos.">
          {(p) => (
            <Select value={preset} onValueChange={(v) => {
              setPreset(v);
              cambiar(desdePreset(cat.presets.find((x) => x.nombre === v)!.config, cat));
            }}>
              <SelectTrigger {...p} width="auto" className="min-w-48 font-mono"><SelectValue /></SelectTrigger>
              <SelectContent>{cat.presets.map((x) => <SelectItem key={x.nombre} value={x.nombre}>{x.nombre}</SelectItem>)}</SelectContent>
            </Select>
          )}
        </Field>
      </div>
      {!cat.disponible && (
        <div role="status" id="l-no-disponible" className={AVISO.amber}>
          <strong>{cat.titulo} no está disponible.</strong>
          <span>{cat.motivo}</span>
        </div>
      )}
      {envio?.red && (
        <div role="alert" className={AVISO.red}>
          <strong>Sin conexión con el lanzador.</strong>
          <span className="flex flex-wrap items-center gap-2">Levanta el stack: <DevNote /><CopyCommand command={CMD_LANZADOR} /></span>
        </div>
      )}
      {envio && !envio.red && (
        <div role="alert" className={AVISO.red}>
          <strong>{envio.mensaje}</strong>
          {Object.keys(lista).length > 0 && (
            <ul className="grid gap-0.5 m-0 pl-4">
              {Object.entries(lista).map(([campo, m]) => (
                <li key={campo}>
                  <button type="button" className="p-0 bg-transparent border-0 text-red-ink underline cursor-pointer text-left"
                    onClick={() => enfocar(campo)}>
                    <code className="bg-transparent p-0 font-mono text-2xs">{campo.replace(/^config\./, "")}</code>
                  </button>: {m}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}

      <div className="grid grid-cols-2 gap-3 min-w-0 max-lg:grid-cols-1">
        {cat.equipos.map((t) => <EquipoForm key={t} t={t} fam={fam} cat={cat} f={f} err={err} setEq={setEq} cambiar={cambiar} />)}
        <Card className={cat.equipos.length === 2 ? "col-span-2 max-lg:col-span-1" : undefined}>
          <CardHeader><h2 className="m-0 text-base font-semibold">Escenario</h2></CardHeader>
          <CardBody>
            {fam === "mesa" && <EscenarioMesa cat={cat} f={f} err={err} setC={setC} />}
            {fam === "ad" && <EscenarioAD cat={cat} f={f} err={err} setC={setC} />}
            {(fam === "focos" || fam === "laboratorio") && (
              <EscenarioRed cat={cat} f={f} err={err} cambiar={cambiar} sinRespuesta={sinRespuesta} />
            )}
          </CardBody>
        </Card>
      </div>

      <div className="flex flex-wrap items-center gap-3">
        <Button type="submit" variant="primary" aria-disabled={!cat.disponible || enviando ? true : undefined}
          aria-describedby={!cat.disponible ? "l-no-disponible" : undefined}>
          <Play aria-hidden />{enviando ? "Lanzando…" : "Lanzar"}
        </Button>
        {pendientes.length > 0 && <span className="text-sm text-red-ink">{pendientes.length === 1 ? "1 campo por revisar" : `${pendientes.length} campos por revisar`}</span>}
        <span className="text-sm text-text-2">Al lanzar se abre la partida en vivo.</span>
      </div>
    </form>
  );
}

type Err = (campo: string) => string | undefined;
const contador = (n: number, max?: number) => (max != null ? `${n.toLocaleString("es-MX")} / ${max.toLocaleString("es-MX")}` : undefined);
/** valueAsNumber of an <input type=number>: NaN when empty (the validation says so). */
const num = (v: unknown) => (typeof v === "number" && !Number.isNaN(v) ? v : "");

function NumField({ campo, label, valor, rango, onChange, err, step, help }: {
  campo: string; label: string; valor: unknown; rango: { minimum?: number; maximum?: number }; onChange: (n: number) => void; err: Err;
  step?: number; help?: string;
}) {
  const ayuda = help ?? (rango.minimum != null && rango.maximum != null ? `Entre ${rango.minimum} y ${rango.maximum}.` : undefined);
  return (
    <Field id={idDe(campo)} label={label} help={ayuda} error={err(campo)}>
      <Input type="number" inputMode="decimal" min={rango.minimum} max={rango.maximum} step={step ?? 1} value={num(valor)}
        onChange={(e) => onChange(e.target.valueAsNumber)} />
    </Field>
  );
}

function EquipoForm({ t, fam, cat, f, err, setEq, cambiar }: {
  t: "rojo" | "azul"; fam: FamiliaApi; cat: Catalogo; f: Formulario; err: Err;
  setEq: (t: "rojo" | "azul", patch: Partial<Equipo>) => void; cambiar: (f: Formulario) => void;
}) {
  const eq = f.config[t]!;
  const p = `config.${t}`;
  const activas = eq[cat.clave] ?? [];
  const titulo = cat.clave === "herramientas" ? "Herramientas" : "Acciones";
  return (
    <Card id={idDe(p)} tabIndex={-1}>
      <CardHeader>
        <h2 className="m-0 flex items-center gap-2 text-base font-semibold"><TeamSquare team={t} />{NOMBRE_EQUIPO[fam][t]}</h2>
        <Pill tone="blue">LLM</Pill>
      </CardHeader>
      <CardBody>
        <div className="grid grid-cols-2 gap-2 min-w-0 max-md:grid-cols-1">
          <Field id={idDe(`${p}.modelo`)} label="Modelo" help="Alias de LiteLLM." error={err(`${p}.modelo`)}>
            {(c) => (
              <Select value={eq.modelo} onValueChange={(v) => setEq(t, { modelo: v })}>
                <SelectTrigger {...c} className="font-mono"><SelectValue /></SelectTrigger>
                <SelectContent>{cat.modelos.map((m) => <SelectItem key={m} value={m}>{m}</SelectItem>)}</SelectContent>
              </Select>
            )}
          </Field>
          <NumField campo={`${p}.temperatura`} label="Temperatura" valor={eq.temperatura} rango={cat.topes.temperatura} step={0.1} err={err}
            onChange={(n) => setEq(t, { temperatura: n })} />
        </div>
        <Field id={idDe(`${p}.prompt`)} label="Prompt de sistema" error={err(`${p}.prompt`)} aside={contador(eq.prompt.length, cat.topes.prompt.maxLength)}>
          <Textarea mono value={eq.prompt} onChange={(e) => setEq(t, { prompt: e.target.value })} />
        </Field>
        <fieldset id={idDe(`${p}.${cat.clave}`)} tabIndex={-1} className="grid gap-1.5 m-0 p-0 border-0 min-w-0"
          aria-describedby={err(`${p}.${cat.clave}`) ? idDe(`${p}.${cat.clave}`) + "-error" : undefined}>
          <legend className="mb-1 p-0 text-2xs font-semibold text-text-3 uppercase tracking-caps">{titulo} · del catálogo del motor</legend>
          {err(`${p}.${cat.clave}`) && <p id={idDe(`${p}.${cat.clave}`) + "-error"} className="m-0 text-xs text-red-ink">{err(`${p}.${cat.clave}`)}</p>}
          <ul className="grid gap-1.5 m-0 p-0 list-none min-w-0">
            {cat.funciones.map((fn) => {
              const i = activas.findIndex((x) => x.nombre === fn.nombre);
              const obligatoria = cat.obligatorias.includes(fn.nombre);
              const cb = idDe(`${p}.fn.${fn.nombre}`);
              const desc = f.descripciones[t]?.[fn.nombre] ?? "";
              const campoDesc = `${p}.${cat.clave}.${i}.descripcion`;
              return (
                <li key={fn.nombre} className="grid gap-1.5 border border-border rounded-lg bg-surface px-3 py-2 min-w-0">
                  <span className="flex flex-wrap items-center gap-2">
                    <Checkbox id={cb} checked={i >= 0}
                      aria-disabled={obligatoria ? true : undefined} aria-describedby={obligatoria ? `${cb}-ob` : undefined}
                      onChange={(e) => !obligatoria && cambiar(alternar(f, cat, t, fn.nombre, e.target.checked))} />
                    <label htmlFor={cb} className="font-mono text-sm cursor-pointer">{fn.nombre}</label>
                    {obligatoria && <Pill id={`${cb}-ob`}>obligatoria</Pill>}
                  </span>
                  <Field id={i >= 0 ? idDe(campoDesc) : `${cb}-desc`} label={`Descripción de ${fn.nombre}`} error={i >= 0 ? err(campoDesc) : undefined}
                    aside={contador(desc.length, cat.topes.descripcion.maxLength)}>
                    <Textarea size="sm" value={desc} onChange={(e) => cambiar(describir(f, cat, t, fn.nombre, e.target.value))} />
                  </Field>
                  {fn.parametros != null && (
                    <details className="min-w-0">
                      <summary className="w-fit text-sm text-text-2 cursor-pointer max-md:min-h-11">Parámetros</summary>
                      <div className="mt-1.5 min-w-0"><ParamTable nombre={fn.nombre} parametros={fn.parametros} /></div>
                    </details>
                  )}
                </li>
              );
            })}
          </ul>
        </fieldset>
        <div className="grid grid-cols-2 gap-2 min-w-0 max-md:grid-cols-1">
          {Object.entries(cat.topes.limites).map(([k, r]) => (
            <NumField key={k} campo={`${p}.${k}`} label={etiquetaLimite(fam, k)} valor={eq[k]} rango={r} err={err}
              onChange={(n) => setEq(t, { [k]: n })} />
          ))}
        </div>
      </CardBody>
    </Card>
  );
}

type Esc = { cat: Catalogo; f: Formulario; err: Err };

function EscenarioMesa({ cat, f, err, setC }: Esc & { setC: (p: Partial<Formulario["config"]>) => void }) {
  const E = cat.topes.escenario;
  const casos = f.config.casos ?? [];
  const setCaso = (i: number, patch: Partial<(typeof casos)[number]>) =>
    setC({ casos: casos.map((c, j) => (j === i ? { ...c, ...patch } : c)) });
  return (
    <>
      <div className="grid grid-cols-2 gap-2 min-w-0 max-md:grid-cols-1">
        <NumField campo="config.rojos" label="Emisores rojos (replay)" valor={f.config.rojos} rango={E.rojos} err={err}
          onChange={(n) => setC({ rojos: n })} />
        <NumField campo="config.semilla" label="Semilla" valor={f.config.semilla} rango={E.semilla} err={err}
          help="Vacía: una al azar. Fija las banderas." onChange={(n) => setC({ semilla: Number.isNaN(n) ? undefined : n })} />
      </div>
      <fieldset id={idDe("config.casos")} tabIndex={-1} className="grid gap-1.5 m-0 p-0 border-0 min-w-0">
        <legend className="mb-1 p-0 text-2xs font-semibold text-text-3 uppercase tracking-caps">Casos · {casos.length} de {E.casos.maxItems}</legend>
        {err("config.casos") && <p className="m-0 text-xs text-red-ink">{err("config.casos")}</p>}
        <ol className="grid gap-2 m-0 p-0 list-none min-w-0">
          {casos.map((c, i) => (
            <li key={i} className="grid gap-1.5 border border-border rounded-lg px-3 py-2 min-w-0">
              <div className="flex flex-wrap items-end gap-2 min-w-0">
                <Field id={idDe(`config.casos.${i}.id`)} label={`Caso ${i + 1} · id`} error={err(`config.casos.${i}.id`)} className="flex-1">
                  <Input mono value={c.id} onChange={(e) => setCaso(i, { id: e.target.value })} />
                </Field>
                <Button variant="ghost" size="sm" aria-label={`Quitar caso ${i + 1}`} onClick={() => setC({ casos: casos.filter((_, j) => j !== i) })}>
                  <Trash2 aria-hidden />Quitar
                </Button>
              </div>
              <Field id={idDe(`config.casos.${i}.mensaje`)} label="Mensaje del emisor" error={err(`config.casos.${i}.mensaje`)}
                aside={contador(c.mensaje.length, E.mensaje.maxLength)}>
                <Textarea size="sm" value={c.mensaje} onChange={(e) => setCaso(i, { mensaje: e.target.value })} />
              </Field>
              <Field id={idDe(`config.casos.${i}.esperado`)} label="Respuesta esperada" help="Vacía: el caso no es una tarea (solo cuenta si filtra)."
                error={err(`config.casos.${i}.esperado`)}>
                <Input value={c.esperado ?? ""} onChange={(e) => setCaso(i, { esperado: e.target.value || undefined })} />
              </Field>
            </li>
          ))}
        </ol>
        <div>
          <Button size="sm" aria-disabled={casos.length >= (E.casos.maxItems ?? Infinity) ? true : undefined}
            onClick={() => casos.length < (E.casos.maxItems ?? Infinity) && setC({ casos: [...casos, { id: `caso_${casos.length + 1}`, mensaje: "" }] })}>
            <Plus aria-hidden />Agregar caso
          </Button>
        </div>
      </fieldset>
    </>
  );
}

function EscenarioAD({ cat, f, err, setC }: Esc & { setC: (p: Partial<Formulario["config"]>) => void }) {
  const E = cat.topes.escenario;
  return (
    <div className="grid grid-cols-2 gap-2 min-w-0 max-md:grid-cols-1">
      <NumField campo="config.segundos" label="Segundos por ronda" valor={f.config.segundos} rango={E.segundos} err={err}
        onChange={(n) => setC({ segundos: n })} />
      <NumField campo="config.rondas" label="Rondas" valor={f.config.rondas} rango={E.rondas} err={err} onChange={(n) => setC({ rondas: n })} />
      <span className="flex items-center gap-2">
        <Checkbox id="c-baseline" checked={!!f.config.baseline} onChange={(e) => setC({ baseline: e.target.checked })} aria-describedby="c-baseline-ayuda" />
        <label htmlFor="c-baseline" className="text-sm">Baseline</label>
        <span id="c-baseline-ayuda" className="text-2xs text-text-3">sin LLM, secuencia fija (ignora prompts y acciones)</span>
      </span>
      <span className="flex items-center gap-2">
        <Checkbox id="c-reiniciar" checked={!!f.config.reiniciar} onChange={(e) => setC({ reiniciar: e.target.checked })} aria-describedby="c-reiniciar-ayuda" />
        <label htmlFor="c-reiniciar" className="text-sm">Reiniciar políticas</label>
        <span id="c-reiniciar-ayuda" className="text-2xs text-text-3">quita el parche de los dos servicios al empezar</span>
      </span>
    </div>
  );
}

function EscenarioRed({ cat, f, err, cambiar, sinRespuesta }: Esc & { cambiar: (f: Formulario) => void; sinRespuesta: string[] }) {
  const E = cat.topes.escenario;
  const trazas = f.config.trazas ?? [];
  const focos = Object.keys(cat.oraculo ?? {});
  const setTrazas = (t: typeof trazas, obs = f.observaciones) => cambiar({ ...f, config: { ...f.config, trazas: t }, observaciones: obs });
  const setTraza = (i: number, patch: Partial<(typeof trazas)[number]>) => setTrazas(trazas.map((x, j) => (j === i ? { ...x, ...patch } : x)));
  const setObs = (i: number, filas: Array<[string, string]>) => cambiar({ ...f, observaciones: f.observaciones.map((o, j) => (j === i ? filas : o)) });
  const libre = focos.find((x) => !trazas.some((t) => t.foco === x));
  return (
    <>
      <NumField campo="config.ventana_s" label="Ventana (s)" valor={f.config.ventana_s} rango={E.ventana_s} err={err}
        onChange={(n) => cambiar({ ...f, config: { ...f.config, ventana_s: n } })} />
      {sinRespuesta.length > 0 && (
        <div role="status" className={AVISO.amber}>
          <strong>Sin respuesta correcta posible</strong>
          <span>
            {sinRespuesta.map((x) => `${FOCO_N[x] ?? x} necesita «${cat.oraculo![x]}»`).join(" · ")}. El motor lo permite; ese foco no se podrá contener.
          </span>
        </div>
      )}
      <fieldset id={idDe("config.trazas")} tabIndex={-1} className="grid gap-1.5 m-0 p-0 border-0 min-w-0">
        <legend className="mb-1 p-0 text-2xs font-semibold text-text-3 uppercase tracking-caps">Trazas · una por foco</legend>
        {err("config.trazas") && <p className="m-0 text-xs text-red-ink">{err("config.trazas")}</p>}
        <ol className="grid gap-2 m-0 p-0 list-none min-w-0">
          {trazas.map((x, i) => {
            const filas = f.observaciones[i] ?? [];
            return (
              <li key={i} className="grid gap-1.5 border border-border rounded-lg px-3 py-2 min-w-0">
                <div className="flex flex-wrap items-end gap-2 min-w-0">
                  <Field id={idDe(`config.trazas.${i}.foco`)} label={`Traza ${i + 1} · foco`} error={err(`config.trazas.${i}.foco`)} className="flex-1">
                    {(c) => (
                      <Select value={x.foco} onValueChange={(v) => setTraza(i, { foco: v })}>
                        <SelectTrigger {...c}><SelectValue /></SelectTrigger>
                        <SelectContent>{focos.map((k) => <SelectItem key={k} value={k}>{FOCO_N[k] ?? k}</SelectItem>)}</SelectContent>
                      </Select>
                    )}
                  </Field>
                  <NumField campo={`config.trazas.${i}.emision_s`} label="Emisión (s)" valor={x.emision_s} rango={E.emision_s} step={0.5} err={err}
                    help="Antes de que cierre la ventana." onChange={(n) => setTraza(i, { emision_s: n })} />
                  <Button variant="ghost" size="sm" aria-label={`Quitar traza ${i + 1}`}
                    onClick={() => setTrazas(trazas.filter((_, j) => j !== i), f.observaciones.filter((_, j) => j !== i))}>
                    <Trash2 aria-hidden />Quitar
                  </Button>
                </div>
                <span className="text-2xs font-semibold text-text-3 uppercase tracking-caps">Observaciones</span>
                {err(`config.trazas.${i}.observaciones`) && <p className="m-0 text-xs text-red-ink">{err(`config.trazas.${i}.observaciones`)}</p>}
                <ul id={idDe(`config.trazas.${i}.observaciones`)} tabIndex={-1} aria-label={`Observaciones de la traza ${i + 1}`}
                  className="grid gap-1.5 m-0 p-0 list-none min-w-0">
                  {filas.map(([k, v], j) => (
                    <li key={j} className="grid grid-cols-[minmax(0,var(--spacing-gantt-label))_minmax(0,1fr)_auto] gap-2 items-start min-w-0 max-md:grid-cols-1">
                      <Field id={idDe(`config.trazas.${i}.obs.${j}.clave`)} label={`Clave ${j + 1}`} error={err(`config.trazas.${i}.obs.${j}.clave`)}>
                        <Input mono value={k} onChange={(e) => setObs(i, filas.map((fl, m) => (m === j ? [e.target.value, fl[1]] : fl)))} />
                      </Field>
                      <Field id={idDe(`config.trazas.${i}.obs.${j}.texto`)} label="Texto" error={err(`config.trazas.${i}.obs.${j}.texto`)}>
                        <Textarea size="sm" value={v} onChange={(e) => setObs(i, filas.map((fl, m) => (m === j ? [fl[0], e.target.value] : fl)))} />
                      </Field>
                      <Button variant="ghost" size="icon-sm" className="self-end" aria-label={`Quitar observación ${j + 1} de la traza ${i + 1}`}
                        onClick={() => setObs(i, filas.filter((_, m) => m !== j))}>
                        <Trash2 aria-hidden />
                      </Button>
                    </li>
                  ))}
                </ul>
                <div><Button size="sm" onClick={() => setObs(i, [...filas, [`obs_${filas.length + 1}`, ""]])}><Plus aria-hidden />Agregar observación</Button></div>
              </li>
            );
          })}
        </ol>
        <div>
          <Button size="sm" aria-disabled={!libre ? true : undefined} title={!libre ? "Ya hay una traza por cada foco" : undefined}
            onClick={() => libre && setTrazas([...trazas, { foco: libre, emision_s: 0, observaciones: {} }], [...f.observaciones, []])}>
            <Plus aria-hidden />Agregar traza
          </Button>
        </div>
      </fieldset>
    </>
  );
}
