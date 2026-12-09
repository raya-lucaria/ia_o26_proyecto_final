import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { ThemeSelect } from "./theme-select";
import { THEME_KEY } from "@/lib/theme";

describe("selector de tema", () => {
  it("aplica data-theme y lo guarda en localStorage", async () => {
    render(<ThemeSelect />);
    const root = document.documentElement;
    expect(root).not.toHaveAttribute("data-theme");

    await userEvent.click(screen.getByRole("combobox", { name: "Tema" }));
    await userEvent.click(await screen.findByRole("option", { name: "Tema: oscuro" }));
    expect(root).toHaveAttribute("data-theme", "dark");
    expect(localStorage.getItem(THEME_KEY)).toBe("dark");

    await userEvent.click(screen.getByRole("combobox", { name: "Tema" }));
    await userEvent.click(await screen.findByRole("option", { name: "Tema: sistema" }));
    expect(root).not.toHaveAttribute("data-theme");
    expect(localStorage.getItem(THEME_KEY)).toBe("system");
  });

  it("arranca con el tema guardado", () => {
    localStorage.setItem(THEME_KEY, "light");
    render(<ThemeSelect />);
    expect(document.documentElement).toHaveAttribute("data-theme", "light");
  });
});
