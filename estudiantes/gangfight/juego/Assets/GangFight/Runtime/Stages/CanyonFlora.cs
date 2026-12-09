using System.Collections.Generic;
using System.Threading.Tasks;
using UnityEngine;

namespace GangFight
{
    // Flora of the Sierra Tarahumara for the canyon: pines with drooping branch whorls, encinos (oaks),
    // madroños with red bark, agaves, sotol and bunch grass, plus far-away crowns for the forest beyond.
    internal static partial class CanyonKit
    {
        // ---------- Leaf atlas ----------

        // Four 512 px cells: pine branch seen from above, pine spray seen from the side, oak leaf cluster, grass.
        private static Rect Cell(int index) => new((index % 2) * .5f + .003f, (index / 2) * .5f + .003f, .494f, .494f);

        public static Texture2D SierraAtlas() => StrataKit.Cached("sierra-atlas", () =>
        {
            const int size = 1024, half = 512;
            var pixels = new Color[size * size];
            Color[] backgrounds = { new(.16f, .25f, .13f, 0), new(.16f, .25f, .13f, 0), new(.25f, .3f, .14f, 0), new(.5f, .48f, .27f, 0) };
            for (int y = 0; y < size; y++)
                for (int x = 0; x < size; x++)
                    pixels[y * size + x] = backgrounds[(y / half) * 2 + x / half];
            Parallel.For(0, 4, cell =>
            {
                var paint = new StrataKit.Painter(pixels, size, (cell % 2) * half, (cell / 2) * half, half, 2000 + cell);
                switch (cell)
                {
                    case 0: PineBranch(paint); break;
                    case 1: PineSpray(paint); break;
                    case 2: OakCluster(paint); break;
                    default: GrassTuft(paint); break;
                }
            });
            var result = new Color32[pixels.Length];
            for (int i = 0; i < pixels.Length; i++)
            {
                Color c = pixels[i];
                result[i] = new Color32(Surfaces.Byte(c.r), Surfaces.Byte(c.g), Surfaces.Byte(c.b), Surfaces.Byte(c.a));
            }
            return StrataKit.Cutout("Hojas de la sierra", size, result);
        });

        private static readonly Color NeedleDark = new(.1f, .19f, .1f), NeedleMid = new(.2f, .33f, .15f), NeedleTip = new(.4f, .5f, .24f);

        private static void Needles(StrataKit.Painter p, Vector2 at, float direction, int count, float spread, float length, float lighter = 0)
        {
            for (int n = 0; n < count; n++)
            {
                float angle = direction + (p.R() + p.R() + p.R() - 1.5f) * spread;
                float l = length * (.7f + p.R() * .5f);
                Vector2 start = at + new Vector2(p.R() - .5f, p.R() - .5f) * .012f;
                Vector2 end = start + new Vector2(Mathf.Cos(angle), Mathf.Sin(angle)) * l;
                Color c0 = Color.Lerp(NeedleDark, NeedleMid, p.R() * .8f + lighter);
                Color c1 = Color.Lerp(c0, NeedleTip, .35f + p.R() * .4f + lighter);
                p.Line(start, end, 1.05f, .55f, c0, c1);
            }
        }

        // A pine branch from the trunk (left) to its tip (right): bare near the trunk, bottlebrush tufts of long
        // needles on the side shoots and a big tuft at the tip.
        private static void PineBranch(StrataKit.Painter p)
        {
            Color bark = new(.32f, .23f, .16f);
            Vector2 Main(float t) => new(.02f + t * .93f, .5f + Mathf.Sin(t * 3.1f) * .025f);
            for (int i = 0; i < 40; i++)
                p.Line(Main(i / 40f), Main((i + 1) / 40f), Mathf.Lerp(3.4f, 1.3f, i / 40f), Mathf.Lerp(3.4f, 1.3f, (i + 1) / 40f), bark, bark * 1.1f);
            var tufts = new List<(Vector2 at, float dir, float size)>();
            for (int i = 0; i < 11; i++)
            {
                float t = .22f + i * .066f + (p.R() - .5f) * .02f;
                float side = i % 2 == 0 ? 1 : -1;
                Vector2 from = Main(t);
                float angle = side * (.55f + p.R() * .35f);
                float length = (.1f + p.R() * .09f) * (1.1f - t * .4f);
                Vector2 to = from + new Vector2(Mathf.Cos(angle), Mathf.Sin(angle)) * length;
                p.Line(from, to, 1.6f, .8f, bark, bark);
                tufts.Add((to, angle, 1));
                tufts.Add((Vector2.Lerp(from, to, .55f), angle, .75f));
            }
            for (float t = .3f; t < .95f; t += .055f)
                tufts.Add((Main(t), (p.R() - .5f) * .4f, .7f));
            tufts.Add((Main(.97f), 0, 1.5f));
            foreach (var (at, dir, size) in tufts)
                Needles(p, at, dir, (int)(30 * size), .85f, .085f * Mathf.Sqrt(size), at.y > .5f ? .12f : 0);
        }

        // A spray of shoots seen from the side, for the crown volume and the leader.
        private static void PineSpray(StrataKit.Painter p)
        {
            Color bark = new(.3f, .22f, .15f);
            for (int s = 0; s < 4; s++)
            {
                float lean = (s - 1.5f) * .32f + (p.R() - .5f) * .15f;
                float length = .55f + p.R() * .3f;
                Vector2 from = new(.5f + (p.R() - .5f) * .06f, .03f);
                Vector2 to = from + new Vector2(Mathf.Sin(lean), Mathf.Cos(lean)) * length;
                p.Line(from, to, 2, .8f, bark, bark);
                for (float t = .3f; t <= 1.001f; t += .07f)
                {
                    Vector2 at = Vector2.Lerp(from, to, t);
                    float up = Mathf.PI / 2 - lean;
                    Needles(p, at, up + (p.R() - .5f) * .5f, t > .95f ? 42 : 16, .95f, .1f, t * .2f);
                }
            }
        }

        // An encino twig: clusters of small leathery leaves, darker inside, a few dry ones.
        private static void OakCluster(StrataKit.Painter p)
        {
            Color twig = new(.3f, .24f, .18f);
            var center = new Vector2(.5f, .55f);
            for (int b = 0; b < 7; b++)
            {
                float angle = Mathf.PI / 2 + (b - 3) * .38f + (p.R() - .5f) * .2f;
                Vector2 to = center + new Vector2(Mathf.Cos(angle), Mathf.Sin(angle)) * (.25f + p.R() * .15f);
                p.Line(new Vector2(.5f, .02f), to, 2.2f, .8f, twig, twig);
            }
            for (int i = 0; i < 190; i++)
            {
                Vector2 at;
                do
                    at = new Vector2(p.R(), p.R());
                while (((at - center) / new Vector2(.44f, .43f)).sqrMagnitude > 1 - p.R() * .25f);
                float outward = Mathf.Atan2(at.y - center.y, at.x - center.x);
                float angle = outward + (p.R() - .5f) * 1.6f;
                float shade = Mathf.Clamp01(.35f + (at.y - .3f) * .6f + (p.R() - .5f) * .4f);
                Color c = Color.Lerp(new Color(.15f, .21f, .09f), new Color(.36f, .43f, .17f), shade);
                if (p.R() < .07f)
                    c = new Color(.46f, .36f, .18f);
                p.Leaf(at, angle, .07f + p.R() * .04f, .032f + p.R() * .016f, c);
            }
        }

        // A tuft of bunch grass: blades fanning from the base, green below and straw at the tips.
        private static void GrassTuft(StrataKit.Painter p)
        {
            for (int i = 0; i < 64; i++)
            {
                float lean = (p.R() + p.R() - 1) * 1.05f;
                float length = .45f + p.R() * .5f;
                var from = new Vector2(.5f + (p.R() - .5f) * .14f, .015f);
                Vector2 to = from + new Vector2(Mathf.Sin(lean) * 1.25f, Mathf.Cos(lean) * .85f) * length;
                Vector2 control = from + new Vector2(Mathf.Sin(lean * .5f), Mathf.Cos(lean * .5f)) * length * .6f;
                Color baseColor = Color.Lerp(new Color(.26f, .32f, .14f), new Color(.4f, .42f, .2f), p.R());
                Color tip = Color.Lerp(new Color(.62f, .56f, .32f), new Color(.78f, .7f, .44f), p.R());
                if (p.R() < .3f)
                    tip = Color.Lerp(baseColor, tip, .4f);
                p.Curve(from, control, to, 3.2f, .6f, baseColor, tip);
            }
        }

        // ---------- Plant meshes ----------

        private static readonly Dictionary<string, (Mesh, Mesh)> plants = new();

        // A Sierra pine about 16 m tall: straight trunk, crown in the upper half made of drooping branch whorls,
        // a tuft at every branch tip and a leader at the top.
        private static (Mesh trunk, Mesh crown) Pine(int variant)
        {
            string key = $"pino-{variant}";
            if (plants.TryGetValue(key, out var found))
                return found;
            var r = new System.Random(1200 + variant * 7);
            float R() => (float)r.NextDouble();
            const float height = 16;
            var path = new Vector3[8];
            float leanX = (R() - .5f) * .6f, leanZ = (R() - .5f) * .6f;
            for (int i = 0; i < path.Length; i++)
            {
                float t = i / (path.Length - 1f);
                path[i] = new Vector3(leanX * t * t + (R() - .5f) * .12f * t, -.5f + t * (height + .5f), leanZ * t * t + (R() - .5f) * .12f * t);
            }
            Vector3 Axis(float y)
            {
                float t = Mathf.Clamp01((y + .5f) / (height + .5f)) * (path.Length - 1);
                int i = Mathf.Min(path.Length - 2, (int)t);
                return Vector3.Lerp(path[i], path[i + 1], t - i);
            }
            Mesh trunk = MeshKit.Tube($"pino-tronco-{variant}", path, .36f, 8, .05f);
            var b = new StrataKit.Builder();
            Rect branch = Cell(0), spray = Cell(1);
            int whorls = 10 + variant % 3;
            float crownBase = height * (.3f + R() * .08f), radius = 3.4f + R() * 1.1f;
            for (int w = 0; w < whorls; w++)
            {
                float t = w / (whorls - 1f);
                float y = Mathf.Lerp(crownBase, height - .7f, Mathf.Pow(t, .85f)) + (R() - .5f) * .5f;
                Vector3 axis = Axis(y);
                Vector3 crown = Axis(Mathf.Lerp(crownBase, height, .45f));
                int count = 5 + r.Next(3);
                float length = radius * Mathf.Pow(1 - t, .62f) * (.8f + R() * .35f) + .6f;
                float phase = R() * 360;
                for (int k = 0; k < count; k++)
                {
                    float yaw = (phase + k * 360f / count + (R() - .5f) * 34) * Mathf.Deg2Rad;
                    float droop = -(6 + 24 * (1 - t) + (R() - .5f) * 12) * Mathf.Deg2Rad;
                    var dir = new Vector3(Mathf.Cos(yaw) * Mathf.Cos(droop), Mathf.Sin(droop), Mathf.Sin(yaw) * Mathf.Cos(droop));
                    Vector3 side = Vector3.Cross(Vector3.up, dir).normalized;
                    side = Quaternion.AngleAxis((R() - .5f) * 50, dir) * side;
                    float l = length * (.85f + R() * .3f);
                    StrataKit.Card(b, axis + dir * .12f, dir * l, side * (l * .7f + .4f), branch, crown, .65f, false);
                    // Tufts at the tip give the crown volume from the side.
                    Vector3 tip = axis + dir * l * .9f;
                    float face = R() * 360;
                    Vector3 across = Quaternion.Euler(0, face, 0) * Vector3.right;
                    float s = .9f + R() * .5f;
                    StrataKit.Card(b, tip - Vector3.up * s * .25f, (Vector3.up * .85f + dir * .3f).normalized * s, across * s * .9f, spray, crown);
                }
            }
            Vector3 top = Axis(height);
            for (int k = 0; k < 2; k++)
            {
                Vector3 across = Quaternion.Euler(0, k * 90 + R() * 30, 0) * Vector3.right;
                StrataKit.Card(b, top - Vector3.up * 1.1f, Vector3.up * 2.1f, across * 1.4f, spray, top - Vector3.up * 2);
            }
            var result = (trunk, b.Build(key, false));
            plants[key] = result;
            return result;
        }

        // An encino (oak) about 9 m tall: short trunk, a few limbs and a rounded crown of leaf clusters.
        private static (Mesh trunk, Mesh crown) Oak(int variant)
        {
            string key = $"encino-{variant}";
            if (plants.TryGetValue(key, out var found))
                return found;
            var r = new System.Random(1300 + variant * 11);
            float R() => (float)r.NextDouble();
            var trunkParts = new List<MeshKit.Part>();
            var stem = new[] { new Vector3(0, -.4f, 0), new Vector3((R() - .5f) * .3f, 1.2f, (R() - .5f) * .3f), new Vector3((R() - .5f) * .5f, 2.6f, (R() - .5f) * .5f) };
            trunkParts.Add(new MeshKit.Part(MeshKit.Tube($"encino-tronco-{variant}", stem, .3f, 8, .2f), Matrix4x4.identity));
            var b = new StrataKit.Builder();
            Rect leaves = Cell(2);
            var crown = new Vector3(0, 5.6f, 0);
            int limbs = 4 + r.Next(2);
            var clumps = new List<Vector3> { crown + new Vector3(0, 1.4f, 0) };
            for (int i = 0; i < limbs; i++)
            {
                float a = (i * 360f / limbs + R() * 40) * Mathf.Deg2Rad;
                var end = new Vector3(Mathf.Cos(a) * (1.8f + R() * 1.2f), 4.2f + R() * 2.2f, Mathf.Sin(a) * (1.8f + R() * 1.2f));
                var limb = new[] { stem[2], Vector3.Lerp(stem[2], end, .5f) + Vector3.up * .5f, end };
                trunkParts.Add(new MeshKit.Part(MeshKit.Tube($"encino-rama-{variant}-{i}", limb, .16f, 6, .05f), Matrix4x4.identity));
                clumps.Add(end + Vector3.up * .3f);
            }
            foreach (Vector3 clump in clumps)
                for (int c = 0; c < 16; c++)
                {
                    Vector3 offset = Random3(r) * 1.35f;
                    Vector3 at = clump + offset;
                    Quaternion turn = Quaternion.Euler((R() - .5f) * 110, R() * 360, (R() - .5f) * 40);
                    float s = 1.7f + R() * .8f;
                    StrataKit.Card(b, at - turn * Vector3.up * s * .5f, turn * Vector3.up * s, turn * Vector3.right * s, leaves, crown, .75f);
                }
            var result = (MeshKit.Combine(trunkParts, $"encino-tronco-{variant}"), b.Build(key, false));
            plants[key] = result;
            return result;
        }

        private static Vector3 Random3(System.Random r)
        {
            Vector3 v;
            do
                v = new Vector3((float)r.NextDouble() * 2 - 1, (float)r.NextDouble() * 2 - 1, (float)r.NextDouble() * 2 - 1);
            while (v.sqrMagnitude > 1);
            return v;
        }

        // A low shrub of leaf clusters (scrub oak, manzanita) without a visible trunk.
        private static Mesh Shrub(int variant)
        {
            string key = $"matorral-{variant}";
            if (plants.TryGetValue(key, out var found))
                return found.Item2;
            var r = new System.Random(1400 + variant);
            var b = new StrataKit.Builder();
            var center = new Vector3(0, .7f, 0);
            for (int c = 0; c < 16; c++)
            {
                Vector3 at = center + Vector3.Scale(Random3(r), new Vector3(1.1f, .6f, 1.1f));
                Quaternion turn = Quaternion.Euler(((float)r.NextDouble() - .5f) * 100, (float)r.NextDouble() * 360, 0);
                float s = 1 + (float)r.NextDouble() * .5f;
                StrataKit.Card(b, at - turn * Vector3.up * s * .5f, turn * Vector3.up * s, turn * Vector3.right * s, Cell(2), center, .7f);
            }
            Mesh mesh = b.Build(key, false);
            plants[key] = (null, mesh);
            return mesh;
        }

        // Crossed cards of bunch grass, or sotol when tinted blue-green and spread into a ball.
        private static Mesh Tuft(int variant, bool sotol)
        {
            string key = $"{(sotol ? "sotol" : "zacate")}-{variant}";
            if (plants.TryGetValue(key, out var found))
                return found.Item2;
            var r = new System.Random(1500 + variant + (sotol ? 50 : 0));
            var b = new StrataKit.Builder();
            int cards = sotol ? 11 : 3;
            for (int c = 0; c < cards; c++)
            {
                float yaw = c * 180f / cards + (float)r.NextDouble() * 25;
                float tilt = sotol ? (c < 3 ? 0 : 35 + (float)r.NextDouble() * 35) : (float)r.NextDouble() * 12;
                Quaternion turn = Quaternion.Euler(0, yaw + (sotol && c >= 3 ? (float)r.NextDouble() * 360 : 0), tilt);
                float s = sotol ? 1.5f : .75f;
                StrataKit.Card(b, Vector3.down * .05f, turn * Vector3.up * s, turn * Vector3.forward * s, Cell(3), Vector3.up * .3f, .4f);
            }
            Mesh mesh = b.Build(key, false);
            plants[key] = (null, mesh);
            return mesh;
        }

        // A maguey: three rings of thick channelled leaves with toothed margins and a dark terminal spine.
        private static Mesh Agave(int variant)
        {
            string key = $"agave-{variant}";
            if (plants.TryGetValue(key, out var found))
                return found.Item2;
            var r = new System.Random(1600 + variant);
            float R() => (float)r.NextDouble();
            var b = new StrataKit.Builder();
            (int count, float rise, float length)[] rings = { (6, 72, .75f), (8, 48, 1), (10, 24, 1.15f) };
            foreach (var (count, rise, length) in rings)
            {
                float phase = R() * 360;
                for (int k = 0; k < count; k++)
                {
                    float yaw = (phase + k * 360f / count + (R() - .5f) * 15) * Mathf.Deg2Rad;
                    float elevation = (rise + (R() - .5f) * 12) * Mathf.Deg2Rad;
                    float l = length * (.85f + R() * .3f);
                    var horizontal = new Vector3(Mathf.Cos(yaw), 0, Mathf.Sin(yaw));
                    Vector3 side = Vector3.Cross(Vector3.up, horizontal);
                    const int steps = 6;
                    int start = b.Count;
                    var spine = new Vector3[steps + 1];
                    Vector3 p = horizontal * .05f;
                    for (int s = 0; s <= steps; s++)
                    {
                        float t = (float)s / steps;
                        float e = elevation - t * t * .5f * (1 - elevation / 1.4f);
                        spine[s] = p;
                        p += (horizontal * Mathf.Cos(e) + Vector3.up * Mathf.Sin(e)) * l / steps;
                    }
                    for (int face = 0; face < 2; face++)
                        for (int s = 0; s <= steps; s++)
                        {
                            float t = (float)s / steps;
                            float w = .11f * Mathf.Pow(1 - t, .7f) * (1 + .4f * Mathf.Sin(t * Mathf.PI)) * (length / 1.1f);
                            Vector3 dir = s < steps ? (spine[s + 1] - spine[s]).normalized : (spine[s] - spine[s - 1]).normalized;
                            Vector3 normal = Vector3.Cross(dir, side).normalized;
                            if (normal.y < 0)
                                normal = -normal;
                            Vector3 channel = -normal * w * .35f;
                            float back = face == 0 ? 0 : -.012f;
                            b.Add(spine[s] - side * w + normal * back, default, new Vector2(0, t), face == 0 ? normal : -normal);
                            b.Add(spine[s] + channel + normal * back, default, new Vector2(.5f, t), face == 0 ? normal : -normal);
                            b.Add(spine[s] + side * w + normal * back, default, new Vector2(1, t), face == 0 ? normal : -normal);
                        }
                    int rowsPerFace = (steps + 1) * 3;
                    for (int s = 0; s < steps; s++)
                        for (int c = 0; c < 2; c++)
                        {
                            int a = start + s * 3 + c, a2 = a + 3;
                            b.Triangle(a, a2, a + 1);
                            b.Triangle(a + 1, a2, a2 + 1);
                            int u = a + rowsPerFace, u2 = u + 3;
                            b.Triangle(u, u + 1, u2);
                            b.Triangle(u + 1, u2 + 1, u2);
                        }
                }
            }
            Mesh mesh = b.Build(key, false);
            plants[key] = (null, mesh);
            return mesh;
        }

        // Far-away crowns for the forest beyond the rim and the ledges inside the canyon: a lumpy cone for pines
        // or a lumpy dome for broadleaf trees, shaded with a plain foliage color.
        private static Mesh Crown(int variant, bool cone)
        {
            string key = $"copa-lejana-{variant}-{cone}";
            if (plants.TryGetValue(key, out var found))
                return found.Item2;
            var b = new StrataKit.Builder();
            const int around = 9;
            float[] heights = cone ? new[] { 0, .12f, .35f, .6f, .82f, 1 } : new[] { 0, .2f, .45f, .7f, .9f, 1 };
            float[] radii = cone ? new[] { .05f, .5f, .4f, .27f, .13f, 0 } : new[] { .15f, .48f, .52f, .44f, .26f, 0 };
            for (int h = 0; h < heights.Length; h++)
                for (int k = 0; k < around; k++)
                {
                    float a = (k + (h % 2) * .5f) / around * Mathf.PI * 2;
                    float lump = .75f + .5f * MeshKit.Noise3(new Vector3(Mathf.Cos(a) * 2, heights[h] * 3, Mathf.Sin(a) * 2 + variant * 3), 1700);
                    b.Add(new Vector3(Mathf.Cos(a) * radii[h] * lump, heights[h], Mathf.Sin(a) * radii[h] * lump));
                }
            for (int h = 0; h < heights.Length - 1; h++)
                for (int k = 0; k < around; k++)
                {
                    int a = h * around + k, a1 = h * around + (k + 1) % around, c = (h + 1) * around + k, c1 = (h + 1) * around + (k + 1) % around;
                    b.Triangle(a, c, a1);
                    b.Triangle(a1, c, c1);
                }
            Mesh mesh = b.Build(key);
            plants[key] = (null, mesh);
            return mesh;
        }

        // ---------- Placement ----------

        internal sealed class FloraMaterials
        {
            public Material Bark, RedBark, Needles, Leaves, Madrono, Sotol, Grass, Agave, FarPine, FarOak, FarDry, Rock;
        }

        public static FloraMaterials Flora(Material rock)
        {
            Texture2D atlas = SierraAtlas();
            Surface agave = Surfaces.Bake("barranca-maguey", 256, .3f, (float u, float v, ref Texel t) =>
            {
                float margin = Surfaces.Smooth(.1f, .03f, Mathf.Min(u, 1 - u));
                float tooth = margin * (1 - Surfaces.Smooth(.12f, .35f, Mathf.Abs(Mathf.Repeat(v * 14, 1) - .5f) * 2)) * Surfaces.Smooth(.05f, .2f, v);
                float spine = Surfaces.Smooth(.9f, .97f, v);
                float streak = Surfaces.Fbm(u, v, 8, 2, 1610, 3);
                var leaf = new Color(.38f, .5f, .45f) * (.85f + streak * .3f) * (.75f + .25f * Surfaces.Smooth(0, .35f, v));
                leaf = Color.Lerp(leaf, new Color(.72f, .66f, .4f), margin * .55f);
                leaf = Color.Lerp(leaf, new Color(.25f, .15f, .1f), Mathf.Max(tooth * .9f, spine));
                t.Color = leaf;
                t.Height = (1 - Mathf.Abs(u - .5f) * 2) * .002f + streak * .0005f;
                t.Smoothness = .42f - spine * .2f;
            }, tile: false);
            return new FloraMaterials
            {
                Bark = Visuals.Surface(Surfaces.Bark(Visuals.Hex("6E4E3A"), 1201, 1.2f), new Vector2(2, .8f)),
                RedBark = Visuals.Surface(Surfaces.Bark(Visuals.Hex("9A4A30"), 1202, 2.5f), new Vector2(2, .5f)),
                Needles = Visuals.Foliage(atlas, Color.white, .42f),
                Leaves = Visuals.Foliage(atlas, new Color(.95f, .97f, .9f), .42f),
                Madrono = Visuals.Foliage(atlas, new Color(1.15f, 1.18f, .95f), .42f),
                Sotol = Visuals.Foliage(atlas, new Color(.7f, .95f, .95f), .42f),
                Grass = Visuals.Foliage(atlas, Color.white, .4f),
                Agave = Visuals.Surface(agave, null, null, 1, 1),
                FarPine = Visuals.Paint(Visuals.Hex("26382A"), .1f),
                FarOak = Visuals.Paint(Visuals.Hex("3C4A2A"), .1f),
                FarDry = Visuals.Paint(Visuals.Hex("5C5836"), .1f),
                Rock = rock
            };
        }

        public static void Pine(Decor.Batch batch, FloraMaterials m, Vector3 foot, float scale, float yaw, int variant, bool shadows = true)
        {
            var (trunk, crown) = Pine(variant % 6);
            Quaternion turn = Quaternion.Euler(0, yaw, 0);
            batch.Add(trunk, m.Bark, foot, turn, Vector3.one * scale, shadows);
            batch.Add(crown, m.Needles, foot, turn, Vector3.one * scale, shadows);
        }

        public static void Oak(Decor.Batch batch, FloraMaterials m, Vector3 foot, float scale, float yaw, int variant, bool madrono = false,
            bool shadows = true)
        {
            var (trunk, crown) = Oak(variant % 4);
            Quaternion turn = Quaternion.Euler(0, yaw, 0);
            batch.Add(trunk, madrono ? m.RedBark : m.Bark, foot, turn, Vector3.one * scale, shadows);
            batch.Add(crown, madrono ? m.Madrono : m.Leaves, foot, turn, Vector3.one * scale, shadows);
        }

        public static void Agave(Decor.Batch batch, FloraMaterials m, Vector3 foot, float scale, float yaw, int variant) =>
            batch.Add(Agave(variant % 3), m.Agave, foot, Quaternion.Euler(0, yaw, 0), Vector3.one * scale);

        public static void Sotol(Decor.Batch batch, FloraMaterials m, Vector3 foot, float scale, float yaw, int variant, bool stalk)
        {
            batch.Add(Tuft(variant % 2, true), m.Sotol, foot, Quaternion.Euler(0, yaw, 0), Vector3.one * scale, false);
            if (!stalk)
                return;
            float h = (2.6f + variant % 3 * .5f) * scale;
            // Built around the origin and placed at the foot: the tube cache is keyed by shape, not position.
            var path = new[] { Vector3.up * .3f, new Vector3(.05f, h * .5f, .03f), new Vector3(.12f, h, .06f) };
            batch.Add(MeshKit.Tube($"sotol-vara-{variant % 3}-{scale:F2}", path, .025f * scale, 5, .015f * scale), m.Bark, foot, Quaternion.identity, Vector3.one);
            batch.Add(MeshKit.Capsule(.09f, .7f, 6, 2), m.FarDry, foot + path[2] - Vector3.up * .45f * scale, Quaternion.identity, Vector3.one * scale, false);
        }

        public static void Grass(Decor.Batch batch, FloraMaterials m, Vector3 foot, float scale, float yaw, int variant) =>
            batch.Add(Tuft(variant % 3, false), m.Grass, foot, Quaternion.Euler(0, yaw, 0), Vector3.one * scale, false);

        public static void Shrub(Decor.Batch batch, FloraMaterials m, Vector3 foot, float scale, float yaw, int variant) =>
            batch.Add(Shrub(variant % 4), m.Leaves, foot, Quaternion.Euler(0, yaw, 0), Vector3.one * scale, false);

        // Batches split into 70 m cells so whatever is off screen is culled, and only plants near the lookouts
        // cast shadows (the shadow cascades end 55 m from the camera anyway).
        private sealed class Cells
        {
            private readonly Dictionary<(int, int, bool), Decor.Batch> batches = new();

            public Decor.Batch At(Vector3 p, out bool shadows)
            {
                shadows = new Vector2(p.x, p.z).magnitude < 75;
                var key = (Mathf.FloorToInt(p.x / 70), Mathf.FloorToInt(p.z / 70), shadows);
                if (!batches.TryGetValue(key, out Decor.Batch batch))
                    batches[key] = batch = new Decor.Batch();
                return batch;
            }

            public void Build(Transform parent, string name)
            {
                foreach (var pair in batches)
                    pair.Value.Build(parent, name);
            }
        }

        // The forest on both rims, the scrub on the canyon ledges and the trees by the river.
        public static void Forest(Transform parent, FloraMaterials m)
        {
            var cells = new Cells();
            var far = new Cells();
            var random = new System.Random(1900);
            float R() => (float)random.NextDouble();
            for (int s = 0; s < 2; s++)
            {
                int side = s == 0 ? -1 : 1;
                // Rim forest, detailed where the camera can see it: denser away from the edge, with clearings.
                for (float z = -50; z < 150; z += 6.5f)
                    for (float away = 3; away < 66; away += 6.5f)
                    {
                        float zz = z + (R() - .5f) * 6, aa = away + (R() - .5f) * 6;
                        if (aa < 2.2f)
                            continue;
                        float density = StrataKit.Smooth(2, 16, aa) * .4f + .45f;
                        if (StrataKit.Fbm(zz / 45, aa / 45 + side * 10, 91) < .38f)
                            density *= .25f;
                        if (R() > density)
                            continue;
                        Vector3 foot = RimPoint(zz, side, aa) + Vector3.down * .35f;
                        Decor.Batch batch = cells.At(foot, out bool shadows);
                        float roll = R(), yaw = R() * 360;
                        // Keep tall trees out of the foreground between the camera and the lookouts.
                        float size = zz < -6 ? .55f : 1;
                        if (roll < .62f)
                            Pine(batch, m, foot, (.7f + R() * .55f) * size * (aa < 8 ? .8f : 1), yaw, random.Next(6), shadows);
                        else if (roll < .92f)
                            Oak(batch, m, foot, (.7f + R() * .45f) * size, yaw, random.Next(4), false, shadows);
                        else
                            Oak(batch, m, foot, (.6f + R() * .3f) * size, yaw, random.Next(4), true, shadows);
                    }
                // Undergrowth and rocks along the rim edge.
                for (float z = -50; z < 150; z += .9f)
                {
                    float aa = Mathf.Pow(R(), 1.4f) * 22 + .5f;
                    Vector3 foot = RimPoint(z + (R() - .5f) * 1.5f, side, aa);
                    Decor.Batch batch = cells.At(foot, out bool shadows);
                    float roll = R();
                    if (roll < .5f)
                        Grass(batch, m, foot, .7f + R() * .7f, R() * 360, random.Next(3));
                    else if (roll < .57f)
                        Agave(batch, m, foot + Vector3.down * .1f, .6f + R() * .5f, R() * 360, random.Next(3));
                    else if (roll < .63f)
                        Sotol(batch, m, foot + Vector3.down * .1f, .8f + R() * .4f, R() * 360, random.Next(4), R() < .5f);
                    else if (roll < .73f)
                        Shrub(batch, m, foot + Vector3.down * .2f, .6f + R() * .6f, R() * 360, random.Next(4));
                    else if (roll < .79f)
                    {
                        float size = .5f + R() * 1.4f;
                        batch.Add(MeshKit.Rock(1950 + random.Next(8), .4f, 2, .35f), m.Rock, foot + Vector3.down * size * .2f,
                            Quaternion.Euler(R() * 20, R() * 360, R() * 20), new Vector3(size * 1.3f, size * .8f, size), shadows, -1,
                            new Vector4(.1f, -.2f, (R() - .5f) * .15f, (R() - .5f) * 30));
                    }
                }
                // Distant forest: plain crowns.
                for (float z = -160; z < 430; z += 11)
                    for (float away = 20; away < 280; away += 11)
                    {
                        float zz = z + (R() - .5f) * 10, aa = away + (R() - .5f) * 10;
                        if (aa < 66 && zz > -50 && zz < 150)
                            continue;
                        if (StrataKit.Fbm(zz / 60, aa / 60 + side * 20, 92) < .36f || R() > .8f)
                            continue;
                        Vector3 foot = RimPoint(zz, side, aa) + Vector3.down * .5f;
                        bool cone = R() < .7f;
                        float w = cone ? 4 + R() * 2 : 6 + R() * 3, h = cone ? 11 + R() * 7 : 7 + R() * 3;
                        far.At(foot, out _).Add(Crown(random.Next(5), cone), cone ? m.FarPine : m.FarOak, foot, Quaternion.Euler(0, R() * 360, 0),
                            new Vector3(w, h, w), false);
                    }
            }
            // Scrub on the soft ledges inside the canyon and clinging to the cliffs near the bridge.
            float[] zs = Columns();
            for (int s = 0; s < 2; s++)
            {
                int side = s == 0 ? -1 : 1;
                for (int c = 0; c < zs.Length; c += 2)
                {
                    Vector3[] column = wallPoints[s][c];
                    bool[] soft = wallSlopes[s][c];
                    for (int r = 1; r < column.Length - 1; r++)
                    {
                        Vector3 p = column[r];
                        if (p.y < BedY(p.z) + 1.5f)
                            continue;
                        bool ledge = soft[r];
                        float chance = ledge ? .13f : Mathf.Abs(p.z) < 70 ? .012f : .003f;
                        if (R() > chance)
                            continue;
                        Vector3 into = new Vector3(-side, 0, 0) * .2f;
                        Decor.Batch batch = cells.At(p, out bool shadows);
                        if (ledge && R() < (p.magnitude < 140 ? .3f : .12f))
                            Oak(batch, m, p + Vector3.down * .4f, .45f + R() * .35f, R() * 360, random.Next(4), false, shadows);
                        else
                            Shrub(batch, m, p + into, (p.magnitude < 110 ? .6f : 1.3f) + R() * 1.2f, R() * 360, random.Next(4));
                    }
                }
            }
            // Riverside trees: sabinos and wild figs along the banks.
            for (float z = -120; z < 560; z += 10)
                for (int side = -1; side <= 1; side += 2)
                {
                    if (R() > .45f)
                        continue;
                    float zz = z + (R() - .5f) * 6;
                    var foot = new Vector3(Center(zz) + side * (HalfBottom(zz) + .8f + R() * 2.5f), WaterY(zz) - .3f, zz);
                    Oak(cells.At(foot, out _), m, foot, .7f + R() * .4f, R() * 360, random.Next(4), false, false);
                }
            cells.Build(parent, "Bosque de pino y encino");
            far.Build(parent, "Bosque lejano");
        }
    }
}
