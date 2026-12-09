import { render, screen } from "@testing-library/react";
import { Inspector, InspectorSection } from "./inspector";

describe("Inspector", () => {
  it("acepta un ReactNode como title (no solo string)", () => {
    render(
      <Inspector aria-label="Inspector" tag="rol azul" title={<em>Executor</em>}>
        <InspectorSection title={<span>Rol</span>}>44 agentes</InspectorSection>
        <InspectorSection title="Estado" defaultOpen={false}>3 comprometidos</InspectorSection>
      </Inspector>,
    );
    const aside = screen.getByRole("complementary", { name: "Inspector" });
    expect(aside.querySelector("em")).toHaveTextContent("Executor");
    expect(aside).not.toHaveAttribute("title");
    const [open, closed] = aside.querySelectorAll("details");
    expect(open).toHaveAttribute("open");
    expect(closed).not.toHaveAttribute("open");
  });
});
