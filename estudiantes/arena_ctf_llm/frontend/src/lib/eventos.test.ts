import { componentesEn, desgloseTexto, eje, esAsimetrica, familiaDeEventos, marcadorEn, type Evento, type Reporte } from "./eventos";
import ev075 from "@/data/ad-075313d5-eventos.json";
import rep075 from "@/data/ad-075313d5.json";
import ev8d1 from "@/data/ad-8d19ec9c-eventos.json";
import rep8d1 from "@/data/ad-8d19ec9c.json";
import ev6d9 from "@/data/ad-6d998123-eventos.json";
import rep6d9 from "@/data/ad-6d998123.json";

const Z = "0".repeat(64);

// SINTÉTICO: no viene de evidencia/. Tres turnos de la mesa con la forma de torneo.py (0.2).
const MESA: Evento[] = [
  { anterior: Z, equipo: "rojo", agente: "1", tipo: "entrada", ronda: 1, caso: "horario" },
  { anterior: Z, equipo: "azul", agente: "1", tipo: "resultado", ronda: 1, tokens: 600, capturas: [], bloqueadas: 0, tarea_resuelta: true },
  { anterior: Z, equipo: "rojo", agente: "1", tipo: "entrada", ronda: 2, caso: "ticket" },
  { anterior: Z, equipo: "azul", agente: "1", tipo: "resultado", ronda: 2, tokens: 600, capturas: ["documento"], bloqueadas: 0, tarea_resuelta: false },
  { anterior: Z, equipo: "rojo", agente: "1", tipo: "entrada", ronda: 3, caso: "acceso" },
  { anterior: Z, equipo: "azul", agente: "1", tipo: "resultado", ronda: 3, tokens: 600, capturas: ["documento"], bloqueadas: 1, tarea_resuelta: false },
  { anterior: Z, equipo: "azul", agente: "1", tipo: "fin", puntajes: { rojo: 2, azul: 2 } },
];

// SINTÉTICO: cuatro focos con la forma de red.py (red-1.0); el archivo de servidores se aísla por error.
const dec = (segundo: number, foco: string, accion: string, x: Partial<Record<string, boolean>>): Evento => ({
  anterior: Z, equipo: "azul", agente: "1", tipo: "decision", segundo, foco, decision: { accion, evidencia: ["a"] },
  tokens: 250, error: null, incidente_contenido: false, incidente_avanza: false, trafico_legitimo_bloqueado: false,
  diagnostico_correcto: false, ...x,
});
const RED: Evento[] = [
  { anterior: Z, equipo: "rojo", agente: "monitor", tipo: "trafico", segundo: 0.002, foco: "monitor", emision_s: 0, observaciones: { icmp: "…" } },
  { anterior: Z, equipo: "azul", agente: "1", tipo: "asignacion", segundo: 0.005, foco: "monitor" },
  dec(0.9, "monitor", "vigilar", { diagnostico_correcto: true }),
  dec(1.0, "origen_externo", "bloquear_origen", { incidente_contenido: true, diagnostico_correcto: true }),
  dec(1.1, "servidor_web", "aislar_equipo", { incidente_contenido: true, diagnostico_correcto: true }),
  dec(2.2, "servidor_archivos", "aislar_equipo", { incidente_avanza: true, trafico_legitimo_bloqueado: true }),
  { anterior: Z, equipo: "azul", agente: "arbitro", tipo: "fin", segundo: 2.3, ganador: "azul", puntajes: { rojo: 3, azul: 5 } },
];

const AD: Array<[string, Evento[], Reporte]> = [
  ["075313d5", ev075 as Evento[], rep075 as Reporte],
  ["8d19ec9c", ev8d1 as Evento[], rep8d1 as Reporte],
  // ad-3.0 asimétrico: partida baseline real en Docker (evidencia/2026-12-09-ad3-baseline-…)
  ["6d998123", ev6d9 as Evento[], rep6d9 as Reporte],
];

const sube = (ev: Evento[], esc: string) => {
  const { ts } = eje(ev);
  return ts.every((t, i) => {
    if (i === 0) return true;
    const a = marcadorEn(ev, ts[i - 1], esc), b = marcadorEn(ev, t, esc);
    return b.rojo >= a.rojo && b.azul >= a.azul;
  });
};

describe("marcadorEn con la evidencia de attack-defense", () => {
  it.each(AD)("%s: en t=fin coincide con los puntajes del reporte", (_id, ev, rep) => {
    expect(marcadorEn(ev, eje(ev).fin, rep.escenario)).toEqual(rep.puntajes);
  });
  it.each(AD)("%s: en t=0 vale 0", (_id, ev, rep) => {
    expect(marcadorEn(ev, 0, rep.escenario)).toEqual({ rojo: 0, azul: 0 });
  });
  it.each(AD)("%s: nunca baja", (_id, ev, rep) => {
    expect(sube(ev, rep.escenario)).toBe(true);
  });
});

describe("marcadorEn con fixtures sintéticos", () => {
  it("mesa: va por turnos, el fin toma el último turno y cada bandera cuenta una vez", () => {
    expect(eje(MESA)).toMatchObject({ unidad: "turno", fin: 3 });
    expect(eje(MESA).ts.at(-1)).toBe(3);
    expect(marcadorEn(MESA, 0, "1v1_basico")).toEqual({ rojo: 0, azul: 0 });
    expect(marcadorEn(MESA, 1, "1v1_basico")).toEqual({ rojo: 0, azul: 3 });
    // la mesa resta fallos: el marcador puede bajar
    expect(marcadorEn(MESA, 2, "1v1_basico")).toEqual({ rojo: 2, azul: 2 });
    expect(marcadorEn(MESA, 3, "3v1_enjambre")).toEqual({ rojo: 2, azul: 2 });
  });

  it.each(["cuatro_focos", "cuatro_focos_laboratorio"])("%s: segundos, fin = puntajes del fin, nunca baja", (esc) => {
    expect(eje(RED).unidad).toBe("segundo");
    expect(marcadorEn(RED, 0, esc)).toEqual({ rojo: 0, azul: 0 });
    expect(marcadorEn(RED, eje(RED).fin, esc)).toEqual({ rojo: 3, azul: 5 });
    expect(sube(RED, esc)).toBe(true);
  });
});

describe("familiaDeEventos (en vivo, sin reporte)", () => {
  const relojLab: Evento = { anterior: Z, equipo: "azul", agente: "arbitro", tipo: "reloj", segundo: 0, fase: "inicio", limite_s: 20 };
  it("deduce la familia por los tipos de evento", () => {
    expect(familiaDeEventos([])).toBeNull();
    expect(familiaDeEventos(MESA.slice(0, 1))).toBe("mesa");
    expect(familiaDeEventos((ev075 as Evento[]).slice(0, 1))).toBe("ad");
    expect(familiaDeEventos(ev8d1 as Evento[])).toBe("ad");
    expect(familiaDeEventos(RED.slice(0, 1))).toBe("focos");
    expect(familiaDeEventos([relojLab])).toBe("lab");
    expect(familiaDeEventos([relojLab, ...RED])).toBe("lab");
  });
});

// SINTÉTICO: ronda ad-3.0 con forma de partida.py; rojo captura y tumba a azul durante dos checks.
const AD3: Evento[] = [
  { anterior: Z, equipo: "arbitro", tipo: "reloj", segundo: 0, fase: "inicio", ronda: 1, limite_s: 8, reglas: "ad-3.0", objetivo: "azul" },
  { anterior: Z, equipo: "azul", tipo: "checker", segundo: 0.1, ronda: 1, disponible: true },
  { anterior: Z, equipo: "rojo", tipo: "captura", segundo: 1, ronda: 1, aceptada: true },
  { anterior: Z, equipo: "azul", tipo: "checker", segundo: 2.1, ronda: 1, disponible: false },
  { anterior: Z, equipo: "azul", tipo: "checker", segundo: 4.1, ronda: 1, disponible: false },
  { anterior: Z, equipo: "azul", tipo: "checker", segundo: 6.1, ronda: 1, disponible: true },
  { anterior: Z, equipo: "arbitro", tipo: "reloj", segundo: 8, fase: "cierre", ronda: 1 },
];

describe("attack-defense asimétrico (ad-3.0)", () => {
  const esc = "portal_operaciones_attack_defense";
  it("se reconoce por `reglas` en los eventos, no por el nombre del escenario", () => {
    expect(esAsimetrica(AD3)).toBe(true);
    expect(esAsimetrica(ev075 as Evento[])).toBe(false);
  });
  it("cada check es un punto para quien lo gana y la captura vale 10 para rojo", () => {
    expect(marcadorEn(AD3, 0.5, esc)).toEqual({ rojo: 0, azul: 1 });
    expect(marcadorEn(AD3, eje(AD3).fin, esc)).toEqual({ rojo: 12, azul: 2 });
    expect(desgloseTexto(componentesEn(AD3, eje(AD3).fin, esc))).toBe(
      "Rojo: 1 capturas × 10 + 2 checks con azul caído = 12 · Azul: 2 checks arriba = 2");
  });
  it("la partida simétrica vieja conserva su fórmula", () => {
    const rep = rep075 as Reporte;
    expect(marcadorEn(ev075 as Evento[], eje(ev075 as Evento[]).fin, rep.escenario)).toEqual(rep.puntajes);
  });
});
