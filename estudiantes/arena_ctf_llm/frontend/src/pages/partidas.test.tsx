import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Partidas } from "./partidas";

// no panel: the list falls back to the two saved attack-defense matches
beforeEach(() => {
  vi.stubGlobal("fetch", () => Promise.reject(new TypeError("sin red")));
  window.location.hash = "";
});
afterEach(() => vi.unstubAllGlobals());

describe("Partidas", () => {
  it("un clic en otra celda del renglón abre la partida", async () => {
    render(<Partidas />);
    const boton = await screen.findByRole("button", { name: "Abrir partida 075313d5" });
    const fila = boton.closest("tr")!;
    await userEvent.click(within(fila).getByText("notas_attack_defense"));
    expect(window.location.hash).toBe("#/partidas/075313d5c33542a08be79acb7319c7a1");
  });

  it("el renglón es un solo tab stop y no reenvía el clic si hay texto seleccionado", async () => {
    render(<Partidas />);
    const boton = await screen.findByRole("button", { name: "Abrir partida 075313d5" });
    const fila = boton.closest("tr")!;
    expect(fila).toHaveClass("cursor-pointer");
    expect(within(fila).getAllByRole("button")).toHaveLength(1);
    const sel = vi.spyOn(window, "getSelection").mockReturnValue({ toString: () => "075313d5" } as Selection);
    await userEvent.click(within(fila).getByText("notas_attack_defense"));
    expect(window.location.hash).toBe("");
    sel.mockRestore();
    await userEvent.click(boton); // the button itself still works
    expect(window.location.hash).toBe("#/partidas/075313d5c33542a08be79acb7319c7a1");
  });

  it("también en las filas en curso", async () => {
    vi.stubGlobal("fetch", () => Promise.resolve(new Response(JSON.stringify([{ id: "abcdef0123456789", estado: "en_curso" }]))));
    render(<Partidas />);
    const fila = (await screen.findByRole("button", { name: "Abrir partida en curso abcdef01" })).closest("tr")!;
    await userEvent.click(within(fila).getByText("en curso"));
    expect(window.location.hash).toBe("#/partidas/abcdef0123456789");
  });
});
