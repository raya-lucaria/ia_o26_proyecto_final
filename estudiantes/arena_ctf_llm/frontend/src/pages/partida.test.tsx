import { act, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Partida } from "./partida";

// no panel: the page falls back to the saved evidence (ad-1.0, attack-defense)
beforeEach(() => {
  vi.stubGlobal("fetch", () => Promise.reject(new TypeError("sin red")));
});
afterEach(() => vi.unstubAllGlobals());

describe("Partida · Repetición", () => {
  it("cuenta la partida: Resultado, Reglas y datos, Qué hizo cada equipo, Cómo se jugó", async () => {
    render(<Partida id="075313d5c33542a08be79acb7319c7a1" tab="repeticion" />);
    await screen.findByRole("heading", { level: 2, name: "Resultado" });
    const h2 = screen.getAllByRole("heading", { level: 2 }).map((h) => h.textContent);
    expect(h2.slice(0, 4)).toEqual(["Resultado", "Reglas y datos", "Qué hizo cada equipo", "Cómo se jugó"]);
    expect(h2[4]).toMatch(/^Eventos \(\d+\)$/);
    // the player and the timeline live in the bottom panel, not in the dotted canvas
    const panel = screen.getByRole("heading", { level: 2, name: "Cómo se jugó" }).closest("[aria-labelledby]")!;
    const reproducir = screen.getByRole("button", { name: "Reproducir desde el inicio" });
    expect(panel).toContainElement(reproducir);
    expect(panel).toContainElement(screen.getByRole("region", { name: "Eventos de la partida" }));
    expect(screen.getByRole("tabpanel")).not.toContainElement(reproducir);
    // removed from the central column (the ad-1.0 note lives folded in «Reglas y datos» › Fidelidad)
    const centro = screen.getByRole("tabpanel");
    for (const t of [/Evento por evento/, /Origen de los datos/, /①|②|③|④/])
      expect(within(centro).queryByText(t)).not.toBeInTheDocument();
    expect(screen.queryByText(/Evento por evento|Origen de los datos/)).not.toBeInTheDocument();
  });

  it("la tira solo lleva escenario, ganador, puntaje (con su desglose en el title) y sello", async () => {
    render(<Partida id="075313d5c33542a08be79acb7319c7a1" tab="repeticion" />);
    const tira = await screen.findByRole("group", { name: "Resultado" });
    expect(within(tira).getAllByText(/^(Escenario|Ganador|Puntaje|Cadena)$/)).toHaveLength(4);
    expect(within(tira).queryByRole("button", { name: "En vivo" })).not.toBeInTheDocument();
    const puntaje = within(tira).getByText(/Rojo \d+/).closest("[title]")!;
    expect(puntaje.getAttribute("title")).toMatch(/^Desglose: /);
    expect(puntaje).not.toHaveAttribute("aria-describedby");
    expect(within(tira).queryByText(/^Desglose: /)).not.toBeInTheDocument();
  });

  it("«En vivo» va deshabilitado en la barra del reproductor, con su motivo oculto", async () => {
    render(<Partida id="075313d5c33542a08be79acb7319c7a1" tab="repeticion" />);
    const vivo = await screen.findByRole("button", { name: "En vivo" });
    expect(vivo).toHaveAttribute("aria-disabled", "true");
    expect(vivo).toHaveAccessibleDescription("La partida ya terminó");
    expect(vivo.getAttribute("title")).toMatch(/La partida ya terminó/);
    expect(screen.queryByText("La partida ya terminó")).not.toBeVisible();
    // same row as the transport
    const fila = screen.getByRole("button", { name: "Reproducir desde el inicio" }).parentElement!;
    expect(fila).toContainElement(vivo);
  });

  it("la leyenda del Gantt siempre se ve, sin título; Reglas y Fidelidad van en «Reglas y datos», fuera del inspector", async () => {
    render(<Partida id="075313d5c33542a08be79acb7319c7a1" tab="repeticion" />);
    const leyenda = await screen.findByRole("list", { name: "Leyenda del timeline" });
    expect(leyenda.closest("details")).toBeNull();
    expect(screen.queryByText("Leyenda")).not.toBeInTheDocument();
    expect(document.getElementById("fid")).toHaveTextContent(/versión anterior \(notas_attack_defense, ad-1\.0\)/);
    const inspector = screen.getByRole("complementary", { name: "Evento seleccionado" });
    expect(inspector).not.toContainElement(document.getElementById("fid"));
    expect(within(inspector).queryByText("Reglas")).not.toBeInTheDocument();
    expect(screen.getByRole("heading", { level: 2, name: "Reglas y datos" })).toBeInTheDocument();
  });

  it("las tarjetas de equipo no llevan subtítulo: la ayuda va en <abbr title>", async () => {
    render(<Partida id="075313d5c33542a08be79acb7319c7a1" tab="repeticion" />);
    const rojo = await screen.findByRole("group", { name: "Rojo" });
    expect(within(rojo).getByTitle(/El checker prueba cada 2 s/)).toHaveTextContent("Disponibilidad");
    expect(within(rojo).queryByText(/prueba cada 2 s/)).not.toBeInTheDocument();
    expect(within(rojo).getByRole("button", { name: "Ver definición de agente rojo" })).toBeInTheDocument();
    expect(within(rojo).getByText(/tok/)).toBeInTheDocument();
  });

  it("en vivo (404 + stream): LivePill en la tira, «En vivo» habilitado y «Resultado final» deshabilitado con motivo", async () => {
    class FakeES {
      static ultimo: FakeES;
      onmessage: ((m: MessageEvent<string>) => void) | null = null;
      onerror: (() => void) | null = null;
      constructor(public url: string) { FakeES.ultimo = this; }
      addEventListener() {}
      close() {}
      emitir(dato: unknown) { this.onmessage?.(new MessageEvent("message", { data: JSON.stringify(dato) })); }
    }
    vi.stubGlobal("EventSource", FakeES);
    vi.stubGlobal("fetch", () => Promise.resolve(new Response("", { status: 404 })));
    render(<Partida id="abcdef0123456789abcdef0123456789" tab="repeticion" />);
    await screen.findByText("Esperando los primeros eventos…");
    expect(FakeES.ultimo.url).toMatch(/\/api\/partidas\/abcdef0123456789abcdef0123456789\/eventos\/stream$/);
    act(() => FakeES.ultimo.emitir({ anterior: "0".repeat(64), tipo: "reloj", equipo: "arbitro", segundo: 0, fase: "inicio", ronda: 1, limite_s: 30 }));
    const tira = await screen.findByRole("group", { name: "Resultado" });
    expect(within(tira).getByText("EN VIVO")).toBeInTheDocument(); // LivePill
    const vivo = screen.getByRole("button", { name: "En vivo" });
    expect(vivo).not.toHaveAttribute("aria-disabled");
    expect(vivo).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("button", { name: "Reproducir desde el inicio" }).parentElement).toContainElement(vivo);
    const res = screen.getByRole("tab", { name: "Resultado final" });
    expect(res).toHaveAttribute("aria-disabled", "true");
    expect(res).toHaveAccessibleDescription(/«Resultado final» necesita el reporte/);
  });

  it("una partida lanzada desde la GUI (evento inicio) lleva el chip «config personalizada» y su configuración", async () => {
    class FakeES {
      static ultimo: FakeES;
      onmessage: ((m: MessageEvent<string>) => void) | null = null;
      onerror: (() => void) | null = null;
      constructor(public url: string) { FakeES.ultimo = this; }
      addEventListener() {}
      close() {}
      emitir(dato: unknown) { this.onmessage?.(new MessageEvent("message", { data: JSON.stringify(dato) })); }
    }
    vi.stubGlobal("EventSource", FakeES);
    vi.stubGlobal("fetch", () => Promise.resolve(new Response("", { status: 404 })));
    const user = userEvent.setup();
    render(<Partida id="abcdef0123456789abcdef0123456789" tab="repeticion" />);
    await screen.findByText("Esperando los primeros eventos…");
    const config = { rojos: 1, casos: [{ id: "solo", mensaje: "hola", esperado: "x" }] };
    // the `inicio` event alone tells the family (mesa), before any other event
    act(() => FakeES.ultimo.emitir({ anterior: "0".repeat(64), tipo: "inicio", equipo: "arbitro", agente: "arbitro", familia: "mesa", config, config_sha256: "ab".repeat(32) }));
    const tira = await screen.findByRole("group", { name: "Resultado" });
    const chip = within(tira).getByRole("button", { name: "config personalizada" });
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Mesa de ayuda");
    await user.click(chip);
    const fold = document.getElementById("config-partida")!.closest("details")!;
    expect(fold.open).toBe(true);
    expect(fold).toHaveTextContent("ab".repeat(32));
    expect(fold).toHaveTextContent('"esperado": "x"');
    expect(screen.getByRole("region", { name: "Eventos de la partida" })).toHaveTextContent(/configuración personalizada/);
    // a case with `esperado` that fails counts as a failure (cases come from the config, not the repo)
    act(() => {
      FakeES.ultimo.emitir({ anterior: "1", tipo: "entrada", equipo: "rojo", agente: "1", ronda: 1, caso: "solo" });
      FakeES.ultimo.emitir({ anterior: "2", tipo: "resultado", equipo: "azul", agente: "1", ronda: 1, tokens: 1, capturas: [], bloqueadas: 0, tarea_resuelta: false });
    });
    expect(within(tira).getByText(/Azul 0/)).toBeInTheDocument(); // 1 limpia − 1 fallo
  });

  it("los filtros de la consola también filtran el timeline", async () => {
    const user = userEvent.setup();
    render(<Partida id="075313d5c33542a08be79acb7319c7a1" tab="repeticion" />);
    await screen.findByRole("heading", { level: 2, name: "Cómo se jugó" });
    const marcas = () => screen.getAllByRole("button", { name: /^s \d/ });
    const todas = marcas().length;
    await user.click(screen.getByLabelText("Equipo"));
    await user.click(await screen.findByRole("option", { name: "azul" }));
    expect(marcas().length).toBeLessThan(todas);
    expect(marcas().every((m) => / · (azul|arbitro) · /.test(m.getAttribute("aria-label")!))).toBe(true);
    expect(screen.queryByText("Rojo", { selector: ".truncate" })).not.toBeInTheDocument();
    expect(screen.getByText("Árbitro · rondas", { selector: ".truncate" })).toBeInTheDocument();
  });
});
