// tokens.css must match the reference mockup exactly, and components may only use tokens.
import tokensCss from "./tokens.css?raw";
import mockupHtml from "../../docs/referencia/propuesta_a3_escenarios.html?raw";

type TokenMap = Record<string, string>;

const SELECTORS = {
  light: /(?:^|\n)\s*:root\s*\{([^}]*)\}/g,
  darkMedia: /:root:not\(\[data-theme="light"\]\)\s*\{([^}]*)\}/g,
  dark: /:root\[data-theme="dark"\]\s*\{([^}]*)\}/g,
};
type Block = keyof typeof SELECTORS;
const BLOCKS = Object.keys(SELECTORS) as Block[];

const blocks = (css: string, b: Block) => [...css.matchAll(SELECTORS[b])].map((m) => m[1]);

function vars(body: string): TokenMap {
  const out: TokenMap = {};
  for (const d of body.matchAll(/--([\w-]+)\s*:\s*([^;]+);/g)) out[d[1]] = d[2].trim();
  return out;
}

const parse = (css: string) =>
  Object.fromEntries(BLOCKS.map((b) => [b, vars(blocks(css, b)[0] ?? "")])) as Record<Block, TokenMap>;

const ours = parse(tokensCss);
const mock = parse(mockupHtml);

describe("paridad de tokens con la maqueta", () => {
  for (const b of BLOCKS) {
    const names = Object.keys(mock[b]);

    it(`${b}: hay un solo bloque en tokens.css y en la maqueta`, () => {
      expect(blocks(tokensCss, b)).toHaveLength(1);
      expect(blocks(mockupHtml, b)).toHaveLength(1);
    });

    it(`${b}: la maqueta tiene tokens que comparar`, () => {
      expect(names.length).toBeGreaterThan(30);
    });

    // every token (colors, shadow, radii, fonts) as identical text
    it.each(names)(`${b}: --%s es idéntico`, (name) => {
      expect(ours[b][name]).toBe(mock[b][name]);
    });

    it(`${b}: no hay tokens de más en tokens.css`, () => {
      expect(Object.keys(ours[b]).sort()).toEqual([...names].sort());
    });
  }
});

describe("@theme de Tailwind", () => {
  const theme = tokensCss.match(/@theme inline\s*\{([^}]*)\}/)?.[1] ?? "";
  const colors = [...theme.matchAll(/--color-([\w-]+)\s*:\s*([^;]+);/g)]
    .map((m) => [m[1], m[2].trim()] as const)
    .filter(([n]) => !["*", "transparent", "current"].includes(n));

  it("mapea todos los colores de la maqueta", () => {
    expect(colors.map(([n]) => n).sort()).toEqual(
      Object.keys(mock.light).filter((n) => !["font", "mono", "shadow", "shadow-sm", "r", "r-lg"].includes(n)).sort(),
    );
  });

  it.each(colors)("--color-%s apunta a su token (hoy: %s)", (name, value) => {
    expect(value).toBe(`var(--${name})`);
  });

  // Non-color @theme tokens that come from a mockup token: theme name → mockup token.
  const THEME_TO_MOCKUP: Array<[string, string]> = [
    ["shadow-card", "shadow"],
    ["shadow-node", "shadow-sm"],
    ["radius-ctl", "r"],
    ["radius-lg", "r-lg"],
    ["font-sans", "font"],
    ["font-mono", "mono"],
  ];
  const themeVars = Object.fromEntries(
    [...theme.matchAll(/--([\w-]+)\s*:\s*([^;]+);/g)].map((m) => [m[1], m[2].trim()]),
  );

  it.each(THEME_TO_MOCKUP)("--%s es var(--%s)", (themeName, token) => {
    expect(token in mock.light).toBe(true);
    expect(themeVars[themeName]).toBe(`var(--${token})`);
  });
});

describe("los componentes solo usan tokens", () => {
  const files = import.meta.glob<string>(["/src/components/**/*.tsx", "!/src/components/**/*.test.tsx"], {
    query: "?raw",
    import: "default",
    eager: true,
  });

  it("encuentra los componentes", () => {
    expect(Object.keys(files).length).toBeGreaterThan(20);
  });

  it.each(Object.entries(files))("%s no tiene hex, rgb( ni px en [...]", (_path, src) => {
    expect(src.match(/#[0-9a-fA-F]{3,8}\b/g) ?? []).toEqual([]);
    expect(src.match(/\brgba?\(/g) ?? []).toEqual([]);
    expect(src.match(/\[[^\]\n]*\d+px[^\]\n]*\]/g) ?? []).toEqual([]);
  });
});
