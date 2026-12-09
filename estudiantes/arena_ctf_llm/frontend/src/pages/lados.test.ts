import { resumen, type Evento, type Reporte } from "@/lib/eventos";
import { filtrarLinea, reglas, type Linea } from "./lados";

const ev = [
  { tipo: "reloj", equipo: "arbitro" },
  { tipo: "accion", equipo: "rojo" },
  { tipo: "captura", equipo: "rojo" },
  { tipo: "accion", equipo: "azul" },
] as unknown as Evento[];
const m = (i: number) => ({ i, at: i, forma: "punto" as const, tone: "msg" as const, label: String(i) });
const linea: Linea = {
  max: 4, unidad: "segundo", leyenda: [],
  carriles: [
    { label: "Árbitro", team: "arbitro", spans: [{ a: 0, b: 4, tone: "gray" }], marks: [m(0)] },
    { label: "Rojo", team: "rojo", marks: [m(1), m(2)] },
    { label: "Azul", team: "azul", marks: [m(3)] },
  ],
};
const marcas = (l: Linea) => Object.fromEntries(l.carriles.map((c) => [c.label, c.marks.map((x) => x.i)]));

describe("filtrarLinea", () => {
  it("con «todos» queda igual", () => {
    expect(filtrarLinea(linea, ev, () => true, false)).toEqual(linea);
  });

  it("un equipo oculta las marcas y los carriles vacíos de los demás; el árbitro se queda", () => {
    const l = filtrarLinea(linea, ev, (e) => e.equipo === "azul", true);
    expect(marcas(l)).toEqual({ "Árbitro": [], Azul: [3] });
    expect(l.carriles[0].spans).toEqual(linea.carriles[0].spans);
  });

  it("un tipo oculta marcas pero no carriles", () => {
    expect(marcas(filtrarLinea(linea, ev, (e) => e.tipo === "captura", false))).toEqual({ "Árbitro": [], Rojo: [2], Azul: [] });
  });
});

describe("reglas y resumen con la config de la partida (evento inicio)", () => {
  const rep = { tokens: { rojo: 0, azul: 10 }, modelo: "blue", escenario: "mesa_personalizada" } as unknown as Reporte;
  const inicio = (familia: string, config: unknown) =>
    ({ tipo: "inicio", equipo: "arbitro", familia, config, config_sha256: "x" }) as unknown as Evento;

  it("mesa: presupuesto, modelo, temperatura y herramientas de la config", () => {
    const r = Object.fromEntries(reglas("mesa", [inicio("mesa", {
      casos: [{ id: "a", mensaje: "m" }],
      azul: { modelo: "red", temperatura: 1.5, presupuesto: 500, herramientas: [{ nombre: "consultar_bd", descripcion: "d" }] },
    })], rep));
    expect(r.Presupuesto).toBe("rojo 0 · azul 500 tok (usó 10)");
    expect(r.Azul).toBe("prompt propio · red · temperatura 1.5 · consultar_bd");
    // without config, the repo defaults
    expect(Object.fromEntries(reglas("mesa", [], rep)).Azul).toMatch(/^neutral · blue · temperatura 0/);
  });

  it("focos y attack-defense: ventana, investigadores y presupuesto por equipo", () => {
    expect(Object.fromEntries(reglas("focos", [inicio("focos", { ventana_s: 60, azul: { defensores: 2 } })], rep)).Ventana)
      .toBe("60 s · 2 investigadores · cola FIFO");
    const eq = { max_iteraciones: 5, max_tokens: 2000 };
    expect(Object.fromEntries(reglas("ad", [inicio("ad", { rojo: eq, azul: { ...eq, max_iteraciones: 7 } })], rep)).Presupuesto)
      .toBe("rojo 5 acciones o 2 000 tokens · azul 7 acciones o 2 000 tokens por ronda (config)");
  });

  it("resumen usa los casos de la config: un caso con tarea no dice «sin tarea»", () => {
    const res = { tipo: "resultado", equipo: "azul", ronda: 3, tokens: 1, capturas: [], bloqueadas: 0, tarea_resuelta: false } as unknown as Evento;
    expect(resumen(res)).toMatch(/sin tarea/); // repo case 3 («acceso») has no task
    expect(resumen(res, [{ id: "a" }, { id: "b" }, { id: "c", esperado: "x" }])).toMatch(/tarea no resuelta/);
  });
});
