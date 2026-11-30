using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using UnityEngine;

namespace GangFight
{
    // Geometry for one material: quads, boxes and copies of cached meshes, merged into a single mesh.
    internal sealed class AzoteaGeo
    {
        private readonly List<Vector3> vertices = new();
        private readonly List<Vector3> normals = new();
        private readonly List<Vector2> uvs = new();
        private readonly List<int> triangles = new();
        private static readonly List<Vector3> cacheV = new(), cacheN = new();
        private static readonly List<Vector2> cacheU = new();
        private static readonly List<int> cacheT = new();

        public int Count => vertices.Count;

        // Corners as seen from the front: bottom-left, bottom-right, top-right, top-left.
        public void Quad(Vector3 bl, Vector3 br, Vector3 tr, Vector3 tl, Vector2 uvMin, Vector2 uvMax)
        {
            int s = vertices.Count;
            Vector3 normal = Vector3.Cross(tl - bl, br - bl).normalized;
            vertices.Add(bl);
            vertices.Add(br);
            vertices.Add(tr);
            vertices.Add(tl);
            for (int i = 0; i < 4; i++)
                normals.Add(normal);
            uvs.Add(uvMin);
            uvs.Add(new Vector2(uvMax.x, uvMin.y));
            uvs.Add(uvMax);
            uvs.Add(new Vector2(uvMin.x, uvMax.y));
            triangles.Add(s);
            triangles.Add(s + 3);
            triangles.Add(s + 1);
            triangles.Add(s + 1);
            triangles.Add(s + 3);
            triangles.Add(s + 2);
        }

        // Like Quad with an explicit UV per corner.
        public void Quad(Vector3 bl, Vector3 br, Vector3 tr, Vector3 tl, Vector2 uvBl, Vector2 uvBr, Vector2 uvTr, Vector2 uvTl)
        {
            int s = vertices.Count;
            Quad(bl, br, tr, tl, Vector2.zero, Vector2.one);
            uvs[s] = uvBl;
            uvs[s + 1] = uvBr;
            uvs[s + 2] = uvTr;
            uvs[s + 3] = uvTl;
        }

        // A flat rectangle centered at `center`, spanning `right` (half width) and `up` (half height).
        public void Panel(Vector3 center, Vector3 right, Vector3 up, Rect uv) =>
            Quad(center - right - up, center + right - up, center + right + up, center - right + up, uv.min, uv.max);

        // A box whose faces are mapped in metres / tile (world aligned, so neighbors continue the texture).
        // skip is a bitmask of faces to leave out: 1 -X, 2 +X, 4 -Y, 8 +Y, 16 -Z, 32 +Z.
        public void Box(Vector3 center, Vector3 size, Quaternion rotation, float tile, Vector2 offset, int skip = 0)
        {
            Vector3 h = size * .5f;
            for (int f = 0; f < 6; f++)
            {
                if ((skip & (1 << f)) != 0)
                    continue;
                Vector3 n = f switch { 0 => Vector3.left, 1 => Vector3.right, 2 => Vector3.down, 3 => Vector3.up, 4 => Vector3.back, _ => Vector3.forward };
                Vector3 u = f is 2 or 3 ? Vector3.forward : Vector3.up;
                Vector3 r = Vector3.Cross(n, u);
                float hn = Mathf.Abs(Vector3.Dot(h, n)), hr = Mathf.Abs(Vector3.Dot(h, r)), hu = Mathf.Abs(Vector3.Dot(h, u));
                Vector3 N = rotation * n, R = rotation * r, U = rotation * u;
                Vector3 c = center + N * hn;
                Vector3 bl = c - R * hr - U * hu, tr = c + R * hr + U * hu;
                Vector2 a = Vector2.zero, b = Vector2.one;
                if (tile > 0)
                {
                    a = new Vector2(Vector3.Dot(bl, R), Vector3.Dot(bl, U)) / tile + offset;
                    b = new Vector2(Vector3.Dot(tr, R), Vector3.Dot(tr, U)) / tile + offset;
                }
                Quad(bl, c + R * hr - U * hu, tr, c - R * hr + U * hu, a, b);
            }
        }

        // Copies a cached mesh; uvScale zero collapses the UVs onto one palette cell at uvOffset.
        public void Add(Mesh mesh, Matrix4x4 pose, Vector2 uvScale, Vector2 uvOffset)
        {
            mesh.GetVertices(cacheV);
            mesh.GetNormals(cacheN);
            mesh.GetUVs(0, cacheU);
            mesh.GetTriangles(cacheT, 0);
            int s = vertices.Count;
            Matrix4x4 normalMatrix = pose.inverse.transpose;
            bool mirrored = pose.determinant < 0;
            for (int i = 0; i < cacheV.Count; i++)
            {
                vertices.Add(pose.MultiplyPoint3x4(cacheV[i]));
                normals.Add(i < cacheN.Count ? normalMatrix.MultiplyVector(cacheN[i]).normalized : Vector3.up);
                uvs.Add(i < cacheU.Count ? Vector2.Scale(cacheU[i], uvScale) + uvOffset : uvOffset);
            }
            for (int i = 0; i < cacheT.Count; i += 3)
            {
                triangles.Add(s + cacheT[i]);
                triangles.Add(s + cacheT[mirrored ? i + 2 : i + 1]);
                triangles.Add(s + cacheT[mirrored ? i + 1 : i + 2]);
            }
        }

        public void Add(Mesh mesh, Vector3 position, Quaternion rotation, Vector3 scale) =>
            Add(mesh, Matrix4x4.TRS(position, rotation, scale), Vector2.one, Vector2.zero);

        public Mesh Build(string name)
        {
            var mesh = new Mesh { name = name };
            if (vertices.Count > 65000)
                mesh.indexFormat = UnityEngine.Rendering.IndexFormat.UInt32;
            mesh.SetVertices(vertices);
            mesh.SetNormals(normals);
            mesh.SetUVs(0, uvs);
            mesh.SetTriangles(triangles, 0);
            mesh.RecalculateTangents();
            mesh.RecalculateBounds();
            return mesh;
        }
    }

    // One AzoteaGeo per material, built into one renderer each.
    internal sealed class AzoteaGeoSet
    {
        private readonly Dictionary<Material, AzoteaGeo> groups = new();
        private readonly AzoteaGeo sink = new();

        public AzoteaGeo this[Material material]
        {
            get
            {
                if (!material)
                    return sink;
                if (!groups.TryGetValue(material, out AzoteaGeo geo))
                    groups[material] = geo = new AzoteaGeo();
                return geo;
            }
        }

        public int Vertices
        {
            get
            {
                int count = 0;
                foreach (var pair in groups)
                    count += pair.Value.Count;
                return count;
            }
        }

        public void Build(Transform parent, string name, bool shadows)
        {
            foreach (var pair in groups)
                if (pair.Value.Count > 0)
                    Visuals.Mesh(name, pair.Value.Build(name), parent, Vector3.zero, Vector3.one, pair.Key, shadows);
            groups.Clear();
        }
    }

    // Procedural materials for the Mexico City rooftop: the roof itself, stucco, brick and block walls, window and
    // shop-front atlases, the street, the talavera dome, painted signs and billboards.
    internal static class AzoteaKit
    {
        internal static Color Mix(Color a, Color b, float t) => Color.LerpUnclamped(a, b, Mathf.Clamp01(t));

        // Parses "RRGGBB" without touching the engine, so texture lambdas can call it from worker threads.
        internal static Color Hx(string hex)
        {
            static int Digit(char c) => c <= '9' ? c - '0' : (c | 32) - 'a' + 10;
            int Byte(int i) => Digit(hex[i]) * 16 + Digit(hex[i + 1]);
            return new Color(Byte(0) / 255f, Byte(2) / 255f, Byte(4) / 255f, 1);
        }
        internal static Color Shade(Color c, float k) => new(c.r * k, c.g * k, c.b * k, 1);
        private static float Unit(uint h, int shift) => ((h >> shift) & 255) / 255f;
        private static float S(float a, float b, float x) => Surfaces.Smooth(a, b, x);
        // Signed distance to an axis-aligned rectangle (negative inside), Chebyshev style.
        private static float Box(float x, float y, float x0, float y0, float x1, float y1) =>
            Mathf.Max(Mathf.Max(x0 - x, x - x1), Mathf.Max(y0 - y, y - y1));
        private static float Cover(float d, float px) => Mathf.Clamp01(.5f - d / px);
        private static Color C(float r, float g, float b) => new(r, g, b, 1);

        // Distance from p to segment ab.
        private static float Segment(Vector2 p, Vector2 a, Vector2 b)
        {
            Vector2 pa = p - a, ba = b - a;
            float h = Mathf.Clamp01(Vector2.Dot(pa, ba) / Mathf.Max(1e-6f, ba.sqrMagnitude));
            return (pa - ba * h).magnitude;
        }

        private static Mesh box;

        // A plain 24-vertex unit cube for small things seen from afar.
        public static Mesh SimpleBox()
        {
            if (box)
                return box;
            var geo = new AzoteaGeo();
            geo.Box(Vector3.zero, Vector3.one, Quaternion.identity, 0, Vector2.zero);
            return box = geo.Build("caja-simple");
        }

        // Neutral waterproofing for the city roofs (tinted per material): roller strokes, seams, repairs,
        // peeled spots and puddles.
        public static Surface RoofCoat() =>
            Surfaces.Bake("azotea-impermeabilizante", 256, 6, (float u, float v, ref Texel t) =>
            {
                float broad = Surfaces.Fbm(u, v, 3, 951, 4);
                float grain = Surfaces.Fbm(u, v, 64, 952, 2);
                float strokes = Surfaces.Fbm(u, v, 6, 48, 953, 3);
                Surfaces.Cells(u, v, 4, 4, 954, out float f1, out float f2, out uint id, out _);
                bool patch = (id & 7) == 0;
                float patchEdge = (1 - S(0, .02f, f2 - f1)) * .5f;
                float peel = S(.75f, .79f, Surfaces.Fbm(u, v, 5, 955, 5));
                float wet = S(.7f, .76f, 1 - Surfaces.Fbm(u, v, 2, 956, 4)) * .35f;
                float seam = 1 - S(0, .008f, Mathf.Abs(Mathf.Repeat(v * 6, 1) - .5f) * .166f);
                Color c = Shade(C(.86f, .86f, .86f), .84f + broad * .24f + (strokes - .5f) * .1f);
                if (patch)
                    c = Shade(c, 1.06f);
                c = Mix(c, Shade(c, .8f), patchEdge * .5f + seam * .25f);
                c = Mix(c, Shade(C(.62f, .61f, .59f), .85f + grain * .3f), peel);
                c = Mix(c, Shade(c, .6f), S(.4f, .1f, broad) * .4f);
                c = Mix(c, Shade(c, .55f), wet);
                t.Color = c;
                t.Height = Mathf.Lerp((1 - peel) * .0015f + strokes * .0004f + grain * .0003f - patchEdge * .0008f + seam * .0005f, .0006f, wet);
                t.Smoothness = Mathf.Lerp(.32f + grain * .1f - peel * .18f, .9f, wet);
            });

        // ---------- The fighting roof: one unique 13 x 10 m map ----------

        // Faded red waterproofing laid in strips over the mesh, older and newer coats, white and cement patches,
        // cracks sealed with tar, a worn path from the stairwell door, puddles at the low spots, grime along the
        // parapets, rust under the tank stand and the mast, and the drain in the corner.
        public static Surface RoofPlan()
        {
            var cracks = new List<Vector2[]>
            {
                Wiggle(new Vector2(-.3f, -4.8f), new Vector2(-.1f, 4.8f), 18, .18f, 3),
                Wiggle(new Vector2(-6.2f, -1.6f), new Vector2(-2.6f, -4.75f), 12, .14f, 5),
                Wiggle(new Vector2(2.1f, 4.75f), new Vector2(3.9f, 1.2f), 10, .12f, 7),
                Wiggle(new Vector2(6.25f, -2.2f), new Vector2(3.8f, -3.3f), 8, .1f, 9),
                Wiggle(new Vector2(-4.6f, .4f), new Vector2(-6.25f, 2.0f), 6, .08f, 11)
            };
            var crackBounds = new List<Rect>();
            foreach (Vector2[] line in cracks)
            {
                Vector2 min = line[0], max = line[0];
                foreach (Vector2 q in line)
                {
                    min = Vector2.Min(min, q);
                    max = Vector2.Max(max, q);
                }
                crackBounds.Add(Rect.MinMaxRect(min.x - .08f, min.y - .08f, max.x + .08f, max.y + .08f));
            }
            Vector2[] path = { new(-4.3f, 1.4f), new(-3.2f, .2f), new(-.6f, -1.2f), new(2.2f, -1.6f), new(5.6f, -.2f), new(6.4f, 0) };
            Vector2[] path2 = { new(-3.2f, .2f), new(-5.4f, -2.2f) };
            Vector2[] legs = { new(3.25f, 2.75f), new(5.55f, 2.75f), new(3.25f, 3.85f), new(5.55f, 3.85f) };
            (Vector2 center, Vector2 radius, int seed)[] puddles =
            {
                (new Vector2(-3.7f, -3.55f), new Vector2(.95f, .45f), 911), (new Vector2(-5.55f, 3.95f), new Vector2(.7f, .5f), 912),
                (new Vector2(5.3f, 1.35f), new Vector2(.5f, .32f), 913), (new Vector2(2.6f, -3.9f), new Vector2(.55f, .28f), 914)
            };
            float[] broadField = Field(96, 74, (u, v) => Surfaces.Fbm(u, v, 4, 3, 901, 4));
            float[] midField = Field(256, 198, (u, v) => Surfaces.Fbm(u, v, 13, 10, 902, 3));
            float[] coatField = Field(64, 50, (u, v) => Surfaces.Fbm(u, v, 3, 2, 905, 3));
            float[] strokeField = Field(64, 640, (u, v) => Surfaces.Fbm(u, v, 6, 60, 904, 2));
            return Surfaces.Bake("azotea-plano-v3", 1024, 13, (float u, float v, ref Texel t) =>
            {
                float x = (u - .5f) * 13, z = (v - .5f) * 10;
                var p = new Vector2(x, z);
                float broad = Lookup(broadField, 96, 74, u, v);
                float mid = Lookup(midField, 256, 198, u, v);
                float grain = Surfaces.Hash((int)(u * 1024), (int)(v * 1024), 903) * .6f + Surfaces.Hash((int)(u * 512), (int)(v * 512), 904) * .4f;
                float strokes = Lookup(strokeField, 64, 640, u, v);
                // Coats: an old chalky sun-bleached layer, the main faded red and a newer deeper red, in broad patches.
                Color coat = Mix(C(.66f, .45f, .38f), C(.76f, .6f, .53f), S(.48f, .68f, broad));
                coat = Mix(coat, C(.6f, .35f, .29f), S(.62f, .74f, Lookup(coatField, 64, 50, u, v)) * .8f);
                coat = Shade(coat, .9f + mid * .14f + (strokes - .5f) * .08f) * (.96f + grain * .08f);
                float height = mid * .0012f + strokes * .0003f + grain * .0002f;
                float smooth = .24f + grain * .08f;
                // Mesh strips 1.05 m wide along X: a raised overlap and a fine step at each seam.
                float seamZ = Mathf.Repeat(z + 5 - .1f, 1.05f);
                float overlap = S(.0f, .012f, seamZ) * S(.1f, .085f, seamZ);
                coat = Mix(coat, Shade(coat, .93f), overlap * .5f);
                coat = Mix(coat, Shade(coat, .78f), (1 - S(.0f, .01f, seamZ)) * .5f);
                height += overlap * .0008f;
                // Worn path from the stairwell door: the coat is gone and the fabric and cement show.
                float route = Mathf.Min(Polyline(p, path), Polyline(p, path2));
                if (route < .8f)
                {
                    float wear = S(.75f, .15f, route) * S(.35f, .65f, Surfaces.Fbm(u, v, 26, 20, 906, 3) + (1 - S(0, .9f, route)) * .2f);
                    Color fabric = Shade(C(.64f, .61f, .56f), .85f + grain * .3f);
                    Color cement = Shade(C(.58f, .57f, .54f), .8f + mid * .3f);
                    coat = Mix(coat, Mix(fabric, cement, S(.55f, .8f, mid + strokes * .3f)), wear);
                    height -= wear * .0006f;
                    smooth = Mathf.Lerp(smooth, .18f, wear);
                }
                // Patches: newer red, white elastomeric and gray cement, with crisp brushed edges.
                float patchRed = Cover(Box(x, z, -3.3f, 2.1f, -1.3f, 3.7f) + (mid - .5f) * .12f, .02f);
                float patchWhite = Cover(Box(x, z, .5f, 2.7f, 2.9f, 4.75f) + (mid - .5f) * .2f, .02f);
                float patchGray = Cover(Box(x, z, -6.25f, -4.75f, -4.7f, -3.1f) + (mid - .5f) * .25f, .02f);
                coat = Mix(coat, Shade(C(.64f, .37f, .3f), .92f + strokes * .12f), patchRed);
                coat = Mix(coat, Shade(C(.84f, .82f, .78f), .9f + mid * .1f + (strokes - .5f) * .1f), patchWhite * .95f);
                coat = Mix(coat, Shade(C(.6f, .59f, .56f), .85f + mid * .2f), patchGray);
                height += (patchRed + patchWhite + patchGray) * .0006f;
                smooth = Mathf.Lerp(smooth, .36f, patchWhite);
                // Cracks sealed with a gray-black bead that comes and goes, with a smear of sealant around it.
                float crack = 99;
                for (int i = 0; i < cracks.Count; i++)
                    if (crackBounds[i].Contains(p))
                        crack = Mathf.Min(crack, Polyline(p, cracks[i]));
                if (crack < .08f)
                {
                    float along = Surfaces.Fbm(u, v, 40, 30, 909, 2);
                    float bead = .006f + along * .012f;
                    float tar = Cover(crack - bead, .01f) * S(.3f, .42f, along + grain * .15f);
                    float smear = Cover(crack - bead * 2.4f, .02f) * .35f;
                    coat = Mix(coat, Shade(coat, .78f), smear);
                    coat = Mix(coat, Shade(C(.2f, .19f, .19f), .9f + grain * .3f), tar * .9f);
                    height += tar * .0014f;
                    smooth = Mathf.Lerp(smooth, .45f, tar);
                }
                // Grime along the parapets and in the corners (the opening toward the plank stays clean).
                float edgeX = 6.25f - Mathf.Abs(x), edgeZ = 4.75f - Mathf.Abs(z);
                if (x > 0 && Mathf.Abs(z) < .85f)
                    edgeX = 2;
                float edge = Mathf.Min(edgeX, edgeZ);
                float grime = S(.45f, 0, edge) * (.55f + mid * .45f);
                float corner = S(1.1f, .1f, Mathf.Max(edgeX, edgeZ)) * S(.4f, 0, edge);
                coat = Mix(coat, Shade(Mix(coat, C(.3f, .27f, .24f), .5f), .8f), grime * .6f);
                coat = Mix(coat, C(.18f, .21f, .16f), corner * S(.45f, .7f, mid) * .8f);
                // Water dripping under the tanks: wet stain, green algae and rust from the stand legs.
                float tankArea = 1 - S(-.2f, .5f, Box(x, z, 3.1f, 2.5f, 5.7f, 4.1f));
                if (tankArea > 0)
                {
                    float drip = tankArea * S(.4f, .7f, Surfaces.Fbm(u, v, 20, 16, 910, 3));
                    coat = Mix(coat, Shade(coat, .62f), drip * .7f);
                    coat = Mix(coat, C(.2f, .25f, .17f), drip * S(.55f, .75f, mid) * .7f);
                }
                float rust = 0;
                foreach (Vector2 leg in legs)
                    rust = Mathf.Max(rust, S(.22f, .03f, (p - leg).magnitude + (grain - .5f) * .08f));
                rust = Mathf.Max(rust, S(.32f, .05f, (p - new Vector2(5.5f, -3.9f)).magnitude + (grain - .5f) * .1f));
                coat = Mix(coat, C(.42f, .2f, .09f), rust * .75f);
                // Shallow puddles off to the sides, with a dark wet rim and a pale tide line where water dried.
                float puddle = 0, rim = 0;
                foreach (var (center, radius, seed) in puddles)
                    if (Mathf.Abs(x - center.x) < radius.x * 1.7f && Mathf.Abs(z - center.y) < radius.y * 1.7f)
                        Puddle(p, center, radius, u, v, seed, ref puddle, ref rim);
                coat = Mix(coat, Shade(coat, 1.15f), S(.0f, .5f, rim) * S(1, .5f, rim) * .35f);
                coat = Mix(coat, Shade(coat, .7f), rim * .55f);
                coat = Mix(coat, Shade(coat, .58f), puddle);
                smooth = Mathf.Lerp(smooth, .62f, rim * .7f);
                smooth = Mathf.Lerp(smooth, .96f, puddle);
                height = Mathf.Lerp(height, .0005f, puddle);
                // Drain grate in the back corner.
                Vector2 dp = p - new Vector2(-5.85f, 4.35f);
                float drain = Cover(dp.magnitude - .09f, .012f);
                float grate = Cover(Mathf.Min(Mathf.Abs(dp.x), Mathf.Abs(dp.y)) - .008f, .01f) * drain;
                coat = Mix(coat, Shade(coat, .55f), S(.55f, .1f, dp.magnitude) * .5f);
                coat = Mix(coat, C(.05f, .05f, .05f), drain);
                coat = Mix(coat, C(.32f, .3f, .28f), grate);
                height -= drain * .004f;
                // Debris: leaves, bottle caps and grit, mostly in the corners and along the walls.
                Surfaces.Cells(u, v, 130, 100, 915, out float f1, out _, out uint id, out _);
                float speck = Unit(id, 0) < .025f + grime * .18f ? Cover(f1 - .12f - Unit(id, 8) * .12f, .05f) : 0;
                Color litter = Unit(id, 16) < .5f ? C(.32f, .24f, .14f) : Unit(id, 16) < .8f ? C(.2f, .18f, .16f) : C(.75f, .72f, .66f);
                coat = Mix(coat, litter, speck * (1 - puddle));
                height += speck * .001f;
                t.Color = coat;
                t.Height = height;
                t.Smoothness = smooth;
            }, tile: false);
        }

        // Low-frequency noise sampled on a coarse grid once, then read bilinearly per texel.
        private static float[] Field(int w, int h, Func<float, float, float> f)
        {
            var data = new float[w * h];
            Parallel.For(0, h, y =>
            {
                for (int x = 0; x < w; x++)
                    data[y * w + x] = f((x + .5f) / w, (y + .5f) / h);
            });
            return data;
        }

        private static float Lookup(float[] data, int w, int h, float u, float v)
        {
            float fx = u * w - .5f, fy = v * h - .5f;
            int x0 = Mathf.Clamp((int)Math.Floor(fx), 0, w - 1), y0 = Mathf.Clamp((int)Math.Floor(fy), 0, h - 1);
            int x1 = Math.Min(x0 + 1, w - 1), y1 = Math.Min(y0 + 1, h - 1);
            float tx = Mathf.Clamp01(fx - x0), ty = Mathf.Clamp01(fy - y0);
            float a = data[y0 * w + x0] + (data[y0 * w + x1] - data[y0 * w + x0]) * tx;
            float b = data[y1 * w + x0] + (data[y1 * w + x1] - data[y1 * w + x0]) * tx;
            return a + (b - a) * ty;
        }

        private static void Puddle(Vector2 p, Vector2 center, Vector2 radius, float u, float v, int seed, ref float puddle, ref float rim)
        {
            Vector2 d = new((p.x - center.x) / radius.x, (p.y - center.y) / radius.y);
            float r = d.magnitude + (Surfaces.Fbm(u, v, 26, 20, seed, 3) - .5f) * .55f;
            puddle = Mathf.Max(puddle, S(1, .86f, r));
            rim = Mathf.Max(rim, S(1.32f, 1.0f, r) * (1 - S(1, .86f, r)));
        }

        private static float Polyline(Vector2 p, Vector2[] points)
        {
            float d = 99;
            for (int i = 0; i < points.Length - 1; i++)
                d = Mathf.Min(d, Segment(p, points[i], points[i + 1]));
            return d;
        }

        private static Vector2[] Wiggle(Vector2 a, Vector2 b, int steps, float amplitude, int seed)
        {
            var points = new Vector2[steps + 1];
            Vector2 side = new Vector2(-(b - a).y, (b - a).x).normalized;
            for (int i = 0; i <= steps; i++)
            {
                float k = (float)i / steps;
                float wobble = (Surfaces.Hash(i, seed, 77) - .5f) * 2 * amplitude * Mathf.Sin(k * Mathf.PI);
                points[i] = Vector2.Lerp(a, b, k) + side * wobble;
            }
            return points;
        }

        // ---------- Walls ----------

        // Neutral painted render (tinted per material): trowel lumps, faded paint, dirt streaks running down and
        // patches where the paint peeled off the cement.
        public static Surface Stucco(int seed) =>
            Surfaces.Bake($"azotea-aplanado-{seed}", 512, 5, (float u, float v, ref Texel t) =>
            {
                float lumps = Surfaces.Fbm(u, v, 10, seed, 5);
                float fade = Surfaces.Fbm(u, v, 3, seed + 1, 4);
                float streak = Surfaces.Fbm(u, v, 22, 2, seed + 2, 3);
                float bare = S(.67f, .7f, Surfaces.Fbm(u, v, 5, seed + 3, 5));
                Surfaces.Cells(u, v, 4, 4, seed + 4, out float f1, out float f2, out _, out _);
                float crack = (1 - S(0, .012f, f2 - f1)) * S(.6f, .72f, Surfaces.Fbm(u, v, 7, seed + 5, 3));
                Color paint = Shade(C(.9f, .9f, .9f), .88f + lumps * .14f + (fade - .5f) * .2f);
                paint = Mix(paint, Shade(paint, .7f), S(.5f, .85f, streak) * .7f);
                paint = Mix(paint, Shade(C(.78f, .76f, .72f), .9f), S(.6f, .8f, fade) * .35f);
                Color under = Shade(C(.6f, .58f, .56f), .85f + lumps * .3f);
                Color c = Mix(paint, under, bare);
                c = Mix(c, Shade(c, .6f), crack);
                t.Color = c;
                t.Height = lumps * .003f + (1 - bare) * .0007f - crack * .0012f;
                t.Smoothness = Mathf.Lerp(.2f + fade * .08f, .1f, bare);
            });

        // Red fired brick (tabique) in running bond with gray mortar, smears, efflorescence and soot.
        public static Surface Brick() =>
            Surfaces.Bake("azotea-tabique", 512, 2.4f, (float u, float v, ref Texel t) =>
            {
                float course = v * 32;
                int row = Mathf.FloorToInt(course);
                float inRow = course - row;
                uint rh = Surfaces.HashBits(row, 5, 61);
                float x = Mathf.Repeat(u * 10 + (row % 2) * .5f + Unit(rh, 0) * .1f, 10);
                int brick = Mathf.FloorToInt(x);
                float inBrick = x - brick;
                uint bh = Surfaces.HashBits(brick, row, 62);
                float edge = Mathf.Min(Mathf.Min(inBrick, 1 - inBrick) * .24f, Mathf.Min(inRow, 1 - inRow) * .075f);
                float mortar = 1 - S(.004f, .007f, edge);
                float grain = Surfaces.Fbm(u, v, 64, 63, 3);
                float broad = Surfaces.Fbm(u, v, 3, 64, 4);
                float kind = Unit(bh, 0);
                Color fired = kind < .15f ? C(.42f, .21f, .15f) : kind < .45f ? C(.66f, .35f, .23f) : kind < .8f ? C(.58f, .29f, .19f) : C(.68f, .44f, .33f);
                fired = Shade(fired, .88f + grain * .2f + (Unit(bh, 8) - .5f) * .1f);
                Color c = Mix(fired, Shade(C(.6f, .58f, .54f), .85f + grain * .2f), mortar);
                float smear = S(.62f, .78f, Surfaces.Fbm(u, v, 12, 65, 3)) * .6f;
                c = Mix(c, C(.62f, .6f, .56f), smear * (1 - mortar) * .5f);
                c = Mix(c, C(.8f, .78f, .72f), S(.6f, .85f, broad) * .25f);
                c = Mix(c, Shade(c, .65f), S(.55f, .2f, broad) * .35f);
                t.Color = c;
                t.Height = (1 - mortar) * .005f + grain * .001f + smear * .0008f;
                t.Smoothness = .16f + grain * .06f;
            });

        // Gray hollow concrete block (block) with lighter mortar: unfinished walls and upper floors.
        public static Surface Block() =>
            Surfaces.Bake("azotea-block", 256, 2.4f, (float u, float v, ref Texel t) =>
            {
                float course = v * 12;
                int row = Mathf.FloorToInt(course);
                float inRow = course - row;
                float x = Mathf.Repeat(u * 6 + (row % 2) * .5f, 6);
                int b = Mathf.FloorToInt(x);
                float inBlock = x - b;
                uint bh = Surfaces.HashBits(b, row, 71);
                float edge = Mathf.Min(Mathf.Min(inBlock, 1 - inBlock) * .4f, Mathf.Min(inRow, 1 - inRow) * .2f);
                float mortar = 1 - S(.005f, .009f, edge);
                float grain = Surfaces.Fbm(u, v, 96, 72, 2);
                Surfaces.Cells(u, v, 90, 90, 73, out float pf, out _, out uint pid, out _);
                float pore = (pid & 3) == 0 ? 1 - S(.1f, .25f, pf) : 0;
                float stain = S(.55f, .8f, Surfaces.Fbm(u, v, 3, 74, 4));
                Color c = Shade(C(.56f, .56f, .55f), .86f + grain * .2f + (Unit(bh, 0) - .5f) * .14f);
                c = Mix(c, Shade(c, .55f), pore * .7f);
                c = Mix(c, Shade(C(.68f, .67f, .64f), .9f + grain * .1f), mortar);
                c = Mix(c, Shade(c, .72f), stain * .5f);
                t.Color = c;
                t.Height = (1 - mortar) * .004f + grain * .001f - pore * .001f;
                t.Smoothness = .12f + grain * .05f;
            });

        // Small glazed mosaic tiles from the seventies (neutral, tinted per material), a few missing.
        public static Surface Mosaic() =>
            Surfaces.Bake("azotea-mosaico", 256, 2.4f, (float u, float v, ref Texel t) =>
            {
                float x = u * 48, y = v * 48;
                int tx = Mathf.FloorToInt(x), ty = Mathf.FloorToInt(y);
                float lx = x - tx, ly = y - ty;
                uint h = Surfaces.HashBits(tx, ty, 81);
                float grout = 1 - S(.06f, .12f, Mathf.Min(Mathf.Min(lx, 1 - lx), Mathf.Min(ly, 1 - ly)));
                bool missing = Unit(h, 0) < .012f;
                float tone = Unit(h, 8);
                Color tile = Shade(C(.9f, .9f, .9f), tone < .5f ? .95f : tone < .8f ? .78f : .62f);
                float dirt = S(.5f, .85f, Surfaces.Fbm(u, v, 4, 82, 4));
                Color c = missing ? C(.5f, .49f, .47f) : Mix(tile, Shade(C(.55f, .54f, .52f), .9f), grout);
                c = Mix(c, Shade(c, .7f), dirt * .5f);
                t.Color = c;
                t.Height = missing ? -.002f : (1 - grout) * .0015f;
                t.Smoothness = missing ? .1f : Mathf.Lerp(.72f - dirt * .3f, .2f, grout);
            });

        // ---------- Window and shop-front atlases (4 x 4 cells of 256 px) ----------

        private struct Pane
        {
            public float W, H, Trim;
            public int TrimKind, Frame, Panes, Grille;
            public bool Door, Lit, Frosted, Shutters, Boarded, Plants, Wall, Transom;
            public float Curtain;
        }

        private static Pane P(float w, float h, float trim, int trimKind, int frame, int panes, int grille = 0, bool lit = false, float curtain = 0,
            bool door = false, bool frosted = false, bool shutters = false, bool boarded = false, bool plants = false, bool wall = false,
            bool transom = false) => new()
        {
            W = w, H = h, Trim = trim, TrimKind = trimKind, Frame = frame, Panes = panes, Grille = grille, Lit = lit, Curtain = curtain, Door = door,
            Frosted = frosted, Shutters = shutters, Boarded = boarded, Plants = plants, Wall = wall, Transom = transom
        };

        private static readonly Pane[] Windows =
        {
            P(1.7f, 1.4f, .1f, 1, 0, 2, curtain: .5f), P(1.7f, 1.4f, .1f, 1, 0, 2, lit: true, curtain: .45f),
            P(1.6f, 1.35f, .06f, 3, 0, 2, grille: 2, curtain: .3f), P(1.6f, 1.35f, .06f, 3, 0, 2, grille: 2, lit: true, curtain: .6f),
            P(2.3f, 1.4f, .12f, 2, 1, 3, curtain: .7f, transom: true), P(2.3f, 1.4f, .12f, 2, 1, 3, lit: true, curtain: .35f, transom: true),
            P(1.3f, 2.4f, .1f, 1, 2, 2, door: true, curtain: .4f), P(1.3f, 2.4f, .1f, 1, 2, 2, door: true, lit: true, curtain: .5f),
            P(.8f, .7f, .06f, 3, 0, 2, frosted: true), P(.8f, .7f, .06f, 3, 0, 2, frosted: true, lit: true),
            P(1.1f, 2.0f, .14f, 2, 3, 2, shutters: true, grille: 3), P(1.1f, 2.0f, .14f, 2, 3, 2, shutters: true, grille: 3, lit: true),
            P(3f, 3f, 0, 0, 1, 3, wall: true), P(3f, 3f, 0, 0, 1, 3, wall: true, lit: true),
            P(1.7f, 1.4f, .1f, 1, 0, 2, boarded: true), P(1.6f, 1.35f, .06f, 3, 0, 2, grille: 1, plants: true, curtain: .8f)
        };

        public const int WinSliding = 0, WinGrille = 2, WinWide = 4, WinBalcony = 6, WinSmall = 8, WinColonial = 10, WinGlass = 12, WinBoarded = 14,
            WinPlants = 15;

        public static Vector2 WindowSize(int cell) => new(Windows[cell].W, Windows[cell].H);
        public static bool WindowHasLitTwin(int cell) => cell < 14 && cell % 2 == 0;

        // UV rectangle of an atlas cell with a small inset against bleeding.
        public static Rect Cell(int index, bool flip = false)
        {
            const float pad = 3f / 1024;
            float x = (index % 4) / 4f + pad, y = (index / 4) / 4f + pad, w = .25f - pad * 2;
            return flip ? new Rect(x + w, y, -w, w) : new Rect(x, y, w, w);
        }

        public static Surface WindowAtlas() =>
            Surfaces.Bake("azotea-ventanas-v1", 1024, 6, (float u, float v, ref Texel t) =>
            {
                int i = Mathf.Min(3, (int)(u * 4)), j = Mathf.Min(3, (int)(v * 4));
                int cell = j * 4 + i;
                Pane s = Windows[cell];
                WindowTexel(s, cell, (u * 4 - i) * s.W, (v * 4 - j) * s.H, ref t);
            }, glow: true, tile: false);

        private static void WindowTexel(Pane s, int cell, float x, float y, ref Texel t)
        {
            float W = s.W, H = s.H, px = Mathf.Max(W, H) / 256f;
            uint h = Surfaces.HashBits(cell, 3, 991);
            float lu = x / W, lv = y / H;
            float grain = Surfaces.Fbm(lu, lv, 12, 12, 400 + cell, 3);
            Color glow = Color.black;
            if (s.Wall)
            {
                // Curtain wall: glass panels with mullions and a spandrel band at the slab.
                float mx = Mathf.Repeat(x, 1f), mullion = Cover(Mathf.Min(mx, 1 - mx) - .03f, px);
                float spandrel = Cover(Box(x, y, -1, -1, 9, .75f), px);
                float transom = Cover(Mathf.Abs(y - .8f) - .025f, px);
                Color glassC = Mix(C(.1f, .14f, .17f), C(.38f, .46f, .54f), .2f + lv * .45f + grain * .15f);
                if (s.Lit)
                {
                    float office = Unit(Surfaces.HashBits(Mathf.FloorToInt(x), 0, 992), 0);
                    glassC = Mix(glassC, C(.82f, .86f, .88f), office < .6f ? .6f : 0);
                    glow = office < .6f ? C(.75f, .82f, .9f) * (.5f + grain * .4f) : Color.black;
                }
                Color mullionC = C(.2f, .22f, .24f);
                Color panel = Mix(glassC, Shade(C(.25f, .3f, .33f), .9f + grain * .2f), spandrel);
                t.Color = Mix(panel, mullionC, Mathf.Max(mullion, transom));
                t.Glow = glow * (1 - Mathf.Max(mullion, spandrel));
                t.Height = Mathf.Max(mullion, transom) * .01f;
                t.Smoothness = Mathf.Lerp(.9f, .5f, Mathf.Max(mullion, spandrel));
                return;
            }
            Color trimC = s.TrimKind switch
            {
                1 => Shade(C(.88f, .86f, .82f), .9f + grain * .12f),
                2 => Shade(C(.76f, .69f, .58f), .85f + grain * .25f),
                3 => Shade(C(.62f, .61f, .58f), .85f + grain * .2f),
                _ => C(.5f, .5f, .5f)
            };
            float tw = s.Trim, sillH = s.Door ? 0 : tw + .04f;
            float ox0 = tw, ox1 = W - tw, oy0 = s.Door ? .0f : sillH, oy1 = H - tw;
            float dOpen = Box(x, y, ox0, oy0, ox1, oy1);
            float inOpen = Cover(dOpen, px);
            // Trim and sill.
            Color c = Mix(trimC, Shade(trimC, .7f), S(.4f, 0, y) * .4f);
            float height = .012f, smooth = .3f;
            if (!s.Door && y < sillH)
            {
                c = Mix(Shade(trimC, 1.08f), Shade(trimC, .78f), S(sillH, sillH - .03f, y));
                height = .03f;
            }
            float e = -dOpen;
            // Inside: the reveal in shadow, then the frame and the panes.
            Color frameC = s.Frame switch
            {
                0 => Shade(C(.66f, .67f, .68f), .9f + grain * .15f),
                1 => Shade(C(.26f, .2f, .16f), .9f + grain * .2f),
                2 => Shade(C(.9f, .89f, .86f), .92f + grain * .1f),
                _ => Shade(C(.2f, .36f, .28f), .85f + grain * .3f)
            };
            float frameW = .045f;
            float rev = s.TrimKind == 0 ? 0 : .035f;
            float revealMask = s.TrimKind == 0 ? 0 : Cover(e - rev, px);
            float mull = 99;
            for (int k = 1; k < s.Panes; k++)
                mull = Mathf.Min(mull, Mathf.Abs(x - Mathf.Lerp(ox0, ox1, (float)k / s.Panes)));
            float transomY = oy1 - .38f;
            float frame = Mathf.Max(Cover(e - (rev + frameW), px) - revealMask, Cover(mull - frameW * .5f, px));
            if (s.Transom)
                frame = Mathf.Max(frame, Cover(Mathf.Abs(y - transomY) - frameW * .5f, px));
            if (s.Door)
                frame = Mathf.Max(frame, Cover(Mathf.Abs(y - .9f) - frameW * .6f, px));
            // Glass, interior and curtains.
            float sky = S(oy0, oy1, y);
            Color glass = Mix(C(.05f, .06f, .08f), C(.3f, .36f, .45f), .18f + sky * .4f + (grain - .5f) * .2f);
            float side = Mathf.Min(x - ox0, ox1 - x) / Mathf.Max(.01f, (ox1 - ox0) * .5f);
            float curtainMask = s.Curtain > 0 ? S(s.Curtain * .9f + .02f, s.Curtain * .9f - .02f, side) : 0;
            float folds = Mathf.Sin(x * 70) * .5f + .5f;
            Color curtainC = Shade(Mix(C(.8f, .7f, .55f), Unit(h, 0) < .5f ? C(.62f, .2f, .22f) : C(.25f, .42f, .58f), Unit(h, 8) * .8f), .75f + folds * .3f);
            if (s.Lit)
            {
                Color warm = Mix(C(1f, .78f, .5f), C(1f, .9f, .72f), Unit(h, 16));
                glass = Mix(Shade(warm, .7f), Shade(warm, .95f), sky);
                glow = Shade(warm, .45f + sky * .5f);
                glass = Mix(glass, Shade(curtainC, 1.1f), curtainMask);
                glow = Mix(glow, Shade(curtainC, .35f), curtainMask);
            }
            else
                glass = Mix(glass, Shade(curtainC, .32f), curtainMask * .85f);
            if (s.Frosted)
            {
                glass = Mix(C(.62f, .66f, .68f), C(.75f, .78f, .8f), grain);
                if (s.Lit)
                    glow = C(.8f, .78f, .65f) * .5f;
            }
            float glassSmooth = s.Frosted ? .55f : .92f;
            if (s.Boarded)
            {
                // The opening filled with block and a smear of cement.
                float course = Mathf.Repeat(y * 5, 1), brickX = Mathf.Repeat(x * 2.5f + (Mathf.Floor(y * 5) % 2) * .5f, 1);
                float joint = 1 - S(.04f, .08f, Mathf.Min(Mathf.Min(course, 1 - course), Mathf.Min(brickX, 1 - brickX) * .5f));
                glass = Mix(Shade(C(.55f, .55f, .53f), .8f + grain * .3f), C(.66f, .65f, .62f), joint);
                glassSmooth = .12f;
                frame = 0;
            }
            Color inside = Mix(glass, frameC, frame);
            float insideH = Mathf.Lerp(-.035f, -.012f, frame);
            float insideS = Mathf.Lerp(glassSmooth, s.Frame == 0 ? .55f : .35f, frame);
            Color insideGlow = glow * (1 - frame);
            if (s.Shutters)
            {
                // Wooden louvered shutters folded to the sides.
                float leaf = S(.42f, .38f, side);
                float slat = Mathf.Repeat(y * 14, 1);
                Color wood = Shade(C(.2f, .38f, .3f), .7f + slat * .4f + grain * .2f);
                float chip = S(.62f, .66f, Surfaces.Fbm(lu, lv, 8, 8, 410, 4));
                wood = Mix(wood, C(.45f, .36f, .26f), chip);
                inside = Mix(inside, wood, leaf);
                insideGlow *= 1 - leaf;
                insideH = Mathf.Lerp(insideH, -.005f + slat * .004f, leaf);
                insideS = Mathf.Lerp(insideS, .3f, leaf);
            }
            if (s.Plants)
            {
                float pots = Cover(y - (oy0 + .16f), px) * Cover(Mathf.Abs(Mathf.Repeat(x, .4f) - .2f) - .12f, px);
                float leaves = S(.45f, .55f, Surfaces.Fbm(lu, lv, 10, 10, 411, 4)) * S(oy0 + .55f, oy0 + .2f, y) * (1 - pots);
                inside = Mix(inside, Shade(C(.62f, .32f, .2f), .9f + grain * .2f), pots);
                inside = Mix(inside, Shade(C(.22f, .4f, .16f), .7f + grain * .6f), leaves);
                insideGlow *= 1 - Mathf.Max(pots, leaves);
                insideS = Mathf.Lerp(insideS, .25f, Mathf.Max(pots, leaves));
            }
            // Ironwork protection in front of the panes.
            if (s.Grille > 0)
            {
                float bars = Cover(Mathf.Abs(Mathf.Repeat(x - ox0, .115f) - .0575f) - .008f, px);
                float rails = Cover(Mathf.Min(Mathf.Abs(y - (oy0 + .07f)), Mathf.Min(Mathf.Abs(y - (oy1 - .07f)), Mathf.Abs(y - Mathf.Lerp(oy0, oy1, .5f)))) - .009f, px);
                float scroll = 0;
                if (s.Grille >= 2)
                {
                    float cy = s.Grille == 3 ? oy0 + .45f : oy1 - .2f;
                    float sx = Mathf.Repeat(x - ox0, .23f) - .115f;
                    float r = new Vector2(sx, y - cy).magnitude;
                    scroll = Cover(Mathf.Abs(r - .065f) - .007f, px) * Cover(Mathf.Abs(y - cy) - .09f, px);
                    if (s.Grille == 3)
                        bars *= Cover(y - (oy0 + .62f), px);
                }
                if (s.Grille == 3)
                    rails = Cover(Mathf.Min(Mathf.Abs(y - (oy0 + .62f)), Mathf.Abs(y - (oy0 + .05f))) - .012f, px);
                float iron = Mathf.Max(bars, Mathf.Max(rails, scroll));
                Color ironC = Unit(h, 24) < .7f ? Shade(C(.08f, .08f, .09f), .9f + grain * .3f) : Shade(C(.86f, .85f, .8f), .9f + grain * .1f);
                inside = Mix(inside, ironC, iron);
                insideGlow *= 1 - iron;
                insideH = Mathf.Lerp(insideH, .018f, iron);
                insideS = Mathf.Lerp(insideS, .35f, iron);
            }
            // The reveal: the wall returning into the opening, in shadow under the head.
            inside = Mix(inside, Shade(trimC, y > oy1 - .1f ? .38f : .55f), revealMask);
            insideGlow *= 1 - revealMask;
            insideH = Mathf.Lerp(insideH, -.01f, revealMask);
            insideS = Mathf.Lerp(insideS, .25f, revealMask);
            c = Mix(c, inside, inOpen);
            height = Mathf.Lerp(height, insideH, inOpen);
            smooth = Mathf.Lerp(smooth, insideS, inOpen);
            // Soft shadow inside the opening under the head trim.
            if (s.TrimKind != 0)
                c = Mix(c, Shade(c, .6f), inOpen * S(.12f, 0, oy1 - y) * .5f);
            t.Color = c;
            t.Glow = insideGlow * inOpen;
            t.Height = height;
            t.Smoothness = smooth;
        }

        private struct Front
        {
            public float W, H;
            public int Kind; // 0 shutter, 1 open shop, 2 garage gate, 3 door
            public string Sign;
            public Color Back, Ink, Metal;
            public bool Lit, Graffiti;
        }

        private static Front F(int kind, string sign, string back, string ink, string metal, bool lit = false, bool graffiti = false, float w = 2.9f,
            float h = 2.7f) => new()
        {
            W = w, H = h, Kind = kind, Sign = sign, Back = Visuals.Hex(back), Ink = Visuals.Hex(ink), Metal = Visuals.Hex(metal), Lit = lit,
            Graffiti = graffiti
        };

        private static readonly Front[] Fronts =
        {
            F(0, "ABARROTES", "F2C230", "C8202C", "8E9296"), F(1, "TORTILLERÍA", "C8202C", "FFF4E0", "8E9296", lit: true),
            F(0, "FERRETERÍA", "1D4FA8", "FFD23F", "4E7A5A", graffiti: true), F(1, "FARMACIA", "1E8A47", "FFFFFF", "8E9296", lit: true),
            F(0, "PAPELERÍA", "F4F1EA", "2346A0", "6A6E74", graffiti: true), F(1, "TACOS", "D8342C", "FFD23F", "8E9296", lit: true),
            F(2, null, "", "", "26282C", w: 2.9f, h: 2.5f), F(2, null, "", "", "5A3A2A", graffiti: true, w: 2.9f, h: 2.5f),
            F(3, null, "", "", "234A3C", w: 1.2f, h: 2.3f), F(3, null, "", "", "6A4228", w: 1.2f, h: 2.3f),
            F(0, null, "", "", "7A5A44", graffiti: true), F(1, "ESTÉTICA", "E85A9A", "FFFFFF", "8E9296", lit: true),
            F(1, "POLLOS", "F07A22", "FFF4E0", "8E9296", lit: true), F(0, "REFACCIONES", "1A1A1E", "F2C230", "3A5E8C", graffiti: true),
            F(1, "LAVANDERÍA", "7EC8E8", "1D3F8A", "8E9296", lit: true), F(0, "MISCELÁNEA", "FFFFFF", "1E8A47", "9A6A3A")
        };

        public const int ShopShutter = 0, ShopOpen = 1, ShopGate = 6, ShopDoor = 8, ShopPlainShutter = 10;
        public static Vector2 FrontSize(int cell) => new(Fronts[cell].W, Fronts[cell].H);
        public static int FrontKind(int cell) => Fronts[cell].Kind;

        public static Surface ShopAtlas()
        {
            var stamps = new TextureKit.Stamp[Fronts.Length];
            for (int i = 0; i < Fronts.Length; i++)
                if (Fronts[i].Sign != null)
                    stamps[i] = TextureKit.TextStamp(Fronts[i].Sign, 6, 1);
            return Surfaces.Bake("azotea-locales-v1", 512, 6, (float u, float v, ref Texel t) =>
            {
                int i = Mathf.Min(3, (int)(u * 4)), j = Mathf.Min(3, (int)(v * 4));
                int cell = j * 4 + i;
                Front s = Fronts[cell];
                FrontTexel(s, stamps[cell], cell, (u * 4 - i) * s.W, (v * 4 - j) * s.H, ref t);
            }, glow: true, tile: false);
        }

        private static void FrontTexel(Front s, TextureKit.Stamp stamp, int cell, float x, float y, ref Texel t)
        {
            float W = s.W, H = s.H, px = Mathf.Max(W, H) / 128f;
            float lu = x / W, lv = y / H;
            float grain = Surfaces.Fbm(lu, lv, 12, 12, 500 + cell, 3);
            float rustN = Surfaces.Fbm(lu, lv, 6, 6, 520 + cell, 4);
            Color glow = Color.black;
            Color c;
            float height = 0, smooth = .3f;
            if (s.Kind == 3)
            {
                // Street door: frame, metal leaf with a barred peephole window and a kick plate.
                float leaf = Cover(Box(x, y, .08f, 0, W - .08f, H - .08f), px);
                Color frameC = Shade(C(.3f, .3f, .3f), .8f + grain * .3f);
                Color metal = Shade(s.Metal, .85f + grain * .2f);
                float panel = Cover(Box(x, y, .2f, .25f, W - .2f, 1.1f), px) + Cover(Box(x, y, .2f, 1.25f, W - .2f, H - .25f), px);
                float window = Cover(Box(x, y, .32f, 1.45f, W - .32f, 1.9f), px);
                float bars = Cover(Mathf.Abs(Mathf.Repeat(x, .08f) - .04f) - .007f, px) * window;
                c = Mix(frameC, metal, leaf);
                c = Mix(c, Shade(metal, .82f), Mathf.Clamp01(panel) * .5f);
                c = Mix(c, C(.05f, .06f, .07f), window);
                c = Mix(c, Shade(metal, .7f), bars);
                c = Mix(c, C(.42f, .22f, .1f), S(.6f, .8f, rustN) * S(.6f, 0, y) * .8f);
                float knob = Cover(new Vector2(x - (W - .2f), y - 1.0f).magnitude - .03f, px);
                c = Mix(c, C(.7f, .62f, .4f), knob);
                t.Color = c;
                t.Height = leaf * .01f - (1 - Mathf.Clamp01(panel)) * leaf * .004f - window * .02f + knob * .02f;
                t.Smoothness = Mathf.Lerp(.25f, .45f, leaf) - window * .1f;
                return;
            }
            if (s.Kind == 2)
            {
                // Garage gate: steel sheet with vertical ribs, a grille band on top and a small pedestrian door.
                float ribs = Mathf.Abs(Mathf.Repeat(x, .22f) - .11f) / .11f;
                float top = Cover(-(y - (H - .55f)), px);
                float bars = Cover(Mathf.Abs(Mathf.Repeat(x, .1f) - .05f) - .008f, px) * Cover(Box(x, y, .1f, H - .5f, W - .1f, H - .1f), px);
                float frame = 1 - Cover(Box(x, y, .06f, 0, W - .06f, H - .06f), px);
                float door = Cover(Mathf.Abs(Box(x, y, .25f, 0, 1.15f, 2.0f)) - .008f, px);
                Color metal = Shade(s.Metal, .8f + ribs * .25f + grain * .15f);
                c = Mix(metal, C(.04f, .04f, .05f), top);
                c = Mix(c, Shade(s.Metal, .7f), bars);
                c = Mix(c, Shade(s.Metal, .6f), Mathf.Max(frame, door));
                c = Mix(c, C(.45f, .23f, .1f), S(.55f, .75f, rustN) * S(.9f, 0, y) * .9f);
                height = ribs * .006f + bars * .01f;
                smooth = .4f - top * .2f;
                if (s.Graffiti)
                    c = Tag(c, lu, lv, cell, ref height);
                t.Color = c;
                t.Height = height;
                t.Smoothness = smooth;
                return;
            }
            // Shops: pilasters, a painted sign band and either a closed roll-down shutter or an open lit interior.
            float signY0 = H - .5f, signY1 = H - .06f;
            Color pilaster = Shade(C(.62f, .6f, .57f), .85f + grain * .2f);
            c = pilaster;
            float opening = Cover(Box(x, y, .12f, 0, W - .12f, signY0 - .06f), px);
            float signBand = Cover(Box(x, y, .05f, signY0, W - .05f, signY1), px);
            if (s.Kind == 0)
            {
                float ripple = Mathf.Sin(y * Mathf.PI * 2 / .045f) * .5f + .5f;
                Color metal = Shade(s.Metal, .78f + ripple * .3f + grain * .1f);
                metal = Mix(metal, C(.44f, .24f, .12f), S(.6f, .78f, rustN) * .8f);
                float lockBar = Cover(Mathf.Abs(y - .12f) - .03f, px);
                float lockBox = Cover(Box(x, y, W * .5f - .1f, .05f, W * .5f + .1f, .25f), px);
                metal = Mix(metal, Shade(s.Metal, .55f), Mathf.Max(lockBar, lockBox));
                float h = ripple * .005f + lockBox * .01f;
                if (s.Graffiti)
                    metal = Tag(metal, lu, lv, cell, ref h);
                c = Mix(c, metal, opening);
                height = h * opening;
                smooth = Mathf.Lerp(smooth, .42f, opening);
            }
            else
            {
                // Open shop: shelves of goods under a fluorescent tube and a counter in front.
                Color back = C(.85f, .78f, .62f);
                float shelfRow = Mathf.Repeat(y, .35f);
                Surfaces.Cells(lu, lv, 24, 10, 530 + cell, out float f1, out _, out uint gid, out _);
                Color goods = Shade(Decor.CrowdColors[(int)(gid % 12)], .8f + Unit(gid, 8) * .4f);
                float isGood = S(.05f, .0f, shelfRow - .25f) * (1 - S(.3f, .45f, f1));
                Color inside = Mix(Shade(back, .9f + grain * .1f), goods, isGood * .9f);
                inside = Mix(inside, Shade(C(.6f, .55f, .5f), .8f), Cover(Mathf.Abs(shelfRow - .27f) - .02f, px));
                float counter = Cover(y - .95f, px);
                inside = Mix(inside, Shade(C(.7f, .72f, .74f), .9f + grain * .1f), counter);
                float tube = Cover(Mathf.Abs(y - (signY0 - .22f)) - .025f, px) * Cover(Mathf.Abs(x - W * .5f) - .6f, px);
                inside = Mix(inside, C(1, 1, .95f), tube);
                c = Mix(c, inside, opening);
                if (s.Lit)
                    glow = (Shade(C(1f, .9f, .74f), .35f + (y / H) * .35f) * (1 - counter * .6f) + C(1, 1, .95f) * tube * 2) * opening;
                height = -.06f * opening + counter * .04f * opening;
                smooth = Mathf.Lerp(smooth, .3f, opening);
                // Rolled-up shutter box above the opening.
                float box = Cover(Mathf.Abs(y - (signY0 - .03f)) - .04f, px);
                c = Mix(c, Shade(s.Metal, .7f), box);
            }
            if (s.Sign != null)
            {
                Color board = Shade(s.Back, .88f + grain * .16f);
                float textH = (signY1 - signY0) * .72f;
                float aspect = stamp.Width / (float)stamp.Height;
                float textW = Mathf.Min(W - .3f, textH * aspect);
                float th = textW / aspect;
                float ink = stamp.Sample(x, y, new UnityEngine.Rect(W * .5f - textW * .5f, (signY0 + signY1) * .5f - th * .5f, textW, th));
                board = Mix(board, Shade(s.Ink, .92f + grain * .1f), ink);
                board = Mix(board, Shade(board, .75f), S(.6f, .8f, rustN) * .4f);
                c = Mix(c, board, signBand);
                height = Mathf.Lerp(height, .02f, signBand);
                smooth = Mathf.Lerp(smooth, .4f, signBand);
            }
            else
                c = Mix(c, Shade(pilaster, .9f), signBand);
            t.Color = c;
            t.Glow = glow;
            t.Height = height;
            t.Smoothness = smooth;
        }

        // A spray-painted tag: squiggly strokes from the zero crossings of noise in a band.
        private static Color Tag(Color c, float lu, float lv, int seed, ref float height)
        {
            float band = S(.15f, .3f, lv) * S(.75f, .55f, lv);
            float n = Surfaces.Perlin(lu * 7, lv * 3, 7, 3, 600 + seed);
            float stroke = (1 - S(.02f, .06f, Mathf.Abs(n))) * band * S(.35f, .5f, Surfaces.Fbm(lu, lv, 3, 3, 610 + seed, 3));
            Color ink = (seed % 3) switch { 0 => C(.08f, .08f, .1f), 1 => C(.75f, .14f, .2f), _ => C(.2f, .3f, .75f) };
            height += stroke * .0005f;
            return Mix(c, ink, stroke * .9f);
        }

        // ---------- Street, dome, signs ----------

        // A 14 m street cross-section repeated along its length: sidewalks with slab joints, painted curbs,
        // asphalt with patches and oil stains, and a dashed center line.
        public static Surface Street() =>
            Surfaces.Bake("azotea-calle", 256, 14, (float u, float v, ref Texel t) =>
            {
                float x = u * 14, y = v * 14;
                float grain = Surfaces.Fbm(u, v, 96, 4);
                float broad = Surfaces.Fbm(u, v, 4, 5, 5);
                Color c;
                float height = 0, smooth = .22f;
                bool walk = x < 2.5f || x > 11.5f;
                if (walk)
                {
                    float jy = Mathf.Repeat(y, 1.2f), jx = Mathf.Repeat(x < 2.5f ? x : x - 11.5f, 1.25f);
                    float joint = 1 - S(.008f, .02f, Mathf.Min(Mathf.Min(jy, 1.2f - jy), Mathf.Min(jx, 1.25f - jx)));
                    c = Shade(C(.6f, .58f, .55f), .82f + grain * .2f + (broad - .5f) * .2f);
                    c = Mix(c, Shade(c, .65f), joint);
                    Surfaces.Cells(u, v, 60, 60, 6, out float gf, out _, out uint gid, out _);
                    c = Mix(c, C(.28f, .27f, .26f), (gid & 7) == 0 ? (1 - S(.08f, .2f, gf)) * .6f : 0);
                    height = .002f - joint * .002f;
                    // Curb edge, painted yellow along some stretches.
                    float curb = x < 2.5f ? x - 2.3f : 11.7f - x;
                    if (curb > 0)
                    {
                        bool yellow = Mathf.Repeat(y + (x < 2.5f ? 0 : 5), 14) < 6;
                        c = yellow ? Shade(C(.86f, .7f, .2f), .8f + grain * .25f) : Shade(C(.72f, .7f, .66f), .85f + grain * .2f);
                        height = .004f;
                    }
                }
                else
                {
                    c = Shade(C(.22f, .22f, .23f), .85f + grain * .3f + (broad - .5f) * .25f);
                    float patch = Cover(Box(x, Mathf.Repeat(y, 14), 4.2f, 3.1f, 6.6f, 5.4f), .03f) + Cover(Box(x, Mathf.Repeat(y, 14), 8.4f, 9.5f, 10.8f, 12.6f), .03f);
                    c = Mix(c, Shade(C(.16f, .16f, .17f), .9f + grain * .2f), Mathf.Clamp01(patch));
                    float oil = S(.6f, .8f, Surfaces.Fbm(u, v, 10, 7, 3)) * (S(1.5f, 0, Mathf.Min(Mathf.Abs(x - 3.6f), Mathf.Abs(x - 10.4f))));
                    c = Mix(c, C(.1f, .1f, .11f), oil * .6f);
                    float dash = Mathf.Repeat(y, 6) < 3 ? Cover(Mathf.Abs(x - 7) - .06f, .02f) : 0;
                    float wornPaint = S(.35f, .6f, Surfaces.Fbm(u, v, 30, 8, 3));
                    c = Mix(c, Shade(C(.86f, .72f, .26f), .85f + grain * .2f), dash * wornPaint);
                    Vector2 m = new(x - 5.2f, Mathf.Repeat(y, 14) - 8.2f);
                    float manhole = Cover(m.magnitude - .38f, .02f);
                    c = Mix(c, Shade(C(.3f, .29f, .28f), .8f + Mathf.Repeat((m.x + m.y) * 10, 1) * .3f), manhole);
                    height = grain * .002f + patch * .001f;
                    smooth = .2f + oil * .3f + dash * .1f;
                }
                t.Color = c;
                t.Height = height;
                t.Smoothness = smooth;
            });

        // Glazed tiles on a church dome: yellow and cobalt diamonds between white ribs, with a green border.
        // u runs around the dome, v up its profile.
        public static Surface DomeTiles() =>
            Surfaces.Bake("azotea-cupula", 512, 30, (float u, float v, ref Texel t) =>
            {
                float rows = 40, perRow = 96;
                float y = v * rows, x = u * perRow;
                int ty = Mathf.FloorToInt(y), tx = Mathf.FloorToInt(x);
                float lx = x - tx, ly = y - ty;
                uint h = Surfaces.HashBits(tx, ty, 701);
                float grout = 1 - S(.06f, .14f, Mathf.Min(Mathf.Min(lx, 1 - lx), Mathf.Min(ly, 1 - ly)));
                float rib = Mathf.Abs(Mathf.Repeat(u * 8, 1) - .5f) * 2;
                bool ribTile = rib > .93f;
                float du = Mathf.Repeat(u * 8, 1) * 10, dv = v * 12;
                float diamond = Mathf.Abs(Mathf.Repeat(du, 1) - .5f) + Mathf.Abs(Mathf.Repeat(dv, 1) - .5f);
                float band = S(.12f, .1f, v) + S(.9f, .93f, v);
                Color yellow = C(.93f, .7f, .16f), blue = C(.12f, .24f, .62f), white = C(.92f, .9f, .84f), green = C(.16f, .5f, .38f);
                Color tile = diamond < .3f ? blue : diamond < .38f ? white : yellow;
                if (ribTile)
                    tile = white;
                if (band > .5f)
                    tile = green;
                tile = Shade(tile, .88f + Unit(h, 0) * .2f);
                Color c = Mix(tile, C(.6f, .58f, .54f), grout);
                c = Mix(c, Shade(c, .7f), S(.55f, .8f, Surfaces.Fbm(u, v, 8, 4, 702, 4)) * .35f);
                t.Color = c;
                t.Height = (1 - grout) * .004f + (Unit(h, 8) - .5f) * .0015f;
                t.Smoothness = Mathf.Lerp(.86f, .25f, grout);
            });

        // A painted billboard or wall ad as a plain texture.
        public static Texture2D Poster(string key, int width, int height, Func<float, float, Color> paint)
        {
            if (posters.TryGetValue(key, out Texture2D found) && found)
                return found;
            var pixels = new Color32[width * height];
            Parallel.For(0, height, y =>
            {
                for (int x = 0; x < width; x++)
                {
                    Color c = paint((x + .5f) / width, (y + .5f) / height);
                    pixels[y * width + x] = new Color32(Surfaces.Byte(c.r), Surfaces.Byte(c.g), Surfaces.Byte(c.b), Surfaces.Byte(c.a));
                }
            });
            var texture = new Texture2D(width, height, TextureFormat.RGBA32, true, false)
            {
                name = key,
                wrapMode = TextureWrapMode.Clamp,
                filterMode = FilterMode.Trilinear,
                anisoLevel = 8
            };
            texture.SetPixels32(pixels);
            texture.Apply(true, true);
            posters[key] = texture;
            return texture;
        }

        private static readonly Dictionary<string, Texture2D> posters = new();

        // A stylized luchador mask in poster coordinates (p in [-1, 1]): returns coverage of mask, eyes and trim.
        public static void MaskShape(Vector2 p, out float mask, out float holes, out float trim)
        {
            float head = new Vector2(p.x / .78f, (p.y - .02f) / .95f).magnitude - 1;
            mask = Mathf.Clamp01(.5f - head * 40);
            Vector2 e = new(Mathf.Abs(p.x) - .32f, p.y - .12f);
            float eye = new Vector2(e.x / .2f, e.y / .13f).magnitude - 1;
            float mouth = new Vector2(p.x / .22f, (p.y + .45f) / .12f).magnitude - 1;
            holes = Mathf.Clamp01(.5f - Mathf.Min(eye, mouth) * 25);
            float ring = Mathf.Min(Mathf.Abs(eye + .35f), Mathf.Abs(mouth + .4f)) * .3f;
            float flame = Mathf.Abs(p.x) < .12f && p.y > .3f ? 1 : 0;
            trim = Mathf.Clamp01(.5f - (ring - .06f) * 40) * (1 - holes) * mask + flame * mask;
        }
    }
}
