import { ARCHIVOS } from "@/data/archivos";
import { filasDeSchema, funcionesAD } from "./funciones";

describe("filasDeSchema", () => {
  it("una fila por propiedad: tipo (también en lista y array), enum y requerido", () => {
    expect(filasDeSchema({
      type: "object", required: ["accion", "datos"],
      properties: {
        accion: { enum: ["vigilar", "bloquear_origen"] },
        datos: { type: ["object", "null"] },
        evidencia: { type: "array", items: { type: "string", enum: ["a", "b"] } },
        id: { type: "string" },
        foco: { const: 4 },
      },
    })).toEqual([
      { nombre: "accion", tipo: "enum", valores: "vigilar | bloquear_origen", requerido: true },
      { nombre: "datos", tipo: "object | null", valores: "", requerido: true },
      { nombre: "evidencia", tipo: "array de string", valores: "a | b", requerido: false },
      { nombre: "id", tipo: "string", valores: "", requerido: false },
      { nombre: "foco", tipo: "const", valores: "4", requerido: false },
    ]);
  });

  it("sin properties no hay filas", () => {
    for (const s of [undefined, null, "x", { type: "string" }]) expect(filasDeSchema(s)).toEqual([]);
  });
});

describe("funcionesAD (copia estática de runtime_agent.py)", () => {
  const fs = funcionesAD(ARCHIVOS["ctf_ad/runtime_agent.py"]);

  it("lee ACCIONES, DESCRIPCIONES y el ESQUEMA que se envía al modelo", () => {
    expect(fs.map((f) => f.nombre)).toEqual(["inspeccionar", "http_rival", "http_propio", "capturar", "esperar"]);
    expect(fs.every((f) => f.descripcion.length > 0)).toBe(true);
    expect(filasDeSchema(fs[0].parametros).map((p) => [p.nombre, p.requerido])).toEqual([
      ["plan", true], ["accion", true], ["valor", true], ["ruta", true], ["metodo", true], ["datos", true],
    ]);
    expect(filasDeSchema(fs[0].parametros)[1].valores).toBe("inspeccionar | http_rival | http_propio | capturar | esperar");
  });

  it("la definición es http + run en las acciones HTTP y solo run en las demás", () => {
    expect(fs[1].definicion).toMatch(/^def http\(/);
    expect(fs[1].definicion).toContain("\n\ndef run(task):");
    expect(fs[1].fuente).toBe("ctf_ad/runtime_agent.py:http · ctf_ad/runtime_agent.py:run");
    expect(fs[3].definicion).toMatch(/^def run\(task\):/);
    expect(fs[3].definicion).not.toContain("if __name__");
  });

  it("sin datos no inventa nada", () => {
    expect(funcionesAD("x = 1")).toEqual([]);
    const sinEsquema = funcionesAD('ACCIONES = ["capturar"]\n');
    expect(sinEsquema).toEqual([{ nombre: "capturar", descripcion: "", parametros: undefined, definicion: "", fuente: "" }]);
  });
});
