using System.Collections.Generic;
using UnityEngine;

namespace GangFight
{
    // The training arena. Its physical layout is the contract the AI is trained on and must not change:
    // a square floor whose top is at the arena center, an optional fan and a practice block.
    internal sealed class PlatformStage : Stage
    {
        internal static readonly Vector3 BlockSize = new(.66f, 1.04f, .66f);
        private Transform floor, fan, blades;
        private Rigidbody block;
        private float halfSize = RunOptions.DefaultHalfSize, fanStrength;
        private GameObject deck;
        private float deckSize = -1;
        private ParticleSystem wind;

        public override string Id => "plataforma";
        // Training keeps the original 2 m drop; brawls let fighters hang below the thick platform edge.
        public override float KillHeight => options.Brawl ? -3.5f : -2f;
        public override float HalfSize => halfSize;
        public override float FanStrength => fanStrength;
        public override Vector3 FanCenter => fan.position;
        public override Vector3 FanDirection => fan.forward;
        public override Rigidbody Block => block;
        public override Vector3 CameraDirection => new Vector3(.18f, .66f, -1).normalized;

        public override Ambience Ambience => new()
        {
            SkyTop = Visuals.Hex("3466B8"), SkyHorizon = Visuals.Hex("FFC09A"), SkyBottom = Visuals.Hex("F2D2E0"),
            SunColor = Visuals.Hex("FFDDB0"), SunDirection = new Vector3(-.55f, .38f, .74f), SunIntensity = 2.05f, SunSize = .028f, HorizonGlow = 1.2f,
            CloudColor = Visuals.Hex("FFE8DE"), CloudShade = Visuals.Hex("B29AC4"), Clouds = .5f, CloudScale = .8f,
            AmbientSky = Visuals.Hex("9DB5E8"), AmbientEquator = Visuals.Hex("E8BBAA"), AmbientGround = Visuals.Hex("C8A8C8"),
            AmbientIntensity = .95f, Bounce = Visuals.Hex("C89A80"),
            FogColor = Visuals.Hex("E8C4CC"), FogDensity = .0042f, Reflections = 1, ProbeOffset = new Vector3(0, 1.5f, 0),
            Exposure = .12f, Bloom = .5f, Saturation = 8, Contrast = 14, Flares = .3f, LensDirt = .2f, Grain = .08f,
            ShadowTone = Visuals.Hex("6E7ACF"), HighlightTone = Visuals.Hex("FFC896"), ToneBalance = 5
        };

        public override void Build()
        {
            floor = new GameObject("Plataforma").transform;
            floor.SetParent(root, false);
            floor.gameObject.layer = Arena.FloorLayer;
            floor.gameObject.AddComponent<BoxCollider>();

            fan = new GameObject("Ventilador").transform;
            fan.SetParent(root, false);

            if (options.Session || options.InteractiveLayout || options.Smoke)
            {
                var host = new GameObject("Bloque agarrable");
                host.transform.SetParent(root, false);
                host.AddComponent<BoxCollider>().size = BlockSize;
                block = host.AddComponent<Rigidbody>();
                block.mass = 3;
                block.collisionDetectionMode = CollisionDetectionMode.ContinuousSpeculative;
                arena.RegisterProp(block, Vector3.zero, Quaternion.identity, managedByStage: true);
            }
        }

        public override void ResetLayout(float size, float strength, int round)
        {
            halfSize = size;
            floor.localPosition = Vector3.down * .46f;
            floor.localScale = new Vector3(halfSize * 2, .92f, halfSize * 2);
            fanStrength = strength;
            fan.gameObject.SetActive(fanStrength > 0);
            fan.localPosition = new Vector3(-halfSize * .43f, 0, halfSize * .45f);
            fan.localRotation = Quaternion.Euler(0, options.Session || options.InteractiveLayout ? 90 : (round % 2 == 0 ? 90 : 180), 0);
            if (Visuals.Enabled && !Mathf.Approximately(deckSize, halfSize))
                BuildDeck();
        }

        public override void ResetProps()
        {
            if (!block)
                return;
            block.gameObject.SetActive(true);
            block.position = arena.Center + new Vector3(halfSize * .63f, BlockSize.y * .5f + .01f, 0);
            block.rotation = Quaternion.identity;
            block.linearVelocity = Vector3.zero;
            block.angularVelocity = Vector3.zero;
        }

        public override void Step(float dt)
        {
            base.Step(dt);
            if (blades)
                blades.localRotation = Quaternion.Euler(0, 0, -clock * 720 * Mathf.Clamp01(fanStrength / 6));
        }

        public override void BuildScenery()
        {
            Transform scenery = Group("Paisaje");
            BuildSky(scenery);
            BuildFan();
            if (block)
            {
                Transform crate = Smoothing.Follow(block, arena.VisualRoot, "Caja");
                Material wood = Visuals.Surface(Surfaces.Planks(Visuals.Hex("D9A066"), Visuals.Hex("8A5A32"), 4, 9), new Vector2(1, 1));
                Material band = Visuals.Surface(Surfaces.PaintedMetal(Visuals.Hex("3B3F4F"), 40, .5f, .3f, 4), new Vector2(1, 1));
                Visuals.Mesh("Caja", MeshKit.RoundedBox(BlockSize, .05f), crate, Vector3.zero, Vector3.one, wood);
                for (int i = -1; i <= 1; i += 2)
                    Visuals.Mesh("Fleje", MeshKit.RoundedBox(new Vector3(BlockSize.x + .02f, .07f, BlockSize.z + .02f), .02f), crate,
                        new Vector3(0, i * .36f, 0), Vector3.one, band);
            }
        }

        // A sea of sunlit clouds below, floating islands with trees and hot-air balloons drifting by.
        private void BuildSky(Transform scenery)
        {
            var random = new System.Random(5);
            float R() => (float)random.NextDouble();
            var puffs = new List<Vector4>();
            // Cumulus clusters floating on the cloud floor, with gaps that show the blue depths below.
            for (int c = 0; c < 52; c++)
            {
                float angle = R() * Mathf.PI * 2;
                float distance = 9 + Mathf.Pow(R(), .8f) * 140;
                var center = new Vector3(Mathf.Sin(angle) * distance, -15 - R() * 3, Mathf.Cos(angle) * distance + 10);
                float radius = 6 + R() * 7 + distance * .04f;
                int count = 5 + random.Next(7);
                for (int k = 0; k < count; k++)
                {
                    float a = R() * Mathf.PI * 2, d = Mathf.Sqrt(R()) * radius * .85f;
                    float rise = (1 - d / radius) * radius * .45f;
                    float size = radius * (.42f + R() * .3f);
                    puffs.Add(new Vector4(center.x + Mathf.Cos(a) * d, center.y + rise + R() * 1.5f, center.z + Mathf.Sin(a) * d, size));
                }
            }
            // Towering banks on the horizon.
            for (int i = 0; i < 60; i++)
            {
                float angle = R() * Mathf.PI * 2;
                float distance = 140 + R() * 50;
                puffs.Add(new Vector4(Mathf.Sin(angle) * distance, -6 + R() * 24, Mathf.Cos(angle) * distance, 22 + R() * 18));
            }
            StageEffects.Puffs(scenery, "Mar de nubes", puffs, Visuals.Hex("FFF6EE"), Visuals.Hex("7A72A8"), .97f, 5, null, 0, new Vector3(.18f, -.6f, 1).normalized, .2f);
            Visuals.Mesh("Abismo", MeshKit.Grid(600, 600, 1), scenery, new Vector3(0, -42, 0), Vector3.one, Visuals.Flat(Visuals.Hex("4A4C8E")), false);
            StageEffects.Mist(scenery, new Vector3(0, -15.5f, 0), new Vector2(300, 300), Visuals.Hex("C8B8E0"), .25f, .02f, .015f, 4);

            var batch = new Decor.Batch();
            Material rock = Visuals.Surface(Surfaces.Rock(Visuals.Hex("9C7E8C"), Visuals.Hex("5E4A5A"), 51, .5f, 0, 6), new Vector2(1, 1));
            Material grass = Visuals.Surface(Surfaces.Ground(Visuals.Hex("6A5040"), Visuals.Hex("6CB46A"), 52, .8f, 0), new Vector2(1, 1));
            Material bark = Visuals.Surface(Surfaces.Bark(Visuals.Hex("6E5A4E"), 53), new Vector2(1, 1));
            Material leaves = Decor.Leaves(1);
            for (int i = 0; i < 7; i++)
            {
                float angle = .4f + i * .95f;
                float distance = 42 + (i % 3) * 14;
                var center = new Vector3(Mathf.Sin(angle) * distance, -3 + (i % 3) * 3.5f, Mathf.Cos(angle) * distance + 8);
                float size = 5 + (i % 3) * 2.5f;
                // An upside-down rocky cone with a grassy top.
                batch.Add(MeshKit.Rock(60 + i, .45f, 2), rock, center + Vector3.down * size * .55f, Quaternion.Euler(0, i * 40, 180), new Vector3(size * 2, size * 1.5f, size * 1.8f), false);
                batch.Add(MeshKit.Terrain($"isla{i}", size * 2.1f, size * 1.9f, 10, 10, (x, z) =>
                    Mathf.PerlinNoise(x * .3f + i, z * .3f) * .6f - Mathf.Pow(Mathf.Max(Mathf.Abs(x) / (size * 1.05f), Mathf.Abs(z) / (size * .95f)), 4) * 1.5f, 3),
                    grass, center + Vector3.down * .1f, Quaternion.Euler(0, i * 40, 0), Vector3.one, false);
                for (int k = 0; k < 2 + i % 3; k++)
                {
                    var foot = center + Quaternion.Euler(0, i * 40 + k * 120, 0) * new Vector3(size * .35f, .1f, 0);
                    Decor.Tree(batch, bark, leaves, foot, 4 + k * 1.5f, Decor.TreeKind.Broad, 3000 + i * 10 + k);
                }
            }
            batch.Build(scenery, "Islas");
            BuildBalloons(scenery);
            StageEffects.Flock(scenery, new Vector3(0, -2, 18), 26, 2, 7, Visuals.Hex("5A4E60"), 11, .55f);
        }

        // Hot-air balloons like the ones over Teotihuacan at dawn, each with a lit burner.
        private void BuildBalloons(Transform scenery)
        {
            Color[][] patterns =
            {
                new[] { Visuals.Hex("E8452C"), Visuals.Hex("F6B93B") }, new[] { Visuals.Hex("13B5B8"), Visuals.Hex("F2F2F2") },
                new[] { Visuals.Hex("9B6CF2"), Visuals.Hex("FF7EB6") }, new[] { Visuals.Hex("1E8A47"), Visuals.Hex("F6B93B") }
            };
            Mesh envelope = MeshKit.Lathe("globo", MeshKit.SmoothProfile(new[]
            {
                new Vector2(0, .12f), new Vector2(.15f, .2f), new Vector2(.45f, .45f), new Vector2(.75f, .5f), new Vector2(.98f, .3f), new Vector2(1.02f, .001f)
            }), 32);
            Material basket = Visuals.Surface(Surfaces.Petate(Visuals.Hex("B88A52"), 54), new Vector2(2, 1));
            Material burner = Visuals.Glow(Visuals.Hex("FFB050"), 6);
            Vector3[] places = { new(-30, 6, 40), new(26, 2, 52), new(-55, 12, 85), new(48, 9, 30), new(8, 16, 95) };
            var balloons = new List<(Transform host, Vector3 home, float phase)>();
            for (int i = 0; i < places.Length; i++)
            {
                Color[] colors = patterns[i % patterns.Length];
                Material skin = Visuals.Textured(TextureKit.Stripes(colors[0], colors[1], 6), Color.white, .25f, 0, new Vector2(4, 1));
                var host = Group("Globo", scenery);
                host.localPosition = places[i];
                float size = 7 + (i % 2) * 2;
                Visuals.Mesh("Envoltura", envelope, host, Vector3.zero, Quaternion.Euler(0, 0, 0), Vector3.one * size, skin, false);
                Visuals.Mesh("Canasta", MeshKit.RoundedBox(new Vector3(1.4f, 1, 1.4f), .1f, 2), host, Vector3.down * 1.6f, Vector3.one, basket, false);
                Visuals.Mesh("Quemador", MeshKit.Sphere(10, 6), host, Vector3.down * .7f, Vector3.one * .45f, burner, false);
                for (int k = 0; k < 4; k++)
                {
                    var corner = Quaternion.Euler(0, 45 + k * 90, 0) * new Vector3(.95f, 0, 0);
                    Visuals.Mesh("Cuerda", MeshKit.Tube($"globo-cuerda{k}", new[] { corner + Vector3.down * 1.1f, corner * 1.4f + Vector3.up * size * .12f }, .02f, 4),
                        host, Vector3.zero, Vector3.one, Visuals.Paint(Visuals.Hex("3A3028"), .2f), false);
                }
                balloons.Add((host, places[i], i * 1.7f));
            }
            StageMotion.On(scenery).Add(time =>
            {
                foreach (var (host, home, phase) in balloons)
                    host.localPosition = home + new Vector3(Mathf.Sin(time * .03f + phase) * 6, Mathf.Sin(time * .2f + phase) * .8f, Mathf.Cos(time * .025f + phase) * 4);
            });
        }

        private void BuildDeck()
        {
            if (deck)
                Object.Destroy(deck);
            deckSize = halfSize;
            deck = new GameObject("Cubierta");
            deck.transform.SetParent(root, false);
            Transform t = deck.transform;
            float size = halfSize * 2;

            Material rim = Visuals.Surface(Surfaces.PaintedMetal(Visuals.Hex("2B3954"), 41, .35f, .2f, 8, 3, 512), new Vector2(1, 1));
            Material steel = Visuals.Surface(Surfaces.Steel(Visuals.Hex("8A96AA"), 42, .35f), new Vector2(1, 1));
            Material court = Visuals.Surface(Surfaces.Court(Visuals.Hex("2C8C9C"), Visuals.Hex("F4F1E6"), Visuals.Hex("FFC845")), null, null, 1, 1.2f);
            Material hazard = Visuals.Textured(TextureKit.Stripes(Visuals.Hex("FFC23C"), Visuals.Hex("1C1F2B"), 10), Color.white, .45f,
                0, new Vector2(size / 1.2f, 1));

            Visuals.Mesh("Base", MeshKit.RoundedBox(new Vector3(size, .92f, size), .14f, 3, 3), t, Vector3.down * .46f, Vector3.one, rim);
            Visuals.Mesh("Cancha", MeshKit.RoundedBox(new Vector3(size - .5f, .06f, size - .5f), .03f), t,
                new Vector3(0, -.025f, 0), Vector3.one, court);
            for (int side = 0; side < 4; side++)
            {
                Quaternion turn = Quaternion.Euler(0, side * 90, 0);
                Visuals.Mesh("Franja", MeshKit.RoundedBox(new Vector3(size - .08f, .05f, .2f), .02f), t,
                    turn * new Vector3(0, -.02f, halfSize - .13f), turn, Vector3.one, hazard);
                // Bolted edge plates along the rim.
                for (int i = 0; i < Mathf.RoundToInt(size / 1.2f); i++)
                    Visuals.Mesh("Remache", MeshKit.Sphere(8, 5), t, turn * new Vector3(-halfSize + .6f + i * 1.2f, -.12f, halfSize + .005f), Vector3.one * .07f, steel, false);
            }

            // Underside frame and hover thrusters with glowing jets.
            Visuals.Mesh("Quilla", MeshKit.Lathe("quilla", new[]
            {
                new Vector2(-3.2f, 0), new Vector2(-3.1f, .5f), new Vector2(-1.2f, .62f), new Vector2(0, 1), new Vector2(.001f, 1)
            }, 4), t, new Vector3(0, -.92f, 0), Quaternion.Euler(0, 45, 0), new Vector3(halfSize * 1.2f, 1, halfSize * 1.2f), steel);
            Material thrusterGlow = Visuals.Glow(Visuals.Hex("6FF3FF"), 6);
            Material housing = Visuals.Surface(Surfaces.PaintedMetal(Visuals.Hex("E8EEF5"), 43, .3f, .15f), new Vector2(1, 1));
            for (int x = -1; x <= 1; x += 2)
                for (int z = -1; z <= 1; z += 2)
                {
                    var corner = new Vector3(x * (halfSize - .9f), -1.05f, z * (halfSize - .9f));
                    Visuals.Mesh("Turbina", MeshKit.Cylinder(28, true, .8f), t, corner, new Vector3(1.1f, .5f, 1.1f), housing);
                    Visuals.Mesh("Aro", MeshKit.Torus(.5f, .06f, 28, 8), t, corner + Vector3.down * .2f, Quaternion.identity, Vector3.one, steel);
                    Visuals.Mesh("Llama", MeshKit.Cylinder(28), t, corner + Vector3.down * .27f, new Vector3(.8f, .06f, .8f), thrusterGlow, false);
                    StageEffects.Shaft(t, corner + Vector3.down * .3f, corner + Vector3.down * 7, .9f, Visuals.Hex("8FF6FF"), .16f, .3f, 1);
                    Light(t, "Luz de turbina", corner + Vector3.down * .9f, Visuals.Hex("7FEFFF"), 2.2f, 6);
                }

            // Corner light posts hang outside the play area so they never look like obstacles.
            Material lamp = Visuals.Glow(Visuals.Hex("FFE6A8"), 5);
            for (int x = -1; x <= 1; x += 2)
                for (int z = -1; z <= 1; z += 2)
                {
                    var post = new Vector3(x * (halfSize + .25f), 0, z * (halfSize + .25f));
                    Visuals.Mesh("Poste", MeshKit.Cylinder(16), t, post + Vector3.up * .35f, new Vector3(.12f, 1.6f, .12f), steel);
                    Visuals.Mesh("Pantalla", MeshKit.Cylinder(16, true, .6f), t, post + Vector3.up * 1.3f, Quaternion.Euler(180, 0, 0), new Vector3(.36f, .16f, .36f), housing);
                    Visuals.Mesh("Foco", MeshKit.Sphere(16, 10), t, post + Vector3.up * 1.18f, Vector3.one * .2f, lamp, false);
                }
        }

        private void BuildFan()
        {
            Material housing = Visuals.Paint(Visuals.Hex("E8EEF5"), .55f, .2f);
            Material dark = Visuals.Paint(Visuals.Hex("1E2433"), .35f);
            Material trim = Visuals.Paint(Visuals.Hex("67D8E6"), .5f);
            Vector3 hub = new(0, .62f, -1.62f);
            Visuals.Mesh("Aro", MeshKit.Torus(.62f, .09f), fan, hub, Quaternion.Euler(90, 0, 0), Vector3.one, housing);
            Visuals.Mesh("Fondo", MeshKit.Cylinder(32), fan, hub + Vector3.back * .12f, Quaternion.Euler(90, 0, 0),
                new Vector3(1.24f, .22f, 1.24f), dark);
            Visuals.Mesh("Pie", MeshKit.RoundedBox(new Vector3(.9f, .14f, .6f), .05f), fan, new Vector3(0, .07f, -1.66f), Vector3.one, housing);
            Visuals.Mesh("Soporte", MeshKit.RoundedBox(new Vector3(.14f, .5f, .14f), .04f), fan, new Vector3(0, .3f, -1.68f), Vector3.one, housing);
            blades = new GameObject("Aspas").transform;
            blades.SetParent(fan, false);
            blades.localPosition = hub + Vector3.forward * .03f;
            for (int i = 0; i < 3; i++)
            {
                Quaternion turn = Quaternion.Euler(0, 0, i * 120);
                Visuals.Mesh("Aspa", MeshKit.RoundedBox(new Vector3(.2f, .52f, .03f), .015f), blades,
                    turn * new Vector3(0, .27f, 0), turn * Quaternion.Euler(0, 18, 0), Vector3.one, trim);
            }
            Visuals.Mesh("Eje", MeshKit.Sphere(16, 10), blades, Vector3.zero, Vector3.one * .16f, housing);
            // Chevrons on the floor show the wind's lane.
            Material lane = Visuals.Glow(Visuals.Hex("7FEFFF"), .9f, Visuals.Hex("2C8C9C"));
            for (int i = 0; i < 3; i++)
                for (int side = -1; side <= 1; side += 2)
                    Visuals.Mesh("Flecha", MeshKit.RoundedBox(new Vector3(.08f, .012f, .5f), .005f), fan,
                        new Vector3(side * .18f, .012f, -.8f + i * .8f), Quaternion.Euler(0, side * -35, 0), Vector3.one, lane, false);
            wind = Effects.Wind(fan, new Vector3(0, .62f, -1.4f));
        }
    }
}
