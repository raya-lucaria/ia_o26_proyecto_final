using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

namespace GangFight
{
    // Lettering inside the stages, in any OS font. The text is drawn into a coverage mask from the font's texture; from
    // there it becomes solid letters (traced with marching squares and extruded: submesh 0 holds the face and the back,
    // submesh 1 the sides), letters made of cloud puffs, or letters made of balloons.
    internal static class TitleSign
    {
        private const float Iso = .5f;
        private const int Pad = 3, Size = 150;
        private static readonly Dictionary<string, Font> fonts = new();
        private static readonly Dictionary<string, Mesh> meshes = new();
        private static readonly string[] Poster = { "Futura Condensed ExtraBold", "Avenir Next Condensed Heavy", "Impact", "Arial Black", "Arial" };

        private static Font FontOf(string[] names)
        {
            names ??= Poster;
            string key = string.Join("|", names);
            if (!fonts.TryGetValue(key, out Font font) || !font)
            {
                // Each list ends in the poster faces, so a computer without the first choice still draws something bold.
                var list = new List<string>(names);
                foreach (string name in Poster)
                    if (!list.Contains(name))
                        list.Add(name);
                fonts[key] = font = Font.CreateDynamicFontFromOSFont(list.ToArray(), 64);
            }
            return font;
        }

        // The glyphs of a text and the vertical frame they share, so every letter keeps the word's baseline.
        private sealed class Layout
        {
            public string Key;
            public CharacterInfo[] Glyphs;
            public int MinY, MaxY, Width, Tracking, Size;
            public Color32[] Atlas;
            public int AtlasWidth, AtlasHeight;
            public bool Red;
            public float Pixel;
        }

        // ---------- Solid letters ----------
        // One mesh per letter, laid out as the word, `height` meters tall and `depth` thick, centered on x, standing on
        // y = 0 and read from -z. Faces take `faces` in turn; with `bob` meters the letters float and rock on their own.
        public static Transform Word(Transform parent, string text, Vector3 position, Quaternion rotation, float height, float depth,
            Material[] faces, Material sides, string[] font = null, float bob = 0, float tracking = .02f, bool shadows = true)
        {
            Transform word = Group(parent, text, position, rotation);
            Layout layout = Measure(text, font, height, tracking);
            int pen = 0, painted = 0;
            for (int i = 0; i < text.Length; i++)
            {
                CharacterInfo glyph = layout.Glyphs[i];
                if (!char.IsWhiteSpace(text[i]))
                {
                    string key = $"{layout.Key}#{i}|{height:F3}|{depth:F3}";
                    if (!meshes.TryGetValue(key, out Mesh mesh) || !mesh)
                    {
                        float[] mask = Rasterize(layout, i, out int width, out int rows);
                        mesh = Extrude(mask, width, rows, layout.Pixel, depth);
                        mesh.name = $"Letra {text[i]}";
                        meshes[key] = mesh;
                    }
                    Transform letter = Letter(word, text[i], (pen + glyph.advance / 2f - layout.Width / 2f) * layout.Pixel);
                    letter.gameObject.AddComponent<MeshFilter>().sharedMesh = mesh;
                    var renderer = letter.gameObject.AddComponent<MeshRenderer>();
                    Material face = faces[painted++ % faces.Length];
                    renderer.sharedMaterials = new[] { face, sides ? sides : face };
                    renderer.shadowCastingMode = shadows ? ShadowCastingMode.On : ShadowCastingMode.Off;
                    if (bob > 0)
                        letter.gameObject.AddComponent<SignBob>().Begin(bob, i);
                }
                pen += glyph.advance + layout.Tracking;
            }
            return word;
        }

        // ---------- Clouds ----------
        // Letters made of cumulus puffs `puff` meters apart, drawn with the stages' cloud shader in `cloud`. Their
        // tops catch the light and their bases stay in shade.
        public static Transform Clouds(Transform parent, string text, Vector3 position, Quaternion rotation, float height, Material cloud,
            string[] font = null, float puff = .5f, float tracking = .06f)
        {
            Transform word = Group(parent, text, position, rotation);
            var random = new System.Random(text.Length * 31 + 7);
            float R() => (float)random.NextDouble();
            var puffs = new List<Vector4>();
            var spans = new List<Vector2>();
            float bottom = word.position.y - puff, top = word.position.y + height + puff;
            foreach (Vector3 point in Fill(text, font, height, puff, tracking, random))
            {
                // Deep inside a letter the puffs are bigger, so strokes swell like real cloud.
                float size = puff * (point.z > .5f ? 1.35f : .95f) * (.85f + R() * .3f);
                Vector3 local = new Vector3(point.x + (R() - .5f) * puff * .5f, point.y + (R() - .5f) * puff * .5f, (R() - .5f) * puff * .9f);
                puffs.Add(new Vector4(local.x, local.y, local.z, size));
                spans.Add(new Vector2(bottom, top));
            }
            MeshRenderer renderer = Visuals.Mesh("Nubes", PlatformKit.Cumulus($"letras-{text}-{height:F2}-{puff:F2}", puffs, spans, Vector3.forward),
                word, Vector3.zero, Vector3.one, cloud, false);
            renderer.receiveShadows = false;
            return word;
        }

        // ---------- Balloons ----------
        // Letters made of glossy balloons `size` meters apart, one color per letter from `colors`, each letter floating
        // on its own beat.
        public static Transform Balloons(Transform parent, string text, Vector3 position, Quaternion rotation, float height, Material[] colors,
            string[] font = null, float size = .42f, float tracking = .06f)
        {
            Transform word = Group(parent, text, position, rotation);
            var random = new System.Random(text.Length * 17 + 3);
            float R() => (float)random.NextDouble();
            Mesh ball = MeshKit.Sphere(18, 12);
            Layout layout = Measure(text, font, height, tracking);
            int pen = 0, painted = 0;
            for (int i = 0; i < text.Length; i++)
            {
                CharacterInfo glyph = layout.Glyphs[i];
                if (!char.IsWhiteSpace(text[i]))
                {
                    float x = (pen + glyph.advance / 2f - layout.Width / 2f) * layout.Pixel;
                    Transform letter = Letter(word, text[i], x);
                    var batch = new Decor.Batch();
                    Material color = colors[painted++ % colors.Length];
                    foreach (Vector3 point in Points(layout, i, size, random))
                    {
                        float radius = size * .62f * (.92f + R() * .16f) * (point.z > .5f ? 1.1f : 1);
                        var at = new Vector3(point.x - x, point.y, (R() - .5f) * size * .5f);
                        // Balloons are a little taller than wide.
                        batch.Add(ball, color, at, Quaternion.Euler(R() * 20 - 10, R() * 360, R() * 20 - 10), new Vector3(radius, radius * 1.12f, radius) * 2);
                    }
                    batch.Build(letter, "Globos");
                    letter.gameObject.AddComponent<SignBob>().Begin(.16f, i);
                }
                pen += glyph.advance + layout.Tracking;
            }
            return word;
        }

        private static Transform Group(Transform parent, string text, Vector3 position, Quaternion rotation)
        {
            var word = new GameObject("Letrero " + text).transform;
            word.SetParent(parent, false);
            word.SetLocalPositionAndRotation(position, rotation);
            return word;
        }

        private static Transform Letter(Transform word, char letter, float x)
        {
            var node = new GameObject(letter.ToString()).transform;
            node.SetParent(word, false);
            node.localPosition = new Vector3(x, 0, 0);
            return node;
        }

        // How wide a word is, in meters, when its letters stand `height` tall.
        public static float Width(string text, string[] font, float height, float tracking = .02f)
        {
            Layout layout = Measure(text, font, height, tracking);
            return layout.Width * layout.Pixel;
        }

        // The word as a coverage mask, to print on a stage's own surfaces.
        public static TextureKit.Stamp Stamp(string text, string[] font = null, float tracking = .02f, int size = 400)
        {
            Layout layout = Measure(text, font, 1, tracking, size);
            int width = layout.Width + Pad * 2, height = layout.MaxY - layout.MinY + Pad * 2;
            var stamp = new TextureKit.Stamp { Width = width, Height = height, Alpha = new float[width * height] };
            int pen = 0;
            for (int i = 0; i < text.Length; i++)
            {
                if (!char.IsWhiteSpace(text[i]))
                {
                    float[] mask = Rasterize(layout, i, out int columns, out int rows);
                    for (int y = 0; y < rows; y++)
                        for (int x = 0; x < columns && pen + x < width; x++)
                            stamp.Alpha[y * width + pen + x] = Mathf.Max(stamp.Alpha[y * width + pen + x], mask[y * columns + x]);
                }
                pen += layout.Glyphs[i].advance + layout.Tracking;
            }
            return stamp;
        }

        // Points spread over the inside of every letter of a word, in the word's space (x centered, y up from the foot);
        // z says how deep inside the letter each one lies (1 well inside, 0 near the edge).
        public static List<Vector3> Fill(string text, string[] font, float height, float spacing, float tracking, System.Random random)
        {
            Layout layout = Measure(text, font, height, tracking);
            var points = new List<Vector3>();
            for (int i = 0; i < text.Length; i++)
                if (!char.IsWhiteSpace(text[i]))
                    points.AddRange(Points(layout, i, spacing, random));
            return points;
        }

        // A jittered grid over letter `index`, kept where the letter covers it, in the word's space.
        private static List<Vector3> Points(Layout layout, int index, float spacing, System.Random random)
        {
            float[] mask = Rasterize(layout, index, out int width, out int rows);
            int pen = 0;
            for (int i = 0; i < index; i++)
                pen += layout.Glyphs[i].advance + layout.Tracking;
            float middle = (width - 1) / 2f, offset = (pen + layout.Glyphs[index].advance / 2f - layout.Width / 2f) * layout.Pixel;
            float Sample(float x, float y)
            {
                float px = x / layout.Pixel + middle, py = y / layout.Pixel + Pad;
                int ix = Mathf.FloorToInt(px), iy = Mathf.FloorToInt(py);
                if (ix < 0 || iy < 0 || ix >= width - 1 || iy >= rows - 1)
                    return 0;
                float fx = px - ix, fy = py - iy;
                float bottom = Mathf.Lerp(mask[iy * width + ix], mask[iy * width + ix + 1], fx);
                float top = Mathf.Lerp(mask[(iy + 1) * width + ix], mask[(iy + 1) * width + ix + 1], fx);
                return Mathf.Lerp(bottom, top, fy);
            }
            var points = new List<Vector3>();
            float half = width * layout.Pixel / 2, tall = (rows - Pad * 2) * layout.Pixel;
            float step = spacing * .86f;
            for (float y = spacing * .3f; y < tall; y += step)
                for (float x = -half; x < half; x += step)
                {
                    float jx = x + ((float)random.NextDouble() - .5f) * step * .5f;
                    float jy = y + ((float)random.NextDouble() - .5f) * step * .5f;
                    if (Sample(jx, jy) < Iso)
                        continue;
                    bool deep = Sample(jx + spacing, jy) >= Iso && Sample(jx - spacing, jy) >= Iso && Sample(jx, jy + spacing) >= Iso &&
                        Sample(jx, jy - spacing) >= Iso;
                    points.Add(new Vector3(jx + offset, jy, deep ? 1 : 0));
                }
            return points;
        }

        // ---------- Mask ----------
        private static Layout Measure(string text, string[] names, float height, float tracking, int size = Size)
        {
            Font font = FontOf(names);
            font.RequestCharactersInTexture(text, size, FontStyle.Normal);
            var layout = new Layout
            {
                Size = size,
                Key = $"{string.Join("|", names ?? Poster)}:{text}",
                Glyphs = new CharacterInfo[text.Length],
                MinY = int.MaxValue,
                MaxY = int.MinValue,
                Tracking = Mathf.RoundToInt(tracking * size)
            };
            for (int i = 0; i < text.Length; i++)
            {
                font.GetCharacterInfo(text[i], out layout.Glyphs[i], size, FontStyle.Normal);
                if (!char.IsWhiteSpace(text[i]))
                {
                    layout.MinY = Mathf.Min(layout.MinY, layout.Glyphs[i].minY);
                    layout.MaxY = Mathf.Max(layout.MaxY, layout.Glyphs[i].maxY);
                }
                layout.Width += layout.Glyphs[i].advance + (i > 0 ? layout.Tracking : 0);
            }
            layout.Pixel = height / Mathf.Max(1, layout.MaxY - layout.MinY);
            layout.Atlas = Readable(font.material.mainTexture, out layout.AtlasWidth, out layout.AtlasHeight, out layout.Red);
            return layout;
        }

        // The coverage of glyph `index`, one float per pixel, copied out of the font's texture. The mask spans the
        // glyph's advance and the word's whole height, so letters drawn one by one share the baseline.
        private static float[] Rasterize(Layout layout, int index, out int width, out int height)
        {
            CharacterInfo glyph = layout.Glyphs[index];
            width = glyph.advance + Pad * 2;
            height = layout.MaxY - layout.MinY + Pad * 2;
            var mask = new float[width * height];
            int glyphWidth = glyph.maxX - glyph.minX, glyphHeight = glyph.maxY - glyph.minY;
            for (int gy = 0; gy < glyphHeight; gy++)
                for (int gx = 0; gx < glyphWidth; gx++)
                {
                    float u = (gx + .5f) / glyphWidth, v = (gy + .5f) / glyphHeight;
                    Vector2 uv = Vector2.Lerp(Vector2.Lerp(glyph.uvBottomLeft, glyph.uvBottomRight, u),
                        Vector2.Lerp(glyph.uvTopLeft, glyph.uvTopRight, u), v);
                    int ax = Mathf.Clamp((int)(uv.x * layout.AtlasWidth), 0, layout.AtlasWidth - 1);
                    int ay = Mathf.Clamp((int)(uv.y * layout.AtlasHeight), 0, layout.AtlasHeight - 1);
                    Color32 texel = layout.Atlas[ay * layout.AtlasWidth + ax];
                    int mx = Pad + glyph.minX + gx, my = Pad + glyph.minY - layout.MinY + gy;
                    if (mx >= 0 && mx < width && my >= 0 && my < height)
                        mask[my * width + mx] = Mathf.Max(mask[my * width + mx], (layout.Red ? texel.r : texel.a) / 255f);
                }
            return mask;
        }

        // The font texture lives on the GPU: copy it back. `red` says the coverage came back in the red channel.
        private static Color32[] Readable(Texture texture, out int width, out int height, out bool red)
        {
            width = texture.width;
            height = texture.height;
            RenderTexture target = RenderTexture.GetTemporary(width, height, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.Linear);
            Graphics.Blit(texture, target);
            RenderTexture previous = RenderTexture.active;
            RenderTexture.active = target;
            var copy = new Texture2D(width, height, TextureFormat.RGBA32, false, true);
            copy.ReadPixels(new Rect(0, 0, width, height), 0, 0, false);
            copy.Apply(false);
            RenderTexture.active = previous;
            RenderTexture.ReleaseTemporary(target);
            Color32[] pixels = copy.GetPixels32();
            Object.Destroy(copy);
            // An alpha texture may come back as alpha or as red depending on the graphics API.
            int clear = 0;
            foreach (Color32 pixel in pixels)
                if (pixel.a < 250)
                    clear++;
            red = clear < pixels.Length / 100;
            return pixels;
        }

        // ---------- Mesh ----------
        private sealed class Builder
        {
            public readonly List<Vector3> Vertices = new();
            public readonly List<Vector3> Normals = new();
            public readonly List<Vector2> Uvs = new();
            public readonly List<int>[] Triangles = { new(), new() };
            public float Pixel, Depth, Middle;

            private Vector3 Point(Vector2 p, float z) => new((p.x - Middle) * Pixel, (p.y - Pad) * Pixel, z);

            // A triangle facing `normal`, with flat shading.
            private void Triangle(Vector3 a, Vector3 b, Vector3 c, Vector3 normal, int submesh, bool wall)
            {
                if (Vector3.Dot(Vector3.Cross(b - a, c - a), normal) < 0)
                    (b, c) = (c, b);
                List<int> list = Triangles[submesh];
                foreach (Vector3 vertex in new[] { a, b, c })
                {
                    list.Add(Vertices.Count);
                    Vertices.Add(vertex);
                    Normals.Add(normal);
                    Uvs.Add(wall ? new Vector2(vertex.x + vertex.y, vertex.z) : new Vector2(vertex.x, vertex.y));
                }
            }

            // A convex polygon, counterclockwise, on the face and on the back.
            public void Cap(List<Vector2> polygon)
            {
                for (int k = 1; k + 1 < polygon.Count; k++)
                {
                    Triangle(Point(polygon[0], 0), Point(polygon[k], 0), Point(polygon[k + 1], 0), Vector3.back, 0, false);
                    Triangle(Point(polygon[0], Depth), Point(polygon[k], Depth), Point(polygon[k + 1], Depth), Vector3.forward, 0, false);
                }
            }

            // A side wall along a contour segment of a counterclockwise polygon, facing out of it.
            public void Wall(Vector2 p, Vector2 q)
            {
                Vector2 along = q - p;
                if (along.sqrMagnitude < 1e-8f)
                    return;
                Vector3 normal = new Vector3(along.y, -along.x, 0).normalized;
                Vector3 a = Point(p, 0), b = Point(q, 0), c = Point(q, Depth), d = Point(p, Depth);
                Triangle(a, b, c, normal, 1, true);
                Triangle(a, c, d, normal, 1, true);
            }
        }

        private static Mesh Extrude(float[] mask, int width, int height, float pixel, float depth)
        {
            var builder = new Builder { Pixel = pixel, Depth = depth, Middle = (width - 1) / 2f };
            var values = new float[4];
            var corners = new Vector2[4];
            var inside = new bool[4];
            var polygon = new List<Vector2>(8);
            var crossing = new List<bool>(8);

            Vector2 Cross(int a, int b) =>
                Vector2.Lerp(corners[a], corners[b], Mathf.Clamp01((Iso - values[a]) / (values[b] - values[a])));

            void Emit()
            {
                builder.Cap(polygon);
                for (int k = 0; k < polygon.Count; k++)
                {
                    int next = (k + 1) % polygon.Count;
                    if (crossing[k] && crossing[next])
                        builder.Wall(polygon[k], polygon[next]);
                }
                polygon.Clear();
                crossing.Clear();
            }

            void Add(Vector2 point, bool cut)
            {
                polygon.Add(point);
                crossing.Add(cut);
            }

            for (int y = 0; y < height - 1; y++)
            {
                int run = -1;
                for (int x = 0; x < width; x++)
                {
                    int count = 0;
                    if (x < width - 1)
                    {
                        values[0] = mask[y * width + x];
                        values[1] = mask[y * width + x + 1];
                        values[2] = mask[(y + 1) * width + x + 1];
                        values[3] = mask[(y + 1) * width + x];
                        for (int k = 0; k < 4; k++)
                            if (inside[k] = values[k] >= Iso)
                                count++;
                    }
                    // Whole cells in a row merge into one quad.
                    if (count == 4)
                    {
                        if (run < 0)
                            run = x;
                        continue;
                    }
                    if (run >= 0)
                    {
                        Add(new Vector2(run, y), false);
                        Add(new Vector2(x, y), false);
                        Add(new Vector2(x, y + 1), false);
                        Add(new Vector2(run, y + 1), false);
                        Emit();
                        run = -1;
                    }
                    if (count == 0)
                        continue;
                    corners[0] = new Vector2(x, y);
                    corners[1] = new Vector2(x + 1, y);
                    corners[2] = new Vector2(x + 1, y + 1);
                    corners[3] = new Vector2(x, y + 1);
                    bool saddle = count == 2 && inside[0] == inside[2];
                    if (saddle && (values[0] + values[1] + values[2] + values[3]) / 4 < Iso)
                    {
                        // Two opposite corners that do not touch: a small triangle at each.
                        for (int k = 0; k < 4; k++)
                            if (inside[k])
                            {
                                Add(Cross((k + 3) % 4, k), true);
                                Add(corners[k], false);
                                Add(Cross(k, (k + 1) % 4), true);
                                Emit();
                            }
                        continue;
                    }
                    // Walk the cell's border counterclockwise: the corners inside and the points where the border crosses.
                    for (int k = 0; k < 4; k++)
                    {
                        int next = (k + 1) % 4;
                        if (inside[k])
                            Add(corners[k], false);
                        if (inside[k] != inside[next])
                            Add(Cross(k, next), true);
                    }
                    Emit();
                }
            }

            var mesh = new Mesh { indexFormat = IndexFormat.UInt32, subMeshCount = 2 };
            mesh.SetVertices(builder.Vertices);
            mesh.SetNormals(builder.Normals);
            mesh.SetUVs(0, builder.Uvs);
            mesh.SetTriangles(builder.Triangles[0], 0);
            mesh.SetTriangles(builder.Triangles[1], 1);
            mesh.RecalculateBounds();
            mesh.RecalculateTangents();
            return mesh;
        }
    }
}
