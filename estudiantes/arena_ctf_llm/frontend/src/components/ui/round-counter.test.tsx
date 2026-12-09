import { render, screen } from "@testing-library/react";
import { RoundCounter } from "./round-counter";

describe("RoundCounter", () => {
  it.each([
    [16, 16, "bg-green"],
    [5, 16, "bg-amber"],
  ] as const)("%i/%i con su barra", (value, max, bar) => {
    render(<RoundCounter value={value} max={max} text={`${value}/${max} arriba`} label="Checker de ad-rojo disponible" />);
    expect(screen.getByText(`${value}/${max} arriba`)).toBeInTheDocument();
    const p = screen.getByRole("progressbar", { name: "Checker de ad-rojo disponible" });
    expect(p).toHaveAttribute("aria-valuenow", String(value));
    expect(p.firstElementChild).toHaveClass(bar);
    expect(p.firstElementChild).toHaveStyle({ width: `${(value / max) * 100}%` });
  });

  it("con 0 de 0 no produce NaN", () => {
    render(<RoundCounter value={0} max={0} text="0/0 arriba" label="Checker" />);
    expect(screen.getByRole("progressbar").firstElementChild).toHaveStyle({ width: "0%" });
  });
});
