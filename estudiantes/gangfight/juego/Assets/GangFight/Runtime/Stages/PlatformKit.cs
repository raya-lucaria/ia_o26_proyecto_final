using System;
using System.Collections.Generic;
using UnityEngine;

namespace GangFight
{
    // Pieces for the sky training arena: its sports surface, machined edge and panels, cumulus puffs over the sea of
    // clouds, hot-air balloons, floating islands with Mexican highland plants, fans and thrusters.
    internal static class PlatformKit
    {
        private static readonly Dictionary<string, Mesh> meshes = new();

        private static Mesh Cached(string key, Func<Mesh> build)
        {
            if (meshes.TryGetValue(key, out Mesh mesh) && mesh)
                return mesh;
            mesh = build();
            mesh.name = key;
            meshes[key] = mesh;
            return mesh;
        }

        // ---------- Surfaces ----------

        // Poured rubber sports floor, not tiled, spanning the whole court: speckled granules, rolled sheet seams,
        // worn line paint, the star, a stencilled name, shoe scuffs, a polished fighting zone and dust at the edges.
        public static Surface Court(float size, Color rubber, Color line, Color accent)
        {
            TextureKit.Stamp stamp = TextureKit.TextStamp("GANGFIGHT LAB 07", 10, 3);
            return Surfaces.Bake($"pk-court-{size:F2}-{rubber}-{line}-{accent}", 1024, size, (float u, float v, ref Texel t) =>
            {
                float x = (u - .5f) * size, z = (v - .5f) * size;
                var p = new Vector2(x, z);
                int px = (int)(u * 1024), pz = (int)(v * 1024);
                float fleck = Surfaces.Hash(px, pz, 701);
                float broad = Surfaces.Fbm(u, v, 5, 702, 4);
                float grain = Surfaces.Fbm(u, v, 128, 703, 2);
                Color c = rubber * (.9f + broad * .14f + grain * .06f);
                if (fleck < .06f)
                    c = Color.Lerp(c, new Color(.86f, .9f, .88f), .45f);
                else if (fleck < .11f)
                    c = c * .75f;
                else if (fleck < .15f)
                    c = Color.Lerp(c, accent, .35f);
                // Rolled rubber sheets glued side by side.
                float seamX = Mathf.Abs(Mathf.Repeat(x + size / 2, 1.5f) - .75f);
                float seam = (1 - Surfaces.Smooth(.735f, .748f, seamX)) * .6f;
                // Painted lines: boundary, halfway line, the spawn circle and corner arcs.
                float half = size / 2 - .35f;
                float boundary = Mathf.Abs(Mathf.Max(Mathf.Abs(x), Mathf.Abs(z)) - half);
                float middle = Mathf.Abs(x) + (Mathf.Abs(z) > half ? 99 : 0);
                float circle = Mathf.Abs(p.magnitude - 1.85f);
                float corner = 99;
                for (int k = 0; k < 4; k++)
                {
                    var cpos = new Vector2((k % 2 == 0 ? -1 : 1) * half, (k < 2 ? -1 : 1) * half);
                    float d = Mathf.Abs((p - cpos).magnitude - 1.1f);
                    if (Mathf.Abs(p.x) <= half && Mathf.Abs(p.y) <= half)
                        corner = Mathf.Min(corner, d);
                }
                float lineDistance = Mathf.Min(Mathf.Min(boundary, middle), Mathf.Min(circle, corner));
                float paint = 1 - Surfaces.Smooth(.026f, .036f, lineDistance);
                float star = 1 - Surfaces.Smooth(-.008f, .008f, TextureKit.StarDistance(p / size, .05f, .45f) * size);
                float letters = stamp.Sample(u, v, new Rect(.29f, .055f, .42f, .045f));
                // Wear: paint chipped where people fight, scuffed rubber, polished center, dust blown to the edges.
                float fight = 1 - Surfaces.Smooth(1.2f, 4.2f, p.magnitude);
                float chip = Surfaces.Smooth(.66f, .72f, Surfaces.Fbm(u, v, 48, 704, 3) + fight * .08f) * .8f;
                paint *= 1 - chip;
                star *= 1 - chip * .7f;
                letters *= 1 - Surfaces.Smooth(.55f, .7f, Surfaces.Fbm(u, v, 40, 705, 3));
                c = Color.Lerp(c, line * (.92f + grain * .1f), paint * .95f + letters * .85f);
                c = Color.Lerp(c, accent * (.9f + grain * .15f), star * .92f);
                float streaks = Surfaces.Smooth(.7f, .82f, Surfaces.Fbm(u, v, 34, 7, 706, 3)) + Surfaces.Smooth(.72f, .84f, Surfaces.Fbm(u, v, 9, 30, 707, 3));
                float scuff = Mathf.Clamp01(streaks) * (.35f + fight * .65f);
                c = Color.Lerp(c, new Color(.08f, .08f, .09f), scuff * .45f);
                float edge = Mathf.Min(Mathf.Min(u, 1 - u), Mathf.Min(v, 1 - v)) * size;
                float dust = Surfaces.Smooth(.6f, .05f, edge) * Surfaces.Smooth(.4f, .7f, Surfaces.Fbm(u, v, 14, 708, 3) + .2f);
                c = Color.Lerp(c, new Color(.72f, .69f, .64f), dust * .5f);
                c = Color.Lerp(c, c * .7f, seam * .6f);
                t.Color = c;
                t.Height = grain * .0004f + (fleck < .12f ? .0002f : 0) - seam * .0002f + (paint + star + letters) * .0003f;
                t.Smoothness = .26f + fight * .14f + Mathf.Max(paint, star) * .16f + scuff * .08f - dust * .14f;
            }, tile: false);
        }

        // Yellow and black safety stripes painted on steel, chipped to bare metal at the edges. Tiles along u.
        public static Surface Hazard() => Surfaces.Bake("pk-hazard", 512, 1, (float u, float v, ref Texel t) =>
        {
            float stripe = Mathf.Repeat((u + v) * 8, 1);
            bool yellow = stripe < .5f;
            float wear = Surfaces.Fbm(u, v, 12, 711, 4);
            float chip = Surfaces.Smooth(.64f, .69f, wear + Surfaces.Smooth(.2f, 0, Mathf.Min(v, 1 - v)) * .25f);
            float grime = Surfaces.Smooth(.5f, .8f, Surfaces.Fbm(u, v, 6, 712, 4));
            Color paint = yellow ? new Color(.93f, .72f, .14f) : new Color(.1f, .1f, .11f);
            paint = Color.Lerp(paint, paint * .62f, grime * .45f);
            t.Color = Color.Lerp(paint, new Color(.6f, .6f, .62f), chip);
            t.Metallic = chip;
            t.Smoothness = Mathf.Lerp(.42f, .6f, chip) - grime * .1f;
            t.Height = (1 - chip) * .0005f;
        }, metal: true);

        // The platform's side: navy painted panels, 2 m wide, with bolt rows, an access hatch, vent louvers, a stencilled
        // number and grime streaks. u spans 4 m (two panels) and v spans the panel band height.
        public static Surface SidePanels(float bandHeight)
        {
            TextureKit.Stamp number = TextureKit.TextStamp("07", 10, 2);
            return Surfaces.Bake($"pk-side-{bandHeight:F2}", 512, 4, (float u, float v, ref Texel t) =>
            {
                float x = u * 4, y = v * bandHeight;
                float local = Mathf.Repeat(x, 2);
                bool second = x >= 2;
                float seam = 1 - Surfaces.Smooth(.004f, .012f, Mathf.Min(local, 2 - local));
                float broad = Surfaces.Fbm(u, v, 6, 2, 721, 4);
                float grain = Surfaces.Fbm(u, v, 64, 16, 722, 2);
                Color paint = new Color(.2f, .25f, .36f) * (.88f + broad * .2f + grain * .05f);
                // Bolts along the top and bottom of each panel.
                float bx = Mathf.Abs(Mathf.Repeat(local, .25f) - .125f), byTop = Mathf.Abs(y - (bandHeight - .04f)), byBottom = Mathf.Abs(y - .04f);
                float bolt = 1 - Surfaces.Smooth(.009f, .014f, Mathf.Sqrt(bx * bx + Mathf.Min(byTop, byBottom) * Mathf.Min(byTop, byBottom)));
                // Panel features: a hatch with a handle on the first, vents and the number on the second.
                float hatch = 0, handle = 0, vent = 0, stencil = 0;
                if (!second)
                {
                    float hx = Mathf.Abs(local - .7f), hy = Mathf.Abs(y - bandHeight * .5f);
                    float frame = Mathf.Max(hx - .32f, hy - bandHeight * .3f);
                    hatch = 1 - Surfaces.Smooth(0, .006f, Mathf.Abs(frame));
                    handle = 1 - Surfaces.Smooth(.008f, .014f, Mathf.Max(Mathf.Abs(local - .95f) - .03f, Mathf.Abs(y - bandHeight * .5f) - .07f));
                }
                else
                {
                    float vx = local - 1.25f, vy = y - bandHeight * .5f;
                    if (Mathf.Abs(vx) < .45f && Mathf.Abs(vy) < bandHeight * .28f)
                        vent = Mathf.Repeat(vy * 18, 1) < .45f ? 1 : 0;
                    stencil = number.Sample(local, y, new Rect(.18f, bandHeight * .3f, .4f, bandHeight * .42f));
                }
                float streak = Surfaces.Smooth(.6f, .9f, Surfaces.Fbm(u, v, 40, 2, 723, 3)) * (1 - v) * .6f;
                float chips = Surfaces.Smooth(.68f, .72f, Surfaces.Fbm(u, v, 16, 4, 724, 4) + seam * .3f);
                Color c = Color.Lerp(paint, paint * .45f, seam * .9f + hatch * .8f + vent * .75f);
                c = Color.Lerp(c, new Color(.86f, .86f, .82f) * (.85f + grain * .2f), stencil * .9f);
                c = Color.Lerp(c, new Color(.55f, .56f, .58f), Mathf.Max(bolt, handle) * .85f + chips * .7f);
                c = Color.Lerp(c, c * .6f, streak);
                t.Color = c;
                t.Height = -seam * .002f - hatch * .0015f - vent * .002f + (bolt + handle) * .003f + stencil * .0002f;
                t.Smoothness = .42f + grain * .06f - streak * .15f + Mathf.Max(bolt, handle) * .2f;
            });
        }

        // Padded vinyl for the practice block: grain, stitched seams near the edges and scuffs.
        public static Surface Vinyl(Color tone) => Surfaces.Bake($"pk-vinyl-{tone}", 256, .7f, (float u, float v, ref Texel t) =>
        {
            float grain = Surfaces.Fbm(u, v, 48, 731, 3);
            float edge = Mathf.Min(Mathf.Min(u, 1 - u), Mathf.Min(v, 1 - v));
            float stitch = (1 - Surfaces.Smooth(.004f, .008f, Mathf.Abs(edge - .07f))) * (Mathf.Repeat((u + v) * 60, 1) < .55f ? 1 : 0);
            float scuff = Surfaces.Smooth(.62f, .8f, Surfaces.Fbm(u, v, 8, 732, 4));
            Color c = tone * (.88f + grain * .16f);
            c = Color.Lerp(c, c * .7f, scuff * .5f);
            c = Color.Lerp(c, new Color(.85f, .82f, .75f), stitch * .8f);
            t.Color = c;
            t.Height = grain * .0006f - Surfaces.Smooth(.09f, .0f, edge) * .004f + stitch * .0003f;
            t.Smoothness = .5f + grain * .1f - scuff * .2f;
        });

        // Woven wicker for balloon baskets.
        public static Surface Wicker() => Surfaces.Bake("pk-wicker", 256, .5f, (float u, float v, ref Texel t) =>
        {
            float rows = v * 28;
            int row = Mathf.FloorToInt(rows);
            float across = rows - row;
            float weave = Mathf.Sin((u * 18 + (row % 2) * .5f) * Mathf.PI * 2) * .5f + .5f;
            float strand = Mathf.Sin(across * Mathf.PI);
            float stake = 1 - Surfaces.Smooth(.02f, .05f, Mathf.Abs(Mathf.Repeat(u * 9, 1) - .5f));
            float tint = Surfaces.Fbm(u, v, 8, 741, 3);
            Color c = Color.Lerp(new Color(.45f, .3f, .17f), new Color(.74f, .55f, .32f), strand * (.6f + weave * .4f) + tint * .2f);
            c = Color.Lerp(c, c * .7f, stake * (1 - strand) * .6f);
            t.Color = c;
            t.Height = strand * .002f + weave * .0008f;
            t.Smoothness = .25f + strand * .1f;
        });

        // Gored envelope pattern for a hot-air balloon: alternating gore colors, a zigzag band, a crown, a sooty
        // mouth and dark load tapes along every seam. u runs around (gores across), v from the mouth to the crown.
        public static Texture2D Envelope(string key, Color a, Color b, Color band, Color trim, int gores, int style) =>
            VolcanoKit.Data($"pk-globo-{key}", 512, false, (u, v) =>
            {
                float g = u * gores;
                int gore = Mathf.FloorToInt(g);
                float inGore = g - gore;
                Color c = gore % 2 == 0 ? a : b;
                if (style == 1 && gore % 4 == 1)
                    c = band;
                // Equator band with a zigzag (or diamonds) in the band color.
                float bandCenter = .52f, bandHalf = .07f;
                float dv = v - bandCenter;
                if (Mathf.Abs(dv) < bandHalf)
                {
                    float zig = Mathf.Abs(Mathf.Repeat(g * (style == 2 ? 1 : 2), 1) - .5f) * 2;
                    bool inside = style == 2 ? Mathf.Abs(dv) / bandHalf < 1 - zig : dv / bandHalf < zig * 1.6f - .8f;
                    c = inside ? band : trim;
                }
                if (Mathf.Abs(dv) > bandHalf - .008f && Mathf.Abs(dv) < bandHalf + .006f)
                    c = trim;
                // Crown and the sooty mouth.
                if (v > .88f)
                    c = trim;
                if (v < .1f)
                    c = Color.Lerp(new Color(.12f, .11f, .11f), c, Surfaces.Smooth(.04f, .1f, v) * .6f);
                // Load tapes on the gore seams and every horizontal panel.
                float tapeU = Mathf.Min(inGore, 1 - inGore) * 2;
                float tapeV = Mathf.Abs(Mathf.Repeat(v * 11, 1) - .5f) * 2;
                float tape = Mathf.Max(1 - Surfaces.Smooth(.02f, .05f, tapeU), (1 - Surfaces.Smooth(.94f, .97f, tapeV)) * .5f);
                float weave = Surfaces.Fbm(u, v, 64, 64, 751, 2);
                c = Color.Lerp(c * (.94f + weave * .08f), new Color(.2f, .19f, .2f), tape * .75f);
                return new Color(c.r, c.g, c.b, 1);
            }, false);

        // Long falling-water streaks with soft edges for waterfall ribbons (alpha in the mask).
        public static Texture2D Falls() => VolcanoKit.Data("pk-cascada", 256, true, (u, v) =>
        {
            float streaks = Surfaces.Fbm(u, v, 24, 2, 761, 3);
            float fine = Surfaces.Fbm(u, v, 64, 4, 762, 2);
            float body = Surfaces.Smooth(.0f, .18f, u) * Surfaces.Smooth(1, .82f, u);
            float a = Mathf.Clamp01((.35f + streaks * .8f + fine * .25f - .3f) * body);
            float bright = .85f + streaks * .15f;
            return new Color(bright, bright, bright, a);
        });

        // ---------- Meshes ----------

        // Billboard puffs for the GangFightCumulus shader: (x, y, z, size) with the height span (base, top) of the cloud
        // each puff belongs to, sorted far to near along `sortDirection`.
        public static Mesh Cumulus(string key, IList<Vector4> puffs, IList<Vector2> spans, Vector3 sortDirection) => Cached($"pk-cumulus-{key}", () =>
        {
            var order = new List<int>();
            for (int i = 0; i < puffs.Count; i++)
                order.Add(i);
            order.Sort((a, b) => Vector3.Dot((Vector3)puffs[b], sortDirection).CompareTo(Vector3.Dot((Vector3)puffs[a], sortDirection)));
            var vertices = new List<Vector3>();
            var uv0 = new List<Vector2>();
            var uv1 = new List<Vector4>();
            var uv2 = new List<Vector4>();
            var triangles = new List<int>();
            Vector3 min = Vector3.positiveInfinity, max = Vector3.negativeInfinity;
            foreach (int i in order)
            {
                Vector4 puff = puffs[i];
                var center = (Vector3)puff;
                float size = puff.w;
                int start = vertices.Count;
                float seed = Surfaces.Hash(i, 17, 5);
                for (int k = 0; k < 4; k++)
                {
                    float cx = (k % 2) * 2 - 1, cy = (k / 2) * 2 - 1;
                    vertices.Add(center);
                    uv0.Add(new Vector2(k % 2, k / 2));
                    uv1.Add(new Vector4(cx * size, cy * size, seed, size));
                    uv2.Add(new Vector4(spans[i].x, spans[i].y, 0, 0));
                }
                triangles.AddRange(new[] { start, start + 2, start + 1, start + 1, start + 2, start + 3 });
                min = Vector3.Min(min, center - Vector3.one * size);
                max = Vector3.Max(max, center + Vector3.one * size);
            }
            var mesh = new Mesh();
            if (vertices.Count > 65000)
                mesh.indexFormat = UnityEngine.Rendering.IndexFormat.UInt32;
            mesh.SetVertices(vertices);
            mesh.SetUVs(0, uv0);
            mesh.SetUVs(1, uv1);
            mesh.SetUVs(2, uv2);
            mesh.SetTriangles(triangles, 0);
            mesh.bounds = new Bounds((min + max) / 2, max - min);
            return mesh;
        });

        // A hot-air balloon envelope: `gores` fabric panels bulging slightly between load tapes, mouth at y = 0 and
        // crown at y = 1, about 0.5 in radius at its widest.
        public static Mesh Balloon(int gores) => Cached($"pk-envoltura-{gores}", () =>
        {
            Vector2[] profile =
            {
                new(0, .17f), new(.12f, .27f), new(.25f, .37f), new(.4f, .46f), new(.55f, .51f), new(.68f, .52f), new(.8f, .48f), new(.9f, .38f),
                new(.96f, .24f), new(.99f, .1f), new(1, .001f)
            };
            Vector2[] smooth = MeshKit.SmoothProfile(profile, 3);
            return MeshKit.Sheet($"globo-{gores}", gores * 6, smooth.Length - 1, (u, v) =>
            {
                float f = v * (smooth.Length - 1);
                int i = Mathf.Min(smooth.Length - 2, Mathf.FloorToInt(f));
                Vector2 p = Vector2.Lerp(smooth[i], smooth[i + 1], f - i);
                float inGore = Mathf.Repeat(u * gores, 1);
                float radius = p.y * (1 + .035f * Mathf.Sin(inGore * Mathf.PI) * Mathf.Clamp01(p.y * 4));
                float angle = u * Mathf.PI * 2;
                return new Vector3(Mathf.Sin(angle) * radius, p.x, Mathf.Cos(angle) * radius);
            }, (u, v) => new Vector2(u, v), true);
        });

        // Ground height on a floating island's top, in the island's own frame.
        public static float IslandHeight(float x, float z, float radius, int seed)
        {
            float r = Mathf.Sqrt(x * x + z * z) / radius;
            float hills = MeshKit.Noise3(new Vector3(x * .22f, .5f, z * .22f), seed) * .9f + MeshKit.Noise3(new Vector3(x * .6f, .5f, z * .6f), seed + 1) * .25f;
            return hills * (1 - r * r) - Surfaces.Smooth(.82f, 1, r) * .45f;
        }

        // A floating island's top: a disc of ground with soft hills that rolls over at the rim.
        public static Mesh IslandTop(string key, float radius, int seed) => Cached($"pk-isla-{key}", () =>
        {
            const int rings = 10, segments = 36;
            float Height(float x, float z) => IslandHeight(x, z, radius, seed);
            return MeshKit.Sheet(key, segments, rings, (u, v) =>
            {
                float angle = u * Mathf.PI * 2, r = v * radius * (1 + (MeshKit.Noise3(new Vector3(Mathf.Cos(angle) * 2, .5f, Mathf.Sin(angle) * 2), seed + 2) - .5f) * .12f * v);
                float x = Mathf.Sin(angle) * r, z = Mathf.Cos(angle) * r;
                return new Vector3(x, Height(x, z), z);
            }, (u, v) =>
            {
                float angle = u * Mathf.PI * 2, r = v * radius;
                return new Vector2(Mathf.Sin(angle) * r, Mathf.Cos(angle) * r) / 4;
            }, false);
        });

        // The rocky underside of an island: a lumpy cone of layered rock hanging below the rim.
        public static Mesh IslandRock(string key, float radius, float depth, int seed) => MeshKit.Cavern($"pk-roca-{key}", new[]
        {
            new Vector2(-depth, radius * .05f), new Vector2(-depth * .82f, radius * .2f), new Vector2(-depth * .6f, radius * .42f), new Vector2(-depth * .38f, radius * .68f),
            new Vector2(-depth * .18f, radius * .88f), new Vector2(-depth * .05f, radius * .99f), new Vector2(-.08f, radius * 1.02f), new Vector2(.06f, radius * .98f)
        }, 40, .13f, seed, 7);

        // An agave rosette: thick pointed leaves curving up and out from the center.
        public static Mesh Agave(int seed) => Cached($"pk-agave-{seed}", () =>
        {
            var builder = new MeshBuilder();
            var random = new System.Random(seed);
            int leaves = 22;
            for (int i = 0; i < leaves; i++)
            {
                float yaw = i * 137.5f + (float)random.NextDouble() * 10;
                float rise = 25 + (float)random.NextDouble() * 50 + (i < 6 ? 25 : 0);
                float length = .8f + (float)random.NextDouble() * .5f - (i < 6 ? .2f : 0);
                Quaternion turn = Quaternion.Euler(0, yaw, 0);
                Vector3 Along(float s)
                {
                    float pitch = (rise - s * s * 35) * Mathf.Deg2Rad;
                    return turn * new Vector3(0, Mathf.Sin(pitch) * s * length, Mathf.Cos(pitch) * s * length);
                }
                const int steps = 5;
                for (int k = 0; k < steps; k++)
                {
                    float s0 = (float)k / steps, s1 = (float)(k + 1) / steps;
                    float w0 = .09f * (1 - s0 * .95f), w1 = .09f * (1 - s1 * .95f);
                    Vector3 c0 = Along(s0), c1 = Along(s1);
                    Vector3 side = turn * Vector3.right;
                    Vector3 up0 = Vector3.Cross(c1 - c0, side).normalized * .03f * (1 - s0);
                    Vector3 l0 = c0 - side * w0, r0 = c0 + side * w0, l1 = c1 - side * w1, r1 = c1 + side * w1;
                    Vector3 outward = (Vector3.Cross(side, c1 - c0)).normalized;
                    builder.Quad(l0 + up0, r0 + up0, r1, l1, new Vector2(0, s0), new Vector2(1, s0), new Vector2(1, s1), new Vector2(0, s1), outward);
                    builder.Quad(l0 - up0 * .5f, r0 - up0 * .5f, r1, l1, new Vector2(0, s0), new Vector2(1, s0), new Vector2(1, s1), new Vector2(0, s1), -outward);
                }
            }
            return builder.Build("agave");
        });

        // A twisted blade lying along +Y from root to tip, chord across X, thin along Z.
        public static Mesh Blade(string key, float root, float tip, float chordRoot, float chordTip, float twistRoot, float twistTip, float thickness) =>
            Cached($"pk-aspa-{key}", () =>
            {
                const int stations = 6, around = 8;
                var vertices = new List<Vector3>();
                var uvs = new List<Vector2>();
                var triangles = new List<int>();
                for (int i = 0; i <= stations; i++)
                {
                    float s = (float)i / stations;
                    float r = Mathf.Lerp(root, tip, s), chord = Mathf.Lerp(chordRoot, chordTip, s) * (s > .85f ? Mathf.Lerp(1, .55f, (s - .85f) / .15f) : 1);
                    Quaternion twist = Quaternion.Euler(0, Mathf.Lerp(twistRoot, twistTip, s), 0);
                    float sweep = s * s * chordRoot * .6f;
                    for (int k = 0; k <= around; k++)
                    {
                        float a = (float)k / around * Mathf.PI * 2;
                        // Airfoil-ish: rounded leading edge, thin trailing edge.
                        float x = Mathf.Cos(a) * chord * .5f;
                        float z = Mathf.Sin(a) * thickness * (.6f + .4f * Mathf.Cos(a)) * (1 - s * .5f);
                        vertices.Add(twist * new Vector3(x + sweep, 0, z) + Vector3.up * r);
                        uvs.Add(new Vector2((float)k / around, s));
                    }
                }
                for (int i = 0; i < stations; i++)
                    for (int k = 0; k < around; k++)
                    {
                        int a = i * (around + 1) + k, b = a + around + 1;
                        triangles.AddRange(new[] { a, b, a + 1, a + 1, b, b + 1 });
                    }
                var mesh = new Mesh();
                mesh.SetVertices(vertices);
                mesh.SetUVs(0, uvs);
                mesh.SetTriangles(triangles, 0);
                mesh.RecalculateNormals();
                mesh.RecalculateBounds();
                mesh.RecalculateTangents();
                return mesh;
            });

        // A ducted fan shroud around Y: radius `radius`, height `height`, with a rolled intake lip, seen from inside and out.
        public static Mesh Duct(string key, float radius, float height, float wall) => MeshKit.Lathe($"pk-ducto-{key}", new[]
        {
            new Vector2(0, radius - wall * .2f), new Vector2(.02f, radius), new Vector2(height * .8f, radius + wall * .1f), new Vector2(height * .93f, radius),
            new Vector2(height, radius - wall * .45f), new Vector2(height * .96f, radius - wall * .85f), new Vector2(height * .85f, radius - wall),
            new Vector2(.03f, radius - wall), new Vector2(0, radius - wall * .7f), new Vector2(0, radius - wall * .2f)
        }, 40);

        // A waterfall ribbon: leaves the lip along +Z, then falls and widens; it faces +Z, the way the water leaves.
        // v runs down the fall in metres divided by 3.
        public static Mesh Waterfall(string key, float width, float drop, float reach) => Cached($"pk-cascada-{key}", () =>
            MeshKit.Sheet(key, 2, 16, (u, v) =>
            {
                float fall = v * v;
                float spread = 1 + v * 1.4f;
                return new Vector3((u - .5f) * width * spread, -fall * drop, reach * (1 - Mathf.Pow(1 - v, 3)));
            }, (u, v) => new Vector2(u, v * drop / 3), false));
    }
}
