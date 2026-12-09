using System.Collections.Generic;
using System.Threading.Tasks;
using UnityEngine;

namespace GangFight
{
    // The Templo del Sol built by code: a talud-tablero pyramid of weathered stone whose tableros carry rows of
    // niches as at El Tajín, a steep stair between serpent balustrades, the carved sun stone with glyph pillars,
    // spiked ceramic braziers, a ruined temple, and the night jungle of ceibas, palms, ferns and lianas.
    // TempleStage places it; nothing here has colliders.
    internal static class TempleKit
    {
        public const float Plaza = -9.3f;
        public const int Tiers = 8;

        // Tier k (0-5 have colliders, 6-7 reach the plaza); k = -1 is the top platform under the sun stone.
        public static float Half(int k) => k < 0 ? 4 : 5.2f + 1.25f * k;
        public static float Top(int k) => k < 0 ? -.5f : -1.3f - k;
        public static float Height(int k) => k < 0 ? .8f : 1;

        // ---------- Materials ----------

        public static Material Stone()
        {
            var look = new StrataKit.Look
            {
                RockMetres = 2, VariationMetres = 9, GroundMetres = 2.6f, PatchMetres = 5,
                StrataBottom = -12, StrataTop = 4, StrataWarp = .6f,
                GroundStart = .8f, GroundWidth = .12f, GroundNoise = .85f, GroundAmount = .55f,
                Streaks = .5f, StreakScale = 2.6f, Variation = .22f, Relief = 1.2f,
                MistBase = -9.6f, MistFalloff = 2.2f, MistDensity = .03f, SunGlowPower = 4,
                MistColor = Visuals.Hex("3E505E"), SunGlow = new Color(.55f, .7f, .9f, .2f), GroundTint = new Color(.85f, .92f, .85f)
            };
            Surface blocks = Surfaces.Masonry(Visuals.Hex("A09A8E"), Visuals.Hex("57524A"), 6, 3101, 0, null, .7f, 2);
            Surface moss = Surfaces.Ground(Visuals.Hex("2E2A22"), Visuals.Hex("3F5A2C"), 3102, .75f, .25f, Visuals.Hex("4A3A22"), 2.6f);
            Texture2D damp = StrataKit.Strata("templo", -12, 4, new (float, Color)[]
            {
                (4, new Color(.52f, .51f, .48f)), (-2.2f, new Color(.5f, .5f, .47f)), (-5.4f, new Color(.46f, .47f, .43f)),
                (-7.6f, new Color(.4f, .43f, .38f)), (-9, new Color(.34f, .38f, .32f))
            }, 3103, .12f);
            Material material = StrataKit.Material("templo", blocks, moss, damp, look);
            material.SetVector("_RockOffset", new Vector4(0, 1.3f, 0, 0));
            return material;
        }

        public static Material Floor()
        {
            var look = new StrataKit.Look
            {
                RockMetres = 3, VariationMetres = 14, GroundMetres = 3.5f, PatchMetres = 9,
                StrataBottom = -12, StrataTop = 4, GroundStart = .2f, GroundWidth = .3f, GroundNoise = .5f, GroundAmount = 1,
                MistBase = -9.6f, MistFalloff = 2.2f, MistDensity = .03f, MistColor = Visuals.Hex("3E505E"), SunGlow = new Color(.55f, .7f, .9f, .2f)
            };
            Surface rock = Surfaces.Rock(Visuals.Hex("6E6A60"), Visuals.Hex("3A3832"), 3111, 0, 0, 3, Visuals.Hex("3A5A30"), .5f);
            Surface litter = Surfaces.Ground(Visuals.Hex("2E261C"), Visuals.Hex("2E4422"), 3112, .45f, .7f, Visuals.Hex("5A4426"), 3.5f);
            Texture2D flat = StrataKit.Strata("selva", -12, 4, new (float, Color)[] { (4, new Color(.5f, .5f, .5f)) }, 3113, 0);
            return StrataKit.Material("selva", rock, litter, flat, look);
        }

        // Rows of carved cartouches like a Maya stela: bar-and-dot numbers, faces, scrolls and crossed bands in
        // low relief, worn smooth, with moss in the cuts and traces of red pigment.
        public static Surface Glyphs(int seed, int columns, int rows) => Surfaces.Bake($"templo-glifos-{seed}-{columns}-{rows}", 512, 1.2f,
            (float u, float v, ref Texel t) =>
            {
                float gx = u * columns, gy = v * rows;
                int cx = Mathf.FloorToInt(gx), cy = Mathf.FloorToInt(gy);
                var p = new Vector2(gx - cx - .5f, gy - cy - .5f);
                uint h = Surfaces.HashBits(cx, cy, seed);
                float box = Mathf.Max(Mathf.Abs(p.x), Mathf.Abs(p.y));
                float frame = Surfaces.Smooth(.47f, .43f, box) * Surfaces.Smooth(.33f, .37f, box);
                float inner = 0;
                switch (h % 4)
                {
                    case 0:
                    {
                        // Bar and dots: a Maya number.
                        int dots = 1 + (int)(h >> 4) % 4;
                        float bar = Mathf.Abs(p.y + .12f) < .05f && Mathf.Abs(p.x) < .25f ? 1 : 0;
                        float dot = 0;
                        for (int d = 0; d < dots; d++)
                        {
                            float x = (d - (dots - 1) / 2f) * .14f;
                            dot = Mathf.Max(dot, 1 - Surfaces.Smooth(.035f, .055f, Vector2.Distance(p, new Vector2(x, .1f))));
                        }
                        inner = Mathf.Max(bar, dot);
                        break;
                    }
                    case 1:
                    {
                        // A face: round head, eyes, mouth.
                        float head = Surfaces.Smooth(.25f, .22f, p.magnitude) * Surfaces.Smooth(.15f, .18f, p.magnitude);
                        float eyes = 1 - Surfaces.Smooth(.035f, .05f, Mathf.Min(Vector2.Distance(p, new Vector2(-.08f, .05f)), Vector2.Distance(p, new Vector2(.08f, .05f))));
                        float mouth = Mathf.Abs(p.y + .08f) < .025f && Mathf.Abs(p.x) < .09f ? 1 : 0;
                        inner = Mathf.Max(head, Mathf.Max(eyes, mouth));
                        break;
                    }
                    case 2:
                    {
                        // A scroll.
                        float r = p.magnitude, a = Mathf.Atan2(p.y, p.x);
                        float spiral = Mathf.Abs(Mathf.Repeat(r * 18 - a / Mathf.PI, 2) - 1);
                        inner = (1 - Surfaces.Smooth(.25f, .45f, spiral)) * Surfaces.Smooth(.3f, .26f, r);
                        break;
                    }
                    default:
                    {
                        // Crossed bands (the Maya "kan" cross).
                        float band = Mathf.Min(Mathf.Abs(p.x - p.y), Mathf.Abs(p.x + p.y));
                        inner = (1 - Surfaces.Smooth(.04f, .06f, band)) * Surfaces.Smooth(.28f, .24f, box);
                        break;
                    }
                }
                float wear = Surfaces.Fbm(u, v, 6, seed + 3, 4);
                float grain = Surfaces.Fbm(u, v, 48, seed + 4, 2);
                float relief = Mathf.Max(frame, inner) * (.75f + wear * .25f);
                float cut = (1 - relief) * Surfaces.Smooth(.46f, .4f, box);
                float moss = Surfaces.Smooth(.5f, .7f, Surfaces.Fbm(u, v, 5, seed + 5, 4) + cut * .3f);
                float pigment = Surfaces.Smooth(.6f, .75f, Surfaces.Fbm(u, v, 4, seed + 6, 4)) * cut;
                var stone = new Color(.6f, .58f, .53f) * (.82f + wear * .22f + (grain - .5f) * .1f);
                Color c = Color.Lerp(stone * .78f, stone, relief);
                c = Color.Lerp(c, new Color(.52f, .22f, .15f), pigment * .45f);
                c = Color.Lerp(c, new Color(.22f, .3f, .15f), moss * .6f);
                t.Color = c;
                t.Height = relief * .006f + grain * .0006f + wear * .002f;
                t.Smoothness = .14f + grain * .06f - moss * .06f;
            });

        // ---------- Pyramid ----------

        // Profile of a tier's face from the top edge down, as (inset from the edge in metres, depth below the top
        // as a fraction of the tier height): the tablero's upper frame, the recessed band where the niches open,
        // the lower frame, the tablero's underside and the sloping talud down to the tier below. The tiers collide
        // as full boxes, so no inset goes deeper than 8 cm: whoever hangs or slides on a face touches the stone.
        private const float NicheDepth = .08f;
        private static readonly Vector2[] Profile =
        {
            new(0, 0), new(0, .14f), new(NicheDepth, .14f), new(NicheDepth, .46f), new(0, .46f), new(0, .6f), new(.08f, .6f), new(0, 1)
        };
        // Per profile segment: baked occlusion and ground bias.
        private static readonly Vector2[] SegmentLook =
        {
            new(0, -.9f), new(.5f, -.9f), new(.6f, -.9f), new(.4f, -.6f), new(.05f, -.9f), new(.45f, -.9f), new(.15f, -.05f)
        };

        // The stepped body: every tier's top and its talud-tablero face, with a row of niches in each tablero.
        public static void Pyramid(Transform parent, Material stone)
        {
            var builder = new StrataKit.Builder();
            var niches = new Decor.Batch();
            Mesh cube = Cube();
            for (int k = -1; k < Tiers; k++)
            {
                float h = Half(k), top = Top(k), height = Height(k);
                // Top surface, from under the tier above out to the edge.
                float inner = k < 0 ? 0 : Half(k - 1) - .1f;
                for (int side = 0; side < 4; side++)
                {
                    Quaternion turn = Quaternion.Euler(0, side * 90, 0);
                    Vector3 a = turn * new Vector3(-inner, top, -inner), b = turn * new Vector3(inner, top, -inner);
                    Vector3 c = turn * new Vector3(-h, top, -h), d = turn * new Vector3(h, top, -h);
                    Quad(builder, c, a, d, b, new Vector4(0, .1f, 0, 0));
                }
                // Face, side by side, mitred at the corners.
                for (int side = 0; side < 4; side++)
                {
                    Quaternion turn = Quaternion.Euler(0, side * 90, 0);
                    for (int i = 0; i < Profile.Length - 1; i++)
                    {
                        float d0 = h - Profile[i].x, y0 = top - Profile[i].y * height;
                        float d1 = h - Profile[i + 1].x, y1 = top - Profile[i + 1].y * height;
                        Vector3 a = turn * new Vector3(-d0, y0, -d0), b = turn * new Vector3(d0, y0, -d0);
                        Vector3 c = turn * new Vector3(-d1, y1, -d1), d = turn * new Vector3(d1, y1, -d1);
                        Quad(builder, a, b, c, d, new Vector4(SegmentLook[i].x, SegmentLook[i].y, 0, 0));
                    }
                }
                // Niches: solid stone between the openings fills the recessed band flush with the face.
                float bandTop = top - .14f * height, bandBottom = top - .46f * height;
                for (int side = 0; side < 4; side++)
                {
                    Quaternion turn = Quaternion.Euler(0, side * 90, 0);
                    float length = 2 * h - .7f;
                    int count = Mathf.Max(2, Mathf.FloorToInt(length / .64f));
                    float pitch = length / count, opening = pitch * .52f;
                    float from = -h;
                    for (int n = 0; n <= count; n++)
                    {
                        float to = n < count ? -length / 2 + (n + .5f) * pitch - opening / 2 : h;
                        niches.Add(cube, stone, turn * new Vector3((from + to) / 2, (bandTop + bandBottom) / 2, -(h - NicheDepth / 2)), turn,
                            new Vector3(to - from, bandTop - bandBottom, NicheDepth), true, -1, new Vector4(.05f, -.9f, 0, 0));
                        from = to + opening;
                    }
                }
            }
            // The face quads inset the niche band; hide the gap by filling the band behind the pillars.
            Visuals.Mesh("Pirámide", builder.Build("templo-piramide"), parent, Vector3.zero, Vector3.one, stone);
            niches.Build(parent, "Nichos");
        }

        private static void Quad(StrataKit.Builder b, Vector3 a, Vector3 c, Vector3 d, Vector3 e, Vector4 extra)
        {
            int start = b.Count;
            b.Add(a, extra);
            b.Add(c, extra);
            b.Add(d, extra);
            b.Add(e, extra);
            b.Triangle(start, start + 1, start + 2);
            b.Triangle(start + 1, start + 3, start + 2);
        }

        private static Mesh cube;

        // A plain unit box with flat faces (cheaper than a rounded box for hundreds of small blocks).
        public static Mesh Cube()
        {
            if (cube)
                return cube;
            var b = new StrataKit.Builder();
            for (int axis = 0; axis < 3; axis++)
                for (int sign = -1; sign <= 1; sign += 2)
                {
                    var n = Vector3.zero;
                    n[axis] = sign;
                    Vector3 u = axis == 1 ? Vector3.right : Vector3.up, w = Vector3.Cross(n, u);
                    Vector3 center = n * .5f;
                    int start = b.Count;
                    b.Add(center - u * .5f - w * .5f, default, new Vector2(0, 0), n);
                    b.Add(center + u * .5f - w * .5f, default, new Vector2(1, 0), n);
                    b.Add(center - u * .5f + w * .5f, default, new Vector2(0, 1), n);
                    b.Add(center + u * .5f + w * .5f, default, new Vector2(1, 1), n);
                    b.Triangle(start, start + 2, start + 1);
                    b.Triangle(start + 1, start + 2, start + 3);
                }
            cube = b.Build("templo-cubo", false);
            cube.RecalculateTangents();
            return cube;
        }

        // The grand stair down the front between sloping balustrades (alfardas) that end in feathered serpent heads.
        public static void Stair(Transform parent, Material stone, Material jade)
        {
            var batch = new Decor.Batch();
            Mesh cube = Cube();
            float bottomZ = -Half(Tiers - 1) - .6f, bottomY = Plaza;
            // One tread per tier, its top flush with the tier's walkable top (2 cm proud so the two faces do not
            // fight), so whoever lands on the stair stands on the stone they see. The last, low tread is below the
            // kill height and only meets the plaza.
            int i = 0;
            void Tread(float near, float far, float y, float bottom)
            {
                batch.Add(cube, stone, new Vector3(0, (y + bottom) / 2, -(near + far) / 2), Quaternion.identity, new Vector3(2.5f, y - bottom, far - near),
                    true, -1, new Vector4(0, -.25f, (i++ % 3 - 1) * .04f, 0));
            }
            for (int k = 0; k < Tiers; k++)
                Tread(Half(k - 1) - .02f, Half(k) + .02f, Top(k) + .02f, Top(k) - 1.2f);
            Tread(Half(Tiers - 1), -bottomZ, Top(Tiers - 1) - .5f, Plaza - .4f);
            // Balustrades (alfardas) beside the stair. The upper end starts on tier 0 in front of the disk's rim
            // (radius 4.6), so the turning stone never cuts through it; the lower end runs into the serpent heads.
            Vector3 upper = new(0, Top(0) + .3f, -Half(-1) - .75f), lower = new(0, bottomY + .08f, bottomZ - .15f);
            float slope = Mathf.Atan2(upper.y - lower.y, upper.z - lower.z) * Mathf.Rad2Deg;
            float length = Vector3.Distance(upper, lower);
            for (int side = -1; side <= 1; side += 2)
            {
                // A negative pitch tilts the slab's +z end up, so it rises toward the pyramid with the stair.
                Vector3 mid = (upper + lower) / 2 + Vector3.right * (side * 1.55f);
                batch.Add(cube, stone, mid, Quaternion.Euler(-slope, 0, 0), new Vector3(.62f, .9f, length), true, -1, new Vector4(.05f, -.4f, -.04f, 0));
                Serpent(batch, stone, jade, new Vector3(side * 1.55f, bottomY + .55f, bottomZ - .55f));
            }
            batch.Build(parent, "Escalinata");
        }

        // A feathered serpent head in stone at the foot of a balustrade: snout, brow, open jaws, fangs, a forked
        // tongue and a crest of feathers.
        private static void Serpent(Decor.Batch batch, Material stone, Material jade, Vector3 at)
        {
            Material red = Visuals.Paint(Visuals.Hex("8E3A2A"), .3f);
            Material fang = Visuals.Paint(Visuals.Hex("D8D0BC"), .35f);
            var extra = new Vector4(.1f, -.5f, .05f, 0);
            batch.Add(MeshKit.RoundedBox(new Vector3(1, .8f, 1.2f), .25f, 3), stone, at + new Vector3(0, .15f, 0), Quaternion.identity, Vector3.one, true, -1, extra);
            batch.Add(MeshKit.RoundedBox(new Vector3(.9f, .3f, .85f), .12f, 3), stone, at + new Vector3(0, -.32f, -.45f), Quaternion.Euler(10, 0, 0), Vector3.one, true, -1, extra);
            batch.Add(MeshKit.RoundedBox(new Vector3(1.05f, .22f, .6f), .08f, 3), stone, at + new Vector3(0, .6f, .1f), Quaternion.Euler(-12, 0, 0), Vector3.one, true, -1, extra);
            batch.Add(MeshKit.RoundedBox(new Vector3(.75f, .12f, .45f), .05f, 2), red, at + new Vector3(0, -.12f, -.68f), Quaternion.identity, Vector3.one);
            batch.Add(MeshKit.RoundedBox(new Vector3(.08f, .03f, .5f), .01f, 1), red, at + new Vector3(0, -.16f, -1.05f), Quaternion.Euler(0, 0, 0), Vector3.one, false);
            for (int side = -1; side <= 1; side += 2)
            {
                batch.Add(MeshKit.Sphere(12, 8), jade, at + new Vector3(side * .33f, .35f, -.55f), Quaternion.identity, Vector3.one * .17f, false);
                batch.Add(MeshKit.Lathe("colmillo", new[] { new Vector2(0, .5f), new Vector2(.6f, .35f), new Vector2(1, 0) }, 8), fang,
                    at + new Vector3(side * .25f, -.05f, -.72f), Quaternion.Euler(180, 0, 0), new Vector3(.13f, .2f, .13f));
                batch.Add(MeshKit.RoundedBox(new Vector3(.2f, .12f, .5f), .05f, 2), stone, at + new Vector3(side * .38f, .55f, -.35f), Quaternion.Euler(0, side * 12, side * 18),
                    Vector3.one, true, -1, extra);
            }
            for (int f = 0; f < 9; f++)
            {
                float a = (f - 4) * 17;
                batch.Add(MeshKit.RoundedBox(new Vector3(.16f, .7f, .07f), .05f, 2), stone,
                    at + Quaternion.Euler(0, 0, a) * new Vector3(0, .75f, 0) + new Vector3(0, .1f, .5f), Quaternion.Euler(-15, 0, a), Vector3.one, true, -1, extra);
            }
        }

        // The braziers stand on the corners of the top platform, outside the disk, where a fighter swept off it
        // lands; TempleStage gives them colliders from these numbers. BrazierRim is the pedestal height (1.05 x 1.2).
        public const float BrazierRim = 1.26f;
        public static Quaternion BrazierTurn(int i) => Quaternion.Euler(0, i * 90 + 45, 0);
        public static Vector3 BrazierAt(int i) => BrazierTurn(i) * new Vector3(0, Top(-1), 5.55f);

        // Spiked ceramic braziers on carved pedestals at the corners of the top platform.
        public static List<Vector3> Braziers(Transform parent, Material stone)
        {
            var batch = new Decor.Batch();
            Material clay = Visuals.Surface(Surfaces.Concrete(Visuals.Hex("6E3A26"), 3, .5f, .3f, .6f), new Vector2(2, 1), null, .5f);
            Material coals = Visuals.Glow(Visuals.Hex("E8480E"), .6f, Visuals.Hex("140804"));
            Mesh pedestal = MeshKit.Lathe("templo-pedestal", new[]
            {
                new Vector2(0, .36f), new Vector2(.12f, .36f), new Vector2(.16f, .29f), new Vector2(.85f, .25f), new Vector2(.9f, .3f),
                new Vector2(1.02f, .33f), new Vector2(1.05f, 0)
            }, 16);
            Mesh bowl = MeshKit.Lathe("templo-brasero", MeshKit.SmoothProfile(new[]
            {
                new Vector2(0, .12f), new Vector2(.1f, .2f), new Vector2(.28f, .38f), new Vector2(.42f, .46f), new Vector2(.46f, .5f), new Vector2(.44f, .44f)
            }), 20);
            Mesh spike = MeshKit.Lathe("templo-pua", new[] { new Vector2(0, .5f), new Vector2(.7f, .3f), new Vector2(1, 0) }, 6);
            var fires = new List<Vector3>();
            for (int i = 0; i < 4; i++)
            {
                Vector3 at = BrazierAt(i);
                batch.Add(pedestal, stone, at, Quaternion.identity, new Vector3(1, 1.2f, 1), true, -1, new Vector4(.1f, -.6f, 0, 0));
                Vector3 rim = at + Vector3.up * BrazierRim;
                batch.Add(bowl, clay, rim, Quaternion.identity, Vector3.one * 1.05f);
                for (int s = 0; s < 10; s++)
                {
                    Quaternion around = Quaternion.Euler(0, s * 36, 0);
                    batch.Add(spike, clay, rim + around * new Vector3(0, .3f, .42f), around * Quaternion.Euler(80, 0, 0), new Vector3(.08f, .14f, .08f));
                }
                batch.Add(MeshKit.Rock(3160 + i, .5f, 1, .6f), coals, rim + Vector3.up * .33f, Quaternion.Euler(0, i * 40, 0), new Vector3(.54f, .16f, .54f), false);
                fires.Add(rim + Vector3.up * .55f);
            }
            batch.Build(parent, "Braseros");
            return fires;
        }

        // ---------- Jungle ----------

        private static Rect Cell(int index) => new((index % 2) * .5f + .003f, (index / 2) * .5f + .003f, .494f, .494f);

        // Four cells: fern frond, palm frond, broad tropical leaves, heart-shaped vine leaves.
        public static Texture2D SelvaAtlas() => StrataKit.Cached("selva-atlas", () =>
        {
            const int size = 1024, half = 512;
            var pixels = new Color[size * size];
            Color[] backgrounds = { new(.14f, .24f, .12f, 0), new(.2f, .3f, .14f, 0), new(.12f, .24f, .12f, 0), new(.16f, .28f, .12f, 0) };
            for (int y = 0; y < size; y++)
                for (int x = 0; x < size; x++)
                    pixels[y * size + x] = backgrounds[(y / half) * 2 + x / half];
            Parallel.For(0, 4, cell =>
            {
                var p = new StrataKit.Painter(pixels, size, (cell % 2) * half, (cell / 2) * half, half, 3200 + cell);
                switch (cell)
                {
                    case 0: Frond(p, .2f, .022f, new Color(.13f, .26f, .1f), new Color(.32f, .5f, .2f), 1.2f); break;
                    case 1: Frond(p, .26f, .014f, new Color(.18f, .3f, .12f), new Color(.45f, .55f, .26f), 1.55f); break;
                    case 2: BroadLeaves(p); break;
                    default: HeartLeaves(p); break;
                }
            });
            var result = new Color32[pixels.Length];
            for (int i = 0; i < pixels.Length; i++)
            {
                Color c = pixels[i];
                result[i] = new Color32(Surfaces.Byte(c.r), Surfaces.Byte(c.g), Surfaces.Byte(c.b), Surfaces.Byte(c.a));
            }
            return StrataKit.Cutout("Hojas de la selva", size, result);
        });

        // A pinnate frond from its base (left) to its tip (right): paired leaflets that shorten toward the tip.
        private static void Frond(StrataKit.Painter p, float leaflet, float width, Color dark, Color light, float angle)
        {
            Vector2 Rachis(float t) => new(.03f + t * .94f, .5f + Mathf.Sin(t * 2.4f) * .04f);
            for (int i = 0; i < 40; i++)
                p.Line(Rachis(i / 40f), Rachis((i + 1) / 40f), 2.4f - i * .04f, 2.4f - (i + 1) * .04f, dark * .8f, dark);
            for (float t = .06f; t < .99f; t += .022f)
            {
                Vector2 at = Rachis(t);
                Vector2 tangent = (Rachis(t + .01f) - at).normalized;
                float baseAngle = Mathf.Atan2(tangent.y, tangent.x);
                float l = leaflet * (1 - t * .75f) * (.85f + p.R() * .3f) * Mathf.Min(1, t * 6);
                for (int side = -1; side <= 1; side += 2)
                {
                    float a = baseAngle + side * angle * (.85f + p.R() * .2f);
                    Vector2 center = at + new Vector2(Mathf.Cos(a), Mathf.Sin(a)) * l * .5f;
                    Color c = Color.Lerp(dark, light, .3f + p.R() * .5f + (side > 0 ? .1f : 0));
                    p.Leaf(center, a, l, width * (1 - t * .3f), c);
                }
            }
        }

        private static void BroadLeaves(StrataKit.Painter p)
        {
            var origin = new Vector2(.5f, .06f);
            for (int i = 0; i < 9; i++)
            {
                float a = Mathf.PI / 2 + (i - 4) * .3f + (p.R() - .5f) * .2f;
                float l = .36f + p.R() * .14f;
                Vector2 dir = new(Mathf.Cos(a), Mathf.Sin(a));
                p.Line(origin, origin + dir * l * .35f, 2.2f, 1.4f, new Color(.2f, .3f, .14f), new Color(.24f, .36f, .16f));
                Color c = Color.Lerp(new Color(.1f, .22f, .1f), new Color(.24f, .42f, .18f), p.R());
                p.Leaf(origin + dir * l * .78f, a, l, .17f + p.R() * .06f, c);
            }
        }

        private static void HeartLeaves(StrataKit.Painter p)
        {
            Vector2 Vine(float t) => new(.5f + Mathf.Sin(t * 5) * .08f, .03f + t * .94f);
            for (int i = 0; i < 30; i++)
                p.Line(Vine(i / 30f), Vine((i + 1) / 30f), 1.8f, 1.6f, new Color(.22f, .3f, .14f), new Color(.22f, .3f, .14f));
            for (int i = 0; i < 12; i++)
            {
                float t = .08f + i * .075f;
                float side = i % 2 == 0 ? 1 : -1;
                float a = side > 0 ? -.4f : Mathf.PI + .4f;
                float l = .2f + p.R() * .08f;
                Vector2 at = Vine(t) + new Vector2(Mathf.Cos(a), Mathf.Sin(a)) * l * .55f;
                Color c = Color.Lerp(new Color(.12f, .26f, .1f), new Color(.3f, .48f, .2f), p.R());
                p.Leaf(at, a, l, l * .8f, c);
            }
        }

        private static readonly Dictionary<string, (Mesh, Mesh)> plants = new();

        // A frond bent once along its length, mapped base to tip along the cell's horizontal axis.
        private static void Frond(StrataKit.Builder b, Vector3 at, Vector3 dir, float length, float width, float droop, Rect uv, Vector3 crown)
        {
            Vector3 side = Vector3.Cross(Vector3.up, dir).normalized;
            if (side.sqrMagnitude < .01f)
                side = Vector3.right;
            Vector3 mid = at + dir * length * .5f;
            Vector3 down = (dir + Vector3.down * droop).normalized;
            var half = new Rect(uv.x, uv.y, uv.width * .5f, uv.height);
            var rest = new Rect(uv.x + uv.width * .5f, uv.y, uv.width * .5f, uv.height);
            StrataKit.Card(b, at, mid - at, side * width, half, crown, .55f, false);
            StrataKit.Card(b, mid, down * length * .5f, side * width * .9f, rest, crown, .55f, false);
        }

        // Ceiba (yaxché): a massive pale trunk on buttress roots, tiers of near-horizontal limbs and a flat crown.
        private static (Mesh wood, Mesh leaves) Ceiba(int variant)
        {
            string key = $"ceiba-{variant}";
            if (plants.TryGetValue(key, out var found))
                return found;
            var r = new System.Random(3300 + variant * 7);
            float R() => (float)r.NextDouble();
            var wood = new List<MeshKit.Part>();
            const float height = 15;
            var trunk = new[] { new Vector3(0, -.6f, 0), new Vector3(.2f, 5, .1f), new Vector3(.1f, 10, -.2f), new Vector3(.3f, height, 0) };
            wood.Add(new MeshKit.Part(MeshKit.Tube($"ceiba-tronco-{variant}", trunk, 1.05f, 12, .55f), Matrix4x4.identity));
            for (int i = 0; i < 6; i++)
            {
                float a = (i * 60 + R() * 25) * Mathf.Deg2Rad;
                var dir = new Vector3(Mathf.Cos(a), 0, Mathf.Sin(a));
                var root = new[] { dir * .4f + Vector3.up * 3.2f, dir * 1.3f + Vector3.up * 1.2f, dir * 2.6f + Vector3.up * .2f, dir * 3.4f + Vector3.down * .3f };
                wood.Add(new MeshKit.Part(MeshKit.Tube($"ceiba-raiz-{variant}-{i}", root, .38f, 6, .08f), Matrix4x4.TRS(Vector3.zero, Quaternion.identity, new Vector3(1, 1, 1))));
            }
            var b = new StrataKit.Builder();
            Rect leaves = Cell(2);
            var crown = new Vector3(0, height + 2, 0);
            for (int tier = 0; tier < 2; tier++)
            {
                int limbs = 5 + r.Next(2);
                float y = height - 2 + tier * 2.6f;
                for (int i = 0; i < limbs; i++)
                {
                    float a = (i * 360f / limbs + R() * 30 + tier * 25) * Mathf.Deg2Rad;
                    var dir = new Vector3(Mathf.Cos(a), 0, Mathf.Sin(a));
                    float reach = (tier == 0 ? 8 : 5.5f) * (.8f + R() * .3f);
                    var limb = new[] { new Vector3(0, y, 0), dir * reach * .45f + Vector3.up * (y + .6f), dir * reach + Vector3.up * (y + 1.6f) };
                    wood.Add(new MeshKit.Part(MeshKit.Tube($"ceiba-rama-{variant}-{tier}-{i}", limb, .32f, 7, .1f), Matrix4x4.identity));
                    Vector3 end = limb[2];
                    for (int c = 0; c < 14; c++)
                    {
                        Vector3 at = end + Vector3.Scale(new Vector3(R() - .5f, R() - .5f, R() - .5f), new Vector3(5, 1.4f, 5));
                        Quaternion turn = Quaternion.Euler(-60 - R() * 30, R() * 360, 0);
                        float s = 2.2f + R() * 1.2f;
                        StrataKit.Card(b, at - turn * Vector3.up * s * .5f, turn * Vector3.up * s, turn * Vector3.right * s, leaves, crown, .7f);
                    }
                }
            }
            var result = (MeshKit.Combine(wood, key), b.Build(key + "-hojas", false));
            plants[key] = result;
            return result;
        }

        // A cohune palm: a slender ringed trunk leaning and curving, and a crown of arching fronds.
        private static (Mesh wood, Mesh leaves) Palm(int variant)
        {
            string key = $"palma-{variant}";
            if (plants.TryGetValue(key, out var found))
                return found;
            var r = new System.Random(3400 + variant * 5);
            float R() => (float)r.NextDouble();
            float height = 10 + R() * 3, lean = (R() - .5f) * 2.4f;
            var path = new Vector3[7];
            for (int i = 0; i < path.Length; i++)
            {
                float t = i / 6f;
                path[i] = new Vector3(lean * t * t, -.4f + t * (height + .4f), lean * .3f * t * t);
            }
            Mesh trunk = MeshKit.Tube($"palma-tronco-{variant}", path, .26f, 8, .2f);
            var b = new StrataKit.Builder();
            Vector3 top = path[^1];
            int fronds = 15 + r.Next(4);
            for (int i = 0; i < fronds; i++)
            {
                float a = (i * 360f / fronds + R() * 20) * Mathf.Deg2Rad;
                float rise = (R() * 50 - 15) * Mathf.Deg2Rad;
                var dir = new Vector3(Mathf.Cos(a) * Mathf.Cos(rise), Mathf.Sin(rise), Mathf.Sin(a) * Mathf.Cos(rise));
                Frond(b, top, dir, 4.6f + R() * 1.4f, 1.5f, .9f + R() * .5f, Cell(1), top);
            }
            var result = (trunk, b.Build(key + "-hojas", false));
            plants[key] = result;
            return result;
        }

        // A ramón or chicozapote: straight trunk and a rounded crown of broad-leaf clusters.
        private static (Mesh wood, Mesh leaves) Broadleaf(int variant)
        {
            string key = $"ramon-{variant}";
            if (plants.TryGetValue(key, out var found))
                return found;
            var r = new System.Random(3500 + variant * 3);
            float R() => (float)r.NextDouble();
            var wood = new List<MeshKit.Part>();
            float height = 11 + R() * 4;
            var stem = new[] { new Vector3(0, -.4f, 0), new Vector3((R() - .5f) * .6f, height * .5f, (R() - .5f) * .6f), new Vector3((R() - .5f), height * .75f, (R() - .5f)) };
            wood.Add(new MeshKit.Part(MeshKit.Tube($"ramon-tronco-{variant}", stem, .4f, 8, .22f), Matrix4x4.identity));
            var b = new StrataKit.Builder();
            var crown = new Vector3(0, height * .82f, 0);
            for (int i = 0; i < 5; i++)
            {
                float a = (i * 72 + R() * 30) * Mathf.Deg2Rad;
                Vector3 end = crown + new Vector3(Mathf.Cos(a) * 3, R() * 2 - .5f, Mathf.Sin(a) * 3);
                wood.Add(new MeshKit.Part(MeshKit.Tube($"ramon-rama-{variant}-{i}", new[] { stem[2], Vector3.Lerp(stem[2], end, .5f) + Vector3.up * .6f, end }, .18f, 6, .06f), Matrix4x4.identity));
                for (int c = 0; c < 13; c++)
                {
                    Vector3 at = end + new Vector3(R() - .5f, R() - .5f, R() - .5f) * 3.6f;
                    Quaternion turn = Quaternion.Euler((R() - .5f) * 120, R() * 360, 0);
                    float s = 2 + R() * .9f;
                    StrataKit.Card(b, at - turn * Vector3.up * s * .5f, turn * Vector3.up * s, turn * Vector3.right * s, Cell(2), crown, .75f);
                }
            }
            var result = (MeshKit.Combine(wood, key), b.Build(key + "-hojas", false));
            plants[key] = result;
            return result;
        }

        // A clump of ground ferns arching out from the centre.
        private static Mesh Fern(int variant)
        {
            string key = $"helecho-{variant}";
            if (plants.TryGetValue(key, out var found))
                return found.Item2;
            var r = new System.Random(3600 + variant);
            var b = new StrataKit.Builder();
            int fronds = 9 + variant % 3;
            for (int i = 0; i < fronds; i++)
            {
                float a = (i * 360f / fronds + (float)r.NextDouble() * 25) * Mathf.Deg2Rad;
                float rise = (25 + (float)r.NextDouble() * 35) * Mathf.Deg2Rad;
                var dir = new Vector3(Mathf.Cos(a) * Mathf.Cos(rise), Mathf.Sin(rise), Mathf.Sin(a) * Mathf.Cos(rise));
                Frond(b, Vector3.up * .05f, dir, 1.1f + (float)r.NextDouble() * .5f, .55f, .8f, Cell(0), Vector3.up * .3f);
            }
            Mesh mesh = b.Build(key, false);
            plants[key] = (null, mesh);
            return mesh;
        }

        // Undergrowth: broad leaves (philodendron, heliconia) on short stems.
        private static Mesh Understory(int variant)
        {
            string key = $"sotobosque-{variant}";
            if (plants.TryGetValue(key, out var found))
                return found.Item2;
            var r = new System.Random(3700 + variant);
            var b = new StrataKit.Builder();
            for (int c = 0; c < 7; c++)
            {
                Quaternion turn = Quaternion.Euler(-(float)r.NextDouble() * 35, (float)r.NextDouble() * 360, 0);
                float s = 1.1f + (float)r.NextDouble() * .6f;
                StrataKit.Card(b, Vector3.down * .05f, turn * Vector3.up * s, turn * Vector3.right * s, Cell(c % 3 == 0 ? 3 : 2), Vector3.up * .5f, .6f);
            }
            Mesh mesh = b.Build(key, false);
            plants[key] = (null, mesh);
            return mesh;
        }

        internal sealed class JungleMaterials
        {
            public Material Bark, PalmTrunk, Leaves, Fronds, Ferns, Vine, Stone, Floor;
        }

        public static JungleMaterials Jungle(Material stone, Material floor)
        {
            Texture2D atlas = SelvaAtlas();
            Surface palm = Surfaces.Bake("templo-palma", 256, 1, (float u, float v, ref Texel t) =>
            {
                float ring = Mathf.Abs(Mathf.Repeat(v * 9 + Surfaces.Fbm(u, v, 3, 2, 3410, 2) * .3f, 1) - .5f) * 2;
                float fiber = Surfaces.Fbm(u, v, 24, 3, 3411, 3);
                t.Color = new Color(.36f, .33f, .27f) * (.62f + ring * .45f + fiber * .15f);
                t.Height = ring * .01f + fiber * .002f;
                t.Smoothness = .12f;
            });
            return new JungleMaterials
            {
                Bark = Visuals.Surface(Surfaces.Bark(Visuals.Hex("7A776C"), 3301, 2), new Vector2(3, .5f)),
                PalmTrunk = Visuals.Surface(palm, new Vector2(2, 1)),
                Leaves = Visuals.Foliage(atlas, new Color(.95f, 1, .95f), .42f),
                Fronds = Visuals.Foliage(atlas, new Color(1, 1, .92f), .42f),
                Ferns = Visuals.Foliage(atlas, new Color(.9f, 1.05f, .9f), .42f),
                Vine = Visuals.Surface(Surfaces.Bark(Visuals.Hex("4A4232"), 3302, .6f), new Vector2(1, 2)),
                Stone = stone,
                Floor = floor
            };
        }

        public static float GroundAt(float x, float z) =>
            Plaza + StrataKit.Fbm(x * .03f + 7, z * .03f, 3120) * 1.6f * StrataKit.Smooth(20, 34, Mathf.Max(Mathf.Abs(x), Mathf.Abs(z)));

        // The jungle floor and plaza, trees in rings around the pyramid (kept low on the camera side), ferns and
        // undergrowth, lianas hanging from the canopy, and strangler-fig roots spilling over the lower tiers.
        public static void Selva(Transform parent, JungleMaterials m)
        {
            // Floor: overgrown paving near the pyramid, soil and litter beyond.
            var floor = new StrataKit.Builder();
            const int cells = 90;
            const float size = 180;
            for (int j = 0; j <= cells; j++)
                for (int i = 0; i <= cells; i++)
                {
                    float x = (i / (float)cells - .5f) * size, z = (j / (float)cells - .5f) * size;
                    float ring = Mathf.Max(Mathf.Abs(x), Mathf.Abs(z));
                    floor.Add(new Vector3(x, GroundAt(x, z) - (ring < 14.6f ? .4f : 0), z), new Vector4(0, ring < 20 ? -.1f : .4f, 0, 0));
                }
            floor.Grid(0, cells + 1, cells + 1);
            Visuals.Mesh("Suelo de la selva", floor.Build("templo-suelo"), parent, Vector3.zero, Vector3.one, m.Floor);

            var near = new Dictionary<(int, int, bool), Decor.Batch>();
            Decor.Batch At(Vector3 p, out bool shadows)
            {
                shadows = new Vector2(p.x, p.z).magnitude < 45;
                var key = (Mathf.FloorToInt(p.x / 40), Mathf.FloorToInt(p.z / 40), shadows);
                if (!near.TryGetValue(key, out Decor.Batch batch))
                    near[key] = batch = new Decor.Batch();
                return batch;
            }
            var random = new System.Random(3800);
            float R() => (float)random.NextDouble();
            // Trees.
            for (int i = 0; i < 320; i++)
            {
                float angle = R() * Mathf.PI * 2, distance = 20 + Mathf.Pow(R(), .9f) * 50;
                var foot = new Vector3(Mathf.Sin(angle) * distance, 0, Mathf.Cos(angle) * distance);
                // Keep the space between the camera and the pyramid clear of tall trunks.
                if (foot.z < -9 && Mathf.Abs(foot.x) < 20)
                    continue;
                foot.y = GroundAt(foot.x, foot.z);
                Decor.Batch batch = At(foot, out bool shadows);
                float roll = R(), yaw = R() * 360;
                Quaternion turn = Quaternion.Euler(0, yaw, 0);
                // Close to the plaza the trees are younger and lower so their crowns stay in view.
                float young = StrataKit.Smooth(34, 22, distance);
                if (distance < 30 && roll >= .16f)
                    roll = .6f;
                if (roll < .16f)
                {
                    var (wood, leaves) = Ceiba(random.Next(3));
                    float s = .9f + R() * .35f;
                    batch.Add(wood, m.Bark, foot, turn, Vector3.one * s, shadows);
                    batch.Add(leaves, m.Leaves, foot, turn, Vector3.one * s, shadows);
                }
                else if (roll < .56f)
                {
                    var (wood, leaves) = Palm(random.Next(5));
                    float s = (.8f + R() * .4f) * (1 - young * .5f);
                    batch.Add(wood, m.PalmTrunk, foot, turn, Vector3.one * s, shadows);
                    batch.Add(leaves, m.Fronds, foot, turn, Vector3.one * s, shadows);
                }
                else
                {
                    var (wood, leaves) = Broadleaf(random.Next(4));
                    float s = (.85f + R() * .4f) * (1 - young * .35f);
                    batch.Add(wood, m.Bark, foot, turn, Vector3.one * s, shadows);
                    batch.Add(leaves, m.Leaves, foot, turn, Vector3.one * s, shadows);
                }
            }
            // Ferns and undergrowth on the floor, thicker away from the plaza; ferns on the lower terraces.
            for (int i = 0; i < 1100; i++)
            {
                float x = (R() - .5f) * 120, z = (R() - .5f) * 120;
                float ring = Mathf.Max(Mathf.Abs(x), Mathf.Abs(z));
                if (ring < 14.4f || (ring < 18 && R() < .5f))
                    continue;
                var foot = new Vector3(x, GroundAt(x, z), z);
                Decor.Batch batch = At(foot, out _);
                float roll = R();
                if (roll < .5f)
                    batch.Add(Fern(random.Next(4)), m.Ferns, foot, Quaternion.Euler(0, R() * 360, 0), Vector3.one * (.9f + R() * .9f), false);
                else if (roll < .9f || ring < 22)
                    batch.Add(Understory(random.Next(4)), m.Leaves, foot, Quaternion.Euler(0, R() * 360, 0), Vector3.one * (1 + R() * 1.2f), false);
                else
                {
                    // Young palms in the understory.
                    var (wood, leaves) = Palm(random.Next(5));
                    float s = .28f + R() * .18f;
                    Quaternion turn = Quaternion.Euler(0, R() * 360, 0);
                    batch.Add(wood, m.PalmTrunk, foot, turn, Vector3.one * s, false);
                    batch.Add(leaves, m.Fronds, foot, turn, Vector3.one * s, false);
                }
            }
            for (int k = 2; k < Tiers; k++)
            {
                float h = Half(k), inner = Half(k - 1), top = Top(k);
                int count = 6 + k * 4;
                for (int i = 0; i < count; i++)
                {
                    int side = random.Next(4);
                    float along = (R() * 2 - 1) * (h - .5f);
                    // The front stair stays clear.
                    if (side == 0 && Mathf.Abs(along) < 2.2f)
                        continue;
                    Quaternion turn = Quaternion.Euler(0, side * 90, 0);
                    Vector3 at = turn * new Vector3(along, top, -(inner + .25f + R() * (h - inner - .5f)));
                    Decor.Batch batch = At(at, out _);
                    batch.Add(Fern(random.Next(4)), m.Ferns, at, Quaternion.Euler(0, R() * 360, 0), Vector3.one * (.35f + R() * .3f), false);
                }
            }
            // Strangler-fig roots spilling over the back corners and down the sides to the plaza.
            for (int i = 0; i < 16; i++)
            {
                int side = 1 + random.Next(3);
                Quaternion turn = Quaternion.Euler(0, side * 90, 0);
                float along = (R() * 2 - 1) * 9;
                int start = 3 + random.Next(3);
                var path = new List<Vector3>();
                float wobble = R() * 10;
                for (int k = start; k < Tiers; k++)
                {
                    float h = Half(k), top = Top(k);
                    float x = along + Mathf.Sin(k * 1.3f + wobble) * .5f;
                    path.Add(turn * new Vector3(x, top + .08f, -(Half(k - 1) + .2f)));
                    path.Add(turn * new Vector3(x + .1f, top + .06f, -(h - .05f)));
                    path.Add(turn * new Vector3(x + .15f, top - .55f, -(h + .02f)));
                }
                Vector3 last = path[^1];
                path.Add(last + turn * new Vector3(.3f, -.9f, -.6f));
                path.Add(new Vector3(last.x, Plaza - .2f, last.z) + turn * new Vector3(.6f, 0, -1.8f));
                Decor.Batch batch = At(path[0], out bool shadows);
                batch.Add(MeshKit.Tube($"raiz-matapalo-{i}", path.ToArray(), .11f + R() * .07f, 6, .05f), m.Vine, Vector3.zero, Quaternion.identity, Vector3.one, shadows);
            }
            // Lianas from the canopy.
            for (int i = 0; i < 26; i++)
            {
                float angle = .5f + i * .22f + R() * .1f;
                float distance = 18 + R() * 6;
                var top = new Vector3(Mathf.Sin(angle) * distance, 4 + R() * 5, Mathf.Cos(angle) * distance + 6);
                if (top.z < -8)
                    continue;
                float drop = 6 + R() * 6;
                var path = new[] { top, top + new Vector3(.4f, -drop * .35f, .3f), top + new Vector3(-.3f, -drop * .7f, .5f), top + new Vector3(.2f, -drop, .2f) };
                Decor.Batch batch = At(top, out _);
                batch.Add(MeshKit.Tube($"liana-{i}", path, .03f, 5, .02f), m.Vine, Vector3.zero, Quaternion.identity, Vector3.one, false);
                for (int l = 1; l < 4; l++)
                    batch.Add(Understory(3), m.Leaves, path[l], Quaternion.Euler(0, R() * 360, 180), Vector3.one * .45f, false);
            }
            foreach (var pair in near)
                pair.Value.Build(parent, "Selva");
        }

        // A ruined temple behind the pyramid: a two-tier platform, a chamber with a corbelled doorway, a roof comb,
        // fallen blocks and a stela, all half swallowed by the jungle.
        public static void Ruin(Transform parent, Material stone, Material glyphs, JungleMaterials m, Vector3 at, float yaw)
        {
            var batch = new Decor.Batch();
            Mesh cube = Cube();
            Quaternion turn = Quaternion.Euler(0, yaw, 0);
            var extra = new Vector4(.05f, -.2f, 0, 0);
            void Block(Vector3 local, Vector3 size, float tilt = 0) =>
                batch.Add(cube, stone, at + turn * local, turn * Quaternion.Euler(0, 0, tilt), size, true, -1, extra);
            Block(new Vector3(0, 1, 0), new Vector3(14, 2, 10));
            Block(new Vector3(0, 2.75f, .5f), new Vector3(11, 1.5f, 7.5f));
            // Chamber walls around a doorway.
            Block(new Vector3(-3.1f, 5, .8f), new Vector3(3.6f, 3, 4.2f));
            Block(new Vector3(3.1f, 5, .8f), new Vector3(3.6f, 3, 4.2f));
            Block(new Vector3(0, 5.6f, 2.4f), new Vector3(2.8f, 1.8f, 1));
            Block(new Vector3(0, 6.9f, .8f), new Vector3(9.6f, .9f, 4.6f));
            // Corbelled lintel above the door.
            Block(new Vector3(0, 6.2f, -.9f), new Vector3(2.9f, .5f, .9f));
            // Roof comb with openings, partly fallen.
            for (int i = -2; i <= 2; i++)
                if (i != 1)
                    Block(new Vector3(i * 1.5f, 8.6f + (i == 2 ? -.4f : 0), .9f), new Vector3(1, 2.6f - (i == 2 ? .8f : 0), .6f), i == 2 ? 8 : 0);
            Block(new Vector3(-.75f, 10.1f, .9f), new Vector3(3.6f, .5f, .6f));
            // Stair up the platform.
            for (int s = 0; s < 6; s++)
                Block(new Vector3(0, .35f + s * .62f, -5.1f + s * .5f), new Vector3(3.6f, .7f, 1));
            // Fallen blocks and a stela in front.
            var random = new System.Random(3900);
            for (int i = 0; i < 9; i++)
            {
                var p = new Vector3(((float)random.NextDouble() - .5f) * 16, .3f, -6 - (float)random.NextDouble() * 4);
                Block(p, new Vector3(.8f + (float)random.NextDouble() * .8f, .6f, .6f + (float)random.NextDouble() * .6f), ((float)random.NextDouble() - .5f) * 30);
            }
            batch.Add(MeshKit.RoundedBox(new Vector3(1.2f, 3, .5f), .08f, 2), glyphs, at + turn * new Vector3(4.5f, 1.4f, -7.5f), turn * Quaternion.Euler(-4, 10, 3), Vector3.one);
            // The jungle on top: ferns and shrubs on the platforms and roof, a young tree on the roof comb.
            (Vector3 local, float size)[] plants =
            {
                (new Vector3(-5.5f, 2, -3.5f), 1.2f), (new Vector3(5.8f, 2, -2.8f), 1.4f), (new Vector3(-4.6f, 3.5f, 3.2f), 1), (new Vector3(4.2f, 3.5f, 3.6f), 1.1f),
                (new Vector3(-3.6f, 7.35f, .2f), .8f), (new Vector3(3.5f, 7.35f, 1.6f), .9f), (new Vector3(.6f, 7.35f, -.6f), .7f), (new Vector3(6.4f, 2, 3.4f), 1.3f)
            };
            for (int i = 0; i < plants.Length; i++)
            {
                Vector3 p = at + turn * plants[i].local;
                batch.Add(i % 2 == 0 ? Fern(i % 4) : Understory(i % 4), i % 2 == 0 ? m.Ferns : m.Leaves, p, Quaternion.Euler(0, i * 47, 0),
                    Vector3.one * plants[i].size, false);
            }
            var (wood, leaves) = Broadleaf(1);
            batch.Add(wood, m.Bark, at + turn * new Vector3(2.6f, 7.3f, 1.4f), turn, Vector3.one * .32f);
            batch.Add(leaves, m.Leaves, at + turn * new Vector3(2.6f, 7.3f, 1.4f), turn, Vector3.one * .32f);
            batch.Build(parent, "Templo en ruinas");
        }
    }
}
