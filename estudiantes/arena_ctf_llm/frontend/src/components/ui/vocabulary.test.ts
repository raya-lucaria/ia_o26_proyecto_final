// The event vocabulary and the ASI names must match the reference mockup, like tokens.test.ts
// does for the tokens: the console tones (TIPO_CLS) and ASI_N of its script.
import mockupHtml from "../../../docs/referencia/propuesta_a3_escenarios.html?raw";
import { EVENT_TYPES, eventTone } from "./pill";
import { ASI_CODES, ASI_NAMES } from "./asi-pill";

const tipoCls = mockupHtml.match(/var TIPO_CLS=\{([^}]*)\}/)?.[1] ?? "";
const mockTones = Object.fromEntries(
  [...tipoCls.matchAll(/'?([\wÀ-ɏ-]+)'?:'pill(?: pill--(\w+))?'/g)].map((m) => [m[1], m[2] ?? "gray"]),
);
const asiN = mockupHtml.match(/var ASI_N=\{(.*?)\};/)?.[1] ?? "";
const mockAsi = Object.fromEntries([...asiN.matchAll(/(ASI\d\d):'([^']+)'/g)].map((m) => [m[1], m[2]]));

describe("paridad del vocabulario con la maqueta", () => {
  it("tipos de evento: los mismos y en el mismo orden", () => {
    expect(Object.keys(mockTones)).toEqual([...EVENT_TYPES]);
  });

  it.each([...EVENT_TYPES])("tono de «%s»", (type) => {
    expect(eventTone[type]).toBe(mockTones[type]);
  });

  it("categorías ASI: las mismas", () => {
    expect(Object.keys(mockAsi)).toEqual(ASI_CODES);
  });

  it.each(ASI_CODES)("nombre de %s", (code) => {
    expect(ASI_NAMES[code]).toBe(mockAsi[code]);
  });
});
