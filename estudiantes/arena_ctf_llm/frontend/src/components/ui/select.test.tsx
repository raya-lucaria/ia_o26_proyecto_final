import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "./select";

describe("Select con teclado", () => {
  it.each(["{Enter}", "{ArrowDown}"])("abre con %s, se mueve con flechas y elige con Enter", async (openKey) => {
    const onChange = vi.fn();
    render(
      <Select defaultValue="web_login" onValueChange={onChange}>
        <SelectTrigger aria-label="Escenario"><SelectValue /></SelectTrigger>
        <SelectContent>
          <SelectItem value="web_login">web_login</SelectItem>
          <SelectItem value="api_jwt">api_jwt</SelectItem>
          <SelectItem value="file_upload">file_upload</SelectItem>
        </SelectContent>
      </Select>,
    );
    await userEvent.tab();
    expect(screen.getByRole("combobox", { name: "Escenario" })).toHaveFocus();

    await userEvent.keyboard(openKey);
    expect(await screen.findByRole("listbox")).toBeInTheDocument();
    expect(screen.getByRole("option", { name: "web_login" })).toHaveFocus();

    await userEvent.keyboard("{ArrowDown}{ArrowDown}");
    expect(screen.getByRole("option", { name: "file_upload" })).toHaveFocus();
    await userEvent.keyboard("{Enter}");

    expect(onChange).toHaveBeenLastCalledWith("file_upload");
    expect(screen.queryByRole("listbox")).not.toBeInTheDocument();
    expect(screen.getByRole("combobox", { name: "Escenario" })).toHaveTextContent("file_upload");
  });
});
