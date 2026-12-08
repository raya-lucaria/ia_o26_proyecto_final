using System;
using System.Collections.Generic;
using UnityEngine;

namespace GangFight
{
    // What a dough fighter wears. Clothes are cut from the body's own shape and bend with it; Crown pieces (hair, mustaches)
    // sit on the head, and Dress hangs the small rigid things: hats, buckles, buttons, flowers and face paint.
    internal sealed class Outfit
    {
        public string Name;
        public Paint Skin, Head, Eyes;
        public Garment[] Clothes = Array.Empty<Garment>(), Crown = Array.Empty<Garment>();
        public Action<Dresser> Dress;
        // Resting tilt of the hat (degrees: pitch, yaw, roll).
        public Vector3 HatTilt;
        // Lobby customization. A color choice recolors the main garment paints (each a little darker or lighter than the
        // chosen color: shade < 0 darkens, > 0 lightens) with one of five Variants; a tone choice replaces the Skin paint
        // with one of five Tones (by default the common dough tones). Choice 0 keeps the original.
        public (Paint paint, float shade)[] Main;
        public string[] Variants, Tones;

        public Color Swatch(int color) => color <= 0 ? Main[0].paint.Color : Visuals.Hex(Variants[(color - 1) % Variants.Length]);
        public Color ToneSwatch(int tone) => tone <= 0 ? Skin.Color : Visuals.Hex((Tones ?? Outfits.DoughTones)[(tone - 1) % 5]);

        // Paints to swap for a costume choice.
        public Dictionary<Paint, Paint> Recolor(int color, int tone)
        {
            var swaps = new Dictionary<Paint, Paint>();
            if (color > 0)
            {
                Color chosen = Swatch(color);
                foreach (var (paint, shade) in Main)
                    swaps[paint] = new Paint(shade < 0 ? Color.Lerp(chosen, Color.black, -shade) : Color.Lerp(chosen, Color.white, shade), paint.Finish);
            }
            if (tone > 0)
                swaps[Skin] = new Paint(ToneSwatch(tone), Skin.Finish);
            return swaps;
        }
    }

    // Cutting clothes out of the body: every function is a signed distance in metres where negative keeps the cloth.
    internal static class Tailor
    {
        public static Func<Vector3, float> Layer(float thickness, Func<Vector3, float> keep, float edge = .012f) =>
            p => Clay.Max(DoughBody.Skin(p) - thickness, keep(p), edge);

        public static float Between(float value, float from, float to) => Mathf.Max(from - value, value - to);

        // Distance along the arm from the shoulder (grows past the wrist into the hand).
        public static float Along(Vector3 p)
        {
            p.x = Mathf.Abs(p.x);
            return Vector3.Dot(p - DoughBody.Shoulder(1), DoughBody.ArmAxis(1));
        }

        // Negative where the trunk (or a leg) is nearer than the arm.
        public static float OffArm(Vector3 p)
        {
            p.x = Mathf.Abs(p.x);
            return (DoughBody.Trunk(p) - DoughBody.Arm(p)) * .5f;
        }

        // Keeps the whole trunk and the arm down to a length: a shirt with sleeves.
        public static float Sleeve(Vector3 p, float length) => Mathf.Min(OffArm(p), Along(p) - length);
        // Only a stretch of the arm: cuffs, gloves, elbow pads.
        public static float Cuff(Vector3 p, float from, float to) => Mathf.Max(-OffArm(p), Between(Along(p), from, to));

        // Distance from the base of the neck: cuts collars that go around the shoulders.
        public static float Yoke(Vector3 p) => (p - new Vector3(0, 1.33f, 0)).magnitude;

        // A band around the trunk that leaves the hands alone: belts and sashes.
        public static Func<Vector3, float> Belt(float thickness, float from, float to) =>
            Layer(thickness, p => Mathf.Max(Between(p.y, from, to), OffArm(p) + .004f));

        // A frill around the shoulders that opens toward its wavy lower edge.
        public static Func<Vector3, float> Frill(float from, float to, int waves) => p =>
        {
            float reach = Yoke(p), t = Mathf.Clamp01((reach - from) / (to - from));
            float thickness = .02f + t * (.018f + .011f * Mathf.Cos(Mathf.Atan2(p.x, p.z) * waves));
            return Clay.Max(DoughBody.Skin(p) - thickness, Between(reach, from, to), .012f);
        };
    }

    // The eight fighters, original designs on a Mexican theme. Each one reads from the high match camera by its hat or
    // hair and its colors.
    internal static class Outfits
    {
        // Where hats sit, in the head body's space: just above the brow line.
        internal static readonly Vector3 HatPivot = FighterKit.HeadCenter + Vector3.up * FighterKit.HeadRadii.y * .55f;
        private static readonly Paint Ink = new("1A1519", Finish.Eye);
        // Dough tones from light to dark for the lobby's skin choice.
        internal static readonly string[] DoughTones = { "F0D2B4", "DDAA80", "BF8156", "94603F", "6A4430" };

        public static readonly Outfit[] All = { Luchador(), Marinero(), Elotero(), Abuelita(), Futbolista(), Folklorica(), Charro(), Catrina() };

        private static Paint Cloth(string hex) => new(hex, Finish.Cloth);
        private static Paint Dough(string hex) => new(hex, Finish.Skin);
        private static Paint Shiny(string hex) => new(hex, Finish.Shiny);
        private static Paint Metal(string hex) => new(hex, Finish.Metal);

        // A garment between two heights, as wide as it needs to be. Small pieces (cuffs, stripes, trims) are cut finer: they are
        // mostly edge.
        private static Garment Wear(string name, Paint paint, Func<Vector3, float> shape, float bottom, float top, float width = .42f, float cell = 0) => new()
        {
            Name = name, Paint = paint, Shape = shape, Cell = cell > 0 ? cell : top - bottom < .27f ? .0095f : .0125f,
            Min = new Vector3(-width, bottom - .05f, -.4f), Max = new Vector3(width, top + .05f, .44f)
        };

        // A skirt from the waist to the hem, or just a ring of it (ribbons, tiers) between two heights. Pleats deepen and puff
        // stands off toward the bottom.
        private static Garment Skirt(string name, Paint paint, float waist, float hem, float flare, float folds, int pleats, float from, float to, float puff = 0,
            float lift = 0) => new()
        {
            Name = name, Paint = paint, Weights = p => DoughBody.WeighSkirt(p, waist, hem),
            Sheet = () => Clay.Sheet((u, v) =>
            {
                float y = Mathf.LerpUnclamped(to, from, v), t = Mathf.Clamp01((waist - y) / (waist - hem)), turn = u * Mathf.PI * 2;
                float cone = Mathf.Lerp(.25f, flare, Mathf.Pow(t, 1.1f)) / Mathf.Sqrt(Mathf.Sin(turn) * Mathf.Sin(turn) + Mathf.Cos(turn) * Mathf.Cos(turn) / .78f);
                // It hugs the belly and then falls free.
                float radius = Clay.Max(cone, DoughBody.Girth(turn * Mathf.Rad2Deg, Mathf.Max(y, .74f)) + .024f, .05f);
                radius += folds * t * t * Mathf.Cos(turn * pleats) + puff * v + lift;
                return new Vector3(Mathf.Sin(turn) * radius, y, Mathf.Cos(turn) * radius);
            }, pleats * 8, Mathf.CeilToInt((to - from) / .035f) + 1, .013f, true)
        };

        // A cape over the back that opens toward its hem.
        private static Garment Cape(string name, Paint paint, float top, float bottom) => new()
        {
            Name = name, Paint = paint, Weights = DoughBody.WeighCape,
            Sheet = () => Clay.Sheet((u, v) =>
            {
                float side = u * 2 - 1, y = Mathf.LerpUnclamped(top, bottom, v), angle = 180 + side * Mathf.LerpUnclamped(54, 62, v);
                float radius = DoughBody.Girth(angle, Mathf.Max(y, .82f)) + .032f + .1f * v + .014f * v * Mathf.Cos(side * 13);
                return new Vector3(Mathf.Sin(angle * Mathf.Deg2Rad) * radius, y, Mathf.Cos(angle * Mathf.Deg2Rad) * radius);
            }, 40, 20, .016f, false)
        };

        // Something modeled on the head: hair, a mustache.
        private static Garment Grow(string name, Paint paint, Func<Vector3, float> shape, float reach = .48f, float cell = .0115f) => new()
        {
            Name = name, Paint = paint, Shape = shape, Cell = cell,
            Min = FighterKit.HeadCenter - new Vector3(reach, reach + .12f, reach), Max = FighterKit.HeadCenter + new Vector3(reach, reach, reach)
        };

        // ---------- Hair ----------

        // Hair that covers the head above a line running from `front` (over the brow) to `back` (at the nape), in metres from
        // the middle of the head.
        private static float Hair(Vector3 p, float grow, float front, float back)
        {
            Vector3 q = p - FighterKit.HeadCenter;
            float slope = (front - back) / .54f, line = back + (q.z + .28f) * slope;
            float volume = Clay.Egg(p, FighterKit.HeadCenter + new Vector3(0, .006f, -.012f), FighterKit.HeadRadii + Vector3.one * grow);
            return Clay.Max(volume, (line - q.y) / Mathf.Sqrt(1 + slope * slope), .03f);
        }

        // Hair flattened under a hat: nothing grows above the hat's base, which tilts with it.
        private static float Capped(Vector3 p, float hair, float height, float slope)
        {
            Vector3 q = p - FighterKit.HeadCenter;
            return Clay.Max(hair, (q.y - height - q.z * slope) * .97f, .01f);
        }

        private static Func<Vector3, float> Mustache(float size)
        {
            Vector3 On(float azimuth, float elevation, float lift) => FighterKit.OnHead(azimuth, elevation, out _, lift);
            Vector3 a = On(1.5f, -23, .008f), b = On(10, -27, .012f), c = On(19, -26, .012f), d = On(24, -21, .012f);
            return p =>
            {
                p.x = Mathf.Abs(p.x);
                float half = Clay.Min(Clay.Roll(p, a, b, .02f * size, .029f * size), Clay.Roll(p, b, c, .029f * size, .017f * size), .012f);
                return Clay.Min(half, Clay.Roll(p, c, d, .017f * size, .009f * size), .012f);
            };
        }

        // ---------- The fighters ----------

        private static Outfit Luchador()
        {
            Paint skin = Dough("C4855A"), red = Cloth("DD3327"), gold = Metal("F0B429"), yellow = Cloth("FFC53A"), white = Cloth("F5EFE2"), leather = Shiny("2B2430");
            return new Outfit
            {
                Name = "luchador", Head = red, Eyes = Ink, Skin = skin,
                Main = new[] { (red, 0f) }, Variants = new[] { "2F6FE0", "2E9E4F", "2A2933", "FF4F8B", "7A3FC0" },
                Clothes = new[]
                {
                    Wear("cuello", red, Tailor.Layer(.011f, p => Tailor.Yoke(p) - .185f - .022f * Mathf.Cos(Mathf.Atan2(p.x, p.z) * 4)), 1.12f, 1.4f),
                    Wear("mallas", red, Tailor.Layer(.013f, p => Mathf.Max(Tailor.Between(p.y, .47f, .86f), Tailor.OffArm(p))), .47f, .86f),
                    Wear("rodilleras", yellow, Tailor.Layer(.024f, p => Tailor.Between(p.y, .375f, .485f)), .375f, .485f),
                    Wear("botas", white, Tailor.Layer(.015f, p => p.y - .345f), 0, .345f),
                    Wear("suelas", red, Tailor.Layer(.022f, p => p.y - .05f), 0, .05f),
                    Wear("cinto", leather, Tailor.Belt(.021f, .775f, .915f), .775f, .915f),
                    Wear("oro", gold, Tailor.Belt(.029f, .802f, .888f), .802f, .888f),
                    Wear("muñequeras", red, Tailor.Layer(.015f, p => Tailor.Cuff(p, DoughBody.WristAt - .095f, DoughBody.WristAt - .005f)), .85f, 1.15f, .85f),
                    Wear("coderas", yellow, Tailor.Layer(.017f, p => Tailor.Cuff(p, DoughBody.ArmSegment - .05f, DoughBody.ArmSegment + .05f)), .95f, 1.25f, .6f),
                    Cape("capa", yellow, 1.24f, .5f)
                },
                Dress = d =>
                {
                    // The mask: white eye holes ringed in gold, a gold star on the brow, a stripe over the crown and a mouth hole.
                    for (int side = -1; side <= 1; side += 2)
                    {
                        float azimuth = side * Faces.EyeAzimuth;
                        d.Head.Add(FighterKit.Decal($"luchador-ojo{side}", azimuth, Faces.EyeElevation, FighterKit.Ellipse(.074f, .09f), .002f), white);
                        d.Head.Add(FighterKit.Decal($"luchador-aro{side}", azimuth, Faces.EyeElevation, FighterKit.Ellipse(.098f, .115f), .0035f,
                            hole: FighterKit.Ellipse(.071f, .087f)), yellow);
                    }
                    d.Head.Add(FighterKit.Decal("luchador-boca", 0, -33, FighterKit.Ellipse(.056f, .034f), .002f), skin);
                    d.Head.Add(FighterKit.Decal("luchador-labios", 0, -33, FighterKit.Ellipse(.077f, .053f), .0035f, hole: FighterKit.Ellipse(.053f, .031f)), yellow);
                    d.Head.Add(FighterKit.Decal("luchador-estrella", 0, 34, FighterKit.Star(.072f, .45f), .0035f), yellow);
                    d.Head.Add(FighterKit.Decal("luchador-cresta", 0, 72, FighterKit.Stroke(.15f, .025f, 90), .0035f), yellow);
                    // The champion's plate.
                    Vector3 plate = DoughBody.OnTrunk(0, .845f, .03f, out _);
                    d.Body.Add(MeshKit.RoundedBox(new Vector3(.23f, .165f, .04f), .018f), gold, plate, Vector3.one);
                    d.Body.Add(MeshKit.Star(5, .45f, .3f), red, plate + Vector3.forward * .022f, Vector3.one * .062f);
                }
            };
        }

        private static Outfit Marinero()
        {
            Paint skin = Dough("E9BE98"), navy = Cloth("21315E"), white = Cloth("F1EFE8"), teal = Cloth("13AFB3"), hair = Cloth("B4532A"), brass = Metal("E8B640");
            float Stripe(float y) => Mathf.Abs(Mathf.Repeat(y - .84f, .092f) - .046f) - .021f;
            // The square collar falls down the back and closes in a V in front.
            float Collar(Vector3 p)
            {
                float x = Mathf.Abs(p.x), open = (p.y - 1.03f) * .36f;
                float front = Mathf.Max(open - x, x - .035f - (p.y - 1.03f) * .95f), back = Mathf.Max(x - .18f, 1.04f - p.y);
                return Mathf.Max(Mathf.Max(Mathf.Lerp(back, front, Clay.Smooth(-.04f, .05f, p.z)), 1.0f - p.y), Tailor.Sleeve(p, .07f));
            }
            return new Outfit
            {
                Name = "marinero", Head = skin, Eyes = Ink, Skin = skin, HatTilt = new Vector3(-12, 0, 5),
                Main = new[] { (navy, 0f) }, Variants = new[] { "B3202E", "1F7A4A", "1E1D24", "13858A", "6B4423" },
                Clothes = new[]
                {
                    Wear("camisa", white, Tailor.Layer(.013f, p => Mathf.Max(.8f - p.y, Tailor.Sleeve(p, .2f))), .8f, 1.4f, .5f),
                    Wear("rayas", navy, Tailor.Layer(.0185f, p => Mathf.Max(Mathf.Max(Stripe(p.y), Tailor.OffArm(p) + .004f), .84f - p.y), .007f), .84f, 1.32f, .34f, .0085f),
                    Wear("puños", navy, Tailor.Layer(.0175f, p => Tailor.Cuff(p, .172f, .205f), .006f), 1f, 1.35f, .5f),
                    // Bell-bottoms.
                    Wear("pantalón", navy, p => Clay.Max(DoughBody.Skin(p) - .014f - .034f * Clay.Smooth(.36f, .1f, p.y), Tailor.Between(p.y, .095f, .875f), .014f), .08f, .875f),
                    Wear("zapatos", Shiny("1B1A21"), Tailor.Layer(.013f, p => p.y - .16f), 0, .16f),
                    Wear("cuello", navy, Tailor.Layer(.024f, p => Collar(p)), .98f, 1.34f, .42f, .011f),
                    Wear("vivo", white, Tailor.Layer(.0285f, p => Mathf.Abs(Collar(p) + .02f) - .0065f, .004f), .98f, 1.34f, .34f, .0075f)
                },
                Crown = new[] { Grow("pelo", hair, p => Capped(p, Hair(p, .02f, .16f, -.19f), .16f, .2f)) },
                Dress = d =>
                {
                    // A white sailor cap with a rolled brim.
                    d.Hat.Add(FighterKit.Revolve("gorro-marinero", new[]
                    {
                        new Vector2(0, .222f), new Vector2(.07f, .23f), new Vector2(.13f, .224f), new Vector2(.165f, .208f),
                        new Vector2(.18f, .16f), new Vector2(.185f, 0)
                    }, 40, 1.04f), white);
                    d.Hat.Add(MeshKit.Torus(.235f, .036f, 40, 12), white, new Vector3(0, .012f, 0), new Vector3(1, 1, 1.04f));
                    // A teal neckerchief tied where the collar closes, and the two rows of buttons of the trousers.
                    Vector3 knot = DoughBody.OnTrunk(0, 1.035f, .04f, out _);
                    d.Body.Add(MeshKit.Sphere(18, 12), teal, knot, new Vector3(.075f, .07f, .06f));
                    for (int side = -1; side <= 1; side += 2)
                    {
                        d.Body.Add(FighterKit.Leaf(.17f, .085f, .035f), teal, knot + new Vector3(side * .012f, -.01f, .002f), Quaternion.Euler(4, 0, 180 + side * 24), Vector3.one);
                        for (int row = 0; row < 2; row++)
                            d.Body.Add(MeshKit.Sphere(12, 8), brass, DoughBody.OnTrunk(side * 15, .835f - row * .075f, .017f, out _), Vector3.one * .032f);
                    }
                }
            };
        }

        private static Outfit Elotero()
        {
            Paint skin = Dough("CF9462"), jeans = Cloth("3F639C"), tee = Cloth("F3EDE2"), green = Cloth("37954A"), dark = Cloth("2A7439"), yellow = Cloth("F8BC3A"),
                hair = Cloth("3B2921"), belt = Shiny("6B4423"), corn = Cloth("FFD24A"), husk = Cloth("8CC152");
            // The apron hangs straight from the belly over both thighs.
            float Apron(Vector3 p, float grow)
            {
                var m = new Vector3(Mathf.Abs(p.x), p.y, p.z);
                return Clay.Min(Clay.Min(DoughBody.Trunk(p), Clay.Roll(m, new Vector3(0, .5f, .02f), new Vector3(.15f, .5f, .02f), .155f, .155f), .2f), DoughBody.Trunk(p), .01f) - grow;
            }
            float Bib(Vector3 p) => Mathf.Max(Mathf.Max(.02f - p.z, Tailor.Between(p.y, .47f, 1.14f)),
                Mathf.Abs(p.x) - Mathf.Lerp(.215f, .115f, Clay.Smooth(.86f, .98f, p.y)));
            Garment apron = Wear("mandil", green, p => Clay.Max(Apron(p, .029f), Bib(p), .016f), .45f, 1.16f);
            apron.Weights = p => DoughBody.WeighSkirt(p, .72f, .42f);
            Garment pocket = Wear("bolsa", dark, p => Clay.Max(Apron(p, .037f), Mathf.Max(Mathf.Max(.05f - p.z, Tailor.Between(p.y, .665f, .8f)), Mathf.Abs(p.x) - .115f), .012f), .64f, .82f);
            return new Outfit
            {
                Name = "elotero", Head = skin, Eyes = Ink, Skin = skin, HatTilt = new Vector3(-9, 0, 0),
                Main = new[] { (green, 0f), (dark, -.25f) }, Variants = new[] { "C8202F", "1F5FC8", "F07A1A", "6C3FB5", "6B4423" },
                Clothes = new[]
                {
                    Wear("playera", tee, Tailor.Layer(.013f, p => Mathf.Max(.82f - p.y, Tailor.Sleeve(p, .195f))), .82f, 1.4f, .5f),
                    Wear("pantalón", jeans, Tailor.Layer(.014f, p => Tailor.Between(p.y, .1f, .9f)), .1f, .9f),
                    Wear("dobladillo", Cloth("7E9BC4"), Tailor.Layer(.024f, p => Tailor.Between(p.y, .1f, .155f)), .1f, .155f),
                    Wear("zapatos", belt, Tailor.Layer(.014f, p => p.y - .13f), 0, .13f),
                    Wear("cinturón", belt, Tailor.Belt(.021f, .86f, .902f), .86f, .902f),
                    Wear("tirantes", green, Tailor.Layer(.021f, p => Mathf.Max(Mathf.Abs(Mathf.Abs(p.x) - .1f - Mathf.Max(0, 1.2f - p.y) * .05f) - .018f, 1.08f - p.y), .008f), 1.06f, 1.34f),
                    apron, pocket
                },
                Crown = new[] { Grow("pelo", hair, p => Capped(p, Hair(p, .018f, .15f, -.18f), .12f, .16f)), Grow("bigote", hair, Mustache(1.05f), .42f, .0075f) },
                Dress = d =>
                {
                    // A yellow cap with a green visor.
                    d.Hat.Add(FighterKit.Revolve("gorra-elote", new[]
                    {
                        new Vector2(-.065f, .252f), new Vector2(-.02f, .249f), new Vector2(.035f, .234f), new Vector2(.08f, .199f),
                        new Vector2(.115f, .146f), new Vector2(.137f, .08f), new Vector2(.146f, 0)
                    }, 40, 1.04f), yellow);
                    d.Hat.Add(FighterKit.Revolve("visera-elote", new[]
                    {
                        new Vector2(-.058f, .236f), new Vector2(-.078f, .395f), new Vector2(-.071f, .401f), new Vector2(-.063f, .395f),
                        new Vector2(-.045f, .238f)
                    }, 24, 1.04f, -44, 44), green);
                    d.Hat.Add(MeshKit.Sphere(12, 8), green, new Vector3(0, .15f, 0), Vector3.one * .045f);
                    // A corn cob in the apron's pocket.
                    Vector3 cob = DoughBody.OnTrunk(0, .8f, .05f, out _);
                    Quaternion lean = Quaternion.Euler(-4, 0, -12);
                    d.Body.Add(MeshKit.Sphere(20, 14), corn, cob + lean * new Vector3(0, .055f, 0), lean, new Vector3(.082f, .2f, .075f));
                    for (int i = 0; i < 3; i++)
                        d.Body.Add(FighterKit.Leaf(.125f, .062f, .02f), husk, cob + lean * new Vector3((i - 1) * .03f, -.035f, i == 1 ? .032f : .014f), lean * Quaternion.Euler(8, 0, (1 - i) * 26), Vector3.one);
                    d.Body.Add(MeshKit.RoundedBox(new Vector3(.06f, .05f, .02f), .008f), Metal("D9DDE4"), DoughBody.OnTrunk(180, .881f, .024f, out _), Vector3.one);
                }
            };
        }

        private static Outfit Abuelita()
        {
            Paint skin = Dough("E6B792"), dress = Cloth("B08FE0"), shawl = Cloth("6338AE"), hair = Cloth("CFCAC6"), stockings = Cloth("C99B78"), white = Cloth("F4F0E8"),
                slippers = Cloth("E86FA8"), gold = Metal("F0B429");
            // The rebozo falls in a point down the back and crosses over the chest.
            float Rebozo(Vector3 p)
            {
                float x = Mathf.Abs(p.x), scallop = .007f * Mathf.Cos((x + p.y) * 95);
                float back = .82f + x * .95f - p.y, front = 1.04f - x * .2f - p.y;
                return Mathf.Max(Mathf.Lerp(back, front, Clay.Smooth(-.05f, .06f, p.z)) + scallop, Tailor.Sleeve(p, .17f));
            }
            return new Outfit
            {
                Name = "abuelita", Head = skin, Eyes = Ink, Skin = skin,
                Main = new[] { (shawl, 0f), (dress, .45f) }, Variants = new[] { "A3263A", "2F5FA8", "2E7D5B", "8A5A2B", "C2477F" },
                Clothes = new[]
                {
                    Wear("vestido", dress, Tailor.Layer(.013f, p => Mathf.Max(.86f - p.y, Tailor.Sleeve(p, DoughBody.WristAt - .03f))), .86f, 1.4f, .85f),
                    Wear("puños", white, Tailor.Layer(.019f, p => Tailor.Cuff(p, DoughBody.WristAt - .06f, DoughBody.WristAt - .015f)), .85f, 1.12f, .85f),
                    Wear("medias", stockings, Tailor.Layer(.007f, p => Tailor.Between(p.y, .1f, .6f)), .1f, .6f),
                    Wear("pantuflas", slippers, Tailor.Layer(.02f, p => p.y - .115f), 0, .115f),
                    Skirt("falda", dress, .95f, .32f, .455f, .026f, 12, .35f, .95f),
                    Skirt("encaje", white, .95f, .32f, .455f, .026f, 12, .305f, .37f, .012f, .004f),
                    Wear("rebozo", shawl, Tailor.Layer(.034f, Rebozo, .02f), .8f, 1.4f, .5f)
                },
                Crown = new[]
                {
                    Grow("pelo", hair, p =>
                    {
                        // Combed back from a middle parting into a bun.
                        float d = Hair(p, .022f, .17f, -.2f);
                        Vector3 q = p - FighterKit.HeadCenter;
                        d = Clay.Max(d, -Clay.Roll(q, new Vector3(0, .36f, .06f), new Vector3(0, .235f, .24f), .017f, .017f), .02f);
                        return Clay.Min(d, Clay.Egg(q, new Vector3(0, .285f, -.175f), new Vector3(.118f, .1f, .112f)), .035f);
                    })
                },
                Dress = d =>
                {
                    Glasses(d, Shiny("3A2B4A"));
                    for (int side = -1; side <= 1; side += 2)
                        d.Head.Add(MeshKit.Sphere(10, 8), gold, FighterKit.OnHead(side * 84, -26, out _, .012f), Vector3.one * .038f);
                    d.Head.Add(MeshKit.Sphere(12, 8), Cloth("FF7EB6"), FighterKit.HeadCenter + new Vector3(.1f, .33f, -.15f), Vector3.one * .058f);
                    d.Body.Add(MeshKit.Sphere(14, 10), gold, DoughBody.OnTrunk(0, 1.075f, .04f, out _), new Vector3(.062f, .062f, .035f));
                    for (int side = 0; side < 2; side++)
                        d.Foot[side].Add(MeshKit.Sphere(12, 8), white, new Vector3(0, -.035f, .175f), Vector3.one * .062f);
                }
            };
        }

        private static Outfit Futbolista()
        {
            Paint skin = Dough("A3653F"), green = Cloth("17924A"), white = Cloth("F3F3EE"), red = Cloth("D5243A"), hair = Cloth("2F2628"), boots = Shiny("1B1A21");
            // "10" on the back, in strokes 5 cm wide.
            float Number(Vector3 p)
            {
                float x = p.x, y = p.y - 1.03f;
                float one = Mathf.Max(Mathf.Abs(x + .068f) - .019f, Mathf.Abs(y) - .098f);
                one = Mathf.Min(one, Clay.Roll(new Vector3(x, y, 0), new Vector3(-.112f, .062f, 0), new Vector3(-.072f, .09f, 0), .015f, .015f));
                float ring = new Vector2((x - .048f) / .062f, y / .098f).magnitude;
                return Mathf.Min(one, Mathf.Abs(ring - .78f) * .062f - .017f);
            }
            return new Outfit
            {
                Name = "futbolista", Head = skin, Eyes = Ink, Skin = skin,
                Main = new[] { (green, 0f) }, Variants = new[] { "C8202F", "1F5FC8", "F2C230", "F07A1A", "6C3FB5" },
                Clothes = new[]
                {
                    Wear("playera", green, Tailor.Layer(.014f, p => Mathf.Max(.8f - p.y, Tailor.Sleeve(p, .205f))), .8f, 1.4f, .5f),
                    Wear("vivos", white, Tailor.Layer(.0185f, p => Tailor.Cuff(p, .178f, .212f), .006f), .98f, 1.35f, .5f, .0095f),
                    Wear("número", white, Tailor.Layer(.0185f, p => Mathf.Max(Number(p), p.z + .02f), .004f), .9f, 1.16f, .3f, .0085f),
                    Wear("short", white, p => Clay.Max(DoughBody.Skin(p) - .016f - .02f * Clay.Smooth(.66f, .44f, p.y), Tailor.Between(p.y, .435f, .86f), .014f), .42f, .86f),
                    Wear("calcetas", red, Tailor.Layer(.011f, p => Tailor.Between(p.y, .1f, .385f)), .1f, .385f),
                    Wear("franja", white, Tailor.Layer(.0165f, p => Tailor.Between(p.y, .335f, .37f), .005f), .335f, .37f),
                    Wear("tacos", boots, Tailor.Layer(.013f, p => p.y - .135f), 0, .135f)
                },
                Crown = new[]
                {
                    Grow("pelo", hair, p =>
                    {
                        // Short at the sides, with a quiff.
                        Vector3 q = p - FighterKit.HeadCenter;
                        float d = Hair(p, .018f, .185f, -.15f);
                        for (int i = 0; i < 5; i++)
                            d = Clay.Min(d, Clay.Egg(q, new Vector3((i - 2) * .058f, .315f - Mathf.Abs(i - 2) * .018f, .13f + (i & 1) * .022f), new Vector3(.05f, .062f, .085f)), .035f);
                        return d;
                    })
                },
                Dress = d =>
                {
                    const float rise = .115f;
                    float ratio = Mathf.Sqrt(1 - rise * rise / (FighterKit.HeadRadii.y * FighterKit.HeadRadii.y));
                    d.Head.Add(MeshKit.Torus(FighterKit.HeadRadii.x * ratio + .012f, .03f, 48, 10), white, FighterKit.HeadCenter + Vector3.up * rise,
                        new Vector3(1, 1.05f, FighterKit.HeadRadii.z / FighterKit.HeadRadii.x));
                }
            };
        }

        private static Outfit Folklorica()
        {
            Paint skin = Dough("CF9068"), pink = Cloth("F5417F"), deep = Cloth("B92C63"), green = Cloth("17B394"), blouse = Cloth("F6F1E6"), hair = Cloth("38232B"),
                yellow = Cloth("FFCB2E"), gold = Metal("F0B429"), blue = Cloth("2F7BE0");
            Garment Ribbon(string name, Paint paint, float from, float to, float puff = 0) => Skirt(name, paint, .93f, .22f, .58f, .04f, 14, from, to, puff, .005f);
            return new Outfit
            {
                Name = "folklorica", Head = skin, Eyes = Ink, Skin = skin,
                Main = new[] { (pink, 0f), (deep, -.25f) }, Variants = new[] { "D7263D", "2F6FE0", "8E44C9", "FF8C1A", "17A08A" },
                Clothes = new[]
                {
                    Wear("blusa", blouse, Tailor.Layer(.013f, p => Mathf.Max(.88f - p.y, Tailor.Sleeve(p, .19f))), .88f, 1.4f, .5f),
                    Wear("olán", pink, Tailor.Frill(.215f, .325f, 18), 1.0f, 1.36f, .42f, .011f),
                    Wear("faja", green, Tailor.Belt(.022f, .885f, .955f), .885f, .955f),
                    Wear("zapatos", Shiny("221519"), Tailor.Layer(.013f, p => p.y - .12f), 0, .12f),
                    Skirt("falda", pink, .93f, .22f, .58f, .04f, 14, .22f, .94f),
                    Ribbon("listón1", yellow, .275f, .315f), Ribbon("listón2", green, .345f, .385f), Ribbon("listón3", blue, .415f, .445f), Ribbon("orilla", blouse, .2f, .25f, .02f)
                },
                Crown = new[]
                {
                    Grow("pelo", hair, p =>
                    {
                        Vector3 q = p - FighterKit.HeadCenter;
                        float d = Hair(p, .022f, .15f, -.21f);
                        d = Clay.Max(d, -Clay.Roll(q, new Vector3(0, .36f, -.05f), new Vector3(0, .22f, .25f), .016f, .016f), .02f);
                        // Two braids, each a string of overlapping knots, in front of the shoulders.
                        q.x = Mathf.Abs(q.x);
                        for (int i = 0; i < 6; i++)
                        {
                            float t = i / 5f;
                            var at = new Vector3(.275f + .035f * Mathf.Sin(t * 2.4f) + ((i & 1) == 0 ? .009f : -.009f), -.1f - .062f * i, .02f + .12f * t);
                            float size = Mathf.Lerp(.05f, .034f, t);
                            d = Clay.Min(d, Clay.Egg(q, at, new Vector3(size, size * 1.02f, size)), i == 0 ? .04f : .012f);
                        }
                        return d;
                    }, .62f)
                },
                Dress = d =>
                {
                    // A crown of flowers, ribbons on the braids, hoop earrings and beads.
                    Paint[] petals = { pink, yellow, blue, Cloth("FF8C1A"), pink };
                    for (int i = 0; i < 5; i++)
                    {
                        Vector3 at = FighterKit.OnHead((i - 2) * 33, 47 - Mathf.Abs(i - 2) * 3, out Vector3 normal, .028f);
                        Flower(d.Head, petals[i], i == 1 ? pink : yellow, at, Quaternion.FromToRotation(Vector3.up, normal), i == 2 ? .2f : .165f, 7, 24);
                    }
                    for (int side = -1; side <= 1; side += 2)
                    {
                        d.Head.Add(MeshKit.Sphere(14, 10), pink, FighterKit.HeadCenter + new Vector3(side * .302f, -.435f, .145f), new Vector3(.085f, .05f, .085f));
                        d.Head.Add(MeshKit.Torus(.03f, .009f, 24, 8), gold, FighterKit.OnHead(side * 72, -24, out _, .016f), Quaternion.Euler(90, side * 60, 0), Vector3.one);
                    }
                }
            };
        }

        private static Outfit Charro()
        {
            Paint skin = Dough("B5744A"), black = Cloth("24222B"), jacket = Cloth("2D2A36"), silver = Metal("DADFE8"), shirt = Cloth("F3EFE6"), red = Cloth("C4202F"),
                hair = Cloth("2C2325"), boots = Shiny("17151A");
            // The short jacket stays open over the shirt.
            float Open(Vector3 p) => p.z > 0 ? .075f + Mathf.Max(0, 1.12f - p.y) * .22f - Mathf.Abs(p.x) : -1;
            float Jacket(Vector3 p) => Mathf.Max(Mathf.Max(.905f - p.y, Tailor.Sleeve(p, DoughBody.WristAt - .02f)), Open(p));
            return new Outfit
            {
                Name = "charro", Head = skin, Eyes = Ink, Skin = skin, HatTilt = new Vector3(-7, 0, 0),
                // The whole suit takes the color: a white gala suit, brown, navy, gray or wine.
                Main = new[] { (jacket, 0f), (black, -.18f) }, Variants = new[] { "EFEBE2", "7A4E28", "24396E", "6A6E77", "8A2232" },
                Clothes = new[]
                {
                    Wear("camisa", shirt, Tailor.Layer(.011f, p => Mathf.Max(.84f - p.y, Tailor.OffArm(p) + .01f)), .84f, 1.4f),
                    Wear("chaqueta", jacket, Tailor.Layer(.021f, Jacket), .9f, 1.4f, .85f),
                    Wear("bordado", silver, Tailor.Layer(.0255f, p => Mathf.Max(Mathf.Abs(Jacket(p) + .024f) - .0062f, .88f - p.y), .003f), .9f, 1.36f, .85f, .0105f),
                    Wear("pantalón", black, Tailor.Layer(.014f, p => Tailor.Between(p.y, .1f, .885f)), .1f, .885f),
                    Wear("cinturón", boots, Tailor.Belt(.021f, .845f, .895f), .845f, .895f),
                    Wear("botas", boots, Tailor.Layer(.02f, p => p.y - .14f), 0, .14f),
                    // The big bow tie.
                    Wear("moño", red, p =>
                    {
                        Vector3 q = p - new Vector3(0, 1.165f, .225f);
                        float x = Mathf.Abs(q.x), wing = Clay.Egg(new Vector3(x, q.y, q.z), new Vector3(.072f, -.004f, 0), new Vector3(.072f, .052f + x * .12f, .03f));
                        return Clay.Min(wing, Clay.Egg(q, new Vector3(0, 0, .012f), new Vector3(.028f, .032f, .028f)), .012f);
                    }, 1.08f, 1.25f, .2f, .009f)
                },
                Crown = new[] { Grow("pelo", hair, p => Hair(p, .018f, .16f, -.18f)), Grow("bigote", hair, Mustache(1.2f), .42f, .0075f) },
                Dress = d =>
                {
                    // A wide black sombrero with silver trim.
                    d.Hat.Add(FighterKit.Revolve("copa-charro", new[]
                    {
                        new Vector2(-.03f, .23f), new Vector2(0, .232f), new Vector2(.1f, .216f), new Vector2(.2f, .186f),
                        new Vector2(.27f, .145f), new Vector2(.31f, .085f), new Vector2(.322f, 0)
                    }, 44), jacket);
                    d.Hat.Add(FighterKit.Revolve("ala-charro", new[]
                    {
                        new Vector2(0, .19f), new Vector2(-.012f, .28f), new Vector2(-.01f, .36f), new Vector2(0, .42f), new Vector2(.025f, .47f),
                        new Vector2(.062f, .5f), new Vector2(.071f, .492f), new Vector2(.042f, .462f), new Vector2(.017f, .41f),
                        new Vector2(.007f, .35f), new Vector2(.009f, .28f), new Vector2(.02f, .19f)
                    }, 56), jacket);
                    d.Hat.Add(MeshKit.Torus(.234f, .019f, 44, 8), silver, new Vector3(0, .032f, 0), Vector3.one);
                    d.Hat.Add(MeshKit.Torus(.49f, .011f, 56, 6), silver, new Vector3(0, .062f, 0), Vector3.one);
                    for (int i = 0; i < 14; i++)
                    {
                        float angle = i * 360f / 14 * Mathf.Deg2Rad;
                        d.Hat.Add(MeshKit.Sphere(10, 6), silver, new Vector3(Mathf.Sin(angle) * .37f, .014f, Mathf.Cos(angle) * .37f), new Vector3(.034f, .018f, .034f));
                    }
                    d.Body.Add(MeshKit.RoundedBox(new Vector3(.085f, .06f, .022f), .009f), silver, DoughBody.OnTrunk(0, .87f, .024f, out _), Vector3.one);
                    // Silver buttons down the outside of the trousers.
                    for (int side = 0; side < 2; side++)
                    {
                        float sign = side == 0 ? -1 : 1;
                        for (int i = 0; i < 9; i++)
                        {
                            float y = .76f - i * .069f;
                            Vector3 at = DoughBody.Touch(new Vector3(sign * .8f, y, 0), new Vector3(-sign, 0, 0), .016f, out _);
                            Bone bone = (y > .43f ? Bone.ThighL : Bone.ShinL) + side;
                            (y > .43f ? d.Thigh : d.Shin)[side].Add(MeshKit.Sphere(10, 8), silver, DoughBody.Rest(bone).inverse.MultiplyPoint3x4(at), Vector3.one * .03f);
                        }
                    }
                }
            };
        }

        private static Outfit Catrina()
        {
            Paint paint = Dough("F1EDE4"), orange = Cloth("FA8517"), shade = Cloth("F0680C"), purple = Cloth("5A2A86"), dark = Cloth("1A1418"), hair = Cloth("302129"),
                yellow = Cloth("FFB020");
            return new Outfit
            {
                Name = "catrina", Head = paint, Eyes = new Paint("F4F0E8", Finish.Eye), Skin = paint, HatTilt = new Vector3(-5, 0, 9),
                // Her "skin" choice is the color of the calavera paint.
                Tones = new[] { "F8D3E0", "D3E4F8", "E0D3F8", "D3F3E2", "F8EDC4" },
                Main = new[] { (orange, 0f), (shade, -.28f) }, Variants = new[] { "D7263D", "13A6A0", "2F6FE0", "FF4F8B", "8BBF2A" },
                Clothes = new[]
                {
                    Wear("vestido", orange, Tailor.Layer(.013f, p => Mathf.Max(.88f - p.y, Tailor.Sleeve(p, .17f))), .88f, 1.4f, .5f),
                    Wear("guantes", purple, Tailor.Layer(.009f, p => Tailor.Cuff(p, .27f, 2)), .75f, 1.2f, .95f),
                    Wear("olán", purple, Tailor.Frill(.215f, .32f, 20), 1.0f, 1.36f, .42f, .011f),
                    Wear("faja", purple, Tailor.Belt(.023f, .885f, .965f), .885f, .965f),
                    Wear("zapatos", Shiny("5A2A86"), Tailor.Layer(.013f, p => p.y - .13f), 0, .13f),
                    // Three tiers, each with a purple edge.
                    Skirt("falda", orange, .94f, .12f, .49f, .03f, 14, .13f, .42f, .02f),
                    Skirt("orilla1", purple, .94f, .12f, .49f, .03f, 14, .11f, .155f, .006f, .022f),
                    Skirt("olán2", shade, .94f, .12f, .49f, .03f, 14, .36f, .68f, .035f, .012f),
                    Skirt("orilla2", purple, .94f, .12f, .49f, .03f, 14, .345f, .38f, .005f, .047f),
                    Skirt("olán3", orange, .94f, .12f, .49f, .03f, 14, .62f, .945f, .035f, .01f),
                    Skirt("orilla3", purple, .94f, .12f, .49f, .03f, 14, .605f, .64f, .005f, .044f)
                },
                Crown = new[]
                {
                    Grow("pelo", hair, p =>
                    {
                        Vector3 q = p - FighterKit.HeadCenter;
                        return Clay.Min(Hair(p, .02f, .2f, -.2f), Clay.Egg(q, new Vector3(0, -.15f, -.285f), new Vector3(.12f, .1f, .095f)), .04f);
                    })
                },
                Dress = d =>
                {
                    // Face paint: dark eye sockets ringed in orange, a little nose, a stitched smile, a flower on the brow.
                    for (int side = -1; side <= 1; side += 2)
                    {
                        float azimuth = side * Faces.EyeAzimuth;
                        d.Head.Add(FighterKit.Decal($"catrina-cuenca{side}", azimuth, Faces.EyeElevation, FighterKit.Ellipse(.08f, .09f), .002f), dark);
                        d.Head.Add(FighterKit.Decal($"catrina-aro{side}", azimuth, Faces.EyeElevation, FighterKit.Ellipse(.102f, .113f), .0035f,
                            hole: FighterKit.Ellipse(.077f, .087f)), orange);
                        d.Head.Add(FighterKit.Decal($"catrina-mejilla{side}", side * 48, -16, FighterKit.Ellipse(.023f, .023f), .002f), purple);
                    }
                    Func<Vector2, float> left = FighterKit.Ellipse(.015f, .025f, -25), right = FighterKit.Ellipse(.015f, .025f, 25);
                    d.Head.Add(FighterKit.Decal("catrina-nariz", 0, -16,
                        FighterKit.Union(p => left(p - new Vector2(-.013f, 0)), p => right(p - new Vector2(.013f, 0))), .002f), dark);
                    d.Head.Add(FighterKit.Decal("catrina-boca", 0, -32, FighterKit.Stroke(.085f, .007f), .002f), dark);
                    for (int i = -3; i <= 3; i++)
                        d.Head.Add(FighterKit.Decal($"catrina-puntada{i}", i * 4.6f, -32, FighterKit.Stroke(.019f, .0055f, 90), .002f), dark);
                    d.Head.Add(FighterKit.Decal("catrina-flor", 0, 36, FighterKit.Star(.058f, .5f, 6), .002f), orange);
                    d.Head.Add(FighterKit.Decal("catrina-centro", 0, 36, FighterKit.Ellipse(.018f, .018f), .0035f), purple);
                    d.Head.Add(FighterKit.Decal("catrina-barbilla", 0, -47, FighterKit.Ellipse(.016f, .016f), .002f), orange);
                    // A wide purple hat covered in marigolds, with a feather.
                    d.Hat.Add(FighterKit.Revolve("copa-catrina", new[]
                    {
                        new Vector2(-.01f, .232f), new Vector2(.05f, .23f), new Vector2(.1f, .211f), new Vector2(.135f, .16f),
                        new Vector2(.15f, .085f), new Vector2(.155f, 0)
                    }, 44), purple);
                    d.Hat.Add(FighterKit.Revolve("ala-catrina", new[]
                    {
                        new Vector2(0, .19f), new Vector2(-.012f, .28f), new Vector2(-.02f, .37f), new Vector2(-.03f, .44f),
                        new Vector2(-.023f, .446f), new Vector2(-.012f, .43f), new Vector2(-.004f, .36f), new Vector2(.004f, .28f),
                        new Vector2(.012f, .19f)
                    }, 52), purple);
                    d.Hat.Add(MeshKit.Torus(.231f, .022f, 44, 8), orange, new Vector3(0, .03f, 0), Vector3.one);
                    // Marigolds stay marigold whatever the dress color, so they are a different paint from the dress.
                    Paint marigold = Cloth("FF8A18"), heart = Cloth("B8480E");
                    foreach (var (x, z, size) in new[] { (.25f, .12f, .19f), (.12f, .25f, .165f), (.29f, -.04f, .15f), (-.02f, .3f, .13f) })
                        Flower(d.Hat, marigold, heart, new Vector3(x, .03f + size * .1f, z), Quaternion.Euler(8, 0, -10), size, 13, 18, 3, yellow);
                    d.Hat.Add(FighterKit.Leaf(.46f, .11f, .02f), yellow, new Vector3(-.12f, .1f, -.08f), Quaternion.Euler(-28, -30, 18), Vector3.one);
                    // Marigolds at the waist.
                    Vector3 waist = DoughBody.OnTrunk(38, .925f, .035f, out Vector3 out1);
                    Flower(d.Body, marigold, heart, waist, Quaternion.FromToRotation(Vector3.up, out1), .15f, 12, 20, 2, yellow);
                }
            };
        }

        // ---------- Shared pieces ----------

        // Round glasses in front of the eyes, with a bridge and arms back to the ears.
        private static void Glasses(Dresser d, Paint frame)
        {
            Vector3 Point(float azimuth, float elevation, float lift) => FighterKit.OnHead(azimuth, elevation, out _, lift);
            void Bar(Vector3 a, Vector3 b)
            {
                Vector3 span = b - a;
                d.Head.Add(FighterKit.Limb(.009f, .009f, span.magnitude, 8), frame, a, Quaternion.FromToRotation(Vector3.up, span), Vector3.one);
            }
            for (int side = -1; side <= 1; side += 2)
            {
                Vector3 eye = FighterKit.OnHead(side * Faces.EyeAzimuth, Faces.EyeElevation, out Vector3 normal, .03f);
                d.Head.Add(MeshKit.Torus(.073f, .0095f, 32, 8), frame, eye, Quaternion.FromToRotation(Vector3.up, normal), Vector3.one);
                Bar(Point(side * 37, -2, .03f), Point(side * 60, 0, .022f));
                Bar(Point(side * 60, 0, .022f), Point(side * 86, 2, .012f));
            }
            Bar(Point(-8, -1, .034f), Point(8, -1, .034f));
        }

        // Petals around a bead, cupped upward along the facing's +Y; extra rings sit inside, smaller and more upright.
        private static void Flower(Kit kit, Paint petals, Paint heart, Vector3 at, Quaternion facing, float size, int count, float cup,
            int rings = 1, Paint? inner = null)
        {
            Mesh petal = FighterKit.Leaf(.5f, .26f, .06f);
            for (int ring = 0; ring < rings; ring++)
            {
                float shrink = 1 - ring * .24f;
                float lift = cup + ring * 16;
                Paint paint = ring > 0 && inner.HasValue ? inner.Value : petals;
                for (int i = 0; i < count; i++)
                {
                    float spin = i * 360f / count + ring * (180f / count);
                    Quaternion r = facing * Quaternion.Euler(0, spin, 0) * Quaternion.Euler(90 - lift, 0, 0);
                    kit.Add(petal, paint, at + facing * Vector3.up * (ring * .02f * size / .2f), r, Vector3.one * size * shrink);
                }
            }
            kit.Add(MeshKit.Sphere(16, 10), heart, at + facing * Vector3.up * (.03f * size / .2f), facing, new Vector3(.32f, .22f, .32f) * size);
        }
    }
}
