using System;
using System.Collections.Generic;
using UnityEngine;

namespace GangFight
{
    internal enum Expression { Normal, Blink, Angry, Hurt, Knockout, Happy, Scared }

    // Procedural textures: luchador masks with expressions, surfaces, signs and particle sprites.
    internal static class TextureKit
    {
        private static readonly Color Ink = new(.05f, .04f, .07f);
        private static readonly Color Mouth = new(.24f, .04f, .07f);
        private static readonly Color Tongue = new(.94f, .42f, .52f);
        private static readonly Dictionary<string, Texture2D> cache = new();

        private static Texture2D Make(int width, int height, Color[] pixels, bool mipmaps = true,
            TextureWrapMode wrap = TextureWrapMode.Repeat, string name = "Textura")
        {
            var texture = new Texture2D(width, height, TextureFormat.RGBA32, mipmaps, false)
            {
                name = name,
                wrapMode = wrap,
                filterMode = FilterMode.Trilinear,
                anisoLevel = 8
            };
            texture.SetPixels(pixels);
            texture.Apply(mipmaps, true);
            return texture;
        }

        private static Texture2D Cached(string key, Func<Texture2D> build)
        {
            if (cache.TryGetValue(key, out Texture2D texture) && texture)
                return texture;
            texture = build();
            cache[key] = texture;
            return texture;
        }

        // ---------- Noise ----------
        private static float Hash(int x, int y, int seed)
        {
            unchecked
            {
                uint h = (uint)(x * 374761393 + y * 668265263 + seed * 982451653);
                h = (h ^ (h >> 13)) * 1274126177;
                h ^= h >> 16;
                return (h & 0xFFFFFF) / (float)0xFFFFFF;
            }
        }

        public static float Noise(float x, float y, int seed = 0)
        {
            int ix = Mathf.FloorToInt(x), iy = Mathf.FloorToInt(y);
            float fx = x - ix, fy = y - iy;
            float ux = fx * fx * (3 - 2 * fx), uy = fy * fy * (3 - 2 * fy);
            float a = Hash(ix, iy, seed), b = Hash(ix + 1, iy, seed), c = Hash(ix, iy + 1, seed), d = Hash(ix + 1, iy + 1, seed);
            return Mathf.Lerp(Mathf.Lerp(a, b, ux), Mathf.Lerp(c, d, ux), uy);
        }

        // Tileable value noise over a period (in noise cells).
        private static float TileNoise(float x, float y, int period, int seed)
        {
            int ix = Mathf.FloorToInt(x), iy = Mathf.FloorToInt(y);
            float fx = x - ix, fy = y - iy;
            float ux = fx * fx * (3 - 2 * fx), uy = fy * fy * (3 - 2 * fy);
            int x0 = Mod(ix, period), x1 = Mod(ix + 1, period), y0 = Mod(iy, period), y1 = Mod(iy + 1, period);
            float a = Hash(x0, y0, seed), b = Hash(x1, y0, seed), c = Hash(x0, y1, seed), d = Hash(x1, y1, seed);
            return Mathf.Lerp(Mathf.Lerp(a, b, ux), Mathf.Lerp(c, d, ux), uy);
        }

        private static float TileFbm(float u, float v, int period, int seed, int octaves = 4)
        {
            float sum = 0, amplitude = .5f, total = 0;
            for (int o = 0; o < octaves; o++)
            {
                int p = period << o;
                sum += TileNoise(u * p, v * p, p, seed + o * 31) * amplitude;
                total += amplitude;
                amplitude *= .5f;
            }
            return sum / total;
        }

        private static int Mod(int a, int m) => (a % m + m) % m;

        // ---------- Signed distance helpers (in the caller's units) ----------
        private static float Circle(Vector2 p, Vector2 c, float r) => (p - c).magnitude - r;

        private static float Ellipse(Vector2 p, Vector2 c, Vector2 radii, float angle = 0)
        {
            Vector2 d = Rotate(p - c, -angle);
            float k = new Vector2(d.x / radii.x, d.y / radii.y).magnitude;
            return (k - 1) * Mathf.Min(radii.x, radii.y);
        }

        private static float Segment(Vector2 p, Vector2 a, Vector2 b, float r)
        {
            Vector2 pa = p - a, ba = b - a;
            float h = Mathf.Clamp01(Vector2.Dot(pa, ba) / Mathf.Max(1e-6f, ba.sqrMagnitude));
            return (pa - ba * h).magnitude - r;
        }

        private static float Polyline(Vector2 p, Vector2[] points, float r)
        {
            float d = float.MaxValue;
            for (int i = 0; i < points.Length - 1; i++)
                d = Mathf.Min(d, Segment(p, points[i], points[i + 1], r));
            return d;
        }

        private static float StarShape(Vector2 p, Vector2 c, float r, float inner, int points = 5, float rotation = 0)
        {
            Vector2 d = Rotate(p - c, -rotation);
            float angle = Mathf.Atan2(d.x, d.y);
            float sector = 2 * Mathf.PI / points;
            float a = Mathf.Repeat(angle + sector / 2, sector) - sector / 2;
            float t = Mathf.Abs(a) / (sector / 2);
            float edge = Mathf.Lerp(r, r * inner, Mathf.Pow(t, .8f));
            return d.magnitude - edge;
        }

        private static float Heart(Vector2 p, Vector2 c, float size)
        {
            Vector2 q = (p - c) / size;
            q.y -= .25f;
            float a = Circle(new Vector2(Mathf.Abs(q.x), q.y), new Vector2(.28f, .18f), .3f);
            float b = Segment(new Vector2(Mathf.Abs(q.x), q.y), new Vector2(.22f, .05f), new Vector2(0, -.62f), .2f);
            return Mathf.Min(a, b) * size;
        }

        private static Vector2 Rotate(Vector2 v, float angle)
        {
            float c = Mathf.Cos(angle), s = Mathf.Sin(angle);
            return new Vector2(c * v.x - s * v.y, s * v.x + c * v.y);
        }

        private static float Coverage(float distance, float pixel) => Mathf.Clamp01(.5f - distance / pixel);

        // Shared shapes for the surface recipes.
        internal static float StarDistance(Vector2 p, float radius, float inner, int points = 5) =>
            StarShape(p, Vector2.zero, radius, inner, points);

        internal static float CircleDistance(Vector2 p, Vector2 center, float radius) => Circle(p, center, radius);

        // Text coverage that recipes can sample from worker threads once it is built.
        internal sealed class Stamp
        {
            public int Width, Height;
            public float[] Alpha;

            public float Sample(float u, float v, Rect area)
            {
                float x = (u - area.x) / area.width, y = (v - area.y) / area.height;
                if (x < 0 || y < 0 || x >= 1 || y >= 1)
                    return 0;
                return TextureKit.Sample((Width, Height, Alpha), x, y);
            }
        }

        internal static Stamp TextStamp(string text, int scale, int padding)
        {
            var mask = TextMask(text, scale, padding);
            return new Stamp { Width = mask.width, Height = mask.height, Alpha = mask.alpha };
        }

        // ---------- Masks ----------
        private sealed class FaceCanvas
        {
            public readonly int Width, Height;
            public readonly Color[] Pixels;
            public readonly float Pixel;

            public FaceCanvas(int width, int height)
            {
                Width = width;
                Height = height;
                Pixels = new Color[width * height];
                Pixel = 2 * Mathf.PI / width;
            }

            public FaceCanvas(FaceCanvas source)
            {
                Width = source.Width;
                Height = source.Height;
                Pixel = source.Pixel;
                Pixels = (Color[])source.Pixels.Clone();
            }

            // Face coordinates: x is arc length around the head at that latitude, y is latitude.
            public Vector2 Face(int px, int py, out float latitude)
            {
                float u = (px + .5f) / Width, v = (py + .5f) / Height;
                float phi = (u - .5f) * 2 * Mathf.PI;
                latitude = (v - .5f) * Mathf.PI;
                return new Vector2(phi * Mathf.Cos(latitude), latitude);
            }

            public void Fill(Func<Vector2, float> shape, Color color, Rect area)
            {
                // Face x is arc length, so widen the longitude range where the latitude circle is shorter.
                float widest = Mathf.Max(Mathf.Abs(area.yMin), Mathf.Abs(area.yMax));
                if (area.yMin < 0 && area.yMax > 0)
                    widest = Mathf.Max(widest, 0);
                float shortest = Mathf.Cos(Mathf.Min(widest, 1.45f));
                int x0 = widest > 1.4f ? 0 : Mathf.Max(0, Mathf.FloorToInt((area.xMin / shortest / (2 * Mathf.PI) + .5f) * Width) - 2);
                int x1 = widest > 1.4f ? Width - 1 : Mathf.Min(Width - 1, Mathf.CeilToInt((area.xMax / shortest / (2 * Mathf.PI) + .5f) * Width) + 2);
                int y0 = Mathf.Max(0, Mathf.FloorToInt((area.yMin / Mathf.PI + .5f) * Height) - 2);
                int y1 = Mathf.Min(Height - 1, Mathf.CeilToInt((area.yMax / Mathf.PI + .5f) * Height) + 2);
                for (int y = y0; y <= y1; y++)
                    for (int x = x0; x <= x1; x++)
                    {
                        Vector2 p = Face(x, y, out _);
                        float a = Coverage(shape(p), Pixel) * color.a;
                        if (a <= 0)
                            continue;
                        int index = y * Width + x;
                        Pixels[index] = Color.Lerp(Pixels[index], new Color(color.r, color.g, color.b, 1), a);
                    }
            }
        }

        private static readonly Rect FaceArea = new(-1.2f, -.9f, 2.4f, 1.9f);

        public static Texture2D[] MaskSet(int style, Color mask, Color trim, Color accent, Color skin)
        {
            const int width = 512, height = 256;
            var canvas = new FaceCanvas(width, height);
            Color shade = Color.Lerp(mask, Color.black, .18f);
            for (int y = 0; y < height; y++)
                for (int x = 0; x < width; x++)
                {
                    Vector2 p = canvas.Face(x, y, out float latitude);
                    float u = (float)x / width, v = (float)y / height;
                    float weave = TileFbm(u * 4, v * 2, 8, 11, 3) * .06f - .03f;
                    Color c = mask * (1 + weave);
                    // Subtle seam shading toward the neck.
                    c = Color.Lerp(c, shade, Mathf.Clamp01((-latitude - .9f) * 2));
                    canvas.Pixels[y * width + x] = new Color(c.r, c.g, c.b, 1);
                }

            // Crest stripe over the top and down the back.
            canvas.Fill(p => Mathf.Abs(p.x) - .11f + Mathf.Max(0, .5f - p.y) * 10, trim, new Rect(-.4f, .3f, .8f, 1.4f));
            Color laces = Color.Lerp(trim, Color.white, .5f);
            // Laces at the back of the head (x near ±π·cos(latitude)).
            for (int side = -1; side <= 1; side += 2)
            {
                int s = side;
                canvas.Fill(p =>
                {
                    float back = Mathf.PI * Mathf.Cos(p.y);
                    float x = p.x - s * back;
                    float slit = Mathf.Abs(x) - .035f;
                    float stripes = Mathf.Abs(Mathf.Repeat(x * 1.1f + p.y * 1.4f, .16f) - .08f) - .016f;
                    float cross = Mathf.Abs(Mathf.Repeat(-x * 1.1f + p.y * 1.4f, .16f) - .08f) - .016f;
                    float region = Mathf.Max(Mathf.Abs(x) - .16f, Mathf.Abs(p.y + .1f) - .45f);
                    return Mathf.Max(Mathf.Min(slit, Mathf.Min(stripes, cross)), region);
                }, laces, new Rect(s > 0 ? 2.3f : -3.2f, -.6f, .9f, 1));
            }

            switch (style % 4)
            {
                case 0: // Flames rising from the eyes.
                    for (int side = -1; side <= 1; side += 2)
                        for (int tongue = 0; tongue < 3; tongue++)
                        {
                            int s = side, t = tongue;
                            Vector2 c = new(s * (.22f + t * .13f), .43f + (t == 1 ? .09f : 0));
                            canvas.Fill(p => Ellipse(p, c, new Vector2(.07f, .2f + (t == 1 ? .06f : 0)), -s * (.25f + t * .2f)),
                                trim, new Rect(c.x - .3f, c.y - .3f, .6f, .6f));
                            canvas.Fill(p => Ellipse(p, c + new Vector2(0, -.03f), new Vector2(.035f, .11f), -s * (.25f + t * .2f)),
                                accent, new Rect(c.x - .3f, c.y - .3f, .6f, .6f));
                        }
                    break;
                case 1: // Forehead star and cheek bands.
                    canvas.Fill(p => StarShape(p, new Vector2(0, .52f), .2f, .45f), trim, new Rect(-.3f, .25f, .6f, .55f));
                    canvas.Fill(p => StarShape(p, new Vector2(0, .52f), .1f, .45f), accent, new Rect(-.3f, .25f, .6f, .55f));
                    for (int side = -1; side <= 1; side += 2)
                    {
                        int s = side;
                        canvas.Fill(p => Mathf.Max(Mathf.Abs(p.x - s * .74f) - .06f, Mathf.Abs(p.y + .05f) - .5f), trim,
                            new Rect(s * .74f - .2f, -.6f, .4f, 1.1f));
                    }
                    break;
                case 2: // Lightning bolt and chin zigzag.
                    var bolt = new[] { new Vector2(.06f, .95f), new Vector2(-.07f, .62f), new Vector2(.06f, .55f), new Vector2(-.05f, .3f) };
                    canvas.Fill(p => Polyline(p, bolt, .055f), trim, new Rect(-.3f, .2f, .6f, .9f));
                    canvas.Fill(p => Polyline(p, bolt, .022f), accent, new Rect(-.3f, .2f, .6f, .9f));
                    canvas.Fill(p =>
                    {
                        float zig = Mathf.Abs(Mathf.Repeat(p.x * 3.2f, 1) - .5f) * .12f;
                        return Mathf.Max(Mathf.Abs(p.y + .62f - zig) - .04f, Mathf.Abs(p.x) - .75f);
                    }, trim, new Rect(-.8f, -.8f, 1.6f, .4f));
                    break;
                default: // Sugar-skull flowers around the eyes and a chin heart.
                    for (int side = -1; side <= 1; side += 2)
                        for (int petal = 0; petal < 9; petal++)
                        {
                            float a = petal / 9f * 2 * Mathf.PI;
                            Vector2 c = new Vector2(side * .34f, .1f) + new Vector2(Mathf.Cos(a) * .3f, Mathf.Sin(a) * .25f);
                            canvas.Fill(p => Circle(p, c, .055f), petal % 2 == 0 ? trim : accent, new Rect(c.x - .1f, c.y - .1f, .2f, .2f));
                        }
                    canvas.Fill(p => Heart(p, new Vector2(0, -.6f), .14f), trim, new Rect(-.3f, -.85f, .6f, .5f));
                    for (int dot = 0; dot < 5; dot++)
                    {
                        Vector2 c = new((dot - 2) * .12f, .55f + (dot % 2) * .06f);
                        canvas.Fill(p => Circle(p, c, .035f), accent, new Rect(c.x - .1f, c.y - .1f, .2f, .2f));
                    }
                    break;
            }

            // Eye and mouth openings with thick outlines.
            for (int side = -1; side <= 1; side += 2)
            {
                Vector2 eye = new(side * .34f, .1f);
                float tilt = side * .2f;
                canvas.Fill(p => Ellipse(p, eye, new Vector2(.25f, .2f), tilt), trim, FaceArea);
                canvas.Fill(p => Ellipse(p, eye, new Vector2(.205f, .158f), tilt), Color.white, FaceArea);
            }
            canvas.Fill(p => Ellipse(p, new Vector2(0, -.34f), new Vector2(.25f, .14f)), trim, FaceArea);
            canvas.Fill(p => Ellipse(p, new Vector2(0, -.34f), new Vector2(.205f, .1f)), skin, FaceArea);

            var result = new Texture2D[Enum.GetValues(typeof(Expression)).Length];
            foreach (Expression expression in Enum.GetValues(typeof(Expression)))
            {
                var face = new FaceCanvas(canvas);
                DrawExpression(face, expression, skin);
                Texture2D texture = Make(width, height, face.Pixels, true, TextureWrapMode.Clamp, $"Máscara {expression}");
                texture.wrapModeU = TextureWrapMode.Repeat;
                result[(int)expression] = texture;
            }
            return result;
        }

        private static void DrawExpression(FaceCanvas face, Expression expression, Color skin)
        {
            for (int side = -1; side <= 1; side += 2)
            {
                int s = side;
                Vector2 eye = new(side * .34f, .1f);
                float tilt = side * .2f;
                Func<Vector2, float> opening = p => Ellipse(p, eye, new Vector2(.205f, .158f), tilt);
                switch (expression)
                {
                    case Expression.Normal:
                    case Expression.Angry:
                    case Expression.Scared:
                    {
                        float pupil = expression == Expression.Scared ? .045f : expression == Expression.Angry ? .075f : .09f;
                        Vector2 look = eye + new Vector2(-s * .03f, -.01f);
                        face.Fill(p => Mathf.Max(Circle(p, look, pupil), opening(p)), Ink, FaceArea);
                        face.Fill(p => Circle(p, look + new Vector2(.03f, .035f), pupil * .32f), Color.white, FaceArea);
                        if (expression == Expression.Angry)
                        {
                            // Lowered lids and fierce brows.
                            face.Fill(p => Mathf.Max(opening(p), -(p.y - (eye.y + .07f - (p.x - eye.x) * s * .45f))), skin, FaceArea);
                            face.Fill(p => Segment(p, new Vector2(s * .13f, .25f), new Vector2(s * .55f, .37f), .05f), Ink, FaceArea);
                        }
                        if (expression == Expression.Scared)
                        {
                            var brow = new[] { new Vector2(s * .14f, .36f), new Vector2(s * .3f, .43f), new Vector2(s * .5f, .4f) };
                            face.Fill(p => Polyline(p, brow, .035f), Ink, FaceArea);
                        }
                        break;
                    }
                    case Expression.Blink:
                    case Expression.Happy:
                    {
                        face.Fill(opening, skin, FaceArea);
                        float bend = expression == Expression.Happy ? .09f : -.04f;
                        var lid = new[]
                        {
                            eye + new Vector2(-.17f, 0), eye + new Vector2(-.08f, bend), eye + new Vector2(0, bend * 1.3f),
                            eye + new Vector2(.08f, bend), eye + new Vector2(.17f, 0)
                        };
                        face.Fill(p => Polyline(p, lid, .033f), Ink, FaceArea);
                        break;
                    }
                    case Expression.Hurt:
                    {
                        face.Fill(opening, skin, FaceArea);
                        var squeeze = new[] { eye + new Vector2(-s * .13f, .09f), eye + new Vector2(s * .1f, 0), eye + new Vector2(-s * .13f, -.09f) };
                        face.Fill(p => Polyline(p, squeeze, .036f), Ink, FaceArea);
                        break;
                    }
                    case Expression.Knockout:
                        face.Fill(p => Mathf.Min(Segment(p, eye + new Vector2(-.12f, -.1f), eye + new Vector2(.12f, .1f), .035f),
                            Segment(p, eye + new Vector2(-.12f, .1f), eye + new Vector2(.12f, -.1f), .035f)), Ink, FaceArea);
                        break;
                }
            }

            Vector2 mouth = new(0, -.34f);
            Func<Vector2, float> lips = p => Ellipse(p, mouth, new Vector2(.205f, .1f));
            switch (expression)
            {
                case Expression.Normal:
                case Expression.Blink:
                {
                    // Confident grin: a crescent cut from the lower half with a row of teeth on top.
                    Func<Vector2, float> grin = p => Mathf.Max(Ellipse(p, mouth + new Vector2(0, -.005f), new Vector2(.17f, .075f)),
                        -Ellipse(p, mouth + new Vector2(0, .06f), new Vector2(.2f, .07f)));
                    face.Fill(grin, Mouth, FaceArea);
                    face.Fill(p => Mathf.Max(grin(p), -(p.y - (mouth.y - .028f))), Color.white, FaceArea);
                    break;
                }
                case Expression.Angry:
                    face.Fill(p => Ellipse(p, mouth, new Vector2(.17f, .065f)), Color.white, FaceArea);
                    face.Fill(p => Mathf.Max(Ellipse(p, mouth, new Vector2(.17f, .065f)),
                        Mathf.Min(Mathf.Abs(p.y - mouth.y) - .008f, Mathf.Abs(Mathf.Repeat(p.x + .02f, .07f) - .035f) - .007f)), Ink, FaceArea);
                    face.Fill(p => Mathf.Abs(Ellipse(p, mouth, new Vector2(.17f, .065f))) - .012f, Ink, FaceArea);
                    break;
                case Expression.Hurt:
                case Expression.Scared:
                    face.Fill(p => Ellipse(p, mouth + new Vector2(0, -.01f), new Vector2(.07f, .075f)), Mouth, FaceArea);
                    break;
                case Expression.Knockout:
                    face.Fill(p => Ellipse(p, mouth, new Vector2(.17f, .06f)), Mouth, FaceArea);
                    face.Fill(p => Ellipse(p, mouth + new Vector2(.05f, -.07f), new Vector2(.065f, .085f)), Tongue, FaceArea);
                    break;
                case Expression.Happy:
                    face.Fill(p => Mathf.Max(lips(p), p.y - (mouth.y + .05f)), Mouth, FaceArea);
                    face.Fill(p => Mathf.Max(Mathf.Max(lips(p), p.y - (mouth.y + .05f)), -(p.y - (mouth.y + .015f))), Color.white, FaceArea);
                    face.Fill(p => Mathf.Max(Ellipse(p, mouth + new Vector2(0, -.08f), new Vector2(.09f, .05f)), lips(p)), Tongue, FaceArea);
                    break;
            }
        }

        // ---------- Surfaces ----------
        public static Texture2D Court(Color mat, Color line, Color accent, int seed = 3) => Cached($"court-{mat}-{line}", () =>
        {
            const int size = 1024;
            var pixels = new Color[size * size];
            for (int y = 0; y < size; y++)
                for (int x = 0; x < size; x++)
                {
                    float u = (x + .5f) / size, v = (y + .5f) / size;
                    float grain = TileFbm(u, v, 16, seed, 4);
                    Color c = mat * (.92f + grain * .16f);
                    Vector2 p = new(u - .5f, v - .5f);
                    float px = 1f / size;
                    // Tile seams of the rubber mat.
                    float seam = Mathf.Min(Mathf.Abs(Mathf.Repeat(u * 6, 1) - .5f), Mathf.Abs(Mathf.Repeat(v * 6, 1) - .5f)) / 6;
                    c = Color.Lerp(c, c * .82f, Coverage(seam - px * .9f, px));
                    float border = Mathf.Abs(Mathf.Max(Mathf.Abs(p.x), Mathf.Abs(p.y)) - .43f) - .006f;
                    float circle = Mathf.Abs(p.magnitude - .14f) - .005f;
                    float middle = Mathf.Max(Mathf.Abs(p.x) - .004f, Mathf.Abs(p.y) - .43f);
                    float lines = Mathf.Min(border, Mathf.Min(circle, middle));
                    c = Color.Lerp(c, line, Coverage(lines, px) * .92f);
                    float star = StarShape(p, Vector2.zero, .085f, .45f);
                    c = Color.Lerp(c, accent, Coverage(star, px));
                    pixels[y * size + x] = new Color(c.r, c.g, c.b, 1);
                }
            return Make(size, size, pixels, true, TextureWrapMode.Clamp, "Cancha");
        });

        public static Texture2D Stripes(Color a, Color b, int count = 8) => Cached($"stripes-{a}-{b}-{count}", () =>
        {
            const int size = 256;
            var pixels = new Color[size * size];
            for (int y = 0; y < size; y++)
                for (int x = 0; x < size; x++)
                {
                    float t = Mathf.Repeat((x + y) / (float)size * count, 1);
                    float edge = Mathf.Abs(t - .5f) - .25f;
                    float mix = Mathf.Clamp01(.5f - edge * size / count * 1.2f);
                    float grain = TileFbm((float)x / size, (float)y / size, 8, 5, 3) * .1f;
                    Color c = Color.Lerp(b, a, mix) * (.95f + grain);
                    pixels[y * size + x] = new Color(c.r, c.g, c.b, 1);
                }
            return Make(size, size, pixels, true, TextureWrapMode.Repeat, "Franjas");
        });

        public static Texture2D Wood(Color light, Color dark, int planks = 5, int seed = 7) => Cached($"wood-{light}-{dark}-{planks}-{seed}", () =>
        {
            const int size = 512;
            var pixels = new Color[size * size];
            for (int y = 0; y < size; y++)
                for (int x = 0; x < size; x++)
                {
                    float u = (x + .5f) / size, v = (y + .5f) / size;
                    float plank = v * planks;
                    int index = Mathf.FloorToInt(plank);
                    float local = plank - index;
                    float offset = Hash(index, 0, seed);
                    float grain = TileFbm(Mathf.Repeat(u + offset, 1) * 1, v * 8, 4, seed + index, 4);
                    float rings = Mathf.Sin((grain * 9 + u * 3) * Mathf.PI) * .5f + .5f;
                    Color c = Color.Lerp(dark, light, .55f + rings * .3f + (Hash(index, 1, seed) - .5f) * .25f);
                    float gap = Mathf.Min(local, 1 - local) * size / planks;
                    c = Color.Lerp(c * .35f, c, Mathf.Clamp01(gap / 2.2f));
                    float joint = Mathf.Abs(Mathf.Repeat(u + offset * .5f, .5f) - .25f) * size;
                    if (joint < 1.6f)
                        c *= .55f;
                    pixels[y * size + x] = new Color(c.r, c.g, c.b, 1);
                }
            return Make(size, size, pixels, true, TextureWrapMode.Repeat, "Madera");
        });

        public static Texture2D Concrete(Color tone, int seed = 13) => Cached($"concrete-{tone}-{seed}", () =>
        {
            const int size = 512;
            var pixels = new Color[size * size];
            for (int y = 0; y < size; y++)
                for (int x = 0; x < size; x++)
                {
                    float u = (x + .5f) / size, v = (y + .5f) / size;
                    float n = TileFbm(u, v, 6, seed, 5);
                    float stain = Mathf.Clamp01((TileFbm(u, v, 3, seed + 9, 3) - .55f) * 4);
                    Color c = tone * (.82f + n * .3f);
                    c = Color.Lerp(c, c * .7f, stain * .6f);
                    float tile = Mathf.Min(Mathf.Abs(Mathf.Repeat(u * 4, 1) - .5f), Mathf.Abs(Mathf.Repeat(v * 4, 1) - .5f));
                    if (tile < .006f)
                        c *= .8f;
                    pixels[y * size + x] = new Color(c.r, c.g, c.b, 1);
                }
            return Make(size, size, pixels, true, TextureWrapMode.Repeat, "Concreto");
        });

        public static Texture2D Canvas(Color tone, string logo, Color logoColor) => Cached($"canvas-{tone}-{logo}", () =>
        {
            const int size = 1024;
            var pixels = new Color[size * size];
            for (int y = 0; y < size; y++)
                for (int x = 0; x < size; x++)
                {
                    float u = (x + .5f) / size, v = (y + .5f) / size;
                    float weave = (Mathf.Sin(x * .9f) * Mathf.Sin(y * .9f)) * .015f;
                    float dirt = TileFbm(u, v, 5, 21, 4);
                    Color c = tone * (.94f + weave + dirt * .08f);
                    float center = (new Vector2(u, v) - new Vector2(.5f, .5f)).magnitude;
                    c = Color.Lerp(c, c * .9f, Mathf.Clamp01((center - .3f) * 3) * .5f);
                    pixels[y * size + x] = new Color(c.r, c.g, c.b, 1);
                }
            var text = TextMask(logo, 10, 3);
            Blit(pixels, size, size, text, new Rect(.18f, .42f, .64f, .16f), logoColor, .85f);
            return Make(size, size, pixels, true, TextureWrapMode.Clamp, "Lona");
        });

        // A building facade: rows of windows, some lit. Returns albedo and the matching emission.
        public static (Texture2D albedo, Texture2D emission) Windows(int seed, Color wall, float litChance) =>
            (Cached($"win-a-{seed}-{wall}-{litChance:F2}", () => WindowLayer(seed, wall, litChance, false)),
             Cached($"win-e-{seed}-{wall}-{litChance:F2}", () => WindowLayer(seed, wall, litChance, true)));

        private static Texture2D WindowLayer(int seed, Color wall, float litChance, bool emission)
        {
            const int width = 256, height = 512;
            var pixels = new Color[width * height];
            int columns = 6, rows = 16;
            Color[] lights = { new(1, .82f, .52f), new(1, .93f, .78f), new(.62f, .78f, 1), new(1, .62f, .4f) };
            for (int y = 0; y < height; y++)
                for (int x = 0; x < width; x++)
                {
                    float u = (x + .5f) / width, v = (y + .5f) / height;
                    int cx = Mathf.FloorToInt(u * columns), cy = Mathf.FloorToInt(v * rows);
                    float lx = u * columns - cx, ly = v * rows - cy;
                    bool window = lx > .18f && lx < .82f && ly > .22f && ly < .8f;
                    float h = Hash(cx, cy, seed);
                    bool lit = window && h < litChance;
                    Color c;
                    if (emission)
                        c = lit ? lights[Mathf.FloorToInt(Hash(cx, cy, seed + 3) * 4) % 4] * (.55f + Hash(cx, cy, seed + 5) * .45f) : Color.black;
                    else if (window)
                        c = lit ? new Color(.9f, .85f, .7f) : new Color(.08f, .1f, .14f) + Color.white * (h * .05f);
                    else
                        c = wall * (.85f + TileFbm(u, v, 4, seed, 3) * .25f);
                    if (window && (Mathf.Abs(lx - .5f) < .012f || Mathf.Abs(ly - .51f) < .012f) && !emission)
                        c *= .5f;
                    pixels[y * width + x] = new Color(c.r, c.g, c.b, 1);
                }
            return Make(width, height, pixels, true, TextureWrapMode.Repeat, emission ? "Ventanas luz" : "Ventanas");
        }

        // Rows of colorful cut-paper flags for bunting meshes; 8 colors across the texture width.
        public static Texture2D PapelPicado() => Cached("papel-picado", () =>
        {
            const int width = 512, height = 64;
            Color[] colors =
            {
                new(.95f, .26f, .45f), new(.99f, .63f, .1f), new(.25f, .74f, .95f), new(.45f, .85f, .3f),
                new(.66f, .37f, .95f), new(1f, .85f, .2f), new(.15f, .82f, .7f), new(.98f, .45f, .25f)
            };
            var pixels = new Color[width * height];
            for (int y = 0; y < height; y++)
                for (int x = 0; x < width; x++)
                {
                    int flag = x * 8 / width;
                    float u = (x * 8f / width) - flag, v = (float)y / height;
                    Vector2 p = new(u - .5f, v - .55f);
                    float holes = Mathf.Min(StarShape(p, Vector2.zero, .16f, .5f, 6),
                        Mathf.Min(Circle(new Vector2(Mathf.Abs(p.x), p.y), new Vector2(.3f, -.25f), .06f),
                            Circle(new Vector2(Mathf.Abs(p.x), p.y), new Vector2(.3f, .25f), .06f)));
                    float alpha = Mathf.Clamp01(holes * 64);
                    Color c = colors[flag];
                    pixels[y * width + x] = new Color(c.r, c.g, c.b, alpha);
                }
            var texture = Make(width, height, pixels, true, TextureWrapMode.Clamp, "Papel picado");
            return texture;
        });

        // A round carved stone: concentric bands with blocks, rays and a central face, for the temple disk.
        public static Texture2D Carving(Color stone, Color groove, Color paint) => Cached($"carving-{stone}-{groove}-{paint}", () =>
        {
            const int size = 1024;
            var pixels = new Color[size * size];
            float px = 2f / size;
            for (int y = 0; y < size; y++)
                for (int x = 0; x < size; x++)
                {
                    var p = new Vector2((x + .5f) / size * 2 - 1, (y + .5f) / size * 2 - 1);
                    float r = p.magnitude, a = Mathf.Atan2(p.y, p.x);
                    float grain = TileFbm((float)x / size, (float)y / size, 8, 41, 4);
                    Color c = stone * (.86f + grain * .25f);
                    float cut = 1;
                    // Concentric grooves.
                    foreach (float ring in new[] { .17f, .3f, .46f, .62f, .78f, .93f })
                        cut = Mathf.Min(cut, Mathf.Abs(r - ring) - .008f);
                    // Radial blocks in the outer bands.
                    float blocks = r > .62f && r < .93f ? Mathf.Abs(Mathf.Repeat(a / (2 * Mathf.PI) * 40, 1) - .5f) * 2 * Mathf.PI * r / 40 - .006f : 1;
                    float teeth = r > .3f && r < .46f ? Mathf.Abs(Mathf.Repeat(a / (2 * Mathf.PI) * 16, 1) - .5f) * 2 * Mathf.PI * r / 16 - .007f : 1;
                    // Eight sun rays between the inner bands.
                    float ray = 1;
                    if (r > .46f && r < .62f)
                    {
                        float sector = Mathf.Repeat(a / (2 * Mathf.PI) * 8, 1) - .5f;
                        float width = (.62f - r) / .16f * .32f;
                        ray = Mathf.Abs(sector) - width;
                    }
                    float face = Mathf.Min(Circle(p, new Vector2(-.06f, .04f), .03f), Mathf.Min(Circle(p, new Vector2(.06f, .04f), .03f),
                        Mathf.Max(Mathf.Abs(p.y + .06f) - .012f, Mathf.Abs(p.x) - .06f)));
                    float groove = Mathf.Min(cut, Mathf.Min(blocks, Mathf.Min(teeth, face)));
                    c = Color.Lerp(c, stone * .5f, Coverage(groove, px) * .75f);
                    c = Color.Lerp(c, paint * (.9f + grain * .2f), Coverage(ray, px) * .85f);
                    if (r < .17f)
                        c = Color.Lerp(c, paint * .95f, .55f);
                    // Weathered edge.
                    c *= 1 - Mathf.Clamp01((r - .95f) * 12) * .35f;
                    pixels[y * size + x] = new Color(c.r, c.g, c.b, 1);
                }
            return Make(size, size, pixels, true, TextureWrapMode.Clamp, "Piedra tallada");
        });

        // ---------- Particles ----------
        public static Texture2D SoftDot() => Cached("dot", () => Sprite(64, (p) => Mathf.Exp(-p.sqrMagnitude * 9)));

        public static Texture2D Sparkle() => Cached("sparkle", () => Sprite(128, p =>
        {
            float star = Mathf.Max(Mathf.Exp(-Mathf.Abs(p.x) * 30) * Mathf.Exp(-Mathf.Abs(p.y) * 3.2f),
                Mathf.Exp(-Mathf.Abs(p.y) * 30) * Mathf.Exp(-Mathf.Abs(p.x) * 3.2f));
            return Mathf.Clamp01(star + Mathf.Exp(-p.sqrMagnitude * 40));
        }));

        public static Texture2D Puff() => Cached("puff", () => Sprite(128, p =>
        {
            float n = TileFbm(p.x * .5f + .5f, p.y * .5f + .5f, 4, 77, 4);
            return Mathf.Clamp01((1 - p.magnitude * (1.05f + n * .5f)) * 2.2f);
        }));

        public static Texture2D Ring() => Cached("ring", () => Sprite(128, p => Mathf.Exp(-Mathf.Pow((p.magnitude - .78f) * 9, 2))));

        private static Texture2D Sprite(int size, Func<Vector2, float> alpha)
        {
            var pixels = new Color[size * size];
            for (int y = 0; y < size; y++)
                for (int x = 0; x < size; x++)
                {
                    var p = new Vector2((x + .5f) / size * 2 - 1, (y + .5f) / size * 2 - 1);
                    pixels[y * size + x] = new Color(1, 1, 1, Mathf.Clamp01(alpha(p)));
                }
            return Make(size, size, pixels, true, TextureWrapMode.Clamp, "Partícula");
        }

        // ---------- Pixel font ----------
        private static readonly Dictionary<char, string[]> Glyphs = new()
        {
            ['A'] = new[] { ".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#" },
            ['B'] = new[] { "####.", "#...#", "#...#", "####.", "#...#", "#...#", "####." },
            ['C'] = new[] { ".###.", "#...#", "#....", "#....", "#....", "#...#", ".###." },
            ['D'] = new[] { "####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####." },
            ['E'] = new[] { "#####", "#....", "#....", "####.", "#....", "#....", "#####" },
            ['F'] = new[] { "#####", "#....", "#....", "####.", "#....", "#....", "#...." },
            ['G'] = new[] { ".###.", "#...#", "#....", "#.###", "#...#", "#...#", ".###." },
            ['H'] = new[] { "#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#" },
            ['I'] = new[] { "#####", "..#..", "..#..", "..#..", "..#..", "..#..", "#####" },
            ['J'] = new[] { "..###", "...#.", "...#.", "...#.", "#..#.", "#..#.", ".##.." },
            ['K'] = new[] { "#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#" },
            ['L'] = new[] { "#....", "#....", "#....", "#....", "#....", "#....", "#####" },
            ['M'] = new[] { "#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#" },
            ['N'] = new[] { "#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#" },
            ['Ñ'] = new[] { ".###.", ".....", "##..#", "#.#.#", "#..##", "#...#", "#...#" },
            ['O'] = new[] { ".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###." },
            ['P'] = new[] { "####.", "#...#", "#...#", "####.", "#....", "#....", "#...." },
            ['Q'] = new[] { ".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#" },
            ['R'] = new[] { "####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#" },
            ['S'] = new[] { ".####", "#....", "#....", ".###.", "....#", "....#", "####." },
            ['T'] = new[] { "#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.." },
            ['U'] = new[] { "#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###." },
            ['V'] = new[] { "#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.." },
            ['W'] = new[] { "#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#" },
            ['X'] = new[] { "#...#", "#...#", ".#.#.", "..#..", ".#.#.", "#...#", "#...#" },
            ['Y'] = new[] { "#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.." },
            ['Z'] = new[] { "#####", "....#", "...#.", "..#..", ".#...", "#....", "#####" },
            ['0'] = new[] { ".###.", "#...#", "#..##", "#.#.#", "##..#", "#...#", ".###." },
            ['1'] = new[] { "..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###." },
            ['2'] = new[] { ".###.", "#...#", "....#", "...#.", "..#..", ".#...", "#####" },
            ['3'] = new[] { "####.", "....#", "....#", ".###.", "....#", "....#", "####." },
            ['4'] = new[] { "#...#", "#...#", "#...#", "#####", "....#", "....#", "....#" },
            ['5'] = new[] { "#####", "#....", "####.", "....#", "....#", "#...#", ".###." },
            ['6'] = new[] { ".###.", "#....", "#....", "####.", "#...#", "#...#", ".###." },
            ['7'] = new[] { "#####", "....#", "...#.", "..#..", ".#...", ".#...", ".#..." },
            ['8'] = new[] { ".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###." },
            ['9'] = new[] { ".###.", "#...#", "#...#", ".####", "....#", "....#", ".###." },
            [' '] = new[] { ".....", ".....", ".....", ".....", ".....", ".....", "....." },
            ['!'] = new[] { "..#..", "..#..", "..#..", "..#..", "..#..", ".....", "..#.." },
            ['¡'] = new[] { "..#..", ".....", "..#..", "..#..", "..#..", "..#..", "..#.." },
            ['.'] = new[] { ".....", ".....", ".....", ".....", ".....", ".....", "..#.." },
            ['-'] = new[] { ".....", ".....", ".....", ".###.", ".....", ".....", "....." },
            ['\''] = new[] { "..#..", "..#..", ".....", ".....", ".....", ".....", "....." },
            [':'] = new[] { ".....", "..#..", ".....", ".....", ".....", "..#..", "....." },
            ['&'] = new[] { ".##..", "#..#.", "#.#..", ".#...", "#.#.#", "#..#.", ".##.#" },
            ['Ü'] = new[] { "#...#", ".....", "#...#", "#...#", "#...#", "#...#", ".###." },
            ['É'] = new[] { "...#.", "#####", "#....", "####.", "#....", "#....", "#####" },
            ['Á'] = new[] { "...#.", ".###.", "#...#", "#####", "#...#", "#...#", "#...#" },
            ['Ó'] = new[] { "...#.", ".###.", "#...#", "#...#", "#...#", "#...#", ".###." },
            ['Í'] = new[] { "...#.", "#####", "..#..", "..#..", "..#..", "..#..", "#####" },
        };

        // Coverage mask for text with rounded pixels: returns width, height and alpha values.
        private static (int width, int height, float[] alpha) TextMask(string text, int scale, int padding)
        {
            text = text.ToUpperInvariant();
            int columns = text.Length * 6 - 1, rows = 7;
            int width = (columns + padding * 2) * scale, height = (rows + padding * 2) * scale;
            var alpha = new float[width * height];
            for (int i = 0; i < text.Length; i++)
            {
                if (!Glyphs.TryGetValue(text[i], out string[] glyph))
                    glyph = Glyphs[' '];
                for (int gy = 0; gy < 7; gy++)
                    for (int gx = 0; gx < 5; gx++)
                    {
                        if (glyph[gy][gx] != '#')
                            continue;
                        int cx = (padding + i * 6 + gx) * scale, cy = (padding + 6 - gy) * scale;
                        for (int y = -scale / 2; y < scale + scale / 2; y++)
                            for (int x = -scale / 2; x < scale + scale / 2; x++)
                            {
                                int px = cx + x, py = cy + y;
                                if (px < 0 || py < 0 || px >= width || py >= height)
                                    continue;
                                var p = new Vector2(x + .5f - scale / 2f, y + .5f - scale / 2f);
                                float d = Mathf.Max(Mathf.Abs(p.x), Mathf.Abs(p.y)) - scale * .5f;
                                float cover = Mathf.Clamp01(.5f - d);
                                ref float a = ref alpha[py * width + px];
                                a = Mathf.Max(a, cover);
                            }
                    }
            }
            return (width, height, alpha);
        }

        private static void Blit(Color[] pixels, int width, int height, (int width, int height, float[] alpha) text,
            Rect area, Color color, float opacity)
        {
            for (int y = 0; y < height; y++)
                for (int x = 0; x < width; x++)
                {
                    float u = ((float)x / width - area.x) / area.width, v = ((float)y / height - area.y) / area.height;
                    if (u < 0 || v < 0 || u >= 1 || v >= 1)
                        continue;
                    float a = Sample(text, u, v) * opacity;
                    int index = y * width + x;
                    pixels[index] = Color.Lerp(pixels[index], color, a);
                }
        }

        private static float Sample((int width, int height, float[] alpha) text, float u, float v)
        {
            float fx = u * text.width - .5f, fy = v * text.height - .5f;
            int x0 = Mathf.Clamp(Mathf.FloorToInt(fx), 0, text.width - 1), y0 = Mathf.Clamp(Mathf.FloorToInt(fy), 0, text.height - 1);
            int x1 = Mathf.Min(x0 + 1, text.width - 1), y1 = Mathf.Min(y0 + 1, text.height - 1);
            float tx = Mathf.Clamp01(fx - x0), ty = Mathf.Clamp01(fy - y0);
            float a = Mathf.Lerp(text.alpha[y0 * text.width + x0], text.alpha[y0 * text.width + x1], tx);
            float b = Mathf.Lerp(text.alpha[y1 * text.width + x0], text.alpha[y1 * text.width + x1], tx);
            return Mathf.Lerp(a, b, ty);
        }

        // A sign: text over a background. With glow, the emission texture adds a soft halo for neon.
        public static (Texture2D albedo, Texture2D emission, float aspect) Sign(string text, Color background, Color ink,
            bool glow, int scale = 12)
        {
            string key = $"sign-{text}-{background}-{ink}-{glow}-{scale}";
            var mask = TextMask(text, scale, 2);
            float aspect = (float)mask.width / mask.height;
            Texture2D albedo = Cached(key + "-a", () =>
            {
                var pixels = new Color[mask.width * mask.height];
                for (int i = 0; i < pixels.Length; i++)
                    pixels[i] = Color.Lerp(background, ink, mask.alpha[i]);
                return Make(mask.width, mask.height, pixels, true, TextureWrapMode.Clamp, "Letrero");
            });
            Texture2D emission = !glow ? null : Cached(key + "-e", () =>
            {
                var pixels = new Color[mask.width * mask.height];
                var halo = Blur(mask.alpha, mask.width, mask.height, scale);
                for (int i = 0; i < pixels.Length; i++)
                {
                    float a = Mathf.Max(mask.alpha[i], halo[i] * .55f);
                    pixels[i] = ink * a;
                    pixels[i].a = 1;
                }
                return Make(mask.width, mask.height, pixels, true, TextureWrapMode.Clamp, "Letrero luz");
            });
            return (albedo, emission, aspect);
        }

        private static float[] Blur(float[] source, int width, int height, int radius)
        {
            var temp = new float[source.Length];
            var result = new float[source.Length];
            for (int y = 0; y < height; y++)
            {
                float sum = 0;
                for (int x = -radius; x < width + radius; x++)
                {
                    int add = x + radius, remove = x - radius - 1;
                    if (add >= 0 && add < width)
                        sum += source[y * width + add];
                    if (remove >= 0 && remove < width)
                        sum -= source[y * width + remove];
                    if (x >= 0 && x < width)
                        temp[y * width + x] = sum / (radius * 2 + 1);
                }
            }
            for (int x = 0; x < width; x++)
            {
                float sum = 0;
                for (int y = -radius; y < height + radius; y++)
                {
                    int add = y + radius, remove = y - radius - 1;
                    if (add >= 0 && add < height)
                        sum += temp[add * width + x];
                    if (remove >= 0 && remove < height)
                        sum -= temp[remove * width + x];
                    if (y >= 0 && y < height)
                        result[y * width + x] = sum / (radius * 2 + 1);
                }
            }
            return result;
        }
    }
}
