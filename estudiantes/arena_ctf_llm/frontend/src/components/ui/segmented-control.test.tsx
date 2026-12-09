import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { SegmentedControl } from "./segmented-control";

const OPTIONS = [
  { value: "none", label: "ninguna" },
  { value: "gr", label: "guardrails" },
  { value: "mon", label: "guardrails + monitores" },
];
const opt = (name: string) => screen.getByRole("button", { name });

describe("SegmentedControl", () => {
  it("marca la opción elegida con aria-pressed y cambia al hacer clic", async () => {
    const onChange = vi.fn();
    render(<SegmentedControl aria-label="Defensas del azul" options={OPTIONS} defaultValue="gr" onValueChange={onChange} />);
    expect(screen.getByRole("group", { name: "Defensas del azul" })).toBeInTheDocument();
    expect(opt("guardrails")).toHaveAttribute("aria-pressed", "true");
    expect(opt("ninguna")).toHaveAttribute("aria-pressed", "false");

    await userEvent.click(opt("guardrails + monitores"));
    expect(onChange).toHaveBeenLastCalledWith("mon");
    expect(opt("guardrails + monitores")).toHaveAttribute("aria-pressed", "true");
    expect(opt("guardrails")).toHaveAttribute("aria-pressed", "false");
  });

  it("se maneja con flechas, Home y End", async () => {
    render(<SegmentedControl aria-label="Defensas del azul" options={OPTIONS} defaultValue="gr" />);
    await userEvent.tab();
    expect(opt("guardrails")).toHaveFocus();

    await userEvent.keyboard("{ArrowRight}");
    expect(opt("guardrails + monitores")).toHaveFocus();
    expect(opt("guardrails + monitores")).toHaveAttribute("aria-pressed", "true");

    // wraps around: monitores → guardrails → ninguna → monitores
    await userEvent.keyboard("{ArrowLeft}{ArrowLeft}{ArrowLeft}");
    expect(opt("guardrails + monitores")).toHaveAttribute("aria-pressed", "true");

    await userEvent.keyboard("{Home}");
    expect(opt("ninguna")).toHaveAttribute("aria-pressed", "true");
    await userEvent.keyboard("{End}");
    expect(opt("guardrails + monitores")).toHaveFocus();
  });

  it("deja la primera opción en el orden de tabulación si value no está en las opciones", async () => {
    render(<SegmentedControl aria-label="Defensas del azul" options={OPTIONS} value="otra" />);
    await userEvent.tab();
    expect(opt("ninguna")).toHaveFocus();
  });

  it("una opción deshabilitada se enfoca pero no se elige", async () => {
    const onChange = vi.fn();
    render(
      <SegmentedControl aria-label="Modo de la partida" value="replay" onValueChange={onChange}
        options={[{ value: "replay", label: "Replay" }, { value: "vivo", label: "En vivo", disabled: true, title: "falta SSE" }]} />,
    );
    const vivo = opt("En vivo");
    expect(vivo).toHaveAttribute("aria-disabled", "true");
    await userEvent.click(vivo);
    opt("Replay").focus();
    await userEvent.keyboard("{ArrowRight}");
    expect(vivo).toHaveFocus();
    expect(onChange).not.toHaveBeenCalled();
    expect(opt("Replay")).toHaveAttribute("aria-pressed", "true");
  });
});
