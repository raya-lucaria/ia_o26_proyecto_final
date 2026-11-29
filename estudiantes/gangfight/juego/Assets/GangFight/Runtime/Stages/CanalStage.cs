using System.Collections.Generic;
using UnityEngine;

namespace GangFight
{
    // Three trajineras rocking on a Xochimilco canal at night. The boats bob, roll and drift, so the gaps
    // between them open and close; falling into the water ends the round for that fighter.
    internal sealed class CanalStage : Stage
    {
        private const float Length = 7.6f, Beam = 2.5f, Spacing = 3.15f;
        internal float WaterLevel => arena.Center.y - .55f;
        private readonly Rigidbody[] boats = new Rigidbody[3];
        private readonly MovingPlatform[] motion = new MovingPlatform[3];
        private static readonly string[] Names = { "LUPITA", "XÓCHITL", "LA ITAMITA" };

        public override string Id => "trajineras";
        public override float KillHeight => -1.2f;
        public override float HalfSize => 5;
        public override Vector3 CameraDirection => new Vector3(-.1f, .66f, -1).normalized;

        public override Ambience Ambience => new()
        {
            SkyTop = Visuals.Hex("0B1236"), SkyHorizon = Visuals.Hex("3E2F6E"), SkyBottom = Visuals.Hex("0A0C1C"),
            SunColor = Visuals.Hex("BFD3FF"), SunDirection = new Vector3(.45f, .62f, .64f), SunIntensity = .9f, SunSize = .018f,
            Stars = 1, Clouds = .25f, CloudColor = Visuals.Hex("51497E"), ShadowStrength = .7f,
            AmbientSky = Visuals.Hex("4E5BA8"), AmbientEquator = Visuals.Hex("6B4A7A"), AmbientGround = Visuals.Hex("1D1A2E"),
            AmbientIntensity = 1.1f, FogColor = Visuals.Hex("2A2550"), FogDensity = .016f,
            Exposure = .35f, Bloom = 1f, BloomThreshold = .85f, Saturation = 18, Contrast = 12, Vignette = .3f, Temperature = -4
        };

        private (Vector3 position, Quaternion rotation) Pose(int index, float time)
        {
            float phase = index * 2.1f;
            float drift = Mathf.Sin(time * (2 * Mathf.PI / (19 + index * 3)) + phase) * 1.25f;
            float sway = Mathf.Sin(time * .37f + phase * 1.7f) * .22f;
            float bob = Mathf.Sin(time * (2 * Mathf.PI / (2.8f + index * .35f)) + phase) * .055f;
            float roll = Mathf.Sin(time * 1.9f + phase) * 2.1f;
            float pitch = Mathf.Sin(time * 1.3f + phase * .6f) * 1.1f;
            float yaw = Mathf.Sin(time * .21f + phase) * 2.4f;
            var position = arena.Center + new Vector3(drift + (index - 1) * .8f, bob, (index - 1) * Spacing + sway);
            return (position, Quaternion.Euler(roll, yaw, pitch));
        }

        public override void Build()
        {
            Material deck = null;
            for (int i = 0; i < 3; i++)
            {
                var (position, rotation) = Pose(i, 0);
                Rigidbody boat = boats[i] = Platform($"Trajinera {Names[i]}", position - arena.Center, rotation);
                motion[i] = boat.GetComponent<MovingPlatform>();
                Transform b = boat.transform;
                // Deck top sits at the boat's origin.
                Solid(b, "Cubierta", new Vector3(0, -.18f, 0), new Vector3(Length, .36f, Beam));
                Solid(b, "Borda", new Vector3(0, .12f, Beam / 2 - .06f), new Vector3(Length, .24f, .12f));
                Solid(b, "Borda", new Vector3(0, .12f, -Beam / 2 + .06f), new Vector3(Length, .24f, .12f));
                Solid(b, "Mesa", new Vector3(.4f, .36f, 0), new Vector3(3.6f, .1f, .8f));
                for (int leg = -1; leg <= 1; leg += 2)
                    Solid(b, "Pata de mesa", new Vector3(.4f + leg * 1.5f, .17f, 0), new Vector3(.12f, .34f, .5f), layer: 0);
                // The arch at the bow carries the boat's name; its posts can be grabbed.
                for (int side = -1; side <= 1; side += 2)
                    Solid(b, "Poste del arco", new Vector3(Length / 2 - .35f, 1.05f, side * (Beam / 2 - .15f)), new Vector3(.12f, 2.1f, .12f), layer: 0);
                Solid(b, "Arco", new Vector3(Length / 2 - .35f, 2.2f, 0), new Vector3(.18f, .5f, Beam), layer: 0);
                if (Visuals.Enabled)
                    deck ??= Visuals.Textured(TextureKit.Wood(Visuals.Hex("C98A4B"), Visuals.Hex("6E4425"), 6, 17), Color.white, .25f, 0, new Vector2(3, 1));
            }
            Material cooler = Visuals.Paint(Visuals.Hex("E8452C"), .5f);
            for (int i = 0; i < 2; i++)
                Prop("Hielera", Pose(i * 2, 0).position - arena.Center + new Vector3(-2.4f, .3f, 0), new Vector3(.62f, .45f, .42f), 3.5f, cooler, .08f,
                    visual: false);
        }

        public override void ResetMotion()
        {
            base.ResetMotion();
            for (int i = 0; i < 3; i++)
            {
                var (position, rotation) = Pose(i, 0);
                motion[i].Teleport(position, rotation);
                if (Visuals.Enabled)
                    Smoothing.Snap(boats[i]);
            }
        }

        public override void Step(float dt)
        {
            base.Step(dt);
            for (int i = 0; i < 3; i++)
            {
                var (position, rotation) = Pose(i, clock);
                motion[i].MoveTo(position, rotation, dt);
            }
        }

        public override (Vector3 position, Vector3 facing) Spawn(int order, int count, float baseAngle)
        {
            Vector3[] seats = { new(-2.3f, 0, 0), new(2.1f, 0, 0), new(-1.2f, 0, -Spacing), new(-1.2f, 0, Spacing) };
            Vector3 seat = seats[order % seats.Length];
            var (boat, rotation) = Pose(order switch { 2 => 0, 3 => 2, _ => 1 }, 0);
            Vector3 world = boat + rotation * new Vector3(seat.x, .02f, 0) - arena.Center;
            Vector3 facing = order switch { 0 => Vector3.right, 1 => Vector3.left, 2 => Vector3.forward, _ => Vector3.back };
            return (world, facing);
        }

        public override bool IsOut(Vector3 position) =>
            position.y < arena.Center.y + KillHeight || Mathf.Abs(position.x - arena.Center.x) > 30 || Mathf.Abs(position.z - arena.Center.z) > 30;

        public override void BuildScenery()
        {
            Transform t = new GameObject("Canal").transform;
            t.SetParent(root, false);
            Material water = Visuals.Custom("GangFightWater");
            water.SetColor("_Deep", Visuals.Hex("06222C"));
            water.SetColor("_Shallow", Visuals.Hex("1E5A5C"));
            water.SetColor("_Reflection", Visuals.Hex("3F3B7A"));
            water.SetFloat("_WaveHeight", .045f);
            Visuals.Mesh("Agua", Grid(160, 160, 80), t, new Vector3(0, -.55f, 0), Vector3.one, water, false).receiveShadows = false;
            Visuals.Mesh("Fondo", MeshKit.RoundedBox(new Vector3(160, 1, 160), .1f), t, new Vector3(0, -3.2f, 0), Vector3.one,
                Visuals.Paint(Visuals.Hex("05141A"), .1f), false);

            Material wood = Visuals.Textured(TextureKit.Wood(Visuals.Hex("C98A4B"), Visuals.Hex("6E4425"), 6, 17), Color.white, .25f, 0, new Vector2(3, 1));
            Material hull = Visuals.Paint(Visuals.Hex("2E6FD8"), .45f);
            Material[] trims = { Visuals.Paint(Visuals.Hex("F6B93B"), .45f), Visuals.Paint(Visuals.Hex("E8452C"), .45f), Visuals.Paint(Visuals.Hex("13B5B8"), .45f) };
            Material table = Visuals.Textured(TextureKit.Stripes(Visuals.Hex("F2F2F2"), Visuals.Hex("E8452C"), 6), Color.white, .3f, 0, new Vector2(4, 1));
            Material lantern = Visuals.Glow(Visuals.Hex("FFB35C"), 5.5f);
            Color[] archColors = { Visuals.Hex("FF4F8B"), Visuals.Hex("F6B93B"), Visuals.Hex("9B6CF2") };
            for (int i = 0; i < 3; i++)
            {
                Transform visual = Smoothing.Follow(boats[i], arena.VisualRoot, $"Trajinera {Names[i]}");
                Visuals.Mesh("Cubierta", MeshKit.RoundedBox(new Vector3(Length, .1f, Beam - .1f), .03f), visual, new Vector3(0, -.05f, 0), Vector3.one, wood);
                Visuals.Mesh("Casco", MeshKit.Lathe($"casco", new[]
                {
                    new Vector2(-.42f, .0f), new Vector2(-.4f, .72f), new Vector2(-.25f, .96f), new Vector2(-.08f, 1f), new Vector2(-.07f, 1.001f)
                }, 4), visual, new Vector3(0, -.06f, 0), Quaternion.Euler(0, 45, 0), new Vector3(Length * .72f, 1, Beam * .72f), hull);
                Visuals.Mesh("Borda", MeshKit.RoundedBox(new Vector3(Length, .24f, .12f), .04f), visual, new Vector3(0, .12f, Beam / 2 - .06f), Vector3.one, trims[i]);
                Visuals.Mesh("Borda", MeshKit.RoundedBox(new Vector3(Length, .24f, .12f), .04f), visual, new Vector3(0, .12f, -Beam / 2 + .06f), Vector3.one, trims[i]);
                Visuals.Mesh("Mesa", MeshKit.RoundedBox(new Vector3(3.6f, .1f, .8f), .03f), visual, new Vector3(.4f, .36f, 0), Vector3.one, table);
                for (int leg = -1; leg <= 1; leg += 2)
                    Visuals.Mesh("Pata", MeshKit.RoundedBox(new Vector3(.12f, .34f, .5f), .02f), visual, new Vector3(.4f + leg * 1.5f, .17f, 0), Vector3.one, wood);
                for (int bench = -1; bench <= 1; bench += 2)
                    Visuals.Mesh("Banca", MeshKit.RoundedBox(new Vector3(3.6f, .08f, .32f), .02f), visual, new Vector3(.4f, .22f, bench * .75f), Vector3.one, wood);
                // Bow arch with the name of the boat.
                for (int side = -1; side <= 1; side += 2)
                    Visuals.Mesh("Poste", MeshKit.RoundedBox(new Vector3(.12f, 2.1f, .12f), .03f), visual,
                        new Vector3(Length / 2 - .35f, 1.05f, side * (Beam / 2 - .15f)), Vector3.one, trims[i]);
                var name = TextureKit.Sign(Names[i], archColors[i], Visuals.Hex("FFF6E0"), false, 10);
                Material sign = Visuals.Textured(name.albedo, Color.white, .3f);
                Visuals.Mesh("Arco", MeshKit.RoundedBox(new Vector3(.18f, .5f, Beam), .05f), visual, new Vector3(Length / 2 - .35f, 2.2f, 0),
                    Vector3.one, Visuals.Paint(archColors[i], .4f));
                Visuals.Mesh("Nombre", MeshKit.Quad(), visual, new Vector3(Length / 2 - .45f, 2.2f, 0), Quaternion.Euler(0, 90, 0),
                    new Vector3(Beam - .2f, (Beam - .2f) / name.aspect, 1), sign, false);
                Visuals.Mesh("Nombre", MeshKit.Quad(), visual, new Vector3(Length / 2 - .25f, 2.2f, 0), Quaternion.Euler(0, -90, 0),
                    new Vector3(Beam - .2f, (Beam - .2f) / name.aspect, 1), sign, false);
                // Flowers along the arch.
                for (int f = 0; f < 9; f++)
                {
                    float z = Mathf.Lerp(-Beam / 2 + .1f, Beam / 2 - .1f, f / 8f);
                    Visuals.Mesh("Flor", MeshKit.Sphere(10, 6), visual, new Vector3(Length / 2 - .35f, 2.5f + Mathf.Sin(f * 1.3f) * .03f, z),
                        Vector3.one * .16f, Visuals.Paint(archColors[(i + f) % 3], .3f), false);
                }
                var lamp = Visuals.Mesh("Farol", MeshKit.Sphere(12, 8), visual, new Vector3(Length / 2 - .35f, 1.75f, 0), Vector3.one * .22f, lantern, false);
                Light(visual, "Luz de farol", new Vector3(Length / 2 - .9f, 1.7f, 0), Visuals.Hex("FFB35C"), 3.2f, 7.5f);
                Light(visual, "Luz de popa", new Vector3(-Length / 2 + .4f, 1.2f, 0), Visuals.Hex("FF7A9E"), 1.6f, 5);
            }
            foreach (Rigidbody prop in props)
            {
                Transform cooler = Smoothing.Follow(prop, arena.VisualRoot, "Hielera");
                Visuals.Mesh("Hielera", MeshKit.RoundedBox(new Vector3(.62f, .45f, .42f), .08f), cooler, Vector3.zero, Vector3.one, Visuals.Paint(Visuals.Hex("E8452C"), .5f));
                Visuals.Mesh("Tapa", MeshKit.RoundedBox(new Vector3(.64f, .08f, .44f), .04f), cooler, new Vector3(0, .24f, 0), Vector3.one, Visuals.Paint(Visuals.Hex("F2F2F2"), .5f));
            }
            BuildBanks(t);
        }

        private static Mesh Grid(float width, float depth, int cells)
        {
            var vertices = new List<Vector3>();
            var triangles = new List<int>();
            for (int z = 0; z <= cells; z++)
                for (int x = 0; x <= cells; x++)
                    vertices.Add(new Vector3((x / (float)cells - .5f) * width, 0, (z / (float)cells - .5f) * depth));
            for (int z = 0; z < cells; z++)
                for (int x = 0; x < cells; x++)
                {
                    int a = z * (cells + 1) + x, b = a + cells + 1;
                    triangles.AddRange(new[] { a, b, a + 1, a + 1, b, b + 1 });
                }
            var mesh = new Mesh { indexFormat = UnityEngine.Rendering.IndexFormat.UInt32 };
            mesh.SetVertices(vertices);
            mesh.SetTriangles(triangles, 0);
            mesh.RecalculateNormals();
            mesh.bounds = new Bounds(Vector3.zero, new Vector3(width, 4, depth));
            return mesh;
        }

        private void BuildBanks(Transform t)
        {
            var random = new System.Random(31);
            Material grass = Visuals.Paint(Visuals.Hex("2F5D3A"), .15f);
            Material mud = Visuals.Paint(Visuals.Hex("3B2E2A"), .1f);
            Material trunk = Visuals.Paint(Visuals.Hex("4A3A30"), .2f);
            Material leaves = Visuals.Paint(Visuals.Hex("2E6B45"), .1f);
            Material leavesLight = Visuals.Paint(Visuals.Hex("3F8A55"), .1f);
            Material flower = Visuals.Paint(Visuals.Hex("FF5A8A"), .2f);
            Material marigold = Visuals.Paint(Visuals.Hex("FFA21F"), .2f);
            Mesh tree = MeshKit.Lathe("ahuejote", MeshKit.SmoothProfile(new[]
            {
                new Vector2(0, 0), new Vector2(.05f, .35f), new Vector2(.3f, .48f), new Vector2(.6f, .42f), new Vector2(.85f, .24f), new Vector2(1, 0)
            }), 14);
            for (int side = -1; side <= 1; side += 2)
            {
                float z = side * 14.5f;
                Visuals.Mesh("Chinampa", MeshKit.RoundedBox(new Vector3(140, 1.2f, 9), .4f), t, new Vector3(0, -.75f, z + side * 2.5f), Vector3.one, grass, false);
                Visuals.Mesh("Orilla", MeshKit.RoundedBox(new Vector3(140, 1.1f, 1.2f), .3f), t, new Vector3(0, -.85f, z - side * 2.1f), Vector3.one, mud, false);
                for (int i = 0; i < 34; i++)
                {
                    float x = -66 + i * 4 + (float)random.NextDouble() * 1.5f;
                    float height = 9 + (float)random.NextDouble() * 6;
                    var foot = new Vector3(x, -.2f, z + side * (1 + (float)random.NextDouble() * 3));
                    Visuals.Mesh("Tronco", MeshKit.Cylinder(8, true, .5f), t, foot + Vector3.up * 1.6f, new Vector3(.35f, 3.2f, .35f), trunk, false);
                    Visuals.Mesh("Ahuejote", tree, t, foot + Vector3.up * 2.2f, new Vector3(1.7f, height, 1.7f), i % 2 == 0 ? leaves : leavesLight, false);
                }
                for (int i = 0; i < 70; i++)
                {
                    var spot = new Vector3(-60 + (float)random.NextDouble() * 120, .0f, z - side * (1.2f + (float)random.NextDouble() * 1.5f));
                    Visuals.Mesh("Flor", MeshKit.Sphere(8, 5), t, spot, Vector3.one * (.18f + (float)random.NextDouble() * .12f),
                        random.NextDouble() < .5 ? flower : marigold, false);
                }
            }
            // Papel picado along both banks and across the canal beyond the boats, away from the action.
            Material paper = Visuals.Particles(TextureKit.PapelPicado(), false);
            Material pole = Visuals.Paint(Visuals.Hex("6E5A4A"), .3f);
            void String(string key, Vector3 a, Vector3 b, float sag)
            {
                Visuals.Mesh("Poste", MeshKit.Cylinder(8), t, new Vector3(a.x, a.y / 2 - .3f, a.z), new Vector3(.16f, a.y + .6f, .16f), pole, false);
                Visuals.Mesh("Poste", MeshKit.Cylinder(8), t, new Vector3(b.x, b.y / 2 - .3f, b.z), new Vector3(.16f, b.y + .6f, .16f), pole, false);
                Visuals.Mesh("Papel picado", MeshKit.Bunting(key, a, b, sag, Mathf.RoundToInt(Vector3.Distance(a, b) * 1.6f), .42f), t,
                    Vector3.zero, Vector3.one, paper, false);
            }
            for (int i = 0; i < 5; i++)
                for (int side = -1; side <= 1; side += 2)
                    String($"orilla{i}{side}", new Vector3(-26 + i * 10.5f, 4.2f, side * 8.2f), new Vector3(-26 + (i + 1) * 10.5f, 4.2f, side * 8.2f), .9f);
            foreach (float x in new[] { -24f, -16f, 16f, 24f })
                String($"cruce{x}", new Vector3(x, 5.5f, -8.2f), new Vector3(x + 1.5f, 5.5f, 8.2f), 1.4f);
            // Lanterns along the banks and a moon.
            Material lantern = Visuals.Glow(Visuals.Hex("FFB35C"), 5);
            for (int i = 0; i < 12; i++)
            {
                float x = -28 + i * 5;
                for (int side = -1; side <= 1; side += 2)
                {
                    var spot = new Vector3(x, 1.4f, side * 11.8f);
                    Visuals.Mesh("Farol", MeshKit.Sphere(10, 6), t, spot, Vector3.one * .35f, lantern, false);
                    if (i % 3 == 1)
                        Light(t, "Farol", spot, Visuals.Hex("FFB35C"), 3, 9);
                }
            }
            Visuals.Mesh("Luna", MeshKit.Sphere(24, 14), t, new Vector3(70, 75, 95), Vector3.one * 9, Visuals.Glow(Visuals.Hex("E8EEFF"), 2.2f), false);
            Effects.Fireflies(t);
        }
    }
}
