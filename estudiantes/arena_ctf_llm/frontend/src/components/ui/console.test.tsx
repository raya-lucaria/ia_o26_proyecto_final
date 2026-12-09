import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { EventLine } from "./console";
import { AsiPill } from "./asi-pill";

describe("EventLine", () => {
  it("es un botón con número, tiempo, tipo, quién, resumen y extras en ese orden", async () => {
    const onClick = vi.fn();
    render(
      <EventLine n={4} t="s 0.573" type="accion" team="rojo" who="rojo" extra={<AsiPill code="ASI06" />} onClick={onClick}>
        leer → 200 · 213 tok
      </EventLine>,
    );
    const b = screen.getByRole("button");
    const parts = [...b.children].map((c) => c.textContent);
    expect(parts).toEqual(["#4 · s 0.573", "accion", "", "rojo", "leer → 200 · 213 tok", "ASI06 · Envenenamiento de memoria y contexto"]);
    expect(b).toHaveAttribute("aria-pressed", "false");
    await userEvent.click(b);
    expect(onClick).toHaveBeenCalled();
  });

  it("pressed marca el evento abierto", () => {
    render(<EventLine n={1} t="turno 1" type="entrada" team="rojo" who="rojo · 1" pressed>emisor 1</EventLine>);
    expect(screen.getByRole("button")).toHaveAttribute("aria-pressed", "true");
  });
});
