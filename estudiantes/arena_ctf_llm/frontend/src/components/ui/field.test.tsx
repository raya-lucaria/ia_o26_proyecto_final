import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Checkbox } from "./checkbox";
import { Field } from "./field";
import { Input } from "./input";
import { Textarea } from "./textarea";

describe("Field, Input, Textarea y Checkbox", () => {
  it("Field une label, ayuda y error con el control", () => {
    render(
      <>
        <Field id="t" label="Temperatura" help="Entre 0 y 2."><Input type="number" /></Field>
        <Field id="p" label="Prompt" error="No puede ir vacío."><Textarea /></Field>
      </>,
    );
    const t = screen.getByLabelText("Temperatura");
    expect(t).toHaveAccessibleDescription("Entre 0 y 2.");
    expect(t).not.toHaveAttribute("aria-invalid");
    const p = screen.getByLabelText("Prompt");
    expect(p).toHaveAttribute("aria-invalid", "true");
    expect(p).toHaveAccessibleDescription("No puede ir vacío.");
  });

  it("con una función, pasa id y aria al control anidado", () => {
    render(<Field id="m" label="Modelo" error="Valor no permitido.">{(c) => <div><button {...c}>red</button></div>}</Field>);
    expect(screen.getByRole("button", { name: "Modelo" })).toHaveAttribute("aria-invalid", "true");
  });

  it("se llega con el teclado y el checkbox se marca con espacio", async () => {
    const user = userEvent.setup();
    const onChange = vi.fn();
    render(
      <>
        <Input aria-label="Nombre" />
        <label><Checkbox onChange={(e) => onChange(e.target.checked)} />buscar_documento</label>
        <Textarea aria-label="Descripción" size="sm" />
      </>,
    );
    await user.tab();
    expect(screen.getByLabelText("Nombre")).toHaveFocus();
    await user.tab();
    const cb = screen.getByRole("checkbox", { name: "buscar_documento" });
    expect(cb).toHaveFocus();
    await user.keyboard(" ");
    expect(onChange).toHaveBeenLastCalledWith(true);
    await user.tab();
    expect(screen.getByLabelText("Descripción")).toHaveFocus();
  });
});
