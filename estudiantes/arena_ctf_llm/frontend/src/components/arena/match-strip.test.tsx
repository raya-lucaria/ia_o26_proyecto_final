import { render, screen, within } from "@testing-library/react";
import { MatchStrip, StripItem } from "./match-strip";
import { ChainSeal } from "@/components/ui/seal";

describe("MatchStrip", () => {
  it("agrupa los datos bajo «Resultado» y deja el modo a la derecha", () => {
    render(
      <MatchStrip end={<span>Replay</span>}>
        <StripItem k="Puntaje">Rojo 36 · Azul 36</StripItem>
        <StripItem k="Cadena"><ChainSeal state="ok" hash="179d260cae37" /></StripItem>
      </MatchStrip>,
    );
    const g = screen.getByRole("group", { name: "Resultado" });
    expect(within(g).getByText("Puntaje")).toBeInTheDocument();
    expect(within(g).getByRole("status")).toHaveTextContent("Cadena íntegra179d260c");
    expect(g.lastElementChild).toHaveTextContent("Replay");
  });

  it.each([
    ["broken", "Cadena rota (409)"],
    ["pending", "Sin verificar"],
  ] as const)("sello %s", (state, text) => {
    render(<ChainSeal state={state} hash="abc" />);
    expect(screen.getByRole("status")).toHaveTextContent(text);
  });
});
