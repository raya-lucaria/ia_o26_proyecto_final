using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using UnityEngine;

namespace GangFight
{
    // The lava sea around the ruins of San Juan Parangaricutiro: where it still runs in open incandescent channels,
    // where it pools hot against the ruins and where it has crusted into black blocky malpaís, and which way it
    // flows. One map drives the lava shader, the height of the lava surface and where the blocky lava piles up.
    internal sealed class LavaField
    {
        // World rectangle covered by the baked map: x, z, width, depth.
        public static readonly Vector4 Rect = new(-80, -60, 160, 160);

        public struct Sample
        {
            public float Heat, Rubble, Height, Channel, Pool;
            public Vector2 Flow;
        }

        private sealed class Channel
        {
            public Vector2[] Points;
            public float[] Widths;
            public float Heat;
        }

        private readonly List<Channel> channels = new();

        public LavaField()
        {
            // Each point is (x, z, half width). The main river comes from a boca at the foot of the cone, winds down the
            // left of the ruins and swings across the front.
            Add(1f, new Vector3(-17, 30, 1.7f), new Vector3(-14.2f, 24.5f, 1.9f), new Vector3(-13.4f, 19, 2.2f), new Vector3(-10.8f, 14.5f, 1.8f),
                new Vector3(-10.6f, 10, 2.1f), new Vector3(-9.2f, 6.2f, 1.7f), new Vector3(-10.2f, 2.5f, 2f), new Vector3(-9.6f, -1.5f, 1.6f),
                new Vector3(-10.4f, -5.2f, 2.1f), new Vector3(-7.4f, -9, 2.4f), new Vector3(-3, -10.6f, 2.1f), new Vector3(1.5f, -12.6f, 2.6f),
                new Vector3(6, -13.2f, 2.3f), new Vector3(11, -17.5f, 2.9f), new Vector3(16, -22, 2.6f), new Vector3(20, -29, 3.2f), new Vector3(27, -38, 3.6f),
                new Vector3(35, -55, 4));
            // A thinner arm spills along the church front and curls behind the bell tower.
            Add(.84f, new Vector3(-10.4f, 9.4f, .95f), new Vector3(-7.4f, 7.7f, .8f), new Vector3(-4.4f, 7.05f, .7f), new Vector3(-1.5f, 7.15f, .8f),
                new Vector3(1.4f, 7.05f, .65f), new Vector3(4.6f, 6.2f, .75f), new Vector3(8, 5.5f, .85f), new Vector3(10.6f, 4.4f, 1.1f));
            // Lava still oozes out through the church door.
            Add(.9f, new Vector3(-1.5f, 8.9f, .7f), new Vector3(-1.6f, 7.2f, .75f));
            // A second river comes in from the right, past the bell tower.
            Add(.95f, new Vector3(36, 42, 2.9f), new Vector3(29, 33, 2.4f), new Vector3(24.5f, 26, 2.8f), new Vector3(19, 19.5f, 2.2f), new Vector3(16.2f, 14, 2.4f),
                new Vector3(13.4f, 9.5f, 1.8f), new Vector3(12, 5, 2f), new Vector3(10.9f, .5f, 1.6f), new Vector3(11.8f, -4, 1.9f), new Vector3(11.2f, -8.5f, 1.7f),
                new Vector3(13.6f, -13.5f, 2.2f), new Vector3(18.5f, -24, 2.7f), new Vector3(24, -40, 3.4f));
            // Far streams on the slopes toward the volcano.
            Add(.8f, new Vector3(-44, 78, 2.2f), new Vector3(-36, 62, 2f), new Vector3(-33, 55, 2.3f), new Vector3(-27, 46, 1.9f), new Vector3(-23, 38, 2.1f),
                new Vector3(-17, 30, 1.7f));
            Add(.72f, new Vector3(-4, 95, 1.8f), new Vector3(-1, 82, 1.6f), new Vector3(1, 70, 1.9f), new Vector3(5.5f, 58, 1.5f), new Vector3(8, 47, 1.8f),
                new Vector3(12.5f, 30, 1.5f), new Vector3(16.2f, 14, 2.4f));
            Add(.7f, new Vector3(-62, 20, 1.9f), new Vector3(-55, 14, 1.6f), new Vector3(-48, 8, 2f), new Vector3(-42, 0, 1.7f), new Vector3(-38, -6, 2.1f),
                new Vector3(-30, -24, 2.4f));
        }

        private void Add(float heat, params Vector3[] points)
        {
            var c = new Channel { Points = new Vector2[points.Length], Widths = new float[points.Length], Heat = heat };
            for (int i = 0; i < points.Length; i++)
            {
                c.Points[i] = new Vector2(points[i].x, points[i].y);
                c.Widths[i] = points[i].z;
            }
            channels.Add(c);
        }

        // Smooth value noise in [0, 1] over the ground plane; thread safe.
        private static float Noise(float x, float z, float frequency, int seed) => MeshKit.Noise3(new Vector3(x * frequency, .5f, z * frequency), seed);

        private static void Nearest(Channel c, Vector2 p, out float distance, out float width, out Vector2 tangent)
        {
            distance = float.MaxValue;
            width = 1;
            tangent = Vector2.up;
            for (int i = 0; i < c.Points.Length - 1; i++)
            {
                Vector2 a = c.Points[i], ab = c.Points[i + 1] - a;
                float t = Mathf.Clamp01(Vector2.Dot(p - a, ab) / ab.sqrMagnitude);
                float d = Vector2.Distance(p, a + ab * t);
                if (d < distance)
                {
                    distance = d;
                    width = Mathf.Lerp(c.Widths[i], c.Widths[i + 1], t);
                    tangent = ab.normalized;
                }
            }
        }

        // Signed distance to an axis-aligned rectangle and the outward direction.
        private static float RectDistance(Vector2 p, Vector2 min, Vector2 max, out Vector2 outward)
        {
            Vector2 center = (min + max) * .5f, half = (max - min) * .5f;
            Vector2 d = new(Mathf.Abs(p.x - center.x) - half.x, Mathf.Abs(p.y - center.y) - half.y);
            Vector2 outside = Vector2.Max(d, Vector2.zero);
            float distance = outside.magnitude + Mathf.Min(Mathf.Max(d.x, d.y), 0);
            Vector2 direction = outside.sqrMagnitude > 1e-6f ? outside.normalized : d.x > d.y ? Vector2.right : Vector2.up;
            outward = new Vector2(direction.x * Mathf.Sign(p.x - center.x), direction.y * Mathf.Sign(p.y - center.y));
            return distance;
        }

        public Sample At(float x, float z)
        {
            var p = new Vector2(x, z);
            float wobble = (Noise(x, z, .22f, 11) - .5f) * .5f + (Noise(x, z, .7f, 12) - .5f) * .1f;
            float channel = 0, flowWeight = 0;
            Vector2 flow = Vector2.zero;
            foreach (Channel c in channels)
            {
                Nearest(c, p, out float distance, out float width, out Vector2 tangent);
                float n = distance / (width * (.8f + .45f * Noise(x, z, .06f, 18))) + wobble;
                channel = Mathf.Max(channel, (1 - Surfaces.Smooth(.45f, 1.1f, n)) * c.Heat);
                float w = Mathf.Clamp01(1.7f - n);
                flow += tangent * w;
                flowWeight += w;
            }
            // Lava pools hot against the ruins, the bell tower rock and the basalt outcrops.
            float atrium = RectDistance(p, new Vector2(-5, -3.6f), new Vector2(5, 3.6f), out Vector2 outward);
            float tower = RectDistance(p, new Vector2(5.4f, 1.1f), new Vector2(8.4f, 4.1f), out _);
            float facade = RectDistance(p, new Vector2(-6.2f, 7.8f), new Vector2(3.2f, 9.2f), out _);
            float rock = Mathf.Min(RectDistance(p, new Vector2(-7.8f, -2.3f), new Vector2(-5.6f, .1f), out _),
                Mathf.Min(RectDistance(p, new Vector2(-1.1f, -6.05f), new Vector2(1.9f, -4.55f), out _),
                    RectDistance(p, new Vector2(-4.7f, 4.45f), new Vector2(-2.1f, 6.15f), out _)));
            float pool = .62f * (1 - Surfaces.Smooth(.4f, 4.5f, atrium + wobble * 2f));
            pool = Mathf.Max(pool, .46f * (1 - Surfaces.Smooth(.3f, 3.2f, tower + wobble * 2)));
            pool = Mathf.Max(pool, .5f * (1 - Surfaces.Smooth(.2f, 2.2f, facade + wobble * 2)));
            pool = Mathf.Max(pool, .2f * (1 - Surfaces.Smooth(.15f, 2f, rock + wobble * 2)));
            float r = p.magnitude;
            float patches = .05f + .36f * Surfaces.Smooth(.5f, .86f, Noise(x, z, .055f, 13) * .7f + Noise(x, z, .19f, 14) * .3f);
            patches *= 1 - Surfaces.Smooth(22, 70, r) * .7f;
            float heat = 1 - (1 - channel) * (1 - pool) * (1 - patches);

            // The crust creeps downhill; around the atrium it wraps along the walls; in the channels it runs.
            Vector2 drift = new Vector2(.28f, -1).normalized;
            Vector2 around = new(outward.y, -outward.x);
            if (Vector2.Dot(around, drift) < 0)
                around = -around;
            float hug = 1 - Surfaces.Smooth(.5f, 6, atrium);
            Vector2 baseFlow = Vector2.Lerp(drift * .2f, (around * .8f + drift * .2f) * .5f, hug);
            Vector2 river = flowWeight > 0 ? flow / Mathf.Max(1, flowWeight) * (.35f + .65f * channel) : Vector2.zero;
            Vector2 result = Vector2.Lerp(baseFlow, river, Mathf.Clamp01(flowWeight * .8f));
            if (result.sqrMagnitude > 1)
                result.Normalize();

            // Away from the heat the lava is blocky rubble, piled higher the farther it is from the church.
            float far = Surfaces.Smooth(5, 30, atrium);
            float lumpy = Noise(x, z, .13f, 15) * .65f + Noise(x, z, .41f, 16) * .35f;
            float rubble = Mathf.Clamp01((1 - Surfaces.Smooth(.16f, .52f, heat)) * (.3f + .95f * lumpy) * (.2f + .95f * far));
            float mounds = Noise(x, z, .03f, 17);
            float height = -.16f * channel + rubble * rubble * (.18f + 1.2f * far) + Surfaces.Smooth(.45f, .9f, mounds) * Surfaces.Smooth(30, 80, r) * 4.5f;
            // Near the ruins the lava stays below the line where a fall ends the round.
            height = Mathf.Min(height, Mathf.Lerp(.08f, 40, Surfaces.Smooth(12, 22, atrium)));
            return new Sample { Heat = heat, Rubble = rubble, Height = height, Channel = channel, Pool = pool, Flow = result };
        }

        // RG flow, B heat, A rubble over Rect.
        public Texture2D Bake(int size) => VolcanoKit.Data("vk-lava-field", size, false, (u, v) =>
        {
            Sample s = At(Rect.x + u * Rect.z, Rect.y + v * Rect.w);
            return new Color(s.Flow.x * .5f + .5f, s.Flow.y * .5f + .5f, s.Heat, s.Rubble);
        });
    }

    // Accumulates flat-shaded geometry; faces are wound from the direction they should face.
    internal sealed class MeshBuilder
    {
        public readonly List<Vector3> Vertices = new();
        public readonly List<Vector3> Normals = new();
        public readonly List<Vector2> Uvs = new();
        public readonly List<int> Triangles = new();

        public void Triangle(Vector3 a, Vector3 b, Vector3 c, Vector2 ua, Vector2 ub, Vector2 uc, Vector3 facing, Vector3? normal = null)
        {
            Vector3 n = Vector3.Cross(b - a, c - a);
            if (n.sqrMagnitude < 1e-14f)
                return;
            if (Vector3.Dot(n, facing) < 0)
            {
                (b, c) = (c, b);
                (ub, uc) = (uc, ub);
                n = -n;
            }
            Vector3 shade = normal ?? n.normalized;
            int start = Vertices.Count;
            Vertices.Add(a);
            Vertices.Add(b);
            Vertices.Add(c);
            Normals.Add(shade);
            Normals.Add(shade);
            Normals.Add(shade);
            Uvs.Add(ua);
            Uvs.Add(ub);
            Uvs.Add(uc);
            Triangles.Add(start);
            Triangles.Add(start + 1);
            Triangles.Add(start + 2);
        }

        // A triangle with its own vertex normals (soft facets).
        public void Triangle(Vector3 a, Vector3 b, Vector3 c, Vector2 ua, Vector2 ub, Vector2 uc, Vector3 na, Vector3 nb, Vector3 nc)
        {
            Vector3 n = Vector3.Cross(b - a, c - a);
            if (n.sqrMagnitude < 1e-14f)
                return;
            if (Vector3.Dot(n, na + nb + nc) < 0)
            {
                (b, c) = (c, b);
                (ub, uc) = (uc, ub);
                (nb, nc) = (nc, nb);
            }
            int start = Vertices.Count;
            Vertices.Add(a);
            Vertices.Add(b);
            Vertices.Add(c);
            Normals.Add(na);
            Normals.Add(nb);
            Normals.Add(nc);
            Uvs.Add(ua);
            Uvs.Add(ub);
            Uvs.Add(uc);
            Triangles.Add(start);
            Triangles.Add(start + 1);
            Triangles.Add(start + 2);
        }

        public void Quad(Vector3 a, Vector3 b, Vector3 c, Vector3 d, Vector2 ua, Vector2 ub, Vector2 uc, Vector2 ud, Vector3 facing)
        {
            Triangle(a, b, c, ua, ub, uc, facing);
            Triangle(a, c, d, ua, uc, ud, facing);
        }

        public Mesh Build(string name)
        {
            var mesh = new Mesh { name = name };
            if (Vertices.Count > 65000)
                mesh.indexFormat = UnityEngine.Rendering.IndexFormat.UInt32;
            mesh.SetVertices(Vertices);
            mesh.SetNormals(Normals);
            mesh.SetUVs(0, Uvs);
            mesh.SetTriangles(Triangles, 0);
            mesh.RecalculateBounds();
            mesh.RecalculateTangents();
            return mesh;
        }
    }

    internal static class VolcanoKit
    {
        private static readonly Dictionary<string, Texture2D> textures = new();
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

        // ---------- Linear data textures (for custom shaders and decals) ----------

        internal static Texture2D Data(string key, int size, bool tile, Func<float, float, Color> recipe, bool linear = true)
        {
            if (textures.TryGetValue(key, out Texture2D found) && found)
                return found;
            float started = Time.realtimeSinceStartup;
            var pixels = new Color32[size * size];
            Parallel.For(0, size, y =>
            {
                float v = (y + .5f) / size;
                for (int x = 0; x < size; x++)
                {
                    Color c = recipe((x + .5f) / size, v);
                    pixels[y * size + x] = new Color32(Surfaces.Byte(c.r), Surfaces.Byte(c.g), Surfaces.Byte(c.b), Surfaces.Byte(c.a));
                }
            });
            Texture2D texture = Upload(key, size, pixels, tile, linear);
            textures[key] = texture;
            Surfaces.BakeSeconds += Time.realtimeSinceStartup - started;
            if (Surfaces.Profile)
                Debug.Log($"GANGFIGHT_BAKE {(Time.realtimeSinceStartup - started) * 1000:F0}ms {size} {key}");
            return texture;
        }

        private static Texture2D Upload(string key, int size, Color32[] pixels, bool tile, bool linear)
        {
            var texture = new Texture2D(size, size, TextureFormat.RGBA32, true, linear)
            {
                name = key,
                wrapMode = tile ? TextureWrapMode.Repeat : TextureWrapMode.Clamp,
                filterMode = FilterMode.Trilinear,
                anisoLevel = 8
            };
            texture.SetPixels32(pixels);
            texture.Apply(true, true);
            return texture;
        }

        // Lava crust for the lava shader, tileable: R relief, G closeness to a plate edge (1 on the seam), B a value
        // per plate, A fine fissures. Big plates, about half of them broken into smaller ones, with ropy folds.
        // The second texture holds the surface normal (xy) computed from the relief.
        public static (Texture2D crust, Texture2D slope) Crust(float metres)
        {
            const int size = 1024;
            const string key = "vk-crust";
            if (textures.TryGetValue(key, out Texture2D a) && a && textures.TryGetValue(key + "-n", out Texture2D b) && b)
                return (a, b);
            float started = Time.realtimeSinceStartup;
            const int seed = 401;
            var height = new float[size * size];
            var pixels = new Color32[size * size];
            Parallel.For(0, size, y =>
            {
                float v = (y + .5f) / size;
                for (int x = 0; x < size; x++)
                {
                    float u = (x + .5f) / size;
                    float wu = u + (Surfaces.Fbm(u, v, 3, seed, 3) - .5f) * .14f, wv = v + (Surfaces.Fbm(u, v, 3, seed + 1, 3) - .5f) * .14f;
                    Surfaces.Cells(wu, wv, 4, 4, seed + 2, out float f1, out float f2, out uint id, out _);
                    float big = (f2 - f1) * .5f / 4;
                    float su = wu + (Surfaces.Fbm(u, v, 8, seed + 3, 3) - .5f) * .04f, sv = wv + (Surfaces.Fbm(u, v, 8, seed + 4, 3) - .5f) * .04f;
                    Surfaces.Cells(su, sv, 9, 9, seed + 5, out float g1, out float g2, out uint sid, out _);
                    float sub = (g2 - g1) * .5f / 9;
                    bool split = ((id >> 8) & 255) > 105;
                    float edge = Mathf.Max(1 - Mathf.Clamp01(big / .06f), split ? (1 - Mathf.Clamp01(sub / .042f)) * .88f : 0);
                    float inside = split ? Mathf.Min(big, sub + .003f) : big;
                    float dome = Surfaces.Smooth(0, .045f, inside);
                    float fold = Mathf.Sin((wv * 64 + Surfaces.Fbm(u, v, 5, seed + 6, 3) * 10) * Mathf.PI * 2) * .5f + .5f;
                    float ropes = fold * Surfaces.Smooth(.52f, .78f, Surfaces.Fbm(u, v, 4, seed + 7, 3));
                    float grain = Surfaces.Fbm(u, v, 48, seed + 8, 3);
                    float lumps = Surfaces.Fbm(u, v, 12, seed + 9, 4);
                    float h = dome * .46f + lumps * .26f + ropes * .1f + grain * .16f;
                    float fissure = Surfaces.Smooth(.945f, .99f, Surfaces.Ridged(u, v, 7, 7, seed + 10, 2)) * dome;
                    float plate = ((split ? sid ^ (id >> 3) : id) & 255) / 255f;
                    int i = y * size + x;
                    height[i] = h;
                    pixels[i] = new Color32(Surfaces.Byte(h), Surfaces.Byte(edge), Surfaces.Byte(plate), Surfaces.Byte(fissure));
                }
            });
            var normals = new Color32[size * size];
            float scale = .14f * size / (2 * metres);
            Parallel.For(0, size, y =>
            {
                int up = (y + 1) % size, down = (y - 1 + size) % size;
                for (int x = 0; x < size; x++)
                {
                    int right = (x + 1) % size, left = (x - 1 + size) % size;
                    float dx = (height[y * size + right] - height[y * size + left]) * scale;
                    float dy = (height[up * size + x] - height[down * size + x]) * scale;
                    float inverse = 1 / Mathf.Sqrt(dx * dx + dy * dy + 1);
                    normals[y * size + x] = new Color32(Surfaces.Byte(-dx * inverse * .5f + .5f), Surfaces.Byte(-dy * inverse * .5f + .5f), 255, 255);
                }
            });
            Texture2D crust = Upload(key, size, pixels, true, true), slope = Upload(key + "-n", size, normals, true, true);
            textures[key] = crust;
            textures[key + "-n"] = slope;
            Surfaces.BakeSeconds += Time.realtimeSinceStartup - started;
            if (Surfaces.Profile)
                Debug.Log($"GANGFIGHT_BAKE {(Time.realtimeSinceStartup - started) * 1000:F0}ms {size} {key}");
            return (crust, slope);
        }

        // Soft alpha masks for decals (white color, alpha is the mark).
        public static Texture2D SootMask() => Data("vk-soot", 256, false, (u, v) =>
        {
            // A plume of soot rising from the bottom edge, with tongues licking upward.
            float x = Mathf.Abs(u - .5f) * 2;
            float tongues = Surfaces.Fbm(u, v * .5f, 6, 3, 431, 4);
            float reach = .35f + tongues * .75f;
            float a = (1 - Surfaces.Smooth(reach * .35f, reach, v)) * (1 - Surfaces.Smooth(.55f, 1, x + (tongues - .5f) * .4f));
            a *= .75f + Surfaces.Fbm(u, v, 16, 432, 3) * .5f;
            return new Color(1, 1, 1, Mathf.Clamp01(a));
        });

        public static Texture2D ScorchMask() => Data("vk-scorch", 256, false, (u, v) =>
        {
            // A blast mark: a dark core with streaky rays.
            var p = new Vector2(u - .5f, v - .5f) * 2;
            float r = p.magnitude, angle = Mathf.Atan2(p.y, p.x);
            float rays = Surfaces.Fbm(angle / (Mathf.PI * 2) + .5f, r * .2f, 14, 1, 433, 3);
            float a = (1 - Surfaces.Smooth(.15f, .55f + rays * .45f, r)) * (.7f + Surfaces.Fbm(u, v, 12, 434, 3) * .45f);
            return new Color(1, 1, 1, Mathf.Clamp01(a));
        });

        public static Texture2D CrackMask() => Data("vk-crack", 256, false, (u, v) =>
        {
            // A jagged crack running down with a couple of branches.
            float a = 0;
            for (int k = 0; k < 3; k++)
            {
                float start = k == 0 ? .5f : .5f + (k - 1.5f) * .3f;
                float top = k == 0 ? 1 : .55f + k * .1f;
                float wander = (Surfaces.Fbm(v, k * .3f, 6, 1, 435 + k, 4) - .5f) * .5f;
                float jag = (Surfaces.Fbm(v, k * .3f, 40, 1, 438 + k, 2) - .5f) * .06f;
                float cx = start + wander * (k == 0 ? 1 : .6f) + jag + (k == 0 ? 0 : (top - v) * (k == 1 ? -.4f : .4f));
                float width = (k == 0 ? .012f : .007f) * (.4f + v);
                float d = Mathf.Abs(u - cx);
                float along = k == 0 ? 1 : Surfaces.Smooth(0, .05f, top - v) * Surfaces.Smooth(top - .5f, top - .3f, v);
                a = Mathf.Max(a, (1 - Surfaces.Smooth(width * .4f, width, d)) * along);
                a = Mathf.Max(a, (1 - Surfaces.Smooth(width, width * 5, d)) * along * .25f);
            }
            a *= Surfaces.Smooth(0, .08f, v) * Surfaces.Smooth(1, .9f, v);
            return new Color(1, 1, 1, Mathf.Clamp01(a));
        });

        // ---------- Surfaces ----------

        // Rubble masonry of porous tezontle in rough courses, set in lime mortar. cx, cy: stones across the tile.
        private static void Rubble(float u, float v, int cx, int cy, int seed, ref Texel t)
        {
            float wu = u + (Surfaces.Fbm(u, v, Mathf.Max(1, cx / 4), Mathf.Max(1, cy / 4), seed, 3) - .5f) * 1.2f / cx;
            float wv = v + (Surfaces.Fbm(u, v, Mathf.Max(1, cx / 4), Mathf.Max(1, cy / 4), seed + 1, 3) - .5f) * .8f / cy;
            Surfaces.Cells(wu, wv, cx, cy, seed + 2, out float f1, out float f2, out uint id, out _);
            float d = (f2 - f1) * .5f;
            // Some stones are big rough blocks spanning several small ones.
            Surfaces.Cells(wu, wv, Mathf.Max(1, cx / 2), Mathf.Max(1, cy / 2), seed + 7, out float b1, out float b2, out uint bid, out _);
            if ((bid & 7) < 2)
            {
                d = (b2 - b1) * .5f * 2;
                id = bid * 2654435761u;
            }
            float joint = .022f + Surfaces.Fbm(u, v, Mathf.Max(2, cx / 2), Mathf.Max(2, cy / 2), seed + 8, 3) * .05f;
            float stone = Surfaces.Smooth(joint, joint + .045f, d);
            float dome = Surfaces.Smooth(.03f, .3f, d);
            uint kind = id & 15;
            Color rock = kind < 5 ? new Color(.5f, .25f, .19f) : kind < 8 ? new Color(.57f, .29f, .21f) : kind < 11 ? new Color(.3f, .19f, .16f)
                : kind < 13 ? new Color(.43f, .22f, .21f) : kind < 14 ? new Color(.42f, .4f, .38f) : new Color(.62f, .57f, .52f);
            float tint = ((id >> 4) & 255) / 255f - .5f;
            float grain = Surfaces.Fbm(u, v, cx * 6, cy * 6, seed + 3, 3);
            Surfaces.Cells(u, v, cx * 9, cy * 9, seed + 4, out float pf, out _, out uint pid, out _);
            float porous = kind < 8 || (kind >= 11 && kind < 13) ? .25f + ((id >> 12) & 3) * .25f : 0;
            float pore = (pid & 3) == 0 ? (1 - Surfaces.Smooth(.06f, .17f, pf)) * porous : 0;
            Color c = rock * (.82f + tint * .3f + grain * .25f);
            c = Color.Lerp(c, c * .55f, pore * .7f);
            float dirt = Surfaces.Fbm(u, v, Mathf.Max(2, cx / 3), Mathf.Max(2, cy / 3), seed + 5, 4);
            Color mortar = new Color(.56f, .53f, .48f) * (.72f + dirt * .32f + grain * .1f);
            t.Color = Color.Lerp(mortar, c, stone);
            t.Height = stone * (.006f + dome * .014f) + grain * .002f - pore * .003f * stone;
            t.Smoothness = Mathf.Lerp(.08f, .17f + grain * .06f, stone);
        }

        public static Surface Tezontle(int seed = 441, float metres = 2.4f) =>
            Surfaces.Bake($"vk-tezontle-{seed}-{metres:F1}", 512, metres, (float u, float v, ref Texel t) => Rubble(u, v, 9, 13, seed, ref t));

        // Pinkish grey cantera for carved trims: fine grain, pores, weathering runs and chipped spots.
        public static Surface Cantera(int seed = 451, float metres = 1.6f) =>
            Surfaces.Bake($"vk-cantera-{seed}-{metres:F1}", 512, metres, (float u, float v, ref Texel t) =>
            {
                float broad = Surfaces.Fbm(u, v, 3, seed, 4);
                float grain = Surfaces.Fbm(u, v, 64, seed + 1, 2);
                float runs = Surfaces.Smooth(.55f, .85f, Surfaces.Fbm(u, v, 18, 2, seed + 2, 3)) * Surfaces.Smooth(.3f, .7f, broad);
                float chip = Surfaces.Smooth(.71f, .75f, Surfaces.Fbm(u, v, 6, seed + 3, 4));
                Surfaces.Cells(u, v, 34, 34, seed + 4, out float pf, out _, out uint pid, out _);
                float pore = (pid & 15) == 0 ? (1 - Surfaces.Smooth(.06f, .16f, pf)) * .6f : 0;
                Surfaces.Cells(u, v, 9, 9, seed + 5, out float lf, out _, out uint lid, out _);
                float lichen = (lid & 7) == 0 ? (1 - Surfaces.Smooth(.15f, .3f, lf)) * Surfaces.Fbm(u, v, 40, seed + 6, 2) : 0;
                Color c = new Color(.62f, .57f, .53f) * (.82f + broad * .25f + grain * .1f);
                c = Color.Lerp(c, new Color(.36f, .33f, .32f), runs * .55f);
                c = Color.Lerp(c, new Color(.74f, .69f, .63f), chip * .7f);
                c = Color.Lerp(c, c * .5f, pore);
                c = Color.Lerp(c, new Color(.62f, .6f, .45f), lichen * .5f);
                t.Color = c;
                t.Height = broad * .003f + grain * .0008f - chip * .0025f - pore * .001f;
                t.Smoothness = .16f + grain * .06f - runs * .05f;
            });

        // Dark vesicular basalt with faint column banding, rust stains and ash dust.
        public static Surface Basalt(int seed = 461, float metres = 1.8f, float dust = 0) =>
            Surfaces.Bake($"vk-basalt-{seed}-{metres:F1}-{dust:F2}", 512, metres, (float u, float v, ref Texel t) =>
            {
                float broad = Surfaces.Fbm(u, v, 4, seed, 4);
                float grain = Surfaces.Fbm(u, v, 56, seed + 1, 2);
                float band = Mathf.Sin((v * 9 + broad * 1.5f) * Mathf.PI * 2) * .5f + .5f;
                Surfaces.Cells(u, v, 44, 44, seed + 2, out float vf, out _, out uint vid, out _);
                float hole = (vid & 1) == 0 ? 1 - Surfaces.Smooth(.1f, .28f, vf) : 0;
                float rust = Surfaces.Smooth(.62f, .8f, Surfaces.Fbm(u, v, 5, seed + 3, 4)) * .6f;
                float ash = Mathf.Max(Surfaces.Smooth(.58f, .78f, Surfaces.Fbm(u, v, 6, seed + 4, 4)), Surfaces.Smooth(.3f, .7f, Surfaces.Fbm(u, v, 9, seed + 5, 4)) * dust);
                Color c = new Color(.34f, .33f, .335f) * (.8f + broad * .32f + band * .1f + grain * .12f);
                c = Color.Lerp(c, new Color(.42f, .24f, .15f), rust);
                c = Color.Lerp(c, c * .5f, hole);
                c = Color.Lerp(c, new Color(.56f, .55f, .53f), ash * .6f * (1 - hole));
                t.Color = c;
                t.Height = broad * .006f + band * .0015f + grain * .0012f - hole * .003f;
                t.Smoothness = .2f + grain * .1f - ash * .1f;
            });

        // Blocky scoria: black and brown glassy rock with rusty oxidised faces.
        public static Surface Scoria(int seed = 471, float metres = 2.2f) =>
            Surfaces.Bake($"vk-scoria-{seed}-{metres:F1}", 512, metres, (float u, float v, ref Texel t) =>
            {
                float broad = Surfaces.Fbm(u, v, 3, seed, 4);
                float grain = Surfaces.Fbm(u, v, 40, seed + 1, 3);
                Surfaces.Cells(u, v, 26, 26, seed + 2, out float vf, out _, out uint vid, out _);
                float hole = (vid & 3) == 0 ? 1 - Surfaces.Smooth(.08f, .24f, vf) : 0;
                float rust = Surfaces.Smooth(.5f, .78f, Surfaces.Fbm(u, v, 4, seed + 3, 4));
                float glass = Surfaces.Smooth(.7f, .85f, Surfaces.Fbm(u, v, 20, seed + 4, 2));
                float ash = Surfaces.Smooth(.62f, .8f, Surfaces.Fbm(u, v, 5, seed + 5, 4));
                Color c = Color.Lerp(new Color(.3f, .275f, .265f), new Color(.46f, .26f, .17f), rust * .75f) * (.78f + broad * .4f + grain * .18f);
                c = Color.Lerp(c, c * .55f, hole);
                c = Color.Lerp(c, new Color(.52f, .5f, .48f), ash * .55f * (1 - hole));
                t.Color = c;
                t.Height = broad * .02f + grain * .004f - hole * .008f;
                t.Smoothness = .14f + glass * .4f - ash * .08f;
            });

        // Bronze with green verdigris runs and dark grime. Uses the metal layer.
        public static Surface Bronze(int seed = 481) =>
            Surfaces.Bake($"vk-bronze-{seed}", 256, .8f, (float u, float v, ref Texel t) =>
            {
                float broad = Surfaces.Fbm(u, v, 3, seed, 4);
                float runs = Surfaces.Smooth(.5f, .8f, Surfaces.Fbm(u, v, 14, 2, seed + 1, 3) + broad * .3f);
                float grime = Surfaces.Smooth(.55f, .8f, Surfaces.Fbm(u, v, 5, seed + 2, 4));
                Color metal = new Color(.58f, .4f, .2f) * (.85f + broad * .25f);
                Color patina = new Color(.28f, .48f, .4f) * (.8f + broad * .3f);
                float green = Mathf.Max(runs * .8f, Surfaces.Smooth(.6f, .75f, broad) * .5f);
                t.Color = Color.Lerp(Color.Lerp(metal, patina, green), new Color(.12f, .1f, .08f), grime * .5f);
                t.Metallic = (1 - green) * (1 - grime * .5f);
                t.Smoothness = Mathf.Lerp(.55f, .2f, Mathf.Max(green, grime));
                t.Height = green * .0008f + broad * .0005f;
            }, metal: true);

        // Powdery volcanic ash with small clumps, for ledges and drifts.
        public static Surface Ash(int seed = 491) =>
            Surfaces.Bake($"vk-ash-{seed}", 256, 1.2f, (float u, float v, ref Texel t) =>
            {
                float broad = Surfaces.Fbm(u, v, 4, seed, 4);
                float fine = Surfaces.Fbm(u, v, 48, seed + 1, 2);
                Surfaces.Cells(u, v, 20, 20, seed + 2, out float cf, out _, out uint cid, out _);
                float clump = (cid & 3) == 0 ? 1 - Surfaces.Smooth(.1f, .3f, cf) : 0;
                t.Color = new Color(.52f, .5f, .48f) * (.82f + broad * .28f + fine * .1f) * (1 - clump * .25f);
                t.Height = broad * .006f + fine * .001f + clump * .002f;
                t.Smoothness = .05f + fine * .04f;
            });

        // Breadcrust volcanic bomb: a dark glassy crust split by glowing cracks (emission).
        public static Surface Bomb(int seed = 501) =>
            Surfaces.Bake($"vk-bomb-{seed}", 256, .7f, (float u, float v, ref Texel t) =>
            {
                float wu = u + (Surfaces.Fbm(u, v, 3, seed, 3) - .5f) * .1f, wv = v + (Surfaces.Fbm(u, v, 3, seed + 1, 3) - .5f) * .1f;
                Surfaces.Cells(wu, wv, 5, 5, seed + 2, out float f1, out float f2, out _, out _);
                Surfaces.Cells(wu, wv, 13, 13, seed + 3, out float g1, out float g2, out _, out _);
                float crack = 1 - Surfaces.Smooth(.015f, .06f, (f2 - f1) * .5f);
                float fine = (1 - Surfaces.Smooth(.01f, .04f, (g2 - g1) * .5f)) * .6f;
                float hot = Mathf.Max(crack, fine);
                float grain = Surfaces.Fbm(u, v, 32, seed + 4, 3);
                t.Color = Color.Lerp(new Color(.16f, .13f, .12f) * (.8f + grain * .5f), new Color(.45f, .16f, .06f), hot);
                t.Glow = Color.Lerp(new Color(.6f, .08f, .01f), new Color(1, .55f, .15f), crack) * hot + new Color(.2f, .025f, 0) * (1 - hot);
                t.Height = (1 - crack) * .006f + grain * .001f - fine * .002f;
                t.Smoothness = .3f + grain * .15f - hot * .1f;
            }, glow: true);

        // The atrium paving, not tiled: rows of irregular andesite flagstones with ash in the joints, cracked slabs,
        // old blast marks, spattered lava and the round base of the atrial cross in the middle.
        // Covers the inner atrium (x -4.75..4.75, z -3.35..3.35).
        public static Surface Flagstones()
        {
            const float width = 9.5f, depth = 6.7f;
            const int seed = 511;
            // Course boundaries across z and slab joints along x for each course.
            var rows = new List<float> { 0 };
            var random = new System.Random(seed);
            while (rows[^1] < depth)
                rows.Add(rows[^1] + .48f + (float)random.NextDouble() * .38f);
            var joints = new List<float[]>();
            for (int r = 0; r < rows.Count; r++)
            {
                var list = new List<float> { -(float)random.NextDouble() * .6f };
                while (list[^1] < width)
                    list.Add(list[^1] + .55f + (float)random.NextDouble() * .8f);
                joints.Add(list.ToArray());
            }
            Vector2[] blasts = { new(-2.4f, 1.3f), new(2.9f, -1.5f), new(.9f, 2.5f), new(-3.6f, -2.2f) };
            return Surfaces.Bake("vk-flagstones", 1024, Mathf.Max(width, depth), (float u, float v, ref Texel t) =>
            {
                float x = u * width, z = v * depth;
                int row = 0;
                while (row < rows.Count - 2 && z > rows[row + 1])
                    row++;
                float[] cuts = joints[row];
                int slab = 0;
                while (slab < cuts.Length - 2 && x > cuts[slab + 1])
                    slab++;
                float edge = Mathf.Min(Mathf.Min(z - rows[row], rows[row + 1] - z), Mathf.Min(x - cuts[slab], cuts[slab + 1] - x));
                uint h = Surfaces.HashBits(slab, row, seed);
                float tint = (h & 255) / 255f, kind = ((h >> 8) & 255) / 255f;
                float joint = Surfaces.Smooth(.004f, .012f, edge);
                float bevel = Surfaces.Smooth(.006f, .035f, edge);
                float grain = Surfaces.Fbm(u, v, 96, 68, seed + 1, 2);
                float broad = Surfaces.Fbm(u, v, 10, 7, seed + 2, 4);
                Color stone = kind < .62f ? new Color(.43f, .42f, .41f) : kind < .86f ? new Color(.5f, .45f, .42f) : new Color(.33f, .33f, .34f);
                Color c = stone * (.82f + (tint - .5f) * .22f + broad * .2f + grain * .1f);
                // Worn smooth where people walked, pitted elsewhere.
                Surfaces.Cells(u, v, 160, 112, seed + 3, out float pf, out _, out uint pid, out _);
                float pit = (pid & 63) == 0 ? 1 - Surfaces.Smooth(.1f, .3f, pf) : 0;
                c = Color.Lerp(c, c * .8f, pit * .5f);
                // Heat cracks across some slabs.
                float crackNet = Surfaces.Ridged(u, v, 14, 10, seed + 4, 3);
                float cracked = ((h >> 16) & 3) == 0 ? Surfaces.Smooth(.955f, .99f, crackNet) : 0;
                c = Color.Lerp(c, c * .3f, cracked);
                // Ash: in the joints, drifted toward the walls at the back and left, and in soft patches.
                float drift = Surfaces.Smooth(.45f, 1, v) * .5f + Surfaces.Smooth(.35f, 0, u) * .35f;
                float ash = Mathf.Clamp01(Surfaces.Smooth(.55f, .8f, Surfaces.Fbm(u, v, 7, 5, seed + 5, 4) + drift * .4f) * .7f + (1 - joint) * .8f);
                Color ashColor = new Color(.52f, .5f, .48f) * (.85f + grain * .2f);
                c = Color.Lerp(c, ashColor, ash * .65f);
                // Old blast marks and black lava spatter.
                var p = new Vector2(x - width / 2, z - depth / 2);
                float soot = 0;
                foreach (Vector2 b in blasts)
                {
                    Vector2 d = p - b;
                    float angle = Mathf.Atan2(d.y, d.x);
                    float rays = Surfaces.Fbm(angle / (Mathf.PI * 2) + .5f, .5f, 12, 1, seed + 6, 3);
                    soot = Mathf.Max(soot, 1 - Surfaces.Smooth(.2f, .7f + rays * .9f, d.magnitude));
                }
                Surfaces.Cells(u, v, 60, 42, seed + 7, out float sf, out _, out uint sid, out _);
                float edgeZone = Surfaces.Smooth(.3f, .05f, Mathf.Min(Mathf.Min(u, 1 - u), Mathf.Min(v, 1 - v)));
                float spatter = (sid & 31) < 2 ? (1 - Surfaces.Smooth(.14f, .3f, sf)) * edgeZone * .85f : 0;
                // Joints filled with grit and ash.
                Color grit = Color.Lerp(new Color(.19f, .18f, .17f), ashColor, .45f) * (.8f + broad * .3f);
                Color paved = Color.Lerp(grit, c, joint);
                // The atrial cross base: a round cantera stone with a carved cross, set flush in the paving.
                float ring = p.magnitude;
                float plinth = 1 - Surfaces.Smooth(.6f, .615f, ring);
                float groove = 1 - Surfaces.Smooth(.012f, .02f, Mathf.Abs(ring - .53f));
                float cross = (Mathf.Abs(p.x) < .045f && Mathf.Abs(p.y) < .38f) || (Mathf.Abs(p.y - .1f) < .045f && Mathf.Abs(p.x) < .24f) ? 1 : 0;
                Color cantera = new Color(.6f, .55f, .51f) * (.85f + broad * .2f + grain * .1f);
                Color plinthColor = Color.Lerp(Color.Lerp(cantera, cantera * .55f, Mathf.Max(cross * .75f, groove)), ashColor, ash * .25f);
                paved = Color.Lerp(paved, plinthColor, plinth);
                paved = Color.Lerp(paved, grit, 1 - Surfaces.Smooth(.004f, .012f, Mathf.Abs(ring - .61f)));
                // Soot and spatter lie over everything.
                paved = Color.Lerp(paved, new Color(.06f, .055f, .055f), soot * .75f);
                t.Color = Color.Lerp(paved, new Color(.04f, .035f, .035f), spatter);
                float slabRelief = Mathf.Lerp(bevel * .008f, .006f - cross * .004f - groove * .003f, plinth);
                t.Height = slabRelief + broad * .002f + grain * .0006f - pit * .0015f - cracked * .002f;
                t.Smoothness = Mathf.Lerp(.06f, .22f + (1 - broad) * .1f - ash * .12f, Mathf.Max(joint, plinth)) + spatter * .25f;
            }, tile: false);
        }

        // The church front, not tiled: tezontle rubble with traces of old lime plaster, soot rising from the lava,
        // lime streaks under the cornices and long cracks. Covers width by height metres from the bottom left.
        public static Surface FacadeWall(float width, float height)
        {
            const int seed = 521;
            int cx = Mathf.RoundToInt(width / .27f), cy = Mathf.RoundToInt(height / .185f);
            return Surfaces.Bake($"vk-facade-{width:F1}-{height:F1}", 768, Mathf.Max(width, height), (float u, float v, ref Texel t) =>
            {
                Rubble(u, v, cx, cy, seed, ref t);
                float x = u * width, y = v * height;
                // Patches of the old lime plaster that once covered the stone.
                float plaster = Surfaces.Smooth(.67f, .7f, Surfaces.Fbm(u, v, 6, 7, seed + 10, 5) + Surfaces.Smooth(.35f, .8f, v) * .08f) * .85f;
                float plasterGrain = Surfaces.Fbm(u, v, 80, 96, seed + 11, 2);
                Color lime = new Color(.55f, .52f, .47f) * (.75f + plasterGrain * .25f);
                t.Color = Color.Lerp(t.Color, lime, plaster);
                t.Height += plaster * .012f;
                t.Smoothness = Mathf.Lerp(t.Smoothness, .14f, plaster);
                // Lime streaks running down from the cornices.
                float streaks = Surfaces.Smooth(.55f, .85f, Surfaces.Fbm(u, v, 36, 3, seed + 12, 3));
                float below = Surfaces.Smooth(1.4f, 0, Mathf.Repeat(5.45f - y, 3.1f)) * (y < 8.2f ? 1 : 0);
                t.Color = Color.Lerp(t.Color, new Color(.62f, .6f, .56f), streaks * below * .45f);
                // Soot from the lava at the foot, licking up in tongues, and around the doorway.
                float tongues = Surfaces.Fbm(u, v * .3f, 9, 2, seed + 13, 4);
                float soot = 1 - Surfaces.Smooth(1.2f + tongues * 3.6f, 3.6f + tongues * 4.2f, y);
                float door = Mathf.Abs(x - width / 2);
                soot = Mathf.Max(soot, (1 - Surfaces.Smooth(1.3f, 2.8f, door)) * (1 - Surfaces.Smooth(4.6f, 6.4f + tongues * 1.5f, y)) * .8f);
                t.Color = Color.Lerp(t.Color, new Color(.05f, .045f, .045f), soot * .82f);
                t.Smoothness -= soot * .05f;
                // Long cracks from the broken top right and beside the door.
                float crack = 0;
                for (int k = 0; k < 3; k++)
                {
                    float x0 = k == 0 ? width * .82f : k == 1 ? width * .26f : width * .66f;
                    float drift = (Surfaces.Fbm(v, k * .31f, 7, 1, seed + 20 + k, 4) - .5f) * 1.6f + (Surfaces.Fbm(v, k * .31f, 48, 1, seed + 24 + k, 2) - .5f) * .22f;
                    float top = k == 0 ? height : k == 1 ? height * .62f : height * .8f, bottom = k == 0 ? height * .38f : k == 1 ? height * .3f : height * .55f;
                    float span = Surfaces.Smooth(bottom, bottom + .6f, y) * Surfaces.Smooth(top + .1f, top - .4f, y);
                    float d = Mathf.Abs(x - (x0 + drift + (top - y) * (k == 2 ? -.12f : .06f)));
                    crack = Mathf.Max(crack, (1 - Surfaces.Smooth(.008f, .03f, d)) * span);
                }
                t.Color = Color.Lerp(t.Color, new Color(.03f, .025f, .025f), crack);
                t.Height -= crack * .012f;
            }, tile: false);
        }

        // ---------- Meshes ----------

        private static readonly Vector3[] IcoPoints;
        private static readonly int[] IcoFaces;

        static VolcanoKit()
        {
            float g = (1 + Mathf.Sqrt(5)) / 2;
            var points = new List<Vector3>
            {
                new(-1, g, 0), new(1, g, 0), new(-1, -g, 0), new(1, -g, 0), new(0, -1, g), new(0, 1, g),
                new(0, -1, -g), new(0, 1, -g), new(g, 0, -1), new(g, 0, 1), new(-g, 0, -1), new(-g, 0, 1)
            };
            var faces = new List<int>
            {
                0, 11, 5, 0, 5, 1, 0, 1, 7, 0, 7, 10, 0, 10, 11, 1, 5, 9, 5, 11, 4, 11, 10, 2, 10, 7, 6, 7, 1, 8,
                3, 9, 4, 3, 4, 2, 3, 2, 6, 3, 6, 8, 3, 8, 9, 4, 9, 5, 2, 4, 11, 6, 2, 10, 8, 6, 7, 9, 8, 1
            };
            // One subdivision: 42 points, 80 faces.
            var midpoints = new Dictionary<long, int>();
            int Mid(int a, int b)
            {
                long key = a < b ? ((long)a << 32) | (uint)b : ((long)b << 32) | (uint)a;
                if (midpoints.TryGetValue(key, out int index))
                    return index;
                points.Add(((points[a] + points[b]) * .5f).normalized);
                return midpoints[key] = points.Count - 1;
            }
            for (int i = 0; i < points.Count; i++)
                points[i] = points[i].normalized;
            var next = new List<int>();
            for (int f = 0; f < faces.Count; f += 3)
            {
                int a = faces[f], b = faces[f + 1], c = faces[f + 2];
                int ab = Mid(a, b), bc = Mid(b, c), ca = Mid(c, a);
                next.AddRange(new[] { a, ab, ca, b, bc, ab, c, ca, bc, ab, bc, ca });
            }
            IcoPoints = points.ToArray();
            IcoFaces = next.ToArray();
        }

        // A fractured block of lava: a lumpy ball cut by a few planes into flat broken faces, flat shaded.
        // Unit size, resting near y = -0.5 at its base.
        public static Mesh Chunk(int seed) => Cached($"vk-chunk-{seed}", () =>
        {
            var random = new System.Random(seed);
            var cuts = new List<(Vector3 normal, float offset)>();
            int count = 4 + random.Next(4);
            for (int i = 0; i < count; i++)
            {
                var n = new Vector3((float)random.NextDouble() * 2 - 1, (float)random.NextDouble() * 1.6f - .5f, (float)random.NextDouble() * 2 - 1).normalized;
                cuts.Add((n, .3f + (float)random.NextDouble() * .14f));
            }
            var points = new Vector3[IcoPoints.Length];
            for (int i = 0; i < points.Length; i++)
            {
                Vector3 p = IcoPoints[i];
                float r = .5f * (1 + (MeshKit.Noise3(p * 1.7f, seed) - .5f) * .55f);
                Vector3 q = p * r;
                foreach (var (n, offset) in cuts)
                {
                    float d = Vector3.Dot(q, n);
                    if (d > offset)
                        q -= n * (d - offset);
                }
                if (q.y < -.32f)
                    q.y = -.32f - (q.y + .32f) * .2f;
                points[i] = q;
            }
            // Soft facets: each face keeps most of its own normal but leans toward the rounded one, so blocks read as
            // broken rock instead of folded paper.
            var smooth = new Vector3[points.Length];
            for (int f = 0; f < IcoFaces.Length; f += 3)
            {
                Vector3 a = points[IcoFaces[f]], b = points[IcoFaces[f + 1]], c = points[IcoFaces[f + 2]];
                Vector3 n = Vector3.Cross(b - a, c - a);
                if (Vector3.Dot(n, a + b + c) < 0)
                    n = -n;
                smooth[IcoFaces[f]] += n;
                smooth[IcoFaces[f + 1]] += n;
                smooth[IcoFaces[f + 2]] += n;
            }
            var builder = new MeshBuilder();
            for (int f = 0; f < IcoFaces.Length; f += 3)
            {
                int ia = IcoFaces[f], ib = IcoFaces[f + 1], ic = IcoFaces[f + 2];
                Vector3 a = points[ia], b = points[ib], c = points[ic];
                Vector3 n = Vector3.Cross(b - a, c - a);
                if (n.sqrMagnitude < 1e-10f)
                    continue;
                if (Vector3.Dot(n, a + b + c) < 0)
                    n = -n;
                n.Normalize();
                Vector3 m = new(Mathf.Abs(n.x), Mathf.Abs(n.y), Mathf.Abs(n.z));
                Vector2 Map(Vector3 p) => m.x >= m.y && m.x >= m.z ? new Vector2(p.z, p.y) : m.y >= m.z ? new Vector2(p.x, p.z) : new Vector2(p.x, p.y);
                builder.Triangle(a, b, c, Map(a), Map(b), Map(c), (n * .6f + smooth[ia].normalized * .4f).normalized,
                    (n * .6f + smooth[ib].normalized * .4f).normalized, (n * .6f + smooth[ic].normalized * .4f).normalized);
            }
            return builder.Build("bloque");
        });

        // Columnar basalt: irregular polygonal columns from a jittered Voronoi tiling around a footprint. top(center,
        // outside) gives each column's top from its center and how far it lies outside the footprint (negative inside).
        public static Mesh Columns(string key, Vector2 center, Vector2 size, float spacing, float margin, int seed, Func<Vector2, float, float> top,
            float bottom, float tile = 1.8f, int part = 0)
        {
            var random = new System.Random(seed);
            var points = new List<Vector2>();
            float hx = size.x / 2 + margin, hz = size.y / 2 + margin;
            int row = 0;
            for (float z = -hz; z <= hz + .001f; z += spacing * .866f, row++)
                for (float x = -hx + (row % 2) * spacing * .5f; x <= hx + .001f; x += spacing)
                    points.Add(center + new Vector2(x + ((float)random.NextDouble() - .5f) * spacing * .55f, z + ((float)random.NextDouble() - .5f) * spacing * .55f));
            var builder = new MeshBuilder();
            float reach = spacing * 2.2f;
            foreach (Vector2 p in points)
            {
                var cell = new List<Vector2>
                {
                    p + new Vector2(-reach, -reach), p + new Vector2(reach, -reach), p + new Vector2(reach, reach), p + new Vector2(-reach, reach)
                };
                foreach (Vector2 q in points)
                {
                    if (q == p || (q - p).sqrMagnitude > reach * reach * 1.5f)
                        continue;
                    cell = Clip(cell, (p + q) * .5f, (q - p).normalized);
                    if (cell.Count < 3)
                        break;
                }
                if (cell.Count < 3)
                    continue;
                Vector2 c = Centroid(cell);
                float outside = Mathf.Max(Mathf.Abs(c.x - center.x) - size.x / 2, Mathf.Abs(c.y - center.y) - size.y / 2);
                if (outside > margin)
                    continue;
                // Columns inside are cut to the footprint so the walkable tops match it; columns outside lose any part inside.
                if (outside <= 0)
                {
                    cell = Clip(cell, center + new Vector2(size.x / 2, 0), Vector2.right);
                    cell = Clip(cell, center - new Vector2(size.x / 2, 0), Vector2.left);
                    cell = Clip(cell, center + new Vector2(0, size.y / 2), Vector2.up);
                    cell = Clip(cell, center - new Vector2(0, size.y / 2), Vector2.down);
                }
                else if (Mathf.Abs(c.x - center.x) - size.x / 2 > Mathf.Abs(c.y - center.y) - size.y / 2)
                {
                    float side = Mathf.Sign(c.x - center.x);
                    cell = Clip(cell, center + new Vector2(side * size.x / 2, 0), new Vector2(-side, 0));
                }
                else
                {
                    float side = Mathf.Sign(c.y - center.y);
                    cell = Clip(cell, center + new Vector2(0, side * size.y / 2), new Vector2(0, -side));
                }
                if (cell.Count < 3)
                    continue;
                c = Centroid(cell);
                float y = top(c, outside);
                if (y < bottom + .15f)
                    continue;
                var offset = new Vector2((float)random.NextDouble(), (float)random.NextDouble()) * tile;
                AddColumn(builder, Inset(cell, c, .016f), c, y, bottom, Mathf.Min(.05f, spacing * .09f), tile, offset, part);
            }
            return builder.Build(key);
        }

        private static Vector2 Centroid(List<Vector2> polygon)
        {
            Vector2 c = Vector2.zero;
            foreach (Vector2 v in polygon)
                c += v;
            return c / polygon.Count;
        }

        // Keeps the part of a convex polygon on the side of the line through `point` facing away from `normal`.
        private static List<Vector2> Clip(List<Vector2> polygon, Vector2 point, Vector2 normal)
        {
            var result = new List<Vector2>();
            for (int i = 0; i < polygon.Count; i++)
            {
                Vector2 a = polygon[i], b = polygon[(i + 1) % polygon.Count];
                float da = Vector2.Dot(a - point, normal), db = Vector2.Dot(b - point, normal);
                if (da <= 0)
                    result.Add(a);
                if (da * db < 0)
                    result.Add(a + (b - a) * (da / (da - db)));
            }
            return result;
        }

        private static List<Vector2> Inset(List<Vector2> polygon, Vector2 center, float amount)
        {
            var result = new List<Vector2>();
            foreach (Vector2 v in polygon)
            {
                Vector2 d = center - v;
                result.Add(v + d * Mathf.Min(.45f, amount / Mathf.Max(.001f, d.magnitude)));
            }
            return result;
        }

        private static void AddColumn(MeshBuilder builder, List<Vector2> cell, Vector2 c, float top, float bottom, float chamfer, float tile, Vector2 offset, int part)
        {
            List<Vector2> inner = Inset(cell, c, chamfer);
            var apex = new Vector3(c.x, top + chamfer * .3f, c.y);
            float run = 0;
            for (int i = 0; i < cell.Count; i++)
            {
                int j = (i + 1) % cell.Count;
                Vector3 ti = new(inner[i].x, top, inner[i].y), tj = new(inner[j].x, top, inner[j].y);
                Vector3 oi = new(cell[i].x, top - chamfer, cell[i].y), oj = new(cell[j].x, top - chamfer, cell[j].y);
                if (part != 2)
                    builder.Triangle(apex, ti, tj, new Vector2(apex.x, apex.z) / tile + offset, new Vector2(ti.x, ti.z) / tile + offset, new Vector2(tj.x, tj.z) / tile + offset, Vector3.up);
                Vector2 e = cell[j] - cell[i];
                var outward = new Vector3(e.y, 0, -e.x);
                Vector2 mid = (cell[i] + cell[j]) * .5f;
                if (Vector2.Dot(new Vector2(outward.x, outward.z), mid - c) < 0)
                    outward = -outward;
                outward.Normalize();
                float length = e.magnitude;
                if (part != 2)
                    builder.Quad(ti, tj, oj, oi, new Vector2(run, top) / tile + offset, new Vector2(run + length, top) / tile + offset,
                        new Vector2(run + length, top - chamfer * 1.5f) / tile + offset, new Vector2(run, top - chamfer * 1.5f) / tile + offset, outward + Vector3.up);
                Vector3 bi = new(cell[i].x, bottom, cell[i].y), bj = new(cell[j].x, bottom, cell[j].y);
                if (part != 1)
                    builder.Quad(oi, oj, bj, bi, new Vector2(run, top) / tile + offset, new Vector2(run + length, top) / tile + offset,
                    new Vector2(run + length, bottom) / tile + offset, new Vector2(run, bottom) / tile + offset, outward);
                run += length;
            }
        }

        // A prism from an outline in XY extruded along Z (front face at -depth/2). The front face maps
        // (p - uvOrigin) / uvSize; the back and the sides are mapped in metres divided by tile.
        // part: 0 everything, 1 only the front face, 2 everything but the front face.
        public static Mesh Slab(string key, Vector2[] outline, float depth, Vector2 uvOrigin, Vector2 uvSize, float tile, int part = 0) => Cached($"vk-slab-{key}-{part}", () =>
        {
            var builder = new MeshBuilder();
            List<int> cap = Triangulate(outline);
            float front = -depth / 2, back = depth / 2;
            for (int i = 0; i < cap.Count; i += 3)
            {
                Vector2 a = outline[cap[i]], b = outline[cap[i + 1]], c = outline[cap[i + 2]];
                if (part != 2)
                    builder.Triangle(new Vector3(a.x, a.y, front), new Vector3(b.x, b.y, front), new Vector3(c.x, c.y, front),
                        Vector2.Scale(a - uvOrigin, Inverse(uvSize)), Vector2.Scale(b - uvOrigin, Inverse(uvSize)), Vector2.Scale(c - uvOrigin, Inverse(uvSize)), Vector3.back);
                if (part != 1)
                    builder.Triangle(new Vector3(a.x, a.y, back), new Vector3(b.x, b.y, back), new Vector3(c.x, c.y, back),
                        new Vector2(-a.x, a.y) / tile, new Vector2(-b.x, b.y) / tile, new Vector2(-c.x, c.y) / tile, Vector3.forward);
            }
            if (part == 1)
                return builder.Build(key);
            float area = 0;
            for (int i = 0; i < outline.Length; i++)
            {
                Vector2 a = outline[i], b = outline[(i + 1) % outline.Length];
                area += a.x * b.y - b.x * a.y;
            }
            float run = 0;
            for (int i = 0; i < outline.Length; i++)
            {
                Vector2 a = outline[i], b = outline[(i + 1) % outline.Length], e = b - a;
                var outward = new Vector3(e.y, -e.x, 0) * Mathf.Sign(area);
                float length = e.magnitude;
                builder.Quad(new Vector3(a.x, a.y, front), new Vector3(b.x, b.y, front), new Vector3(b.x, b.y, back), new Vector3(a.x, a.y, back),
                    new Vector2(run, front) / tile, new Vector2(run + length, front) / tile, new Vector2(run + length, back) / tile, new Vector2(run, back) / tile, outward);
                run += length;
            }
            return builder.Build(key);
        });

        private static Vector2 Inverse(Vector2 v) => new(1 / v.x, 1 / v.y);

        // A straight molding: `profile` lists (out, up) from the wall (out = 0) around to the wall again, swept along X
        // and centered; out points toward -Z, the side the facade faces.
        public static Mesh Molding(string key, Vector2[] profile, float length, float tile = 1.6f) => Cached($"vk-molding-{key}-{length:F2}", () =>
        {
            var builder = new MeshBuilder();
            float half = length / 2;
            Vector3 At(Vector2 p, float x) => new(x, p.y, -p.x);
            // The profile closes along the wall; its winding tells which side of each segment is outside.
            float area = 0;
            for (int i = 0; i < profile.Length; i++)
            {
                Vector2 p0 = profile[i], p1 = profile[(i + 1) % profile.Length];
                area += p0.x * p1.y - p1.x * p0.y;
            }
            float run = 0;
            for (int i = 0; i < profile.Length - 1; i++)
            {
                Vector2 a = profile[i], b = profile[i + 1];
                float segment = Vector2.Distance(a, b);
                if (segment < 1e-5f)
                    continue;
                var e = b - a;
                var normal2 = new Vector2(e.y, -e.x) * Mathf.Sign(area);
                var outward = new Vector3(0, normal2.y, -normal2.x);
                builder.Quad(At(a, -half), At(a, half), At(b, half), At(b, -half), new Vector2(-half, run) / tile, new Vector2(half, run) / tile,
                    new Vector2(half, run + segment) / tile, new Vector2(-half, run + segment) / tile, outward);
                run += segment;
            }
            List<int> cap = Triangulate(profile);
            for (int i = 0; i < cap.Count; i += 3)
                for (int side = -1; side <= 1; side += 2)
                {
                    Vector2 a = profile[cap[i]], b = profile[cap[i + 1]], c = profile[cap[i + 2]];
                    builder.Triangle(At(a, half * side), At(b, half * side), At(c, half * side), a / tile, b / tile, c / tile, Vector3.right * side);
                }
            return builder.Build(key);
        });

        // Arch stones (voussoirs) around a round opening of radius `inner`, `count` stones from left to right, the
        // keystone taller and standing proud. Centered on the arch center, front at -depth/2.
        public static Mesh Voussoirs(string key, float inner, float thickness, int count, float depth, float tile = 1.6f) => Cached($"vk-arch-{key}", () =>
        {
            var builder = new MeshBuilder();
            float gap = .012f;
            for (int k = 0; k < count; k++)
            {
                bool keystone = k == count / 2;
                float a0 = Mathf.PI - Mathf.PI * k / count, a1 = Mathf.PI - Mathf.PI * (k + 1) / count;
                float outer = inner + thickness * (keystone ? 1.35f : 1);
                float d = depth + (keystone ? .08f : 0);
                float g0 = gap / inner, g1 = gap / outer;
                var outline = new List<Vector2>();
                for (int s = 0; s <= 2; s++)
                {
                    float a = Mathf.Lerp(a0 - g0, a1 + g0, s / 2f);
                    outline.Add(new Vector2(Mathf.Cos(a), Mathf.Sin(a)) * inner);
                }
                for (int s = 2; s >= 0; s--)
                {
                    float a = Mathf.Lerp(a0 - g1, a1 + g1, s / 2f);
                    outline.Add(new Vector2(Mathf.Cos(a), Mathf.Sin(a)) * outer);
                }
                AddPrism(builder, outline.ToArray(), -d / 2, d / 2, tile);
            }
            return builder.Build(key);
        });

        // Adds a closed prism (outline in XY between z0 and z1) to a builder, mapped in metres.
        public static void AddPrism(MeshBuilder builder, Vector2[] outline, float z0, float z1, float tile)
        {
            List<int> cap = Triangulate(outline);
            for (int i = 0; i < cap.Count; i += 3)
            {
                Vector2 a = outline[cap[i]], b = outline[cap[i + 1]], c = outline[cap[i + 2]];
                builder.Triangle(new Vector3(a.x, a.y, z0), new Vector3(b.x, b.y, z0), new Vector3(c.x, c.y, z0), a / tile, b / tile, c / tile, Vector3.back);
                builder.Triangle(new Vector3(a.x, a.y, z1), new Vector3(b.x, b.y, z1), new Vector3(c.x, c.y, z1), a / tile, b / tile, c / tile, Vector3.forward);
            }
            float area = 0;
            for (int i = 0; i < outline.Length; i++)
            {
                Vector2 a = outline[i], b = outline[(i + 1) % outline.Length];
                area += a.x * b.y - b.x * a.y;
            }
            float run = 0;
            for (int i = 0; i < outline.Length; i++)
            {
                Vector2 a = outline[i], b = outline[(i + 1) % outline.Length], e = b - a;
                var outward = new Vector3(e.y, -e.x, 0) * Mathf.Sign(area);
                float length = e.magnitude;
                builder.Quad(new Vector3(a.x, a.y, z0), new Vector3(b.x, b.y, z0), new Vector3(b.x, b.y, z1), new Vector3(a.x, a.y, z1),
                    new Vector2(run, z0) / tile, new Vector2(run + length, z0) / tile, new Vector2(run + length, z1) / tile, new Vector2(run, z1) / tile, outward);
                run += length;
            }
        }

        // A church bell with its inside, mouth down, unit height.
        public static Mesh Bell() => MeshKit.Lathe("vk-campana", new[]
        {
            new Vector2(.9f, .001f), new Vector2(.88f, .2f), new Vector2(.75f, .245f), new Vector2(.55f, .255f), new Vector2(.35f, .29f), new Vector2(.2f, .35f),
            new Vector2(.08f, .42f), new Vector2(.02f, .46f), new Vector2(0, .48f), new Vector2(0, .5f), new Vector2(.04f, .505f), new Vector2(.1f, .47f),
            new Vector2(.2f, .41f), new Vector2(.35f, .345f), new Vector2(.55f, .305f), new Vector2(.75f, .29f), new Vector2(.88f, .27f), new Vector2(.96f, .22f),
            new Vector2(1, .12f), new Vector2(1, .001f)
        }, 28);

        // Ear clipping for a simple polygon in either winding.
        public static List<int> Triangulate(Vector2[] polygon)
        {
            var result = new List<int>();
            var indices = new List<int>();
            for (int i = 0; i < polygon.Length; i++)
                indices.Add(i);
            float area = 0;
            for (int i = 0; i < polygon.Length; i++)
            {
                Vector2 a = polygon[i], b = polygon[(i + 1) % polygon.Length];
                area += a.x * b.y - b.x * a.y;
            }
            if (area < 0)
                indices.Reverse();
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
                    foreach (int j in indices)
                    {
                        if (j == i0 || j == i1 || j == i2)
                            continue;
                        if (InTriangle(polygon[j], a, b, c))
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

        // A material for soft dark marks (soot, scorch, cracks) drawn over the scenery.
        public static Material Mark(Texture2D mask, Color color) => Visuals.Particles(mask, false, color);
    }
}
