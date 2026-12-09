import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "./tabs";

describe("Tabs", () => {
  it("cambia de pestaña con las flechas", async () => {
    render(
      <Tabs defaultValue="console">
        <TabsList aria-label="Consola">
          <TabsTrigger value="console">Console</TabsTrigger>
          <TabsTrigger value="timeline">Timeline</TabsTrigger>
          <TabsTrigger value="state">State</TabsTrigger>
        </TabsList>
        <TabsContent value="console">Panel Console</TabsContent>
        <TabsContent value="timeline">Panel Timeline</TabsContent>
        <TabsContent value="state">Panel State</TabsContent>
      </Tabs>,
    );
    await userEvent.tab();
    expect(screen.getByRole("tab", { name: "Console" })).toHaveFocus();
    await userEvent.keyboard("{ArrowRight}");
    expect(screen.getByRole("tab", { name: "Timeline" })).toHaveFocus();
    expect(screen.getByRole("tab", { name: "Timeline" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByRole("tabpanel")).toHaveTextContent("Panel Timeline");
    await userEvent.keyboard("{ArrowLeft}{ArrowLeft}");
    expect(screen.getByRole("tab", { name: "State" })).toHaveAttribute("aria-selected", "true");
  });
});
