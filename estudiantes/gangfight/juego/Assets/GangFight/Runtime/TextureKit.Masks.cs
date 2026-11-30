using System;
using System.Threading.Tasks;
using UnityEngine;

namespace GangFight
{
    // Luchador masks for the gummy candy fighters. Everything is drawn with signed distances on an
    // equirectangular map of the head sphere (u = 0.5 faces forward), in arc units of a unit sphere. Each
    // expression is a full color map with smoothness in alpha, so the eyes are glossy and the satin mask is
    // not; one normal map per luchador carries the raised piping, the stitches, the seams and the domed eyes.
    internal static partial class TextureKit
    {
        internal sealed class MaskTextures
        {
            public Texture2D[] Faces;
            public Texture2D Normals;
        }

        // The pixels of a mask set, computed without touching Unity objects so it can run on a worker thread.
        internal sealed class MaskPixels
        {
            public Color32[][] Faces;
            public Color32[] Normals;
        }

        private const int MaskWidth = 1024, MaskHeight = 512;
        // Radius of the visible head in metres: the relief below is in metres and turns into normals at this scale.
        private const float HeadRadius = .39f;
        private static readonly Color Sclera = new(.97f, .97f, 1f), IrisDark = new(.09f, .06f, .09f), IrisLight = new(.36f, .2f, .2f);
        private static readonly Color Blush = new(1f, .42f, .52f, .5f), Teeth = new(.98f, .97f, .94f), Sweat = new(.72f, .9f, 1f);

        private sealed class FaceCanvas
        {
            public readonly int Width, Height;
            public readonly Color[] Pixels;
            public readonly float[] Relief;
            public readonly float Pixel;

            public FaceCanvas(int width, int height)
            {
                Width = width;
                Height = height;
                Pixels = new Color[width * height];
                Relief = new float[width * height];
                Pixel = 2 * Mathf.PI / width;
            }

            public FaceCanvas(FaceCanvas source)
            {
                Width = source.Width;
                Height = source.Height;
                Pixel = source.Pixel;
                Pixels = (Color[])source.Pixels.Clone();
                Relief = source.Relief;
            }

            // Face coordinates: x is arc length around the head at that latitude, y is latitude.
            public Vector2 Face(int px, int py, out float latitude)
            {
                float u = (px + .5f) / Width, v = (py + .5f) / Height;
                float phi = (u - .5f) * 2 * Mathf.PI;
                latitude = (v - .5f) * Mathf.PI;
                return new Vector2(phi * Mathf.Cos(latitude), latitude);
            }

            private void Bounds(Rect area, out int x0, out int x1, out int y0, out int y1)
            {
                // Face x is arc length, so widen the longitude range where the latitude circle is shorter.
                float widest = Mathf.Max(Mathf.Abs(area.yMin), Mathf.Abs(area.yMax));
                if (area.yMin < 0 && area.yMax > 0)
                    widest = Mathf.Max(widest, 0);
                float shortest = Mathf.Cos(Mathf.Min(widest, 1.45f));
                x0 = widest > 1.4f ? 0 : Mathf.Max(0, Mathf.FloorToInt((area.xMin / shortest / (2 * Mathf.PI) + .5f) * Width) - 2);
                x1 = widest > 1.4f ? Width - 1 : Mathf.Min(Width - 1, Mathf.CeilToInt((area.xMax / shortest / (2 * Mathf.PI) + .5f) * Width) + 2);
                y0 = Mathf.Max(0, Mathf.FloorToInt((area.yMin / Mathf.PI + .5f) * Height) - 2);
                y1 = Mathf.Min(Height - 1, Mathf.CeilToInt((area.yMax / Mathf.PI + .5f) * Height) + 2);
            }

            // Paints a shape with the given smoothness. soft > 0 fades the edge over that distance instead of
            // anti-aliasing it to a pixel.
            public void Fill(Func<Vector2, float> shape, Color color, Rect area, float gloss = .45f, float soft = 0)
            {
                Bounds(area, out int x0, out int x1, out int y0, out int y1);
                float pixel = Pixel;
                Parallel.For(y0, y1 + 1, y =>
                {
                    for (int x = x0; x <= x1; x++)
                    {
                        Vector2 p = Face(x, y, out _);
                        float d = shape(p);
                        float a = (soft > 0 ? Mathf.Clamp01(-d / soft) : Coverage(d, pixel)) * color.a;
                        if (a <= 0)
                            continue;
                        int i = y * Width + x;
                        Color old = Pixels[i];
                        Pixels[i] = new Color(old.r + (color.r - old.r) * a, old.g + (color.g - old.g) * a, old.b + (color.b - old.b) * a,
                            old.a + (gloss - old.a) * a);
                    }
                });
            }

            // Adds relief in metres inside a shape: profile maps the depth inside the shape (0 at its edge) to height.
            public void Raise(Func<Vector2, float> shape, Rect area, Func<float, float> profile)
            {
                Bounds(area, out int x0, out int x1, out int y0, out int y1);
                float pixel = Pixel;
                Parallel.For(y0, y1 + 1, y =>
                {
                    for (int x = x0; x <= x1; x++)
                    {
                        Vector2 p = Face(x, y, out _);
                        float d = shape(p);
                        if (d > pixel)
                            continue;
                        Relief[y * Width + x] += profile(Mathf.Max(0, -d)) * Coverage(d, pixel);
                    }
                });
            }
        }

        private static readonly Rect FaceArea = new(-1.25f, -1f, 2.5f, 2.1f);

        // Where each feature sits: big eyes set low and wide, a small mouth, cheeks under the eyes.
        private static Vector2 EyeCenter(int side) => new(side * .31f, -.03f);
        private static readonly Vector2 MouthCenter = new(0, -.41f);
        private static float EyeHole(Vector2 p, int side) => Ellipse(p, EyeCenter(side), new Vector2(.228f, .258f), side * .07f);
        private static float EyeOpening(Vector2 p, int side) => Ellipse(p, EyeCenter(side), new Vector2(.186f, .214f), side * .07f);
        private static float MouthHole(Vector2 p) => Ellipse(p, MouthCenter, new Vector2(.165f, .105f));
        private static float MouthOpening(Vector2 p) => Ellipse(p, MouthCenter, new Vector2(.128f, .072f));

        public static MaskTextures MaskSet(int style, Color mask, Color trim, Color accent, Color skin)
        {
            MaskPixels data = MaskData(style, mask, trim, accent, skin);
            var faces = new Texture2D[data.Faces.Length];
            for (int i = 0; i < faces.Length; i++)
                faces[i] = UploadFace(data, i);
            return new MaskTextures { Faces = faces, Normals = UploadNormals(data) };
        }

        // Builds one expression's texture on the main thread. Compressed: eight luchadores with seven faces each would
        // otherwise take 150 MB.
        public static Texture2D UploadFace(MaskPixels data, int expression)
        {
            var texture = new Texture2D(MaskWidth, MaskHeight, TextureFormat.RGBA32, true, false)
            {
                name = $"Máscara {(Expression)expression}",
                wrapModeU = TextureWrapMode.Repeat,
                wrapModeV = TextureWrapMode.Clamp,
                filterMode = FilterMode.Trilinear,
                anisoLevel = 8
            };
            texture.SetPixels32(data.Faces[expression]);
            texture.Apply(true, false);
            texture.Compress(false);
            texture.Apply(false, true);
            return texture;
        }

        public static Texture2D UploadNormals(MaskPixels data)
        {
            var texture = new Texture2D(MaskWidth, MaskHeight, TextureFormat.RGBA32, true, true)
            {
                name = "Relieve de máscara",
                wrapModeU = TextureWrapMode.Repeat,
                wrapModeV = TextureWrapMode.Clamp,
                filterMode = FilterMode.Trilinear,
                anisoLevel = 8
            };
            texture.SetPixels32(data.Normals);
            texture.Apply(true, true);
            return texture;
        }

        public static MaskPixels MaskData(int style, Color mask, Color trim, Color accent, Color skin)
        {
            var canvas = new FaceCanvas(MaskWidth, MaskHeight);
            Color shade = Color.Lerp(mask, Color.black, .2f);
            Color piping = Color.Lerp(trim, Color.black, .3f);
            Parallel.For(0, MaskHeight, y =>
            {
                for (int x = 0; x < MaskWidth; x++)
                {
                    canvas.Face(x, y, out float latitude);
                    float u = (float)x / MaskWidth, v = (float)y / MaskHeight;
                    // Satin with slow dye variation and a faint grain.
                    float weave = TileFbm(u * 4, v * 2, 8, 11, 3) * .07f - .035f;
                    float grain = TileFbm(u * 64, v * 32, 64, 12, 2) - .5f;
                    Color c = mask * (1 + weave + grain * .02f);
                    // The mask gathers and darkens toward the neck.
                    c = Color.Lerp(c, shade, Mathf.Clamp01((-latitude - .85f) * 1.8f));
                    canvas.Pixels[y * MaskWidth + x] = new Color(c.r, c.g, c.b, .42f + grain * .06f);
                    canvas.Relief[y * MaskWidth + x] = grain * .00025f + weave * .002f;
                }
            });

            // Crest stripe from the forehead over the top and down the back, piped on both sides.
            Func<Vector2, float> crest = p => Mathf.Abs(p.x) - .1f + Mathf.Max(0, .58f - p.y) * 10;
            Rect crestArea = new(-.45f, .3f, .9f, 1.4f);
            canvas.Fill(p => crest(p) - .022f, piping, crestArea, .55f);
            canvas.Fill(crest, trim, crestArea, .55f);
            canvas.Raise(crest, crestArea, d => Mathf.Min(1, d / .03f) * .0012f);

            // Laces at the back of the head (x near ±π·cos(latitude)).
            Color laces = Color.Lerp(trim, Color.white, .55f);
            for (int side = -1; side <= 1; side += 2)
            {
                int s = side;
                Func<Vector2, float> lacing = p =>
                {
                    float back = Mathf.PI * Mathf.Cos(p.y);
                    float x = p.x - s * back;
                    float slit = Mathf.Abs(x) - .03f;
                    float stripes = Mathf.Abs(Mathf.Repeat(x * 1.1f + p.y * 1.4f, .15f) - .075f) - .014f;
                    float cross = Mathf.Abs(Mathf.Repeat(-x * 1.1f + p.y * 1.4f, .15f) - .075f) - .014f;
                    float region = Mathf.Max(Mathf.Abs(x) - .12f, Mathf.Abs(p.y + .1f) - .3f);
                    return Mathf.Max(Mathf.Min(slit, Mathf.Min(stripes, cross)), region);
                };
                var area = new Rect(s > 0 ? 2.3f : -3.2f, -.6f, .9f, 1);
                canvas.Fill(lacing, laces, area, .5f);
                canvas.Raise(lacing, area, d => Mathf.Min(1, d / .012f) * .0015f);
            }

            DrawPattern(canvas, style % 4, trim, accent, piping);

            // Eye openings: piped trim rings around glossy eyes, with a row of stitches just outside.
            for (int side = -1; side <= 1; side += 2)
            {
                int s = side;
                Vector2 eye = EyeCenter(s);
                Rect area = new(eye.x - .4f, eye.y - .4f, .8f, .8f);
                canvas.Fill(p => EyeHole(p, s) - .012f, piping, area, .55f);
                canvas.Fill(p => EyeHole(p, s), trim, area, .6f);
                canvas.Fill(p => EyeOpening(p, s), Sclera, area, .9f);
                // Piping is a rounded cord; the eyeball bulges out of the opening.
                canvas.Raise(p => Mathf.Max(EyeHole(p, s), -EyeOpening(p, s)), area, d => Mathf.Sin(Mathf.Clamp01(d / .042f) * Mathf.PI) * .0022f);
                canvas.Raise(p => EyeOpening(p, s), area, d => Mathf.Sqrt(Mathf.Clamp01(d / .19f) * (2 - Mathf.Clamp01(d / .19f))) * .006f);
                canvas.Raise(p =>
                {
                    Vector2 q = p - eye;
                    float angle = Mathf.Atan2(q.y, q.x);
                    float stitch = Mathf.Abs(Mathf.Repeat(angle * 34 / (2 * Mathf.PI), 1) - .5f) - .22f;
                    return Mathf.Max(Mathf.Abs(EyeHole(p, s) + .025f) - .006f, stitch * .02f);
                }, area, d => .0006f);
            }

            // Mouth opening with the gummy candy showing through.
            Rect mouthArea = new(-.3f, MouthCenter.y - .25f, .6f, .5f);
            canvas.Fill(p => MouthHole(p) - .01f, piping, mouthArea, .55f);
            canvas.Fill(MouthHole, trim, mouthArea, .6f);
            canvas.Fill(MouthOpening, skin, mouthArea, .62f);
            canvas.Raise(p => Mathf.Max(MouthHole(p), -MouthOpening(p)), mouthArea, d => Mathf.Sin(Mathf.Clamp01(d / .037f) * Mathf.PI) * .0018f);

            // Rosy cheeks.
            for (int side = -1; side <= 1; side += 2)
            {
                Vector2 cheek = new(side * .52f, -.27f);
                canvas.Fill(p => Ellipse(p, cheek, new Vector2(.12f, .07f)), Blush, new Rect(cheek.x - .25f, cheek.y - .2f, .5f, .4f), .42f, .07f);
            }

            var faces = new Color32[Enum.GetValues(typeof(Expression)).Length][];
            foreach (Expression expression in Enum.GetValues(typeof(Expression)))
            {
                var face = new FaceCanvas(canvas);
                DrawExpression(face, expression, skin);
                var pixels = new Color32[face.Pixels.Length];
                Parallel.For(0, MaskHeight, y =>
                {
                    for (int x = 0, i = y * MaskWidth; x < MaskWidth; x++, i++)
                        pixels[i] = face.Pixels[i];
                });
                faces[(int)expression] = pixels;
            }
            return new MaskPixels { Faces = faces, Normals = ReliefNormals(canvas) };
        }

        private static void DrawPattern(FaceCanvas canvas, int style, Color trim, Color accent, Color piping)
        {
            Func<float, float> applique = d => Mathf.Min(1, d / .015f) * .0007f;
            switch (style)
            {
                case 0: // Flames licking up from the eye holes.
                    for (int side = -1; side <= 1; side += 2)
                        for (int tongue = 0; tongue < 3; tongue++)
                        {
                            int s = side, t = tongue;
                            Vector2 c = new(s * (.2f + t * .13f), .33f + (t == 1 ? .08f : 0) - (t == 2 ? .05f : 0));
                            float tilt = -s * (.22f + t * .2f);
                            Vector2 radii = new(.068f, .19f + (t == 1 ? .07f : 0));
                            Func<Vector2, float> flame = p =>
                            {
                                // A teardrop: an ellipse pinched toward its tip.
                                Vector2 q = Rotate(p - c, -tilt);
                                float pinch = Mathf.Clamp01(q.y / radii.y) * .75f;
                                return Ellipse(new Vector2(q.x / (1 - pinch + .25f), q.y), Vector2.zero, radii);
                            };
                            var area = new Rect(c.x - .35f, c.y - .35f, .7f, .75f);
                            canvas.Fill(p => flame(p) - .014f, piping, area, .55f);
                            canvas.Fill(flame, trim, area, .58f);
                            canvas.Fill(p => flame(p) + .035f, accent, area, .6f);
                            canvas.Raise(flame, area, applique);
                        }
                    break;
                case 1: // Forehead star and side bands.
                {
                    var area = new Rect(-.32f, .22f, .64f, .62f);
                    canvas.Fill(p => StarShape(p, new Vector2(0, .5f), .215f, .45f) - .014f, piping, area, .55f);
                    canvas.Fill(p => StarShape(p, new Vector2(0, .5f), .215f, .45f), trim, area, .6f);
                    canvas.Fill(p => StarShape(p, new Vector2(0, .5f), .1f, .45f), accent, area, .62f);
                    canvas.Raise(p => StarShape(p, new Vector2(0, .5f), .215f, .45f), area, applique);
                    for (int side = -1; side <= 1; side += 2)
                    {
                        int s = side;
                        Func<Vector2, float> band = p => Mathf.Max(Mathf.Abs(p.x - s * .8f) - .055f, Mathf.Abs(p.y + .04f) - .5f);
                        var bandArea = new Rect(s * .8f - .2f, -.62f, .4f, 1.2f);
                        canvas.Fill(p => band(p) - .012f, piping, bandArea, .55f);
                        canvas.Fill(band, trim, bandArea, .58f);
                        canvas.Raise(band, bandArea, applique);
                    }
                    break;
                }
                case 2: // Lightning bolt down the forehead and a zigzag on the chin.
                {
                    var bolt = new[] { new Vector2(.07f, .98f), new Vector2(-.08f, .62f), new Vector2(.07f, .55f), new Vector2(-.05f, .3f) };
                    var area = new Rect(-.32f, .18f, .64f, .95f);
                    canvas.Fill(p => Polyline(p, bolt, .075f), piping, area, .55f);
                    canvas.Fill(p => Polyline(p, bolt, .06f), trim, area, .58f);
                    canvas.Fill(p => Polyline(p, bolt, .022f), accent, area, .62f);
                    canvas.Raise(p => Polyline(p, bolt, .06f), area, applique);
                    Func<Vector2, float> zigzag = p =>
                    {
                        float zig = Mathf.Abs(Mathf.Repeat(p.x * 3.4f, 1) - .5f) * .12f;
                        return Mathf.Max(Mathf.Abs(p.y + .7f - zig) - .04f, Mathf.Abs(p.x) - .7f);
                    };
                    var chin = new Rect(-.8f, -.86f, 1.6f, .4f);
                    canvas.Fill(p => zigzag(p) - .012f, piping, chin, .55f);
                    canvas.Fill(zigzag, trim, chin, .58f);
                    canvas.Raise(zigzag, chin, applique);
                    break;
                }
                default: // Sugar skull: petals around the eyes, forehead dots and a chin heart.
                    for (int side = -1; side <= 1; side += 2)
                        for (int petal = 0; petal < 11; petal++)
                        {
                            float a = petal / 11f * 2 * Mathf.PI;
                            Vector2 c = EyeCenter(side) + new Vector2(Mathf.Cos(a) * .305f, Mathf.Sin(a) * .33f);
                            var area = new Rect(c.x - .1f, c.y - .1f, .2f, .2f);
                            canvas.Fill(p => Circle(p, c, .066f), piping, area, .55f);
                            canvas.Fill(p => Circle(p, c, .053f), petal % 2 == 0 ? trim : accent, area, .6f);
                            canvas.Raise(p => Circle(p, c, .053f), area, applique);
                        }
                    canvas.Fill(p => Heart(p, new Vector2(0, -.72f), .15f) - .012f, piping, new Rect(-.3f, -.95f, .6f, .5f), .55f);
                    canvas.Fill(p => Heart(p, new Vector2(0, -.72f), .15f), trim, new Rect(-.3f, -.95f, .6f, .5f), .6f);
                    for (int dot = 0; dot < 5; dot++)
                    {
                        Vector2 c = new((dot - 2) * .13f, .58f + (dot % 2) * .07f);
                        canvas.Fill(p => Circle(p, c, .04f), accent, new Rect(c.x - .1f, c.y - .1f, .2f, .2f), .6f);
                    }
                    break;
            }
        }

        private static void DrawExpression(FaceCanvas face, Expression expression, Color skin)
        {
            Color lid = Color.Lerp(skin, Color.black, .08f);
            for (int side = -1; side <= 1; side += 2)
            {
                int s = side;
                Vector2 eye = EyeCenter(s);
                Rect area = new(eye.x - .32f, eye.y - .34f, .64f, .76f);
                Func<Vector2, float> opening = p => EyeOpening(p, s);
                switch (expression)
                {
                    case Expression.Normal:
                    case Expression.Angry:
                    case Expression.Scared:
                    {
                        bool scared = expression == Expression.Scared;
                        float iris = scared ? .075f : .135f;
                        Vector2 look = eye + new Vector2(-s * .018f, -.025f);
                        // A soft shadow under the upper lid, the iris darker at the top and warmer below.
                        face.Fill(p => Mathf.Max(opening(p), -(p.y - eye.y - .1f)), new Color(.78f, .8f, .9f, .6f), area, .9f, .08f);
                        face.Fill(p => Mathf.Max(Circle(p, look, iris), opening(p)), IrisDark, area, .97f);
                        face.Fill(p => Mathf.Max(Mathf.Max(Circle(p, look, iris - .018f), opening(p)), -(look.y - .01f - p.y)),
                            IrisLight, area, .97f, .07f);
                        face.Fill(p => Circle(p, look, iris * .5f), Ink, area, .97f);
                        face.Fill(p => Ellipse(p, look + new Vector2(-.045f, .055f) * (iris / .135f), new Vector2(.052f, .045f) * (scared ? .7f : 1)),
                            Color.white, area, .97f);
                        face.Fill(p => Circle(p, look + new Vector2(.05f, -.052f) * (iris / .135f), .022f * (scared ? .7f : 1)), Color.white, area, .97f);
                        if (expression == Expression.Angry)
                        {
                            // Lowered lids slanting toward the nose, and fierce brows.
                            face.Fill(p => Mathf.Max(opening(p), -(p.y - (eye.y + .06f - (p.x - eye.x) * s * .55f))), lid, area, .55f);
                            face.Fill(p => Segment(p, new Vector2(s * .1f, .26f), new Vector2(s * .5f, .4f), .042f), Ink, FaceArea, .4f);
                        }
                        if (scared)
                        {
                            var brow = new[] { new Vector2(s * .12f, .4f), new Vector2(s * .3f, .47f), new Vector2(s * .5f, .43f) };
                            face.Fill(p => Polyline(p, brow, .03f), Ink, FaceArea, .4f);
                        }
                        // Lash line along the top of the eye, flicking out at the corner.
                        face.Fill(p => Mathf.Max(Mathf.Abs(opening(p) + .006f) - .016f, -(p.y - eye.y - .04f)), Ink, area, .4f);
                        face.Fill(p => Segment(p, eye + new Vector2(s * .15f, .13f), eye + new Vector2(s * .23f, .19f), .016f), Ink, area, .4f);
                        break;
                    }
                    case Expression.Blink:
                    case Expression.Happy:
                    {
                        face.Fill(opening, lid, area, .55f);
                        float bend = expression == Expression.Happy ? .1f : -.05f;
                        var line = new[]
                        {
                            eye + new Vector2(-.16f, 0), eye + new Vector2(-.08f, bend * .8f), eye + new Vector2(0, bend),
                            eye + new Vector2(.08f, bend * .8f), eye + new Vector2(.16f, 0)
                        };
                        face.Fill(p => Polyline(p, line, .028f), Ink, area, .4f);
                        if (expression == Expression.Blink)
                            face.Fill(p => Segment(p, eye + new Vector2(s * .15f, -.005f), eye + new Vector2(s * .22f, .04f), .014f), Ink, area, .4f);
                        break;
                    }
                    case Expression.Hurt:
                    {
                        face.Fill(opening, lid, area, .55f);
                        var squeeze = new[] { eye + new Vector2(s * .12f, .085f), eye + new Vector2(-s * .09f, 0), eye + new Vector2(s * .12f, -.085f) };
                        face.Fill(p => Polyline(p, squeeze, .03f), Ink, area, .4f);
                        // A tear at the outer corner.
                        Vector2 tear = eye + new Vector2(s * .2f, -.2f);
                        face.Fill(p => Mathf.Min(Circle(p, tear, .035f), Segment(p, tear, tear + new Vector2(0, .07f), .012f)), Sweat, area, .97f);
                        break;
                    }
                    case Expression.Knockout:
                    {
                        // Dizzy spirals.
                        face.Fill(p =>
                        {
                            Vector2 q = p - eye;
                            float r = q.magnitude;
                            float turn = (Mathf.Atan2(q.y * s, q.x) + Mathf.PI) / (2 * Mathf.PI);
                            float t = Mathf.Repeat(r - turn * .052f, .052f);
                            return Mathf.Max(Mathf.Min(t, .052f - t) - .012f, r - .17f);
                        }, Ink, area, .6f);
                        break;
                    }
                }
            }

            Vector2 mouth = MouthCenter;
            Rect mouthArea = new(-.25f, mouth.y - .22f, .5f, .4f);
            switch (expression)
            {
                case Expression.Normal:
                case Expression.Blink:
                {
                    // A small open smile with the tongue peeking out.
                    Func<Vector2, float> smile = p => Mathf.Max(Ellipse(p, mouth + new Vector2(0, .01f), new Vector2(.078f, .052f)), p.y - (mouth.y + .014f));
                    face.Fill(smile, Mouth, mouthArea, .7f);
                    face.Fill(p => Mathf.Max(smile(p), Ellipse(p, mouth + new Vector2(0, -.035f), new Vector2(.048f, .026f))), Tongue, mouthArea, .75f);
                    break;
                }
                case Expression.Happy:
                {
                    Func<Vector2, float> grin = p => Mathf.Max(Ellipse(p, mouth + new Vector2(0, .02f), new Vector2(.105f, .082f)), p.y - (mouth.y + .03f));
                    face.Fill(grin, Mouth, mouthArea, .7f);
                    face.Fill(p => Mathf.Max(grin(p), Ellipse(p, mouth + new Vector2(0, -.045f), new Vector2(.066f, .035f))), Tongue, mouthArea, .75f);
                    break;
                }
                case Expression.Angry:
                {
                    Func<Vector2, float> teeth = p => Mathf.Max(Mathf.Abs(p.x - mouth.x) - .085f, Mathf.Abs(p.y - mouth.y) - .03f) - .012f;
                    face.Fill(p => teeth(p) - .012f, Ink, mouthArea, .4f);
                    face.Fill(teeth, Teeth, mouthArea, .8f);
                    face.Fill(p => Mathf.Max(teeth(p), Mathf.Min(Mathf.Abs(p.y - mouth.y) - .005f,
                        Mathf.Abs(Mathf.Repeat(p.x + .02f, .045f) - .0225f) - .005f)), Ink, mouthArea, .4f);
                    break;
                }
                case Expression.Hurt:
                {
                    var wave = new[]
                    {
                        mouth + new Vector2(-.085f, -.005f), mouth + new Vector2(-.042f, .02f), mouth + new Vector2(0, -.01f),
                        mouth + new Vector2(.042f, .02f), mouth + new Vector2(.085f, -.005f)
                    };
                    face.Fill(p => Polyline(p, wave, .016f), Ink, mouthArea, .4f);
                    break;
                }
                case Expression.Scared:
                {
                    face.Fill(p => Ellipse(p, mouth + new Vector2(0, -.005f), new Vector2(.04f, .05f)), Mouth, mouthArea, .7f);
                    // A drop of sweat on the temple.
                    Vector2 drop = new(.66f, .2f);
                    face.Fill(p => Mathf.Min(Circle(p, drop, .045f), Mathf.Max(Segment(p, drop, drop + new Vector2(0, .1f), .03f) + (p.y - drop.y) * .25f,
                        -(p.y - drop.y))), Sweat, new Rect(.5f, .05f, .32f, .35f), .97f);
                    break;
                }
                case Expression.Knockout:
                    face.Fill(p => Ellipse(p, mouth, new Vector2(.085f, .045f)), Mouth, mouthArea, .7f);
                    face.Fill(p => Ellipse(p, mouth + new Vector2(.03f, -.055f), new Vector2(.042f, .058f)), Tongue, mouthArea, .75f);
                    break;
            }
        }

        // Tangent-space normals from the relief, wrapping around the head and clamped at the poles.
        private static Color32[] ReliefNormals(FaceCanvas canvas)
        {
            int width = canvas.Width, height = canvas.Height;
            var pixels = new Color32[width * height];
            float vertical = Mathf.PI * HeadRadius / height;
            Parallel.For(0, height, y =>
            {
                float latitude = ((y + .5f) / height - .5f) * Mathf.PI;
                float horizontal = Mathf.Max(.15f, Mathf.Cos(latitude)) * 2 * Mathf.PI * HeadRadius / width;
                int up = Math.Min(height - 1, y + 1), down = Math.Max(0, y - 1);
                for (int x = 0; x < width; x++)
                {
                    int right = (x + 1) % width, left = (x - 1 + width) % width;
                    float dx = (canvas.Relief[y * width + right] - canvas.Relief[y * width + left]) / (2 * horizontal);
                    float dy = (canvas.Relief[up * width + x] - canvas.Relief[down * width + x]) / (2 * vertical);
                    float inverse = 1 / Mathf.Sqrt(dx * dx + dy * dy + 1);
                    pixels[y * width + x] = new Color32(Surfaces.Byte(-dx * inverse * .5f + .5f), Surfaces.Byte(-dy * inverse * .5f + .5f),
                        Surfaces.Byte(inverse * .5f + .5f), 255);
                }
            });
            return pixels;
        }
    }
}
