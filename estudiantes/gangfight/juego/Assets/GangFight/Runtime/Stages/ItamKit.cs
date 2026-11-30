using System.Collections.Generic;
using UnityEngine;

namespace GangFight
{
    // Materials and pieces for Plaza Roja at ITAM (Río Hondo campus): wet clay pavers with granite bands, the
    // honey travertine of the portal, the river-stone oval, red and ochre facades with white casements, cast-iron
    // lanterns with banners, green market umbrellas and the event stage. Colors were sampled from photos of the
    // plaza (red walls around #8E2E2C, ochre #D2A24C, travertine #A8946B–#C29E83, ITAM green #006851).
    internal static class ItamKit
    {
        public static readonly Color Red = Visuals.Hex("B5564E"), Ochre = Visuals.Hex("DDB96C"), Green = Visuals.Hex("006851"),
            Cream = Visuals.Hex("D8CDB6"), Trim = Visuals.Hex("C9BFAE"), Iron = Visuals.Hex("17171A");

        // Colors used inside texture recipes, parsed once: parsing per texel would cost seconds.
        private static readonly Color XA2492F = Visuals.Hex("A2492F"), XB8603C = Visuals.Hex("B8603C"), X7A3324 = Visuals.Hex("7A3324"),
            X5E574D = Visuals.Hex("5E574D"), X3F4A30 = Visuals.Hex("3F4A30"), XB77F42 = Visuals.Hex("B77F42"), XD8A65E = Visuals.Hex("D8A65E"),
            X9A6232 = Visuals.Hex("9A6232"), XE6C68E = Visuals.Hex("E6C68E"), X8C7658 = Visuals.Hex("8C7658"), X67686E = Visuals.Hex("67686E"),
            X7A7A7E = Visuals.Hex("7A7A7E"), X2F2F33 = Visuals.Hex("2F2F33"), X8A8478 = Visuals.Hex("8A8478"), X232326 = Visuals.Hex("232326");

        private static Color Mix(Color a, Color b, float t) => Color.LerpUnclamped(a, b, Mathf.Clamp01(t));
        private static Color Shade(Color c, float k) => new(c.r * k, c.g * k, c.b * k, 1);

        // ---------- Surfaces ----------

        // Clay pavers in running bond after the rain: every brick its own shade of terracotta, a few burnt darker, worn
        // rounded edges, sandy joints with a little moss, everything darker and glossy, puddles that flatten into
        // mirrors and dirt gathered in the low spots. The broad shapes are precomputed at low resolution.
        public static Surface WetPavers(int seed = 5) => Once($"itam-adoquin-{seed}", key =>
        {
            var puddles = new Field(128, 128, (u, v) => Surfaces.Fbm(u, v, 3, seed + 7, 4) * .85f + Surfaces.Fbm(u, v, 9, seed + 8, 3) * .15f);
            var grime = new Field(128, 128, (u, v) => Surfaces.Fbm(u, v, 12, seed + 9, 4));
            var mottle = new Field(512, 512, (u, v) => Surfaces.Fbm(u, v, 160, seed + 4, 1));
            return Surfaces.Bake(key, 1024, 4.8f, (float u, float v, ref Texel t) =>
            {
                float x = u * 4.8f, y = v * 4.8f;
                const float L = .24f, H = .12f;
                int row = Mathf.FloorToInt(y / H);
                float shifted = x + (row & 1) * L * .5f;
                int col = Mathf.FloorToInt(shifted / L);
                float lx = shifted - col * L, ly = y - row * H;
                float edge = Mathf.Min(Mathf.Min(lx, L - lx), Mathf.Min(ly, H - ly));
                uint id = Surfaces.HashBits(col % 20, row, seed);
                float tone = (id & 255) / 255f, burnt = ((id >> 8) & 255) / 255f;
                Color c = Mix(XA2492F, XB8603C, tone);
                c = Mix(c, X7A3324, burnt > .82f ? .7f : burnt < .1f ? .35f : 0);
                float speck = Surfaces.Hash(Mathf.FloorToInt(u * 1024), Mathf.FloorToInt(v * 1024), seed + 3);
                float spots = mottle[u, v];
                c = Shade(c, .9f + spots * .16f + (speck - .5f) * .05f);
                float inside = Surfaces.Smooth(.003f, .011f, edge);
                float dirt = grime[u, v];
                Color joint = Mix(X5E574D, X3F4A30, Surfaces.Smooth(.55f, .75f, dirt));
                c = Mix(joint, Shade(c, .86f + inside * .14f), Surfaces.Smooth(.002f, .005f, edge));
                float height = Mathf.Sqrt(inside) * .006f + spots * .0006f + (((id >> 16) & 255) / 255f - .5f) * .0012f;
                float smooth = Mathf.Lerp(.36f, .58f, inside);
                float puddle = Surfaces.Smooth(.6f, .68f, puddles[u, v]);
                c = Shade(c, .74f - Surfaces.Smooth(.6f, .8f, dirt) * .1f);
                c = Mix(c, Shade(c, .72f), puddle);
                t.Color = c;
                t.Height = Mathf.Lerp(height, .0045f, puddle);
                t.Smoothness = Mathf.Lerp(smooth, .97f, puddle);
            });
        });

        // River stones (piedra bola) bedded in grey mortar for the circle in front of the portal: rounded, egg-shaped
        // pebbles of grey, slate, buff and the odd rusty one, packed close, their domed tops polished by feet and
        // shining wet, the mortar sunk between them.
        public static Surface Cobbles(int seed = 11) => Surfaces.Bake($"itam-piedra-bola-{seed}", 512, 1.6f, (float u, float v, ref Texel t) =>
        {
            Surfaces.Cells(u, v, 15, 15, seed, out float f1, out float f2, out uint id, out Vector2 offset);
            float angle = (id >> 20 & 255) / 255f * Mathf.PI;
            float ca = Mathf.Cos(angle), sa = Mathf.Sin(angle);
            float ex = offset.x * ca + offset.y * sa, ey = offset.y * ca - offset.x * sa;
            float radius = .5f + (id >> 12 & 255) / 255f * .12f;
            float d = Mathf.Sqrt(ex * ex * .72f + ey * ey * 1.45f) / radius;
            float stone = Surfaces.Smooth(1.02f, .86f, d) * Surfaces.Smooth(.015f, .06f, f2 - f1);
            float dome = Mathf.Sqrt(Mathf.Max(0, 1 - d * d));
            float pick = (id & 255) / 255f;
            Color c = pick < .35f ? XPebbleGrey : pick < .55f ? XPebbleSlate : pick < .8f ? XPebbleBuff : pick < .95f ? XPebbleLight : XPebbleRust;
            c = Shade(c, .88f + ((id >> 8) & 255) / 255f * .2f + dome * .06f);
            float speck = Surfaces.Hash(Mathf.FloorToInt(u * 512), Mathf.FloorToInt(v * 512), seed + 1);
            c = Shade(c, .96f + speck * .08f);
            c = Mix(Shade(XMortar, .85f + speck * .2f), c, stone);
            c = Shade(c, .9f);
            t.Color = c;
            t.Height = stone * (.004f + dome * .01f) + speck * .0002f;
            t.Smoothness = Mathf.Lerp(.32f, .82f, stone * (.6f + dome * .4f));
        });

        private static readonly Color XPebbleGrey = Visuals.Hex("8E8B85"), XPebbleSlate = Visuals.Hex("5B5C60"), XPebbleBuff = Visuals.Hex("A89B84"),
            XPebbleLight = Visuals.Hex("C4BFB4"), XPebbleRust = Visuals.Hex("8C6E5C"), XMortar = Visuals.Hex("8A857C"),
            XIronDark = Visuals.Hex("141416"), XIronBar = Visuals.Hex("3A3A3C");

        // The cast iron grate of the trench drain along the foot of the steps: slots 2.5 cm apart across the drain,
        // a cross bar every 12.5 cm, the slots dark with water and silt.
        public static Surface Grate(int seed = 29) => Surfaces.Bake($"itam-rejilla-{seed}", 256, .5f, (float u, float v, ref Texel t) =>
        {
            float slot = Mathf.Repeat(u * 20, 1);
            float bar = Surfaces.Smooth(.26f, .34f, Mathf.Abs(slot - .5f));
            float across = Mathf.Repeat(v * 4, 1);
            bar = Mathf.Max(bar, Surfaces.Smooth(.4f, .45f, Mathf.Abs(across - .5f)));
            t.Color = Mix(XIronDark, XIronBar, bar);
            t.Height = bar * .006f;
            t.Smoothness = Mathf.Lerp(.25f, .55f, bar);
            t.Metallic = bar * .6f;
        }, metal: true);

        // Golden travertine as on the portal, without joints: every slab is cut from its own patch of it. Honey-orange
        // stone clouded with darker rust and lighter cream, faint horizontal bedding, open pores drawn out along the
        // bedding, and the grey-brown runs that rain leaves down the face. The broad shapes are precomputed at low
        // resolution so the bake stays cheap.
        public static Surface TravertineStone(int seed = 13) => Once($"itam-travertino-losa-{seed}", key =>
        {
            var clouds = new Field(128, 128, (u, v) => Surfaces.Fbm(u, v, 3, seed, 5));
            var rust = new Field(128, 128, (u, v) => Surfaces.Fbm(u, v, 5, 4, seed + 1, 4));
            var bedding = new Field(16, 512, (u, v) => Surfaces.Fbm(u, v, 1, 36, seed + 2, 4));
            var runs = new Field(512, 16, (u, v) => Surfaces.Fbm(u, v, 30, 1, seed + 3, 3));
            var porous = new Field(16, 256, (u, v) => Surfaces.Fbm(u, v, 1, 14, seed + 6, 3));
            return Surfaces.Bake(key, 1024, 4f, (float u, float v, ref Texel t) =>
            {
                float cloud = clouds[u, v], blotch = rust[u, v], band = bedding[u, v], run = runs[u, v];
                Color c = Mix(XB77F42, XD8A65E, Surfaces.Smooth(.25f, .75f, cloud));
                c = Mix(c, X9A6232, Surfaces.Smooth(.52f, .74f, blotch) * .6f);
                c = Mix(c, XE6C68E, Surfaces.Smooth(.62f, .82f, cloud) * Surfaces.Smooth(.5f, .3f, blotch) * .45f);
                c = Shade(c, .94f + (band - .5f) * .14f);
                c = Mix(c, X8C7658, Surfaces.Smooth(.6f, .8f, run) * Surfaces.Smooth(.3f, .6f, cloud) * .22f);
                // Open pores, a few here and there and many in the porous layers of the bedding: flat lenses up to
                // a centimetre long, on a jittered grid of 24 by 8 mm cells so they never overlap.
                float layer = Surfaces.Smooth(.55f, .75f, porous[u, v]);
                int x = Mathf.FloorToInt(u * 166), y = Mathf.FloorToInt(v * 500);
                uint h = Surfaces.HashBits(x, y, seed + 4);
                float pore = 0;
                if ((h & 255) < 4 + layer * 46)
                {
                    float cx = u * 166 - x - .3f - (h >> 8 & 255) / 255f * .4f, cy = v * 500 - y - .3f - (h >> 16 & 255) / 255f * .4f;
                    float r = .1f + (h >> 24) / 255f * .25f;
                    pore = 1 - Surfaces.Smooth(r * .4f, r, Mathf.Sqrt(cx * cx + cy * cy * 6f));
                }
                float grain = Surfaces.Hash(Mathf.FloorToInt(u * 1024), Mathf.FloorToInt(v * 1024), seed + 5);
                c = Shade(c, .985f + grain * .03f);
                c = Mix(c, Shade(c, .58f), pore * .6f);
                t.Color = c;
                t.Height = cloud * .0006f + band * .0005f - pore * .0025f + grain * .00005f;
                t.Smoothness = .3f + run * .06f - pore * .18f;
            });
        });

        // The pale grey cantera of the plinths, sills and window surrounds: fine-grained, softly clouded, a little
        // darker where splashes and grime gather.
        public static Surface Cantera(int seed = 23) => Once($"itam-cantera-{seed}", key =>
        {
            var clouds = new Field(128, 128, (u, v) => Surfaces.Fbm(u, v, 4, seed, 4));
            return Surfaces.Bake(key, 512, 2f, (float u, float v, ref Texel t) =>
            {
                float cloud = clouds[u, v];
                float grain = Surfaces.Hash(Mathf.FloorToInt(u * 512), Mathf.FloorToInt(v * 512), seed + 1);
                float speck = grain > .96f ? 1 : 0;
                float tone = .9f + (cloud - .5f) * .12f + (grain - .5f) * .05f - speck * .18f;
                t.Color = new Color(tone, tone * .985f, tone * .96f, 1);
                t.Height = cloud * .0008f + grain * .0002f;
                t.Smoothness = .2f + cloud * .08f;
            });
        });

        // Bakes whose precomputed fields should only be built the first time.
        private static readonly Dictionary<string, Surface> once = new();

        private static Surface Once(string key, System.Func<string, Surface> make)
        {
            if (once.TryGetValue(key, out Surface surface) && surface.Albedo)
                return surface;
            return once[key] = make(key);
        }

        // Satin brushed aluminum for the portal letters: pale grey, fine horizontal brushing, a faint haze of oxide.
        public static Surface Brushed(int seed = 71) => Surfaces.Bake($"itam-aluminio-{seed}", 256, .5f, (float u, float v, ref Texel t) =>
        {
            float brush = Surfaces.Fbm(u, v, 1, 96, seed, 2);
            float haze = Surfaces.Fbm(u, v, 3, seed + 1, 3);
            float tone = .86f + (brush - .5f) * .05f - (haze - .5f) * .04f;
            t.Color = new Color(tone, tone, tone * .985f, 1);
            t.Metallic = .4f;
            t.Smoothness = .48f + (brush - .5f) * .14f - haze * .06f;
            t.Height = brush * .00015f;
        }, metal: true);

        // A stone slab of the given size whose faces show their own patch of a jointless texture.
        public static Mesh Slab(Vector3 size, Vector2 offset, float metresPerTile)
        {
            Mesh source = MeshKit.RoundedBox(size, .004f, 1, metresPerTile);
            Mesh mesh = Object.Instantiate(source);
            mesh.name = source.name + "-losa";
            var uvs = new List<Vector2>();
            mesh.GetUVs(0, uvs);
            for (int i = 0; i < uvs.Count; i++)
                uvs[i] += offset;
            mesh.SetUVs(0, uvs);
            return mesh;
        }

        // A tileable field computed once at low resolution and read back with bilinear filtering: the broad shapes
        // of a texture cost a fraction of evaluating fractal noise at every texel.
        internal sealed class Field
        {
            private readonly int width, height;
            private readonly float[] values;

            public Field(int width, int height, System.Func<float, float, float> noise)
            {
                this.width = width;
                this.height = height;
                values = new float[width * height];
                System.Threading.Tasks.Parallel.For(0, height, y =>
                {
                    for (int x = 0; x < width; x++)
                        values[y * width + x] = noise((float)x / width, (float)y / height);
                });
            }

            public float this[float u, float v]
            {
                get
                {
                    float x = u * width, y = v * height;
                    int x0 = (int)System.Math.Floor(x), y0 = (int)System.Math.Floor(y);
                    float fx = x - x0, fy = y - y0;
                    x0 %= width;
                    y0 %= height;
                    if (x0 < 0)
                        x0 += width;
                    if (y0 < 0)
                        y0 += height;
                    int x1 = x0 + 1 == width ? 0 : x0 + 1, y1 = y0 + 1 == height ? 0 : y0 + 1;
                    float a = values[y0 * width + x0] + (values[y0 * width + x1] - values[y0 * width + x0]) * fx;
                    float b = values[y1 * width + x0] + (values[y1 * width + x1] - values[y1 * width + x0]) * fx;
                    return a + (b - a) * fy;
                }
            }
        }

        // Smooth painted stucco for the buildings: soft trowel clouds, fine sand and faint rain streaks, no bare patches.
        public static Surface Stucco(int seed = 21) => Surfaces.Bake($"itam-aplanado-{seed}", 512, 3f, (float u, float v, ref Texel t) =>
        {
            float trowel = Surfaces.Fbm(u, v, 5, seed, 5);
            float sand = Surfaces.Hash(Mathf.FloorToInt(u * 512), Mathf.FloorToInt(v * 512), seed + 1);
            float streak = Surfaces.Smooth(.6f, .9f, Surfaces.Fbm(u, v, 22, 2, seed + 2, 3));
            float tone = .94f + (trowel - .5f) * .1f + (sand - .5f) * .03f - streak * .07f;
            t.Color = new Color(tone, tone, tone, 1);
            t.Height = trowel * .0025f + sand * .0003f;
            t.Smoothness = .2f + streak * .08f;
        });

        // Painted plywood decking of the event stage: sheet seams, scuffs, footprints and bits of spike tape.
        public static Surface StageDeck(int seed = 17) => Surfaces.Bake($"itam-templete-{seed}", 512, 4.88f, (float u, float v, ref Texel t) =>
        {
            float x = u * 4.88f, y = v * 4.88f;
            float sx = Mathf.Repeat(x, 1.22f), sy = Mathf.Repeat(y, 2.44f);
            float seam = Mathf.Min(Mathf.Min(sx, 1.22f - sx), Mathf.Min(sy, 2.44f - sy));
            float grain = Surfaces.Fbm(u, v, 3, 90, seed, 3);
            float scuff = Surfaces.Smooth(.55f, .8f, Surfaces.Fbm(u, v, 14, seed + 1, 4));
            float scratches = Surfaces.Smooth(.82f, .95f, Surfaces.Fbm(u, v, 64, 4, seed + 2, 2));
            Color c = Shade(X67686E, .92f + grain * .1f);
            c = Mix(c, X7A7A7E, scuff * .35f + scratches * .4f);
            c = Mix(c, X2F2F33, Surfaces.Smooth(.6f, .85f, Surfaces.Fbm(u, v, 6, seed + 3, 4)) * .3f);
            // Boot prints and dust trodden into the paint.
            float prints = Surfaces.Smooth(.7f, .9f, Surfaces.Fbm(u, v, 40, seed + 4, 3)) * Surfaces.Smooth(.4f, .7f, Surfaces.Fbm(u, v, 4, seed + 5, 3));
            c = Mix(c, X8A8478, prints * .25f);
            float open = Surfaces.Smooth(.002f, .005f, seam);
            c = Mix(X232326, c, open);
            t.Color = c;
            t.Height = open * .002f + grain * .0004f - scratches * .0002f;
            t.Smoothness = .32f + scuff * .1f - prints * .08f;
        });

        // Pleated stage skirt in ITAM green.
        public static Surface Skirt(int seed = 19) => Surfaces.Bake($"itam-faldon-{seed}", 512, 1.2f, (float u, float v, ref Texel t) =>
        {
            float pleat = Mathf.Sin(u * Mathf.PI * 2 * 10);
            float soft = Surfaces.Fbm(u, v, 4, seed, 3);
            Color c = Shade(Green, .82f + pleat * .1f + soft * .1f);
            t.Color = c;
            t.Height = pleat * .006f + soft * .002f;
            t.Smoothness = .18f;
        });

        // ---------- Banners and lettering ----------

        // A lamppost banner of the plaza's anniversary series, laid out like the real ones: white cloth, the years in big
        // light figures (an old-style 5 drops below the line), AÑOS tucked under the first figure, the program in two
        // lines of capitals, the ITAM logo near the foot, all in navy, over a dark green hem.
        public static Texture2D Banner(string number, string line1, string line2)
        {
            const int width = 384, height = 512;
            const float aspect = (float)width / height;
            var pixels = new Color[width * height];
            TextureKit.Stamp anos = TextureKit.TextStamp("AÑOS", 4, 0);
            TextureKit.Stamp first = TextureKit.TextStamp(line1, 4, 0);
            TextureKit.Stamp second = line2 == null ? null : TextureKit.TextStamp(line2, 3, 0);
            Rect anosArea = Place(anos, .195f, .6f, .15f, .05f, aspect);
            Rect firstArea = Place(first, .195f, .47f, .36f, .07f, aspect);
            Rect secondArea = second == null ? default : Place(second, .195f, .385f, .36f, .035f, aspect);
            const float em = .2f, baseline = .68f;
            float logoHeight = .052f, logoWidth = logoHeight * WordmarkWidth;
            var logoArea = new Rect(aspect / 2 - logoWidth / 2, .125f, logoWidth, logoHeight);
            float pixel = 1f / height;
            System.Threading.Tasks.Parallel.For(0, height, y =>
            {
                for (int x = 0; x < width; x++)
                {
                    float u = (x + .5f) / width, v = (y + .5f) / height, X = u * aspect;
                    float a = Mathf.Clamp01(.5f - FiguresDistance(number, new Vector2((X - .195f) / (em * 1.35f), (v - baseline) / em)) * em / pixel);
                    a = Mathf.Max(a, anos.Sample(u, v, anosArea));
                    a = Mathf.Max(a, first.Sample(u, v, firstArea));
                    if (second != null)
                        a = Mathf.Max(a, second.Sample(u, v, secondArea));
                    a = Mathf.Max(a, WordmarkCoverage(X, v, logoArea, pixel));
                    float fold = Mathf.Sin(u * Mathf.PI) * .05f + .95f;
                    Color c = Mix(XBannerPaper, XBannerInk, a);
                    if (v < .055f)
                        c = XBannerHem;
                    pixels[y * width + x] = Shade(c, fold);
                }
            });
            var texture = new Texture2D(width, height, TextureFormat.RGBA32, true) { wrapMode = TextureWrapMode.Clamp, anisoLevel = 4, name = "Estandarte ITAM" };
            texture.SetPixels(pixels);
            texture.Apply(true, true);
            return texture;
        }

        private static readonly Color XBannerPaper = Visuals.Hex("F1F1ED"), XBannerInk = Visuals.Hex("1D2537"), XBannerHem = Visuals.Hex("1F4C3C");

        // Where a line of pixel text sits on a banner: left edge at x (in banner heights from the left), its middle at
        // height y, as wide as fits in maxWidth and maxHeight. Returns the area in UV.
        private static Rect Place(TextureKit.Stamp stamp, float x, float y, float maxWidth, float maxHeight, float aspect)
        {
            float ratio = (float)stamp.Width / stamp.Height;
            float h = Mathf.Min(maxHeight, maxWidth / ratio), w = h * ratio;
            return new Rect(x / aspect, y - h / 2, w / aspect, h);
        }

        // ---------- Display figures ----------

        // The banners' big numbers, drawn as strokes in a unit em (cap height 1, baseline 0): light main strokes, finer
        // hairlines on the curves, and a 5 whose bowl drops below the line as on the plaza's banners.
        private readonly struct Stroke
        {
            public readonly Vector2 A, B;
            public readonly float Radius, From, Span, Width;

            public Stroke(Vector2 a, Vector2 b, float radius, float from, float span, float width)
            {
                A = a;
                B = b;
                Radius = radius;
                From = from;
                Span = span;
                Width = width;
            }

            public float Distance(Vector2 p)
            {
                if (Radius <= 0)
                {
                    Vector2 e = B - A, w = p - A;
                    float t = Mathf.Clamp01(Vector2.Dot(w, e) / Vector2.Dot(e, e));
                    return (w - e * t).magnitude - Width / 2;
                }
                Vector2 d = p - A;
                float angle = Mathf.Repeat(Mathf.Atan2(d.y, d.x) - From, Mathf.PI * 2);
                if (angle <= Span)
                    return Mathf.Abs(d.magnitude - Radius) - Width / 2;
                Vector2 start = A + new Vector2(Mathf.Cos(From), Mathf.Sin(From)) * Radius;
                Vector2 end = A + new Vector2(Mathf.Cos(From + Span), Mathf.Sin(From + Span)) * Radius;
                return Mathf.Min((p - start).magnitude, (p - end).magnitude) - Width / 2;
            }
        }

        private static Stroke Line(float ax, float ay, float bx, float by, float width) => new(new Vector2(ax, ay), new Vector2(bx, by), 0, 0, 0, width);

        // An arc counter-clockwise from one angle to another, in degrees.
        private static Stroke Arc(float cx, float cy, float radius, float from, float to, float width) =>
            new(new Vector2(cx, cy), default, radius, from * Mathf.Deg2Rad, Mathf.Repeat(to - from, 360.001f) * Mathf.Deg2Rad, width);

        private const float Stem = .13f, Hairline = .07f;
        private static readonly Dictionary<char, (float advance, Stroke[] strokes)> Figures = new()
        {
            ['0'] = (.66f, new[] { Line(.07f, .27f, .07f, .73f, Stem), Line(.57f, .27f, .57f, .73f, Stem), Arc(.32f, .73f, .25f, 0, 180, Hairline), Arc(.32f, .27f, .25f, 180, 360, Hairline) }),
            ['1'] = (.45f, new[] { Line(.26f, 0, .26f, 1, Stem), Line(.26f, 1, .08f, .86f, Hairline) }),
            ['2'] = (.62f, new[] { Arc(.3f, .72f, .26f, -38, 168, Hairline * 1.3f), Line(.505f, .56f, .04f, .035f, Stem), Line(.03f, .035f, .6f, .035f, Stem * .9f) }),
            ['3'] = (.6f, new[] { Arc(.29f, .75f, .22f, -90, 150, Hairline), Arc(.3f, .27f, .27f, -150, 90, Stem) }),
            ['4'] = (.64f, new[] { Line(.46f, 1, .02f, .3f, Hairline), Line(.02f, .3f, .62f, .3f, Hairline * 1.4f), Line(.46f, 1, .46f, 0, Stem) }),
            ['5'] = (.64f, new[] { Line(.18f, .97f, .6f, .97f, Stem * .9f), Line(.18f, .97f, .13f, .36f, Hairline), Arc(.33f, 0, .4f, -150, 122, Stem) }),
            ['6'] = (.62f, new[] { Arc(.32f, .3f, .28f, 0, 360, Stem), Line(.5f, .97f, .1f, .36f, Hairline * 1.3f) }),
            ['7'] = (.58f, new[] { Line(.04f, .965f, .56f, .965f, Stem * .9f), Line(.56f, .965f, .2f, 0, Hairline * 1.6f) }),
            ['8'] = (.62f, new[] { Arc(.31f, .76f, .2f, 0, 360, Hairline * 1.2f), Arc(.31f, .27f, .26f, 0, 360, Stem) }),
            ['9'] = (.62f, new[] { Arc(.31f, .7f, .27f, 0, 360, Stem), Line(.56f, .62f, .16f, 0, Hairline * 1.3f) })
        };

        // Signed distance to a number set in the display figures, in em, origin at the left of its baseline.
        private static float FiguresDistance(string text, Vector2 p)
        {
            float best = float.MaxValue, x = 0;
            foreach (char ch in text)
            {
                if (!Figures.TryGetValue(ch, out var figure))
                {
                    x += .4f;
                    continue;
                }
                Vector2 q = p - new Vector2(x, 0);
                if (q.x > -.5f && q.x < figure.advance + .5f)
                    foreach (Stroke stroke in figure.strokes)
                        best = Mathf.Min(best, stroke.Distance(q));
                x += figure.advance + .06f;
            }
            return best;
        }

        // A band with the ITAM wordmark: alone and repeated (umbrella valances) or followed by text (the stage banner).
        public static Texture2D WordmarkStrip(Color paper, Color ink, int repeats, string text = null)
        {
            TextureKit.Stamp stamp = text == null ? null : TextureKit.TextStamp(text, 8, 1);
            float textWidth = stamp == null ? 0 : (float)stamp.Width / stamp.Height * .62f;
            float unit = WordmarkWidth * .62f + .5f + textWidth;
            int height = 64, width = Mathf.CeilToInt(unit * repeats * height);
            var pixels = new Color[width * height];
            float aspect = (float)width / height;
            for (int y = 0; y < height; y++)
                for (int x = 0; x < width; x++)
                {
                    float u = (x + .5f) / width * aspect, v = (y + .5f) / height;
                    float cell = Mathf.Repeat(u, aspect / repeats);
                    float a = WordmarkCoverage(cell, v, new Rect(.25f, .19f, WordmarkWidth * .62f, .62f), 1f / height);
                    if (stamp != null)
                        a = Mathf.Max(a, stamp.Sample(cell / (aspect / repeats), v, new Rect((.25f + WordmarkWidth * .62f + .3f) / (aspect / repeats), .2f,
                            textWidth / (aspect / repeats), .6f)));
                    pixels[y * width + x] = Mix(paper, ink, a);
                }
            var texture = new Texture2D(width, height, TextureFormat.RGBA32, true) { wrapMode = TextureWrapMode.Clamp, anisoLevel = 4, name = "Logotipo ITAM" };
            texture.SetPixels(pixels);
            texture.Apply(true, true);
            return texture;
        }

        // The ITAM wordmark exactly as on the logo and on the portal: I, T, a and m all one cap height tall. Measured on
        // the logo that opens the campus tour (a cap height of 201 px): stems a quarter of the height wide, bars a fifth
        // thick; the T's long arm reaches over the a, whose bowl tucks under it with a slit open to the left and a
        // slot of a counter closed by the stem; the m's two counters open at the bottom. Rounded where the logo is: the
        // bowl on the left, the a's stem and the m's shoulders on the outside, small fillets in the inner corners.
        // Counter-clockwise outlines in cap heights, origin at the bottom-left of the I; the bowl reaches into the stem
        // so the two pieces of the a fuse.
        public const float WordmarkWidth = 3.265f;
        private const float Edge = .01f;
        private static Vector3 C(float x, float y, float radius = Edge) => new(x, y, radius);
        private static readonly Vector2[][] Glyphs =
        {
            Rounded(C(0, 0), C(.254f, 0), C(.254f, 1), C(0, 1)),
            Rounded(C(.677f, 0), C(.930f, 0), C(.930f, .787f, .017f), C(1.270f, .787f), C(1.270f, 1), C(.338f, 1), C(.338f, .787f),
                C(.677f, .787f, .017f)),
            Rounded(C(1.800f, 0, 0), C(2.055f, 0, .072f), C(2.055f, 1, .072f), C(1.354f, 1), C(1.354f, .787f), C(1.800f, .787f, .02f)),
            Rounded(C(1.125f, 0, .125f), C(1.86f, 0, 0), C(1.86f, .2195f, 0), C(1.378f, .2195f, .048f), C(1.378f, .4286f, .048f),
                C(1.86f, .4286f, 0), C(1.86f, .647f, 0), C(1.125f, .647f, .135f)),
            Rounded(C(2.155f, 0), C(2.409f, 0), C(2.409f, .782f, .028f), C(2.587f, .782f, .028f), C(2.587f, 0), C(2.841f, 0),
                C(2.841f, .782f, .028f), C(3.011f, .782f, .028f), C(3.011f, 0), C(3.265f, 0), C(3.265f, 1, .07f), C(2.155f, 1, .07f))
        };
        private static readonly Rect[] GlyphBounds = System.Array.ConvertAll(Glyphs, Bounds);

        // A polygon with rounded right-angle corners from (x, y, radius) points in order; a radius of 0 keeps it sharp.
        private static Vector2[] Rounded(params Vector3[] corners)
        {
            var points = new List<Vector2>();
            int n = corners.Length;
            for (int i = 0; i < n; i++)
            {
                Vector2 p = corners[i];
                Vector2 d1 = ((Vector2)corners[(i + n - 1) % n] - p).normalized, d2 = ((Vector2)corners[(i + 1) % n] - p).normalized;
                float r = corners[i].z;
                if (r <= 0)
                {
                    points.Add(p);
                    continue;
                }
                Vector2 center = p + (d1 + d2) * r;
                int steps = r > .05f ? 7 : 3;
                for (int s = 0; s <= steps; s++)
                {
                    float t = (float)s / steps * Mathf.PI * .5f;
                    points.Add(center - d2 * (r * Mathf.Cos(t)) - d1 * (r * Mathf.Sin(t)));
                }
            }
            return points.ToArray();
        }

        private static Rect Bounds(Vector2[] polygon)
        {
            Vector2 min = polygon[0], max = polygon[0];
            foreach (Vector2 p in polygon)
            {
                min = Vector2.Min(min, p);
                max = Vector2.Max(max, p);
            }
            return Rect.MinMaxRect(min.x, min.y, max.x, max.y);
        }

        // The wordmark in relief, origin at its bottom-left, its face toward -Z: letters of the given depth that reach
        // from the origin toward +Z into the wall, with a small chamfer round the face that catches the light.
        public static void Letters(Decor.Batch batch, Material material, Vector3 origin, float height, float depth)
        {
            for (int i = 0; i < Glyphs.Length; i++)
                batch.Add(LetterMesh(i, height, depth), material, origin, Quaternion.identity, Vector3.one);
        }

        public static float LettersWidth(float height) => height * WordmarkWidth;

        private static readonly Dictionary<string, Mesh> letterMeshes = new();

        private static Mesh LetterMesh(int glyph, float height, float depth)
        {
            string key = $"itam-letra-{glyph}-{height:F3}-{depth:F3}";
            if (letterMeshes.TryGetValue(key, out Mesh cached) && cached)
                return cached;
            Vector2[] outline = Glyphs[glyph];
            int n = outline.Length;
            float chamfer = Mathf.Min(depth * .25f, height * .01f);
            const float tile = .5f;
            var points = new Vector2[n];
            var inward = new Vector2[n];
            for (int i = 0; i < n; i++)
            {
                points[i] = outline[i] * height;
                Vector2 edge = (outline[(i + 1) % n] - outline[i]).normalized;
                inward[i] = new Vector2(-edge.y, edge.x);
            }
            var vertices = new List<Vector3>();
            var normals = new List<Vector3>();
            var uvs = new List<Vector2>();
            var triangles = new List<int>();
            // The face, inset by the chamfer: each corner moves along the miter of its two edges.
            var face = new Vector2[n];
            for (int i = 0; i < n; i++)
            {
                Vector2 a = inward[(i + n - 1) % n], b = inward[i];
                face[i] = points[i] + (a + b) / Mathf.Max(.2f, 1 + Vector2.Dot(a, b)) * chamfer;
                vertices.Add(new Vector3(face[i].x, face[i].y, 0));
                normals.Add(Vector3.back);
                uvs.Add(face[i] / tile);
            }
            List<int> cap = Triangulate(outline);
            for (int i = 0; i < cap.Count; i += 3)
                triangles.AddRange(new[] { cap[i], cap[i + 2], cap[i + 1] });
            float run = 0;
            for (int i = 0; i < n; i++)
            {
                int j = (i + 1) % n;
                Vector3 outward = -inward[i];
                float length = Vector2.Distance(points[i], points[j]);
                // Chamfer from the face out to the full outline.
                int start = vertices.Count;
                Vector3 bevel = new Vector3(outward.x, outward.y, -1).normalized;
                vertices.Add(new Vector3(points[i].x, points[i].y, chamfer));
                vertices.Add(new Vector3(face[i].x, face[i].y, 0));
                vertices.Add(new Vector3(points[j].x, points[j].y, chamfer));
                vertices.Add(new Vector3(face[j].x, face[j].y, 0));
                for (int k = 0; k < 4; k++)
                    normals.Add(bevel);
                uvs.Add(points[i] / tile);
                uvs.Add(face[i] / tile);
                uvs.Add(points[j] / tile);
                uvs.Add(face[j] / tile);
                triangles.AddRange(new[] { start, start + 1, start + 2, start + 1, start + 3, start + 2 });
                // Return down to the wall.
                start = vertices.Count;
                vertices.Add(new Vector3(points[i].x, points[i].y, chamfer));
                vertices.Add(new Vector3(points[j].x, points[j].y, chamfer));
                vertices.Add(new Vector3(points[i].x, points[i].y, depth));
                vertices.Add(new Vector3(points[j].x, points[j].y, depth));
                for (int k = 0; k < 4; k++)
                    normals.Add(outward);
                uvs.Add(new Vector2(run, 0) / tile);
                uvs.Add(new Vector2(run + length, 0) / tile);
                uvs.Add(new Vector2(run, depth) / tile);
                uvs.Add(new Vector2(run + length, depth) / tile);
                triangles.AddRange(new[] { start, start + 1, start + 2, start + 1, start + 3, start + 2 });
                run += length;
            }
            var mesh = new Mesh { name = key };
            mesh.SetVertices(vertices);
            mesh.SetNormals(normals);
            mesh.SetUVs(0, uvs);
            mesh.SetTriangles(triangles, 0);
            mesh.RecalculateBounds();
            mesh.RecalculateTangents();
            letterMeshes[key] = mesh;
            return mesh;
        }

        // Ear clipping for a simple counter-clockwise polygon: the triangles come out counter-clockwise.
        private static List<int> Triangulate(Vector2[] polygon)
        {
            var result = new List<int>();
            var indices = new List<int>();
            for (int i = 0; i < polygon.Length; i++)
                indices.Add(i);
            int guard = 0;
            while (indices.Count > 3 && guard++ < 10000)
            {
                bool clipped = false;
                for (int i = 0; i < indices.Count; i++)
                {
                    int i0 = indices[(i + indices.Count - 1) % indices.Count], i1 = indices[i], i2 = indices[(i + 1) % indices.Count];
                    Vector2 a = polygon[i0], b = polygon[i1], c = polygon[i2];
                    if ((b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x) <= 1e-9f)
                        continue;
                    bool inside = false;
                    foreach (int k in indices)
                    {
                        if (k == i0 || k == i1 || k == i2)
                            continue;
                        if (InTriangle(polygon[k], a, b, c))
                        {
                            inside = true;
                            break;
                        }
                    }
                    if (inside)
                        continue;
                    result.AddRange(new[] { i0, i1, i2 });
                    indices.RemoveAt(i);
                    clipped = true;
                    break;
                }
                if (!clipped)
                    break;
            }
            if (indices.Count == 3)
                result.AddRange(new[] { indices[0], indices[1], indices[2] });
            return result;
        }

        private static bool InTriangle(Vector2 p, Vector2 a, Vector2 b, Vector2 c)
        {
            float d1 = (p.x - b.x) * (a.y - b.y) - (a.x - b.x) * (p.y - b.y);
            float d2 = (p.x - c.x) * (b.y - c.y) - (b.x - c.x) * (p.y - c.y);
            float d3 = (p.x - a.x) * (c.y - a.y) - (c.x - a.x) * (p.y - a.y);
            bool negative = d1 < 0 || d2 < 0 || d3 < 0, positive = d1 > 0 || d2 > 0 || d3 > 0;
            return !(negative && positive);
        }

        // Signed distance to the wordmark in cap heights (negative inside), for drawing it on banners and umbrellas.
        public static float WordmarkDistance(Vector2 p)
        {
            float best = float.MaxValue;
            for (int g = 0; g < Glyphs.Length; g++)
            {
                Rect box = GlyphBounds[g];
                float dx = Mathf.Max(box.xMin - p.x, p.x - box.xMax, 0), dy = Mathf.Max(box.yMin - p.y, p.y - box.yMax, 0);
                if (dx * dx + dy * dy > best * best && best > 0)
                    continue;
                best = Mathf.Min(best, PolygonDistance(Glyphs[g], p));
            }
            return best;
        }

        private static float PolygonDistance(Vector2[] polygon, Vector2 p)
        {
            float nearest = float.MaxValue;
            bool inside = false;
            for (int i = 0, j = polygon.Length - 1; i < polygon.Length; j = i++)
            {
                Vector2 a = polygon[j], b = polygon[i], e = b - a, w = p - a;
                float t = Mathf.Clamp01(Vector2.Dot(w, e) / Vector2.Dot(e, e));
                nearest = Mathf.Min(nearest, (w - e * t).sqrMagnitude);
                if (a.y > p.y != b.y > p.y && p.x < a.x + (p.y - a.y) / (b.y - a.y) * e.x)
                    inside = !inside;
            }
            return inside ? -Mathf.Sqrt(nearest) : Mathf.Sqrt(nearest);
        }

        // Coverage of the wordmark placed in a UV rectangle (its height spans the rectangle's height).
        private static float WordmarkCoverage(float u, float v, Rect area, float pixel)
        {
            if (u < area.xMin || u > area.xMax || v < area.yMin || v > area.yMax)
                return 0;
            float scale = area.height;
            var p = new Vector2((u - area.xMin) / scale, (v - area.yMin) / scale);
            return Mathf.Clamp01(.5f - WordmarkDistance(p) * scale / pixel);
        }

        // ---------- Architecture ----------

        // A casement window on a wall face (local z = 0 is the wall, +z toward the viewer): a projecting stone-colored
        // surround and sill, glass, and a white multi-pane frame with glazing bars.
        public static void Window(Decor.Batch batch, Material surround, Material frame, Material glass, Vector3 center, Quaternion facing,
            float width, float height, int columns = 1)
        {
            const float band = .16f, proud = .07f;
            Vector3 P(float x, float y, float z) => center + facing * new Vector3(x, y, z);
            Mesh side = MeshKit.RoundedBox(new Vector3(band, height + band * 2, proud * 2), .012f, 2);
            batch.Add(side, surround, P(-(width + band) / 2, 0, proud), facing, Vector3.one);
            batch.Add(side, surround, P((width + band) / 2, 0, proud), facing, Vector3.one);
            batch.Add(MeshKit.RoundedBox(new Vector3(width + band * 2, band, proud * 2), .012f, 2), surround, P(0, (height + band) / 2, proud), facing, Vector3.one);
            batch.Add(MeshKit.RoundedBox(new Vector3(width + band * 2.6f, band * .7f, proud * 3.4f), .012f, 2), surround,
                P(0, -(height + band * .7f) / 2, proud * 1.7f), facing, Vector3.one);
            batch.Add(MeshKit.RoundedBox(new Vector3(width, height, .02f), .004f, 1), glass, P(0, 0, .012f), facing, Vector3.one, false);
            const float bar = .045f;
            Mesh vertical = MeshKit.RoundedBox(new Vector3(bar * 1.6f, height, .05f), .008f, 1);
            Mesh horizontal = MeshKit.RoundedBox(new Vector3(width, bar * 1.6f, .05f), .008f, 1);
            batch.Add(vertical, frame, P(-width / 2 + bar * .8f, 0, .03f), facing, Vector3.one, false);
            batch.Add(vertical, frame, P(width / 2 - bar * .8f, 0, .03f), facing, Vector3.one, false);
            batch.Add(horizontal, frame, P(0, height / 2 - bar * .8f, .03f), facing, Vector3.one, false);
            batch.Add(horizontal, frame, P(0, -height / 2 + bar * .8f, .03f), facing, Vector3.one, false);
            batch.Add(MeshKit.RoundedBox(new Vector3(bar * 1.3f, height, .045f), .006f, 1), frame, P(0, 0, .035f), facing, Vector3.one, false);
            Mesh pane = MeshKit.RoundedBox(new Vector3(width, bar, .035f), .006f, 1);
            for (int i = 1; i < 3; i++)
                batch.Add(pane, frame, P(0, -height / 2 + height * i / 3f, .035f), facing, Vector3.one, false);
            // Casements of two lights each: a slimmer glazing bar down the middle of each leaf.
            if (columns > 1)
            {
                Mesh muntin = MeshKit.RoundedBox(new Vector3(bar, height, .035f), .006f, 1);
                batch.Add(muntin, frame, P(-width / 4, 0, .035f), facing, Vector3.one, false);
                batch.Add(muntin, frame, P(width / 4, 0, .035f), facing, Vector3.one, false);
            }
        }

        // A cast-iron lamppost with a glass lantern and two arms carrying a vertical banner. Foot on the ground.
        public static void Lamppost(Decor.Batch batch, Material iron, Material lantern, Material banner, Vector3 foot, float yaw,
            out Vector3 lightPoint, out Transform bannerPivot, Transform parent)
        {
            Quaternion turn = Quaternion.Euler(0, yaw, 0);
            Vector3 P(float x, float y, float z) => foot + turn * new Vector3(x, y, z);
            Vector2[] baseProfile = MeshKit.SmoothProfile(new[]
            {
                new Vector2(0, .2f), new Vector2(.06f, .2f), new Vector2(.14f, .16f), new Vector2(.3f, .1f), new Vector2(.5f, .075f),
                new Vector2(.56f, .085f), new Vector2(.6f, .07f), new Vector2(.62f, 0)
            }, 3);
            batch.Add(MeshKit.Lathe("farol-base", baseProfile, 16), iron, foot, Quaternion.identity, Vector3.one);
            batch.Add(MeshKit.Cylinder(12, true, .72f), iron, P(0, 2.4f, 0), turn, new Vector3(.12f, 3.6f, .12f));
            foreach (float ring in new[] { 1.0f, 3.1f, 4.15f })
                batch.Add(MeshKit.Torus(.065f, .02f, 14, 6), iron, P(0, ring, 0), Quaternion.identity, Vector3.one);
            // Lantern, as on the plaza's posts: a frosted glass body flaring upward between six slim ribs, a wide shallow
            // bell cap with a finial, and a cup-shaped collar on the post.
            Vector3 head = P(0, 4.45f, 0);
            batch.Add(MeshKit.Cylinder(18, true, 1.73f), lantern, head + Vector3.up * .05f, Quaternion.identity, new Vector3(.22f, .4f, .22f), false);
            for (int i = 0; i < 6; i++)
            {
                Quaternion around = Quaternion.Euler(0, i * 60 + 30, 0);
                Vector3 low = head + around * new Vector3(.112f, -.15f, 0), high = head + around * new Vector3(.192f, .25f, 0);
                batch.Add(MeshKit.Cylinder(5), iron, (low + high) / 2, Quaternion.FromToRotation(Vector3.up, high - low), new Vector3(.018f, (high - low).magnitude, .018f));
            }
            batch.Add(MeshKit.Torus(.19f, .014f, 18, 5), iron, head + Vector3.up * .25f, Quaternion.identity, Vector3.one);
            batch.Add(MeshKit.Torus(.11f, .012f, 18, 5), iron, head + Vector3.down * .15f, Quaternion.identity, Vector3.one);
            Vector2[] cap = MeshKit.SmoothProfile(new[]
            {
                new Vector2(0, .2f), new Vector2(.06f, .18f), new Vector2(.12f, .13f), new Vector2(.2f, .07f), new Vector2(.27f, .02f), new Vector2(.28f, 0)
            }, 3);
            batch.Add(MeshKit.Lathe("farol-sombrero", cap, 20), iron, head + Vector3.up * .25f, Quaternion.identity, Vector3.one);
            Vector2[] collar = { new(0, .14f), new(.13f, .15f), new(.12f, .12f), new(.09f, .08f), new(.07f, .04f), new(.065f, 0) };
            batch.Add(MeshKit.Lathe("farol-copa", collar, 16), iron, head + Vector3.down * .3f, Quaternion.identity, Vector3.one);
            batch.Add(MeshKit.Sphere(8, 6), iron, head + Vector3.up * .48f, Quaternion.identity, Vector3.one * .055f);
            batch.Add(MeshKit.Cylinder(6, true, .2f), iron, head + Vector3.up * .55f, Quaternion.identity, new Vector3(.025f, .1f, .025f));
            lightPoint = head;
            // Banner arms toward the lamp's local +X; the banner hangs between them and sways on its own pivot.
            batch.Add(MeshKit.RoundedBox(new Vector3(.92f, .035f, .035f), .01f), iron, P(.46f, 3.05f, 0), turn, Vector3.one);
            batch.Add(MeshKit.RoundedBox(new Vector3(.92f, .035f, .035f), .01f), iron, P(.46f, 1.93f, 0), turn, Vector3.one);
            batch.Add(MeshKit.Sphere(8, 6), iron, P(.92f, 3.05f, 0), Quaternion.identity, Vector3.one * .06f);
            batch.Add(MeshKit.Sphere(8, 6), iron, P(.92f, 1.93f, 0), Quaternion.identity, Vector3.one * .05f);
            var pivot = new GameObject("Estandarte").transform;
            pivot.SetParent(parent, false);
            pivot.localPosition = P(.5f, 3.02f, 0);
            pivot.localRotation = Quaternion.identity;
            Visuals.Mesh("Lona", MeshKit.Quad(), pivot, new Vector3(0, -.55f, -.004f), Quaternion.identity, new Vector3(.78f, 1.08f, 1), banner, true);
            Visuals.Mesh("Lona", MeshKit.Quad(), pivot, new Vector3(0, -.55f, .004f), Quaternion.Euler(0, 180, 0), new Vector3(.78f, 1.08f, 1), banner, false);
            bannerPivot = pivot;
        }

        // A dark green market umbrella over a round table with red plastic chairs around it.
        public static void UmbrellaTable(Decor.Batch batch, Material canopy, Material valance, Material pole, Material table, Material plastic,
            Vector3 foot, float yaw, int chairs, int seed)
        {
            var random = new System.Random(seed);
            Quaternion turn = Quaternion.Euler(0, yaw, 0);
            // Table: a black mesh top on a pedestal.
            batch.Add(MeshKit.Cylinder(28), table, foot + Vector3.up * .73f, Quaternion.identity, new Vector3(.86f, .03f, .86f));
            batch.Add(MeshKit.Torus(.43f, .015f, 28, 6), table, foot + Vector3.up * .73f, Quaternion.identity, Vector3.one);
            batch.Add(MeshKit.Cylinder(10), table, foot + Vector3.up * .37f, Quaternion.identity, new Vector3(.07f, .72f, .07f));
            batch.Add(MeshKit.Cylinder(16, true, .6f), table, foot + Vector3.up * .03f, Quaternion.identity, new Vector3(.5f, .06f, .5f));
            // Umbrella through the table.
            batch.Add(MeshKit.Cylinder(8), pole, foot + Vector3.up * 1.25f, Quaternion.identity, new Vector3(.045f, 2.5f, .045f));
            Vector2[] cone = { new(0, 1.42f), new(.08f, 1.3f), new(.28f, .82f), new(.42f, .36f), new(.45f, .05f), new(.452f, 0) };
            batch.Add(MeshKit.Lathe("sombrilla", cone, 8), canopy, foot + Vector3.up * 2.08f, turn, new Vector3(1, 1, 1));
            batch.Add(MeshKit.Cylinder(8, false), valance, foot + Vector3.up * 2.0f, turn * Quaternion.Euler(0, 22.5f, 0),
                new Vector3(2.86f, .16f, 2.86f), false);
            batch.Add(MeshKit.Sphere(8, 6), pole, foot + Vector3.up * 2.53f, Quaternion.identity, Vector3.one * .08f);
            for (int i = 0; i < chairs; i++)
            {
                float a = yaw + i * 360f / chairs + (float)random.NextDouble() * 25;
                Vector3 at = foot + Quaternion.Euler(0, a, 0) * new Vector3(0, 0, .82f + (float)random.NextDouble() * .15f);
                Decor.PlasticChair(batch, plastic, at, a + 180 + (float)(random.NextDouble() - .5) * 30);
            }
        }

        // A square concrete planter with cream coping, filled with soil and clipped shrubs or ivy.
        public static void Planter(Decor.Batch batch, Material concrete, Material coping, Material soil, Material shrubs,
            Vector3 center, Vector2 size, int seed, float hedge = .55f)
        {
            const float wall = .14f, high = .48f;
            Vector3 c = center + Vector3.up * high / 2;
            batch.Add(MeshKit.RoundedBox(new Vector3(size.x, high, wall), .02f, 2, 1), concrete, c + new Vector3(0, 0, (size.y - wall) / 2), Quaternion.identity, Vector3.one);
            batch.Add(MeshKit.RoundedBox(new Vector3(size.x, high, wall), .02f, 2, 1), concrete, c - new Vector3(0, 0, (size.y - wall) / 2), Quaternion.identity, Vector3.one);
            batch.Add(MeshKit.RoundedBox(new Vector3(wall, high, size.y - wall * 2), .02f, 2, 1), concrete, c + new Vector3((size.x - wall) / 2, 0, 0), Quaternion.identity, Vector3.one);
            batch.Add(MeshKit.RoundedBox(new Vector3(wall, high, size.y - wall * 2), .02f, 2, 1), concrete, c - new Vector3((size.x - wall) / 2, 0, 0), Quaternion.identity, Vector3.one);
            Vector3 top = center + Vector3.up * (high + .03f);
            Mesh capX = MeshKit.RoundedBox(new Vector3(size.x + .06f, .06f, wall + .08f), .015f, 2, 1);
            Mesh capZ = MeshKit.RoundedBox(new Vector3(wall + .08f, .06f, size.y - wall * 2 + .02f), .015f, 2, 1);
            batch.Add(capX, coping, top + new Vector3(0, 0, (size.y - wall) / 2), Quaternion.identity, Vector3.one);
            batch.Add(capX, coping, top - new Vector3(0, 0, (size.y - wall) / 2), Quaternion.identity, Vector3.one);
            batch.Add(capZ, coping, top + new Vector3((size.x - wall) / 2, 0, 0), Quaternion.identity, Vector3.one);
            batch.Add(capZ, coping, top - new Vector3((size.x - wall) / 2, 0, 0), Quaternion.identity, Vector3.one);
            batch.Add(MeshKit.RoundedBox(new Vector3(size.x - wall * 2, .05f, size.y - wall * 2), .01f, 1, 1), soil, center + Vector3.up * (high - .08f),
                Quaternion.identity, Vector3.one, false);
            if (hedge > 0)
                Decor.Plants(batch, shrubs, center + Vector3.up * (high - .05f), new Vector2(size.x - .3f, size.y - .3f),
                    Mathf.RoundToInt(size.x * size.y * 2.2f), 1, hedge, seed);
        }

        // A Mexican ash (fresno) as they grow on the plaza: a tall, slender, slightly leaning trunk that forks high into
        // three or four long climbing limbs, each splitting again, with the foliage in loose, see-through clumps of small
        // compound leaves along the upper halves of the branches.
        public static void Ash(Decor.Batch batch, Material bark, Material leaves, Vector3 foot, float height, int seed)
        {
            var random = new System.Random(seed);
            float R() => (float)random.NextDouble();
            Vector3 lean = new((R() - .5f) * .9f, 0, (R() - .5f) * .9f);
            float fork = height * (.42f + R() * .1f);
            var trunk = new Vector3[7];
            for (int i = 0; i < trunk.Length; i++)
            {
                float k = (float)i / (trunk.Length - 1);
                trunk[i] = new Vector3(0, k * fork, 0) + lean * k * k + new Vector3(Mathf.Sin(k * 4 + seed) * .07f, 0, Mathf.Cos(k * 3 + seed) * .07f);
            }
            float radius = .11f + height * .005f;
            batch.Add(MeshKit.Tube($"fresno-{seed}", trunk, radius, 9, radius * .7f), bark, foot, Quaternion.identity, Vector3.one);
            Vector3 top = trunk[^1];
            int limbs = 3 + random.Next(2), clumps = 0;
            for (int i = 0; i < limbs; i++)
            {
                float yaw = i * 360f / limbs + R() * 40;
                Vector3 dir = (Quaternion.Euler(0, yaw, 0) * new Vector3(0, 1.6f + R() * .8f, .55f + R() * .3f).normalized + lean.normalized * .1f).normalized;
                float length = height * (.3f + R() * .12f);
                Vector3 start = top - Vector3.up * (R() * .4f);
                Vector3 bend = Quaternion.Euler(0, yaw, 0) * new Vector3(0, 0, .25f);
                Vector3 mid = start + dir * length * .5f + bend, end = start + dir * length + bend * .5f;
                batch.Add(MeshKit.Tube($"fresno-rama-{seed}-{i}", new[] { start, mid, end }, radius * .55f, 6, radius * .18f), bark, foot, Quaternion.identity,
                    Vector3.one);
                var tips = new List<Vector3> { end, Vector3.Lerp(mid, end, .5f) };
                int twigs = 2 + random.Next(2);
                for (int j = 0; j < twigs; j++)
                {
                    float along = .45f + R() * .4f;
                    Vector3 from = along < .5f ? Vector3.Lerp(start, mid, along * 2) : Vector3.Lerp(mid, end, along * 2 - 1);
                    Vector3 side = Quaternion.Euler(0, yaw + (j % 2 == 0 ? 55 : -55) + R() * 30, 0) * new Vector3(0, 1.1f, .9f).normalized;
                    Vector3 tip = from + side * height * (.1f + R() * .07f);
                    batch.Add(MeshKit.Tube($"fresno-ramilla-{seed}-{i}-{j}", new[] { from, Vector3.Lerp(from, tip, .5f) + Vector3.up * .15f, tip }, radius * .22f, 5,
                        radius * .08f), bark, foot, Quaternion.identity, Vector3.one);
                    tips.Add(tip);
                    tips.Add(Vector3.Lerp(from, tip, .55f));
                }
                foreach (Vector3 tip in tips)
                {
                    int variant = (seed + clumps++) % 6;
                    Mesh clump = MeshKit.Foliage($"fresno-hojas-{variant}", 960 + variant, 46, .85f, .8f, .34f, 1, .25f);
                    batch.Add(clump, leaves, foot + tip + Vector3.down * .25f, Quaternion.Euler(0, R() * 360, 0), Vector3.one * (.8f + R() * .45f), false);
                }
            }
        }

        // The shop behind the portal glass: a warm interior with lit shelves, a counter and the odd silhouette.
        public static Texture2D ShopWindow()
        {
            const int width = 512, height = 256;
            var pixels = new Color[width * height];
            for (int y = 0; y < height; y++)
                for (int x = 0; x < width; x++)
                {
                    float u = (x + .5f) / width, v = (y + .5f) / height;
                    float shelf = Mathf.Repeat(v * 5.5f, 1);
                    bool shelves = (u < .3f || u > .7f) && v > .3f;
                    float light = .18f + .12f * Mathf.Sin(u * Mathf.PI);
                    if (shelves)
                        light += shelf > .86f ? .9f : shelf < .5f ? .25f * Surfaces.Hash(Mathf.FloorToInt(u * 60), Mathf.FloorToInt(v * 5.5f), 3) : 0;
                    if (v < .3f && u > .35f && u < .65f)
                        light = .12f + (v > .27f ? .7f : 0);
                    float ceiling = v > .92f ? .8f * (Mathf.Repeat(u * 6, 1) < .5f ? 1 : .2f) : 0;
                    float figure = Mathf.Abs(u - .55f) < .03f && v < .55f && v > .05f ? 1 : Mathf.Abs(u - .4f) < .025f && v < .5f && v > .05f ? 1 : 0;
                    light = Mathf.Max(light, ceiling) * (1 - figure * .85f);
                    pixels[y * width + x] = new Color(light, light * .82f, light * .62f, 1);
                }
            var texture = new Texture2D(width, height, TextureFormat.RGBA32, true) { wrapMode = TextureWrapMode.Clamp, name = "Tienda ITAM" };
            texture.SetPixels(pixels);
            texture.Apply(true, true);
            return texture;
        }

        // ---------- Students ----------

        // Palette cells for the people on the plaza: clothes, denim, skin, hair, backpacks, gowns, phones.
        public static readonly Color[] StudentColors =
        {
            Visuals.Hex("F2F0EA"), Visuals.Hex("1F2430"), Visuals.Hex("006851"), Visuals.Hex("7E1F2A"), Visuals.Hex("C9B79A"), Visuals.Hex("2F5D8C"),
            Visuals.Hex("8A8F96"), Visuals.Hex("D8A23A"), Visuals.Hex("5B3A72"), Visuals.Hex("C84A3A"), Visuals.Hex("3E6B47"), Visuals.Hex("E7C9D6"),
            Visuals.Hex("2C3F66"), Visuals.Hex("3A4A66"), Visuals.Hex("1C1C22"), Visuals.Hex("4D5560"),
            Visuals.Hex("E3AE86"), Visuals.Hex("C68B5E"), Visuals.Hex("A56D47"), Visuals.Hex("8D5A3B"), Visuals.Hex("6B4630"),
            Visuals.Hex("17130F"), Visuals.Hex("3A2418"), Visuals.Hex("6E4A2A"), Visuals.Hex("B08A5A"),
            Visuals.Hex("16161A"), Visuals.Hex("0E0E11"), Visuals.Hex("3FAE78"), Visuals.Hex("63AE8C")
        };
        public const int Tops = 0, TopCount = 12, Denim = 12, DenimCount = 4, Skins = 16, SkinCount = 5, Hair = 21, HairCount = 4,
            Gown = 25, Phone = 26, Tassel = 27, Stole = 28;

        // One person on the plaza, merged into parts. pose: 0 watching, 1 filming with a phone up, 2 cheering, 3 graduate.
        public static void Student(List<MeshKit.Part> parts, System.Random random, Vector3 feet, Vector3 forward, int pose)
        {
            Quaternion facing = Quaternion.LookRotation(forward, Vector3.up);
            float scale = .92f + (float)random.NextDouble() * .16f;
            int top = pose == 3 ? Gown : Tops + random.Next(TopCount);
            int legs = Denim + random.Next(DenimCount);
            int skin = Skins + random.Next(SkinCount);
            int hair = Hair + random.Next(HairCount);
            float phase = (float)random.NextDouble() * 20, speed = 1.5f + (float)random.NextDouble() * 2.5f;
            float hop = pose == 2 ? .06f + (float)random.NextDouble() * .06f : .008f;
            var still = new Vector4(phase, speed, hop, 0);
            Matrix4x4 At(Vector3 local, Quaternion rotation, Vector3 size) =>
                Matrix4x4.TRS(feet + facing * (local * scale), facing * rotation, size * scale);
            Mesh capsule = MeshKit.Capsule(.5f, 1, 8, 2);
            Mesh sphere = MeshKit.Sphere(10, 8);
            if (pose == 3)
            {
                // A black gown that falls in a flared bell from the shoulders to the ankles, and the white collar.
                Vector2[] robe = { new(.02f, .29f), new(.3f, .27f), new(.7f, .23f), new(1.05f, .2f), new(1.24f, .19f), new(1.31f, .16f), new(1.37f, .09f), new(1.4f, 0) };
                parts.Add(new MeshKit.Part(MeshKit.Lathe("toga-itam", robe, 14), At(Vector3.zero, Quaternion.identity, new Vector3(1, 1, .8f)), Gown, still));
                parts.Add(new MeshKit.Part(MeshKit.RoundedBox(new Vector3(.1f, .1f, .02f), .01f), At(new Vector3(0, 1.3f, .135f), Quaternion.Euler(-12, 45, 0),
                    new Vector3(.8f, .8f, 1)), Tops, still));
            }
            else
            {
                for (int side = -1; side <= 1; side += 2)
                    parts.Add(new MeshKit.Part(capsule, At(new Vector3(side * .1f, .42f, 0), Quaternion.identity, new Vector3(.15f, .42f, .15f)), legs, still));
                parts.Add(new MeshKit.Part(capsule, At(new Vector3(0, 1.08f, 0), Quaternion.identity, new Vector3(.4f, .38f, .26f)), top, still));
                if (random.NextDouble() < .6)
                    parts.Add(new MeshKit.Part(MeshKit.RoundedBox(new Vector3(.3f, .38f, .16f), .06f), At(new Vector3(0, 1.1f, -.2f), Quaternion.identity, Vector3.one),
                        Tops + random.Next(TopCount), still));
            }
            parts.Add(new MeshKit.Part(sphere, At(new Vector3(0, 1.5f, 0), Quaternion.identity, new Vector3(.25f, .28f, .26f)), skin, still));
            parts.Add(new MeshKit.Part(sphere, At(new Vector3(0, 1.56f, -.03f), Quaternion.identity, new Vector3(.27f, .24f, .27f)), hair, still));
            for (int side = -1; side <= 1; side += 2)
                parts.Add(new MeshKit.Part(sphere, At(new Vector3(side * .052f, 1.515f, .112f), Quaternion.identity, Vector3.one * .03f), Phone, still));
            if (pose == 3)
            {
                // The ITAM green stole over the black gown, the mortarboard and its tassel.
                for (int side = -1; side <= 1; side += 2)
                    parts.Add(new MeshKit.Part(MeshKit.RoundedBox(new Vector3(.075f, .62f, .025f), .01f), At(new Vector3(side * .085f, 1.0f, .19f),
                        Quaternion.Euler(-9, 0, side * -4), Vector3.one), Stole, still));
                parts.Add(new MeshKit.Part(MeshKit.RoundedBox(new Vector3(.36f, .025f, .36f), .005f), At(new Vector3(0, 1.67f, 0), Quaternion.Euler(-6, 45, 0), Vector3.one), Gown, still));
                parts.Add(new MeshKit.Part(MeshKit.Cylinder(6), At(new Vector3(.14f, 1.6f, .1f), Quaternion.identity, new Vector3(.015f, .14f, .015f)), Tassel, still));
            }
            // Arms: down, one raised filming, or both up cheering; the shader swings raised arms.
            var arm = new Vector4(phase, speed, hop, pose == 2 ? 1 : 0);
            for (int side = -1; side <= 1; side += 2)
            {
                bool raised = pose == 2 || pose == 1 && side == 1;
                Quaternion tilt = raised ? Quaternion.Euler(pose == 1 ? -70 : -10, 0, side * (pose == 1 ? -10 : 150)) : Quaternion.Euler(0, 0, side * 8);
                Vector3 shoulder = new(side * .24f, 1.27f, 0);
                Vector3 hand = shoulder + tilt * new Vector3(0, -.55f, 0);
                if (pose == 3)
                    parts.Add(new MeshKit.Part(MeshKit.Cylinder(8, true, .5f), At((shoulder + hand) / 2 + tilt * new Vector3(0, .02f, 0), tilt * Quaternion.Euler(180, 0, 0),
                        new Vector3(.21f, .5f, .21f)), Gown, still));
                else
                    parts.Add(new MeshKit.Part(capsule, At((shoulder + hand) / 2, tilt, new Vector3(.1f, .26f, .1f)), top, raised ? arm : still));
                parts.Add(new MeshKit.Part(sphere, At(hand + tilt * new Vector3(0, -.03f, 0), Quaternion.identity, Vector3.one * .085f), skin, raised ? arm : still));
                if (raised && pose == 1)
                    parts.Add(new MeshKit.Part(MeshKit.RoundedBox(new Vector3(.08f, .15f, .015f), .01f), At(hand + new Vector3(0, .05f, .03f),
                        Quaternion.Euler(-20, 0, 0), Vector3.one), Phone, still));
            }
        }
    }
}
