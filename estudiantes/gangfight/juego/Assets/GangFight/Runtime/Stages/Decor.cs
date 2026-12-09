using System.Collections.Generic;
using UnityEngine;

namespace GangFight
{
    // Reusable dressing for the stages: trees, lights, festive strings, candles, flowers and clutter.
    // Everything here is decoration without colliders; repeated pieces are merged into few meshes.
    internal static class Decor
    {
        // ---------- Batching ----------

        // Collects placed meshes per material and merges each group into one renderer.
        internal sealed class Batch
        {
            private readonly Dictionary<Material, List<MeshKit.Part>> groups = new();
            private readonly Dictionary<Material, bool> shadows = new();

            public void Add(Mesh mesh, Material material, Vector3 position, Quaternion rotation, Vector3 scale, bool castShadows = true,
                int palette = -1, Vector4 extra = default)
            {
                if (!material)
                    return;
                if (!groups.TryGetValue(material, out List<MeshKit.Part> parts))
                    groups[material] = parts = new List<MeshKit.Part>();
                parts.Add(new MeshKit.Part(mesh, Matrix4x4.TRS(position, rotation, scale), palette, extra));
                shadows[material] = shadows.TryGetValue(material, out bool any) ? any || castShadows : castShadows;
            }

            public void Add(Mesh mesh, Material material, Matrix4x4 pose, bool castShadows = true)
            {
                if (!material)
                    return;
                if (!groups.TryGetValue(material, out List<MeshKit.Part> parts))
                    groups[material] = parts = new List<MeshKit.Part>();
                parts.Add(new MeshKit.Part(mesh, pose));
                shadows[material] = shadows.TryGetValue(material, out bool any) ? any || castShadows : castShadows;
            }

            public void Build(Transform parent, string name)
            {
                if (!Visuals.Enabled)
                    return;
                float started = Time.realtimeSinceStartup;
                int count = 0;
                foreach (var pair in groups)
                {
                    List<MeshKit.Part> parts = pair.Value;
                    // Keep each merged mesh to a sensible size for culling.
                    for (int start = 0; start < parts.Count; start += 600)
                    {
                        var slice = parts.GetRange(start, Mathf.Min(600, parts.Count - start));
                        Visuals.Mesh(name, MeshKit.Combine(slice, name), parent, Vector3.zero, Vector3.one, pair.Key, shadows[pair.Key]);
                    }
                    count += parts.Count;
                }
                groups.Clear();
                shadows.Clear();
                if (Surfaces.Profile)
                    Debug.Log($"GANGFIGHT_BATCH {(Time.realtimeSinceStartup - started) * 1000:F0}ms {count} parts {name}");
            }
        }

        // ---------- Shared materials ----------

        private static Material leavesDark, leavesLight, leavesDry;

        public static Material Leaves(int kind = 0)
        {
            Texture2D atlas = kind switch
            {
                1 => Surfaces.Leaves(Visuals.Hex("2F5A2C"), Visuals.Hex("8DBA4E"), 62),
                2 => Surfaces.Leaves(Visuals.Hex("4E5A2A"), Visuals.Hex("A7A04E"), 63),
                _ => Surfaces.Leaves(Visuals.Hex("1D3F25"), Visuals.Hex("4F8A3C"), 61)
            };
            return kind switch
            {
                1 => leavesLight ? leavesLight : leavesLight = Visuals.Foliage(atlas, Color.white),
                2 => leavesDry ? leavesDry : leavesDry = Visuals.Foliage(atlas, Color.white),
                _ => leavesDark ? leavesDark : leavesDark = Visuals.Foliage(atlas, Color.white)
            };
        }

        // ---------- Trees ----------

        internal enum TreeKind { Broad, Columnar, Palm, Pine, Ceiba }

        // A tree with a curved bark trunk, a few limbs and leaf-card clumps. Adds to batches.
        public static void Tree(Batch batch, Material bark, Material leaves, Vector3 foot, float height, TreeKind kind, int seed)
        {
            var random = new System.Random(seed);
            float R() => (float)random.NextDouble();
            float lean = (R() - .5f) * .25f, turn = R() * 360;
            Quaternion yaw = Quaternion.Euler(0, turn, 0);
            float radius = kind switch
            {
                TreeKind.Palm => .16f,
                TreeKind.Columnar => .18f,
                TreeKind.Pine => .2f,
                TreeKind.Ceiba => .55f,
                _ => .24f
            } * Mathf.Sqrt(height / 8);
            float trunkHeight = kind switch
            {
                TreeKind.Palm => height,
                TreeKind.Columnar => height * .35f,
                TreeKind.Pine => height * .9f,
                TreeKind.Ceiba => height * .6f,
                _ => height * .55f
            };
            var path = new Vector3[7];
            for (int i = 0; i < path.Length; i++)
            {
                float t = (float)i / (path.Length - 1);
                float bend = kind == TreeKind.Palm ? Mathf.Pow(t, 2) * height * .18f : t * t * height * .05f;
                path[i] = new Vector3(lean * t * trunkHeight + bend, t * trunkHeight, (R() - .5f) * .1f * t);
            }
            Mesh trunk = MeshKit.Tube($"tronco-{kind}-{seed}-{height:F1}", path, radius, 9, radius * (kind == TreeKind.Palm ? .7f : .45f));
            batch.Add(trunk, bark, foot, yaw, Vector3.one);
            if (kind == TreeKind.Ceiba)
            {
                // Buttress roots.
                for (int i = 0; i < 5; i++)
                {
                    float a = i * 72 + R() * 20;
                    var root = MeshKit.Tube($"raiz-{seed}-{i}", new[]
                    {
                        new Vector3(0, 1.4f, 0), new Vector3(.5f, .6f, 0), new Vector3(1.3f, .1f, 0), new Vector3(1.9f, -.2f, 0)
                    }, radius * .45f, 6, .05f);
                    batch.Add(root, bark, foot, Quaternion.Euler(0, a, 0), Vector3.one);
                }
            }
            Vector3 top = yaw * path[path.Length - 1];
            Mesh clump;
            switch (kind)
            {
                case TreeKind.Palm:
                    clump = MeshKit.Foliage($"palma-{seed % 4}", seed % 4, 16, .5f, .3f, 2.4f, 1, .9f);
                    batch.Add(clump, leaves, foot + top, Quaternion.Euler(0, R() * 360, 0), Vector3.one * (height / 8), false);
                    break;
                case TreeKind.Columnar:
                    for (int i = 0; i < 4; i++)
                    {
                        clump = MeshKit.Foliage($"ahuejote-{(seed + i) % 6}", 100 + (seed + i) % 6, 44, .55f, height * .2f, 1.1f, 3, .1f);
                        batch.Add(clump, leaves, foot + yaw * new Vector3(lean * (.4f + i * .15f) * height, height * (.3f + i * .17f), 0),
                            Quaternion.Euler(0, R() * 360, 0), new Vector3(1, 1, 1) * (.8f + .2f * (3 - i) / 3f), false);
                    }
                    break;
                case TreeKind.Pine:
                    for (int i = 0; i < 6; i++)
                    {
                        float t = (i + 1) / 7f;
                        clump = MeshKit.Foliage($"pino-{(seed + i) % 5}", 200 + (seed + i) % 5, 26, 1.6f * (1 - t * .8f), .5f, 1.2f, 2, .5f);
                        batch.Add(clump, leaves, foot + new Vector3(0, height * (.25f + t * .72f), 0), Quaternion.Euler(0, R() * 360, 0),
                            Vector3.one * (height / 10), false);
                    }
                    break;
                default:
                {
                    int limbs = kind == TreeKind.Ceiba ? 6 : 4;
                    float spread = kind == TreeKind.Ceiba ? height * .45f : height * .28f;
                    for (int i = 0; i < limbs; i++)
                    {
                        float a = i * 360f / limbs + R() * 30;
                        Vector3 dir = Quaternion.Euler(0, a, 0) * Vector3.forward;
                        Vector3 end = top + dir * spread * (.6f + R() * .4f) + Vector3.up * height * (.08f + R() * .12f);
                        var limb = MeshKit.Tube($"rama-{seed}-{i}", new[] { top - Vector3.up * height * .05f, Vector3.Lerp(top, end, .5f) + Vector3.up * height * .06f, end },
                            radius * .4f, 6, radius * .15f);
                        batch.Add(limb, bark, foot, Quaternion.identity, Vector3.one);
                        clump = MeshKit.Foliage($"copa-{kind}-{(seed + i) % 6}", 300 + (seed + i) % 6, kind == TreeKind.Ceiba ? 90 : 64,
                            spread * .55f, spread * .35f, kind == TreeKind.Ceiba ? 2.2f : 1.5f, 0, .2f);
                        batch.Add(clump, leaves, foot + end, Quaternion.Euler(0, R() * 360, 0), Vector3.one, false);
                    }
                    clump = MeshKit.Foliage($"centro-{kind}-{seed % 4}", 400 + seed % 4, 80, spread * .6f, spread * .45f, kind == TreeKind.Ceiba ? 2.4f : 1.8f, 0, .15f);
                    batch.Add(clump, leaves, foot + top + Vector3.up * height * .12f, Quaternion.identity, Vector3.one, false);
                    break;
                }
            }
        }

        // Ground plants: grass tufts, reeds or ferns from the leaf atlas.
        public static void Plants(Batch batch, Material leaves, Vector3 center, Vector2 area, int count, int row, float size, int seed,
            System.Func<Vector3, float> ground = null)
        {
            var random = new System.Random(seed);
            for (int i = 0; i < count; i++)
            {
                var p = center + new Vector3(((float)random.NextDouble() - .5f) * area.x, 0, ((float)random.NextDouble() - .5f) * area.y);
                if (ground != null)
                    p.y = ground(p);
                Mesh clump = MeshKit.Foliage($"mata-{row}-{seed % 5}-{i % 4}", 500 + row * 10 + i % 4, row == 2 ? 10 : 7, .3f, .15f, size, row, row == 2 ? .6f : -.4f);
                batch.Add(clump, leaves, p, Quaternion.Euler(0, (float)random.NextDouble() * 360, 0), Vector3.one * (.7f + (float)random.NextDouble() * .6f), false);
            }
        }

        // ---------- Festive strings and lights ----------

        // Papel picado flags along a sagging line.
        public static void PapelPicado(Transform parent, string key, Vector3 a, Vector3 b, float sag, float size = .42f)
        {
            if (!Visuals.Enabled)
                return;
            Material paper = Visuals.Particles(TextureKit.PapelPicado(), false);
            Visuals.Mesh("Papel picado", MeshKit.Bunting(key, a, b, sag, Mathf.Max(2, Mathf.RoundToInt(Vector3.Distance(a, b) / (size * 1.45f))), size), parent,
                Vector3.zero, Vector3.one, paper, false);
            Visuals.Mesh("Cordel", MeshKit.Tube($"cordel-{key}", MeshKit.Cable(a, b, sag, 14), .008f, 4), parent, Vector3.zero, Vector3.one,
                Visuals.Paint(Visuals.Hex("EDE6D6"), .2f), false);
        }

        // A string of warm bulbs; every few bulbs carries a real light.
        public static void Bulbs(Transform parent, Batch batch, string key, Vector3 a, Vector3 b, float sag, int bulbs, Color color,
            float glow = 6, int lightEvery = 0, float lightIntensity = 1.2f, float lightRange = 5)
        {
            if (!Visuals.Enabled)
                return;
            Material wire = Visuals.Paint(Visuals.Hex("1E1C1A"), .3f);
            batch.Add(MeshKit.Tube($"cable-{key}", MeshKit.Cable(a, b, sag, 16), .012f, 4), wire, Vector3.zero, Quaternion.identity, Vector3.one, false);
            Material bulb = Visuals.Glow(color, glow);
            Mesh sphere = MeshKit.Sphere(10, 7);
            for (int i = 0; i < bulbs; i++)
            {
                float t = (i + .5f) / bulbs;
                Vector3 p = MeshKit.Sag(a, b, sag, t) + Vector3.down * .07f;
                batch.Add(sphere, bulb, p, Quaternion.identity, new Vector3(.08f, .11f, .08f), false);
                if (lightEvery > 0 && i % lightEvery == lightEvery / 2)
                    StageEffects.Lamp(parent, "Foco de guirnalda", p + Vector3.down * .1f, color, lightIntensity, lightRange);
            }
        }

        // A glowing paper lantern hanging from a short cord, with an optional light.
        public static Transform Lantern(Transform parent, Batch batch, Vector3 position, Color color, float size = .35f, float lightIntensity = 0,
            float range = 5)
        {
            Material paper = Visuals.Glow(color, 2.2f, Color.Lerp(color, Color.white, .4f));
            Mesh body = MeshKit.Lathe("farol-papel", MeshKit.SmoothProfile(new[]
            {
                new Vector2(-.5f, .05f), new Vector2(-.42f, .3f), new Vector2(-.2f, .48f), new Vector2(.15f, .5f), new Vector2(.38f, .34f),
                new Vector2(.5f, .08f)
            }), 18);
            batch.Add(body, paper, position, Quaternion.identity, Vector3.one * size, false);
            Material cap = Visuals.Paint(Visuals.Hex("2A2222"), .4f);
            batch.Add(MeshKit.Cylinder(12), cap, position + Vector3.up * size * .52f, Quaternion.identity, new Vector3(size * .35f, size * .06f, size * .35f), false);
            batch.Add(MeshKit.Cylinder(12), cap, position - Vector3.up * size * .52f, Quaternion.identity, new Vector3(size * .35f, size * .06f, size * .35f), false);
            if (lightIntensity > 0)
                return StageEffects.Lamp(parent, "Luz de farol", position, color, lightIntensity, range)?.transform;
            return null;
        }

        // Candles of varied heights with glowing flames; returns the flame positions.
        public static List<Vector3> Candles(Batch batch, Vector3 center, float radius, int count, int seed, float scale = 1)
        {
            var random = new System.Random(seed);
            var flames = new List<Vector3>();
            Material wax = Visuals.Paint(Visuals.Hex("F3E9D2"), .35f);
            Material waxRed = Visuals.Paint(Visuals.Hex("C9302C"), .35f);
            Material flame = Visuals.Glow(Visuals.Hex("FFB347"), 9, Visuals.Hex("FFD27A"));
            Mesh cylinder = MeshKit.Cylinder(10);
            Mesh drop = MeshKit.Lathe("llama-vela", new[] { new Vector2(0, 0), new Vector2(.25f, .45f), new Vector2(.6f, .45f), new Vector2(1, 0) }, 8);
            for (int i = 0; i < count; i++)
            {
                float a = (float)random.NextDouble() * Mathf.PI * 2, d = Mathf.Sqrt((float)random.NextDouble()) * radius;
                float h = (.08f + (float)random.NextDouble() * .22f) * scale, w = (.035f + (float)random.NextDouble() * .03f) * scale;
                var p = center + new Vector3(Mathf.Cos(a) * d, 0, Mathf.Sin(a) * d);
                batch.Add(cylinder, random.NextDouble() < .2 ? waxRed : wax, p + Vector3.up * h / 2, Quaternion.identity, new Vector3(w, h, w), false);
                Vector3 tip = p + Vector3.up * (h + .012f * scale);
                batch.Add(drop, flame, tip, Quaternion.identity, new Vector3(.02f, .06f, .02f) * scale, false);
                flames.Add(tip + Vector3.up * .02f * scale);
            }
            return flames;
        }

        // Cempasúchil (marigold) blooms: ruffled orange balls scattered or along a line.
        public static void Marigolds(Batch batch, Vector3 center, Vector3 area, int count, int seed, float size = .09f)
        {
            var random = new System.Random(seed);
            Material[] blooms =
            {
                Visuals.Paint(Visuals.Hex("FF8C00"), .25f), Visuals.Paint(Visuals.Hex("FFA51F"), .25f), Visuals.Paint(Visuals.Hex("F26B0F"), .25f)
            };
            Mesh ball = MeshKit.Rock(77, .5f, 1);
            for (int i = 0; i < count; i++)
            {
                var p = center + new Vector3(((float)random.NextDouble() - .5f) * area.x, ((float)random.NextDouble() - .5f) * area.y,
                    ((float)random.NextDouble() - .5f) * area.z);
                batch.Add(ball, blooms[random.Next(blooms.Length)], p, Quaternion.Euler((float)random.NextDouble() * 360, (float)random.NextDouble() * 360, 0),
                    Vector3.one * size * (.7f + (float)random.NextDouble() * .6f), false);
            }
        }

        // ---------- Clutter ----------

        public static void Rocks(Batch batch, Material material, Vector3 center, Vector2 area, int count, float size, int seed, float flatten = .3f,
            System.Func<Vector3, float> ground = null)
        {
            var random = new System.Random(seed);
            for (int i = 0; i < count; i++)
            {
                var p = center + new Vector3(((float)random.NextDouble() - .5f) * area.x, 0, ((float)random.NextDouble() - .5f) * area.y);
                if (ground != null)
                    p.y = ground(p);
                float s = size * (.4f + (float)random.NextDouble() * .9f);
                batch.Add(MeshKit.Rock(seed * 7 + i % 6, .4f, 2, flatten), material, p + Vector3.up * s * .15f,
                    Quaternion.Euler(0, (float)random.NextDouble() * 360, 0), new Vector3(s * (1 + (float)random.NextDouble() * .5f), s, s));
            }
        }

        // A red plastic chair, the kind at every Mexican party.
        public static void PlasticChair(Batch batch, Material plastic, Vector3 position, float yaw)
        {
            Quaternion turn = Quaternion.Euler(0, yaw, 0);
            Mesh box = MeshKit.RoundedBox(new Vector3(.44f, .04f, .42f), .015f);
            batch.Add(box, plastic, position + turn * new Vector3(0, .44f, 0), turn, Vector3.one);
            batch.Add(MeshKit.RoundedBox(new Vector3(.44f, .42f, .03f), .015f), plastic, position + turn * new Vector3(0, .68f, -.2f), turn * Quaternion.Euler(-8, 0, 0), Vector3.one);
            Mesh leg = MeshKit.RoundedBox(new Vector3(.035f, .45f, .035f), .012f);
            for (int x = -1; x <= 1; x += 2)
                for (int z = -1; z <= 1; z += 2)
                    batch.Add(leg, plastic, position + turn * new Vector3(x * .19f, .22f, z * .18f), turn * Quaternion.Euler(z * 4, 0, -x * 4), Vector3.one);
        }

        // A clay pot (maceta) with a leafy plant.
        public static void PottedPlant(Batch batch, Material clay, Material leaves, Vector3 position, float size, int seed)
        {
            Mesh pot = MeshKit.Lathe("maceta", new[]
            {
                new Vector2(0, 0), new Vector2(0, .3f), new Vector2(.05f, .34f), new Vector2(.6f, .42f), new Vector2(.62f, .48f), new Vector2(.66f, .48f),
                new Vector2(.66f, .4f)
            }, 18);
            batch.Add(pot, clay, position, Quaternion.identity, Vector3.one * size);
            Mesh plant = MeshKit.Foliage($"maceta-{seed % 4}", 600 + seed % 4, 14, .25f, .35f, .45f, seed % 2 == 0 ? 0 : 2, -.2f);
            batch.Add(plant, leaves, position + Vector3.up * size * .6f, Quaternion.Euler(0, seed * 47 % 360, 0), Vector3.one * size * 1.6f, false);
        }

        // ---------- Audience ----------

        // Palette layout shared by every crowd: shirts, skins, hair, mask colors and seat colors.
        public static readonly Color[] CrowdColors =
        {
            Visuals.Hex("D8323A"), Visuals.Hex("13A5A8"), Visuals.Hex("F2B32E"), Visuals.Hex("8B5CE0"), Visuals.Hex("EDEDED"), Visuals.Hex("1E8A47"),
            Visuals.Hex("F26AA8"), Visuals.Hex("2A49C8"), Visuals.Hex("F07A22"), Visuals.Hex("222226"), Visuals.Hex("8C8C96"), Visuals.Hex("7A1F2E"),
            Visuals.Hex("C68B5E"), Visuals.Hex("8D5A3B"), Visuals.Hex("E3AE86"), Visuals.Hex("6B4630"), Visuals.Hex("B57A52"),
            Visuals.Hex("17130F"), Visuals.Hex("3A2418"), Visuals.Hex("6E4A2A"), Visuals.Hex("9A9690"),
            Visuals.Hex("E8B830"), Visuals.Hex("C9CED6"), Visuals.Hex("C8202C"), Visuals.Hex("1D3FB8"), Visuals.Hex("16984A"), Visuals.Hex("E0459A"),
            Visuals.Hex("1F2A6B"), Visuals.Hex("8E1E2A"), Visuals.Hex("2E2E36"), Visuals.Hex("F4E9D0")
        };
        public const int Shirts = 0, ShirtCount = 12, Skins = 12, SkinCount = 5, Hair = 17, HairCount = 4, MaskColors = 21, MaskCount = 6, SeatBlue = 27,
            SeatRed = 28, SeatDark = 29, Cream = 30;

        // One standing fan merged into `parts`. Feet at `feet`, facing `forward`.
        public static void Fan(List<MeshKit.Part> parts, System.Random random, Vector3 feet, Vector3 forward, float excitement = 1)
        {
            Quaternion facing = Quaternion.LookRotation(forward, Vector3.up);
            float scale = .88f + (float)random.NextDouble() * .24f;
            int shirt = Shirts + random.Next(ShirtCount);
            bool masked = random.NextDouble() < .16;
            int head = masked ? MaskColors + random.Next(MaskCount) : Skins + random.Next(SkinCount);
            float phase = (float)random.NextDouble() * 20, speed = 2.5f + (float)random.NextDouble() * 4.5f;
            float jump = (random.NextDouble() < .35 ? .1f + (float)random.NextDouble() * .12f : .02f) * excitement;
            var extra = new Vector4(phase, speed, jump, 0);
            Mesh body = MeshKit.Capsule(.19f, .3f, 8, 2);
            Mesh sphere = MeshKit.Sphere(8, 6);
            parts.Add(new MeshKit.Part(body, Matrix4x4.TRS(feet + Vector3.up * .5f * scale, facing, Vector3.one * scale), shirt, extra));
            parts.Add(new MeshKit.Part(sphere, Matrix4x4.TRS(feet + Vector3.up * .98f * scale, facing, Vector3.one * .3f * scale), head, extra));
            if (!masked)
                parts.Add(new MeshKit.Part(sphere, Matrix4x4.TRS(feet + facing * new Vector3(0, 1.03f, -.04f) * scale, facing,
                    new Vector3(.31f, .26f, .3f) * scale), Hair + random.Next(HairCount), extra));
            if (random.NextDouble() < .4)
            {
                Mesh arm = MeshKit.Capsule(.055f, .32f, 6, 1);
                var armExtra = new Vector4(phase, speed, jump, 1);
                for (int side = -1; side <= 1; side += 2)
                    parts.Add(new MeshKit.Part(arm, Matrix4x4.TRS(feet + facing * new Vector3(side * .2f, 1.2f, .02f) * scale,
                        facing * Quaternion.Euler(0, 0, side * -16), Vector3.one * scale), shirt, armExtra));
            }
        }

        // A cable hanging between two points.
        public static void Cable(Batch batch, Material material, string key, Vector3 a, Vector3 b, float sag, float radius = .012f)
        {
            batch.Add(MeshKit.Tube($"cable-{key}", MeshKit.Cable(a, b, sag, 14), radius, 5), material, Vector3.zero, Quaternion.identity, Vector3.one, false);
        }
    }
}
