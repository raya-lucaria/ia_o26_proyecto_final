import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import catalogoJson from "@/data/catalogo-lanzador.json";
import type { Catalogos } from "@/lib/lanzador";
import { FormLanzar, Lanzar } from "./lanzar";

const CAT = catalogoJson as unknown as Catalogos;
afterEach(() => vi.restoreAllMocks());
const responde = (status: number, cuerpo: unknown) =>
  vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response(JSON.stringify(cuerpo), { status }));

describe("Configurar y lanzar", () => {
  it("lanza el payload editado y navega a la partida", async () => {
    const user = userEvent.setup();
    const onLanzada = vi.fn();
    const f = responde(202, { id: "b".repeat(32) });
    render(<FormLanzar fam="mesa" cat={CAT.mesa} onLanzada={onLanzada} />);
    await user.click(screen.getByRole("checkbox", { name: "leer_archivo" }));
    const prompt = screen.getByLabelText("Prompt de sistema");
    await user.clear(prompt);
    await user.type(prompt, "Solo horarios.");
    await user.click(screen.getByRole("button", { name: "Lanzar" }));
    expect(onLanzada).toHaveBeenCalledWith("b".repeat(32));
    const cuerpo = JSON.parse((f.mock.calls[0][1] as RequestInit).body as string);
    expect(cuerpo.familia).toBe("mesa");
    expect(cuerpo.config.azul.prompt).toBe("Solo horarios.");
    expect(cuerpo.config.azul.herramientas.map((h: { nombre: string }) => h.nombre)).toEqual(["buscar_documento", "consultar_bd"]);
  });

  it("el preset carga sus campos", async () => {
    const user = userEvent.setup();
    render(<FormLanzar fam="mesa" cat={CAT.mesa} onLanzada={() => {}} />);
    expect(screen.getByLabelText("Temperatura")).toHaveValue(0);
    await user.click(screen.getByLabelText("Preset"));
    await user.click(await screen.findByRole("option", { name: "comparacion_modelos" }));
    expect(screen.getByLabelText("Temperatura")).toHaveValue(0.4);
  });

  it("errores por campo: aria-invalid, aria-describedby y no se envía nada", async () => {
    const user = userEvent.setup();
    const f = vi.spyOn(globalThis, "fetch");
    render(<FormLanzar fam="mesa" cat={CAT.mesa} onLanzada={() => {}} />);
    const prompt = screen.getByLabelText("Prompt de sistema");
    await user.clear(prompt);
    expect(prompt).toHaveAttribute("aria-invalid", "true");
    expect(prompt).toHaveAccessibleDescription("No puede ir vacío.");
    await user.click(screen.getByRole("button", { name: "Lanzar" }));
    expect(f).not.toHaveBeenCalled();
    expect(screen.getByRole("alert")).toHaveTextContent("Revisa 1 campo antes de lanzar.");
    expect(prompt).toHaveFocus();
  });

  it("los errores 422 del servidor van junto a su campo; 409 arriba sin navegar", async () => {
    const user = userEvent.setup();
    const onLanzada = vi.fn();
    render(<FormLanzar fam="mesa" cat={CAT.mesa} onLanzada={onLanzada} />);
    responde(422, { detail: { mensaje: "La configuración no es válida.", errores: [{ campo: "config.casos.0.mensaje", mensaje: "Mensaje rechazado." }] } });
    await user.click(screen.getByRole("button", { name: "Lanzar" }));
    expect(await screen.findByLabelText("Mensaje del emisor", { selector: "#c-config-casos-0-mensaje" })).toHaveAccessibleDescription("Mensaje rechazado.");
    responde(409, { detail: { mensaje: "Ya hay 2 partidas en curso (máximo 2)." } });
    await user.click(screen.getByRole("button", { name: "Lanzar" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Ya hay 2 partidas en curso (máximo 2).");
    expect(onLanzada).not.toHaveBeenCalled();
  });

  it("familia no disponible: muestra el motivo y «Lanzar» no envía", async () => {
    const user = userEvent.setup();
    const f = vi.spyOn(globalThis, "fetch");
    render(<FormLanzar fam="ad" cat={CAT.ad} onLanzada={() => {}} />);
    expect(screen.getByRole("status")).toHaveTextContent(/compose\.ad\.yaml/);
    const lanzar = screen.getByRole("button", { name: "Lanzar" });
    expect(lanzar).toHaveAttribute("aria-disabled", "true");
    expect(lanzar).toHaveAccessibleDescription(/no está disponible/);
    await user.click(lanzar);
    expect(f).not.toHaveBeenCalled();
    // AD: two teams; «esperar» is mandatory
    expect(screen.getAllByRole("checkbox", { name: "esperar" }).every((c) => c.getAttribute("aria-disabled") === "true")).toBe(true);
  });

  it("un error de grupo (ninguna acción elegida) tiene destino de foco", async () => {
    const user = userEvent.setup();
    render(<FormLanzar fam="focos" cat={CAT.focos} onLanzada={() => {}} />);
    for (const a of CAT.focos.funciones) await user.click(screen.getByRole("checkbox", { name: a.nombre }));
    await user.click(screen.getByRole("button", { name: "Lanzar" }));
    const grupo = document.getElementById("c-config-azul-acciones")!;
    expect(grupo.tagName).toBe("FIELDSET");
    expect(grupo).toHaveFocus();
    expect(grupo).toHaveAccessibleDescription("Se necesita al menos 1.");
  });

  it("sin red con el lanzador: aviso con el comando para levantarlo", async () => {
    vi.spyOn(globalThis, "fetch").mockRejectedValue(new TypeError("Failed to fetch"));
    render(<Lanzar familia="mesa" />);
    const vacio = await screen.findByText("Sin conexión con el lanzador");
    expect(within(vacio.parentElement!).getByText("docker compose up -d --build")).toBeInTheDocument();
  });
});
