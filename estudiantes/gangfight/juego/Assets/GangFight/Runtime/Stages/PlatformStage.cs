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

        // Golden hour over a sea of clouds: a low warm sun from the front left, a cool blue sky fill and light bounced up
        // from the bright cloud tops.
        public override Ambience Ambience => new()
        {
            SkyTop = Visuals.Hex("2E57A8"), SkyHorizon = Visuals.Hex("FFB27A"), SkyBottom = Visuals.Hex("F2CDB8"),
            SunColor = Visuals.Hex("FFCB90"), SunDirection = new Vector3(-.62f, .4f, .62f), SunIntensity = 2.3f, SunSize = .03f, HorizonGlow = 1.3f,
            CloudColor = Visuals.Hex("FFE2CC"), CloudShade = Visuals.Hex("9C8DB8"), Clouds = .45f, CloudScale = .9f,
            AmbientSky = Visuals.Hex("8AA4DC"), AmbientEquator = Visuals.Hex("E8B8A0"), AmbientGround = Visuals.Hex("D6BCC0"),
            AmbientIntensity = 1, Bounce = Visuals.Hex("D8A080"),
            FogColor = Visuals.Hex("F2C8B4"), FogDensity = .0042f, Reflections = 1, ProbeOffset = new Vector3(0, 1.5f, 0),
            Exposure = .05f, Bloom = .45f, BloomThreshold = 1.05f, Saturation = 6, Contrast = 12, Vignette = .24f, Flares = .25f, LensDirt = .18f,
            Grain = .06f, Fringe = .03f, ShadowTone = Visuals.Hex("707AB0"), HighlightTone = Visuals.Hex("F0C8A0"), ToneBalance = 5
        };

        public override void Build()
        {
            floor = new GameObject("Plataforma").transform;
            floor.SetParent(root, false);
            floor.gameObject.layer = Arena.FloorLayer;
            floor.gameObject.AddComponent<BoxCollider>();

            fan = new GameObject("Ventilador").transform;
            fan.SetParent(root, false);
            // Brawlers bump into the fan housing (duct and motor, see BuildFan) and can grab it. Training never brawls,
            // so its layout stays the contract it learned on. Default layer: a body to collide with, not a floor.
            if (options.Brawl)
            {
                Solid(fan, "Carcasa del ventilador", new Vector3(0, .69f, -1.61f), new Vector3(1.5f, 1.38f, .56f), layer: 0);
                Solid(fan, "Motor del ventilador", new Vector3(0, .62f, -2.115f), new Vector3(.44f, .44f, .45f), layer: 0);
            }

            if (options.Session || options.InteractiveLayout || options.Smoke || options.Dojo)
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

        internal override void FollowHost(float hostClock, float dt)
        {
            base.FollowHost(hostClock, dt);
            if (blades)
                blades.localRotation = Quaternion.Euler(0, 0, -clock * 720 * Mathf.Clamp01(fanStrength / 6));
        }

        public override void Step(float dt)
        {
            base.Step(dt);
            if (blades)
                blades.localRotation = Quaternion.Euler(0, 0, -clock * 720 * Mathf.Clamp01(fanStrength / 6));
        }


        // ---------- Scenery (visual only) ----------

        private readonly List<Transform> rotors = new();
        private static Color Hex(string hex) => Visuals.Hex(hex);

        public override void BuildScenery()
        {
            Transform scenery = Group("Paisaje");
            BuildSky(scenery);
            BuildFan();
            if (block)
                BuildBlock();
            // Thruster rotors under the deck spin all the time.
            StageMotion.On(scenery).Add(time =>
            {
                for (int i = 0; i < rotors.Count; i++)
                    if (rotors[i])
                        rotors[i].localRotation = Quaternion.Euler(0, time * (540 + i * 37), 0);
            });
        }

        // The padded practice block: orange vinyl with dark side panels and carry straps.
        private void BuildBlock()
        {
            Transform crate = Smoothing.Follow(block, arena.VisualRoot, "Bloque de práctica");
            Material vinyl = Visuals.Surface(PlatformKit.Vinyl(Hex("E8742A")), Vector2.one, null, 1, 1);
            Material panel = Visuals.Surface(PlatformKit.Vinyl(Hex("2C313C")), Vector2.one, null, 1, 1);
            Material strap = Visuals.Paint(Hex("1C1E24"), .3f);
            Visuals.Mesh("Bloque", MeshKit.RoundedBox(BlockSize, .07f, 4), crate, Vector3.zero, Vector3.one, vinyl);
            for (int side = -1; side <= 1; side += 2)
            {
                Visuals.Mesh("Panel", MeshKit.RoundedBox(new Vector3(.012f, BlockSize.y - .3f, BlockSize.z - .24f), .005f, 2), crate,
                    new Vector3(side * (BlockSize.x / 2 + .002f), 0, 0), Vector3.one, panel);
                Visuals.Mesh("Asa", MeshKit.Torus(.11f, .016f, 16, 6), crate, new Vector3(side * (BlockSize.x / 2 + .015f), .2f, 0),
                    Quaternion.Euler(0, 0, 90), new Vector3(1, 1, .45f), strap);
            }
            for (int i = -1; i <= 1; i += 2)
                Visuals.Mesh("Cinta", MeshKit.RoundedBox(new Vector3(BlockSize.x + .016f, .05f, BlockSize.z + .016f), .012f, 2), crate,
                    new Vector3(0, i * .34f, 0), Vector3.one, strap);
        }

        // The sea of clouds at sunset, cumulus heads over it, floating islands, hot-air balloons and birds.
        private void BuildSky(Transform scenery)
        {
            Material sea = Visuals.Custom("GangFightCloudSea");
            sea.SetColor("_Lit", Hex("FFD9B0"));
            sea.SetColor("_Shade", Hex("9496C8"));
            sea.SetColor("_Deep", Hex("5A62A0"));
            sea.SetColor("_Haze", Hex("F2BFA6"));
            sea.SetColor("_HazeSun", Hex("FFC98A"));
            sea.SetFloat("_Scale", .022f);
            sea.SetFloat("_Cover", .57f);
            sea.SetFloat("_Relief", 1.6f);
            sea.SetFloat("_HazeDensity", .0036f);
            sea.SetVector("_Drift", new Vector4(.8f, .25f, 0, 0));
            Visuals.Mesh("Mar de nubes", MeshKit.Grid(1400, 1400, 4), scenery, new Vector3(0, -16, 0), Vector3.one, sea, false);
            BuildCumulus(scenery);
            StageEffects.Mist(scenery, new Vector3(0, -12.5f, 30), new Vector2(240, 200), Hex("F6DCD2"), .2f, .02f, .02f, 4);
            BuildIslands(scenery);
            BuildBalloons(scenery);
            StageEffects.Flock(scenery, new Vector3(0, -2, 18), 26, 2, 7, Hex("5A4E60"), 11, .55f);
        }

        private void BuildCumulus(Transform scenery)
        {
            var random = new System.Random(5);
            float R() => (float)random.NextDouble();
            var puffs = new List<Vector4>();
            var spans = new List<Vector2>();
            // Cumulus heads rising from the cloud floor, none right under the platform.
            for (int c = 0; c < 48; c++)
            {
                float angle = R() * Mathf.PI * 2;
                float distance = 30 + Mathf.Pow(R(), .7f) * 150;
                var center = new Vector3(Mathf.Sin(angle) * distance, -16, Mathf.Cos(angle) * distance + 15);
                float radius = 6 + R() * 8 + distance * .04f;
                float tall = radius * (.45f + R() * .6f);
                int count = 6 + random.Next(8);
                for (int k = 0; k < count; k++)
                {
                    float a = R() * Mathf.PI * 2, d = Mathf.Sqrt(R()) * radius * .8f;
                    float h = (1 - d / radius) * tall * (.5f + R() * .5f);
                    float size = radius * (.5f + R() * .35f) * (1 - h / tall * .3f);
                    puffs.Add(new Vector4(center.x + Mathf.Cos(a) * d, -16 + h, center.z + Mathf.Sin(a) * d, size));
                    spans.Add(new Vector2(-17, -16 + tall + size * .5f));
                }
            }
            // Towering banks far out toward the horizon.
            for (int i = 0; i < 30; i++)
            {
                float angle = R() * Mathf.PI * 2;
                float distance = 200 + R() * 120;
                float size = 26 + R() * 22;
                puffs.Add(new Vector4(Mathf.Sin(angle) * distance, -14 + R() * 22, Mathf.Cos(angle) * distance, size));
                spans.Add(new Vector2(-24, 26));
            }
            Material cumulus = Visuals.Custom("GangFightCumulus");
            cumulus.SetColor("_Lit", Hex("FFE0BE"));
            cumulus.SetColor("_Shade", Hex("8A8CC2"));
            cumulus.SetColor("_Under", Hex("767EB4"));
            cumulus.SetColor("_Haze", Hex("F2BFA6"));
            cumulus.SetColor("_HazeSun", Hex("FFC98A"));
            cumulus.SetFloat("_HazeDensity", .0036f);
            MeshRenderer renderer = Visuals.Mesh("Cúmulos", PlatformKit.Cumulus("cumulos", puffs, spans, new Vector3(.18f, -.6f, 1).normalized), scenery,
                Vector3.zero, Vector3.one, cumulus, false);
            renderer.receiveShadows = false;
        }

        // Floating islands of layered rock with grass, trees, agaves and nopales, hanging roots, two little waterfalls
        // and a wind turbine that powers the arena.
        private void BuildIslands(Transform scenery)
        {
            var batch = new Decor.Batch();
            Material rock = Visuals.Surface(Surfaces.Rock(Hex("B09484"), Hex("6A524A"), 51, .7f, .1f, 5), Vector2.one, null, 1, 1.3f);
            Material soil = Visuals.Surface(Surfaces.Ground(Hex("7A5A44"), Hex("86B45C"), 52, .78f, .2f), Vector2.one, null, 1, 1.1f);
            Material bark = Visuals.Surface(Surfaces.Bark(Hex("6E5A4E"), 53), Vector2.one);
            Material leaves = Decor.Leaves(1), dark = Decor.Leaves(0);
            Material agave = Visuals.Paint(Hex("7FA89A"), .35f);
            Material nopal = Visuals.Paint(Hex("6A9444"), .3f);
            Material tuna = Visuals.Paint(Hex("B83A62"), .4f);
            Material roots = Visuals.Paint(Hex("5A463A"), .2f);
            (Vector3 at, float size, int kind)[] islands =
            {
                (new Vector3(-34, -4.5f, 32), 7, 0), (new Vector3(29, -6.5f, 40), 6, 1), (new Vector3(-11, -9.5f, 58), 5, 2), (new Vector3(47, -2.5f, 16), 4.5f, 3),
                (new Vector3(-54, -7, 6), 5, 1), (new Vector3(12, -3.5f, 82), 8, 0), (new Vector3(-30, 2.5f, 74), 4, 2)
            };
            var random = new System.Random(55);
            float R() => (float)random.NextDouble();
            Material falls = Visuals.Particles(PlatformKit.Falls(), false, new Color(1, 1, 1, .85f));
            for (int i = 0; i < islands.Length; i++)
            {
                var (at, size, kind) = islands[i];
                Quaternion turn = Quaternion.Euler(0, i * 47, 0);
                int seed = 70 + i;
                batch.Add(PlatformKit.IslandRock($"{i}", size, size * 2.3f, 60 + i), rock, at, turn, Vector3.one);
                batch.Add(PlatformKit.IslandTop($"{i}", size, seed), soil, at, turn, Vector3.one);
                Vector3 Ground(float x, float z) => at + turn * new Vector3(x, PlatformKit.IslandHeight(x, z, size, seed) - .03f, z);
                // Roots dangling under the rim.
                for (int k = 0; k < 5 + (int)size; k++)
                {
                    float a = R() * Mathf.PI * 2, r = size * (.55f + R() * .35f);
                    Vector3 top = at + turn * new Vector3(Mathf.Cos(a) * r, -size * (.25f + R() * .3f), Mathf.Sin(a) * r);
                    float length = 1.5f + R() * 3;
                    var path = new[] { top, top + new Vector3(R() - .5f, -length * .4f, R() - .5f) * 1, top + new Vector3((R() - .5f) * 1.4f, -length, (R() - .5f) * 1.4f) };
                    batch.Add(MeshKit.Tube($"raiz-isla-{i}-{k}", path, .06f + R() * .05f, 5, .01f), roots, Vector3.zero, Quaternion.identity, Vector3.one, false);
                }
                // Plants: trees on the big islands, an agave and nopal garden on the others, grass everywhere.
                for (int k = 0; k < (kind == 2 ? 1 : 2 + (int)(size / 3)); k++)
                {
                    float a = R() * Mathf.PI * 2, r = size * (.15f + R() * .45f);
                    Vector3 foot = Ground(Mathf.Cos(a) * r, Mathf.Sin(a) * r);
                    Decor.TreeKind tree = kind == 1 ? Decor.TreeKind.Pine : k % 3 == 2 ? Decor.TreeKind.Columnar : Decor.TreeKind.Broad;
                    Decor.Tree(batch, bark, tree == Decor.TreeKind.Pine ? dark : leaves, foot, 3.5f + R() * 2.5f, tree, 3000 + i * 10 + k);
                }
                for (int k = 0; k < 3 + (kind == 2 ? 6 : 2); k++)
                {
                    float a = R() * Mathf.PI * 2, r = size * (.2f + R() * .6f);
                    Vector3 foot = Ground(Mathf.Cos(a) * r, Mathf.Sin(a) * r);
                    if (k % 2 == 0)
                        batch.Add(PlatformKit.Agave(k % 3), agave, foot, Quaternion.Euler(0, R() * 360, 0), Vector3.one * (.9f + R() * .6f));
                    else
                        Nopal(batch, nopal, tuna, foot, R() * 360, random);
                }
                Decor.Plants(batch, leaves, at, new Vector2(size * 1.2f, size * 1.2f), 14 + (int)(size * 3), 0, .55f, 90 + i,
                    p => PlatformKit.IslandHeight((Quaternion.Inverse(turn) * (p - at)).x, (Quaternion.Inverse(turn) * (p - at)).z, size, seed) + at.y - .02f);
                Decor.Rocks(batch, rock, at, new Vector2(size, size), 4, .45f, 95 + i, .4f,
                    p => PlatformKit.IslandHeight((Quaternion.Inverse(turn) * (p - at)).x, (Quaternion.Inverse(turn) * (p - at)).z, size, seed) + at.y - .1f);
                // Waterfalls pour off the two islands that face the arena.
                if (i == 0 || i == 1)
                {
                    Vector3 toward = new Vector3(-at.x, 0, -at.z).normalized;
                    Vector3 local = Quaternion.Inverse(turn) * toward * size * .9f;
                    Vector3 lip = Ground(local.x, local.z) + Vector3.up * .05f;
                    var fall = Visuals.Mesh("Cascada", PlatformKit.Waterfall($"isla{i}", 1.2f, 22, 1.4f), scenery, lip, Quaternion.LookRotation(toward), Vector3.one, falls, false);
                    fall.receiveShadows = false;
                    StageEffects.Smoke(scenery, new Vector3(lip.x + toward.x * 2.2f, -15.4f, lip.z + toward.z * 2.2f), new Color(.92f, .9f, .95f, .22f), 2, 3, .25f, 6);
                }
            }
            batch.Build(scenery, "Islas");
            // The islands hang over the cloud sea, which takes no shadows, so they skip the shadow pass.
            foreach (Transform child in scenery)
                if (child.name == "Islas" && child.TryGetComponent(out MeshRenderer island))
                    island.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            StageMotion.On(scenery).Add(time => falls.SetTextureOffset("_BaseMap", new Vector2(0, time * .9f)));
            BuildTurbine(scenery, islands[0].at + Quaternion.Euler(0, 0, 0) * new Vector3(1.4f, 0, -1.8f), 7);
        }

        // A nopal: flat oval pads stacked into a little bush, a few red tunas on the top edges.
        private static void Nopal(Decor.Batch batch, Material pads, Material fruit, Vector3 foot, float yaw, System.Random random)
        {
            Mesh pad = MeshKit.Sphere(14, 8);
            Quaternion turn = Quaternion.Euler(0, yaw, 0);
            var stack = new List<(Vector3 at, Quaternion tilt)> { (new Vector3(0, .36f, 0), Quaternion.identity) };
            for (int i = 0; i < 5; i++)
            {
                var (baseAt, baseTilt) = stack[random.Next(stack.Count)];
                float side = random.NextDouble() < .5 ? -1 : 1;
                Quaternion tilt = baseTilt * Quaternion.Euler(0, (float)random.NextDouble() * 60 - 30, side * (25 + (float)random.NextDouble() * 25));
                Vector3 at = baseAt + baseTilt * new Vector3(side * .14f, .32f, 0) + tilt * new Vector3(0, .3f, 0);
                stack.Add((at, tilt));
            }
            foreach (var (at, tilt) in stack)
            {
                batch.Add(pad, pads, foot + turn * at, turn * tilt, new Vector3(.34f, .62f, .07f));
                if (random.NextDouble() < .6)
                    batch.Add(MeshKit.Sphere(8, 6), fruit, foot + turn * (at + tilt * new Vector3(.08f, .32f, 0)), Quaternion.identity, new Vector3(.07f, .09f, .07f), false);
            }
        }

        // A small wind turbine on the biggest island, with a blinking red light on its nacelle.
        private void BuildTurbine(Transform scenery, Vector3 foot, int seed)
        {
            foot.y = -4.5f + PlatformKit.IslandHeight(1.4f, -1.8f, 7, 70) - .05f;
            Material white = Visuals.Surface(Surfaces.PaintedMetal(Hex("EEF0F0"), 46, .12f, .05f), Vector2.one, null, 1, 1);
            Material red = Visuals.Glow(Hex("FF2A1A"), 6);
            const float height = 11;
            Visuals.Mesh("Torre", MeshKit.Cylinder(16, true, .55f), scenery, foot + Vector3.up * height / 2, new Vector3(.6f, height, .6f), white);
            var head = Group("Aerogenerador", scenery);
            head.localPosition = foot + Vector3.up * (height + .2f);
            head.localRotation = Quaternion.Euler(0, 200, 0);
            Visuals.Mesh("Góndola", MeshKit.RoundedBox(new Vector3(.62f, .55f, 1.7f), .2f, 3), head, new Vector3(0, 0, -.35f), Vector3.one, white);
            Renderer beacon = Visuals.Mesh("Baliza", MeshKit.Sphere(10, 8), head, new Vector3(0, .34f, -.9f), Vector3.one * .14f, red, false);
            var rotor = Group("Rotor", head);
            rotor.localPosition = new Vector3(0, 0, .55f);
            Visuals.Mesh("Buje", MeshKit.Lathe("buje", MeshKit.SmoothProfile(new[] { new Vector2(0, .26f), new Vector2(.3f, .24f), new Vector2(.62f, .001f) }), 16),
                rotor, Vector3.zero, Quaternion.Euler(90, 0, 0), Vector3.one, white);
            Mesh blade = PlatformKit.Blade("aerogenerador", .25f, 5.2f, .55f, .16f, 16, 3, .07f);
            for (int k = 0; k < 3; k++)
                Visuals.Mesh("Pala", blade, rotor, Vector3.zero, Quaternion.Euler(0, 0, k * 120), Vector3.one, white);
            StageMotion.On(scenery).Add(time =>
            {
                rotor.localRotation = Quaternion.Euler(0, 0, -time * 55);
                beacon.enabled = Mathf.Repeat(time, 1.6f) < .2f;
            });
        }

        // Hot-air balloons like the ones over Teotihuacan at dawn: gored envelopes in Mexican colors, wicker baskets
        // with a couple of passengers, burner frames that fire now and then.
        private void BuildBalloons(Transform scenery)
        {
            (Color a, Color b, Color band, Color trim, int style)[] looks =
            {
                (Hex("D81E6A"), Hex("F2B53A"), Hex("15A7AA"), Hex("2A2A3A"), 0), (Hex("15A0A4"), Hex("F0EEE6"), Hex("E2482E"), Hex("1E3A6E"), 2),
                (Hex("EC7A26"), Hex("7A2E8E"), Hex("F2B53A"), Hex("2A2A3A"), 1), (Hex("1E8A47"), Hex("F0EEE6"), Hex("D3313A"), Hex("1E1E26"), 0),
                (Hex("2A49C8"), Hex("F2B53A"), Hex("D81E6A"), Hex("F0EEE6"), 2)
            };
            Vector3[] places = { new(-24, -6, 46), new(31, -2, 60), new(-50, 3, 84), new(17, -10, 33), new(57, 5, 98) };
            Material wicker = Visuals.Surface(PlatformKit.Wicker(), new Vector2(2, 1), null, 1, 1.3f);
            Material leather = Visuals.Paint(Hex("5A3A26"), .35f);
            Material steel = Visuals.Surface(Surfaces.Steel(Hex("B8BEC6"), 47, .2f), Vector2.one);
            Material cable = Visuals.Paint(Hex("2A2624"), .3f);
            Material skirt = Visuals.Paint(Hex("2E2A2C"), .25f);
            Material flame = Visuals.Glow(Hex("FFB050"), 7, Hex("FFD27A"));
            Material[] jackets = { Visuals.Paint(Hex("D8323A"), .3f), Visuals.Paint(Hex("2A49C8"), .3f), Visuals.Paint(Hex("F2B32E"), .3f), Visuals.Paint(Hex("1E8A47"), .3f) };
            Material skin = Visuals.Paint(Hex("B57A52"), .35f), hat = Visuals.Paint(Hex("D9C9A0"), .3f);
            var balloons = new List<(Transform host, Vector3 home, float phase, Transform fire)>();
            for (int i = 0; i < places.Length; i++)
            {
                var look = looks[i];
                var host = Group("Globo", scenery);
                host.localPosition = places[i];
                host.localRotation = Quaternion.Euler(0, i * 53, 0);
                float height = 13 + (i % 2) * 2.5f, width = height * .88f;
                var batch = new Decor.Batch();
                Material fabric = Visuals.Textured(PlatformKit.Envelope($"{i}", look.a, look.b, look.band, look.trim, 16, look.style), Color.white, .4f);
                batch.Add(PlatformKit.Balloon(16), fabric, Vector3.zero, Quaternion.identity, new Vector3(width, height, width), false);
                float mouth = .17f * width;
                batch.Add(MeshKit.Lathe($"faldon-{mouth:F2}", new[] { new Vector2(-1.3f, mouth * .82f), new Vector2(-.6f, mouth * .9f), new Vector2(0, mouth), new Vector2(.02f, mouth * .98f) }, 20),
                    skirt, Vector3.zero, Quaternion.identity, Vector3.one, false);
                // Cables from the mouth down to the burner frame and the basket corners.
                const float frameY = -2.9f, basketY = -4.1f;
                for (int k = 0; k < 8; k++)
                {
                    float a = k * Mathf.PI / 4 + Mathf.PI / 8;
                    var top = new Vector3(Mathf.Cos(a) * mouth, -.05f, Mathf.Sin(a) * mouth);
                    var corner = new Vector3(Mathf.Sign(Mathf.Cos(a)) * .58f, frameY, Mathf.Sign(Mathf.Sin(a)) * .52f);
                    batch.Add(MeshKit.Tube($"cable-globo-{k}-{mouth:F1}", new[] { top, corner }, .025f, 4), cable, Vector3.zero, Quaternion.identity, Vector3.one, false);
                }
                for (int k = 0; k < 4; k++)
                {
                    var corner = new Vector3((k % 2 == 0 ? -1 : 1) * .58f, frameY, (k < 2 ? -1 : 1) * .52f);
                    batch.Add(MeshKit.Cylinder(6), steel, (corner + new Vector3(corner.x, basketY + .55f, corner.z)) * .5f, Quaternion.identity, new Vector3(.03f, frameY - basketY - .5f, .03f), false);
                }
                // Burner frame with twin coils.
                batch.Add(MeshKit.RoundedBox(new Vector3(1.2f, .05f, 1.08f), .02f, 1), steel, new Vector3(0, frameY, 0), Quaternion.identity, Vector3.one, false);
                for (int s = -1; s <= 1; s += 2)
                    batch.Add(MeshKit.Torus(.14f, .035f, 16, 6), steel, new Vector3(s * .17f, frameY + .12f, 0), Quaternion.identity, Vector3.one, false);
                // Wicker basket with a leather rim, and two passengers watching the fight.
                batch.Add(MeshKit.RoundedBox(new Vector3(1.24f, 1, 1.12f), .08f, 2), wicker, new Vector3(0, basketY, 0), Quaternion.identity, Vector3.one, false);
                batch.Add(MeshKit.RoundedBox(new Vector3(1.3f, .09f, 1.18f), .04f, 2), leather, new Vector3(0, basketY + .5f, 0), Quaternion.identity, Vector3.one, false);
                for (int p = 0; p < 2; p++)
                {
                    var at = new Vector3(p == 0 ? -.28f : .3f, basketY + .5f, p == 0 ? -.2f : .15f);
                    batch.Add(MeshKit.Capsule(.13f, .25f, 8, 3), jackets[(i + p) % jackets.Length], at + Vector3.up * .08f, Quaternion.identity, Vector3.one, false);
                    batch.Add(MeshKit.Sphere(10, 8), skin, at + Vector3.up * .42f, Quaternion.identity, Vector3.one * .19f, false);
                    if ((i + p) % 2 == 0)
                        batch.Add(MeshKit.Cylinder(12, true, .3f), hat, at + Vector3.up * .52f, Quaternion.identity, new Vector3(.34f, .08f, .34f), false);
                }
                batch.Build(host, "Globo");
                // The burner flame, which flares every few seconds.
                var fire = Group("Llama", host);
                fire.localPosition = new Vector3(0, frameY + .2f, 0);
                Visuals.Mesh("Llama", MeshKit.Lathe("llama-globo", MeshKit.SmoothProfile(new[] { new Vector2(0, .12f), new Vector2(.4f, .16f), new Vector2(1, .001f) }), 10),
                    fire, Vector3.zero, Vector3.one, flame, false);
                balloons.Add((host, places[i], i * 1.7f, fire));
            }
            StageMotion.On(scenery).Add(time =>
            {
                foreach (var (host, home, phase, fire) in balloons)
                {
                    host.localPosition = home + new Vector3(Mathf.Sin(time * .03f + phase) * 6, Mathf.Sin(time * .2f + phase) * .8f, Mathf.Cos(time * .025f + phase) * 4);
                    float burn = Mathf.Repeat(time * .23f + phase, 1);
                    float size = burn < .12f ? 1.2f + Mathf.PerlinNoise(time * 14, phase) * .6f : .35f + Mathf.PerlinNoise(time * 9, phase) * .15f;
                    fire.localScale = new Vector3(size * .9f, size * 1.6f, size * .9f);
                }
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
            const float edge = .25f, nose = .11f;
            rotors.Clear();
            var batch = new Decor.Batch();

            // Poured rubber court inside a hazard band and a machined steel nosing, all flush with the collider top.
            Material court = Visuals.Surface(PlatformKit.Court(size - edge * 2, Hex("3A8E9A"), Hex("EEF0EA"), Hex("FFB42E")), Vector2.one, null, 1, 1.2f);
            Visuals.Mesh("Cancha", MeshKit.Grid(size - edge * 2, size - edge * 2, 1), t, Vector3.zero, Vector3.one, court, false);
            Material hazard = Visuals.Surface(PlatformKit.Hazard(), new Vector2(size, edge - nose), null, 1, 1);
            Material steel = Visuals.Surface(Surfaces.Steel(Hex("A8B0BC"), 42, .25f), Vector2.one);
            Material body = Visuals.Surface(Surfaces.PaintedMetal(Hex("23293A"), 41, .3f, .15f, 0, 2, 512), Vector2.one, null, 1, 1);
            Material panels = Visuals.Surface(PlatformKit.SidePanels(.66f), Vector2.one, null, 1, 1.1f);
            Material led = Visuals.Glow(Hex("6FF3FF"), 3.5f);
            Material bolt = Visuals.Surface(Surfaces.Steel(Hex("7E8794"), 48, .35f), Vector2.one);
            for (int side = 0; side < 4; side++)
            {
                Quaternion turn = Quaternion.Euler(0, side * 90, 0);
                bool full = side % 2 == 0;
                float band = edge - nose;
                batch.Add(MeshKit.RoundedBox(new Vector3(size - nose * 2 - (full ? 0 : band * 2), .04f, band), .008f, 1), hazard,
                    turn * new Vector3(0, -.02f, halfSize - nose - band / 2), turn, Vector3.one);
                batch.Add(MeshKit.RoundedBox(new Vector3(size - (full ? 0 : nose * 2), .16f, nose), .03f, 3, 1.5f), steel,
                    turn * new Vector3(0, -.08f, halfSize - nose / 2), turn, Vector3.one);
                // Countersunk bolts along the nosing.
                for (float x = -halfSize + .3f; x <= halfSize - .3f; x += .5f)
                    batch.Add(MeshKit.Cylinder(10), bolt, turn * new Vector3(x, .001f, halfSize - nose / 2), turn, new Vector3(.035f, .004f, .035f), false);
                // Navy side panels with an LED strip under the nosing and a steel lip at the bottom.
                batch.Add(SideBand(size), panels, turn * new Vector3(0, 0, halfSize + .004f), turn, Vector3.one);
                batch.Add(MeshKit.RoundedBox(new Vector3(size - .02f, .024f, .02f), .008f, 1), led, turn * new Vector3(0, -.185f, halfSize + .006f), turn, Vector3.one, false);
                batch.Add(MeshKit.RoundedBox(new Vector3(size + .02f, .06f, .05f), .015f, 2, 1.5f), steel, turn * new Vector3(0, -.89f, halfSize - .015f), turn, Vector3.one);
            }
            batch.Add(MeshKit.RoundedBox(new Vector3(size - .03f, .91f, size - .03f), .04f, 2, 2), body, new Vector3(0, -.465f, 0), Quaternion.identity, Vector3.one);

            // Underside: a ribbed keel, a glowing core and four ducted thrusters with spinning rotors and light shafts.
            batch.Add(MeshKit.Lathe("quilla", new[] { new Vector2(-3.2f, 0), new Vector2(-3.1f, .5f), new Vector2(-1.2f, .62f), new Vector2(0, 1), new Vector2(.001f, 1) }, 4),
                body, new Vector3(0, -.92f, 0), Quaternion.Euler(0, 45, 0), new Vector3(halfSize * 1.2f, 1, halfSize * 1.2f));
            Material core = Visuals.Glow(Hex("6FF3FF"), 5);
            batch.Add(MeshKit.Torus(.55f, .09f, 32, 10), core, new Vector3(0, -4.2f, 0), Quaternion.identity, Vector3.one, false);
            batch.Add(MeshKit.Sphere(20, 12), steel, new Vector3(0, -4.22f, 0), Quaternion.identity, new Vector3(.9f, .35f, .9f));
            StageEffects.Shaft(t, new Vector3(0, -4.35f, 0), new Vector3(0, -12, 0), 1.1f, Hex("8FF6FF"), .12f, .3f, 1);
            Material shroud = Visuals.Surface(Surfaces.PaintedMetal(Hex("E8EEF5"), 43, .3f, .15f), Vector2.one);
            Material wire = Visuals.Paint(Hex("1E2228"), .45f, .6f);
            Material glow = Visuals.Glow(Hex("6FF3FF"), 6);
            Mesh duct = PlatformKit.Duct("propulsor", .56f, .55f, .09f);
            Mesh rotor = Rotor("propulsor", 7, PlatformKit.Blade("propulsor", .12f, .46f, .16f, .1f, 40, 18, .025f));
            for (int x = -1; x <= 1; x += 2)
                for (int z = -1; z <= 1; z += 2)
                {
                    var c = new Vector3(x * (halfSize - .95f), -1.55f, z * (halfSize - .95f));
                    batch.Add(duct, shroud, c, Quaternion.identity, Vector3.one);
                    batch.Add(MeshKit.Torus(.6f, .035f, 32, 6), bolt, c + Vector3.up * .3f, Quaternion.identity, Vector3.one);
                    for (int s = -1; s <= 1; s += 2)
                        batch.Add(MeshKit.RoundedBox(new Vector3(.1f, .7f, .14f), .03f, 2), body, c + new Vector3(s * .62f, .62f, 0), Quaternion.Euler(0, 0, -s * 8), Vector3.one);
                    // Stator vanes, hub, the guard grille and the glowing exhaust.
                    for (int v = 0; v < 4; v++)
                        batch.Add(MeshKit.RoundedBox(new Vector3(.94f, .03f, .05f), .01f, 1), wire, c + Vector3.up * .06f, Quaternion.Euler(0, v * 45, 0), Vector3.one);
                    batch.Add(MeshKit.Lathe("buje-propulsor", MeshKit.SmoothProfile(new[] { new Vector2(0, .001f), new Vector2(.08f, .1f), new Vector2(.4f, .12f), new Vector2(.5f, .001f) }), 14),
                        shroud, c + Vector3.down * .02f, Quaternion.identity, Vector3.one);
                    foreach (float ring in new[] { .2f, .36f, .5f })
                        batch.Add(MeshKit.Torus(ring, .012f, 28, 4), wire, c + Vector3.down * .01f, Quaternion.identity, Vector3.one, false);
                    batch.Add(MeshKit.Cylinder(28), glow, c + Vector3.up * .18f, Quaternion.identity, new Vector3(1.02f, .01f, 1.02f), false);
                    var spin = Group("Rotor", t);
                    spin.localPosition = c + Vector3.up * .3f;
                    Visuals.Mesh("Aspas", rotor, spin, Vector3.zero, Vector3.one, shroud);
                    rotors.Add(spin);
                    StageEffects.Shaft(t, c + Vector3.down * .05f, c + Vector3.down * 7, .62f, Hex("8FF6FF"), .14f, .3f, 1);
                    Light(t, "Luz de turbina", c + Vector3.down * .9f, Hex("7FEFFF"), 2.2f, 6);
                }

            // Corner pylons stand off the deck on brackets, outside the play area, with ring lamps and beacons.
            Material lamp = Visuals.Glow(Hex("FFE6A8"), 5);
            Material beacon = Visuals.Glow(Hex("FF5A3A"), 4);
            for (int x = -1; x <= 1; x += 2)
                for (int z = -1; z <= 1; z += 2)
                {
                    var post = new Vector3(x * (halfSize + .25f), 0, z * (halfSize + .25f));
                    batch.Add(MeshKit.RoundedBox(new Vector3(.5f, .14f, .5f), .03f, 2), body, new Vector3(x * (halfSize + .12f), -.35f, z * (halfSize + .12f)), Quaternion.identity, Vector3.one);
                    batch.Add(MeshKit.Cylinder(16, true, .7f), steel, post + Vector3.up * .3f, Quaternion.identity, new Vector3(.12f, 1.4f, .12f));
                    batch.Add(MeshKit.Torus(.1f, .03f, 20, 8), lamp, post + Vector3.up * 1.05f, Quaternion.identity, Vector3.one, false);
                    batch.Add(MeshKit.Cylinder(16), steel, post + Vector3.up * 1.12f, Quaternion.identity, new Vector3(.24f, .05f, .24f));
                    batch.Add(MeshKit.Sphere(12, 8), beacon, post + Vector3.up * 1.2f, Quaternion.identity, Vector3.one * .08f, false);
                }
            batch.Build(t, "Cubierta");
        }

        // The panel band on one side: a flat strip facing +Z from just under the nosing to the bottom lip.
        private static Mesh SideBand(float size) => MeshKit.Sheet($"banda-{size:F2}", 8, 1,
            (u, v) => new Vector3((u - .5f) * size, -.86f + v * .66f, 0), (u, v) => new Vector2(u * size / 4, v), true);

        // Blades arranged around Y and combined into one mesh: each blade's span goes out along the radius and its chord
        // lies in the plane of rotation, pitched by the blade's twist.
        private static Mesh Rotor(string key, int count, Mesh blade)
        {
            var parts = new List<MeshKit.Part>();
            for (int i = 0; i < count; i++)
                parts.Add(new MeshKit.Part(blade, Matrix4x4.TRS(Vector3.zero, Quaternion.Euler(0, i * 360f / count, 0) * Quaternion.LookRotation(Vector3.up, Vector3.right), Vector3.one)));
            return MeshKit.Combine(parts, $"rotor-{key}");
        }

        // An industrial axial fan: white shroud with an orange band, black wire guards front and back, five twisted
        // blades and a spinner, the motor behind on a yoke and a bolted base plate with its power cable.
        private void BuildFan()
        {
            Material shell = Visuals.Surface(Surfaces.PaintedMetal(Hex("E6E9EC"), 43, .06f, .04f, 0, 1.5f, 256), Vector2.one);
            Material orange = Visuals.Surface(Surfaces.PaintedMetal(Hex("EE7424"), 44, .35f, .1f), Vector2.one);
            Material wire = Visuals.Paint(Hex("1E2228"), .45f, .6f);
            Material metal = Visuals.Surface(Surfaces.Steel(Hex("9AA2AE"), 45, .2f), Vector2.one);
            Material dark = Visuals.Paint(Hex("2A2E36"), .4f, .3f);
            Material rubber = Visuals.Paint(Hex("17181B"), .25f);
            Material hazard = Visuals.Surface(PlatformKit.Hazard(), new Vector2(1.1f, .5f), null, 1, 1);
            Vector3 hub = new(0, .62f, -1.62f);
            Quaternion along = Quaternion.Euler(90, 0, 0);
            Visuals.Mesh("Carcasa", PlatformKit.Duct("ventilador", .74f, .5f, .1f), fan, hub + Vector3.back * .25f, along, Vector3.one, shell);
            Visuals.Mesh("Franja", MeshKit.Torus(.75f, .028f, 40, 6), fan, hub, along, Vector3.one, orange);
            // Guards: concentric rings and radial spokes in front, a lighter grille behind.
            foreach (float ring in new[] { .17f, .33f, .49f, .66f })
                Visuals.Mesh("Rejilla", MeshKit.Torus(ring, .011f, 40, 4), fan, hub + Vector3.forward * .27f, along, Vector3.one, wire, false);
            for (int k = 0; k < 16; k++)
            {
                Quaternion spoke = Quaternion.Euler(0, 0, k * 22.5f);
                Visuals.Mesh("Radio", MeshKit.Cylinder(5), fan, hub + Vector3.forward * .275f + spoke * new Vector3(0, .41f, 0), spoke, new Vector3(.016f, .52f, .016f), wire, false);
            }
            Visuals.Mesh("Emblema", MeshKit.Cylinder(24), fan, hub + Vector3.forward * .29f, along, new Vector3(.24f, .03f, .24f), orange);
            foreach (float ring in new[] { .3f, .55f })
                Visuals.Mesh("Rejilla", MeshKit.Torus(ring, .011f, 40, 4), fan, hub + Vector3.back * .27f, along, Vector3.one, wire, false);
            // Motor housing with cooling fins behind the hub.
            Visuals.Mesh("Motor", MeshKit.Lathe("motor-ventilador", new[] { new Vector2(0, .001f), new Vector2(.02f, .19f), new Vector2(.36f, .2f), new Vector2(.4f, .14f), new Vector2(.42f, .001f) }, 20),
                fan, hub + Vector3.back * .3f, Quaternion.Euler(-90, 0, 0), Vector3.one, dark);
            for (int k = 0; k < 4; k++)
                Visuals.Mesh("Aleta", MeshKit.Torus(.205f, .012f, 20, 4), fan, hub + Vector3.back * (.38f + k * .07f), along, Vector3.one, dark, false);
            // Rotating blades and spinner (Step turns this transform about its Z axis).
            blades = new GameObject("Aspas").transform;
            blades.SetParent(fan, false);
            blades.localPosition = hub + Vector3.forward * .03f;
            Mesh blade = PlatformKit.Blade("ventilador", .1f, .62f, .22f, .14f, 36, 14, .03f);
            for (int i = 0; i < 5; i++)
                Visuals.Mesh("Aspa", blade, blades, Vector3.zero, Quaternion.Euler(0, 0, i * 72), Vector3.one, metal);
            Visuals.Mesh("Cono", MeshKit.Lathe("cono-ventilador", MeshKit.SmoothProfile(new[] { new Vector2(0, .14f), new Vector2(.08f, .13f), new Vector2(.18f, .001f) }), 16),
                blades, Vector3.zero, along, Vector3.one, shell);
            // Yoke, pivots and the bolted base plate with rubber feet.
            for (int s = -1; s <= 1; s += 2)
            {
                Visuals.Mesh("Brazo", MeshKit.RoundedBox(new Vector3(.07f, .6f, .12f), .02f, 2), fan, new Vector3(s * .85f, .38f, hub.z), Vector3.one, shell);
                Visuals.Mesh("Pivote", MeshKit.Cylinder(16), fan, new Vector3(s * .8f, .62f, hub.z), Quaternion.Euler(0, 0, 90), new Vector3(.17f, .08f, .17f), dark);
            }
            Visuals.Mesh("Travesaño", MeshKit.RoundedBox(new Vector3(1.78f, .06f, .1f), .02f, 2), fan, new Vector3(0, .11f, hub.z), Vector3.one, shell);
            Visuals.Mesh("Base", MeshKit.RoundedBox(new Vector3(1.0f, .05f, .62f), .015f, 2), fan, new Vector3(0, .055f, hub.z - .02f), Vector3.one, hazard);
            for (int x = -1; x <= 1; x += 2)
                for (int z = -1; z <= 1; z += 2)
                    Visuals.Mesh("Pata", MeshKit.Cylinder(12), fan, new Vector3(x * .44f, .016f, hub.z - .02f + z * .25f), new Vector3(.08f, .032f, .08f), rubber, false);
            // The power cable drops behind the motor and runs to a floor socket beside the base, inside the fan's own
            // footprint: the fan stands near the edge, so a longer run hung off the deck in mid-air.
            Visuals.Mesh("Cable", MeshKit.Tube("cable-ventilador-toma", new[]
            {
                new Vector3(0, .48f, hub.z - .58f), new Vector3(0, .26f, hub.z - .74f), new Vector3(.08f, .03f, hub.z - .8f), new Vector3(.5f, .02f, hub.z - .76f),
                new Vector3(.9f, .02f, hub.z - .48f)
            }, .022f, 6), fan, Vector3.zero, Vector3.one, rubber, false);
            Visuals.Mesh("Toma", MeshKit.RoundedBox(new Vector3(.16f, .03f, .12f), .01f, 1), fan, new Vector3(.98f, .015f, hub.z - .38f), Vector3.one, metal, false);
            // Chevrons on the floor show the wind's lane.
            Material lane = Visuals.Glow(Hex("7FEFFF"), .9f, Hex("2C8C9C"));
            for (int i = 0; i < 3; i++)
                for (int side = -1; side <= 1; side += 2)
                    Visuals.Mesh("Flecha", MeshKit.RoundedBox(new Vector3(.08f, .012f, .5f), .005f), fan,
                        new Vector3(side * .18f, .012f, -.8f + i * .8f), Quaternion.Euler(0, side * -35, 0), Vector3.one, lane, false);
            wind = Effects.Wind(fan, new Vector3(0, .62f, -1.4f));
        }
    }
}
