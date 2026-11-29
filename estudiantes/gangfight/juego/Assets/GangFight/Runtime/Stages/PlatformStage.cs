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
            SkyTop = Visuals.Hex("3A68B5"), SkyHorizon = Visuals.Hex("FFB98F"), SkyBottom = Visuals.Hex("F6D6E6"),
            SunColor = Visuals.Hex("FFE0B5"), SunDirection = new Vector3(-.55f, .42f, .72f), SunIntensity = 1.9f,
            CloudColor = Visuals.Hex("FFE6E0"), Clouds = .55f,
            AmbientSky = Visuals.Hex("9DB5E8"), AmbientEquator = Visuals.Hex("E6B7A6"), AmbientGround = Visuals.Hex("8E7898"),
            FogColor = Visuals.Hex("F3C7C0"), FogDensity = .0085f, Exposure = .15f, Bloom = .5f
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
            Transform scenery = new GameObject("Paisaje").transform;
            scenery.SetParent(root, false);

            // Sea of clouds far below.
            Material cloud = Visuals.Paint(Visuals.Hex("FFF1F2"), .05f);
            Material cloudShade = Visuals.Paint(Visuals.Hex("F2D3E2"), .05f);
            var random = new System.Random(5);
            for (int i = 0; i < 70; i++)
            {
                float angle = (float)random.NextDouble() * Mathf.PI * 2;
                float distance = 9 + (float)random.NextDouble() * 60;
                float size = 6 + (float)random.NextDouble() * 12;
                var position = new Vector3(Mathf.Sin(angle) * distance, -14 - (float)random.NextDouble() * 6, Mathf.Cos(angle) * distance);
                Visuals.Mesh("Nube", MeshKit.Sphere(24, 14), scenery, position,
                    new Vector3(size * 1.6f, size * .45f, size), i % 3 == 0 ? cloudShade : cloud, false);
            }
            // Distant floating islands give the horizon some depth.
            Material rock = Visuals.Paint(Visuals.Hex("8D6E8E"), .1f);
            Material grass = Visuals.Paint(Visuals.Hex("7FC79A"), .15f);
            for (int i = 0; i < 6; i++)
            {
                float angle = .5f + i * 1.05f;
                var position = new Vector3(Mathf.Sin(angle) * 48, -4 + (i % 3) * 3, Mathf.Cos(angle) * 48 + 12);
                float size = 4 + i % 3 * 2;
                Visuals.Mesh("Isla", MeshKit.Lathe("isla", MeshKit.SmoothProfile(new[]
                {
                    new Vector2(-1.4f, 0), new Vector2(-1, .35f), new Vector2(-.4f, .8f), new Vector2(0, 1), new Vector2(.08f, .95f), new Vector2(.1f, 0)
                }), 18), scenery, position, new Vector3(size, size, size), rock, false);
                Visuals.Mesh("Pasto", MeshKit.Cylinder(18), scenery, position + Vector3.up * size * .1f,
                    new Vector3(size * 2.05f, size * .12f, size * 2.05f), grass, false);
            }

            BuildFan();
            if (block)
            {
                Transform crate = Smoothing.Follow(block, arena.VisualRoot, "Caja");
                Material wood = Visuals.Textured(TextureKit.Wood(Visuals.Hex("D9A066"), Visuals.Hex("8A5A32")), Color.white, .25f);
                Material band = Visuals.Paint(Visuals.Hex("3B3F4F"), .5f, .6f);
                Visuals.Mesh("Caja", MeshKit.RoundedBox(BlockSize, .05f), crate, Vector3.zero, Vector3.one, wood);
                for (int i = -1; i <= 1; i += 2)
                    Visuals.Mesh("Fleje", MeshKit.RoundedBox(new Vector3(BlockSize.x + .02f, .07f, BlockSize.z + .02f), .02f), crate,
                        new Vector3(0, i * .36f, 0), Vector3.one, band);
            }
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

            Material rim = Visuals.Paint(Visuals.Hex("2B3954"), .45f, .2f);
            Material steel = Visuals.Paint(Visuals.Hex("596A85"), .55f, .65f);
            Material court = Visuals.Textured(TextureKit.Court(Visuals.Hex("2C8C9C"), Visuals.Hex("F4F1E6"), Visuals.Hex("FFC845")),
                Color.white, .38f);
            Material hazard = Visuals.Textured(TextureKit.Stripes(Visuals.Hex("FFC23C"), Visuals.Hex("1C1F2B"), 10), Color.white, .4f,
                0, new Vector2(size / 1.2f, 1));

            Visuals.Mesh("Base", MeshKit.RoundedBox(new Vector3(size, .92f, size), .14f), t, Vector3.down * .46f, Vector3.one, rim);
            Visuals.Mesh("Cancha", MeshKit.RoundedBox(new Vector3(size - .5f, .06f, size - .5f), .03f), t,
                new Vector3(0, -.025f, 0), Vector3.one, court);
            for (int side = 0; side < 4; side++)
            {
                Quaternion turn = Quaternion.Euler(0, side * 90, 0);
                Visuals.Mesh("Franja", MeshKit.RoundedBox(new Vector3(size - .08f, .05f, .2f), .02f), t,
                    turn * new Vector3(0, -.02f, halfSize - .13f), turn, Vector3.one, hazard);
            }

            // Underside frame and hover thrusters.
            Visuals.Mesh("Quilla", MeshKit.Lathe("quilla", new[]
            {
                new Vector2(-3.2f, 0), new Vector2(-3.1f, .5f), new Vector2(-1.2f, .62f), new Vector2(0, 1), new Vector2(.001f, 1)
            }, 4), t, new Vector3(0, -.92f, 0), Quaternion.Euler(0, 45, 0), new Vector3(halfSize * 1.2f, 1, halfSize * 1.2f), steel);
            Material thrusterGlow = Visuals.Glow(Visuals.Hex("6FF3FF"), 5);
            for (int x = -1; x <= 1; x += 2)
                for (int z = -1; z <= 1; z += 2)
                {
                    var corner = new Vector3(x * (halfSize - .9f), -1.05f, z * (halfSize - .9f));
                    Visuals.Mesh("Turbina", MeshKit.Cylinder(28, true, .8f), t, corner, new Vector3(1.1f, .5f, 1.1f), steel);
                    Visuals.Mesh("Llama", MeshKit.Cylinder(28), t, corner + Vector3.down * .27f, new Vector3(.8f, .06f, .8f), thrusterGlow, false);
                    Light(t, "Luz de turbina", corner + Vector3.down * .9f, Visuals.Hex("7FEFFF"), 2.2f, 6);
                }

            // Corner light posts hang outside the play area so they never look like obstacles.
            Material lamp = Visuals.Glow(Visuals.Hex("FFE6A8"), 4);
            for (int x = -1; x <= 1; x += 2)
                for (int z = -1; z <= 1; z += 2)
                {
                    var post = new Vector3(x * (halfSize + .25f), 0, z * (halfSize + .25f));
                    Visuals.Mesh("Poste", MeshKit.Cylinder(16), t, post + Vector3.up * .35f, new Vector3(.12f, 1.6f, .12f), steel);
                    Visuals.Mesh("Foco", MeshKit.Sphere(16, 10), t, post + Vector3.up * 1.2f, Vector3.one * .26f, lamp, false);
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
