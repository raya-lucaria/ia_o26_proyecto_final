using System.Collections.Generic;
using UnityEngine;

namespace GangFight
{
    // Shapes for the gummy luchadores: soft tapered limbs and the candy decoration each one wears on the head,
    // which gives every fighter a silhouette of its own even from the high match camera.
    internal static class FighterKit
    {
        // Head sphere of the mask in the head's local space (see FighterLook).
        internal static readonly Vector3 HeadCenter = new(0, .055f, .015f);
        internal static readonly Vector3 HeadRadii = new(.4f, .38f, .39f);

        // A capsule along +Y from 0 to length whose radius goes from r0 at the bottom to r1 at the top.
        public static Mesh Limb(float r0, float r1, float length, int segments = 28)
        {
            var profile = new List<Vector2>();
            const int rings = 7;
            for (int i = 0; i <= rings; i++)
            {
                float a = -Mathf.PI / 2 + Mathf.PI / 2 * i / rings;
                profile.Add(new Vector2(Mathf.Sin(a) * r0, Mathf.Cos(a) * r0));
            }
            for (int i = 0; i <= rings; i++)
            {
                float a = Mathf.PI / 2 * i / rings;
                profile.Add(new Vector2(length + Mathf.Sin(a) * r1, Mathf.Cos(a) * r1));
            }
            return MeshKit.Lathe($"extremidad-{r0:F3}-{r1:F3}-{length:F3}", profile.ToArray(), segments);
        }

        // A spindle flattened front to back: leaves, petals, husks and scales.
        public static Mesh Leaf(float length, float width, float thickness)
        {
            var profile = MeshKit.SmoothProfile(new[]
            {
                new Vector2(0, 0), new Vector2(length * .12f, width * .32f), new Vector2(length * .4f, width * .5f),
                new Vector2(length * .75f, width * .36f), new Vector2(length, 0)
            }, 4);
            return MeshKit.Lathe($"hoja-{length:F3}-{width:F3}-{thickness:F3}", profile, 16, thickness / width);
        }

        // Point on the mask sphere at a compass angle around the head (0 = forward) and elevation, with its normal.
        public static Vector3 OnHead(float azimuth, float elevation, out Vector3 normal, float lift = 0)
        {
            float a = azimuth * Mathf.Deg2Rad, e = elevation * Mathf.Deg2Rad;
            var unit = new Vector3(Mathf.Sin(a) * Mathf.Cos(e), Mathf.Sin(e), Mathf.Cos(a) * Mathf.Cos(e));
            normal = new Vector3(unit.x / HeadRadii.x, unit.y / HeadRadii.y, unit.z / HeadRadii.z).normalized;
            return HeadCenter + Vector3.Scale(unit, HeadRadii) + normal * lift;
        }

        // Five to many petals around a bead, cupped upward along +Y.
        private static void Flower(Decor.Batch batch, Material petals, Material heart, Vector3 at, Quaternion facing, float size,
            int count, float cup, float rings = 1, Material inner = null)
        {
            Mesh petal = Leaf(.5f, .26f, .06f);
            for (int ring = 0; ring < rings; ring++)
            {
                float shrink = 1 - ring * .24f;
                float lift = cup + ring * 16;
                Material material = ring > 0 && inner ? inner : petals;
                for (int i = 0; i < count; i++)
                {
                    float spin = i * 360f / count + ring * (180f / count);
                    Quaternion r = facing * Quaternion.Euler(0, spin, 0) * Quaternion.Euler(90 - lift, 0, 0);
                    batch.Add(petal, material, at + facing * Vector3.up * (ring * .02f * size / .2f), r, Vector3.one * size * shrink);
                }
            }
            batch.Add(MeshKit.Sphere(16, 10), heart, at + facing * Vector3.up * (.03f * size / .2f), facing, new Vector3(.32f, .22f, .32f) * size);
        }

        // The candy decoration of each luchador, in the head's local space under the given parent.
        public static void Crest(int index, Transform parent)
        {
            var batch = new Decor.Batch();
            Material Candy(string hex, float translucency = .6f, float smoothness = .72f)
            {
                Color c = Visuals.Hex(hex);
                return Visuals.Gummy(c, smoothness, Color.Lerp(c, Color.white, .15f), translucency, .5f, .4f, .18f);
            }
            Vector3 top = OnHead(0, 90, out _);
            switch (index % 8)
            {
                case 0: // Chile: a crest of candy flames, hot orange outside and yellow at the heart.
                {
                    Material outer = Candy("FF4E1A", 1.5f, .8f);
                    Material inner = Candy("FFC93A", 1.3f, .8f);
                    var tongues = new[] { (0f, 0f, 1f), (-30f, -14f, .78f), (30f, 14f, .78f), (0f, 180f, .62f) };
                    foreach (var (roll, yaw, size) in tongues)
                    {
                        Quaternion r = Quaternion.Euler(0, yaw, 0) * Quaternion.Euler(-12, 0, roll);
                        batch.Add(Leaf(.56f, .3f, .12f), outer, top + new Vector3(0, -.06f, 0), r, Vector3.one * size);
                        batch.Add(Leaf(.34f, .18f, .12f), inner, top + new Vector3(0, -.04f, .02f), r, Vector3.one * size);
                    }
                    break;
                }
                case 1: // Marea: a breaking wave crest with foam at its lip.
                {
                    Material water = Candy("39C7D8", 1.2f, .88f);
                    Material foam = Candy("F2FBFF", .4f, .6f);
                    var path = new[]
                    {
                        OnHead(180, 42, out _, -.03f), OnHead(180, 72, out _, .02f), top + new Vector3(0, .15f, -.02f),
                        top + new Vector3(0, .21f, .11f), top + new Vector3(0, .15f, .23f), top + new Vector3(0, .06f, .2f),
                        top + new Vector3(0, .05f, .12f)
                    };
                    batch.Add(MeshKit.Tube("ola-marea-grande", path, .095f, 14, .03f), water, Vector3.zero, Quaternion.identity, Vector3.one);
                    batch.Add(MeshKit.Sphere(14, 10), foam, top + new Vector3(0, .205f, .16f), Quaternion.identity, new Vector3(.15f, .11f, .13f));
                    batch.Add(MeshKit.Sphere(14, 10), foam, top + new Vector3(.045f, .15f, .23f), Quaternion.identity, new Vector3(.09f, .08f, .09f));
                    batch.Add(MeshKit.Sphere(14, 10), foam, top + new Vector3(-.05f, .17f, .21f), Quaternion.identity, new Vector3(.08f, .07f, .08f));
                    batch.Add(MeshKit.Sphere(14, 10), foam, top + new Vector3(0, .09f, .235f), Quaternion.identity, new Vector3(.07f, .06f, .07f));
                    break;
                }
                case 2: // Elote: husks peeled back down the sides and a tuft of silk on top.
                {
                    Material husk = Candy("9CC94A", .7f, .6f);
                    Material dry = Candy("D8C27A", .6f, .55f);
                    Material silk = Candy("D9A441", .5f, .5f);
                    foreach (float azimuth in new[] { 105f, 150f, 210f, 255f })
                    {
                        Vector3 root = OnHead(azimuth, 76, out _, -.01f);
                        Vector3 tip = OnHead(azimuth, 5, out Vector3 tipNormal, .07f);
                        // The husk runs from root to tip with its flat side lying against the head.
                        Vector3 along = (tip - root).normalized;
                        Vector3 outward = (tipNormal - Vector3.Dot(tipNormal, along) * along).normalized;
                        Quaternion r = Quaternion.LookRotation(outward, along);
                        float length = (tip - root).magnitude;
                        batch.Add(Leaf(length, .3f, .045f), azimuth < 180 ? husk : dry, root, r, Vector3.one);
                    }
                    for (int i = 0; i < 7; i++)
                    {
                        float yaw = i * 51 * Mathf.Deg2Rad;
                        var drift = new Vector3(Mathf.Sin(yaw), 0, Mathf.Cos(yaw));
                        batch.Add(MeshKit.Tube($"pelo-elote-{i}", new[]
                        {
                            top + Vector3.down * .02f, top + Vector3.up * .12f + drift * .02f, top + Vector3.up * .22f + drift * .09f,
                            top + Vector3.up * .2f + drift * .18f
                        }, .016f, 6, .008f), silk, Vector3.zero, Quaternion.identity, Vector3.one);
                    }
                    break;
                }
                case 3: // Jacaranda: a crown of lilac blossoms.
                {
                    Material petals = Candy("B98CFF", .9f, .7f);
                    Material heart = Candy("FFF1A8", .4f, .6f);
                    foreach (float azimuth in new[] { -150f, -100f, -45f, 45f, 100f, 150f, 180f })
                    {
                        Vector3 at = OnHead(azimuth, 52, out Vector3 normal, .005f);
                        Flower(batch, petals, heart, at, Quaternion.FromToRotation(Vector3.up, normal), .21f, 5, 25);
                    }
                    break;
                }
                case 4: // Nopal: two cactus pads with a pink prickly pear flower.
                {
                    Material pad = Candy("4E9E3F", .6f, .55f);
                    Material spines = Visuals.Paint(Visuals.Hex("F4EBC8"), .5f);
                    Material bloom = Candy("FF5FA8", .9f, .7f);
                    Material heart = Candy("FFE066", .4f, .6f);
                    for (int side = -1; side <= 1; side += 2)
                    {
                        Vector3 at = OnHead(side * 35, 62, out _, -.02f) + Vector3.up * .1f;
                        Quaternion tilt = Quaternion.Euler(0, 0, -side * 24) * Quaternion.Euler(0, side * 12, 0);
                        batch.Add(MeshKit.Sphere(20, 14), pad, at, tilt, new Vector3(.23f, .31f, .075f));
                        for (int s = 0; s < 6; s++)
                        {
                            var spot = new Vector3(((s % 3) - 1) * .055f, (s / 3 - .5f) * .1f, .035f);
                            batch.Add(MeshKit.Sphere(6, 4), spines, at + tilt * spot, tilt, Vector3.one * .018f);
                            batch.Add(MeshKit.Sphere(6, 4), spines, at + tilt * new Vector3(spot.x, spot.y, -spot.z), tilt, Vector3.one * .018f);
                        }
                    }
                    Vector3 flower = OnHead(35, 62, out _, -.02f) + Vector3.up * .1f + Quaternion.Euler(0, 0, -24) * Vector3.up * .14f;
                    Flower(batch, bloom, heart, flower, Quaternion.Euler(0, 0, -20), .12f, 7, 35);
                    break;
                }
                case 5: // Pitaya: dragon fruit scales along the crest, pink with green tips.
                {
                    Material pink = Candy("FF3F86", .9f, .75f);
                    Material tip = Candy("7CCB3A", .6f, .65f);
                    for (int i = 0; i < 5; i++)
                    {
                        float elevation = 34 + i * 28;
                        Vector3 at = OnHead(0, elevation, out Vector3 normal, -.01f);
                        Quaternion up = Quaternion.LookRotation(Vector3.Cross(Vector3.right, normal), normal);
                        Quaternion lean = up * Quaternion.Euler(-35, 0, 0);
                        float size = (i == 2 ? 1.1f : i == 0 || i == 4 ? .75f : .95f) * 1.35f;
                        batch.Add(Leaf(.24f, .15f, .04f), pink, at, lean, Vector3.one * size);
                        batch.Add(Leaf(.09f, .06f, .03f), tip, at + lean * Vector3.up * .2f * size, lean * Quaternion.Euler(-20, 0, 0), Vector3.one * size);
                    }
                    break;
                }
                case 6: // Obsidiana: shards of volcanic glass with embers inside.
                {
                    Material glass = Visuals.Paint(Visuals.Hex("17141C"), .96f, .2f);
                    Material ember = Visuals.Glow(Visuals.Hex("FF5A2A"), 4.5f);
                    var shards = new[] { (0f, 72f, .4f, 0f), (-38f, 58f, .28f, 18f), (40f, 60f, .3f, -16f), (180f, 70f, .22f, 0f) };
                    foreach (var (azimuth, elevation, height, roll) in shards)
                    {
                        Vector3 at = OnHead(azimuth, elevation, out Vector3 normal, -.03f);
                        Quaternion r = Quaternion.FromToRotation(Vector3.up, normal) * Quaternion.Euler(0, azimuth, roll);
                        batch.Add(MeshKit.Cylinder(5, true, 0), glass, at + normal * height * .5f, r, new Vector3(.14f, height, .13f));
                        batch.Add(MeshKit.Cylinder(5, true, 0), ember, at + normal * height * .2f, r, new Vector3(.05f, height * .45f, .045f), false);
                    }
                    break;
                }
                default: // Cempasúchil: a big marigold over one ear and a bud.
                {
                    Material outer = Candy("FF7A12", .8f, .62f);
                    Material inner = Candy("FFB020", .8f, .62f);
                    Material heart = Candy("B8480E", .3f, .5f);
                    Vector3 at = OnHead(48, 52, out Vector3 normal, .03f);
                    Flower(batch, outer, heart, at, Quaternion.FromToRotation(Vector3.up, normal), .42f, 15, 16, 4, inner);
                    Vector3 bud = OnHead(-40, 62, out Vector3 budNormal, .02f);
                    Flower(batch, inner, heart, bud, Quaternion.FromToRotation(Vector3.up, budNormal), .25f, 12, 28, 3, outer);
                    break;
                }
            }
            batch.Build(parent, "Adorno");
        }
    }
}
