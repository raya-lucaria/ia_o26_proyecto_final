import { API_URL, ErrorHttp, EVIDENCIA, eventos, partida, partidaConEventos, partidas, seguirPartida } from "./api";
import type { Reporte } from "./eventos";

const ID = "075313d5c33542a08be79acb7319c7a1";
const responde = (status: number, cuerpo: string) =>
  vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response(cuerpo, { status }));
const sinRed = () => vi.spyOn(globalThis, "fetch").mockRejectedValue(new TypeError("Failed to fetch"));

afterEach(() => vi.restoreAllMocks());

describe("api del panel", () => {
  it("200: devuelve los datos del panel y lee la semilla como texto", async () => {
    const f = responde(200, '[{"id":"x","semilla":114600683666425773228351029544903103225}]');
    const r = await partidas();
    expect(f).toHaveBeenCalledWith(`${API_URL}/api/partidas`);
    expect(r.origen).toBe("panel");
    expect((r.datos[0] as Reporte).semilla).toBe("114600683666425773228351029544903103225");
  });

  it("200 en eventos: cadena íntegra", async () => {
    responde(200, JSON.stringify(EVIDENCIA[0].eventos));
    const r = await eventos(ID);
    expect(r).toMatchObject({ cadena: "integra", origen: "panel" });
    expect(r.eventos).toHaveLength(EVIDENCIA[0].eventos.length);
  });

  it("409 en eventos: cadena rota y sin eventos", async () => {
    responde(409, '{"detail":"La cadena no coincide con el reporte"}');
    expect(await eventos(ID)).toEqual({ eventos: null, cadena: "rota", origen: "panel" });
  });

  it("red caída: respaldo con la evidencia guardada", async () => {
    sinRed();
    const l = await partidas();
    expect(l.origen).toBe("evidencia");
    expect(l.datos.map((p) => p.id)).toEqual(EVIDENCIA.map((x) => x.reporte.id));
    expect((await partida(ID)).origen).toBe("evidencia");
    expect(await eventos(ID)).toMatchObject({ cadena: "sin_verificar", origen: "evidencia" });
  });

  it("los errores HTTP no se esconden detrás del respaldo", async () => {
    responde(404, '{"detail":"Not Found"}');
    await expect(partida(ID)).rejects.toBeInstanceOf(ErrorHttp);
  });

  it("un 200 que no es JSON da error, no respaldo", async () => {
    responde(200, "<!doctype html><html></html>");
    await expect(partidas()).rejects.toBeInstanceOf(SyntaxError);
  });

  it("reporte del panel y eventos fallidos: sin respaldo, sello sin verificar", async () => {
    const rep = JSON.stringify(EVIDENCIA[0].reporte);
    vi.spyOn(globalThis, "fetch").mockImplementation(async (u) =>
      String(u).endsWith("/eventos") ? Promise.reject(new TypeError("Failed to fetch")) : new Response(rep, { status: 200 }));
    const [p, e] = await partidaConEventos(ID);
    expect(p.origen).toBe("panel");
    expect(e).toEqual({ eventos: null, cadena: "sin_verificar", origen: "panel", fallo: true });
  });

  it("si también falla el reporte, entra la evidencia completa", async () => {
    sinRed();
    const [p, e] = await partidaConEventos(ID);
    expect([p.origen, e.origen, e.cadena]).toEqual(["evidencia", "evidencia", "sin_verificar"]);
  });
});

/** Minimal EventSource: jsdom has none. */
class FakeES {
  static ultimo: FakeES;
  onmessage: ((m: MessageEvent<string>) => void) | null = null;
  onerror: (() => void) | null = null;
  cerrado = false;
  oyentes: Record<string, () => void> = {};
  constructor(public url: string) {
    FakeES.ultimo = this;
  }
  addEventListener(tipo: string, f: () => void) {
    this.oyentes[tipo] = f;
  }
  close() {
    this.cerrado = true;
  }
  emitir(dato: unknown) {
    this.onmessage?.(new MessageEvent("message", { data: JSON.stringify(dato) }));
  }
}

describe("seguirPartida (SSE)", () => {
  beforeEach(() => vi.stubGlobal("EventSource", FakeES));
  afterEach(() => vi.unstubAllGlobals());

  it("entrega cada evento y cierra con fin", () => {
    const onEvento = vi.fn(), onFin = vi.fn();
    seguirPartida("abc", onEvento, onFin);
    const es = FakeES.ultimo;
    expect(es.url).toBe(`${API_URL}/api/partidas/abc/eventos/stream`);
    es.emitir({ tipo: "reloj", equipo: "arbitro" });
    es.emitir({ tipo: "checker", equipo: "rojo" });
    expect(onEvento.mock.calls.map(([e]) => e.tipo)).toEqual(["reloj", "checker"]);
    es.oyentes.fin();
    expect(es.cerrado).toBe(true);
    expect(onFin).toHaveBeenCalledWith("fin");
  });

  it("abandonada cierra y lo dice", () => {
    const onFin = vi.fn();
    seguirPartida("abc", () => {}, onFin);
    FakeES.ultimo.oyentes.abandonada();
    expect(FakeES.ultimo.cerrado).toBe(true);
    expect(onFin).toHaveBeenCalledWith("abandonada");
  });

  it("un error cierra y avisa; desmontar cierra", () => {
    const onFin = vi.fn();
    seguirPartida("abc", () => {}, onFin);
    FakeES.ultimo.onerror?.();
    expect(FakeES.ultimo.cerrado).toBe(true);
    expect(onFin).toHaveBeenCalledWith("error");
    const cerrar = seguirPartida("def", () => {}, () => {});
    expect(FakeES.ultimo.cerrado).toBe(false);
    cerrar();
    expect(FakeES.ultimo.cerrado).toBe(true);
  });
});
