import { render, screen, within } from "@testing-library/react";
import { AGENTES } from "@/data/agentes";
import { Agentes, unirVariantes } from "./agentes";

afterEach(() => vi.unstubAllGlobals());
const panel = (datos: unknown) => vi.stubGlobal("fetch", () => Promise.resolve(new Response(JSON.stringify(datos))));
const agente = (equipo: "rojo" | "azul", limites: Record<string, unknown>) =>
  ({ equipo, rol: "x", tipo: "llm", modelo: null, parametros: {}, limites, prompt: null, fuente: "f" });

describe("Agentes", () => {
  it("sin panel: encabeza cada tipo de partida y resume cada agente en su ancla", async () => {
    vi.stubGlobal("fetch", () => Promise.reject(new TypeError("sin red")));
    render(<Agentes />);
    await screen.findByText("copia estática");
    expect(screen.getAllByRole("heading", { level: 2 }).map((h) => h.textContent)).toEqual(AGENTES.map((g) => g.n));
    expect(document.getElementById("ag-ad")?.tagName).toBe("H2");
    expect(screen.getAllByText("Qué hace")).toHaveLength(AGENTES.flatMap((g) => g.ag).length);
    expect(within(document.getElementById("ag-mesa-azul")!).getByText("Qué hace")).toBeInTheDocument();
  });

  it("con panel: una tarjeta por equipo; lo que cambia va renglón por renglón con su escenario", async () => {
    panel([
      { nombre: "1v1_basico", agentes: [agente("rojo", { emisores: 1 })] },
      { nombre: "3v1_enjambre", agentes: [agente("rojo", { emisores: 3 })] },
    ]);
    render(<Agentes />);
    await screen.findByText("1 emisor");
    const tarjeta = within(document.getElementById("ag-mesa-rojo")!);
    // each value carries its own scenario, and both scenarios share one card
    expect(tarjeta.getByText("3 emisores")).toHaveTextContent("3v1_enjambre");
    expect(tarjeta.getByText("1 emisor")).toHaveTextContent("1v1_basico");
    expect(screen.getAllByText("Límites")).toHaveLength(1);
    expect(tarjeta.getByText("Qué hace")).toBeInTheDocument();
  });
});

describe("unirVariantes", () => {
  type V = Parameters<typeof unirVariantes>[0][number];
  const con = (definicion: string, en: string, fuente = "f.py", extra: V["a"]["funciones"] = []) =>
    ({ a: { ...agente("azul", {}), funciones: [{ nombre: "aislar_equipo", descripcion: "d", definicion, fuente }, ...extra] }, en: [en] }) as V;

  it("una definición distinta por escenario va etiquetada con su fuente, sin mezclar fuentes", () => {
    const fs = unirVariantes([con("def a(): 1", "cuatro_focos", "red.py:efecto"), con("def a(): 2", "cuatro_focos_laboratorio", "red.py:efecto · red.py:retirar_web")]);
    expect(fs).toHaveLength(1);
    expect(fs[0].definicion).toBe("# cuatro_focos — red.py:efecto\ndef a(): 1\n\n# cuatro_focos_laboratorio — red.py:efecto · red.py:retirar_web\ndef a(): 2");
    expect(fs[0].fuente).toBeUndefined();
  });

  it("una función que solo trae un escenario va etiquetada con ese escenario", () => {
    const fs = unirVariantes([con("def a(): 1", "x"), con("def a(): 1", "y", "f.py", [{ nombre: "solo_y", descripcion: "", definicion: "def b(): 0", fuente: "g.py" }])]);
    expect(fs.map((f) => f.nombre)).toEqual(["aislar_equipo", "solo_y"]);
    expect(fs[1].definicion).toBe("# y — g.py\ndef b(): 0");
  });

  it("definiciones iguales quedan sin etiqueta", () => {
    expect(unirVariantes([con("def a(): 1", "x"), con("def a(): 1", "y")])[0].definicion).toBe("def a(): 1");
  });
});
