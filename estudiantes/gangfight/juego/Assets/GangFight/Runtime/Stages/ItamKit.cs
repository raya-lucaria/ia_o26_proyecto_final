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
        public static readonly Color Red = Visuals.Hex("962F2F"), Ochre = Visuals.Hex("DDB96C"), Green = Visuals.Hex("006851"),
            Cream = Visuals.Hex("D8CDB6"), Trim = Visuals.Hex("C9BFAE"), Iron = Visuals.Hex("17171A");

        private static Color Mix(Color a, Color b, float t) => Color.LerpUnclamped(a, b, Mathf.Clamp01(t));
        private static Color Shade(Color c, float k) => new(c.r * k, c.g * k, c.b * k, 1);

        // ---------- Surfaces ----------

        // Clay pavers in running bond, fields framed by granite bands every 4.8 m, after the rain: darker,
        // glossy, with puddles that flatten into mirrors and dirt in the joints.
        public static Surface WetPavers(int seed = 5) => Surfaces.Bake($"itam-adoquin-{seed}", 1024, 4.8f, (float u, float v, ref Texel t) =>
        {
            float x = u * 4.8f, y = v * 4.8f;
            float edgeX = Mathf.Min(x, 4.8f - x), edgeY = Mathf.Min(y, 4.8f - y);
            float puddle = Surfaces.Smooth(.6f, .68f, Surfaces.Fbm(u, v, 3, seed + 7, 4) * .85f + Surfaces.Fbm(u, v, 9, seed + 8, 3) * .15f);
            float grime = Surfaces.Fbm(u, v, 12, seed + 9, 4);
            Color c;
            float height, smooth;
            if (edgeX < .12f || edgeY < .12f)
            {
                // Granite band: speckled grey slabs 0.24 × 0.48 m.
                bool across = edgeY < .12f && edgeX >= .12f;
                float along = across ? x : y;
                float slab = Mathf.Repeat(along, .48f);
                float gap = Mathf.Min(slab, .48f - slab);
                float side = Mathf.Min(edgeX < .12f ? .12f - edgeX : 1, edgeY < .12f ? .12f - edgeY : 1);
                float joint = Mathf.Min(gap, side);
                uint id = Surfaces.HashBits(Mathf.FloorToInt(along / .48f), across ? 1 : 2, seed);
                float speck = Surfaces.Hash(Mathf.FloorToInt(u * 1024), Mathf.FloorToInt(v * 1024), seed + 3);
                c = Shade(Visuals.Hex("8E8C87"), .9f + ((id & 255) / 255f) * .16f);
                c = Mix(c, Visuals.Hex("3E3C3A"), speck > .93f ? .6f : 0);
                c = Mix(c, Visuals.Hex("D9D5CC"), speck < .05f ? .5f : 0);
                float inside = Surfaces.Smooth(.002f, .006f, joint);
                c = Mix(Visuals.Hex("4A4640"), c, inside);
                height = inside * .002f + speck * .0003f;
                smooth = Mathf.Lerp(.3f, .5f, inside);
            }
            else
            {
                const float L = .24f, H = .12f;
                int row = Mathf.FloorToInt(y / H);
                float shifted = x + (row & 1) * L * .5f;
                int col = Mathf.FloorToInt(shifted / L);
                float lx = shifted - col * L, ly = y - row * H;
                float edge = Mathf.Min(Mathf.Min(lx, L - lx), Mathf.Min(ly, H - ly));
                uint id = Surfaces.HashBits(col, row, seed);
                float tone = (id & 255) / 255f, burnt = ((id >> 8) & 255) / 255f;
                c = Mix(Visuals.Hex("A2492F"), Visuals.Hex("B8603C"), tone);
                c = Mix(c, Visuals.Hex("7A3324"), burnt > .82f ? .7f : burnt < .1f ? .35f : 0);
                float mottle = Surfaces.Fbm(u * 1, v * 1, 160, seed + 4, 2);
                c = Shade(c, .9f + mottle * .2f);
                float inside = Surfaces.Smooth(.003f, .011f, edge);
                // Worn, rounded brick edges and sandy joints with a little moss.
                Color joint = Mix(Visuals.Hex("5E574D"), Visuals.Hex("3F4A30"), Surfaces.Smooth(.55f, .75f, grime));
                c = Mix(joint, Shade(c, .86f + inside * .14f), Surfaces.Smooth(.002f, .005f, edge));
                height = Mathf.Sqrt(inside) * .006f + mottle * .0006f + (((id >> 16) & 255) / 255f - .5f) * .0012f;
                smooth = Mathf.Lerp(.36f, .58f, inside);
            }
            // Rain darkens everything and dirt gathers in low spots; puddles turn into mirrors.
            c = Shade(c, .74f - Surfaces.Smooth(.6f, .8f, grime) * .1f);
            c = Mix(c, Shade(c, .72f), puddle);
            t.Color = c;
            t.Height = Mathf.Lerp(height, .0045f, puddle);
            t.Smoothness = Mathf.Lerp(smooth, .97f, puddle);
        });

        // Grey and slate river stones set in mortar, for the oval in front of the portal.
        public static Surface Cobbles(int seed = 11) => Surfaces.Bake($"itam-piedra-bola-{seed}", 512, 1.6f, (float u, float v, ref Texel t) =>
        {
            Surfaces.Cells(u, v, 14, 14, seed, out float f1, out float f2, out uint id, out _);
            float gap = f2 - f1;
            float stone = Surfaces.Smooth(.04f, .12f, gap);
            float tone = (id & 255) / 255f;
            Color c = Mix(Visuals.Hex("6F6C69"), Visuals.Hex("A7A29A"), tone);
            c = Mix(c, Visuals.Hex("57524E"), ((id >> 8) & 255) / 255f > .75f ? .6f : 0);
            c = Shade(c, .9f + Surfaces.Fbm(u, v, 64, seed + 1, 2) * .15f);
            c = Mix(Visuals.Hex("4C4842"), c, stone);
            c = Shade(c, .78f);
            t.Color = c;
            t.Height = Mathf.Sqrt(stone) * .012f;
            t.Smoothness = Mathf.Lerp(.35f, .78f, stone);
        });

        // Golden travertine in 1.2 × 1.0 m slabs, as on the portal: warm yellow stone clouded with grey-brown patches,
        // thin wandering veins, a few pores, slabs that differ slightly in tone and fine joints between them.
        public static Surface Travertine(int seed = 13) => Surfaces.Bake($"itam-travertino-{seed}", 1024, 3.6f, (float u, float v, ref Texel t) =>
        {
            float x = u * 3.6f, y = v * 3.6f;
            int col = Mathf.FloorToInt(x / 1.2f), row = Mathf.FloorToInt(y / 1.2f);
            float lx = x - col * 1.2f, ly = y - row * 1.2f;
            float joint = Mathf.Min(Mathf.Min(lx, 1.2f - lx), Mathf.Min(ly, 1.2f - ly));
            uint id = Surfaces.HashBits(col, row, seed);
            float tone = (id & 255) / 255f;
            Color c = Mix(Visuals.Hex("C2944E"), Visuals.Hex("E2BE7E"), tone);
            c = Mix(c, Visuals.Hex("B9A27C"), ((id >> 16) & 255) / 255f > .7f ? .35f : 0);
            // Clouds of grey-brown through the gold, different in every slab.
            float cloud = Surfaces.Fbm(u + ((id >> 8) & 255) / 255f * .3f, v, 6, seed + 5, 4);
            float patches = Surfaces.Smooth(.5f, .78f, Surfaces.Fbm(u, v, 4, seed + 6, 3));
            c = Mix(c, Visuals.Hex("9A8A70"), patches * .7f);
            c = Shade(c, .92f + cloud * .16f);
            // Thin wandering veins and the faintest bedding.
            float vein = 1 - Mathf.Abs(Surfaces.Fbm(u, v, 2, 7, seed + 1, 3) * 2 - 1);
            c = Mix(c, Visuals.Hex("9A8462"), Surfaces.Smooth(.965f, .995f, vein) * .16f);
            c = Mix(c, Visuals.Hex("EBD29E"), Surfaces.Smooth(.75f, .95f, cloud) * .2f);
            Surfaces.Cells(u, v, 110, 110, seed + 2, out float pf1, out _, out uint pid, out _);
            float pore = (pid & 255) / 255f > .8f ? 1 - Surfaces.Smooth(.05f, .2f, pf1) : 0;
            c = Mix(c, Visuals.Hex("7E6646"), pore * .5f);
            float inside = Surfaces.Smooth(.001f, .0028f, joint);
            c = Mix(Shade(c, .72f), c, inside);
            t.Color = c;
            t.Height = inside * .001f - pore * .0018f + cloud * .0005f - vein * .0002f;
            t.Smoothness = Mathf.Lerp(.28f, .46f, inside) * (1 - pore * .4f);
        });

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
            Color c = Shade(Visuals.Hex("67686E"), .92f + grain * .1f);
            c = Mix(c, Visuals.Hex("7A7A7E"), scuff * .35f + scratches * .4f);
            c = Mix(c, Visuals.Hex("2F2F33"), Surfaces.Smooth(.6f, .85f, Surfaces.Fbm(u, v, 6, seed + 3, 4)) * .3f);
            // Boot prints and dust trodden into the paint.
            float prints = Surfaces.Smooth(.7f, .9f, Surfaces.Fbm(u, v, 40, seed + 4, 3)) * Surfaces.Smooth(.4f, .7f, Surfaces.Fbm(u, v, 4, seed + 5, 3));
            c = Mix(c, Visuals.Hex("8A8478"), prints * .25f);
            float open = Surfaces.Smooth(.002f, .005f, seam);
            c = Mix(Visuals.Hex("232326"), c, open);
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

        // A vertical lamppost banner like the plaza's anniversary series: a big number, AÑOS, the program, ITAM.
        public static Texture2D Banner(string number, string line1, string line2)
        {
            const int width = 256, height = 512;
            var pixels = new Color[width * height];
            TextureKit.Stamp big = TextureKit.TextStamp(number, 12, 1);
            TextureKit.Stamp anos = TextureKit.TextStamp("AÑOS", 6, 1);
            TextureKit.Stamp first = TextureKit.TextStamp(line1, 4, 1);
            TextureKit.Stamp second = line2 == null ? null : TextureKit.TextStamp(line2, 4, 1);

            Color ink = Visuals.Hex("1E2A26"), paper = Visuals.Hex("F4F2EC");
            for (int y = 0; y < height; y++)
                for (int x = 0; x < width; x++)
                {
                    float u = (x + .5f) / width, v = (y + .5f) / height;
                    float a = big.Sample(u, v, Fit(big, .5f, .76f, .7f));
                    a = Mathf.Max(a, anos.Sample(u, v, Fit(anos, .5f, .6f, .42f)));
                    a = Mathf.Max(a, first.Sample(u, v, Fit(first, .5f, .45f, .86f)));
                    if (second != null)
                        a = Mathf.Max(a, second.Sample(u, v, Fit(second, .5f, .38f, .86f)));
                    float rule = Mathf.Abs(v - .52f) < .004f && Mathf.Abs(u - .5f) < .3f ? 1 : 0;
                    float logo = WordmarkCoverage(u * .5f, v, new Rect(.5f * .5f - .055f * WordmarkWidth / 2, .095f, .055f * WordmarkWidth, .055f), .5f / width);
                    float fold = Mathf.Sin(u * Mathf.PI) * .06f + .94f;
                    Color c = Mix(paper, ink, Mathf.Max(a, rule));
                    c = Mix(c, Green, logo);
                    pixels[y * width + x] = Shade(c, fold);
                }
            var texture = new Texture2D(width, height, TextureFormat.RGBA32, true) { wrapMode = TextureWrapMode.Clamp, anisoLevel = 4, name = "Estandarte ITAM" };
            texture.SetPixels(pixels);
            texture.Apply(true, true);
            return texture;
        }

        // Where a stamp sits on a banner: centered at (cx, cy) in UV, at most maxWidth wide.
        private static Rect Fit(TextureKit.Stamp stamp, float cx, float cy, float maxWidth)
        {
            float aspect = (float)stamp.Width / stamp.Height * (512f / 256f);
            float w = maxWidth, h = w / aspect;
            return new Rect(cx - w / 2, cy - h / 2, w, h);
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

        // The ITAM wordmark "ITam", measured from the logo: I and T at cap height, a and m at 80% of it, very heavy
        // strokes (a quarter of the height), the T's arm reaching over to the a, an a that is a solid block with a thin
        // slit open to the left under its top bar and a small slot for a counter, and an m with two counters open at
        // the bottom. Rectangles (x0, y0, x1, y1) in units of cap height, origin at the bottom-left.
        private static readonly Vector4[] Wordmark = BuildWordmark();
        public const float WordmarkWidth = 3.276f;

        private static Vector4[] BuildWordmark()
        {
            const float x = .8f, stroke = .245f;
            var bars = new List<Vector4> { new(0, 0, .26f, 1) };
            const float t = .336f;
            bars.Add(new Vector4(t, .79f, t + .76f, 1));
            bars.Add(new Vector4(t + .38f - .1275f, 0, t + .38f + .1275f, .8f));
            const float a = 1.106f, w = .84f;
            bars.Add(new Vector4(a, .73f * x, a + w, x));
            bars.Add(new Vector4(a + .71f * w, 0, a + w, .74f * x));
            bars.Add(new Vector4(a, 0, a + .3f * w, .63f * x));
            bars.Add(new Vector4(a + .28f * w, .5f * x, a + .72f * w, .63f * x));
            bars.Add(new Vector4(a + .28f * w, 0, a + .72f * w, .25f * x));
            const float m = 2.026f, mw = 1.25f;
            bars.Add(new Vector4(m, .73f * x, m + mw, x));
            bars.Add(new Vector4(m, 0, m + stroke, .74f * x));
            bars.Add(new Vector4(m + mw / 2 - stroke / 2, 0, m + mw / 2 + stroke / 2, .74f * x));
            bars.Add(new Vector4(m + mw - stroke, 0, m + mw, .74f * x));
            return bars.ToArray();
        }

        // The wordmark in relief, origin at its bottom-left, facing -Z toward the viewer: each stroke extends from the
        // origin toward +Z, into the wall.
        public static void Letters(Decor.Batch batch, Material material, Vector3 origin, float height, float depth)
        {
            foreach (Vector4 bar in Wordmark)
            {
                var size = new Vector3((bar.z - bar.x) * height, (bar.w - bar.y) * height, depth);
                var center = new Vector3((bar.x + bar.z) / 2 * height, (bar.y + bar.w) / 2 * height, depth / 2);
                batch.Add(MeshKit.RoundedBox(size, Mathf.Min(height * .02f, depth * .3f), 2), material, origin + center, Quaternion.identity, Vector3.one);
            }
        }

        public static float LettersWidth(float height) => height * WordmarkWidth;

        // Signed distance to the wordmark, in cap heights, for drawing it on banners and umbrellas.
        public static float WordmarkDistance(Vector2 p)
        {
            float best = float.MaxValue;
            foreach (Vector4 bar in Wordmark)
            {
                Vector2 center = new((bar.x + bar.z) / 2, (bar.y + bar.w) / 2), half = new((bar.z - bar.x) / 2, (bar.w - bar.y) / 2);
                Vector2 q = new(Mathf.Abs(p.x - center.x) - half.x + .025f, Mathf.Abs(p.y - center.y) - half.y + .025f);
                float d = new Vector2(Mathf.Max(q.x, 0), Mathf.Max(q.y, 0)).magnitude + Mathf.Min(Mathf.Max(q.x, q.y), 0) - .025f;
                best = Mathf.Min(best, d);
            }
            return best;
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
            float width, float height)
        {
            const float band = .16f, proud = .05f;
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
            // Lantern: a round glass body flaring upward under a black bell cap with a finial, on a ribbed collar.
            Vector3 head = P(0, 4.55f, 0);
            batch.Add(MeshKit.Cylinder(18, true, 1.25f), lantern, head, Quaternion.identity, new Vector3(.3f, .42f, .3f), false);
            Vector2[] cap = MeshKit.SmoothProfile(new[]
            {
                new Vector2(0, .25f), new Vector2(.03f, .26f), new Vector2(.09f, .2f), new Vector2(.17f, .11f), new Vector2(.25f, .05f), new Vector2(.27f, 0)
            }, 3);
            batch.Add(MeshKit.Lathe("farol-campana", cap, 18), iron, head + Vector3.up * .2f, Quaternion.identity, Vector3.one);
            Vector2[] collar = { new(0, .06f), new(.04f, .13f), new(.07f, .16f), new(.1f, .17f), new(.11f, 0) };
            batch.Add(MeshKit.Lathe("farol-collar", collar, 18), iron, head + Vector3.down * .31f, Quaternion.identity, Vector3.one);
            batch.Add(MeshKit.Sphere(8, 6), iron, head + Vector3.up * .5f, Quaternion.identity, Vector3.one * .06f);
            batch.Add(MeshKit.Cylinder(6, true, .3f), iron, head + Vector3.up * .58f, Quaternion.identity, new Vector3(.03f, .12f, .03f));
            lightPoint = head;
            // Banner arms toward the lamp's local +X; the banner hangs between them and sways on its own pivot.
            batch.Add(MeshKit.RoundedBox(new Vector3(.72f, .035f, .035f), .01f), iron, P(.36f, 3.05f, 0), turn, Vector3.one);
            batch.Add(MeshKit.RoundedBox(new Vector3(.72f, .035f, .035f), .01f), iron, P(.36f, 1.45f, 0), turn, Vector3.one);
            batch.Add(MeshKit.Sphere(8, 6), iron, P(.72f, 3.05f, 0), Quaternion.identity, Vector3.one * .06f);
            var pivot = new GameObject("Estandarte").transform;
            pivot.SetParent(parent, false);
            pivot.localPosition = P(.4f, 3.02f, 0);
            pivot.localRotation = Quaternion.identity;
            Visuals.Mesh("Lona", MeshKit.Quad(), pivot, new Vector3(0, -.78f, -.004f), Quaternion.identity, new Vector3(.58f, 1.5f, 1), banner, true);
            Visuals.Mesh("Lona", MeshKit.Quad(), pivot, new Vector3(0, -.78f, .004f), Quaternion.Euler(0, 180, 0), new Vector3(.58f, 1.5f, 1), banner, false);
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

        // A Mexican ash (fresno): a tall slender trunk, a few climbing limbs and an airy crown of small leaf clumps.
        public static void Ash(Decor.Batch batch, Material bark, Material leaves, Vector3 foot, float height, int seed)
        {
            var random = new System.Random(seed);
            float R() => (float)random.NextDouble();
            Vector3 lean = new((R() - .5f) * .5f, 0, (R() - .5f) * .5f);
            var trunk = new Vector3[6];
            for (int i = 0; i < trunk.Length; i++)
            {
                float k = (float)i / (trunk.Length - 1);
                trunk[i] = new Vector3(0, k * height * .62f, 0) + lean * k * k + new Vector3(Mathf.Sin(k * 5 + seed) * .08f, 0, Mathf.Cos(k * 4 + seed) * .08f);
            }
            batch.Add(MeshKit.Tube($"fresno-{seed}", trunk, .16f + height * .006f, 8, .07f), bark, foot, Quaternion.identity, Vector3.one);
            Vector3 crown = trunk[^1];
            int limbs = 5 + random.Next(3);
            for (int i = 0; i < limbs; i++)
            {
                float at = .45f + R() * .35f;
                Vector3 from = Vector3.Lerp(trunk[2], crown, (at - .45f) / .35f);
                float yaw = i * 360f / limbs + R() * 30;
                Vector3 dir = Quaternion.Euler(0, yaw, 0) * new Vector3(0, .9f + R() * .5f, .75f).normalized;
                Vector3 end = from + dir * height * (.22f + R() * .1f);
                batch.Add(MeshKit.Tube($"fresno-rama-{seed}-{i}", new[] { from, Vector3.Lerp(from, end, .5f) + Vector3.up * .3f, end }, .07f, 6, .025f),
                    bark, foot, Quaternion.identity, Vector3.one);
                Mesh clump = MeshKit.Foliage($"fresno-copa-{(seed + i) % 6}", 900 + (seed + i) % 6, 34, 1.25f, 1.1f, .72f, 1, .15f);
                batch.Add(clump, leaves, foot + end, Quaternion.Euler(0, R() * 360, 0), Vector3.one * (.85f + R() * .35f), false);
            }
            for (int i = 0; i < 3; i++)
            {
                Mesh clump = MeshKit.Foliage($"fresno-centro-{(seed + i) % 4}", 950 + (seed + i) % 4, 40, 1.5f, 1.4f, .72f, 1, .1f);
                batch.Add(clump, leaves, foot + crown + Vector3.up * (height * .08f + i * height * .07f), Quaternion.Euler(0, R() * 360, 0),
                    Vector3.one * (1.1f - i * .2f), false);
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
            Visuals.Hex("16161A"), Visuals.Hex("0E0E11"), Visuals.Hex("2E9A6C")
        };
        public const int Tops = 0, TopCount = 12, Denim = 12, DenimCount = 4, Skins = 16, SkinCount = 5, Hair = 21, HairCount = 4,
            Gown = 25, Phone = 26, Tassel = 27;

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
                parts.Add(new MeshKit.Part(MeshKit.Cylinder(10, true, .55f), At(new Vector3(0, .72f, 0), Quaternion.identity, new Vector3(.58f, 1.44f, .48f)), Gown, still));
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
            if (pose == 3)
            {
                // The ITAM green stole over the black gown, the mortarboard and its tassel.
                for (int side = -1; side <= 1; side += 2)
                    parts.Add(new MeshKit.Part(MeshKit.RoundedBox(new Vector3(.075f, .62f, .025f), .01f), At(new Vector3(side * .085f, 1.0f, .19f),
                        Quaternion.Euler(-9, 0, side * -4), Vector3.one), Tops + 2, still));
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
                parts.Add(new MeshKit.Part(capsule, At((shoulder + hand) / 2, tilt, new Vector3(.1f, .26f, .1f)), top, raised ? arm : still));
                if (raised && pose == 1)
                    parts.Add(new MeshKit.Part(MeshKit.RoundedBox(new Vector3(.08f, .15f, .015f), .01f), At(hand + new Vector3(0, .05f, .03f),
                        Quaternion.Euler(-20, 0, 0), Vector3.one), Phone, still));
            }
        }
    }
}
