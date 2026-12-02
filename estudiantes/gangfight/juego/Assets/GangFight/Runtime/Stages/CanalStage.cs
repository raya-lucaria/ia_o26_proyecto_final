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
        private static readonly string[] Moored = { "LA GÜERA", "ROSITA", "MI CIELITO", "LA NEGRA", "JUANITA", "MARISOL" };

        public override string Id => "trajineras";
        public override float KillHeight => -1.2f;
        public override float HalfSize => 5;
        public override Vector3 CameraDirection => new Vector3(-.1f, .66f, -1).normalized;
        internal override bool HasWater => true;

        // Moonlight is the cool key from behind the boats; warm lantern pools and the embarcadero bulbs fill the
        // faces. Dominant hue: night blue; accent: marigold orange.
        public override Ambience Ambience => new()
        {
            SkyTop = Visuals.Hex("050A1C"), SkyHorizon = Visuals.Hex("2A2A4E"), SkyBottom = Visuals.Hex("05060E"),
            SunColor = Visuals.Hex("B4C6EE"), SunDirection = new Vector3(.42f, .55f, .72f), SunIntensity = .72f, SunSize = 0,
            Stars = 1.1f, MilkyWay = .5f, Clouds = .24f, CloudColor = Visuals.Hex("3A4470"), CloudShade = Visuals.Hex("10142A"), ShadowStrength = .7f,
            MoonDirection = new Vector3(.42f, .55f, .72f), MoonSize = .0014f, MoonColor = Visuals.Hex("EEF2FF"),
            AmbientSky = Visuals.Hex("33405E"), AmbientEquator = Visuals.Hex("3A3852"), AmbientGround = Visuals.Hex("16161C"),
            AmbientIntensity = 1.3f, Bounce = Visuals.Hex("2E1C10"),
            FogColor = Visuals.Hex("141A2E"), FogDensity = .016f, Reflections = 1, ProbeOffset = new Vector3(0, 1.2f, 0),
            Exposure = .62f, Bloom = .8f, BloomThreshold = 1, Saturation = 4, Contrast = 12, Vignette = .3f, Temperature = -2,
            LensDirt = .3f, Grain = .12f, ShadowTone = Visuals.Hex("6A7488"), HighlightTone = Visuals.Hex("E8CDA8"), ToneBalance = -10
        };

        private (Vector3 position, Quaternion rotation) Pose(int index, float time)
        {
            float phase = index * 2.1f;
            float drift = Mathf.Sin(time * (2 * Mathf.PI / (19 + index * 3)) + phase) * 1.45f;
            // Neighbours sway out of phase; with the yaw swinging their ends, more than .13 m lets the hulls
            // (and the fighters between them) cut into each other.
            float sway = Mathf.Sin(time * .37f + phase * 1.7f) * .13f;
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
                // The stern arch looks the same, so it can be grabbed the same way.
                const float stern = -Length / 2 + .25f;
                for (int side = -1; side <= 1; side += 2)
                    Solid(b, "Poste de popa", new Vector3(stern, 1.06f, side * (Beam / 2 - .15f)), new Vector3(.1f, 2.12f, .1f), layer: 0);
                Solid(b, "Arco de popa", new Vector3(stern, 2.04f, 0), new Vector3(.12f, .35f, Beam - .14f), layer: 0);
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
            // Clear of the table (x -1.4 to 2.2), the coolers on the outer boats (x near -2.4), the bow posts and the
            // bow lantern at head height.
            Vector3[] seats = { new(-2.3f, 0, 0), new(2.65f, 0, 0), new(2.65f, 0, -Spacing), new(2.65f, 0, Spacing) };
            Vector3 seat = seats[order % seats.Length];
            var (boat, rotation) = Pose(order switch { 2 => 0, 3 => 2, _ => 1 }, 0);
            Vector3 world = boat + rotation * new Vector3(seat.x, .02f, 0) - arena.Center;
            Vector3 facing = order switch { 0 => Vector3.right, 1 => Vector3.left, 2 => Vector3.forward, _ => Vector3.back };
            return (world, facing);
        }

        public override bool IsOut(Vector3 position) =>
            position.y < arena.Center.y + KillHeight || Mathf.Abs(position.x - arena.Center.x) > 30 || Mathf.Abs(position.z - arena.Center.z) > 30;

        // ---------- Scenery ----------

        // Names painted in flowers on the arches (the physics bodies keep their original names).
        private static readonly string[] Painted = { "LUPITA", "XÓCHITL", "ADELITA" };
        // Table dressing that the water mirror would only see from below.
        private const int DetailLayer = 11;
        private const float Water = -.55f;

        public override void BuildScenery()
        {
            Transform t = Group("Canal");
            BuildWater(t);
            BuildBoats();
            BuildFarBank(t);
            BuildHarbor(t);
            BuildFoodCanoe(t);
            BuildNearBank(t);
            BuildLife(t);
        }

        private void BuildWater(Transform t)
        {
            // Still, dark canal water: mostly mirror, a murky green below, glints of moon and foam at the hulls.
            Material surface = Visuals.Custom("GangFightWater");
            surface.SetColor("_Deep", Visuals.Hex("02080B"));
            surface.SetColor("_Shallow", Visuals.Hex("2C5446"));
            surface.SetColor("_Reflection", Visuals.Hex("1A2244"));
            surface.SetColor("_Foam", Visuals.Hex("A2AEBE"));
            surface.SetFloat("_WaveHeight", .012f);
            surface.SetFloat("_WaveScale", 1.25f);
            surface.SetFloat("_Choppy", .5f);
            surface.SetFloat("_Clarity", .8f);
            surface.SetFloat("_Refraction", .02f);
            surface.SetFloat("_FoamDistance", .16f);
            surface.SetFloat("_Distortion", .016f);
            surface.SetFloat("_Gloss", 1400);
            surface.SetFloat("_FresnelBias", .09f);
            surface.SetFloat("_Glitter", .45f);
            surface.SetFloat("_ReflectionStrength", 1.1f);
            MeshRenderer sheet = Visuals.Mesh("Agua", MeshKit.Grid(160, 160, 80), t, new Vector3(0, Water, 0), Vector3.one, surface, false);
            sheet.receiveShadows = false;
            sheet.gameObject.layer = Visuals.WaterLayer;
            Mirror mirror = Mirror.Create(t, arena.Center.y + Water);
            Camera eye = mirror ? mirror.GetComponentInChildren<Camera>() : null;
            if (eye)
                eye.cullingMask &= ~(1 << DetailLayer);
            // The muddy bottom only gives the water its depth, so it is unlit.
            Visuals.Mesh("Fondo", MeshKit.Grid(160, 160, 1), t, new Vector3(0, Water - 2.4f, 0), Vector3.one, Visuals.Flat(Visuals.Hex("05080A")), false);
        }

        private void BuildBoats()
        {
            var lights = new List<Light>();
            for (int i = 0; i < 3; i++)
            {
                Transform visual = Smoothing.Follow(boats[i], arena.VisualRoot, $"Trajinera {Names[i]}");
                var model = new Decor.Batch();
                var detail = new Decor.Batch();
                CanalKit.Trajinera(visual, new CanalKit.Sink(model), new CanalKit.Sink(detail), CanalKit.Styles[i], Painted[i], true, 100 + i * 17, lights);
                model.Build(visual, "Trajinera");
                detail.Build(visual, "Mesa");
                SetLayer(visual, "Mesa", DetailLayer);
            }
            for (int i = 0; i < lights.Count; i++)
                StageEffects.Flicker(lights[i].transform.parent, lights[i], lights[i].intensity, .1f, 2.4f, i * 3.7f);
            foreach (Rigidbody prop in props)
                CanalKit.Cooler(Smoothing.Follow(prop, arena.VisualRoot, "Hielera"));
        }

        private static void SetLayer(Transform parent, string name, int layer)
        {
            foreach (Transform child in parent)
                if (child.name == name)
                    child.gameObject.layer = layer;
        }

        // Where the far bank meets the water: chinampas on both sides and the embarcadero basin in the middle.
        private static float BankEdge(float x) =>
            11.6f + 5.8f * Surfaces.Smooth(-6.7f, -5.9f, x) * (1 - Surfaces.Smooth(11.4f, 12.2f, x)) + .6f * Surfaces.Smooth(11.4f, 12.2f, x);

        private static float LandHeight(float x, float z)
        {
            float d = z - BankEdge(x);
            float top = .44f + (Mathf.PerlinNoise(x * .13f + 3, z * .13f + 7) - .5f) * .24f + Mathf.Sin(x * 1.7f + z * .3f) * .012f;
            return Mathf.Lerp(-.9f, top, Surfaces.Smooth(-.35f, .2f, d));
        }

        // Chinampas edged with stakes, woven branches and ahuejotes, crops and marigold beds, a hut with a lit door.
        // Dressing is merged per 35 m chunk so each mesh only gathers its nearby lights.
        private void BuildFarBank(Transform t)
        {
            Material soil = Visuals.Surface(Surfaces.Ground(Visuals.Hex("2C281E"), Visuals.Hex("2C4424"), 34, .62f, .25f), new Vector2(1, 1));
            Material bark = Visuals.Surface(Surfaces.Bark(Visuals.Hex("5C524A"), 42), new Vector2(1, 1));
            Material stake = Visuals.Surface(Surfaces.Bark(Visuals.Hex("5C524A"), 42), new Vector2(1, 2), Visuals.Hex("C8C0B8"));
            Material willow = CanalKit.WillowLeaves(), grass = Decor.Leaves(1), crops = Decor.Leaves(0);
            var chunks = new Decor.Batch[4];
            var low = new Decor.Batch[4];
            for (int i = 0; i < 4; i++)
            {
                chunks[i] = new Decor.Batch();
                low[i] = new Decor.Batch();
            }
            int Chunk(float x) => Mathf.Clamp(Mathf.FloorToInt((x + 70) / 35), 0, 3);
            for (int c = 0; c < 4; c++)
            {
                float cx = -52.5f + c * 35;
                bool near = c == 1 || c == 2;
                Mesh land = MeshKit.Terrain($"canal-chinampa-{c}", 35, 34, near ? 70 : 28, near ? 56 : 20, (x, z) => LandHeight(cx + x, 27.4f + z), 4);
                Visuals.Mesh("Chinampa", land, t, new Vector3(cx, Water, 27.4f), Vector3.one, soil, false);
            }
            // Stakes and two courses of woven branches hold the chinampa edge, as they are built.
            var random = new System.Random(31);
            float R() => (float)random.NextDouble();
            var edge = new List<Vector3>();
            for (float x = -42; x <= 46; x += .25f)
            {
                float z = BankEdge(x);
                if (x > -5.7f && x < 11.3f && z > 17)
                    continue;
                Vector3 p = new(x, 0, z - .06f);
                if (edge.Count == 0 || Vector3.Distance(edge[^1], p) >= .4f || Mathf.Abs(edge[^1].x - p.x) > 1)
                    edge.Add(p);
            }
            for (int i = 0; i < edge.Count; i++)
            {
                Vector3 p = edge[i];
                chunks[Chunk(p.x)].Add(MeshKit.Cylinder(6, true, .8f), stake, new Vector3(p.x, Water + .17f, p.z), Quaternion.Euler((R() - .5f) * 8, R() * 360, (R() - .5f) * 8),
                    new Vector3(.085f, .92f + R() * .2f, .085f));
            }
            for (int course = 0; course < 2; course++)
                for (int start = 0; start < edge.Count - 1; start += 14)
                {
                    int count = Mathf.Min(15, edge.Count - start);
                    if (count < 2)
                        continue;
                    var path = new Vector3[count];
                    for (int k = 0; k < count; k++)
                        path[k] = edge[start + k] + new Vector3(0, Water + .3f + course * .2f + Mathf.Sin(k * 1.7f + course) * .03f, -.06f);
                    if (Vector3.Distance(path[0], path[^1]) > 8)
                        continue;
                    chunks[Chunk(path[0].x)].Add(MeshKit.Tube($"canal-zarzo-{course}-{start}", path, .03f, 5), stake, Vector3.zero, Quaternion.identity, Vector3.one);
                }
            // Ahuejotes planted along the edges, a row behind the embarcadero and a taller row further back.
            var trees = new List<(Vector3 foot, float height)>();
            for (float x = -41; x < -7; x += 3.1f + R() * .8f)
                trees.Add((new Vector3(x, 0, BankEdge(x) + .5f + R() * .4f), 11 + R() * 5));
            for (float x = 13.4f; x < 45; x += 3.1f + R() * .8f)
                trees.Add((new Vector3(x, 0, BankEdge(x) + .5f + R() * .4f), 11 + R() * 5));
            for (float x = -4.6f; x < 11; x += 2.9f + R() * .5f)
                trees.Add((new Vector3(x, 0, 21.4f + R() * .6f), 12 + R() * 4));
            for (float x = -52; x < 52; x += 5.5f + R() * 2.5f)
                trees.Add((new Vector3(x, 0, 29 + R() * 5), 14 + R() * 5));
            for (int i = 0; i < trees.Count; i++)
            {
                var (foot, height) = trees[i];
                foot.y = Water + LandHeight(foot.x, foot.z) - .05f;
                CanalKit.Ahuejote(chunks[Chunk(foot.x)], bark, willow, foot, height, 900 + i);
            }
            // Low growth on top: grass along the edge, rows of crops and beds of cempasúchil.
            for (int i = 0; i < 260; i++)
            {
                float x = -44 + R() * 90, z = BankEdge(x) + .25f + R() * 2.2f;
                Decor.Plants(low[Chunk(x)], grass, new Vector3(x, Water + LandHeight(x, z), z), Vector2.zero, 1, 1, .6f + R() * .3f, 37 + i);
            }
            var marigolds = new CanalKit.Sink(low[1]);
            for (int bed = 0; bed < 5; bed++)
            {
                float bx = -30 + bed * 4.6f;
                for (int k = 0; k < 70; k++)
                {
                    float x = bx + (R() - .5f) * 3.2f, z = 14.2f + (k % 7) * .45f + (R() - .5f) * .2f;
                    CanalKit.Marigold(marigolds, new Vector3(x, Water + LandHeight(x, z) + .22f, z), .11f, bed * 100 + k);
                }
            }
            for (int row = 0; row < 4; row++)
                Decor.Plants(low[2], crops, new Vector3(25, 0, 14.6f + row * .7f), new Vector2(14, .2f), 26, 0, .55f, 60 + row,
                    p => Water + LandHeight(p.x, p.z));
            BuildHut(t, chunks[1], new Vector3(-15.5f, Water + LandHeight(-15.5f, 18), 18));
            for (int i = 0; i < 4; i++)
            {
                chunks[i].Build(t, "Orilla");
                low[i].Build(t, "Plantas");
            }
            SetLayer(t, "Plantas", DetailLayer);
        }

        // A small jacal on the chinampa: plank walls, a tin roof, a door with warm light and a lantern.
        private void BuildHut(Transform t, Decor.Batch batch, Vector3 at)
        {
            Material walls = Visuals.Surface(Surfaces.Planks(Visuals.Hex("7A6A58"), Visuals.Hex("3A3028"), 8, 47), new Vector2(1, 1));
            Material tin = Visuals.Surface(Surfaces.PaintedMetal(Visuals.Hex("6E747A"), 49, .5f, .7f, 0, 2), new Vector2(1, 1));
            // The open door shows a warm interior; the window has a cross of mullions and a curtain.
            Material glow = Visuals.Glow(Visuals.Hex("FF7A2E"), .55f, Visuals.Hex("3A2414"));
            Material frame = CanalKit.Painted(Visuals.Hex("2E5A8A"));
            Material curtain = Visuals.Paint(Visuals.Hex("A8302E"), .3f);
            Quaternion turn = Quaternion.Euler(0, -8, 0);
            batch.Add(MeshKit.RoundedBox(new Vector3(4, 2.3f, 3), .03f, 1, 1), walls, at + Vector3.up * 1.15f, turn, Vector3.one);
            batch.Add(MeshKit.RoundedBox(new Vector3(4.6f, .05f, 3.8f), .01f, 1, 2), tin, at + turn * new Vector3(0, 2.45f, -.1f), turn * Quaternion.Euler(-8, 0, 0), Vector3.one);
            batch.Add(MeshKit.RoundedBox(new Vector3(.8f, 1.7f, .04f), .01f, 1), glow, at + turn * new Vector3(-.6f, .85f, -1.49f), turn, Vector3.one, false);
            batch.Add(MeshKit.RoundedBox(new Vector3(.6f, .45f, .04f), .01f, 1), glow, at + turn * new Vector3(1.1f, 1.35f, -1.49f), turn, Vector3.one, false);
            foreach (var (x, y, w, h) in new[] { (-1.04f, .87f, .1f, 1.84f), (-.16f, .87f, .1f, 1.84f), (-.6f, 1.75f, .98f, .1f), (.76f, 1.35f, .08f, .6f),
                         (1.44f, 1.35f, .08f, .6f), (1.1f, 1.62f, .76f, .08f), (1.1f, 1.08f, .76f, .08f), (1.1f, 1.35f, .03f, .45f), (1.1f, 1.35f, .6f, .03f) })
                batch.Add(MeshKit.RoundedBox(new Vector3(w, h, .07f), .01f, 1, 1), frame, at + turn * new Vector3(x, y, -1.53f), turn, Vector3.one, false);
            batch.Add(MeshKit.RoundedBox(new Vector3(.18f, .44f, .03f), .01f, 1), curtain, at + turn * new Vector3(.92f, 1.36f, -1.52f), turn, Vector3.one, false);
            batch.Add(MeshKit.RoundedBox(new Vector3(.62f, 1.66f, .04f), .01f, 1), frame, at + turn * new Vector3(-1.0f, .85f, -1.85f), turn * Quaternion.Euler(0, 70, 0), Vector3.one, false);
            Light door = StageEffects.Lamp(t, "Luz del jacal", at + turn * new Vector3(-.6f, 1.6f, -3.1f), Visuals.Hex("FFA050"), 1.1f, 6);
            StageEffects.Flicker(t, door, 1.1f, .08f, 1.5f, 4.2f);
        }

        // The embarcadero: a plank quay under a shed roof with bulbs and papel picado, and six trajineras moored bow-out
        // so their flower-letter arches face the canal. One of them carries the mariachis.
        private void BuildHarbor(Transform t)
        {
            Transform harbor = Group("Embarcadero", t);
            var quay = new Decor.Batch();
            Material planks = Visuals.Surface(Surfaces.Planks(Visuals.Hex("7A6A58"), Visuals.Hex("3A3028"), 8, 47), new Vector2(6, 1));
            Material pile = Visuals.Surface(Surfaces.Bark(Visuals.Hex("5C524A"), 42), new Vector2(1, 2), Visuals.Hex("B8B0A8"));
            Material beam = CanalKit.Painted(Visuals.Hex("2E4E8A")), fascia = CanalKit.Painted(Visuals.Hex("E8E0CC"));
            Material roof = Visuals.Surface(Surfaces.PaintedMetal(Visuals.Hex("8A3A2A"), 51, .45f, .6f, 0, 2), new Vector2(4, 1));
            float deck = Water + .62f;
            quay.Add(MeshKit.RoundedBox(new Vector3(17.4f, .14f, 2.6f), .02f, 1), planks, new Vector3(2.8f, deck - .07f, 18.7f), Quaternion.identity, Vector3.one);
            for (float x = -5.6f; x <= 11.3f; x += 1.7f)
                quay.Add(MeshKit.Cylinder(8), pile, new Vector3(x, Water - .2f, 17.48f), Quaternion.identity, new Vector3(.2f, 1.7f, .2f));
            for (float x = -5.4f; x <= 11.1f; x += 3.3f)
                for (int row = 0; row < 2; row++)
                    quay.Add(MeshKit.RoundedBox(new Vector3(.14f, 2.85f, .14f), .02f, 1, 1), beam, new Vector3(x, deck + 1.42f, row == 0 ? 17.62f : 19.7f), Quaternion.identity, Vector3.one);
            quay.Add(MeshKit.RoundedBox(new Vector3(17.8f, .06f, 3.1f), .01f, 1, 1), roof, new Vector3(2.8f, deck + 3.02f, 18.65f), Quaternion.Euler(-6, 0, 0), Vector3.one);
            quay.Add(MeshKit.RoundedBox(new Vector3(17.8f, .34f, .06f), .01f, 1, 1), fascia, new Vector3(2.8f, deck + 2.86f, 17.12f), Quaternion.identity, Vector3.one);
            var sign = TextureKit.Sign("EMBARCADERO XOCHIMILCO", Visuals.Hex("1E3E7A"), Visuals.Hex("F4E6C2"), false, 6);
            quay.Add(MeshKit.Quad(), Visuals.Textured(sign.albedo, Color.white, .3f), new Vector3(2.8f, deck + 2.86f, 17.085f), Quaternion.identity,
                new Vector3(.3f * sign.aspect, .3f, 1), false);
            Decor.Bulbs(harbor, quay, "canal-embarcadero", new Vector3(-5.6f, deck + 2.62f, 17.1f), new Vector3(11.2f, deck + 2.62f, 17.1f), .28f, 46,
                Visuals.Hex("FFC070"), 5, 15, 2.2f, 7.5f);
            for (int i = 0; i < 5; i++)
            {
                float x = -5.4f + i * 3.3f;
                Decor.PapelPicado(harbor, $"canal-muelle-{i}", new Vector3(x + .1f, deck + 2.45f, 17.55f), new Vector3(x + 3.2f, deck + 2.45f, 17.55f), .32f, .3f);
            }
            quay.Build(harbor, "Muelle");

            var fleet = new Decor.Batch();
            var tables = new Decor.Batch();
            float[] slots = { -4.3f, -1.7f, .9f, 3.5f, 6.1f, 8.7f };
            Matrix4x4 band = Matrix4x4.identity;
            for (int i = 0; i < slots.Length; i++)
            {
                var position = new Vector3(slots[i], Water + .54f + (i % 2) * .015f, 13.62f);
                Quaternion rotation = Quaternion.Euler((i % 3 - 1) * .6f, 90 + (i * 37 % 5 - 2) * .7f, i % 2 == 0 ? .8f : -.6f);
                Matrix4x4 pose = Matrix4x4.TRS(position, rotation, Vector3.one);
                if (i == 3)
                    band = pose;
                CanalKit.Trajinera(harbor, new CanalKit.Sink(fleet, pose), new CanalKit.Sink(tables, pose), CanalKit.Styles[(i + 3) % CanalKit.Styles.Length], Moored[i],
                    false, 300 + i * 13);
            }
            fleet.Build(harbor, "Trajineras");
            tables.Build(harbor, "Mesas");
            SetLayer(harbor, "Mesas", DetailLayer);
            // Mooring poles in front of the bows carry lanterns that light the painted arches from the canal side.
            var poles = new Decor.Batch();
            var poleSink = new CanalKit.Sink(poles);
            Material pole = Visuals.Surface(Surfaces.Bark(Visuals.Hex("5C524A"), 42), new Vector2(1, 3), Visuals.Hex("A8A098"));
            Material dark = Visuals.Paint(Visuals.Hex("2A2220"), .3f);
            float[] posts = { -3, 2.2f, 7.4f };
            for (int i = 0; i < posts.Length; i++)
            {
                var top = new Vector3(posts[i], Water + 3.25f, 9.2f);
                poles.Add(MeshKit.Cylinder(8, true, .85f), pole, top + Vector3.down * 2.3f, Quaternion.Euler((i - 1) * 2, 0, (i % 2) * 2 - 1), new Vector3(.13f, 4.6f, .13f));
                poles.Add(MeshKit.RoundedBox(new Vector3(.04f, .04f, .5f), .01f, 1), dark, top + new Vector3(0, -.05f, .22f), Quaternion.identity, Vector3.one, false);
                Light lamp = CanalKit.Lantern(harbor, poleSink, top + new Vector3(0, -.32f, .42f), Visuals.Hex("FF9A3A"), .3f, 2.8f, 6.5f, .8f);
                StageEffects.Flicker(harbor, lamp, 2.8f, .1f, 2, 9.1f + i);
                CanalKit.Garland(poleSink, top + new Vector3(-.05f, -.45f, .02f), top + new Vector3(.05f, -1.4f, .02f), 0, .06f, 70 + i);
            }
            poles.Build(harbor, "Postes");
            Mariachis(harbor, band);
        }

        // The band waiting on their moored trajinera, facing the canal: guitarrón, trumpets, violins and vihuela.
        private void Mariachis(Transform host, Matrix4x4 boat)
        {
            var parts = new List<MeshKit.Part>();
            Vector3 forward = boat.MultiplyVector(Vector3.right);
            Vector3[] spots = { new(3.02f, 0, -.48f), new(3.02f, 0, .46f), new(2.5f, 0, -.82f), new(2.48f, 0, .02f), new(2.5f, 0, .84f) };
            for (int i = 0; i < spots.Length; i++)
                CanalKit.Musician(parts, boat.MultiplyPoint3x4(spots[i]), forward, i % 4, 77 + i);
            Material crowd = Visuals.Custom("GangFightCrowd", "mariachi-canal");
            crowd.SetTexture("_BaseMap", Surfaces.Palette(Decor.CrowdColors, "multitud"));
            crowd.SetColor("_Wash", Visuals.Hex("3A2A22"));
            crowd.SetColor("_Spot", Color.black);
            crowd.SetFloat("_Excitement", .35f);
            Mesh mesh = MeshKit.Combine(parts, "Mariachis");
            Bounds bounds = mesh.bounds;
            bounds.Expand(.6f);
            mesh.bounds = bounds;
            Visuals.Mesh("Mariachis", mesh, host, Vector3.zero, Vector3.one, crowd, false);
        }

        // A vendor's canoe drifting by the chinampas: a woman cooking quesadillas on a comal over glowing charcoal,
        // steam rising under a striped beach umbrella, elotes in a basket and a hand-painted sign.
        private void BuildFoodCanoe(Transform t)
        {
            Transform canoe = Group("Canoa de quesadillas", t);
            var origin = new Vector3(-9.8f, Water + .14f, 8.7f);
            canoe.localPosition = origin;
            canoe.localRotation = Quaternion.Euler(0, 8, 0);
            var batch = new Decor.Batch();
            Material hull = CanalKit.Painted(Visuals.Hex("2E7A6A")), inside = CanalKit.Painted(Visuals.Hex("6A5A48"));
            batch.Add(CanalKit.Canoe(4.6f, 1.05f, .4f), hull, Vector3.zero, Quaternion.identity, Vector3.one);
            batch.Add(MeshKit.RoundedBox(new Vector3(3.4f, .03f, .5f), .01f, 1, 1), inside, new Vector3(0, -.33f, 0), Quaternion.identity, Vector3.one);
            Material clay = Visuals.Paint(Visuals.Hex("9A4A2A"), .3f);
            Material iron = Visuals.Paint(Visuals.Hex("1E1C1C"), .45f, .6f);
            Material coals = Visuals.Glow(Visuals.Hex("FF5A1A"), 5, Visuals.Hex("3A1A10"));
            Material tortilla = Visuals.Paint(Visuals.Hex("E0BC78"), .35f), corn = Visuals.Paint(Visuals.Hex("E8C040"), .4f), husk = Visuals.Paint(Visuals.Hex("8A9A50"), .3f);
            Material basket = Visuals.Surface(Surfaces.Petate(Visuals.Hex("A88A52"), 45), new Vector2(1, 1));
            // Brazier, comal and quesadillas.
            var comal = new Vector3(1.0f, .02f, 0);
            batch.Add(MeshKit.Lathe("anafre", MeshKit.SmoothProfile(new[] { new Vector2(0, .14f), new Vector2(.15f, .2f), new Vector2(.3f, .26f), new Vector2(.34f, .27f) }), 14),
                clay, comal + Vector3.down * .36f, Quaternion.identity, Vector3.one);
            for (int k = 0; k < 7; k++)
                batch.Add(MeshKit.Rock(81 + k, .45f, 1), coals, comal + new Vector3(Mathf.Cos(k) * .12f, -.06f, Mathf.Sin(k * 1.3f) * .12f), Quaternion.identity, Vector3.one * .08f, false);
            batch.Add(MeshKit.Cylinder(20), iron, comal, Quaternion.identity, new Vector3(.6f, .018f, .6f));
            for (int k = 0; k < 3; k++)
                batch.Add(MeshKit.Sphere(10, 6), tortilla, comal + new Vector3(-.12f + k * .13f, .016f, (k - 1) * .06f), Quaternion.Euler(0, k * 40, 0),
                    new Vector3(.2f, .018f, .11f), false);
            // The cook, seated under the umbrella and turned to the comal.
            Material dress = Visuals.Paint(Visuals.Hex("2A3E7A"), .35f), blouse = Visuals.Paint(Visuals.Hex("E8E2D4"), .35f), rebozo = CanalKit.Painted(Visuals.Hex("B0306A"));
            Material skin = Visuals.Paint(Visuals.Hex("8A5A3C"), .4f), hair = Visuals.Paint(Visuals.Hex("16120E"), .45f);
            var seat = new Vector3(.32f, -.2f, -.05f);
            Quaternion face = Quaternion.Euler(0, 90, 0);
            batch.Add(MeshKit.RoundedBox(new Vector3(.34f, .2f, .3f), .02f, 1), inside, seat + Vector3.down * .04f, Quaternion.identity, Vector3.one);
            batch.Add(MeshKit.Lathe("falda-cocinera", MeshKit.SmoothProfile(new[] { new Vector2(0, .3f), new Vector2(.2f, .26f), new Vector2(.42f, .2f) }), 12), dress,
                seat + Vector3.up * .02f, face, new Vector3(1, 1, .8f));
            batch.Add(MeshKit.Capsule(.15f, .24f, 10, 3), blouse, seat + new Vector3(0, .58f, 0), face, new Vector3(1, 1, .8f));
            batch.Add(MeshKit.RoundedBox(new Vector3(.44f, .1f, .3f), .05f, 2), rebozo, seat + new Vector3(-.02f, .74f, 0), face * Quaternion.Euler(0, 0, 6), Vector3.one);
            batch.Add(MeshKit.Sphere(12, 8), skin, seat + new Vector3(.02f, .92f, 0), Quaternion.identity, new Vector3(.2f, .23f, .2f));
            batch.Add(MeshKit.Sphere(12, 8), hair, seat + new Vector3(-.03f, .96f, 0), Quaternion.identity, new Vector3(.21f, .2f, .21f));
            for (int side = -1; side <= 1; side += 2)
            {
                batch.Add(MeshKit.Capsule(.025f, .32f, 6, 2), hair, seat + new Vector3(-.08f, .74f, side * .07f), Quaternion.Euler(side * 8, 0, 6), Vector3.one);
                batch.Add(MeshKit.Capsule(.045f, .3f, 8, 2), blouse, seat + new Vector3(.2f, .62f, side * .14f), Quaternion.Euler(side * 10, 0, -60), Vector3.one);
                batch.Add(MeshKit.Sphere(8, 6), skin, seat + new Vector3(.38f, .52f, side * .16f), Quaternion.identity, Vector3.one * .06f);
            }
            // Elotes in a basket, a cooler and a bucket.
            batch.Add(MeshKit.Lathe("canasta", new[] { new Vector2(0, .001f), new Vector2(0, .16f), new Vector2(.2f, .2f), new Vector2(.22f, .2f) }, 14), basket,
                new Vector3(-.55f, -.33f, .12f), Quaternion.identity, Vector3.one);
            for (int k = 0; k < 7; k++)
            {
                float a = k * .9f;
                batch.Add(MeshKit.Capsule(.035f, .14f, 8, 2), corn, new Vector3(-.55f + Mathf.Cos(a) * .08f, -.12f, .12f + Mathf.Sin(a) * .08f),
                    Quaternion.Euler(70 + k * 9, k * 51, 0), Vector3.one, false);
                if (k % 2 == 0)
                    batch.Add(MeshKit.Capsule(.03f, .16f, 6, 1), husk, new Vector3(-.55f + Mathf.Cos(a) * .1f, -.13f, .12f + Mathf.Sin(a) * .1f),
                        Quaternion.Euler(60 + k * 7, k * 51 + 20, 0), Vector3.one, false);
            }
            batch.Add(MeshKit.RoundedBox(new Vector3(.5f, .32f, .36f), .04f, 2), CanalKit.Painted(Visuals.Hex("2A5AB8")), new Vector3(-1.35f, -.2f, 0), Quaternion.identity, Vector3.one);
            batch.Add(MeshKit.Lathe("cubeta", new[] { new Vector2(0, .001f), new Vector2(0, .1f), new Vector2(.24f, .13f) }, 12), Visuals.Paint(Visuals.Hex("C8C4B8"), .5f, .7f),
                new Vector3(1.65f, -.33f, .1f), Quaternion.identity, Vector3.one);
            // Striped umbrella on a pole and a lamp for the night trade.
            Material stripes = Visuals.Textured(TextureKit.Stripes(Visuals.Hex("E8E2D0"), Visuals.Hex("C83A3A"), 8), Color.white, .2f, 0, new Vector2(1, .002f));
            var pole = new Vector3(-.2f, 0, .18f);
            batch.Add(MeshKit.Cylinder(8), Visuals.Paint(Visuals.Hex("D8D4CC"), .5f), pole + Vector3.up * .55f, Quaternion.identity, new Vector3(.035f, 2.2f, .035f));
            batch.Add(MeshKit.Lathe("sombrilla", MeshKit.SmoothProfile(new[] { new Vector2(0, 1), new Vector2(.12f, .7f), new Vector2(.22f, .3f), new Vector2(.26f, .001f) }), 16),
                stripes, pole + Vector3.up * 1.6f, Quaternion.Euler(4, 0, -6), new Vector3(1, 1, 1), false);
            var lampAt = new Vector3(-.2f, 1.42f, .18f);
            batch.Add(MeshKit.Sphere(10, 7), Visuals.Glow(Visuals.Hex("FFC070"), 6), lampAt, Quaternion.identity, Vector3.one * .1f, false);
            // The sign, painted by hand.
            var sign = TextureKit.Sign("QUESADILLAS", Visuals.Hex("B8282A"), Visuals.Hex("F8EFD8"), false, 8);
            Material board = Visuals.Textured(sign.albedo, Color.white, .3f);
            var signAt = new Vector3(1.75f, .5f, -.2f);
            batch.Add(MeshKit.Cylinder(6), inside, signAt + Vector3.down * .35f, Quaternion.identity, new Vector3(.03f, .8f, .03f));
            batch.Add(MeshKit.RoundedBox(new Vector3(1.04f, .24f, .03f), .01f, 1), inside, signAt, Quaternion.identity, Vector3.one);
            batch.Add(MeshKit.Quad(), board, signAt + new Vector3(0, 0, -.017f), Quaternion.identity, new Vector3(1, 1 / sign.aspect, 1), false);
            batch.Add(MeshKit.Quad(), board, signAt + new Vector3(0, 0, .017f), Quaternion.Euler(0, 180, 0), new Vector3(1, 1 / sign.aspect, 1), false);
            batch.Add(MeshKit.Cylinder(6), inside, new Vector3(-.1f, .03f, -.1f), Quaternion.Euler(0, 15, 88), new Vector3(.04f, 2.4f, .04f));
            batch.Build(canoe, "Canoa");
            Light lamp = StageEffects.Lamp(canoe, "Luz de la canoa", lampAt + Vector3.down * .1f, Visuals.Hex("FFA45A"), 2.2f, 5.5f);
            StageEffects.Flicker(canoe, lamp, 2.2f, .12f, 3, 2.3f);

            StageEffects.Smoke(canoe, comal + Vector3.up * .05f, new Color(1, 1, 1, .26f), 3.5f, .45f, .42f, 3.5f);
            StageMotion.On(canoe).Add(time =>
            {
                canoe.localPosition = origin + new Vector3(Mathf.Sin(time * .09f) * .6f, Mathf.Sin(time * 1.1f) * .012f, Mathf.Sin(time * .07f + 1) * .15f);
                canoe.localRotation = Quaternion.Euler(Mathf.Sin(time * .9f) * 1.1f, 8 + Mathf.Sin(time * .06f) * 4, Mathf.Sin(time * 1.3f) * 1.4f);
            });
        }

        // The near bank stays behind the camera: just its edge, for wide and intro shots.
        private void BuildNearBank(Transform t)
        {
            Material soil = Visuals.Surface(Surfaces.Ground(Visuals.Hex("2C281E"), Visuals.Hex("2C4424"), 34, .62f, .25f), new Vector2(1, 1));
            // Local z = 10 is the water's edge at world z = -12.6; the land rises behind it.
            Mesh land = MeshKit.Terrain("canal-orilla-cerca", 120, 20, 60, 16, (x, z) =>
                Mathf.Lerp(-.9f, .4f + (Mathf.PerlinNoise(x * .1f + 5, z * .1f) - .5f) * .2f, Surfaces.Smooth(.1f, .7f, 10 - z)), 4);
            Visuals.Mesh("Orilla cercana", land, t, new Vector3(0, Water, -22.6f), Vector3.one, soil, false);
            var batch = new Decor.Batch();
            Material stake = Visuals.Surface(Surfaces.Bark(Visuals.Hex("5C524A"), 42), new Vector2(1, 2), Visuals.Hex("C8C0B8"));
            for (float x = -30; x <= 30; x += .45f)
                batch.Add(MeshKit.Cylinder(6, true, .8f), stake, new Vector3(x, Water + .17f, -12.5f), Quaternion.Euler(0, x * 37, (x * 13 % 5) - 2.5f), new Vector3(.085f, .95f, .085f));
            batch.Build(t, "Orilla cercana");
        }

        // Floating gardens of water hyacinth and lilies, marigold petals on the water, mist, fireflies and petals.
        private void BuildLife(Transform t)
        {
            var random = new System.Random(57);
            float R() => (float)random.NextDouble();
            var floating = new Decor.Batch();
            Material leaves = CanalKit.HyacinthLeaves();
            Material bloom = Visuals.Paint(Visuals.Hex("A884D8"), .35f);
            // Hyacinth rafts gather against the banks and between the moored boats.
            for (int i = 0; i < 150; i++)
            {
                float x, z;
                if (i < 60)
                {
                    x = -40 + R() * 33;
                    z = BankEdge(x) - .3f - R() * 1.6f;
                }
                else if (i < 110)
                {
                    x = 12.5f + R() * 30;
                    z = BankEdge(x) - .3f - R() * 1.6f;
                }
                else if (i < 130)
                {
                    x = -5.5f + R() * 16.5f;
                    z = 15.6f + R() * 1.6f;
                }
                else
                {
                    x = -11 + R() * 7;
                    z = 9.8f + R() * 1.6f;
                }
                CanalKit.Hyacinth(floating, leaves, bloom, new Vector3(x, Water + .025f, z), .8f + R() * .5f, i);
            }
            // Loose rafts of hyacinth drifting down the open canal beside the boats.
            foreach (var (rx, rz, count) in new[] { (-10.5f, -1.5f, 9), (-8.2f, 3.2f, 6), (-13f, 4.6f, 7), (9.6f, -3.8f, 6) })
                for (int k = 0; k < count; k++)
                {
                    float a = R() * Mathf.PI * 2, d = Mathf.Sqrt(R()) * 1.1f;
                    CanalKit.Hyacinth(floating, leaves, bloom, new Vector3(rx + Mathf.Cos(a) * d * 1.4f, Water + .025f, rz + Mathf.Sin(a) * d), .7f + R() * .5f, 400 + k);
                }
            // Water lilies: round notched pads with white and pink flowers.
            Mesh pad = CanalKit.Cached("canal-nenufar", () =>
            {
                var b = new CanalKit.MeshBuilder();
                int center = b.Vertex(Vector3.zero, Vector3.up, new Vector2(.5f, .5f));
                const int steps = 20;
                for (int k = 0; k <= steps; k++)
                {
                    float a = .3f + (Mathf.PI * 2 - .6f) * k / steps;
                    b.Vertex(new Vector3(Mathf.Cos(a), 0, Mathf.Sin(a)) * .5f, Vector3.up, new Vector2(.5f + Mathf.Cos(a) * .5f, .5f + Mathf.Sin(a) * .5f));
                }
                for (int k = 0; k < steps; k++)
                    b.Triangle(center, center + 1 + k, center + 2 + k, Vector3.up);
                return b.Build("nenufar");
            });
            Material lily = Visuals.Paint(Visuals.Hex("2E5A2E"), .6f);
            Material white = Visuals.Paint(Visuals.Hex("F2EEE4"), .4f), pink = Visuals.Paint(Visuals.Hex("F0A0C0"), .4f);
            Mesh cup = MeshKit.Lathe("flor-nenufar", new[] { new Vector2(0, .001f), new Vector2(.4f, .6f), new Vector2(1, .9f) }, 8);
            for (int i = 0; i < 90; i++)
            {
                float x = i < 45 ? -36 + R() * 28 : 13 + R() * 26;
                float z = BankEdge(x) - 1.2f - R() * 2.4f;
                float size = .22f + R() * .2f;
                floating.Add(pad, lily, new Vector3(x, Water + .028f, z), Quaternion.Euler(0, R() * 360, 0), new Vector3(size, 1, size), false);
                if (R() < .25f)
                    floating.Add(cup, R() < .5f ? white : pink, new Vector3(x + .03f, Water + .03f, z), Quaternion.identity, Vector3.one * .09f, false);
            }
            // Marigold petals floating around the boats from the garlands and offerings.
            Material petal = Visuals.Paint(Visuals.Hex("F08A1E"), .35f);
            for (int i = 0; i < 160; i++)
                floating.Add(MeshKit.RoundedBox(new Vector3(.05f, .004f, .035f), .002f, 1), petal, new Vector3((R() - .5f) * 28, Water + .03f, (R() - .5f) * 15),
                    Quaternion.Euler(0, R() * 360, 0), Vector3.one, false);
            floating.Build(t, "Flotantes");
            SetLayer(t, "Flotantes", DetailLayer);
            // Mist lies on the water, thicker toward the banks where it veils the distance.
            StageEffects.Mist(t, new Vector3(0, Water + .35f, 17), new Vector2(140, 26), Visuals.Hex("7C88AE"), .42f, .07f, .03f, 1.4f);
            StageEffects.Mist(t, new Vector3(0, Water + .12f, 1), new Vector2(60, 20), Visuals.Hex("8C96BC"), .14f, .1f, .04f, .6f);
            Fireflies(t);
            StageEffects.Petals(t, new Vector3(0, 4, 2), new Vector3(24, 2, 16), Visuals.Hex("FF8C00"), Visuals.Hex("FFB02E"), 2);
        }

        // Fireflies blinking over the chinampas and the reeds at the water's edge.
        private static void Fireflies(Transform t)
        {
            var host = new GameObject("Luciérnagas");
            host.transform.SetParent(t, false);
            host.transform.localPosition = new Vector3(0, Water + 1.4f, 14.6f);
            var system = host.AddComponent<ParticleSystem>();
            system.Stop(true, ParticleSystemStopBehavior.StopEmittingAndClear);
            var main = system.main;
            main.loop = true;
            main.startLifetime = new ParticleSystem.MinMaxCurve(4, 8);
            main.startSpeed = new ParticleSystem.MinMaxCurve(.02f, .15f);
            main.startSize = new ParticleSystem.MinMaxCurve(.05f, .1f);
            main.startColor = new Color(.86f, 1, .5f, .95f);
            main.maxParticles = 220;
            main.simulationSpace = ParticleSystemSimulationSpace.World;
            var emission = system.emission;
            emission.rateOverTime = 24;
            var shape = system.shape;
            shape.shapeType = ParticleSystemShapeType.Box;
            shape.scale = new Vector3(70, 2.4f, 7);
            var noise = system.noise;
            noise.enabled = true;
            noise.strength = .25f;
            noise.frequency = .3f;
            var fade = system.colorOverLifetime;
            fade.enabled = true;
            var gradient = new Gradient();
            gradient.SetKeys(new[] { new GradientColorKey(Color.white, 0), new GradientColorKey(Color.white, 1) },
                new[]
                {
                    new GradientAlphaKey(0, 0), new GradientAlphaKey(1, .12f), new GradientAlphaKey(.1f, .3f), new GradientAlphaKey(1, .48f),
                    new GradientAlphaKey(.05f, .66f), new GradientAlphaKey(.9f, .82f), new GradientAlphaKey(0, 1)
                });
            fade.color = gradient;
            var renderer = system.GetComponent<ParticleSystemRenderer>();
            renderer.sharedMaterial = Visuals.Particles(TextureKit.SoftDot(), true);
            renderer.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            renderer.receiveShadows = false;
            system.Play();
        }
    }
}
