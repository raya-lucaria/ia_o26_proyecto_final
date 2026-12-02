using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using UnityEngine;

namespace GangFight
{
    // Art kit for the Xochimilco canal at night (CanalStage): painted trajineras with flower-letter names,
    // chinampas with ahuejotes, the embarcadero, a food canoe and water hyacinths. It also holds the small
    // texture and mesh helpers that the cenote kit reuses. Presentation only: nothing here creates colliders.
    internal static class CanalKit
    {
        // =====================================================================
        // Baking textures of any aspect (Surfaces.Bake only makes squares)
        // =====================================================================

        private static readonly Dictionary<string, Surface> baked = new();
        private static readonly Dictionary<string, Texture2D> plain = new();
        private static readonly Dictionary<string, Mesh> meshes = new();

        // Albedo with smoothness in alpha plus a normal map from the height field, width by height texels covering
        // metresU by metresV. Keys must be unique to this kit.
        internal static Surface Bake(string key, int width, int height, float metresU, float metresV, Surfaces.Recipe recipe,
            bool tileU = true, bool tileV = true)
        {
            if (baked.TryGetValue(key, out Surface found) && found.Albedo)
                return found;
            float started = Time.realtimeSinceStartup;
            int count = width * height;
            var albedo = new Color32[count];
            var heights = new float[count];
            Parallel.For(0, height, y =>
            {
                float v = (y + .5f) / height;
                var texel = new Texel();
                for (int x = 0; x < width; x++)
                {
                    texel.Color = Color.gray;
                    texel.Glow = Color.black;
                    texel.Height = 0;
                    texel.Smoothness = .3f;
                    texel.Metallic = 0;
                    recipe((x + .5f) / width, v, ref texel);
                    int i = y * width + x;
                    Color c = texel.Color;
                    albedo[i] = new Color32(Surfaces.Byte(c.r), Surfaces.Byte(c.g), Surfaces.Byte(c.b), Surfaces.Byte(texel.Smoothness));
                    heights[i] = texel.Height;
                }
            });
            float sx = width / (2 * metresU), sy = height / (2 * metresV);
            var normals = new Color32[count];
            Parallel.For(0, height, y =>
            {
                int up = tileV ? (y + 1) % height : Math.Min(height - 1, y + 1);
                int down = tileV ? (y - 1 + height) % height : Math.Max(0, y - 1);
                for (int x = 0; x < width; x++)
                {
                    int right = tileU ? (x + 1) % width : Math.Min(width - 1, x + 1);
                    int left = tileU ? (x - 1 + width) % width : Math.Max(0, x - 1);
                    float dx = (heights[y * width + right] - heights[y * width + left]) * sx;
                    float dy = (heights[up * width + x] - heights[down * width + x]) * sy;
                    float inverse = 1 / Mathf.Sqrt(dx * dx + dy * dy + 1);
                    normals[y * width + x] = new Color32(Surfaces.Byte(-dx * inverse * .5f + .5f), Surfaces.Byte(-dy * inverse * .5f + .5f),
                        Surfaces.Byte(inverse * .5f + .5f), 255);
                }
            });
            var surface = new Surface
            {
                Albedo = Upload(width, height, albedo, false, tileU, tileV, key + " color"),
                Normal = Upload(width, height, normals, true, tileU, tileV, key + " normal")
            };
            baked[key] = surface;
            float spent = Time.realtimeSinceStartup - started;
            Surfaces.BakeSeconds += spent;
            if (Surfaces.Profile)
                Debug.Log($"GANGFIGHT_BAKE {spent * 1000:F0}ms {width}x{height} {key}");
            return surface;
        }

        // A plain color texture with alpha (leaf atlases, sprites, patterns).
        internal static Texture2D Plain(string key, int width, int height, Func<float, float, Color> pixel, bool linear = false,
            TextureWrapMode wrap = TextureWrapMode.Clamp)
        {
            if (plain.TryGetValue(key, out Texture2D found) && found)
                return found;
            float started = Time.realtimeSinceStartup;
            var pixels = new Color32[width * height];
            Parallel.For(0, height, y =>
            {
                float v = (y + .5f) / height;
                for (int x = 0; x < width; x++)
                {
                    Color c = pixel((x + .5f) / width, v);
                    pixels[y * width + x] = new Color32(Surfaces.Byte(c.r), Surfaces.Byte(c.g), Surfaces.Byte(c.b), Surfaces.Byte(c.a));
                }
            });
            var texture = new Texture2D(width, height, TextureFormat.RGBA32, true, linear)
            {
                name = key,
                wrapMode = wrap,
                filterMode = FilterMode.Trilinear,
                anisoLevel = 4
            };
            texture.SetPixels32(pixels);
            texture.Apply(true, true);
            plain[key] = texture;
            Surfaces.BakeSeconds += Time.realtimeSinceStartup - started;
            return texture;
        }

        private static Texture2D Upload(int width, int height, Color32[] pixels, bool linear, bool tileU, bool tileV, string name)
        {
            var texture = new Texture2D(width, height, TextureFormat.RGBA32, true, linear)
            {
                name = name,
                wrapModeU = tileU ? TextureWrapMode.Repeat : TextureWrapMode.Clamp,
                wrapModeV = tileV ? TextureWrapMode.Repeat : TextureWrapMode.Clamp,
                filterMode = FilterMode.Trilinear,
                anisoLevel = 8
            };
            texture.SetPixels32(pixels);
            texture.Apply(true, true);
            return texture;
        }

        internal static Color Mix(Color a, Color b, float t) => Color.LerpUnclamped(a, b, Mathf.Clamp01(t));
        internal static Color Shade(Color c, float k) => new(c.r * k, c.g * k, c.b * k, 1);
        internal static float Unit(uint h, int shift) => ((h >> shift) & 255) / 255f;
        internal static float S(float a, float b, float x) => Surfaces.Smooth(a, b, x);
        internal static Color Hex(string hex) => Visuals.Hex(hex);

        // Distance to a stylized flower with `petals` round petals (negative inside), in the caller's units.
        // `lobe` is 1 along the middle of a petal and 0 between petals.
        internal static float Flower(float dx, float dy, float radius, int petals, float rotation, out float lobe, out float r)
        {
            r = Mathf.Sqrt(dx * dx + dy * dy);
            float a = Mathf.Atan2(dy, dx) + rotation;
            lobe = Mathf.Abs(Mathf.Cos(a * petals * .5f));
            return r - radius * (.5f + .5f * Mathf.Pow(lobe, .55f));
        }

        // Distance to a pointed leaf (vesica) of half length `length` and half width `width` along `angle`.
        internal static float Leaf(float dx, float dy, float length, float width, float angle)
        {
            float c = Mathf.Cos(angle), s = Mathf.Sin(angle);
            float x = dx * c + dy * s, y = -dx * s + dy * c;
            float t = Mathf.Clamp01(1 - (x / length) * (x / length));
            return Mathf.Abs(y) - width * t;
        }

        // =====================================================================
        // Mesh building
        // =====================================================================

        internal sealed class MeshBuilder
        {
            public readonly List<Vector3> Vertices = new();
            public readonly List<Vector3> Normals = new();
            public readonly List<Vector2> Uvs = new();
            public readonly List<int> Triangles = new();
            private bool explicitNormals;

            public int Vertex(Vector3 p, Vector2 uv)
            {
                Vertices.Add(p);
                Uvs.Add(uv);
                Normals.Add(Vector3.up);
                return Vertices.Count - 1;
            }

            public int Vertex(Vector3 p, Vector3 normal, Vector2 uv)
            {
                explicitNormals = true;
                Vertices.Add(p);
                Uvs.Add(uv);
                Normals.Add(normal);
                return Vertices.Count - 1;
            }

            // A triangle that faces `outward` (Unity front faces wind clockwise seen from the front).
            public void Triangle(int a, int b, int c, Vector3 outward)
            {
                Vector3 n = Vector3.Cross(Vertices[b] - Vertices[a], Vertices[c] - Vertices[a]);
                Triangles.Add(a);
                if (Vector3.Dot(n, outward) >= 0)
                {
                    Triangles.Add(b);
                    Triangles.Add(c);
                }
                else
                {
                    Triangles.Add(c);
                    Triangles.Add(b);
                }
            }

            // a, b, c, d in order around the quad.
            public void Quad(int a, int b, int c, int d, Vector3 outward)
            {
                Triangle(a, b, c, outward);
                Triangle(a, c, d, outward);
            }

            public Mesh Build(string name)
            {
                var mesh = new Mesh { name = name };
                if (Vertices.Count > 65000)
                    mesh.indexFormat = UnityEngine.Rendering.IndexFormat.UInt32;
                mesh.SetVertices(Vertices);
                mesh.SetUVs(0, Uvs);
                mesh.SetTriangles(Triangles, 0);
                if (explicitNormals)
                    mesh.SetNormals(Normals);
                else
                    mesh.RecalculateNormals();
                mesh.RecalculateBounds();
                mesh.RecalculateTangents();
                return mesh;
            }
        }

        internal static Mesh Cached(string key, Func<Mesh> build)
        {
            if (meshes.TryGetValue(key, out Mesh mesh) && mesh)
                return mesh;
            mesh = build();
            mesh.name = key;
            meshes[key] = mesh;
            return mesh;
        }

        // A box with UVs in metres divided by `tile` plus an offset, so many boards can sample different parts of
        // one texture. u runs along x on the top, bottom and the faces along x; v along z or y.
        internal static Mesh Board(Vector3 size, Vector2 offset, float tile, float chamfer = .006f) =>
            Cached($"tabla-{size.x:F3}-{size.y:F3}-{size.z:F3}-{offset.x:F3}-{offset.y:F3}-{tile:F2}-{chamfer:F3}", () =>
            {
                var b = new MeshBuilder();
                Vector3 h = size / 2;
                float c = Mathf.Min(chamfer, Mathf.Min(h.y, h.z) * .45f);
                // Top with chamfered long edges, sides, ends and bottom.
                void Face(Vector3 p0, Vector3 p1, Vector3 p2, Vector3 p3, Vector3 outward, Func<Vector3, Vector2> map)
                {
                    int a = b.Vertex(p0, map(p0)), bb = b.Vertex(p1, map(p1)), cc = b.Vertex(p2, map(p2)), d = b.Vertex(p3, map(p3));
                    b.Quad(a, bb, cc, d, outward);
                }
                Vector2 Top(Vector3 p) => new Vector2(p.x, p.z) / tile + offset;
                Vector2 Side(Vector3 p) => new Vector2(p.x, p.y) / tile + offset;
                Vector2 End(Vector3 p) => new Vector2(p.z, p.y) / tile + offset;
                Face(new(-h.x, h.y, -h.z + c), new(h.x, h.y, -h.z + c), new(h.x, h.y, h.z - c), new(-h.x, h.y, h.z - c), Vector3.up, Top);
                Face(new(-h.x, h.y, h.z - c), new(h.x, h.y, h.z - c), new(h.x, h.y - c, h.z), new(-h.x, h.y - c, h.z), new Vector3(0, 1, 1), Top);
                Face(new(-h.x, h.y, -h.z + c), new(h.x, h.y, -h.z + c), new(h.x, h.y - c, -h.z), new(-h.x, h.y - c, -h.z), new Vector3(0, 1, -1), Top);
                Face(new(-h.x, h.y - c, h.z), new(h.x, h.y - c, h.z), new(h.x, -h.y, h.z), new(-h.x, -h.y, h.z), Vector3.forward, Side);
                Face(new(-h.x, h.y - c, -h.z), new(h.x, h.y - c, -h.z), new(h.x, -h.y, -h.z), new(-h.x, -h.y, -h.z), Vector3.back, Side);
                Face(new(-h.x, -h.y, -h.z), new(h.x, -h.y, -h.z), new(h.x, -h.y, h.z), new(-h.x, -h.y, h.z), Vector3.down, Top);
                for (int s = -1; s <= 1; s += 2)
                {
                    float x = s * h.x;
                    int p0 = b.Vertex(new Vector3(x, -h.y, -h.z), End(new Vector3(x, -h.y, -h.z)));
                    int p1 = b.Vertex(new Vector3(x, h.y - c, -h.z), End(new Vector3(x, h.y - c, -h.z)));
                    int p2 = b.Vertex(new Vector3(x, h.y, -h.z + c), End(new Vector3(x, h.y, -h.z + c)));
                    int p3 = b.Vertex(new Vector3(x, h.y, h.z - c), End(new Vector3(x, h.y, h.z - c)));
                    int p4 = b.Vertex(new Vector3(x, h.y - c, h.z), End(new Vector3(x, h.y - c, h.z)));
                    int p5 = b.Vertex(new Vector3(x, -h.y, h.z), End(new Vector3(x, -h.y, h.z)));
                    var outward = new Vector3(s, 0, 0);
                    b.Quad(p0, p1, p4, p5, outward);
                    b.Quad(p1, p2, p3, p4, outward);
                }
                return b.Build("tabla");
            });

        // Camera-independent leaf cards: each card is (center, rotation, size, atlas cell, normal).
        internal readonly struct Card
        {
            public readonly Vector3 Center, Normal;
            public readonly Quaternion Rotation;
            public readonly float Size;
            public readonly Vector2 Cell;

            public Card(Vector3 center, Quaternion rotation, float size, Vector2 cell, Vector3 normal)
            {
                Center = center;
                Rotation = rotation;
                Size = size;
                Cell = cell;
                Normal = normal;
            }
        }

        internal static Mesh Cards(string key, List<Card> cards, float cellSize = .25f) => Cached(key, () =>
        {
            var b = new MeshBuilder();
            foreach (Card card in cards)
            {
                int s = b.Vertices.Count;
                for (int k = 0; k < 4; k++)
                {
                    float x = (k % 2) - .5f, y = (k / 2) - .5f;
                    b.Vertex(card.Center + card.Rotation * new Vector3(x * card.Size, y * card.Size, 0), card.Normal,
                        card.Cell + new Vector2((k % 2) * cellSize, (k / 2) * cellSize));
                }
                b.Triangles.AddRange(new[] { s, s + 2, s + 1, s + 1, s + 2, s + 3 });
            }
            return b.Build(key);
        });

        // =====================================================================
        // Trajinera textures
        // =====================================================================

        // Paint scheme of a trajinera: hull, gunwale band, arch coat and border, flower letters and motif flowers.
        internal sealed class Style
        {
            public Color Hull, Band, Coat, Border, Post, Cloth;
            public Color[] Letters, Motif;
            public int Seed;
        }

        internal static readonly Style[] Styles =
        {
            new()
            {
                Hull = Hex("1D4C9E"), Band = Hex("E9AE2C"), Coat = Hex("D8346E"), Border = Hex("F2C230"), Post = Hex("D8346E"), Cloth = Hex("A3262A"),
                Letters = new[] { Hex("FFF3DA"), Hex("FFD23C"), Hex("FFFFFF"), Hex("8EE0F0") }, Motif = new[] { Hex("F25A7A"), Hex("FFD23C"), Hex("FFFFFF") }, Seed = 11
            },
            new()
            {
                Hull = Hex("17704F"), Band = Hex("C9302C"), Coat = Hex("E5A21E"), Border = Hex("C9302C"), Post = Hex("17704F"), Cloth = Hex("1E4AA0"),
                Letters = new[] { Hex("D61F3A"), Hex("FFFFFF"), Hex("7A2FB8"), Hex("1C66C9") }, Motif = new[] { Hex("FFD23C"), Hex("F2F2E6"), Hex("FF7A3C") }, Seed = 23
            },
            new()
            {
                Hull = Hex("9E1F33"), Band = Hex("1E9D9A"), Coat = Hex("5B3AA8"), Border = Hex("1E9D9A"), Post = Hex("5B3AA8"), Cloth = Hex("187A52"),
                Letters = new[] { Hex("FFD23C"), Hex("FF8AC0"), Hex("FFFFFF"), Hex("7FE3B2") }, Motif = new[] { Hex("FFD23C"), Hex("7FE3E0"), Hex("FFFFFF") }, Seed = 37
            },
            new()
            {
                Hull = Hex("C8661C"), Band = Hex("2A53B0"), Coat = Hex("2A53B0"), Border = Hex("F2C230"), Post = Hex("C8661C"), Cloth = Hex("C42B5E"),
                Letters = new[] { Hex("FFFFFF"), Hex("FFD23C"), Hex("FF8AC0") }, Motif = new[] { Hex("2A53B0"), Hex("FFFFFF") }, Seed = 41
            },
            new()
            {
                Hull = Hex("4E2F8C"), Band = Hex("E0447A"), Coat = Hex("1E8A5E"), Border = Hex("E0447A"), Post = Hex("4E2F8C"), Cloth = Hex("D98A1E"),
                Letters = new[] { Hex("FFD23C"), Hex("FFFFFF"), Hex("FF5A5A") }, Motif = new[] { Hex("FFD23C"), Hex("FF8AC0") }, Seed = 53
            },
            new()
            {
                Hull = Hex("167C8C"), Band = Hex("E6862A"), Coat = Hex("C42B2B"), Border = Hex("F4E6C2"), Post = Hex("167C8C"), Cloth = Hex("2C3E8C"),
                Letters = new[] { Hex("FFFFFF"), Hex("FFD23C"), Hex("9EE6FF") }, Motif = new[] { Hex("F4E6C2"), Hex("FFD23C") }, Seed = 61
            },
        };

        // The hull side, from the gunwale top (v = 0) down past the waterline (v = 1 at 1.04 m): a painted band, the
        // deck seam, the hull color with a vine of painted flowers, scrapes from other boats, rust-brown drips and the
        // green-black slime at the waterline. Tiles along u every 2.53 m.
        internal static Surface HullPaint(Style style, int width = 1024)
        {
            const float metresU = 7.6f / 3, metresV = 1.04f;
            int seed = style.Seed;
            Color wood = Hex("6E5A44"), primer = Hex("B8AE98"), slime = Hex("1E2A1C"), cream = Hex("F2EAD2");
            Color leafColor = Hex("3E8A3A"), pollen = Hex("F2B21C"), drips = Hex("3A2A1E");
            return Bake($"canal-casco-{style.Hull}-{style.Band}-{seed}-{width}", width, width / 4, metresU, metresV, (float u, float v, ref Texel t) =>
            {
                float y = v * metresV;
                float brush = Surfaces.Fbm(u, v, 3, 24, seed, 3);
                float broad = Surfaces.Fbm(u, v, 6, 2, seed + 1, 4);
                float grain = Surfaces.Fbm(u, v, 2, 40, seed + 2, 3);
                Color c;
                float h = 0, smooth = .42f;
                if (y < .22f)
                {
                    c = Shade(style.Band, .9f + (brush - .5f) * .12f);
                    float pin = Mathf.Min(Mathf.Abs(y - .035f), Mathf.Abs(y - .19f));
                    c = Mix(c, cream, 1 - S(.004f, .007f, pin));
                    h = .0012f;
                }
                else if (y < .245f)
                {
                    c = Shade(style.Hull, .35f);
                    h = -.002f;
                    smooth = .3f;
                }
                else
                {
                    c = Shade(style.Hull, .88f + (brush - .5f) * .1f + (broad - .5f) * .1f);
                    // A vine with five-petal flowers and leaves, repeated with variations along the hull.
                    float cells = 5;
                    int k = Mathf.FloorToInt(u * cells);
                    float lx = (u * cells - k - .5f) * metresU / cells, ly = y - .47f;
                    uint hk = Surfaces.HashBits(k, 7, seed);
                    float vine = Mathf.Abs(ly - .028f * Mathf.Sin((u * cells) * Mathf.PI * 2 + 1.2f)) - .0045f;
                    float leafA = Leaf(lx - .1f, ly - .03f, .055f, .02f, .5f), leafB = Leaf(lx + .1f, ly + .02f, .055f, .02f, 2.7f);
                    float leaves = Mathf.Min(leafA, leafB);
                    float petals = Flower(lx, ly, .07f + Unit(hk, 0) * .012f, 5, Unit(hk, 8) * 6.3f, out float lobe, out float r);
                    Color bloom = style.Motif[(int)(hk >> 16) % style.Motif.Length];
                    if (vine < 0 || leaves < 0)
                    {
                        c = Mix(c, Shade(leafColor, .85f + lobe * .1f), .95f);
                        h += .0006f;
                    }
                    if (petals < .006f)
                        c = Mix(c, Shade(style.Hull, .5f), .9f);
                    if (petals < 0)
                    {
                        c = Shade(bloom, .7f + .3f * S(0, .06f, r) + lobe * .1f);
                        h += .0008f;
                        if (r < .02f)
                            c = pollen;
                    }
                    // Waterline: green-black slime and a wet sheen below it.
                    float line = .79f + (Surfaces.Fbm(u, v, 12, 1, seed + 3, 3) - .5f) * .03f;
                    float stain = S(line - .12f, line, y) * .7f;
                    c = Mix(c, Shade(slime, .9f + broad * .4f), stain);
                    if (y > line)
                    {
                        c = Shade(slime, .7f + broad * .5f);
                        smooth = .72f;
                        h = -.001f;
                    }
                }
                // Drips running down from the deck seam, scrapes along the hull and chipped paint showing primer and wood.
                float drip = S(.62f, .9f, Surfaces.Fbm(u, v, 60, 2, seed + 4, 3)) * S(.25f, .7f, y) * (1 - S(.75f, .8f, y));
                c = Mix(c, drips, drip * .35f);
                float scrape = S(.78f, .86f, Surfaces.Fbm(u, v, 3, 90, seed + 5, 3)) * S(.3f, .45f, Surfaces.Fbm(u, v, 4, 2, seed + 6, 3));
                float chip = S(.66f, .69f, Surfaces.Fbm(u, v, 14, 6, seed + 7, 5) + (y < .25f ? .07f : 0) + scrape * .25f);
                if (y < .78f)
                {
                    c = Mix(c, Shade(primer, .8f + grain * .3f), scrape * .5f);
                    if (chip > 0)
                    {
                        c = Mix(c, Shade(wood, .7f + grain * .6f), chip);
                        h -= chip * .0008f;
                        smooth = Mathf.Lerp(smooth, .18f, chip);
                    }
                }
                c = Mix(c, Shade(c, .7f), S(.55f, .85f, broad) * .35f);
                t.Color = c;
                t.Height = h + grain * .0002f + brush * .0002f;
                t.Smoothness = smooth + (brush - .5f) * .06f;
            }, tileU: true, tileV: false);
        }

        // The arch board: the boat's name written with little flowers over a bright coat, a contrasting border with
        // white dots, painted bouquets at the ends, chipped edges and grime. Covers 2.5 m by 0.5 m.
        internal static Surface ArchSign(string name, Style style, int width = 1024)
        {
            TextureKit.Stamp dots = TextureKit.TextStamp(name, 1, 0);
            const float w = 2.5f, h = .5f, margin = .055f;
            float cell = Mathf.Min((w - .34f) / dots.Width, (h - 2 * margin - .05f) / dots.Height);
            float x0 = (w - cell * dots.Width) / 2, y0 = (h - cell * dots.Height) / 2;
            bool bouquets = x0 > .2f;
            int seed = style.Seed + name.Length * 7;
            Color cream = Hex("FFF6E2"), ink = Hex("2A1424"), green = Hex("2F7A36"), wood = Hex("7A6048"), center = Hex("F2A81C");
            bool Dot(int cx, int cy) => cx >= 0 && cy >= 0 && cx < dots.Width && cy < dots.Height && dots.Alpha[cy * dots.Width + cx] > .5f;
            return Bake($"canal-arco-{name}-{style.Coat}-{width}", width, width / 4, w, h, (float u, float v, ref Texel t) =>
            {
                float px = u * w, py = v * h;
                float brush = Surfaces.Fbm(u, v, 20, 4, seed, 3);
                float broad = Surfaces.Fbm(u, v, 5, 1, seed + 1, 4);
                Color c = Shade(style.Coat, .88f + (brush - .5f) * .12f + (broad - .5f) * .08f);
                float height = brush * .0002f, smooth = .4f;
                float edge = Mathf.Min(Mathf.Min(px, w - px), Mathf.Min(py, h - py));
                if (edge < margin)
                {
                    c = Shade(style.Border, .9f + (brush - .5f) * .1f);
                    height += .0018f;
                    // White dots along the border.
                    float along = edge < Mathf.Min(px, w - px) ? px : py;
                    float dot = new Vector2(Mathf.Repeat(along, .045f) - .0225f, edge - margin * .5f).magnitude - .008f;
                    if (dot < 0)
                        c = cream;
                }
                float pin = Mathf.Abs(edge - margin - .012f);
                c = Mix(c, cream, 1 - S(.003f, .0055f, pin));
                // Painted bouquets at both ends: a rose, two buds and leaves.
                if (bouquets)
                {
                    float bx = px < w / 2 ? x0 * .5f + .02f : w - x0 * .5f - .02f;
                    float dx = px - bx, dy = py - h / 2;
                    float leafSum = Mathf.Min(Leaf(dx - .06f, dy + .05f, .07f, .025f, -.6f), Leaf(dx + .06f, dy + .05f, .07f, .025f, 3.7f));
                    leafSum = Mathf.Min(leafSum, Leaf(dx, dy - .085f, .05f, .02f, 1.57f));
                    if (leafSum < 0)
                    {
                        c = Shade(green, .8f + brush * .3f);
                        height += .0008f;
                    }
                    float rose = Flower(dx, dy, .07f, 6, .3f, out float lobe, out float r);
                    if (rose < .006f)
                        c = Mix(c, ink, .85f);
                    if (rose < 0)
                    {
                        float swirl = Mathf.Sin(r * 160 + Mathf.Atan2(dy, dx) * 2) * .5f + .5f;
                        c = Shade(style.Letters[0], .65f + .35f * swirl * S(0, .07f, r) + lobe * .1f);
                        height += .0012f;
                    }
                    for (int s = -1; s <= 1; s += 2)
                    {
                        float bud = Flower(dx - s * .095f, dy - .07f, .03f, 5, s, out float bl, out float br);
                        if (bud < 0)
                            c = Shade(style.Letters[Mathf.Min(1, style.Letters.Length - 1)], .75f + bl * .25f);
                    }
                }
                // The name in flowers: every dot of the letter grid is a five-petal bloom with a dark outline.
                float gx = (px - x0) / cell, gy = (py - y0) / cell;
                int ix = Mathf.FloorToInt(gx), iy = Mathf.FloorToInt(gy);
                float nearest = 9, nearestLobe = 0, nearestR = 1;
                int letter = 0;
                uint flowerHash = 0;
                for (int j = -1; j <= 1; j++)
                    for (int i = -1; i <= 1; i++)
                    {
                        int cx = ix + i, cy = iy + j;
                        if (!Dot(cx, cy))
                            continue;
                        uint hh = Surfaces.HashBits(cx, cy, seed + 3);
                        float d = Flower(gx - cx - .5f, gy - cy - .5f, .6f + Unit(hh, 0) * .08f, 5, Unit(hh, 8) * 6.3f, out float lobe, out float r);
                        if (d < nearest)
                        {
                            nearest = d;
                            nearestLobe = lobe;
                            nearestR = r;
                            letter = cx / 6;
                            flowerHash = hh;
                        }
                    }
                if (nearest < .2f)
                {
                    c = Mix(c, ink, .9f);
                    height += .0006f;
                }
                if (nearest < 0)
                {
                    Color petal = style.Letters[letter % style.Letters.Length];
                    float vein = 1 - S(.02f, .06f, nearestLobe) * .25f;
                    c = Shade(petal, (.72f + .28f * S(.15f, .6f, nearestR)) * (.9f + Unit(flowerHash, 16) * .14f) * vein);
                    height += .0016f * S(-.15f, 0, -nearest) + .0004f;
                    smooth = .48f;
                    if (nearestR < .19f)
                    {
                        c = Shade(center, .8f + nearestR * 1.2f);
                        height += .0006f;
                    }
                }
                // Chipped edges, scuffs and grime gathering at the bottom.
                float chip = S(.67f, .7f, Surfaces.Fbm(u, v, 24, 5, seed + 5, 5) + S(.05f, 0, edge) * .3f);
                c = Mix(c, Shade(wood, .7f + brush * .5f), chip);
                height -= chip * .0008f;
                c = Mix(c, Shade(c, .62f), S(.6f, .9f, broad) * .35f + S(.15f, 0, py) * .3f);
                t.Color = c;
                t.Height = height;
                t.Smoothness = Mathf.Lerp(smooth, .15f, chip);
            }, tileU: false, tileV: false);
        }

        // Weathered deck planks along u: grey-brown boards, dark gaps, nail pairs over the frames, scuffed paths and
        // a few old drink stains. Covers 3.8 m by the 2.26 m between the gunwales.
        internal static Surface DeckPlanks(int seed)
        {
            Color dark = Hex("3E2E22"), light = Hex("8C7358"), grey = Hex("6E6658"), rustColor = Hex("2E1E16"), iron = Hex("4A4A4C");
            return Bake($"canal-cubierta-{seed}", 1024, 512, 3.8f, 2.26f, (float u, float v, ref Texel t) =>
            {
                const int planks = 12;
                float row = v * planks;
                int index = Mathf.FloorToInt(row);
                float across = row - index;
                uint h = Surfaces.HashBits(index, 0, seed);
                float shift = Unit(h, 0), tint = Unit(h, 8);
                float along = Mathf.Repeat(u + shift, 1);
                int pieces = 2 + (int)(h >> 24 & 1);
                float joint = Mathf.Repeat(along * pieces, 1);
                float grain = Surfaces.Fbm(along, v, 3, planks * 14, seed + index, 4);
                float rings = Mathf.Sin((grain * 16 + across * 2.5f + tint * 6) * Mathf.PI) * .5f + .5f;
                Color wood = Mix(dark, light, .35f + rings * .3f + (tint - .5f) * .35f);
                wood = Mix(wood, grey, .35f + Unit(h, 16) * .3f);
                float gapAcross = Mathf.Min(across, 1 - across) * 2.26f / planks;
                float gapAlong = Mathf.Min(joint, 1 - joint) * 3.8f / pieces;
                float gap = S(.002f, .006f, gapAcross) * S(.002f, .005f, gapAlong);
                float frame = Mathf.Repeat(u * 3.8f / .62f, 1);
                float nailU = Mathf.Abs(frame - .5f) * .62f, nailV = Mathf.Min(Mathf.Abs(across - .27f), Mathf.Abs(across - .73f)) * 2.26f / planks;
                float nail = 1 - S(.0035f, .006f, Mathf.Sqrt(nailU * nailU + nailV * nailV));
                float rust = 1 - S(.004f, .02f, Mathf.Sqrt(nailU * nailU * 2 + nailV * nailV * .6f));
                float path = S(.35f, .8f, Surfaces.Fbm(u, v, 4, 2, seed + 2, 4));
                float stain = S(.7f, .74f, Surfaces.Fbm(u, v, 9, 6, seed + 3, 4));
                float scuff = Surfaces.Fbm(u, v, 24, 12, seed + 4, 3);
                Color c = Shade(wood, (.8f + scuff * .3f) * (.45f + .55f * gap));
                c = Mix(c, Shade(c, 1.18f), path * .3f);
                c = Mix(c, Shade(c, .62f), stain * .6f);
                c = Mix(c, rustColor, rust * .35f);
                c = Mix(c, iron, nail);
                t.Color = c;
                t.Height = gap * .004f + grain * .0008f - stain * .0002f + nail * .0005f;
                t.Smoothness = .16f + rings * .06f + stain * .2f + nail * .3f - path * .05f;
            });
        }

        // Plastic oilcloth (hule) with big printed flowers and leaves over a strong ground color. Glossy, with creases.
        internal static Surface Oilcloth(Color ground, int seed)
        {
            Color[] blooms = { Hex("F4EEDC"), Hex("F2C230"), Hex("F05A7E"), Hex("6EC6F0") };
            Color leafGreen = Hex("2E8A3E"), heart = Hex("E8A01C");
            return Bake($"canal-hule-{ground}-{seed}", 256, 256, .9f, .9f, (float u, float v, ref Texel t) =>
            {
                const int n = 4;
                float gx = u * n, gy = v * n;
                int ix = Mathf.FloorToInt(gx), iy = Mathf.FloorToInt(gy);
                Color c = Shade(ground, .92f + (Surfaces.Fbm(u, v, 16, seed, 2) - .5f) * .05f);
                float height = 0;
                for (int j = -1; j <= 1; j++)
                    for (int i = -1; i <= 1; i++)
                    {
                        int cx = ix + i, cy = iy + j;
                        int wx = ((cx % n) + n) % n, wy = ((cy % n) + n) % n;
                        uint hh = Surfaces.HashBits(wx, wy, seed);
                        float fx = cx + .2f + Unit(hh, 0) * .6f, fy = cy + .2f + Unit(hh, 8) * .6f;
                        float dx = (gx - fx) * .9f / n, dy = (gy - fy) * .9f / n;
                        float size = .05f + Unit(hh, 16) * .025f;
                        if (dx * dx + dy * dy > size * size * 5)
                            continue;
                        float leaves = Mathf.Min(Leaf(dx - size * 1.1f, dy + size * .4f, size * .9f, size * .35f, -.4f + Unit(hh, 24)),
                            Leaf(dx + size, dy + size * .6f, size * .8f, size * .3f, 3.4f));
                        if (leaves < 0)
                        {
                            c = Shade(leafGreen, .85f + Unit(hh, 4) * .2f);
                            height = .0002f;
                        }
                        float bloom = Flower(dx, dy, size, 5 + (int)(hh % 3), Unit(hh, 12) * 6.3f, out float lobe, out float r);
                        if (bloom < 0)
                        {
                            Color petal = blooms[(int)(hh >> 20) % blooms.Length];
                            c = Shade(petal, .75f + .25f * S(0, size, r) + lobe * .08f);
                            if (r < size * .25f)
                                c = heart;
                            height = .0003f;
                        }
                    }
                float crease = 1 - S(0, .012f, Mathf.Abs(Surfaces.Fbm(u, v, 3, seed + 9, 3) - .5f));
                c = Mix(c, Shade(c, .82f), crease * .4f);
                t.Color = c;
                t.Height = height - crease * .0006f;
                t.Smoothness = .62f - crease * .15f;
            });
        }

        // Painted wood for posts, rails and chairs: a brushed coat chipped down to grey wood. One metre square.
        internal static Surface PaintedWood(Color paint, int seed)
        {
            Color bare = Hex("6A5A48");
            return Bake($"canal-pintura-{paint}-{seed}", 128, 128, 1, 1, (float u, float v, ref Texel t) =>
            {
                float grain = Surfaces.Fbm(u, v, 2, 24, seed, 4);
                float brush = Surfaces.Fbm(u, v, 3, 30, seed + 1, 3);
                float chip = S(.64f, .68f, Surfaces.Fbm(u, v, 8, 8, seed + 2, 5));
                Color wood = Shade(bare, .75f + grain * .5f);
                Color c = Shade(paint, .88f + (brush - .5f) * .14f);
                c = Mix(c, wood, chip);
                c = Mix(c, Shade(c, .7f), S(.6f, .9f, Surfaces.Fbm(u, v, 4, 4, seed + 3, 4)) * .3f);
                t.Color = c;
                t.Height = (1 - chip) * .0007f + grain * .0004f;
                t.Smoothness = Mathf.Lerp(.42f + brush * .08f, .15f, chip);
            });
        }

        // =====================================================================
        // Trajinera meshes
        // =====================================================================

        public const float Length = 7.6f, Beam = 2.5f;

        // Hull: straight flared sides under the rectangular deck, a flat bottom that sweeps up into a raked bow and a
        // shallower transom at the stern. u in hull-texture tiles along the length, v from the gunwale top down.
        internal static Mesh Hull() => Cached("canal-casco", () =>
        {
            var b = new MeshBuilder();
            const int stations = 44;
            const float top = .24f, keel = -.8f, tileU = Length / 3, tileV = 1.04f;
            float half = Length / 2, halfTop = Beam / 2, halfBottom = Beam / 2 - .14f;
            float Bottom(float x)
            {
                if (x > half - 1.8f)
                    return Mathf.Lerp(keel, top - .34f, Mathf.Pow((x - (half - 1.8f)) / 1.8f, 1.7f));
                if (x < -half + .9f)
                    return Mathf.Lerp(keel, -.4f, Mathf.Pow((-half + .9f - x) / .9f, 1.4f));
                return keel;
            }
            for (int side = -1; side <= 1; side += 2)
            {
                int start = b.Vertices.Count;
                for (int i = 0; i <= stations; i++)
                {
                    float x = -half + Length * i / stations, y = Bottom(x);
                    b.Vertex(new Vector3(x, top, side * halfTop), new Vector2(x / tileU, 0));
                    b.Vertex(new Vector3(x, y, side * halfBottom), new Vector2(x / tileU, (top - y) / tileV));
                }
                for (int i = 0; i < stations; i++)
                {
                    int a = start + i * 2;
                    b.Quad(a, a + 2, a + 3, a + 1, new Vector3(0, -.1f, side));
                }
            }
            int bottom = b.Vertices.Count;
            for (int i = 0; i <= stations; i++)
            {
                float x = -half + Length * i / stations, y = Bottom(x);
                b.Vertex(new Vector3(x, y, halfBottom), new Vector2(x / tileU, 1));
                b.Vertex(new Vector3(x, y, -halfBottom), new Vector2(x / tileU, 1 + Beam / tileV));
            }
            for (int i = 0; i < stations; i++)
            {
                int a = bottom + i * 2;
                b.Quad(a, a + 2, a + 3, a + 1, Vector3.down);
            }
            for (int end = -1; end <= 1; end += 2)
            {
                float x = end * half, y = Bottom(x);
                int p0 = b.Vertex(new Vector3(x, top, halfTop), new Vector2(halfTop / tileU, 0));
                int p1 = b.Vertex(new Vector3(x, y, halfBottom), new Vector2(halfBottom / tileU, (top - y) / tileV));
                int p2 = b.Vertex(new Vector3(x, y, -halfBottom), new Vector2(-halfBottom / tileU, (top - y) / tileV));
                int p3 = b.Vertex(new Vector3(x, top, -halfTop), new Vector2(-halfTop / tileU, 0));
                b.Quad(p0, p1, p2, p3, new Vector3(end, 0, 0));
            }
            return b.Build("casco");
        });

        // An oilcloth draped over the table: the top and a skirt with soft folds and a wavy hem, UVs in metres / tile.
        internal static Mesh Tablecloth(float length, float width, float drop, float tile) =>
            Cached($"canal-mantel-{length:F2}-{width:F2}-{drop:F2}", () =>
            {
                var b = new MeshBuilder();
                float hx = length / 2, hz = width / 2, rc = .05f;
                int t0 = b.Vertex(new Vector3(-hx, 0, -hz), new Vector2(-hx, -hz) / tile), t1 = b.Vertex(new Vector3(hx, 0, -hz), new Vector2(hx, -hz) / tile);
                int t2 = b.Vertex(new Vector3(hx, 0, hz), new Vector2(hx, hz) / tile), t3 = b.Vertex(new Vector3(-hx, 0, hz), new Vector2(-hx, hz) / tile);
                b.Quad(t0, t1, t2, t3, Vector3.up);
                float sx = hx - rc, sz = hz - rc;
                float straightX = 2 * sx, straightZ = 2 * sz, arc = Mathf.PI * rc / 2;
                float perimeter = 2 * (straightX + straightZ) + 4 * arc;
                (Vector3, Vector3) Point(float s)
                {
                    s = Mathf.Repeat(s, perimeter);
                    float[] lengths = { straightX, arc, straightZ, arc, straightX, arc, straightZ, arc };
                    int seg = 0;
                    while (seg < 7 && s > lengths[seg])
                    {
                        s -= lengths[seg];
                        seg++;
                    }
                    switch (seg)
                    {
                        case 0: return (new Vector3(-sx + s, 0, -hz), Vector3.back);
                        case 2: return (new Vector3(hx, 0, -sz + s), Vector3.right);
                        case 4: return (new Vector3(sx - s, 0, hz), Vector3.forward);
                        case 6: return (new Vector3(-hx, 0, sz - s), Vector3.left);
                    }
                    Vector3 corner = seg switch { 1 => new Vector3(sx, 0, -sz), 3 => new Vector3(sx, 0, sz), 5 => new Vector3(-sx, 0, sz), _ => new Vector3(-sx, 0, -sz) };
                    float start = seg switch { 1 => -90, 3 => 0, 5 => 90, _ => 180 };
                    float a = (start + s / arc * 90) * Mathf.Deg2Rad;
                    var n = new Vector3(Mathf.Cos(a), 0, Mathf.Sin(a));
                    return (corner + n * rc, n);
                }
                int steps = Mathf.CeilToInt(perimeter / .04f), rows = 4;
                int skirt = b.Vertices.Count;
                for (int i = 0; i <= steps; i++)
                {
                    float s = perimeter * i / steps;
                    var (p, n) = Point(s);
                    float hem = drop * (1 + .1f * Mathf.Sin(s * 2 * Mathf.PI / .29f + 1.3f));
                    for (int r = 0; r <= rows; r++)
                    {
                        float k = (float)r / rows;
                        float fold = Mathf.Sin(s * 2 * Mathf.PI / .17f) * .011f * k * k;
                        Vector3 q = p + n * (.003f + .012f * k + fold) + Vector3.down * hem * k;
                        b.Vertex(q, new Vector2(s / tile, -hem * k / tile));
                    }
                }
                for (int i = 0; i < steps; i++)
                    for (int r = 0; r < rows; r++)
                    {
                        int a = skirt + i * (rows + 1) + r, c = a + rows + 1;
                        var (_, n) = Point(perimeter * (i + .5f) / steps);
                        b.Quad(a, c, c + 1, a + 1, n);
                    }
                return b.Build("mantel");
            });

        // Places parts into a Decor.Batch through a pose, so a model can be written in its own space and merged with
        // others (moored boats share one batch).
        internal sealed class Sink
        {
            public readonly Decor.Batch Batch;
            public readonly Matrix4x4 Pose;

            public Sink(Decor.Batch batch) : this(batch, Matrix4x4.identity) { }

            public Sink(Decor.Batch batch, Matrix4x4 pose)
            {
                Batch = batch;
                Pose = pose;
            }

            public void Add(Mesh mesh, Material material, Vector3 position, Quaternion rotation, Vector3 scale, bool shadows = true)
            {
                if (material)
                    Batch.Add(mesh, material, Pose * Matrix4x4.TRS(position, rotation, scale), shadows);
            }

            public Vector3 Point(Vector3 local) => Pose.MultiplyPoint3x4(local);
        }

        // A ball of ruffled petals for cempasúchil (the same lumpy ball Decor uses).
        private static Mesh marigold;
        private static Material[] marigoldPaint;

        internal static void Marigold(Sink sink, Vector3 position, float size, int seed)
        {
            marigold ??= MeshKit.Rock(77, .5f, 1);
            marigoldPaint ??= new[]
            {
                Visuals.Paint(Hex("FF8C00"), .25f), Visuals.Paint(Hex("FFA51F"), .25f), Visuals.Paint(Hex("F26B0F"), .25f)
            };
            uint h = Surfaces.HashBits(seed, 3, 91);
            sink.Add(marigold, marigoldPaint[h % 3], position, Quaternion.Euler(Unit(h, 8) * 360, Unit(h, 16) * 360, 0),
                Vector3.one * size * (.8f + Unit(h, 24) * .4f), false);
        }

        // A garland of marigolds along a sagging curve (negative sag arches it up).
        internal static void Garland(Sink sink, Vector3 a, Vector3 b, float sag, float size, int seed)
        {
            int count = Mathf.Max(3, Mathf.RoundToInt(Vector3.Distance(a, b) / (size * .8f)));
            for (int i = 0; i <= count; i++)
                Marigold(sink, MeshKit.Sag(a, b, sag, (float)i / count), size, seed * 131 + i);
        }

        // Marigolds wound around a post as a spiral garland.
        internal static void Spiral(Sink sink, Vector3 foot, float height, float radius, float turns, float size, int seed)
        {
            int count = Mathf.RoundToInt(turns * 2 * Mathf.PI * radius / (size * .75f));
            for (int i = 0; i < count; i++)
            {
                float t = (float)i / count, a = t * turns * Mathf.PI * 2 + seed;
                Marigold(sink, foot + new Vector3(Mathf.Cos(a) * radius, t * height, Mathf.Sin(a) * radius), size, seed * 977 + i);
            }
        }

        // A tissue-paper lantern with dark caps; with an intensity it also carries a point light.
        internal static Light Lantern(Transform host, Sink sink, Vector3 position, Color color, float size, float intensity = 0, float range = 5,
            float glow = 1.3f)
        {
            Material paper = Visuals.Glow(color, glow, Color.Lerp(color, Color.white, .15f));
            Mesh body = MeshKit.Lathe("farol-papel", MeshKit.SmoothProfile(new[]
            {
                new Vector2(-.5f, .05f), new Vector2(-.42f, .3f), new Vector2(-.2f, .48f), new Vector2(.15f, .5f), new Vector2(.38f, .34f),
                new Vector2(.5f, .08f)
            }), 18);
            sink.Add(body, paper, position, Quaternion.identity, Vector3.one * size, false);
            Material cap = Visuals.Paint(Hex("2A2222"), .4f);
            sink.Add(MeshKit.Cylinder(12), cap, position + Vector3.up * size * .52f, Quaternion.identity, new Vector3(size * .35f, size * .06f, size * .35f), false);
            sink.Add(MeshKit.Cylinder(12), cap, position - Vector3.up * size * .52f, Quaternion.identity, new Vector3(size * .35f, size * .06f, size * .35f), false);
            return intensity > 0 ? StageEffects.Lamp(host, "Luz de farol", sink.Point(position), color, intensity, range) : null;
        }

        private static readonly Dictionary<Color, Material> woodPaint = new();

        internal static Material Painted(Color color, int seed = 5)
        {
            if (!Visuals.Enabled)
                return null;
            if (woodPaint.TryGetValue(color, out Material material) && material)
                return material;
            material = Visuals.Surface(PaintedWood(color, seed), new Vector2(1, 1));
            woodPaint[color] = material;
            return material;
        }

        // A painted wooden chair with a woven tule seat, facing +z. Seat height suits the low trajinera table.
        internal static void Chair(Sink sink, Material frame, Material seat, Vector3 at, float yaw)
        {
            Quaternion turn = Quaternion.Euler(0, yaw, 0);
            Mesh leg = MeshKit.RoundedBox(new Vector3(.035f, .26f, .035f), .008f, 1);
            Mesh tall = MeshKit.RoundedBox(new Vector3(.035f, .58f, .035f), .008f, 1);
            for (int x = -1; x <= 1; x += 2)
            {
                sink.Add(leg, frame, at + turn * new Vector3(x * .15f, .13f, .14f), turn, Vector3.one);
                sink.Add(tall, frame, at + turn * new Vector3(x * .15f, .29f, -.15f), turn * Quaternion.Euler(-6, 0, 0), Vector3.one);
            }
            sink.Add(MeshKit.RoundedBox(new Vector3(.34f, .035f, .33f), .01f, 1), seat, at + turn * new Vector3(0, .26f, 0), turn, Vector3.one);
            sink.Add(MeshKit.RoundedBox(new Vector3(.34f, .05f, .025f), .01f, 1), frame, at + turn * new Vector3(0, .52f, -.18f), turn * Quaternion.Euler(-6, 0, 0), Vector3.one);
            sink.Add(MeshKit.RoundedBox(new Vector3(.34f, .035f, .022f), .008f, 1), frame, at + turn * new Vector3(0, .4f, -.17f), turn * Quaternion.Euler(-6, 0, 0), Vector3.one);
            sink.Add(MeshKit.RoundedBox(new Vector3(.3f, .025f, .025f), .008f, 1), frame, at + turn * new Vector3(0, .08f, .14f), turn, Vector3.one);
        }

        // A complete trajinera in boat space (deck top at y = 0, bow toward +x). The table, chairs and table dressing
        // go to `detail` (the water mirror can skip them). `hero` boats carry lights and flames.
        internal static void Trajinera(Transform host, Sink model, Sink detail, Style style, string name, bool hero, int seed, List<Light> lights = null)
        {
            if (!Visuals.Enabled)
                return;
            float bow = Length / 2 - .35f, stern = -Length / 2 + .25f;
            Material hull = Visuals.Surface(HullPaint(style, Array.IndexOf(Styles, style) is >= 0 and < 3 ? 1024 : 512), Vector2.one, null, 1, 1.2f);
            Material deck = Visuals.Surface(DeckPlanks(7), new Vector2(2, 1), null, 1, 1.1f);
            Material band = Painted(style.Band), post = Painted(style.Post), border = Painted(style.Border), coat = Painted(style.Coat);
            Material sign = Visuals.Surface(ArchSign(name, style, hero ? 1024 : 512), Vector2.one, null, 1, 1.3f);
            Material dark = Visuals.Paint(Hex("2A2220"), .3f);
            model.Add(Hull(), hull, Vector3.zero, Quaternion.identity, Vector3.one);
            model.Add(MeshKit.RoundedBox(new Vector3(Length - .02f, .06f, Beam - .24f), .01f, 1), deck, new Vector3(0, -.03f, 0), Quaternion.identity, Vector3.one);
            // Gunwales: the painted rail with a cap and a rub strake outside. The cap tops out at the collider's 0.24 m
            // and sits over it, so feet and hands on the rail do not sink into the paint.
            for (int side = -1; side <= 1; side += 2)
            {
                model.Add(MeshKit.RoundedBox(new Vector3(Length - .02f, .195f, .11f), .02f, 2, 1), band, new Vector3(0, .0975f, side * (Beam / 2 - .065f)), Quaternion.identity, Vector3.one);
                model.Add(MeshKit.RoundedBox(new Vector3(Length + .02f, .045f, .14f), .018f, 2, 1), coat, new Vector3(0, .2175f, side * (Beam / 2 - .06f)), Quaternion.identity, Vector3.one);
                model.Add(MeshKit.RoundedBox(new Vector3(Length - .1f, .05f, .05f), .02f, 2, 1), dark, new Vector3(0, -.02f, side * (Beam / 2 + .012f)), Quaternion.identity, Vector3.one);
            }
            // The bow arch: posts wound with marigolds, the name board with molding and a scalloped crest on top.
            for (int side = -1; side <= 1; side += 2)
            {
                var foot = new Vector3(bow, 0, side * (Beam / 2 - .15f));
                model.Add(MeshKit.RoundedBox(new Vector3(.12f, 2.1f, .12f), .025f, 2, 1), post, foot + Vector3.up * 1.05f, Quaternion.identity, Vector3.one);
                model.Add(MeshKit.RoundedBox(new Vector3(.17f, .12f, .17f), .02f, 2, 1), border, foot + Vector3.up * .3f, Quaternion.identity, Vector3.one);
                Spiral(model, foot + Vector3.up * .38f, 1.5f, .085f, 3.2f, .07f, seed * 3 + side);
            }
            model.Add(MeshKit.RoundedBox(new Vector3(.18f, .5f, Beam), .03f, 2, 1), border, new Vector3(bow, 2.2f, 0), Quaternion.identity, Vector3.one);
            model.Add(MeshKit.RoundedBox(new Vector3(.22f, .05f, Beam + .06f), .02f, 2, 1), coat, new Vector3(bow, 2.47f, 0), Quaternion.identity, Vector3.one);
            model.Add(MeshKit.RoundedBox(new Vector3(.22f, .04f, Beam + .04f), .015f, 2, 1), coat, new Vector3(bow, 1.94f, 0), Quaternion.identity, Vector3.one);
            Mesh face = MeshKit.Quad();
            model.Add(face, sign, new Vector3(bow + .092f, 2.2f, 0), Quaternion.Euler(0, -90, 0), new Vector3(Beam - .04f, .48f, 1), false);
            model.Add(face, sign, new Vector3(bow - .092f, 2.2f, 0), Quaternion.Euler(0, 90, 0), new Vector3(Beam - .04f, .48f, 1), false);
            var outline = new List<Vector2> { new(-Beam / 2 + .05f, 0), new(Beam / 2 - .05f, 0) };
            for (int i = 0; i <= 24; i++)
            {
                float x = Beam / 2 - .05f - (Beam - .1f) * i / 24f, k = x / (Beam / 2);
                outline.Add(new Vector2(x, .06f + .2f * (1 - k * k) + .035f * Mathf.Abs(Mathf.Sin(x * Mathf.PI / .25f))));
            }
            model.Add(MeshKit.Extrude("cresta-trajinera", outline.ToArray(), .05f, .5f), coat, new Vector3(bow, 2.49f, 0), Quaternion.Euler(0, 90, 0), Vector3.one);
            Garland(model, new Vector3(bow, 2.58f, -Beam / 2 + .08f), new Vector3(bow, 2.58f, Beam / 2 - .08f), -.2f, .075f, seed + 5);
            // Roof frame: a stern arch on painted posts, joined to the bow arch by a string of small bulbs along the
            // ridge. No side rails, so nothing crosses in front of the fighters.
            for (int side = -1; side <= 1; side += 2)
            {
                var foot = new Vector3(stern, 0, side * (Beam / 2 - .15f));
                model.Add(MeshKit.RoundedBox(new Vector3(.1f, 2.12f, .1f), .02f, 2, 1), post, foot + Vector3.up * 1.06f, Quaternion.identity, Vector3.one);
                model.Add(MeshKit.RoundedBox(new Vector3(.15f, .1f, .15f), .02f, 2, 1), border, foot + Vector3.up * .3f, Quaternion.identity, Vector3.one);
                Spiral(model, foot + Vector3.up * .38f, 1.4f, .07f, 2.6f, .06f, seed * 5 + side);
            }
            model.Add(MeshKit.RoundedBox(new Vector3(.08f, .3f, Beam - .2f), .02f, 2, 1), coat, new Vector3(stern, 2.02f, 0), Quaternion.identity, Vector3.one);
            model.Add(MeshKit.RoundedBox(new Vector3(.12f, .05f, Beam - .14f), .015f, 2, 1), border, new Vector3(stern, 2.19f, 0), Quaternion.identity, Vector3.one);
            Garland(model, new Vector3(stern + .04f, 1.95f, -Beam / 2 + .16f), new Vector3(stern + .04f, 1.95f, Beam / 2 - .16f), .22f, .06f, seed + 9);
            var ridgeA = new Vector3(bow - .1f, 2.4f, 0);
            var ridgeB = new Vector3(stern + .04f, 2.17f, 0);
            Material wire = Visuals.Paint(Hex("1E1C1A"), .3f);
            model.Add(MeshKit.Tube($"canal-cumbrera-{hero}", MeshKit.Cable(ridgeA, ridgeB, .16f, 18), .006f, 4), wire, Vector3.zero, Quaternion.identity, Vector3.one, false);
            Material bulb = Visuals.Glow(Hex("FFB466"), hero ? 2.4f : 1.8f, Hex("8A5A2A"));
            Mesh drop = MeshKit.Sphere(8, 6);
            for (int i = 1; i < 13; i++)
                model.Add(drop, bulb, MeshKit.Sag(ridgeA, ridgeB, .16f, i / 13f) + Vector3.down * .04f, Quaternion.identity, new Vector3(.045f, .06f, .045f), false);

            // The long table with its oilcloth, trestle legs and chairs.
            int index = Mathf.Max(0, Array.IndexOf(Styles, style));
            Material cloth = Visuals.Surface(Oilcloth(Styles[index % 3].Cloth, Styles[index % 3].Seed), Vector2.one, null, 1, .8f);
            Material tableWood = Painted(Hex("7A5A3E"));
            detail.Add(MeshKit.RoundedBox(new Vector3(3.6f, .04f, .8f), .01f, 1), tableWood, new Vector3(.4f, .385f, 0), Quaternion.identity, Vector3.one);
            detail.Add(Tablecloth(3.62f, .82f, .13f, .9f), cloth, new Vector3(.4f, .412f, 0), Quaternion.identity, Vector3.one);
            for (int leg = -1; leg <= 1; leg += 2)
            {
                float lx = .4f + leg * 1.5f;
                detail.Add(MeshKit.RoundedBox(new Vector3(.06f, .3f, .46f), .012f, 2, 1), tableWood, new Vector3(lx, .17f, 0), Quaternion.identity, Vector3.one);
                detail.Add(MeshKit.RoundedBox(new Vector3(.1f, .05f, .52f), .012f, 2, 1), tableWood, new Vector3(lx, .025f, 0), Quaternion.identity, Vector3.one);
            }
            detail.Add(MeshKit.RoundedBox(new Vector3(3f, .05f, .05f), .012f, 2, 1), tableWood, new Vector3(.4f, .12f, 0), Quaternion.identity, Vector3.one);
            Material seatWeave = Visuals.Surface(Surfaces.Petate(Hex("A88A52"), 45), new Vector2(1, 1));
            Color[] chairColors = { Hex("C8322E"), Hex("E8A81E"), Hex("2E8A52"), Hex("2A5AB8") };
            // Chairs are pushed in under the table, between the trestles: only their backs show at its edge, where the
            // table's collider already keeps fighters' legs away, so the walkways along the gunwales stay clear.
            int chairs = hero ? 4 : 3;
            for (int i = 0; i < chairs; i++)
                for (int side = -1; side <= 1; side += 2)
                {
                    float x = -.7f + i * (2.3f / (chairs - 1)) + side * .06f;
                    Chair(detail, Painted(chairColors[(i + (side > 0 ? 1 : 0) + style.Seed) % chairColors.Length]), seatWeave,
                        new Vector3(x, 0, side * .32f), side > 0 ? 180 : 0);
                }
            // Tissue-paper lanterns hang inside both arches, at the ends of the boat, away from the fighters' heads.
            Light archLight = Lantern(host, model, new Vector3(bow - .46f, 1.74f, 0), Hex("FF8A2E"), .28f, hero ? 2.5f : 0, 6.5f, hero ? .8f : .6f);
            model.Add(MeshKit.Cylinder(4), dark, new Vector3(bow - .46f, 1.9f, 0), Quaternion.identity, new Vector3(.01f, .1f, .01f), false);
            model.Add(MeshKit.RoundedBox(new Vector3(.5f, .03f, .03f), .01f, 1), dark, new Vector3(bow - .26f, 1.95f, 0), Quaternion.identity, Vector3.one, false);
            Light sternLight = null;
            if (hero)
            {
                sternLight = Lantern(host, model, new Vector3(stern + .3f, 1.72f, 0), Hex("FF4A7A"), .26f, 2.4f, 6.5f, .8f);
                model.Add(MeshKit.Cylinder(4), dark, new Vector3(stern + .3f, 1.88f, 0), Quaternion.identity, new Vector3(.01f, .1f, .01f), false);
                model.Add(MeshKit.RoundedBox(new Vector3(.34f, .03f, .03f), .01f, 1), dark, new Vector3(stern + .18f, 1.92f, 0), Quaternion.identity, Vector3.one, false);
            }
            if (lights != null)
            {
                if (archLight)
                    lights.Add(archLight);
                if (sternLight)
                    lights.Add(sternLight);
            }
            TableDressing(host, detail, hero, seed);
        }

        // Jarritos, beer bottles, a cazuela, plates of tacos, a vase of cempasúchil and glowing veladoras.
        private static void TableDressing(Transform host, Sink sink, bool hero, int seed)
        {
            var random = new System.Random(seed);
            float R() => (float)random.NextDouble();
            const float top = .415f;
            Material clay = Visuals.Paint(Hex("A4522E"), .3f);
            Material glaze = Visuals.Paint(Hex("3A6A4A"), .75f);
            Material amber = Visuals.Paint(Hex("4A2208"), .86f), green = Visuals.Paint(Hex("1E4A22"), .86f);
            Material label = Visuals.Paint(Hex("E8D8B0"), .3f), tortilla = Visuals.Paint(Hex("D8B270"), .3f), salsa = Visuals.Paint(Hex("8A1E14"), .5f);
            Material plate = Visuals.Paint(Hex("E8E0D0"), .6f);
            Mesh cup = MeshKit.Lathe("jarrito", new[] { new Vector2(0, 0), new Vector2(0, .3f), new Vector2(.5f, .5f), new Vector2(.85f, .38f), new Vector2(1, .45f) }, 12);
            Mesh bottle = MeshKit.Lathe("botella", MeshKit.SmoothProfile(new[]
            {
                new Vector2(0, .001f), new Vector2(.02f, .5f), new Vector2(.55f, .5f), new Vector2(.7f, .2f), new Vector2(.95f, .16f), new Vector2(1, .17f)
            }), 10);
            int places = hero ? 8 : 4;
            for (int i = 0; i < places; i++)
            {
                float x = -1.1f + i * (3f / (places - 1)) + (R() - .5f) * .15f;
                float z = (i % 2 == 0 ? 1 : -1) * (.24f + R() * .06f);
                sink.Add(cup, clay, new Vector3(x, top, z), Quaternion.Euler(0, R() * 360, 0), Vector3.one * .13f, false);
                if (hero && R() < .6f)
                {
                    var p = new Vector3(x + .16f, top, z * .8f);
                    sink.Add(bottle, R() < .5f ? amber : green, p, Quaternion.identity, new Vector3(.07f, .24f, .07f), false);
                    sink.Add(MeshKit.Cylinder(8, false), label, p + Vector3.up * .065f, Quaternion.identity, new Vector3(.072f, .05f, .072f), false);
                }
            }
            // A cazuela and two plates of tacos in the middle.
            Mesh bowl = MeshKit.Lathe("cazuela", MeshKit.SmoothProfile(new[] { new Vector2(0, .001f), new Vector2(.05f, .6f), new Vector2(.6f, 1f), new Vector2(.75f, .95f) }), 16);
            sink.Add(bowl, glaze, new Vector3(.6f, top, 0), Quaternion.identity, new Vector3(.32f, .16f, .32f), false);
            sink.Add(MeshKit.Cylinder(14), salsa, new Vector3(.6f, top + .095f, 0), Quaternion.identity, new Vector3(.26f, .01f, .26f), false);
            foreach (float px in new[] { -.4f, 1.5f })
            {
                sink.Add(MeshKit.Cylinder(14), plate, new Vector3(px, top + .006f, .05f), Quaternion.identity, new Vector3(.24f, .012f, .24f), false);
                for (int k = 0; k < 3; k++)
                    sink.Add(MeshKit.Capsule(.022f, .1f, 8, 2), tortilla, new Vector3(px - .05f + k * .05f, top + .03f, .05f), Quaternion.Euler(0, 20 + k * 15, 90),
                        Vector3.one, false);
            }
            // Vase of cempasúchil.
            sink.Add(MeshKit.Lathe("florero", MeshKit.SmoothProfile(new[] { new Vector2(0, .001f), new Vector2(.05f, .5f), new Vector2(.5f, .62f), new Vector2(.85f, .35f), new Vector2(1, .45f) }), 12),
                clay, new Vector3(-1.25f, top, 0), Quaternion.identity, new Vector3(.18f, .2f, .18f), false);
            for (int k = 0; k < 9; k++)
                Marigold(sink, new Vector3(-1.25f + (R() - .5f) * .2f, top + .22f + R() * .1f, (R() - .5f) * .2f), .06f, seed * 17 + k);
            // Veladoras: glass candles that glow.
            Material candleGlass = Visuals.Glow(Hex("FF9A40"), 2.6f, Hex("C86A28"));
            foreach (float vx in hero ? new[] { -.85f, 1.15f } : new[] { .2f })
            {
                var p = new Vector3(vx, top, (R() - .5f) * .2f);
                sink.Add(MeshKit.Cylinder(10), candleGlass, p + Vector3.up * .07f, Quaternion.identity, new Vector3(.06f, .14f, .06f), false);
                if (hero)
                    StageEffects.Flame(host, sink.Point(p + Vector3.up * .15f), .03f, 12);
            }
        }

        // A red cooler with a white lid and handles, sized to the prop's collider (0.62 x 0.45 x 0.42), centered.
        internal static void Cooler(Transform host)
        {
            Material red = Visuals.Surface(PaintedWood(Hex("C8282A"), 71), new Vector2(1, 1), null, 1.4f, .3f);
            Material white = Visuals.Paint(Hex("EDEBE4"), .55f), grey = Visuals.Paint(Hex("8A8A88"), .4f);
            Visuals.Mesh("Hielera", MeshKit.RoundedBox(new Vector3(.62f, .37f, .42f), .05f, 3), host, new Vector3(0, -.04f, 0), Vector3.one, red);
            Visuals.Mesh("Tapa", MeshKit.RoundedBox(new Vector3(.64f, .08f, .44f), .035f, 3), host, new Vector3(0, .185f, 0), Vector3.one, white);
            Visuals.Mesh("Asa", MeshKit.Torus(.11f, .014f, 16, 6), host, new Vector3(0, .23f, 0), Quaternion.Euler(90, 0, 0), new Vector3(1, 1, .7f), white);
            for (int side = -1; side <= 1; side += 2)
                Visuals.Mesh("Agarradera", MeshKit.RoundedBox(new Vector3(.03f, .05f, .2f), .012f, 2), host, new Vector3(side * .32f, .08f, 0), Vector3.one, grey);
            Visuals.Mesh("Tapón", MeshKit.Cylinder(10), host, new Vector3(.2f, -.16f, -.212f), Quaternion.Euler(90, 0, 0), new Vector3(.04f, .02f, .04f), white);
        }

        // =====================================================================
        // Banks: ahuejotes, chinampa edges and water hyacinths
        // =====================================================================

        internal static Material WillowLeaves() => Decor.Leaves(0);

        internal static Material HyacinthLeaves() => Decor.Leaves(1);

        // An ahuejote (Salix bonplandiana): a slender trunk and a tall narrow spindle of drooping leafy sprays.
        internal static void Ahuejote(Decor.Batch batch, Material bark, Material leaves, Vector3 foot, float height, int seed)
        {
            var random = new System.Random(seed);
            float R() => (float)random.NextDouble();
            float lean = (R() - .5f) * .06f, radius = .75f + R() * .35f;
            var path = new Vector3[6];
            for (int i = 0; i < path.Length; i++)
            {
                float t = (float)i / (path.Length - 1);
                path[i] = new Vector3(lean * t * height + Mathf.Sin(t * 3 + seed) * .08f, t * height * .92f, Mathf.Cos(t * 2.3f + seed) * .06f);
            }
            batch.Add(MeshKit.Tube($"ahuejote-tronco-{seed}-{height:F1}", path, .2f, 7, .04f), bark, foot, Quaternion.identity, Vector3.one);
            int variant = seed % 5;
            Mesh crown = Cached($"canal-ahuejote-{variant}", () =>
            {
                var cards = new List<Card>();
                var rr = new System.Random(500 + variant);
                float Q() => (float)rr.NextDouble();
                const float h = 14;
                for (int i = 0; i < 150; i++)
                {
                    float t = Mathf.Pow(Q(), .9f);
                    float y = 1.3f + t * (h - 1.3f);
                    float spindle = Mathf.Pow(Mathf.Sin(Mathf.PI * Mathf.Pow(t, .7f)), .65f);
                    float r = spindle * (.35f + .65f * Mathf.Sqrt(Q()));
                    float a = Q() * Mathf.PI * 2;
                    var radial = new Vector3(Mathf.Cos(a), 0, Mathf.Sin(a));
                    Quaternion turn = Quaternion.LookRotation(radial, Vector3.up) * Quaternion.Euler(-15 + Q() * 50, (Q() - .5f) * 60, (Q() - .5f) * 40);
                    float size = (.8f + Q() * .5f) * (.55f + .45f * spindle);
                    cards.Add(new Card(radial * r + Vector3.up * y, turn, size, new Vector2(rr.Next(4) * .25f, .25f), (radial * .75f + Vector3.up * .55f).normalized));
                }
                return Cards($"canal-ahuejote-copa-{variant}", cards);
            });
            float scale = height / 14;
            batch.Add(crown, leaves, foot + new Vector3(lean * height * .5f, 0, 0), Quaternion.Euler(0, R() * 360, 0), new Vector3(radius, scale, radius), false);
        }

        // A dugout-style canoe (chalupa) along x: pointed ends, a rounded bottom and an open inside with a rim.
        internal static Mesh Canoe(float length, float width, float depth) => Cached($"canal-canoa-{length:F1}-{width:F2}-{depth:F2}", () =>
        {
            var b = new MeshBuilder();
            const int stations = 28, around = 8;
            const float wall = .035f;
            float half = length / 2;
            for (int layer = 0; layer < 2; layer++)
            {
                int start = b.Vertices.Count;
                for (int i = 0; i <= stations; i++)
                {
                    float x = -half + length * i / stations, e = Mathf.Abs(x / half);
                    float w = width / 2 * Mathf.Pow(Mathf.Max(0, 1 - Mathf.Pow(e, 2.4f)), .55f) + .01f;
                    float d = depth * (1 - .35f * e * e * e) + .01f;
                    if (layer == 1)
                    {
                        w = Mathf.Max(.005f, w - wall);
                        d = Mathf.Max(.005f, d - wall);
                    }
                    float arc = 0;
                    Vector3 last = Vector3.zero;
                    for (int k = 0; k <= around; k++)
                    {
                        float a = Mathf.PI * k / around;
                        var p = new Vector3(x, -Mathf.Sin(a) * d, Mathf.Cos(a) * w);
                        if (k > 0)
                            arc += Vector3.Distance(p, last);
                        last = p;
                        b.Vertex(p, new Vector2(x, arc));
                    }
                }
                for (int i = 0; i < stations; i++)
                    for (int k = 0; k < around; k++)
                    {
                        int a = start + i * (around + 1) + k, c = a + around + 1;
                        Vector3 mid = (b.Vertices[a] + b.Vertices[c + 1]) / 2;
                        Vector3 outward = new Vector3(0, mid.y + depth * .3f, mid.z);
                        b.Quad(a, c, c + 1, a + 1, layer == 0 ? outward : -outward);
                    }
            }
            // Rim joining the outer and inner shells.
            int inner = (stations + 1) * (around + 1);
            for (int side = 0; side <= 1; side++)
            {
                int k = side == 0 ? 0 : around;
                for (int i = 0; i < stations; i++)
                {
                    int o0 = i * (around + 1) + k, o1 = o0 + around + 1;
                    int i0 = inner + o0, i1 = inner + o1;
                    int a = b.Vertex(b.Vertices[o0], new Vector2(b.Vertices[o0].x, 0)), bb = b.Vertex(b.Vertices[o1], new Vector2(b.Vertices[o1].x, 0));
                    int c = b.Vertex(b.Vertices[i1], new Vector2(b.Vertices[i1].x, wall)), d = b.Vertex(b.Vertices[i0], new Vector2(b.Vertices[i0].x, wall));
                    b.Quad(a, bb, c, d, Vector3.up);
                }
            }
            return b.Build("canoa");
        });

        // A seated mariachi or vendor figure for the crowd shader: parts with palette colors and a gentle sway.
        internal static void Musician(List<MeshKit.Part> parts, Vector3 feet, Vector3 forward, int instrument, int seed)
        {
            var random = new System.Random(seed);
            Quaternion facing = Quaternion.LookRotation(forward, Vector3.up);
            float scale = .92f + (float)random.NextDouble() * .14f;
            var extra = new Vector4((float)random.NextDouble() * 20, 1.5f + (float)random.NextDouble() * 1.5f, .015f, 0);
            Mesh body = MeshKit.Capsule(.2f, .5f, 8, 2), sphere = MeshKit.Sphere(8, 6);
            Mesh brim = MeshKit.Lathe("ala-sombrero", new[] { new Vector2(0, .5f), new Vector2(.02f, .45f), new Vector2(.06f, .12f), new Vector2(.35f, .1f), new Vector2(.4f, 0) }, 16);
            Mesh crown = MeshKit.Lathe("copa-sombrero", MeshKit.SmoothProfile(new[] { new Vector2(0, .5f), new Vector2(.4f, .45f), new Vector2(.8f, .3f), new Vector2(1, .001f) }), 12);
            Matrix4x4 M(Vector3 local, Quaternion rotation, Vector3 size) => Matrix4x4.TRS(feet + facing * (local * scale), facing * rotation, size * scale);
            parts.Add(new MeshKit.Part(body, M(new Vector3(0, .62f, 0), Quaternion.identity, new Vector3(1, 1, .85f)), Decor.SeatDark, extra));
            parts.Add(new MeshKit.Part(MeshKit.Capsule(.07f, .5f, 6, 1), M(new Vector3(-.09f, .3f, 0), Quaternion.identity, Vector3.one), Decor.SeatDark, extra));
            parts.Add(new MeshKit.Part(MeshKit.Capsule(.07f, .5f, 6, 1), M(new Vector3(.09f, .3f, 0), Quaternion.identity, Vector3.one), Decor.SeatDark, extra));
            parts.Add(new MeshKit.Part(sphere, M(new Vector3(0, .88f, .14f), Quaternion.identity, new Vector3(.2f, .26f, .06f)), Decor.Cream, extra));
            parts.Add(new MeshKit.Part(sphere, M(new Vector3(0, 1.16f, 0), Quaternion.identity, Vector3.one * .26f), Decor.Skins + random.Next(Decor.SkinCount), extra));
            parts.Add(new MeshKit.Part(brim, M(new Vector3(0, 1.22f, 0), Quaternion.identity, new Vector3(1.25f, .45f, 1.25f)), seed % 3 == 0 ? Decor.Cream : Decor.SeatDark, extra));
            parts.Add(new MeshKit.Part(crown, M(new Vector3(0, 1.24f, 0), Quaternion.identity, new Vector3(.2f, .3f, .2f)), seed % 3 == 0 ? Decor.Cream : Decor.SeatDark, extra));
            // Silver buttons down the trouser legs catch the light: a cream stripe.
            parts.Add(new MeshKit.Part(MeshKit.Capsule(.012f, .5f, 4, 1), M(new Vector3(.17f, .3f, 0), Quaternion.identity, Vector3.one), Decor.MaskColors + 1, extra));
            var arm = new Vector4(extra.x, extra.y, extra.z, .6f);
            switch (instrument)
            {
                case 0: // guitarrón
                    parts.Add(new MeshKit.Part(sphere, M(new Vector3(0, .78f, .3f), Quaternion.Euler(0, 0, 25), new Vector3(.55f, .62f, .2f)), Decor.Hair + 2, extra));
                    parts.Add(new MeshKit.Part(MeshKit.Capsule(.025f, .5f, 4, 1), M(new Vector3(-.28f, 1.08f, .3f), Quaternion.Euler(0, 0, 25), Vector3.one), Decor.Hair + 1, arm));
                    break;
                case 1: // trumpet
                    parts.Add(new MeshKit.Part(MeshKit.Capsule(.03f, .32f, 6, 1), M(new Vector3(0, 1.12f, .3f), Quaternion.Euler(80, 0, 0), Vector3.one), Decor.MaskColors, arm));
                    break;
                case 2: // violin
                    parts.Add(new MeshKit.Part(sphere, M(new Vector3(.12f, 1.05f, .14f), Quaternion.Euler(0, 30, 70), new Vector3(.12f, .3f, .06f)), Decor.Hair + 2, arm));
                    break;
                default: // vihuela
                    parts.Add(new MeshKit.Part(sphere, M(new Vector3(0, .82f, .28f), Quaternion.Euler(0, 0, 30), new Vector3(.36f, .42f, .16f)), Decor.Hair + 2, extra));
                    break;
            }
        }

        // A floating clump of water hyacinth: a rosette of glossy leaves with a lavender flower spike.
        internal static void Hyacinth(Decor.Batch batch, Material leaves, Material bloom, Vector3 at, float size, int seed)
        {
            int variant = seed % 4;
            Mesh rosette = Cached($"canal-lirio-{variant}", () =>
            {
                var cards = new List<Card>();
                var rr = new System.Random(700 + variant);
                for (int i = 0; i < 7; i++)
                {
                    float a = i / 7f * Mathf.PI * 2 + (float)rr.NextDouble() * .5f;
                    var radial = new Vector3(Mathf.Cos(a), 0, Mathf.Sin(a));
                    Quaternion turn = Quaternion.LookRotation(radial, Vector3.up) * Quaternion.Euler(-55 + (float)rr.NextDouble() * 30, 0, 0);
                    cards.Add(new Card(radial * .12f + Vector3.up * .1f, turn, .3f + (float)rr.NextDouble() * .1f, new Vector2(rr.Next(4) * .25f, 0),
                        (Vector3.up + radial * .4f).normalized));
                }
                cards.Add(new Card(Vector3.up * .03f, Quaternion.Euler(90, 0, 0), .42f, new Vector2(rr.Next(4) * .25f, 0), Vector3.up));
                return Cards($"canal-lirio-rosa-{variant}", cards);
            });
            uint h = Surfaces.HashBits(seed, 5, 17);
            batch.Add(rosette, leaves, at, Quaternion.Euler(0, Unit(h, 0) * 360, 0), Vector3.one * size, false);
            if (Unit(h, 8) < .55f)
            {
                Mesh petal = MeshKit.Sphere(6, 4);
                for (int k = 0; k < 6; k++)
                    batch.Add(petal, bloom, at + new Vector3((Unit(h, k * 4) - .5f) * .05f, (.2f + k * .045f) * size, (Unit(h, k * 4 + 2) - .5f) * .05f),
                        Quaternion.identity, Vector3.one * .055f * size, false);
            }
        }
    }
}
