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
        private static readonly string[] Moored = { "AMOR ETERNO", "LA GÜERA", "ROSITA", "LOS CHARROS", "MI CIELITO" };

        public override string Id => "trajineras";
        public override float KillHeight => -1.2f;
        public override float HalfSize => 5;
        public override Vector3 CameraDirection => new Vector3(-.1f, .66f, -1).normalized;
        internal override bool HasWater => true;

        public override Ambience Ambience => new()
        {
            SkyTop = Visuals.Hex("060B24"), SkyHorizon = Visuals.Hex("2B2457"), SkyBottom = Visuals.Hex("070814"),
            SunColor = Visuals.Hex("A9C2FF"), SunDirection = new Vector3(.42f, .55f, .72f), SunIntensity = .75f, SunSize = 0,
            Stars = 1.1f, MilkyWay = .8f, Clouds = .22f, CloudColor = Visuals.Hex("3B3A6E"), CloudShade = Visuals.Hex("141633"), ShadowStrength = .72f,
            MoonDirection = new Vector3(.42f, .55f, .72f), MoonSize = .0016f, MoonColor = Visuals.Hex("E6EDFF"),
            AmbientSky = Visuals.Hex("3E4A8E"), AmbientEquator = Visuals.Hex("4A3462"), AmbientGround = Visuals.Hex("141222"),
            AmbientIntensity = 1.05f, Bounce = Visuals.Hex("3A2416"),
            FogColor = Visuals.Hex("1C1A3C"), FogDensity = .019f, Reflections = 1, ProbeOffset = new Vector3(0, 1.2f, 0),
            Exposure = .4f, Bloom = 1.05f, BloomThreshold = .85f, Saturation = 18, Contrast = 14, Vignette = .32f, Temperature = -4,
            LensDirt = .4f, Grain = .14f, ShadowTone = Visuals.Hex("4B5BA8"), HighlightTone = Visuals.Hex("FFB46A"), ToneBalance = -15
        };

        private (Vector3 position, Quaternion rotation) Pose(int index, float time)
        {
            float phase = index * 2.1f;
            float drift = Mathf.Sin(time * (2 * Mathf.PI / (19 + index * 3)) + phase) * 1.45f;
            float sway = Mathf.Sin(time * .37f + phase * 1.7f) * .3f;
            float bob = Mathf.Sin(time * (2 * Mathf.PI / (2.8f + index * .35f)) + phase) * .055f;
            float roll = Mathf.Sin(time * 1.9f + phase) * 2.1f;
            float pitch = Mathf.Sin(time * 1.3f + phase * .6f) * 1.1f;
            float yaw = Mathf.Sin(time * .21f + phase) * 2.4f;
            var position = arena.Center + new Vector3(drift + (index - 1) * .8f, bob, (index - 1) * Spacing + sway);
            return (position, Quaternion.Euler(roll, yaw, pitch));
        }

        public override void Build()
        {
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

        // ---------- Scenery ----------

        private static readonly Color[] Hulls = { Visuals.Hex("2357C9"), Visuals.Hex("1E8A6A"), Visuals.Hex("B52A45"), Visuals.Hex("E39A1C"), Visuals.Hex("6A3FB5") };
        private static readonly Color[] Trims = { Visuals.Hex("F6B93B"), Visuals.Hex("E8452C"), Visuals.Hex("13B5B8"), Visuals.Hex("F26AA8"), Visuals.Hex("F4F0E2") };
        private static readonly Color[] Arches = { Visuals.Hex("FF4F8B"), Visuals.Hex("F6B93B"), Visuals.Hex("9B6CF2"), Visuals.Hex("2EC4B6"), Visuals.Hex("E8452C") };

        public override void BuildScenery()
        {
            Transform t = Group("Canal");
            float water = -.55f;
            Material surface = Visuals.Custom("GangFightWater");
            surface.SetColor("_Deep", Visuals.Hex("04141A"));
            surface.SetColor("_Shallow", Visuals.Hex("3E8C7A"));
            surface.SetColor("_Reflection", Visuals.Hex("2A2D5C"));
            surface.SetColor("_Foam", Visuals.Hex("C9D8E8"));
            surface.SetFloat("_WaveHeight", .035f);
            surface.SetFloat("_WaveScale", 1.1f);
            surface.SetFloat("_Choppy", .7f);
            surface.SetFloat("_Clarity", .9f);
            surface.SetFloat("_FoamDistance", .22f);
            surface.SetFloat("_Distortion", .02f);
            surface.SetFloat("_Gloss", 1600);
            surface.SetFloat("_FresnelBias", .07f);
            surface.SetFloat("_Glitter", .55f);
            surface.SetFloat("_ReflectionStrength", 1.35f);
            MeshRenderer sheet = Visuals.Mesh("Agua", MeshKit.Grid(160, 160, 80), t, new Vector3(0, water, 0), Vector3.one, surface, false);
            sheet.receiveShadows = false;
            sheet.gameObject.layer = Visuals.WaterLayer;
            Mirror.Create(t, arena.Center.y + water);
            Visuals.Mesh("Fondo", MeshKit.RoundedBox(new Vector3(160, 1, 160), .1f, 1, 6), t, new Vector3(0, -3.4f, 0), Vector3.one,
                Visuals.Surface(Surfaces.Ground(Visuals.Hex("2E2A1E"), Visuals.Hex("2F4A2A"), 33, .3f, 0)), false);

            var batch = new Decor.Batch();
            for (int i = 0; i < 3; i++)
            {
                Transform visual = Smoothing.Follow(boats[i], arena.VisualRoot, $"Trajinera {Names[i]}");
                var deck = new Decor.Batch();
                BoatModel(visual, deck, i, Names[i], true);
                deck.Build(visual, "Trajinera");
            }
            foreach (Rigidbody prop in props)
            {
                Transform cooler = Smoothing.Follow(prop, arena.VisualRoot, "Hielera");
                Visuals.Mesh("Hielera", MeshKit.RoundedBox(new Vector3(.62f, .45f, .42f), .08f), cooler, Vector3.zero, Vector3.one, Visuals.Paint(Visuals.Hex("D8352A"), .55f));
                Visuals.Mesh("Tapa", MeshKit.RoundedBox(new Vector3(.64f, .08f, .44f), .04f), cooler, new Vector3(0, .24f, 0), Vector3.one, Visuals.Paint(Visuals.Hex("F2F2F2"), .55f));
                Visuals.Mesh("Asa", MeshKit.Torus(.12f, .015f, 16, 6), cooler, new Vector3(0, .29f, 0), Quaternion.Euler(90, 0, 0), Vector3.one, Visuals.Paint(Visuals.Hex("F2F2F2"), .55f));
            }
            // Boats moored along the far bank, and a mariachi boat playing further down the canal.
            for (int i = 0; i < Moored.Length; i++)
            {
                var host = Group("Trajinera amarrada", t);
                host.localPosition = new Vector3(8 + i * 3.3f, water + .45f, 10.2f + (i % 2) * .3f);
                host.localRotation = Quaternion.Euler(0, 90 + (i % 2 == 0 ? 4 : -3), (i % 2) * 1.5f);
                var model = new Decor.Batch();
                BoatModel(host, model, i + 3, Moored[i], false);
                model.Build(host, "Trajinera");
            }
            var mariachi = Group("Trajinera de mariachis", t);
            mariachi.localPosition = new Vector3(-22, water + .45f, 4.5f);
            mariachi.localRotation = Quaternion.Euler(0, -12, 0);
            var band = new Decor.Batch();
            BoatModel(mariachi, band, 4, "MARIACHI", false);
            band.Build(mariachi, "Trajinera");
            Musicians(mariachi);
            StageMotion.On(t).Add(time => mariachi.localPosition = new Vector3(-22 + Mathf.Sin(time * .05f) * 3, water + .45f + Mathf.Sin(time * 1.3f) * .03f, 4.5f));

            BuildBanks(t, batch, water);
            FloatingLife(batch, water);
            batch.Build(t, "Orillas");
            StageEffects.Mist(t, new Vector3(0, water + .25f, 0), new Vector2(90, 40), Visuals.Hex("8C90C8"), .32f, .09f, .04f, .8f);
            StageEffects.Mist(t, new Vector3(0, water + .9f, 6), new Vector2(90, 20), Visuals.Hex("6E70A8"), .18f, .06f, .03f, 1.2f);
            Effects.Fireflies(t);
            StageEffects.Petals(t, new Vector3(0, 4, 2), new Vector3(24, 2, 16), Visuals.Hex("FF8C00"), Visuals.Hex("FFB02E"), 3);
        }

        // A trajinera: painted hull with chipped paint, plank deck, table and benches, and the bow arch with the
        // boat's name, flowers and a lantern.
        private void BoatModel(Transform visual, Decor.Batch batch, int style, string name, bool interactive)
        {
            Color hullColor = Hulls[style % Hulls.Length], trimColor = Trims[style % Trims.Length], archColor = Arches[style % Arches.Length];
            Material deck = Visuals.Surface(Surfaces.Planks(Visuals.Hex("C9934F"), Visuals.Hex("6E4425"), 6, 17), new Vector2(Length / 2, Beam / 2));
            Material hull = Visuals.Surface(Surfaces.Planks(Visuals.Hex("B98552"), Visuals.Hex("5E3B22"), 5, 19, hullColor, .35f), new Vector2(2, 1));
            Material trim = Visuals.Surface(Surfaces.Planks(Visuals.Hex("B98552"), Visuals.Hex("5E3B22"), 1, 23, trimColor, .08f), new Vector2(3, 1));
            Material arch = Visuals.Surface(Surfaces.Planks(Visuals.Hex("B98552"), Visuals.Hex("5E3B22"), 1, 29, archColor, .25f), new Vector2(1, 1));
            Material wood = Visuals.Surface(Surfaces.Planks(Visuals.Hex("A97945"), Visuals.Hex("5A3A20"), 3, 31), new Vector2(1, 1));
            Material cloth = Visuals.Textured(TextureKit.Stripes(Visuals.Hex("F4F0E6"), style % 2 == 0 ? Visuals.Hex("D23A2E") : Visuals.Hex("1E7A9E"), 6), Color.white, .25f,
                0, new Vector2(4, 1));
            Material clay = Visuals.Surface(Surfaces.Concrete(Visuals.Hex("A4522E"), 91, .2f, .1f, 1), new Vector2(1, 1), null, .8f);

            batch.Add(MeshKit.RoundedBox(new Vector3(Length, .1f, Beam - .1f), .03f, 2, 2), deck, new Vector3(0, -.05f, 0), Quaternion.identity, Vector3.one);
            batch.Add(MeshKit.Lathe("casco", new[]
            {
                new Vector2(-.42f, .0f), new Vector2(-.4f, .72f), new Vector2(-.25f, .96f), new Vector2(-.08f, 1f), new Vector2(-.07f, 1.001f)
            }, 4), hull, new Vector3(0, -.06f, 0), Quaternion.Euler(0, 45, 0), new Vector3(Length * .72f, 1, Beam * .72f));
            for (int side = -1; side <= 1; side += 2)
                batch.Add(MeshKit.RoundedBox(new Vector3(Length, .24f, .12f), .04f, 2, 1), trim, new Vector3(0, .12f, side * (Beam / 2 - .06f)), Quaternion.identity, Vector3.one);
            batch.Add(MeshKit.RoundedBox(new Vector3(3.6f, .1f, .8f), .03f), cloth, new Vector3(.4f, .36f, 0), Quaternion.identity, Vector3.one);
            for (int leg = -1; leg <= 1; leg += 2)
            {
                batch.Add(MeshKit.RoundedBox(new Vector3(.12f, .34f, .5f), .02f), wood, new Vector3(.4f + leg * 1.5f, .17f, 0), Quaternion.identity, Vector3.one);
                batch.Add(MeshKit.RoundedBox(new Vector3(3.6f, .07f, .32f), .02f), wood, new Vector3(.4f, .22f, leg * .78f), Quaternion.identity, Vector3.one);
            }
            // Jarritos and a candle on the table.
            Mesh cup = MeshKit.Lathe("jarrito", new[] { new Vector2(0, 0), new Vector2(0, .3f), new Vector2(.5f, .5f), new Vector2(.85f, .38f), new Vector2(1, .45f) }, 12);
            for (int j = 0; j < 4; j++)
                batch.Add(cup, clay, new Vector3(-.8f + j * .75f, .41f, (j % 2 == 0 ? .22f : -.2f)), Quaternion.identity, Vector3.one * .14f);
            List<Vector3> flames = Decor.Candles(batch, new Vector3(.4f, .41f, 0), .12f, 3, style * 13 + 1, .9f);
            if (interactive)
                foreach (Vector3 flame in flames)
                    StageEffects.Flame(visual, flame, .04f, 16);
            // Bow arch with the name, a marigold garland and a paper lantern.
            float bow = Length / 2 - .35f;
            for (int side = -1; side <= 1; side += 2)
                batch.Add(MeshKit.RoundedBox(new Vector3(.12f, 2.1f, .12f), .03f, 2, 1), arch, new Vector3(bow, 1.05f, side * (Beam / 2 - .15f)), Quaternion.identity, Vector3.one);
            batch.Add(MeshKit.RoundedBox(new Vector3(.18f, .5f, Beam), .05f, 2, 1), arch, new Vector3(bow, 2.2f, 0), Quaternion.identity, Vector3.one);
            var sign = TextureKit.Sign(name, archColor, Visuals.Hex("FFF6E0"), false, 10);
            Material lettering = Visuals.Textured(sign.albedo, Color.white, .35f);
            float width = Beam - .2f, height = Mathf.Min(.42f, width / sign.aspect);
            batch.Add(MeshKit.Quad(), lettering, new Vector3(bow - .1f, 2.2f, 0), Quaternion.Euler(0, 90, 0), new Vector3(width, height, 1), false);
            batch.Add(MeshKit.Quad(), lettering, new Vector3(bow + .1f, 2.2f, 0), Quaternion.Euler(0, -90, 0), new Vector3(width, height, 1), false);
            Decor.Marigolds(batch, new Vector3(bow, 2.5f, 0), new Vector3(.2f, .08f, Beam - .1f), 26, style * 7 + 3, .085f);
            for (int side = -1; side <= 1; side += 2)
                Decor.Marigolds(batch, new Vector3(bow, 1.3f, side * (Beam / 2 - .15f)), new Vector3(.12f, 1.8f, .12f), 10, style * 7 + 4 + side, .07f);
            Transform glow = Decor.Lantern(visual, batch, new Vector3(bow, 1.72f, 0), Visuals.Hex("FFB35C"), .32f, interactive ? 3.4f : 1.4f, interactive ? 7.5f : 5);
            if (glow)
                StageEffects.Flicker(visual, glow.GetComponent<Light>(), interactive ? 3.4f : 1.4f, .12f, 3, style * 3.7f);
            if (interactive)
                StageEffects.Lamp(visual, "Luz de popa", new Vector3(-Length / 2 + .5f, 1.1f, 0), Visuals.Hex("FF7A9E"), 1.4f, 5);
        }

        // Silhouettes of a mariachi band with wide sombreros on the distant boat.
        private void Musicians(Transform boat)
        {
            var parts = new List<MeshKit.Part>();
            var random = new System.Random(77);
            Mesh brim = MeshKit.Lathe("ala-sombrero", new[] { new Vector2(0, .5f), new Vector2(.02f, .45f), new Vector2(.06f, .12f), new Vector2(.35f, .1f), new Vector2(.4f, 0) }, 16);
            for (int i = 0; i < 6; i++)
            {
                Vector3 feet = new(-2.4f + i * .95f, .02f, (i % 2 == 0 ? .35f : -.35f));
                Decor.Fan(parts, random, feet, i % 2 == 0 ? Vector3.back : Vector3.forward, .2f);
                parts.Add(new MeshKit.Part(brim, Matrix4x4.TRS(feet + Vector3.up * 1.08f, Quaternion.identity, new Vector3(.9f, .5f, .9f)), Decor.SeatDark));
            }
            Material crowd = Visuals.Custom("GangFightCrowd", "mariachi");
            crowd.SetTexture("_BaseMap", Surfaces.Palette(Decor.CrowdColors, "multitud"));
            crowd.SetColor("_Wash", Visuals.Hex("3A2A1A"));
            crowd.SetColor("_Spot", Color.black);
            crowd.SetFloat("_Excitement", .4f);
            Mesh mesh = MeshKit.Combine(parts, "Mariachis");
            Bounds bounds = mesh.bounds;
            bounds.Expand(.6f);
            mesh.bounds = bounds;
            Visuals.Mesh("Mariachis", mesh, boat, Vector3.zero, Vector3.one, crowd, false);
            var batch = new Decor.Batch();
            Decor.Bulbs(boat, batch, "mariachi", new Vector3(-3.6f, 2.3f, 0), new Vector3(3.6f, 2.3f, 0), .25f, 12, Visuals.Hex("FFC870"), 6, 6, 2, 6);
            batch.Build(boat, "Foquitos");
        }

        private void BuildBanks(Transform t, Decor.Batch batch, float water)
        {
            Material grass = Visuals.Surface(Surfaces.Ground(Visuals.Hex("3A2E22"), Visuals.Hex("365A2C"), 34, .65f, .2f), new Vector2(1, 1));
            Material mud = Visuals.Surface(Surfaces.Ground(Visuals.Hex("2E2419"), Visuals.Hex("2F4226"), 35, .15f, 0), new Vector2(1, 1));
            Material bark = Visuals.Surface(Surfaces.Bark(Visuals.Hex("5E5048"), 42), new Vector2(1, 1));
            Material leaves = Decor.Leaves(0), reeds = Decor.Leaves(1);
            for (int side = -1; side <= 1; side += 2)
            {
                float edge = side * 12f;
                int s = side;
                // Local z runs across the strip; the canal side is at -side * 9, where the bank slopes into the water.
                float Height(float x, float z) => .35f + Mathf.PerlinNoise(x * .08f + s * 7, z * .2f) * .5f -
                    Mathf.Clamp01(1 - Mathf.Abs(z + s * 9) / 1.8f) * .95f;
                Mesh bank = MeshKit.Terrain($"chinampa{side}", 160, 18, 80, 12, (x, z) => Height(x, z), 4);
                Visuals.Mesh("Chinampa", bank, t, new Vector3(0, water, edge + side * 9), Vector3.one, grass, true);
                Visuals.Mesh("Orilla", MeshKit.RoundedBox(new Vector3(160, 1.4f, 1.2f), .4f, 2, 3), t, new Vector3(0, water - .5f, edge + side * .2f), Vector3.one, mud);
                // Wooden stakes holding the chinampa edge, the way they are built.
                for (int i = 0; i < 70; i++)
                    batch.Add(MeshKit.Cylinder(6, true, .8f), bark, new Vector3(-70 + i * 2 + (i % 3) * .3f, water + .1f, edge + side * .3f), Quaternion.Euler(side * 8, 0, 0),
                        new Vector3(.12f, .9f, .12f));
            }
            // Ahuejotes: tall slender trees lining the far bank; the near bank stays low so it never hides the boats.
            var random = new System.Random(31);
            for (int i = 0; i < 30; i++)
            {
                float x = -60 + i * 4 + (float)random.NextDouble() * 1.6f;
                Decor.Tree(batch, bark, leaves, new Vector3(x, water + .4f, 13.6f + (float)random.NextDouble() * 2.4f), 11 + (float)random.NextDouble() * 6,
                    Decor.TreeKind.Columnar, 900 + i);
            }
            for (int i = 0; i < 14; i++)
            {
                float x = -56 + i * 8 + (float)random.NextDouble() * 3;
                Decor.Tree(batch, bark, leaves, new Vector3(x, water + .4f, -24 - (float)random.NextDouble() * 6), 12 + (float)random.NextDouble() * 5,
                    Decor.TreeKind.Columnar, 1000 + i);
            }
            Decor.Plants(batch, reeds, new Vector3(0, water + .2f, 12.6f), new Vector2(110, 1.4f), 220, 1, .9f, 37);
            Decor.Plants(batch, reeds, new Vector3(0, water + .2f, -12.6f), new Vector2(110, 1.4f), 200, 1, .8f, 38);
            // Marigold beds on the chinampas, the flower of the season.
            for (int i = 0; i < 10; i++)
                Decor.Marigolds(batch, new Vector3(-36 + i * 8, water + .7f, 15.5f), new Vector3(5, .3f, 2.2f), 60, 40 + i, .12f);
            // Papel picado along both banks and across the canal, away from the action.
            for (int i = 0; i < 5; i++)
                for (int side = -1; side <= 1; side += 2)
                {
                    var a = new Vector3(-26 + i * 10.5f, 4.4f, side * 10.6f);
                    var b = new Vector3(-26 + (i + 1) * 10.5f, 4.4f, side * 10.6f);
                    Decor.PapelPicado(t, $"orilla{i}{side}", a, b, .9f);
                    batch.Add(MeshKit.Cylinder(8), bark, new Vector3(a.x, 1.6f, a.z), Quaternion.identity, new Vector3(.14f, 4.6f, .14f));
                }
            foreach (float x in new[] { -24f, -16f, 16f, 24f })
                Decor.PapelPicado(t, $"cruce{x}", new Vector3(x, 5.6f, -10.6f), new Vector3(x + 1.5f, 5.6f, 10.6f), 1.4f);
            // Strings of bulbs and lanterns on posts along the banks.
            Decor.Bulbs(t, batch, "luces-lejos", new Vector3(-30, 3.6f, 11.4f), new Vector3(30, 3.6f, 11.4f), 1.1f, 60, Visuals.Hex("FFC870"), 3.2f, 15, 2.5f, 7);
            for (int i = 0; i < 9; i++)
            {
                float x = -28 + i * 7;
                Decor.Lantern(t, batch, new Vector3(x, 2.4f, 11.8f), i % 3 == 0 ? Visuals.Hex("FF6A8A") : Visuals.Hex("FFB35C"), .42f);
                batch.Add(MeshKit.Cylinder(8), bark, new Vector3(x, 1.2f, 12.2f), Quaternion.identity, new Vector3(.1f, 2.6f, .1f));
            }
            // Distant huts on the chinampas with lit windows.
            var hutText = TextureKit.Windows(21, Visuals.Hex("C89A6A"), .6f);
            Material hut = Visuals.Textured(hutText.albedo, Color.white, .25f, 0, new Vector2(1 / 6f, 1 / 6f), hutText.emission, Color.white * 2.4f);
            Material roof = Visuals.Surface(Surfaces.Planks(Visuals.Hex("8A6A4A"), Visuals.Hex("4A3422"), 8, 43), new Vector2(2, 1));
            for (int i = 0; i < 4; i++)
            {
                var at = new Vector3(-30 + i * 19, water + 1.6f, 19 + (i % 2) * 2);
                batch.Add(MeshKit.RoundedBox(new Vector3(4, 2.4f, 3), .05f, 2, 1), hut, at, Quaternion.Euler(0, i * 7, 0), Vector3.one);
                batch.Add(MeshKit.Lathe("techo-choza", new[] { new Vector2(0, 1), new Vector2(.6f, .5f), new Vector2(.62f, .52f) }, 4), roof,
                    at + Vector3.up * 1.2f, Quaternion.Euler(0, 45 + i * 7, 0), new Vector3(3.4f, 1.6f, 3.4f));
            }
        }

        // Water hyacinths and floating marigold petals.
        private void FloatingLife(Decor.Batch batch, float water)
        {
            var random = new System.Random(57);
            Material pad = Visuals.Paint(Visuals.Hex("2E5A2C"), .5f);
            Material bloom = Visuals.Paint(Visuals.Hex("A77BE0"), .3f);
            Material petal = Visuals.Paint(Visuals.Hex("FF9A1F"), .35f);
            Mesh disk = MeshKit.Cylinder(10);
            for (int i = 0; i < 140; i++)
            {
                float x = ((float)random.NextDouble() - .5f) * 70, z = (random.NextDouble() < .5 ? -1 : 1) * (7.5f + (float)random.NextDouble() * 4);
                float size = .25f + (float)random.NextDouble() * .35f;
                batch.Add(disk, pad, new Vector3(x, water + .02f, z), Quaternion.Euler(0, (float)random.NextDouble() * 360, 0), new Vector3(size, .02f, size * .9f), false);
                if (random.NextDouble() < .35)
                    batch.Add(MeshKit.Sphere(8, 5), bloom, new Vector3(x, water + .07f, z), Quaternion.identity, new Vector3(.09f, .06f, .09f), false);
            }
            for (int i = 0; i < 260; i++)
            {
                float x = ((float)random.NextDouble() - .5f) * 30, z = ((float)random.NextDouble() - .5f) * 16;
                batch.Add(MeshKit.RoundedBox(new Vector3(.05f, .004f, .035f), .002f, 1), petal, new Vector3(x, water + .015f, z),
                    Quaternion.Euler(0, (float)random.NextDouble() * 360, 0), Vector3.one, false);
            }
        }
    }
}
