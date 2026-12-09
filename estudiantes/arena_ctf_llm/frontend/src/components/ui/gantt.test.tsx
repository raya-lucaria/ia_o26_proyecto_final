import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { GANTT_FORMAS, GanttGlyph, GanttMark } from "./gantt";

// any letter, digit, symbol or pictograph: a mark is drawn with shapes and icons, never with text
const TEXTO = /[\p{L}\p{N}\p{S}\p{P}]/u;

describe("GanttMark", () => {
  it.each(GANTT_FORMAS)("forma %s: sin texto pictográfico y con su aria-label", (forma) => {
    const { container } = render(<GanttMark at={50} forma={forma} tone="ok" label={`s 1.00 · rojo · ${forma}`} />);
    const m = screen.getByRole("img", { name: `s 1.00 · rojo · ${forma}` });
    expect(m).toHaveAttribute("title", `s 1.00 · rojo · ${forma}`);
    expect(container.textContent).not.toMatch(TEXTO);
    expect(m.firstElementChild).toHaveAttribute("aria-hidden", "true");
  });

  it("con onClick es un botón con nombre; future y current siguen", async () => {
    const fn = vi.fn();
    render(<GanttMark at={10} forma="rombo" tone="flag" label="captura" future current onClick={fn} />);
    const b = screen.getByRole("button", { name: "captura" });
    expect(b).toHaveClass("opacity-25", "outline-accent");
    expect(b.textContent).toBe("");
    await userEvent.click(b);
    expect(fn).toHaveBeenCalledOnce();
  });

  it("GanttGlyph es decorativo y usa la misma forma", () => {
    const { container } = render(<GanttGlyph forma="ok" tone="ok" />);
    expect(container.firstElementChild).toHaveAttribute("aria-hidden", "true");
    expect(container.querySelector("svg")).not.toBeNull();
    expect(container.textContent).toBe("");
  });
});
