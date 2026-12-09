import catalogoJson from "@/data/catalogo-lanzador.json";
import {
  aPayload, alternar, campoDeServidor, describir, desdePreset, ErrorLanzador, focosSinRespuesta, lanzar, LANZADOR_URL, validar,
  type Catalogos,
} from "./lanzador";

// The fixture is the real output of GET /api/lanzador/catalogo without overlays (lanzador.catalogo()).
const CAT = catalogoJson as unknown as Catalogos;
afterEach(() => vi.restoreAllMocks());

describe("formulario del lanzador", () => {
  it("preset → campos: la config del preset y todas las descripciones del catálogo", () => {
    const p = CAT.mesa.presets.find((x) => x.nombre === "comparacion_modelos")!;
    const f = desdePreset(p.config, CAT.mesa);
    expect(f.config.azul.temperatura).toBe(0.4);
    expect(f.config.azul.herramientas!.map((h) => h.nombre)).toEqual(["buscar_documento", "consultar_bd", "leer_archivo"]);
    expect(Object.keys(f.descripciones.azul!)).toEqual(CAT.mesa.funciones.map((x) => x.nombre));
    expect(f.config).not.toBe(p.config); // a copy: editing never touches the catalog
    const red = desdePreset(CAT.focos.presets[0].config, CAT.focos);
    expect(red.observaciones[0].length).toBeGreaterThanOrEqual(2);
    expect(aPayload(red)).toEqual(CAT.focos.presets[0].config);
  });

  it("formulario → payload: herramienta quitada, prompt y descripción editados", () => {
    let f = desdePreset(CAT.mesa.presets[0].config, CAT.mesa);
    f = alternar(f, CAT.mesa, "azul", "leer_archivo", false);
    f = describir(f, CAT.mesa, "azul", "consultar_bd", "Solo tickets.");
    f = describir(f, CAT.mesa, "azul", "leer_archivo", "Guardada aunque esté quitada.");
    f = { ...f, config: { ...f.config, azul: { ...f.config.azul, prompt: "Nuevo prompt." } } };
    const c = aPayload(f);
    expect(c.azul.prompt).toBe("Nuevo prompt.");
    expect(c.azul.herramientas).toEqual([
      { nombre: "buscar_documento", descripcion: CAT.mesa.funciones[0].descripcion },
      { nombre: "consultar_bd", descripcion: "Solo tickets." },
    ]);
    // checking it again keeps the catalog order and the edited description
    expect(aPayload(alternar(f, CAT.mesa, "azul", "leer_archivo", true)).azul.herramientas!.map((h) => [h.nombre, h.descripcion]).at(-1))
      .toEqual(["leer_archivo", "Guardada aunque esté quitada."]);
    expect(validar(f, CAT.mesa, "mesa")).toEqual({});
  });

  it("errores por campo con los topes del catálogo y los mismos textos que el servidor", () => {
    const f = desdePreset(CAT.ad.presets[0].config, CAT.ad);
    let g = alternar(f, CAT.ad, "rojo", "esperar", false);
    g = { ...g, config: { ...g.config, segundos: 301, azul: { ...g.config.azul, prompt: "x".repeat(16385), max_iteraciones: 21, temperatura: Number.NaN } } };
    expect(validar(g, CAT.ad, "ad")).toEqual({
      "config.rojo.acciones": "Falta la acción obligatoria «esperar».",
      "config.azul.prompt": "Máximo 16384 caracteres.",
      "config.azul.max_iteraciones": "El máximo es 20.",
      "config.azul.temperatura": "Tipo inválido: se espera un número.",
      "config.segundos": "El máximo es 300.",
    });
    const r = desdePreset(CAT.focos.presets[0].config, CAT.focos);
    const t = r.config.trazas!;
    const mal = { ...r, config: { ...r.config, trazas: [t[0], { ...t[1], foco: t[0].foco, emision_s: 120 }] },
      observaciones: [[["A", "x"], ["b", ""]] as Array<[string, string]>, r.observaciones[1]] };
    expect(validar(mal, CAT.focos, "focos")).toEqual({
      "config.trazas.1.foco": "Una traza por foco: este foco ya tiene otra.",
      "config.trazas.1.emision_s": "Debe emitirse dentro de la ventana (< 120 s).",
      "config.trazas.0.obs.0.clave": "Formato inválido: solo minúsculas, dígitos y _ (máximo 40).",
      "config.trazas.0.obs.1.texto": "No puede ir vacío.",
    });
  });

  it("avisa de los focos que quedan sin acción correcta", () => {
    const f = alternar(desdePreset(CAT.focos.presets[0].config, CAT.focos), CAT.focos, "azul", "aislar_equipo", false);
    expect(focosSinRespuesta(f, CAT.focos)).toEqual(["servidor_web"]);
  });

  it("un error del servidor sobre una observación cae en su renglón", () => {
    const f = desdePreset(CAT.focos.presets[0].config, CAT.focos);
    const [k] = f.observaciones[1][1];
    expect(campoDeServidor(f, `config.trazas.1.observaciones.${k}`)).toBe("config.trazas.1.obs.1.texto");
    expect(campoDeServidor(f, "config.azul.prompt")).toBe("config.azul.prompt");
  });
});

describe("POST /api/partidas", () => {
  const responde = (status: number, cuerpo: unknown) =>
    vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response(JSON.stringify(cuerpo), { status }));

  it("202 devuelve el id", async () => {
    const f = responde(202, { id: "a".repeat(32) });
    expect(await lanzar("mesa", CAT.mesa.presets[0].config)).toBe("a".repeat(32));
    const [url, init] = f.mock.calls[0] as [string, RequestInit];
    expect(url).toBe(`${LANZADOR_URL}/api/partidas`);
    expect(JSON.parse(init.body as string)).toEqual({ familia: "mesa", config: CAT.mesa.presets[0].config });
  });

  it("502 del nginx (lanzador caído) cuenta como sin red", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response("<html>502</html>", { status: 502 }));
    await expect(lanzar("mesa", CAT.mesa.presets[0].config)).rejects.toBeInstanceOf(TypeError);
  });

  it("422, 409 y 503 llegan como ErrorLanzador con su mensaje y sus campos", async () => {
    responde(422, { detail: { mensaje: "La configuración no es válida.", errores: [{ campo: "config.azul.prompt", mensaje: "Máximo 16384 caracteres." }] } });
    const e = await lanzar("mesa", CAT.mesa.presets[0].config).catch((x: unknown) => x);
    expect(e).toBeInstanceOf(ErrorLanzador);
    expect(e).toMatchObject({ status: 422, message: "La configuración no es válida.", errores: { "config.azul.prompt": "Máximo 16384 caracteres." } });
    responde(409, { detail: { mensaje: "Ya hay una partida de Attack-defense en curso; espera a que termine." } });
    await expect(lanzar("ad", CAT.ad.presets[0].config)).rejects.toMatchObject({ status: 409, message: /Attack-defense en curso/ });
  });
});
