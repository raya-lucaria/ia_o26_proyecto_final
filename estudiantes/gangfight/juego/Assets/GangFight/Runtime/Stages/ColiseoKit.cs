using UnityEngine;

namespace GangFight
{
    // Procedural materials for the lucha libre arena: the ring canvas, the sponsor skirt, LED ribbon boards,
    // steel barricades, the lucha libre posters and fan banners, and the entrance screen.
    internal static class ColiseoKit
    {
        private static Color Mix(Color a, Color b, float t) => Color.LerpUnclamped(a, b, Mathf.Clamp01(t));
        private static Color Shade(Color c, float k) => new(c.r * k, c.g * k, c.b * k, 1);
        private static Color C(float r, float g, float b) => new(r, g, b, 1);
        private static float S(float a, float b, float x) => Surfaces.Smooth(a, b, x);
        private static Color H(string hex) => AzoteaKit.Hx(hex);

        // A text rectangle centered at (x, y) in a texture of the given aspect, keeping the stamp's proportions.
        private static Rect Fit(TextureKit.Stamp stamp, float x, float y, float width, float aspect)
        {
            float height = width * aspect / (stamp.Width / (float)stamp.Height);
            return new Rect(x - width * .5f, y - height * .5f, width, height);
        }

        // ---------- The ring canvas, 7.5 m square ----------

        // Off-white canvas stretched over the boards: stitched panels, weave, creases toward the corners, scuffs,
        // sweat and boot marks worn into the middle, the printed emblem and the sponsor marks in the corners.
        public static Surface Canvas()
        {
            TextureKit.Stamp title = TextureKit.TextStamp("GANGFIGHT", 10, 1), top = TextureKit.TextStamp("LUCHA LIBRE", 8, 1),
                corner = TextureKit.TextStamp("ARENA GANGFIGHT", 6, 1);
            Color red = H("B8222C"), navy = H("1C2350"), gold = H("D9A42E"), cloth = C(.9f, .9f, .88f);
            return Surfaces.Bake("coliseo-lona-v1", 1024, 7.5f, (float u, float v, ref Texel t) =>
            {
                float x = (u - .5f) * 7.5f, y = (v - .5f) * 7.5f;
                float r = Mathf.Sqrt(x * x + y * y);
                float weave = Surfaces.Fbm(u, v, 220, 1101, 1);
                float broad = Surfaces.Fbm(u, v, 5, 1102, 4);
                float scuffs = S(.56f, .8f, Surfaces.Fbm(u, v, 9, 1103, 4)) * S(3.8f, 1.2f, r);
                float sweat = S(.6f, .78f, Surfaces.Fbm(u, v, 6, 1104, 4)) * S(3.4f, .8f, r);
                // A few long wrinkles fanning out from each corner post where the canvas is pulled tight.
                float crease = 0;
                {
                    float sx = Mathf.Sign(x), sy = Mathf.Sign(y);
                    var d = new Vector2(3.75f * sx - x, 3.75f * sy - y);
                    float reach = d.magnitude;
                    if (reach < 3.2f)
                    {
                        float a = Mathf.Atan2(Mathf.Abs(d.y), Mathf.Abs(d.x));
                        int quadrant = (sx > 0 ? 1 : 0) + (sy > 0 ? 2 : 0);
                        for (int k = 0; k < 4; k++)
                        {
                            float center = .32f + Surfaces.Hash(k, quadrant, 1107) * .9f;
                            float wobble = (Surfaces.Fbm(u, v, 12, 1108 + k, 2) - .5f) * .08f;
                            float width = .012f + reach * .012f;
                            float line = 1 - S(0, width, Mathf.Abs(a - center + wobble) * reach);
                            crease = Mathf.Max(crease, line * S(3.2f, 1.2f, reach) * S(.25f, .6f, reach) * (.5f + Surfaces.Hash(k, quadrant, 1109) * .5f));
                        }
                    }
                }
                float seam = Mathf.Min(Mathf.Abs(x + 1.25f), Mathf.Abs(x - 1.25f));
                float stitch = (1 - S(.004f, .009f, seam)) * (Mathf.Repeat(y * 40, 1) < .6f ? 1 : .4f);
                Color c = Shade(cloth, .93f + (weave - .5f) * .05f + (broad - .5f) * .06f);
                // The emblem: a red disc with a navy ring of stars, a white mask, and the names around it.
                float ring = Mathf.Abs(r - 1.32f);
                float disc = S(1.2f, 1.18f, r);
                float band = S(.16f, .14f, ring);
                float angle = Mathf.Atan2(y, x);
                float star = 0;
                if (ring < .14f)
                {
                    float sector = Mathf.Repeat(angle / (Mathf.PI * 2) * 16 + .5f, 1) - .5f;
                    var local = new Vector2(sector * 2 * Mathf.PI * 1.32f / 16, r - 1.32f);
                    star = Mathf.Clamp01(.5f - TextureKit.StarDistance(local, .085f, .45f) / .012f);
                }
                AzoteaKit.MaskShape(new Vector2(x, y + .08f) / .82f, out float mask, out float holes, out float trim);
                float wear = scuffs * .55f + S(1.6f, 0, r) * .25f;
                float ink = 1 - wear;
                c = Mix(c, Shade(red, .95f + broad * .1f), disc * ink * .95f);
                c = Mix(c, Shade(navy, 1 + broad * .1f), band * ink * .95f);
                c = Mix(c, Shade(gold, 1), star * ink);
                c = Mix(c, C(.92f, .9f, .86f), mask * disc * ink);
                c = Mix(c, Shade(gold, .95f), trim * disc * ink);
                c = Mix(c, C(.08f, .07f, .1f), holes * mask * disc * ink);
                float name = title.Sample(u, v, Fit(title, .5f, .27f, .5f, 1));
                float above = top.Sample(u, v, Fit(top, .5f, .735f, .36f, 1));
                c = Mix(c, Shade(navy, 1), name * ink * .95f);
                c = Mix(c, Shade(red, 1), above * ink * .95f);
                // Sponsor marks in the four corners, set diagonally.
                float cx = Mathf.Abs(x), cy = Mathf.Abs(y);
                if (cx > 1.7f && cy > 1.7f)
                {
                    float sx = Mathf.Sign(x), sy = Mathf.Sign(y);
                    var d = new Vector2(cx - 2.55f, cy - 2.55f);
                    float a = .7071f;
                    var q = new Vector2((d.x - d.y) * a, (d.x + d.y) * a);
                    // Flipping the reading axis in two quadrants turns the mirror into a rotation.
                    float mark = corner.Sample(q.x * sx * sy / 1.9f + .5f, (q.y + .094f) / .188f, new Rect(0, 0, 1, 1));
                    c = Mix(c, Shade(sx * sy > 0 ? navy : red, 1), mark * .8f * (1 - scuffs * .4f));
                }
                // Grime: sweat, boot scuffs, a darker margin near the ropes and dust in the creases.
                c = Mix(c, Shade(c, .82f), sweat * .45f);
                c = Mix(c, C(.5f, .5f, .52f), scuffs * .35f);
                c = Mix(c, Shade(c, .88f), crease * .8f);
                float margin = S(3.25f, 3.75f, Mathf.Max(Mathf.Abs(x), Mathf.Abs(y)));
                c = Mix(c, Shade(c, .72f), margin * .7f);
                c = Mix(c, Shade(c, .7f), stitch);
                t.Color = c;
                t.Height = weave * .0004f - stitch * .0008f - crease * .0015f + broad * .002f;
                t.Smoothness = .18f + sweat * .14f + (disc + band) * ink * .1f;
            }, tile: false);
        }

        // The title's canvas: the same worn cloth with the game's name printed across it in two lines, red over a navy
        // block shadow, with a belt of stars between them.
        public static Surface NamedCanvas(TextureKit.Stamp first, TextureKit.Stamp second)
        {
            Color red = H("B8222C"), navy = H("1C2350"), gold = H("D9A42E"), cloth = C(.9f, .9f, .88f);
            Rect top = Fit(first, .5f, .5f + 1.42f / 7.5f, .8f, 1), low = Fit(second, .5f, .5f - 1.42f / 7.5f, .88f, 1);
            return Surfaces.Bake("coliseo-lona-nombre", 2048, 7.5f, (float u, float v, ref Texel t) =>
            {
                float x = (u - .5f) * 7.5f, y = (v - .5f) * 7.5f;
                float r = Mathf.Sqrt(x * x + y * y);
                float weave = Surfaces.Fbm(u, v, 220, 1101, 1);
                float broad = Surfaces.Fbm(u, v, 5, 1102, 4);
                float scuffs = S(.56f, .8f, Surfaces.Fbm(u, v, 9, 1103, 4)) * S(3.8f, 1.2f, r);
                float sweat = S(.6f, .78f, Surfaces.Fbm(u, v, 6, 1104, 4)) * S(3.4f, .8f, r);
                float seam = Mathf.Min(Mathf.Abs(x + 1.25f), Mathf.Abs(x - 1.25f));
                float stitch = (1 - S(.004f, .009f, seam)) * (Mathf.Repeat(y * 40, 1) < .6f ? 1 : .4f);
                Color c = Shade(cloth, .93f + (weave - .5f) * .05f + (broad - .5f) * .06f);
                // Boots wear the print off in the middle; flecks of cloth show through everywhere.
                float flecks = S(.6f, .72f, Surfaces.Fbm(u, v, 60, 1110, 3)) * .35f;
                float ink = 1 - Mathf.Clamp01(scuffs * .5f + flecks + S(1.5f, 0, r) * .15f);
                float edge = Mathf.Max(Mathf.Abs(x), Mathf.Abs(y));
                float line = 1 - S(.018f, .03f, Mathf.Abs(edge - 3.28f));
                float thin = 1 - S(.008f, .018f, Mathf.Abs(edge - 3.17f));
                c = Mix(c, Shade(navy, 1), line * ink * .9f);
                c = Mix(c, Shade(red, 1), thin * ink * .9f);
                // A navy belt with stars between the two lines.
                float belt = S(.31f, .29f, Mathf.Abs(y)) * S(3.17f, 3.14f, Mathf.Abs(x));
                c = Mix(c, Shade(navy, 1 + broad * .1f), belt * ink * .95f);
                float cell = Mathf.Repeat(x / .78f + .5f, 1) - .5f;
                float star = Mathf.Clamp01(.5f - TextureKit.StarDistance(new Vector2(cell * .78f, y), .17f, .45f) / .012f);
                c = Mix(c, Shade(gold, 1), star * belt * ink);
                const float drop = .0125f;
                float shadow = Mathf.Max(first.Sample(u - drop, v + drop, top), second.Sample(u - drop, v + drop, low));
                float name = Mathf.Max(first.Sample(u, v, top), second.Sample(u, v, low));
                c = Mix(c, Shade(navy, 1), shadow * ink * .96f);
                c = Mix(c, Shade(red, .97f + broad * .1f), name * ink * .97f);
                c = Mix(c, Shade(c, .82f), sweat * .45f);
                c = Mix(c, C(.5f, .5f, .52f), scuffs * .3f);
                c = Mix(c, Shade(c, .72f), S(3.35f, 3.75f, edge) * .7f);
                c = Mix(c, Shade(c, .7f), stitch);
                t.Color = c;
                t.Height = weave * .0004f - stitch * .0008f + broad * .002f;
                t.Smoothness = .18f + sweat * .14f + name * ink * .08f;
            }, tile: false);
        }

        // ---------- Apron skirt (one face, 7.75 x 1.1 m) ----------

        public static Texture2D Skirt()
        {
            TextureKit.Stamp arena = TextureKit.TextStamp("ARENA GANGFIGHT", 6, 1), lucha = TextureKit.TextStamp("LUCHA LIBRE", 6, 1),
                brava = TextureKit.TextStamp("LA BRAVA", 5, 1), guero = TextureKit.TextStamp("TACOS EL GÜERO", 5, 1);
            Color navy = H("141A3E"), gold = H("D9A42E"), white = H("F2EEE4"), red = H("C8202C"), pink = H("E8457E"), yellow = H("F2C230");
            const float aspect = 1024 / 146f;
            return AzoteaKit.Poster("coliseo-faldon", 1024, 146, (u, v) =>
            {
                Color c = Color.Lerp(navy, navy * 1.25f, v * .5f);
                c.a = 1;
                // Gold piping along the top and bottom edges.
                float piping = (Mathf.Abs(v - .93f) < .025f || Mathf.Abs(v - .07f) < .02f) ? 1 : 0;
                c = Color.Lerp(c, gold, piping);
                // Center title, and two sponsor boards on each side.
                c = Color.Lerp(c, white, arena.Sample(u, v, Fit(arena, .5f, .54f, .34f, aspect)));
                float leftPanel = Mathf.Abs(u - .17f) < .1f && Mathf.Abs(v - .5f) < .3f ? 1 : 0;
                float rightPanel = Mathf.Abs(u - .83f) < .1f && Mathf.Abs(v - .5f) < .3f ? 1 : 0;
                c = Color.Lerp(c, red, leftPanel);
                c = Color.Lerp(c, white, lucha.Sample(u, v, Fit(lucha, .17f, .5f, .17f, aspect)) * leftPanel);
                c = Color.Lerp(c, yellow, rightPanel);
                c = Color.Lerp(c, H("1A1A1E"), brava.Sample(u, v, Fit(brava, .83f, .5f, .15f, aspect)) * rightPanel);
                c = Color.Lerp(c, pink, guero.Sample(u, v, Fit(guero, .5f, .22f, .2f, aspect)));
                // Scuffs and dust from boots and the floor.
                float dust = Mathf.Clamp01(Mathf.PerlinNoise(u * 30, v * 4) * 1.4f - .7f) * (1 - v);
                c = Color.Lerp(c, H("4A4A52"), dust * .4f);
                return c;
            });
        }

        // ---------- LED ribbon boards: colored dot-matrix messages, scrolling ----------

        public static (Texture2D albedo, Texture2D glow) LedBoard()
        {
            string[] words = { "LUCHA LIBRE", "GANGFIGHT", "ARRIBA MEXICO", "LA BRAVA" };
            Color[] inks = { H("FFC23C"), H("FFFFFF"), H("FF4F9A"), H("3CE0FF") };
            var stamps = new TextureKit.Stamp[words.Length];
            for (int i = 0; i < words.Length; i++)
                stamps[i] = TextureKit.TextStamp(words[i], 2, 1);
            const int width = 1024, height = 48, cell = 3;
            float segment = 1f / words.Length;
            Color Paint(float u, float v, bool glow)
            {
                // The text at full resolution, seen through a grid of round diodes.
                int px = Mathf.FloorToInt(u * width), py = Mathf.FloorToInt(v * height);
                float dx = (px % cell) - (cell - 1) * .5f, dy = (py % cell) - (cell - 1) * .5f;
                float dot = Mathf.Clamp01(1.25f - Mathf.Sqrt(dx * dx + dy * dy) * .45f);
                int i = Mathf.Min(words.Length - 1, (int)(u / segment));
                float local = (u - i * segment) / segment, lv = v;
                float frame = segment * width / height, textH = .5f;
                float textW = textH * (stamps[i].Width / (float)stamps[i].Height) / frame;
                float on = stamps[i].Sample(local, lv, new Rect(.5f - textW * .5f, .5f - textH * .5f, textW, textH));
                Color ink = inks[i];
                if (glow)
                    return new Color(ink.r * on * dot, ink.g * on * dot, ink.b * on * dot, 1);
                Color off = H("0E0E12");
                Color c = Color.Lerp(off * (.6f + dot * .5f), ink, on * dot);
                c.a = 1;
                return c;
            }
            Texture2D albedo = AzoteaKit.Poster("coliseo-led-a", width, height, (u, v) => Paint(u, v, false));
            Texture2D glow = AzoteaKit.Poster("coliseo-led-e", width, height, (u, v) => Paint(u, v, true));
            albedo.wrapMode = glow.wrapMode = TextureWrapMode.Repeat;
            albedo.filterMode = glow.filterMode = FilterMode.Bilinear;
            return (albedo, glow);
        }

        // ---------- Steel crowd barricade as an alpha-tested card (2.2 m section) ----------

        public static Texture2D Barricade()
        {
            Texture2D texture = AzoteaKit.Poster("coliseo-valla", 256, 128, (u, v) =>
            {
                float x = u * 2.2f, y = v * 1.1f;
                bool frame = Mathf.Abs(y - 1.06f) < .03f || Mathf.Abs(y - .16f) < .025f || Mathf.Abs(x - .03f) < .03f || Mathf.Abs(x - 2.17f) < .03f;
                bool bars = y > .16f && y < 1.06f && Mathf.Abs(Mathf.Repeat(x, .11f) - .055f) < .011f;
                float foot = Mathf.Min(Mathf.Abs(x - .25f), Mathf.Abs(x - 1.95f));
                bool feet = y < .045f && foot < .2f;
                bool legs = y < .16f && foot < .025f;
                float a = frame || bars || feet || legs ? 1 : 0;
                float shade = .62f + Mathf.PerlinNoise(x * 6, y * 6) * .18f;
                return new Color(shade, shade * 1.01f, shade * 1.03f, a);
            });
            texture.wrapMode = TextureWrapMode.Repeat;
            return texture;
        }

        // ---------- Lucha libre posters (4 x 2) and fan banners (bottom row) ----------

        public const int Posters = 8;

        // Cell rect of poster i in the atlas (posters are 1 x 1.45 m).
        public static Rect PosterCell(int i) => new((i % 4) * .25f + .004f, (i / 4) * .5f + .004f, .242f, .492f);

        public static Texture2D PosterAtlas()
        {
            string[][] lines =
            {
                new[] { "LUCHA", "LIBRE", "VIERNES" }, new[] { "GRAN", "FUNCIÓN", "8 PM" }, new[] { "MÁSCARA", "VS", "MÁSCARA" },
                new[] { "ARENA", "GANGFIGHT", "HOY" }, new[] { "CAMPEÓN", "DE PESO", "COMPLETO" }, new[] { "SUPER", "LIBRE", "DOMINGO" },
                new[] { "ARRIBA", "ELOTE", "TE AMO" }, new[] { "CHILE", "CAMPEON", "ES TUYO" }
            };
            var stamps = new TextureKit.Stamp[lines.Length][];
            for (int i = 0; i < lines.Length; i++)
            {
                stamps[i] = new TextureKit.Stamp[3];
                for (int k = 0; k < 3; k++)
                    stamps[i][k] = TextureKit.TextStamp(lines[i][k], 4, 1);
            }
            Color[] backs = { H("F2C230"), H("E8457E"), H("1FB8C8"), H("F07A22"), H("F2EEE4"), H("8BD13C"), H("FFFFFF"), H("F2C230") };
            Color[] inks = { H("C8202C"), H("1A1430"), H("1A1430"), H("1A1430"), H("C8202C"), H("1A1430"), H("2346A0"), H("1A1430") };
            Color[] masks = { H("2346A0"), H("F2C230"), H("C8202C"), H("F4F0E6"), H("1A1430"), H("E8457E"), H("F2C230"), H("C8202C") };
            return AzoteaKit.Poster("coliseo-carteles", 1024, 1024, (u, v) =>
            {
                int i = Mathf.Min(3, (int)(u * 4)) + Mathf.Min(1, (int)(v * 2)) * 4;
                float lu = u * 4 - (i % 4), lv = v * 2 - (i / 4);
                Color c = backs[i];
                // Halftone star burst behind the mask.
                Vector2 p = new((lu - .5f) * 2, (lv - .62f) * 2 * 1.45f);
                float ray = Mathf.Repeat(Mathf.Atan2(p.y, p.x) / (Mathf.PI * 2) * 12, 1) < .5f ? 1 : 0;
                c = Color.Lerp(c, Color.Lerp(c, Color.white, .35f), ray * Mathf.Clamp01(1.2f - p.magnitude * .6f));
                AzoteaKit.MaskShape(p / .62f, out float mask, out float holes, out float trim);
                c = Color.Lerp(c, masks[i], mask);
                c = Color.Lerp(c, Color.Lerp(masks[i], Color.white, .7f), trim);
                c = Color.Lerp(c, H("101014"), holes * mask);
                // Three lines of block letters below.
                for (int k = 0; k < 3; k++)
                {
                    float y = .3f - k * .1f;
                    c = Color.Lerp(c, inks[i], stamps[i][k].Sample(lu, lv, Fit(stamps[i][k], .5f, y, k == 1 ? .86f : .7f, .5f)));
                }
                // Paper edge, a little sun fading and a tear at a corner.
                float edge = Mathf.Min(Mathf.Min(lu, 1 - lu), Mathf.Min(lv, 1 - lv));
                c = Color.Lerp(c, H("E8E2D2"), edge < .02f ? 1 : 0);
                c = Color.Lerp(c, Color.Lerp(c, H("D8D0C0"), .5f), Mathf.Clamp01(Mathf.PerlinNoise(lu * 5 + i, lv * 5) * 1.3f - .75f));
                c.a = 1;
                return c;
            });
        }

        // ---------- Entrance screen: the arena mask on a stage-wide LED wall ----------

        public static Texture2D EntranceScreen()
        {
            TextureKit.Stamp name = TextureKit.TextStamp("GANGFIGHT", 6, 1);
            Color deep = H("120A24"), pink = H("FF4F9A"), gold = H("FFC23C"), cyan = H("3CE0FF");
            return AzoteaKit.Poster("coliseo-pantalla", 512, 256, (u, v) =>
            {
                Vector2 p = new((u - .5f) * 2 * 2, (v - .58f) * 2);
                float ring = Mathf.Abs(p.magnitude - .62f);
                Color c = Color.Lerp(deep, H("2A0E3C"), v);
                float rays = Mathf.Repeat(Mathf.Atan2(p.y, p.x) / (Mathf.PI * 2) * 20 + v * .3f, 1) < .5f ? 1 : 0;
                c = Color.Lerp(c, H("3A1450"), rays * Mathf.Clamp01(1.4f - p.magnitude * .7f));
                c = Color.Lerp(c, gold, Mathf.Clamp01(1 - ring * 30));
                AzoteaKit.MaskShape(p / .52f, out float mask, out float holes, out float trim);
                c = Color.Lerp(c, pink, mask);
                c = Color.Lerp(c, cyan, trim);
                c = Color.Lerp(c, deep, holes * mask);
                c = Color.Lerp(c, Color.white, name.Sample(u, v, Fit(name, .5f, .14f, .56f, 2)));
                // LED pixel grid.
                float gx = Mathf.Repeat(u * 512 / 3, 1), gy = Mathf.Repeat(v * 256 / 3, 1);
                float grid = gx < .2f || gy < .2f ? .55f : 1;
                c *= grid;
                c.a = 1;
                return c;
            });
        }
    }
}
