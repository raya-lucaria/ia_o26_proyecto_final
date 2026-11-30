using System.Collections.Generic;
using UnityEngine;

namespace GangFight
{
    // A rope-and-plank suspension bridge across the Barranca del Cobre at sunrise. The wind rocks the bridge
    // from side to side, harder in gusts; two rocky ledges anchor it. Toss rivals under or over the hand ropes
    // into the canyon, or off the ledges' canyon edge.
    internal sealed class CanyonStage : Stage
    {
        private const float Span = 5.5f, Width = 2.2f, LedgeEnd = 11.5f, LedgeHalf = 3.5f, RailHeight = 1.05f;
        private Rigidbody bridge;
        private MovingPlatform motion;

        public override string Id => "barranca";
        public override float KillHeight => -5;
        public override float HalfSize => 8;
        public override float CameraDistanceScale => .95f;
        public override Vector3 CameraDirection => new Vector3(.05f, .62f, -1).normalized;

        public override Ambience Ambience => new()
        {
            SkyTop = Visuals.Hex("4A7AC8"), SkyHorizon = Visuals.Hex("FFC89A"), SkyBottom = Visuals.Hex("8A6A6A"),
            SunColor = Visuals.Hex("FFC48A"), SunDirection = new Vector3(.22f, .24f, .95f), SunIntensity = 2.2f, SunSize = .03f, HorizonGlow = 1.3f,
            Clouds = .45f, CloudColor = Visuals.Hex("FFD8C0"), CloudShade = Visuals.Hex("8A7A9A"),
            AmbientSky = Visuals.Hex("8AA4D8"), AmbientEquator = Visuals.Hex("D8A488"), AmbientGround = Visuals.Hex("7A5040"),
            AmbientIntensity = 1.1f, Bounce = Visuals.Hex("C0784A"),
            FogColor = Visuals.Hex("5A464C"), FogDensity = .0062f, Reflections = 1, ProbeOffset = new Vector3(0, 2, 0),
            Exposure = .15f, Bloom = .6f, Saturation = 10, Contrast = 15, Vignette = .28f, Flares = .4f, LensDirt = .25f, Grain = .1f,
            ShadowTone = Visuals.Hex("5A6AB0"), HighlightTone = Visuals.Hex("FFC080"), ToneBalance = 10
        };

        // Gentle roll most of the time, stronger when a gust comes down the canyon.
        private Quaternion Sway(float time)
        {
            float gust = Mathf.SmoothStep(0, 1, Mathf.Clamp01(Mathf.Sin(time * 2 * Mathf.PI / 16) * 1.4f));
            float roll = Mathf.Sin(time * 2 * Mathf.PI / 3.1f) * (2.2f + gust * 4);
            float yaw = Mathf.Sin(time * 2 * Mathf.PI / 5.3f + 1) * .6f * (1 + gust);
            return Quaternion.Euler(roll, yaw, 0);
        }

        private Vector3 Bob(float time) => Vector3.up * (Mathf.Sin(time * 2 * Mathf.PI / 3.1f * 2) * .03f);

        public override void Build()
        {
            for (int side = -1; side <= 1; side += 2)
            {
                float middle = side * (Span + LedgeEnd) / 2;
                Solid(root, "Risco", new Vector3(middle, -1, 0), new Vector3(LedgeEnd - Span, 2, LedgeHalf * 2));
                // Boulders close the ledge at the back and the sides; only the canyon edge is open.
                Solid(root, "Peñasco", new Vector3(side * (LedgeEnd + .3f), .6f, 0), new Vector3(.6f, 1.4f, LedgeHalf * 2 + 1.2f), layer: 0);
                Solid(root, "Peñasco", new Vector3(middle, .55f, LedgeHalf + .3f), new Vector3(LedgeEnd - Span, 1.3f, .6f), layer: 0);
                Solid(root, "Peñasco", new Vector3(middle, .55f, -LedgeHalf - .3f), new Vector3(LedgeEnd - Span, 1.3f, .6f), layer: 0);
                // Posts anchoring the bridge on each ledge.
                for (int z = -1; z <= 1; z += 2)
                    Solid(root, "Poste del puente", new Vector3(side * (Span + .3f), .8f, z * (Width / 2 + .15f)), new Vector3(.22f, 1.6f, .22f), layer: 0);
            }
            bridge = Platform("Puente colgante", Vector3.zero, Quaternion.identity);
            motion = bridge.GetComponent<MovingPlatform>();
            Transform b = bridge.transform;
            Solid(b, "Tablones", new Vector3(0, -.1f, 0), new Vector3(Span * 2 + .2f, .2f, Width));
            for (int z = -1; z <= 1; z += 2)
            {
                var rail = new GameObject("Pasamanos");
                rail.transform.SetParent(b, false);
                rail.transform.SetLocalPositionAndRotation(new Vector3(0, RailHeight, z * Width / 2), Quaternion.Euler(0, 0, 90));
                var capsule = rail.AddComponent<CapsuleCollider>();
                capsule.radius = .05f;
                capsule.height = Span * 2;
            }
            Material crate = Visuals.Enabled ? Visuals.Surface(Surfaces.Planks(Visuals.Hex("B8925E"), Visuals.Hex("6A4A2A"), 4, 151), new Vector2(1, 1)) : null;
            Prop("Caja", new Vector3(-9.6f, .36f, 2.2f), new Vector3(.72f, .72f, .72f), 4, crate);
            Prop("Caja", new Vector3(9.4f, .36f, -2.3f), new Vector3(.72f, .72f, .72f), 4, crate);
        }

        public override void ResetMotion()
        {
            base.ResetMotion();
            motion.Teleport(arena.Center, Sway(0));
            if (Visuals.Enabled)
                Smoothing.Snap(bridge);
        }

        public override void Step(float dt)
        {
            base.Step(dt);
            motion.MoveTo(arena.Center + Bob(clock), Sway(clock), dt);
        }

        public override (Vector3 position, Vector3 facing) Spawn(int order, int count, float baseAngle)
        {
            Vector3[] seats = { new(-8.2f, 0, -1.3f), new(8.2f, 0, 1.3f), new(-8.2f, 0, 1.5f), new(8.2f, 0, -1.5f) };
            Vector3 seat = seats[order % seats.Length];
            return (seat, seat.x < 0 ? Vector3.right : Vector3.left);
        }

        public override bool IsOut(Vector3 position) =>
            position.y < arena.Center.y + KillHeight || (position - arena.Center).sqrMagnitude > 40 * 40;

        // ---------- Scenery ----------

        public override void BuildScenery()
        {
            Transform t = Group("Barranca");
            BuildCanyon(t);
            BuildLedges(t);
            BuildBridge(t);
            StageEffects.Flock(t, new Vector3(0, -14, 14), 16, 3, 5, Visuals.Hex("2A2220"), 13, 1.2f);
            StageEffects.Flock(t, new Vector3(-10, 6, 30), 22, 4, 4, Visuals.Hex("3A3030"), 17, .9f);
        }

        private void BuildCanyon(Transform t)
        {
            Material cliff = Visuals.Surface(Surfaces.Rock(Visuals.Hex("B8734A"), Visuals.Hex("6A3A26"), 161, 1, 0, 8, Visuals.Hex("5A6A3A"), .2f),
                new Vector2(1, 1), null, 1, 1.4f);
            Material rim = Visuals.Surface(Surfaces.Ground(Visuals.Hex("8A5A3A"), Visuals.Hex("6E7A3E"), 162, .45f, .3f, Visuals.Hex("8A6A3A")), new Vector2(1, 1));
            const float depth = 75, length = 520, back = -140;
            // Two cliff walls running down the canyon, narrowing toward the river far below.
            for (int side = -1; side <= 1; side += 2)
            {
                int s = side;
                Vector3 Point(float u, float v)
                {
                    float z = back + u * length, d = v * depth;
                    // A deep slot under the bridge that opens into a wide valley in the distance; the walls never cross.
                    float wiggle = 3 + Mathf.Sin(z * .02f + s) * 2.5f + Mathf.Sin(z * .055f + s * 2) * 1.2f;
                    float n = MeshKit.Noise3(new Vector3(z * .08f, d * .1f, s * 3), 165) - .5f;
                    float ledge = Mathf.Clamp01(1 - Mathf.Abs(z) / 14);
                    float opening = Mathf.Max(0, z - 30) * .28f * (1 - v * .6f);
                    float x = Span + Mathf.Lerp(wiggle, 0, ledge) + opening + n * 1.8f * (1 - ledge * .6f) - d * .018f;
                    return new Vector3(s * x, -d + n * 1.5f, z);
                }
                Visuals.Mesh("Pared del cañón", MeshKit.Sheet($"canyon{side}", 160, 36, Point, (u, v) => new Vector2((back + u * length) / 8, -v * depth / 8), s < 0),
                    t, Vector3.zero, Vector3.one, cliff, true);
                // The rim and the mountains rising away from the canyon.
                // Terrain coordinates are local: x = 0 is 100 m from the canyon edge, z = 0 is the middle of the canyon run.
                float Height(float x, float z)
                {
                    float away = s * x + 100, worldZ = z + back + length / 2;
                    float ledge = Mathf.Clamp01(1 - (Mathf.Abs(worldZ) - 6) / 10) * Mathf.Clamp01(1 - (away - 9) / 8);
                    float ridges = Mathf.PerlinNoise(x * .015f + s * 9, worldZ * .012f) * 38 + Mathf.PerlinNoise(x * .05f, worldZ * .05f) * 6;
                    float h = Mathf.Max(0, away - 4) * .12f + ridges * Mathf.Clamp01((away - 8) / 30);
                    return Mathf.Lerp(h, -.2f, ledge);
                }
                Visuals.Mesh("Cumbre", MeshKit.Terrain($"cumbre{side}", 200, length, 70, 110, Height, 6), t, new Vector3(s * (Span + 100), 0, back + length / 2),
                    Vector3.one, rim, true);
            }
            // River at the bottom and mist filling the canyon.
            Material water = Visuals.Custom("GangFightWater");
            water.SetColor("_Deep", Visuals.Hex("1A3A3A"));
            water.SetColor("_Shallow", Visuals.Hex("5A9A8A"));
            water.SetColor("_Reflection", Visuals.Hex("4A5A6A"));
            water.SetFloat("_ReflectionStrength", .45f);
            water.SetFloat("_WaveHeight", .05f);
            water.SetFloat("_Choppy", 1.4f);
            water.SetFloat("_Clarity", 1.2f);
            MeshRenderer river = Visuals.Mesh("Río", MeshKit.Grid(10, length, 60), t, new Vector3(0, -depth + 3, back + length / 2), Vector3.one, water, false);
            // The riverbed: gravel and boulders where the canyon widens.
            Material bed = Visuals.Surface(Surfaces.Ground(Visuals.Hex("5A4436"), Visuals.Hex("4A5A34"), 168, .35f, .1f), new Vector2(1, 1));
            Visuals.Mesh("Lecho", MeshKit.Terrain("lecho", 140, length, 40, 110, (x, z) => Mathf.Abs(x) * .08f + Mathf.PerlinNoise(x * .1f, z * .05f) * 2.5f, 8), t,
                new Vector3(0, -depth + 2.2f, back + length / 2), Vector3.one, bed, false);
            river.gameObject.layer = Visuals.WaterLayer;
            var mist = new List<Vector4>();
            var random = new System.Random(166);
            // Thin morning mist low in the gorge, thicker far down the canyon.
            for (int i = 0; i < 26; i++)
            {
                float z = 25 + (float)random.NextDouble() * 260;
                float y = -depth + 4 + (float)random.NextDouble() * 12;
                mist.Add(new Vector4(((float)random.NextDouble() - .5f) * 10, y, z, 7 + (float)random.NextDouble() * 9));
            }
            StageEffects.Puffs(t, "Neblina del cañón", mist, Visuals.Hex("E8CCC4"), Visuals.Hex("5E5478"), .22f, 8, null, 0, new Vector3(0, -.5f, 1).normalized, .2f);
            // Pines along the rims and clinging to the cliffs.
            var batch = new Decor.Batch();
            Material bark = Visuals.Surface(Surfaces.Bark(Visuals.Hex("6A5040"), 167), new Vector2(1, 1));
            Material needles = Decor.Leaves(2);
            for (int i = 0; i < 70; i++)
            {
                int s = i % 2 == 0 ? 1 : -1;
                float z = -30 + (float)random.NextDouble() * 160;
                float x = s * (Span + 7 + (float)random.NextDouble() * 30);
                if (Mathf.Abs(z) < 7 && Mathf.Abs(x) < LedgeEnd + 3)
                    continue;
                float away = s * x - Span;
                float y = Mathf.Max(0, away - 4) * .12f;
                Decor.Tree(batch, bark, needles, new Vector3(x, y - .3f, z), 7 + (float)random.NextDouble() * 6, Decor.TreeKind.Pine, 5000 + i);
            }
            for (int i = 0; i < 16; i++)
            {
                int s = i % 2 == 0 ? 1 : -1;
                float z = 12 + (float)random.NextDouble() * 90, d = 8 + (float)random.NextDouble() * 40;
                Decor.Tree(batch, bark, needles, new Vector3(s * (Span + 1.5f - d * .05f), -d, z), 4 + (float)random.NextDouble() * 3, Decor.TreeKind.Pine, 5100 + i);
            }
            batch.Build(t, "Pinos");
        }

        private void BuildLedges(Transform t)
        {
            var batch = new Decor.Batch();
            Material stone = Visuals.Surface(Surfaces.Rock(Visuals.Hex("9A8270"), Visuals.Hex("5A4A40"), 171, .3f, .1f, 2, Visuals.Hex("6A7A3A"), .35f), new Vector2(1, 1), null, 1, 1.3f);
            Material top = Visuals.Surface(Surfaces.Ground(Visuals.Hex("9A6A44"), Visuals.Hex("7A8A44"), 172, .35f, .2f), new Vector2(1, 1));
            Material grass = Decor.Leaves(2);
            for (int side = -1; side <= 1; side += 2)
            {
                float middle = side * (Span + LedgeEnd) / 2;
                batch.Add(MeshKit.RoundedBox(new Vector3(LedgeEnd - Span + .4f, 1.2f, LedgeHalf * 2 + .4f), .2f, 3, 3), top, new Vector3(middle, -.6f, 0), Quaternion.identity, Vector3.one);
                // Boulders of mixed sizes close the ledge at the back and sides.
                var stones = new System.Random(178 + side);
                float Size() => .9f + (float)stones.NextDouble() * 1.3f;
                for (int i = 0; i < 5; i++)
                {
                    float z = -LedgeHalf + .2f + i * (LedgeHalf * 2 - .4f) / 4 + ((float)stones.NextDouble() - .5f) * .5f;
                    float size = Size();
                    batch.Add(MeshKit.Rock(180 + i, .45f, 2, .25f), stone, new Vector3(side * (LedgeEnd + .4f + size * .2f), size * .3f, z),
                        Quaternion.Euler((float)stones.NextDouble() * 20, (float)stones.NextDouble() * 360, 0), new Vector3(size * 1.1f, size * 1.2f, size));
                }
                for (int i = 0; i < 4; i++)
                    for (int z = -1; z <= 1; z += 2)
                    {
                        float size = Size();
                        batch.Add(MeshKit.Rock(190 + i + (z + 1) * 3, .45f, 2, .3f), stone,
                            new Vector3(side * (Span + 1 + i * 1.6f + (float)stones.NextDouble() * .4f), size * .25f, z * (LedgeHalf + .3f + size * .2f)),
                            Quaternion.Euler(0, (float)stones.NextDouble() * 360, (float)stones.NextDouble() * 15), new Vector3(size * 1.3f, size, size * 1.1f));
                    }
                Decor.Tree(batch, Visuals.Surface(Surfaces.Bark(Visuals.Hex("6A5040"), 167), new Vector2(1, 1)), Decor.Leaves(2),
                    new Vector3(side * (LedgeEnd + 1.6f), 0, side * 2.6f), 6.5f, Decor.TreeKind.Pine, 5200 + side);
                Decor.Plants(batch, grass, new Vector3(middle, 0, 0), new Vector2(LedgeEnd - Span - .6f, LedgeHalf * 2 - .6f), 18, 3, .55f, 174 + side, _ => -.02f);
                Decor.Rocks(batch, stone, new Vector3(middle, 0, 0), new Vector2(LedgeEnd - Span - 1, LedgeHalf * 2 - 1), 6, .25f, 176 + side, .5f, _ => 0);
            }
            // A carved wooden sign at the west ledge.
            var sign = TextureKit.Sign("BARRANCA DEL COBRE", Visuals.Hex("6A4426"), Visuals.Hex("F2E2C0"), false, 10);
            Material board = Visuals.Textured(sign.albedo, Color.white, .3f);
            Material post = Visuals.Surface(Surfaces.Bark(Visuals.Hex("7A5A40"), 177), new Vector2(1, 1));
            batch.Add(MeshKit.RoundedBox(new Vector3(2.6f, 2.6f / sign.aspect, .08f), .02f), board, new Vector3(-10.6f, 1.4f, -LedgeHalf - .2f), Quaternion.Euler(0, 180, 0), Vector3.one);
            for (int k = -1; k <= 1; k += 2)
                batch.Add(MeshKit.Cylinder(8), post, new Vector3(-10.6f + k * 1.1f, .8f, -LedgeHalf - .25f), Quaternion.identity, new Vector3(.12f, 1.8f, .12f));
            batch.Build(t, "Riscos");
        }

        private void BuildBridge(Transform t)
        {
            Material planks = Visuals.Surface(Surfaces.Planks(Visuals.Hex("A8845A"), Visuals.Hex("5A3E24"), 1, 181), new Vector2(1, 1));
            Material log = Visuals.Surface(Surfaces.Bark(Visuals.Hex("6E5440"), 182), new Vector2(1, 2));
            Material rope = Visuals.Surface(Surfaces.Petate(Visuals.Hex("C2A47A"), 183), new Vector2(1, 2));
            Transform visual = Smoothing.Follow(bridge, arena.VisualRoot, "Puente colgante");
            var deck = new Decor.Batch();
            var random = new System.Random(184);
            int slats = 36;
            for (int i = 0; i < slats; i++)
            {
                float x = -Span - .1f + (i + .5f) * (Span * 2 + .2f) / slats;
                deck.Add(MeshKit.RoundedBox(new Vector3(.27f, .08f, Width - .05f), .02f, 2, 0), planks, new Vector3(x, -.04f, ((float)random.NextDouble() - .5f) * .04f),
                    Quaternion.Euler(0, ((float)random.NextDouble() - .5f) * 3, ((float)random.NextDouble() - .5f) * 2), Vector3.one);
            }
            for (int z = -1; z <= 1; z += 2)
            {
                deck.Add(MeshKit.Cylinder(10), log, new Vector3(0, -.16f, z * (Width / 2 - .25f)), Quaternion.Euler(0, 0, 90), new Vector3(.16f, Span * 2 + .2f, .16f));
                deck.Add(MeshKit.Tube($"pasamanos{z}", MeshKit.Cable(new Vector3(-Span - .1f, RailHeight + .05f, z * Width / 2), new Vector3(Span + .1f, RailHeight + .05f, z * Width / 2), .12f, 20), .035f, 6),
                    rope, Vector3.zero, Quaternion.identity, Vector3.one);
                for (int k = 0; k <= 14; k++)
                {
                    float x = -Span + k * (Span * 2 / 14);
                    Vector3 top = MeshKit.Sag(new Vector3(-Span - .1f, RailHeight + .05f, z * Width / 2), new Vector3(Span + .1f, RailHeight + .05f, z * Width / 2), .12f, (x + Span) / (Span * 2));
                    deck.Add(MeshKit.Tube($"tirante{k}", new[] { new Vector3(0, 0, 0), new Vector3(0, top.y + .02f, 0) }, .016f, 4), rope, new Vector3(x, -.02f, z * Width / 2), Quaternion.identity, Vector3.one, false);
                }
            }
            deck.Build(visual, "Puente");
            // End posts with blankets, and the main cables anchored in the rock behind.
            var ends = new Decor.Batch();
            Color[][] palettes =
            {
                new[] { Visuals.Hex("C8202C"), Visuals.Hex("F2B32E"), Visuals.Hex("1D3FB8"), Visuals.Hex("F4E9D0") },
                new[] { Visuals.Hex("1E8A47"), Visuals.Hex("E0459A"), Visuals.Hex("F2B32E"), Visuals.Hex("222226") }
            };
            for (int side = -1; side <= 1; side += 2)
            {
                for (int z = -1; z <= 1; z += 2)
                {
                    var at = new Vector3(side * (Span + .3f), 0, z * (Width / 2 + .15f));
                    ends.Add(MeshKit.Cylinder(10, true, .85f), log, at + Vector3.up * .8f, Quaternion.identity, new Vector3(.24f, 1.6f, .24f));
                    ends.Add(MeshKit.Tube($"cable-ancla{side}{z}", MeshKit.Cable(at + Vector3.up * 1.55f, new Vector3(side * (LedgeEnd - .2f), .2f, z * 2.4f), .25f, 10), .03f, 6),
                        rope, Vector3.zero, Quaternion.identity, Vector3.one);
                }
                ends.Add(MeshKit.Cylinder(10), log, new Vector3(side * (Span + .3f), 1.55f, 0), Quaternion.Euler(90, 0, 0), new Vector3(.18f, Width + .5f, .18f));
                Material blanket = Visuals.Surface(Surfaces.Blanket(palettes[side < 0 ? 0 : 1], 185 + side), new Vector2(1, 1), null, 1, 1.2f);
                ends.Add(MeshKit.RoundedBox(new Vector3(.06f, .9f, Width - .3f), .02f, 1, 0), blanket, new Vector3(side * (Span + .38f), 1.15f, 0), Quaternion.Euler(0, 0, side * 6), Vector3.one, false);
            }
            ends.Build(t, "Postes");
        }
    }
}
