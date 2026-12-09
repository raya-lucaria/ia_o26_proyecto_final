import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { FunctionList } from "./agent-card";

describe("FunctionList", () => {
  it("muestra nombre y descripción; al desplegar, la tabla de parámetros y el código", async () => {
    render(
      <FunctionList title="Herramientas" items={[
        {
          nombre: "leer_archivo", descripcion: "Lee un archivo por su ruta.",
          parametros: { type: "object", properties: { ruta: { type: "string" } }, required: ["ruta"], additionalProperties: false },
          definicion: "def ejecutar(self, nombre, args):\n    return \"Acceso rechazado.\"", fuente: "orquestador/torneo.py:Mesa.ejecutar",
        },
        { nombre: "esperar", descripcion: "Termina el turno." },
      ]} />,
    );
    expect(screen.getByText("leer_archivo")).toBeVisible();
    expect(screen.getByText("Lee un archivo por su ruta.")).toBeVisible();
    const tabla = screen.getByRole("table", { name: "Parámetros de leer_archivo", hidden: true });
    expect(tabla).not.toBeVisible();
    await userEvent.click(screen.getByText("leer_archivo"));
    expect(tabla).toBeVisible();
    const fila = within(tabla).getAllByRole("row")[1];
    expect(fila).toHaveTextContent(/ruta\s*string\s*—\s*sí/);
    expect(screen.getByText(/def ejecutar/)).toBeVisible();
    expect(screen.getByText("orquestador/torneo.py:Mesa.ejecutar")).toBeVisible();
    // without schema or code: just the name and description, nothing to unfold
    expect(screen.getByText("esperar").closest("details")).toBeNull();
    expect(screen.getByText("Termina el turno.")).toBeVisible();
  });
});
