using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using UnityEngine;

namespace GangFight
{
    // Tools shared by the canyon and temple stages: the GangFightStrataRock material (world-space rock with
    // strata, ground on top faces, gorge shade and mist), a mesh builder that fills uv1 for it, cutout foliage
    // atlases whose mipmaps keep their coverage, and a few noise helpers for shaping landforms.
    internal static class StrataKit
    {
        // ---------- Material ----------

        internal sealed class Look
        {
            public float RockMetres = 6, VariationMetres = 23, GroundMetres = 4, PatchMetres = 18;
            public float StrataBottom = -100, StrataTop = 20, StrataWarp = 1.5f, StrataDip;
            public float GroundStart = .6f, GroundWidth = .18f, GroundNoise = .35f, GroundAmount = 1;
            public float Streaks = .35f, StreakScale = 1, Variation = .35f, Relief = 1;
            public float GorgeDark = -1000, GorgeLit = -999, GorgeAmbient = 1, GorgeSun;
            public Color GorgeTint = new(.75f, .85f, 1), GroundTint = Color.white;
            public float MistBase = -60, MistFalloff = 20, MistDensity, SunGlowPower = 6;
            public Color MistColor = new(.7f, .75f, .85f), SunGlow = new(1, .8f, .55f, 0);
        }

        public static Material Material(string key, Surface rock, Surface ground, Texture2D strata, Look look)
        {
            if (!Visuals.Enabled)
                return null;
            Material material = Visuals.Custom("GangFightStrataRock", key);
            material.SetTexture("_RockMap", rock.Albedo);
            material.SetTexture("_RockNormal", rock.Normal);
            material.SetTexture("_GroundMap", ground.Albedo);
            material.SetTexture("_GroundNormal", ground.Normal);
            material.SetTexture("_StrataMap", strata);
            material.SetColor("_GroundTint", look.GroundTint);
            material.SetVector("_Scales", new Vector4(look.RockMetres, look.VariationMetres, look.GroundMetres, look.PatchMetres));
            material.SetVector("_Strata", new Vector4(look.StrataBottom, look.StrataTop, look.StrataWarp, look.StrataDip));
            material.SetVector("_Ground", new Vector4(look.GroundStart, look.GroundWidth, look.GroundNoise, look.GroundAmount));
            material.SetVector("_Streaks", new Vector4(look.Streaks, look.StreakScale, look.Variation, look.Relief));
            material.SetVector("_Gorge", new Vector4(look.GorgeDark, look.GorgeLit, look.GorgeAmbient, look.GorgeSun));
            material.SetColor("_GorgeTint", look.GorgeTint);
            material.SetVector("_Haze", new Vector4(look.MistBase, look.MistFalloff, look.MistDensity, look.SunGlowPower));
            material.SetColor("_HazeColor", look.MistColor);
            material.SetColor("_GlowColor", look.SunGlow);
            return material;
        }

        // A height gradient for the strata: each band is (top height in metres, color); fine bedding lines and
        // slight color drift inside every band keep it from reading as flat stripes.
        public static Texture2D Strata(string key, float bottom, float top, (float top, Color color)[] bands, int seed, float bedding = .5f)
        {
            return Cached($"strata-{key}", () =>
            {
                const int size = 1024;
                var pixels = new Color32[size * 4];
                for (int x = 0; x < size; x++)
                {
                    float y = Mathf.Lerp(bottom, top, (x + .5f) / size);
                    int index = bands.Length - 1;
                    for (int b = 0; b < bands.Length; b++)
                        if (y <= bands[b].top && (b == bands.Length - 1 || y > bands[b + 1].top))
                        {
                            index = b;
                            break;
                        }
                    if (y > bands[0].top)
                        index = 0;
                    Color c = bands[index].color;
                    // Soft transition into the band below over half a metre.
                    if (index + 1 < bands.Length)
                    {
                        float below = bands[index + 1].top;
                        c = Color.Lerp(bands[index + 1].color, c, Surfaces.Smooth(below - .3f, below + .5f, y));
                    }
                    float lines = Surfaces.Fbm(y / 40f - Mathf.Floor(y / 40f), .5f, 64, 1, seed, 3);
                    float drift = Surfaces.Fbm(y / 120f - Mathf.Floor(y / 120f), .5f, 9, 1, seed + 5, 3);
                    c *= 1 + (lines - .5f) * bedding + (drift - .5f) * .25f;
                    var texel = new Color32(Surfaces.Byte(c.r), Surfaces.Byte(c.g), Surfaces.Byte(c.b), 255);
                    for (int row = 0; row < 4; row++)
                        pixels[row * size + x] = texel;
                }
                var texture = new Texture2D(size, 4, TextureFormat.RGBA32, false, false)
                {
                    name = $"Estratos {key}",
                    wrapMode = TextureWrapMode.Clamp,
                    filterMode = FilterMode.Bilinear
                };
                texture.SetPixels32(pixels);
                texture.Apply(false, true);
                return texture;
            });
        }

        // ---------- Meshes ----------

        // Collects vertices with a per-vertex extra (uv1) for the strata material and other custom meshes.
        internal sealed class Builder
        {
            public readonly List<Vector3> Vertices = new();
            public readonly List<Vector3> Normals = new();
            public readonly List<Vector2> Uvs = new();
            public readonly List<Vector4> Extras = new();
            public readonly List<int> Triangles = new();

            public int Count => Vertices.Count;

            public int Add(Vector3 position, Vector4 extra = default, Vector2 uv = default, Vector3? normal = null)
            {
                Vertices.Add(position);
                Extras.Add(extra);
                Uvs.Add(uv);
                Normals.Add(normal ?? Vector3.up);
                return Vertices.Count - 1;
            }

            public void Triangle(int a, int b, int c)
            {
                Triangles.Add(a);
                Triangles.Add(b);
                Triangles.Add(c);
            }

            // A grid of rows by columns already added in row-major order starting at `start`.
            public void Grid(int start, int rows, int columns, bool flip = false)
            {
                for (int r = 0; r < rows - 1; r++)
                    for (int c = 0; c < columns - 1; c++)
                    {
                        int a = start + r * columns + c, b = a + columns;
                        if (flip)
                        {
                            Triangle(a, a + 1, b);
                            Triangle(a + 1, b + 1, b);
                        }
                        else
                        {
                            Triangle(a, b, a + 1);
                            Triangle(a + 1, b, b + 1);
                        }
                    }
            }

            public Mesh Build(string name, bool recalculateNormals = true)
            {
                var mesh = new Mesh { name = name };
                if (Vertices.Count > 65000)
                    mesh.indexFormat = UnityEngine.Rendering.IndexFormat.UInt32;
                mesh.SetVertices(Vertices);
                mesh.SetUVs(0, Uvs);
                mesh.SetUVs(1, Extras);
                mesh.SetTriangles(Triangles, 0);
                if (recalculateNormals)
                    mesh.RecalculateNormals();
                else
                    mesh.SetNormals(Normals);
                mesh.RecalculateBounds();
                return mesh;
            }
        }

        // ---------- Cutout atlases ----------

        // Uploads a square RGBA texture whose alpha is cut at `cutoff`, with mipmaps that keep the same coverage
        // so foliage does not thin out with distance.
        public static Texture2D Cutout(string name, int size, Color32[] pixels, float cutoff = .45f)
        {
            int levels = 1;
            for (int s = size; s > 4; s >>= 1)
                levels++;
            var texture = new Texture2D(size, size, TextureFormat.RGBA32, levels, false)
            {
                name = name,
                wrapMode = TextureWrapMode.Clamp,
                filterMode = FilterMode.Trilinear,
                anisoLevel = 4
            };
            texture.SetPixels32(pixels, 0);
            byte limit = (byte)(cutoff * 255);
            float Coverage(Color32[] p, float scale)
            {
                int inside = 0;
                for (int i = 0; i < p.Length; i++)
                    if (p[i].a * scale > limit)
                        inside++;
                return (float)inside / p.Length;
            }
            float target = Coverage(pixels, 1);
            Color32[] previous = pixels;
            int previousSize = size;
            for (int level = 1; level < levels; level++)
            {
                int s = previousSize / 2;
                var next = new Color32[s * s];
                Color32[] source = previous;
                int sourceSize = previousSize;
                Parallel.For(0, s, y =>
                {
                    for (int x = 0; x < s; x++)
                    {
                        int r = 0, g = 0, b = 0, a = 0, weight = 0;
                        for (int dy = 0; dy < 2; dy++)
                            for (int dx = 0; dx < 2; dx++)
                            {
                                Color32 c = source[(y * 2 + dy) * sourceSize + x * 2 + dx];
                                // Color comes from the opaque texels only, so edges do not darken.
                                int w = c.a > 8 ? c.a : 0;
                                r += c.r * w;
                                g += c.g * w;
                                b += c.b * w;
                                weight += w;
                                a += c.a;
                            }
                        next[y * s + x] = weight > 0
                            ? new Color32((byte)(r / weight), (byte)(g / weight), (byte)(b / weight), (byte)(a / 4))
                            : new Color32(source[y * 2 * sourceSize + x * 2].r, source[y * 2 * sourceSize + x * 2].g, source[y * 2 * sourceSize + x * 2].b, 0);
                    }
                });
                // Scale alpha so the cutout covers the same fraction as the full-size texture.
                float low = .5f, high = 6;
                for (int step = 0; step < 14; step++)
                {
                    float mid = (low + high) / 2;
                    if (Coverage(next, mid) < target)
                        low = mid;
                    else
                        high = mid;
                }
                float k = (low + high) / 2;
                var scaled = new Color32[next.Length];
                for (int i = 0; i < next.Length; i++)
                {
                    Color32 c = next[i];
                    c.a = (byte)Mathf.Min(255, c.a * k);
                    scaled[i] = c;
                }
                texture.SetPixels32(scaled, level);
                previous = next;
                previousSize = s;
            }
            texture.Apply(false, true);
            return texture;
        }

        private static readonly Dictionary<string, Texture2D> textures = new();

        public static Texture2D Cached(string key, Func<Texture2D> build)
        {
            if (textures.TryGetValue(key, out Texture2D texture) && texture)
                return texture;
            float started = Time.realtimeSinceStartup;
            texture = build();
            textures[key] = texture;
            float spent = Time.realtimeSinceStartup - started;
            Surfaces.BakeSeconds += spent;
            if (Surfaces.Profile)
                Debug.Log($"GANGFIGHT_BAKE {spent * 1000:F0}ms {texture.width} {key}");
            return texture;
        }

        // Paints anti-aliased strokes into one cell of an atlas. Coordinates are in cell units.
        internal sealed class Painter
        {
            private readonly Color[] pixels;
            private readonly int stride, ox, oy, size;
            public readonly System.Random Random;

            public Painter(Color[] pixels, int stride, int ox, int oy, int size, int seed)
            {
                this.pixels = pixels;
                this.stride = stride;
                this.ox = ox;
                this.oy = oy;
                this.size = size;
                Random = new System.Random(seed);
            }

            public float R() => (float)Random.NextDouble();

            public void Dot(Vector2 p, float radius, Color color)
            {
                float px = p.x * size, py = p.y * size;
                int x0 = Mathf.Max(0, (int)(px - radius - 1)), x1 = Mathf.Min(size - 1, (int)(px + radius + 1));
                int y0 = Mathf.Max(0, (int)(py - radius - 1)), y1 = Mathf.Min(size - 1, (int)(py + radius + 1));
                for (int y = y0; y <= y1; y++)
                    for (int x = x0; x <= x1; x++)
                    {
                        float dx = x + .5f - px, dy = y + .5f - py;
                        float a = Mathf.Clamp01(radius + .5f - Mathf.Sqrt(dx * dx + dy * dy)) * color.a;
                        if (a <= 0)
                            continue;
                        int i = (oy + y) * stride + ox + x;
                        Color d = pixels[i];
                        pixels[i] = new Color(Mathf.Lerp(d.r, color.r, a), Mathf.Lerp(d.g, color.g, a), Mathf.Lerp(d.b, color.b, a), d.a + a * (1 - d.a));
                    }
            }

            public void Line(Vector2 a, Vector2 b, float r0, float r1, Color c0, Color c1)
            {
                int steps = Mathf.Max(1, Mathf.CeilToInt(Vector2.Distance(a, b) * size / .7f));
                for (int s = 0; s <= steps; s++)
                {
                    float t = (float)s / steps;
                    Dot(Vector2.Lerp(a, b, t), Mathf.Lerp(r0, r1, t), Color.Lerp(c0, c1, t));
                }
            }

            public void Curve(Vector2 a, Vector2 control, Vector2 b, float r0, float r1, Color c0, Color c1)
            {
                int steps = Mathf.Max(2, Mathf.CeilToInt((Vector2.Distance(a, control) + Vector2.Distance(control, b)) * size / .7f));
                for (int s = 0; s <= steps; s++)
                {
                    float t = (float)s / steps;
                    Vector2 p = Vector2.Lerp(Vector2.Lerp(a, control, t), Vector2.Lerp(control, b, t), t);
                    Dot(p, Mathf.Lerp(r0, r1, t), Color.Lerp(c0, c1, t));
                }
            }

            // A pointed leaf: lighter along the midrib, darker at the margins.
            public void Leaf(Vector2 center, float angle, float length, float width, Color color)
            {
                float l = length * size * .5f, w = width * size * .5f;
                float cx = center.x * size, cy = center.y * size, ca = Mathf.Cos(angle), sa = Mathf.Sin(angle);
                int r = (int)(l + 2);
                for (int y = Mathf.Max(0, (int)cy - r); y <= Mathf.Min(size - 1, (int)cy + r); y++)
                    for (int x = Mathf.Max(0, (int)cx - r); x <= Mathf.Min(size - 1, (int)cx + r); x++)
                    {
                        float dx = x + .5f - cx, dy = y + .5f - cy;
                        float s = (dx * ca + dy * sa) / l, q = -dx * sa + dy * ca;
                        if (s < -1 || s > 1)
                            continue;
                        float profile = w * Mathf.Sqrt(1 - s * s) * (1 - .3f * Mathf.Max(0, s));
                        float a = Mathf.Clamp01(profile - Mathf.Abs(q) + .5f);
                        if (a <= 0)
                            continue;
                        float rib = 1 - Mathf.Abs(q) / Mathf.Max(.5f, profile);
                        Color c = color * (.82f + .28f * rib + .08f * s);
                        int i = (oy + y) * stride + ox + x;
                        Color d = pixels[i];
                        pixels[i] = new Color(Mathf.Lerp(d.r, c.r, a), Mathf.Lerp(d.g, c.g, a), Mathf.Lerp(d.b, c.b, a), d.a + a * (1 - d.a));
                    }
            }
        }

        // A leaf card from `a` along `along`. Upright cards map the cell's vertical axis along the card (sprays,
        // grass, leaf clusters); others map the horizontal axis (a pine branch from the trunk to its tip).
        public static void Card(StrataKit.Builder b, Vector3 a, Vector3 along, Vector3 across, Rect uv, Vector3 crown, float volume = .65f,
            bool upright = true)
        {
            Vector3 p0 = a - across * .5f, p1 = a + across * .5f, p2 = a + along - across * .5f, p3 = a + along + across * .5f;
            int start = b.Count;
            Vector2 u1 = upright ? new Vector2(uv.xMax, uv.yMin) : new Vector2(uv.xMin, uv.yMax);
            Vector2 u2 = upright ? new Vector2(uv.xMin, uv.yMax) : new Vector2(uv.xMax, uv.yMin);
            foreach (var (p, u) in new[] { (p0, new Vector2(uv.xMin, uv.yMin)), (p1, u1), (p2, u2), (p3, new Vector2(uv.xMax, uv.yMax)) })
            {
                Vector3 radial = p - crown;
                radial.y *= .5f;
                Vector3 n = (radial.normalized * volume + Vector3.up * (1 - volume) + Vector3.up * .25f).normalized;
                b.Add(p, default, u, n);
            }
            b.Triangle(start, start + 1, start + 2);
            b.Triangle(start + 1, start + 3, start + 2);
        }

        // ---------- Noise for shaping ----------

        // Gradient noise in [0, 1]; safe to call from worker threads.
        public static float Noise(float x, float y, int seed) => Mathf.Clamp01(Surfaces.Perlin(x + 512.37f, y + 731.71f, 8192, 8192, seed) * .5f + .5f);

        public static float Fbm(float x, float y, int seed, int octaves = 4)
        {
            float sum = 0, amplitude = 1, total = 0, frequency = 1;
            for (int o = 0; o < octaves; o++)
            {
                sum += Noise(x * frequency, y * frequency, seed + o * 31) * amplitude;
                total += amplitude;
                amplitude *= .5f;
                frequency *= 2.03f;
            }
            return sum / total;
        }

        // Sharp ridges in [0, 1]: rock ribs, crests and joints.
        public static float Ridged(float x, float y, int seed, int octaves = 3)
        {
            float sum = 0, amplitude = 1, total = 0, frequency = 1;
            for (int o = 0; o < octaves; o++)
            {
                float n = 1 - Mathf.Abs(Noise(x * frequency, y * frequency, seed + o * 13) * 2 - 1);
                sum += n * n * amplitude;
                total += amplitude;
                amplitude *= .5f;
                frequency *= 2.1f;
            }
            return sum / total;
        }

        public static float Smooth(float a, float b, float x)
        {
            float t = Mathf.Clamp01((x - a) / (b - a));
            return t * t * (3 - 2 * t);
        }

        // Pixel helpers for atlases painted by code.
        public static Color Over(Color under, Color over, float alpha) => Color.LerpUnclamped(under, over, Mathf.Clamp01(alpha));

        public static float Segment(Vector2 p, Vector2 a, Vector2 b, out float along)
        {
            Vector2 ab = b - a;
            along = Mathf.Clamp01(Vector2.Dot(p - a, ab) / Mathf.Max(1e-6f, ab.sqrMagnitude));
            return Vector2.Distance(p, a + ab * along);
        }
    }
}
