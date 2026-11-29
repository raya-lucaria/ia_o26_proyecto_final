using System.Collections.Generic;
using UnityEngine;

namespace GangFight
{
    // A Mexico City rooftop at sunset: low parapets, a stairwell to climb, water tanks, an antenna mast and a
    // plank across the alley to a lower roof.
    internal sealed class RooftopStage : Stage
    {
        private const float Width = 13, Depth = 10, Parapet = .45f;
        private readonly List<(Transform cloth, float phase)> clothes = new();
        private readonly List<Renderer> beacons = new();
        private const float GustPeriod = 13, GustWarning = 1.4f, GustLength = 2.6f, GustStrength = 7.5f;
        private ParticleSystem gustStreaks;

        // Seconds into the gust cycle; the first gust comes after a calm opening.
        private float GustClock => clock < 8 ? -1 : Mathf.Repeat(clock - 8, GustPeriod);
        private bool Warning => GustClock >= 0 && GustClock < GustWarning;
        private bool Blowing => GustClock >= GustWarning && GustClock < GustWarning + GustLength;
        // Gusts come off the street and push toward the alley, alternating sides.
        private Vector3 GustDirection => Mathf.Repeat(Mathf.Floor((clock - 8) / GustPeriod), 2) < 1 ? Vector3.right : Vector3.back;

        public override string Id => "azotea";
        public override float KillHeight => -6;
        public override float HalfSize => 6;
        public override Vector3 CameraDirection => new Vector3(.12f, .6f, -1).normalized;

        public override Ambience Ambience => new()
        {
            SkyTop = Visuals.Hex("2A3A82"), SkyHorizon = Visuals.Hex("FF9E5E"), SkyBottom = Visuals.Hex("5A3A4E"),
            SunColor = Visuals.Hex("FFB06A"), SunDirection = new Vector3(-.62f, .15f, .77f), SunIntensity = 2.1f, SunSize = .035f, HorizonGlow = 1.4f,
            Clouds = .6f, CloudColor = Visuals.Hex("FFB89A"), CloudShade = Visuals.Hex("7A5A86"), CloudScale = 1.2f,
            AmbientSky = Visuals.Hex("7480C8"), AmbientEquator = Visuals.Hex("D89482"), AmbientGround = Visuals.Hex("4A3550"),
            AmbientIntensity = .95f, Bounce = Visuals.Hex("A06A50"),
            FogColor = Visuals.Hex("D69A84"), FogDensity = .0068f, Reflections = 1, ProbeOffset = new Vector3(0, 1.4f, 0),
            Exposure = .1f, Bloom = .7f, Saturation = 4, Contrast = 16, Temperature = 3, LensDirt = .3f, Flares = .45f, Grain = .1f,
            ShadowTone = Visuals.Hex("5A5AA8"), HighlightTone = Visuals.Hex("FFB070"), ToneBalance = 10
        };

        public override void Build()
        {
            Solid(root, "Techo", new Vector3(0, -.25f, 0), new Vector3(Width, .5f, Depth));
            // Parapets, with an opening toward the plank on +X.
            Solid(root, "Pretil", new Vector3(0, Parapet / 2, Depth / 2 - .125f), new Vector3(Width, Parapet, .25f));
            Solid(root, "Pretil", new Vector3(0, Parapet / 2, -Depth / 2 + .125f), new Vector3(Width, Parapet, .25f));
            Solid(root, "Pretil", new Vector3(-Width / 2 + .125f, Parapet / 2, 0), new Vector3(.25f, Parapet, Depth));
            float gap = .85f;
            float segment = Depth / 2 - gap;
            Solid(root, "Pretil", new Vector3(Width / 2 - .125f, Parapet / 2, gap + segment / 2), new Vector3(.25f, Parapet, segment));
            Solid(root, "Pretil", new Vector3(Width / 2 - .125f, Parapet / 2, -gap - segment / 2), new Vector3(.25f, Parapet, segment));

            // Stairwell box to climb, with a billboard frame you can hang from.
            Solid(root, "Cubo de escalera", new Vector3(-4.3f, 1.15f, 2.9f), new Vector3(2.8f, 2.3f, 2.6f));
            Solid(root, "Letrero", new Vector3(-4.3f, 3.45f, 3.6f), new Vector3(3.2f, .9f, .12f), layer: 0);

            // Water tank stand.
            Solid(root, "Base de tinacos", new Vector3(4.4f, 1f, 3.3f), new Vector3(2.6f, .12f, 1.4f));
            for (int i = 0; i < 2; i++)
            {
                var tank = new GameObject("Tinaco");
                tank.transform.SetParent(root, false);
                tank.transform.localPosition = new Vector3(3.75f + i * 1.3f, 1.64f, 3.3f);
                tank.layer = Arena.FloorLayer;
                var capsule = tank.AddComponent<CapsuleCollider>();
                capsule.radius = .56f;
                capsule.height = 1.18f;
            }
            Solid(root, "Pata", new Vector3(3.25f, .47f, 2.75f), new Vector3(.12f, .94f, .12f), layer: 0);
            Solid(root, "Pata", new Vector3(5.55f, .47f, 2.75f), new Vector3(.12f, .94f, .12f), layer: 0);

            // Antenna mast with crossbars to grab.
            Solid(root, "Antena", new Vector3(5.5f, 2.25f, -3.9f), new Vector3(.12f, 4.5f, .12f), layer: 0);
            foreach (float height in new[] { 2.1f, 3.1f, 4f })
                Solid(root, "Travesaño", new Vector3(5.5f, height, -3.9f), new Vector3(1.3f, .08f, .08f), layer: 0);
            Solid(root, "Clima", new Vector3(-1.6f, .38f, -4.3f), new Vector3(1.1f, .76f, .7f));

            // Lower roof across the alley and the plank that bridges it.
            Solid(root, "Techo bajo", new Vector3(11.7f, -1.45f, 0), new Vector3(6, .5f, 6));
            Solid(root, "Pretil bajo", new Vector3(14.58f, -1, 0), new Vector3(.25f, .4f, 6));
            Solid(root, "Pretil bajo", new Vector3(11.7f, -1, 2.88f), new Vector3(6, .4f, .25f));
            Solid(root, "Pretil bajo", new Vector3(11.7f, -1, -2.88f), new Vector3(6, .4f, .25f));
            float slope = Mathf.Atan2(1.2f, 2.2f) * Mathf.Rad2Deg;
            Solid(root, "Tablón", new Vector3(7.6f, -.55f, 0), new Vector3(3.2f, .1f, .56f), Quaternion.Euler(0, 0, -slope));

            Material drum = Visuals.Enabled ? Visuals.Surface(Surfaces.PaintedMetal(Visuals.Hex("2E6FD8"), 25, .15f, .12f), new Vector2(1, 1)) : null;
            Material lid = Visuals.Enabled ? Visuals.Surface(Surfaces.PaintedMetal(Visuals.Hex("1B3E8A"), 26, .2f, .2f), new Vector2(1, 1)) : null;
            for (int i = 0; i < 2; i++)
                Drum(new Vector3(-1.5f + i * .9f, .42f, 1.6f + i * .4f), drum, lid);
            Material crate = Visuals.Enabled ? Visuals.Surface(Surfaces.Planks(Visuals.Hex("C99558"), Visuals.Hex("7A4E2B"), 4, 11), new Vector2(1, 1)) : null;
            Prop("Caja", new Vector3(1.8f, .36f, -2.4f), new Vector3(.72f, .72f, .72f), 4, crate);
        }

        private void Drum(Vector3 position, Material paint, Material lid)
        {
            var host = new GameObject("Tambo");
            host.transform.SetParent(root, false);
            host.transform.localPosition = position;
            var capsule = host.AddComponent<CapsuleCollider>();
            capsule.radius = .3f;
            capsule.height = .84f;
            var body = host.AddComponent<Rigidbody>();
            body.mass = 5;
            body.angularDamping = .3f;
            body.collisionDetectionMode = CollisionDetectionMode.ContinuousSpeculative;
            props.Add(body);
            arena.RegisterProp(body, position, Quaternion.identity);
            if (!Visuals.Enabled)
                return;
            Transform visual = Smoothing.Follow(body, arena.VisualRoot, "Tambo");
            Visuals.Mesh("Tambo", MeshKit.Cylinder(24), visual, Vector3.zero, new Vector3(.6f, .78f, .6f), paint);
            for (int i = -1; i <= 1; i += 2)
                Visuals.Mesh("Aro", MeshKit.Torus(.3f, .025f, 28, 6), visual, new Vector3(0, i * .22f, 0), Quaternion.identity,
                    Vector3.one, lid);
            Visuals.Mesh("Tapa", MeshKit.Cylinder(24), visual, new Vector3(0, .4f, 0), new Vector3(.56f, .04f, .56f), lid);
        }

        public override (Vector3 position, Vector3 facing) Spawn(int order, int count, float baseAngle)
        {
            float angle = Mathf.PI / 3 + order * (2 * Mathf.PI / count);
            var away = new Vector3(Mathf.Sin(angle) * 1.25f, 0, -Mathf.Cos(angle));
            return (away * 2f + new Vector3(.2f, 0, -.6f), -away.normalized);
        }

        public override void Step(float dt)
        {
            base.Step(dt);
            float flap = Blowing ? 4 : Warning ? 2.2f : 1;
            foreach (var (cloth, phase) in clothes)
                cloth.localRotation = Quaternion.Euler(Mathf.Sin(clock * 1.7f * flap + phase) * 9 * flap + Mathf.Sin(clock * 3.1f + phase * 2) * 3, 0, 0);
            if (Blowing)
            {
                // A street gust shoves everyone on the roof; gripping the scenery holds you in place.
                float ramp = Mathf.Clamp01((GustClock - GustWarning) * 2.5f) * Mathf.Clamp01((GustWarning + GustLength - GustClock) * 2.5f);
                for (int i = 0; i < arena.Count; i++)
                {
                    Fighter fighter = arena.Get(i);
                    if (!fighter.Eliminated && fighter.Position.y > arena.Center.y - 1.5f)
                        fighter.BodyAt(0).AddForce(GustDirection * (GustStrength * ramp), ForceMode.Acceleration);
                }
                foreach (Rigidbody prop in props)
                    if (prop && prop.gameObject.activeSelf)
                        prop.AddForce(GustDirection * (GustStrength * .5f * ramp), ForceMode.Acceleration);
            }
            if (gustStreaks)
            {
                var emission = gustStreaks.emission;
                emission.rateOverTime = Blowing ? 90 : Warning ? 14 : 0;
                gustStreaks.transform.rotation = Quaternion.LookRotation(GustDirection);
                gustStreaks.transform.position = arena.Center - GustDirection * 9 + Vector3.up * 1.2f;
            }
            bool on = Mathf.Repeat(clock, 1.6f) < .8f;
            foreach (Renderer beacon in beacons)
                if (beacon)
                    beacon.enabled = on;
        }

        public override void BuildScenery()
        {
            Transform t = Group("Ciudad");
            gustStreaks = Effects.Gust(t);
            var batch = new Decor.Batch();
            Material roof = Visuals.Surface(Surfaces.RoofCoat(Visuals.Hex("9C5A48"), Visuals.Hex("9E968C"), 5, .5f), null, null, 1, 1.2f);
            Material plaster = Visuals.Surface(Surfaces.Plaster(Visuals.Hex("E6B49A"), Visuals.Hex("8E8A86"), 3, .35f), new Vector2(1, 1));
            Material cap = Visuals.Surface(Surfaces.Concrete(Visuals.Hex("B8AFA4"), 4, .5f, .4f, 2), new Vector2(1, 1));
            Material rebar = Visuals.Surface(Surfaces.PaintedMetal(Visuals.Hex("6A3A22"), 27, .9f, .9f), new Vector2(1, 4));
            Material steel = Visuals.Surface(Surfaces.PaintedMetal(Visuals.Hex("3B3E48"), 28, .35f, .45f), new Vector2(1, 2));
            var facade = Surfaces.Facade(Visuals.Hex("C7A486"), 3, .3f, 8, 10, 26);

            Visuals.Mesh("Techo", MeshKit.RoundedBox(new Vector3(Width, .5f, Depth), .04f, 2, 6), t, new Vector3(0, -.25f, 0), Vector3.one, roof);
            Visuals.Mesh("Edificio", MeshKit.RoundedBox(new Vector3(Width - .1f, 30, Depth - .1f), .05f, 1, 1), t, new Vector3(0, -15.5f, 0),
                Vector3.one, Visuals.Surface(facade, new Vector2(1 / 26f, 1 / 26f), null, 1, 1, Color.white * 2.2f), false);
            void Wall(Vector3 center, Vector3 size)
            {
                Box(t, "Pretil", center, size, plaster, .04f, null, 3);
                Box(t, "Remate", center + Vector3.up * (size.y / 2 + .03f), new Vector3(size.x + .06f, .06f, size.z + .06f), cap, .02f, null, 2);
            }
            Wall(new Vector3(0, Parapet / 2, Depth / 2 - .125f), new Vector3(Width, Parapet, .25f));
            Wall(new Vector3(0, Parapet / 2, -Depth / 2 + .125f), new Vector3(Width, Parapet, .25f));
            Wall(new Vector3(-Width / 2 + .125f, Parapet / 2, 0), new Vector3(.25f, Parapet, Depth));
            Wall(new Vector3(Width / 2 - .125f, Parapet / 2, .85f + 2.075f), new Vector3(.25f, Parapet, 4.15f));
            Wall(new Vector3(Width / 2 - .125f, Parapet / 2, -.85f - 2.075f), new Vector3(.25f, Parapet, 4.15f));
            // Rebar left sticking out of the corner columns for the next floor, the way it always is.
            foreach (var corner in new[] { new Vector3(-Width / 2 + .13f, 0, Depth / 2 - .13f), new Vector3(-Width / 2 + .13f, 0, -Depth / 2 + .13f),
                         new Vector3(Width / 2 - .13f, 0, -Depth / 2 + .13f), new Vector3(Width / 2 - .13f, 0, Depth / 2 - .13f) })
            {
                Box(t, "Castillo", corner + Vector3.up * .32f, new Vector3(.3f, .64f, .3f), cap, .02f, null, 2);
                for (int r = 0; r < 4; r++)
                {
                    var offset = new Vector3((r % 2) * .16f - .08f, 0, (r / 2) * .16f - .08f);
                    var path = new[] { Vector3.zero, Vector3.up * .5f, Vector3.up * .9f + offset * .6f, Vector3.up * 1.1f + offset * 1.6f };
                    batch.Add(MeshKit.Tube($"varilla{r}", path, .009f, 5), rebar, corner + offset + Vector3.up * .64f, Quaternion.identity, Vector3.one, false);
                }
            }

            BuildStairwell(t, batch, steel);
            BuildTanks(t, batch, steel);
            BuildClutter(t, batch, steel);
            BuildLowerRoof(t, batch);
            batch.Build(t, "Azotea");
            BuildCity(t);
        }

        private void BuildStairwell(Transform t, Decor.Batch batch, Material steel)
        {
            Material stucco = Visuals.Surface(Surfaces.Plaster(Visuals.Hex("E89A4A"), Visuals.Hex("9A8E82"), 6, .3f), new Vector2(1, 1));
            Material door = Visuals.Surface(Surfaces.PaintedMetal(Visuals.Hex("2F5E52"), 33, .5f, .6f), new Vector2(1, 1));
            Visuals.Mesh("Cubo", MeshKit.RoundedBox(new Vector3(2.8f, 2.3f, 2.6f), .06f, 2, 3), t, new Vector3(-4.3f, 1.15f, 2.9f), Vector3.one, stucco);
            Box(t, "Losa", new Vector3(-4.3f, 2.34f, 2.9f), new Vector3(3, .1f, 2.8f), Visuals.Surface(Surfaces.Concrete(Visuals.Hex("A8A098"), 8)), .03f, null, 2);
            Box(t, "Puerta", new Vector3(-4.3f, .97f, 1.585f), new Vector3(.95f, 1.9f, .06f), door, .02f, null, 1);
            Box(t, "Marco", new Vector3(-4.3f, 1.95f, 1.58f), new Vector3(1.1f, .08f, .08f), steel, .01f);
            Visuals.Mesh("Manija", MeshKit.Sphere(8, 6), t, new Vector3(-3.95f, .95f, 1.55f), Vector3.one * .06f, Visuals.Paint(Visuals.Hex("C8B26A"), .7f, .9f));
            Visuals.Mesh("Foco de puerta", MeshKit.Sphere(12, 8), t, new Vector3(-4.3f, 2.1f, 1.5f), Vector3.one * .13f, Visuals.Glow(Visuals.Hex("FFD9A0"), 6), false);
            Light(t, "Luz de puerta", new Vector3(-4.3f, 1.95f, 1.2f), Visuals.Hex("FFC27A"), 2.6f, 6);
            // A small barred window on the side.
            Box(t, "Ventana", new Vector3(-5.71f, 1.5f, 2.9f), new Vector3(.04f, .6f, .8f), Visuals.Glass(new Color(.12f, .14f, .18f, .85f)), .01f);
            for (int i = 0; i < 4; i++)
                batch.Add(MeshKit.Cylinder(6), steel, new Vector3(-5.74f, 1.5f, 2.6f + i * .2f), Quaternion.identity, new Vector3(.02f, .62f, .02f));
            // The neon sign: dark backing board, glowing letters and a steel frame.
            for (int side = -1; side <= 1; side += 2)
                Box(t, "Poste", new Vector3(-4.3f + side * 1.4f, 2.95f, 3.6f), new Vector3(.1f, 1.3f, .1f), steel, .02f);
            var neon = TextureKit.Sign("TACOS EL GÜERO", Visuals.Hex("120A14"), Visuals.Hex("FF4FA3"), true, 12);
            Material sign = Visuals.Textured(neon.albedo, Color.white, .3f, 0, null, neon.emission, Color.white * 5.5f);
            Box(t, "Letrero", new Vector3(-4.3f, 3.45f, 3.6f), new Vector3(3.2f, 3.2f / neon.aspect, .12f), sign, .03f, null, 0, true, 2);
            Light(t, "Neón", new Vector3(-4.3f, 3.2f, 3.0f), Visuals.Hex("FF4FA3"), 6, 9);
            // Bougainvillea spilling over the stairwell.
            Material flowers = Visuals.Foliage(Surfaces.Leaves(Visuals.Hex("9A1C64"), Visuals.Hex("F04AA8"), 64), Color.white);
            for (int i = 0; i < 4; i++)
                batch.Add(MeshKit.Foliage($"bugambilia{i}", 700 + i, 24, .5f, .9f, .5f, 3, .6f), flowers,
                    new Vector3(-5.6f + i * .15f, 1.4f + (i % 2) * .5f, 4.1f - i * .45f), Quaternion.Euler(0, i * 50, 0), Vector3.one, false);
        }

        private void BuildTanks(Transform t, Decor.Batch batch, Material steel)
        {
            Material tank = Visuals.Surface(Surfaces.Concrete(Visuals.Hex("232327"), 61, .35f, 0, 1.2f), new Vector2(1, 1), null, .9f);
            Material stand = Visuals.Surface(Surfaces.PaintedMetal(Visuals.Hex("5E6470"), 34, .4f, .55f, 8), new Vector2(1, 1));
            Box(t, "Base", new Vector3(4.4f, 1f, 3.3f), new Vector3(2.6f, .12f, 1.4f), stand, .03f);
            foreach (float x in new[] { 3.25f, 5.55f })
                foreach (float z in new[] { 2.75f, 3.85f })
                    Box(t, "Pata", new Vector3(x, .47f, z), new Vector3(.1f, .94f, .1f), stand, .02f);
            // Ribbed black tanks.
            var profile = new List<Vector2> { new(0, 0), new(.02f, .5f) };
            for (int i = 0; i <= 8; i++)
                profile.Add(new Vector2(.15f + i * .1f, .54f + (i % 2) * .018f));
            profile.AddRange(new[] { new Vector2(1.0f, .48f), new Vector2(1.12f, .3f), new Vector2(1.18f, .14f), new Vector2(1.2f, 0) });
            Mesh tinaco = MeshKit.Lathe("tinaco-acanalado", profile.ToArray(), 40);
            for (int i = 0; i < 2; i++)
            {
                Visuals.Mesh("Tinaco", tinaco, t, new Vector3(3.75f + i * 1.3f, 1.06f, 3.3f), Vector3.one, tank);
                Visuals.Mesh("Tapa", MeshKit.Cylinder(20), t, new Vector3(3.75f + i * 1.3f, 2.27f, 3.3f), new Vector3(.36f, .05f, .36f), tank);
            }
            // Plumbing down to the roof and into the stairwell.
            Material pipe = Visuals.Paint(Visuals.Hex("E8E4DC"), .4f);
            Material copper = Visuals.Paint(Visuals.Hex("B8733A"), .6f, .8f);
            batch.Add(MeshKit.Tube("tubo-tinaco", new[]
            {
                new Vector3(3.75f, 1.15f, 3.3f), new Vector3(3.75f, .9f, 3.3f), new Vector3(3.75f, .08f, 3.3f), new Vector3(1, .08f, 3.9f), new Vector3(-2.9f, .08f, 3.9f),
                new Vector3(-2.9f, 1.2f, 3.9f)
            }, .04f, 8), pipe, Vector3.zero, Quaternion.identity, Vector3.one);
            batch.Add(MeshKit.Tube("tubo-cobre", new[] { new Vector3(5.05f, 1.15f, 3.3f), new Vector3(5.05f, .1f, 3.6f), new Vector3(6.2f, .1f, 3.6f) }, .025f, 6), copper,
                Vector3.zero, Quaternion.identity, Vector3.one);
            // A white gas cylinder chained to the wall.
            Material gas = Visuals.Surface(Surfaces.PaintedMetal(Visuals.Hex("D8D6D0"), 35, .25f, .2f), new Vector2(1, 1));
            Mesh cylinder = MeshKit.Lathe("cilindro-gas", MeshKit.SmoothProfile(new[]
            {
                new Vector2(0, 0), new Vector2(.02f, .17f), new Vector2(.1f, .18f), new Vector2(1.05f, .18f), new Vector2(1.2f, .12f), new Vector2(1.26f, .04f),
                new Vector2(1.3f, .04f)
            }), 24);
            Visuals.Mesh("Cilindro de gas", cylinder, t, new Vector3(-2.75f, 0, 4.55f), Vector3.one, gas);
            Visuals.Mesh("Válvula", MeshKit.Cylinder(10), t, new Vector3(-2.75f, 1.34f, 4.55f), new Vector3(.08f, .1f, .08f), copper);
        }

        private void BuildClutter(Transform t, Decor.Batch batch, Material steel)
        {
            Material plastic = Visuals.Paint(Visuals.Hex("C8202C"), .5f);
            Material clay = Visuals.Surface(Surfaces.Concrete(Visuals.Hex("B4603A"), 92, .3f, .2f, 1), new Vector2(1, 1), null, .7f);
            Material leaves = Decor.Leaves(1);
            // Antenna with a blinking aviation light and a yagi on top.
            Box(t, "Mástil", new Vector3(5.5f, 2.25f, -3.9f), new Vector3(.12f, 4.5f, .12f), steel, .03f);
            foreach (float height in new[] { 2.1f, 3.1f, 4f })
                Box(t, "Travesaño", new Vector3(5.5f, height, -3.9f), new Vector3(1.3f, .08f, .08f), steel, .02f);
            for (int i = 0; i < 6; i++)
                batch.Add(MeshKit.Cylinder(6), steel, new Vector3(5.5f, 4.35f, -4.3f + i * .16f), Quaternion.Euler(0, 0, 90), new Vector3(.015f, .6f - i * .05f, .015f));
            beacons.Add(Visuals.Mesh("Baliza", MeshKit.Sphere(12, 8), t, new Vector3(5.5f, 4.6f, -3.9f), Vector3.one * .16f,
                Visuals.Glow(Visuals.Hex("FF2A2A"), 7), false));
            // Air conditioner unit with a fan grille.
            Material unit = Visuals.Surface(Surfaces.PaintedMetal(Visuals.Hex("D8DCE0"), 36, .2f, .25f), new Vector2(1, 1));
            Box(t, "Clima", new Vector3(-1.6f, .38f, -4.3f), new Vector3(1.1f, .76f, .7f), unit, .05f, null, 0, true, 2);
            Visuals.Mesh("Rejilla", MeshKit.Torus(.22f, .02f, 24, 6), t, new Vector3(-1.6f, .42f, -4.66f), Quaternion.Euler(90, 0, 0), Vector3.one, steel);
            for (int i = 0; i < 3; i++)
                Visuals.Mesh("Aspa", MeshKit.RoundedBox(new Vector3(.06f, .36f, .01f), .005f), t, new Vector3(-1.6f, .42f, -4.655f), Quaternion.Euler(0, 0, i * 60), Vector3.one, steel);
            // Satellite dish on the parapet corner.
            Visuals.Mesh("Antena parabólica", MeshKit.Lathe("parabola", new[] { new Vector2(0, 0), new Vector2(.05f, .2f), new Vector2(.12f, .32f), new Vector2(.2f, .4f) }, 24),
                t, new Vector3(-6.1f, 1.05f, -4.6f), Quaternion.Euler(-60, 30, 0), Vector3.one * 1.4f, Visuals.Paint(Visuals.Hex("E9ECEF"), .5f, .3f));
            batch.Add(MeshKit.Cylinder(8), steel, new Vector3(-6.1f, .7f, -4.6f), Quaternion.identity, new Vector3(.05f, .7f, .05f));
            // Clothesline swaying in the evening breeze.
            batch.Add(MeshKit.Cylinder(10), steel, new Vector3(-5.9f, .9f, -1.2f), Quaternion.identity, new Vector3(.06f, 1.8f, .06f));
            batch.Add(MeshKit.Cylinder(10), steel, new Vector3(-5.9f, .9f, -4.4f), Quaternion.identity, new Vector3(.06f, 1.8f, .06f));
            Decor.Cable(batch, Visuals.Paint(Visuals.Hex("F5F5F5"), .2f), "tendedero", new Vector3(-5.9f, 1.76f, -1.2f), new Vector3(-5.9f, 1.76f, -4.4f), .06f, .008f);
            Color[] shirts = { Visuals.Hex("F2F2F2"), Visuals.Hex("FF7EB6"), Visuals.Hex("13B5B8"), Visuals.Hex("F6B93B"), Visuals.Hex("E8452C") };
            for (int i = 0; i < 5; i++)
            {
                var pivot = new GameObject("Ropa").transform;
                pivot.SetParent(t, false);
                pivot.localPosition = new Vector3(-5.9f, 1.72f, -1.6f - i * .6f);
                Material fabric = Visuals.Textured(TextureKit.Stripes(shirts[i], Color.Lerp(shirts[i], Color.white, .25f), 10 + i * 2), Color.white, .15f);
                Visuals.Mesh("Prenda", MeshKit.RoundedBox(new Vector3(.03f, .55f + (i % 2) * .2f, .42f), .01f), pivot,
                    new Vector3(0, -.3f - (i % 2) * .1f, 0), Vector3.one, fabric);
                Visuals.Mesh("Pinza", MeshKit.RoundedBox(new Vector3(.03f, .06f, .02f), .005f), pivot, new Vector3(0, -.02f, .15f), Vector3.one, plastic, false);
                clothes.Add((pivot, i * 1.3f));
            }
            // Plastic chairs and potted plants along the parapets, out of the way of the fight.
            Decor.PlasticChair(batch, plastic, new Vector3(-2.6f, 0, -4.2f), 160);
            Decor.PlasticChair(batch, plastic, new Vector3(1.0f, 0, 4.3f), 20);
            for (int i = 0; i < 5; i++)
                Decor.PottedPlant(batch, clay, leaves, new Vector3(-1.2f + i * .7f, 0, 4.55f), .55f + (i % 2) * .15f, i + 3);
            Decor.PottedPlant(batch, clay, leaves, new Vector3(-6.0f, 0, .4f), .7f, 8);
            Decor.PottedPlant(batch, clay, leaves, new Vector3(2.4f, 0, -4.55f), .6f, 9);
            // Buckets and a stack of bricks.
            Material bucket = Visuals.Paint(Visuals.Hex("2E6FD8"), .45f);
            Visuals.Mesh("Cubeta", MeshKit.Cylinder(16, true, 1.2f), t, new Vector3(3.2f, .17f, -4.4f), new Vector3(.28f, .34f, .28f), bucket);
            Material brick = Visuals.Surface(Surfaces.Masonry(Visuals.Hex("A8503A"), Visuals.Hex("C8B8A0"), 2, 51, 0, null, .2f, .4f), new Vector2(1, 1));
            for (int i = 0; i < 9; i++)
                batch.Add(MeshKit.RoundedBox(new Vector3(.24f, .07f, .12f), .01f, 1), brick, new Vector3(4.2f + (i % 3) * .25f, .04f + (i / 3) * .07f, -4.5f),
                    Quaternion.Euler(0, (i % 2) * 6, 0), Vector3.one);
            // The tangle of power and phone cables from the pole at the corner.
            Material wire = Visuals.Paint(Visuals.Hex("141416"), .3f);
            var pole = new Vector3(8.6f, -2, -6.5f);
            Visuals.Mesh("Poste de luz", MeshKit.Cylinder(12, true, .7f), t, pole + Vector3.up * 1.5f, new Vector3(.32f, 16, .32f),
                Visuals.Surface(Surfaces.Concrete(Visuals.Hex("9A948C"), 9, .6f, .3f, 1.5f), new Vector2(1, 6)));
            for (int i = 0; i < 6; i++)
            {
                Vector3 a = pole + new Vector3(0, 8.6f + (i % 3) * .25f, (i / 3) * .2f);
                Vector3 b = i < 3 ? new Vector3(6.3f, .6f + i * .1f, -4.9f + i * .2f) : new Vector3(14.7f, -.7f, -2.6f + i * .3f);
                Decor.Cable(batch, wire, $"cable{i}", a, b, .6f + i * .15f, .01f);
            }
            Decor.Cable(batch, wire, "cable-lejos", pole + Vector3.up * 8.8f, new Vector3(-30, 6, -40), 3, .012f);
        }

        private void BuildLowerRoof(Transform t, Decor.Batch batch)
        {
            Material concrete = Visuals.Surface(Surfaces.Concrete(Visuals.Hex("A49C94"), 12, .6f, .5f, 4), null, null, 1, 1.2f);
            Material wall = Visuals.Surface(Surfaces.Plaster(Visuals.Hex("8FB0C8"), Visuals.Hex("8A8782"), 13, .45f), new Vector2(1, 1));
            var facade = Surfaces.Facade(Visuals.Hex("8FA0B5"), 8, .3f, 6, 10, 26);
            Visuals.Mesh("Techo bajo", MeshKit.RoundedBox(new Vector3(6, .5f, 6), .04f, 2, 4), t, new Vector3(11.7f, -1.45f, 0), Vector3.one, concrete);
            Visuals.Mesh("Edificio bajo", MeshKit.RoundedBox(new Vector3(5.9f, 28.8f, 5.9f), .05f, 1, 1), t, new Vector3(11.7f, -16.1f, 0), Vector3.one,
                Visuals.Surface(facade, new Vector2(1 / 26f, 1 / 26f), null, 1, 1, Color.white * 2), false);
            Box(t, "Pretil", new Vector3(14.58f, -1, 0), new Vector3(.25f, .4f, 6), wall, .04f, null, 3);
            Box(t, "Pretil", new Vector3(11.7f, -1, 2.88f), new Vector3(6, .4f, .25f), wall, .04f, null, 3);
            Box(t, "Pretil", new Vector3(11.7f, -1, -2.88f), new Vector3(6, .4f, .25f), wall, .04f, null, 3);
            float slope = Mathf.Atan2(1.2f, 2.2f) * Mathf.Rad2Deg;
            Material plank = Visuals.Surface(Surfaces.Planks(Visuals.Hex("B98A58"), Visuals.Hex("6E4A2B"), 1, 3), new Vector2(1.6f, 1));
            Visuals.Mesh("Tablón", MeshKit.RoundedBox(new Vector3(3.2f, .1f, .56f), .02f, 2, 2), t, new Vector3(7.6f, -.55f, 0), Quaternion.Euler(0, 0, -slope),
                Vector3.one, plank);
            Material black = Visuals.Surface(Surfaces.Concrete(Visuals.Hex("232327"), 61, .35f, 0, 1.2f), new Vector2(1, 1), null, .9f);
            Visuals.Mesh("Tinaco", MeshKit.Lathe("tinaco-acanalado", new[] { new Vector2(0, 0), new Vector2(.02f, .5f), new Vector2(1, .5f), new Vector2(1.2f, 0) }, 30), t,
                new Vector3(13.6f, -1.2f, 2), Vector3.one * .9f, black);
            Decor.PottedPlant(batch, Visuals.Surface(Surfaces.Concrete(Visuals.Hex("B4603A"), 92, .3f, .2f, 1), new Vector2(1, 1), null, .7f), Decor.Leaves(1),
                new Vector3(13.9f, -1.2f, -2.4f), .7f, 11);
        }

        private void BuildCity(Transform t)
        {
            var random = new System.Random(21);
            var city = new Decor.Batch();
            Color[] walls =
            {
                Visuals.Hex("C9825A"), Visuals.Hex("D8B486"), Visuals.Hex("E6A6A0"), Visuals.Hex("8EA8C0"), Visuals.Hex("E8DCC8"), Visuals.Hex("9C9488"),
                Visuals.Hex("B85A4A"), Visuals.Hex("D9C26A")
            };
            var facades = new Material[walls.Length];
            for (int i = 0; i < walls.Length; i++)
                facades[i] = Visuals.Surface(Surfaces.Facade(walls[i], 40 + i % 3, .42f, 5, 6, 18), new Vector2(1 / 18f, 1 / 18f), null, 1, 1,
                    Color.white * 2.6f);
            Material towerGlass = Visuals.Surface(Surfaces.Facade(Visuals.Hex("4E5D7A"), 60, .55f, 10, 20, 40, .15f), new Vector2(1 / 40f, 1 / 40f), null, 1, 1,
                Color.white * 2.6f);
            Material roofTop = Visuals.Surface(Surfaces.RoofCoat(Visuals.Hex("9A4430"), Visuals.Hex("8E8880"), 15, .2f), new Vector2(1 / 6f, 1 / 6f));
            Material roofGray = Visuals.Surface(Surfaces.Concrete(Visuals.Hex("8A8682"), 16, .5f, .4f, 6), new Vector2(1 / 6f, 1 / 6f));
            Material tank = Visuals.Paint(Visuals.Hex("1E1E22"), .35f);
            Material red = Visuals.Glow(Visuals.Hex("FF2A2A"), 6);
            Mesh tinaco = MeshKit.Lathe("tinaco-lejos", new[] { new Vector2(0, 0), new Vector2(.02f, .5f), new Vector2(1, .5f), new Vector2(1.2f, 0) }, 12);
            const float street = -32;
            for (int gx = -8; gx <= 8; gx++)
                for (int gz = -3; gz <= 14; gz++)
                {
                    var lot = new Vector3(gx * 15 + ((float)random.NextDouble() - .5f) * 3, street, gz * 15 + 10 + ((float)random.NextDouble() - .5f) * 3);
                    float distance = new Vector2(lot.x, lot.z).magnitude;
                    if (distance < 22 || (lot.z < -10 && Mathf.Abs(lot.x) < 40))
                        continue;
                    bool tower = distance > 90 && random.NextDouble() < .16;
                    float height = tower ? 55 + (float)random.NextDouble() * 45 : 10 + (float)random.NextDouble() * (distance < 50 ? 16 : 24);
                    float width = 9 + (float)random.NextDouble() * 4, depth = 9 + (float)random.NextDouble() * 4;
                    Quaternion turn = Quaternion.Euler(0, ((float)random.NextDouble() - .5f) * 6, 0);
                    Material skin = tower ? towerGlass : facades[random.Next(facades.Length)];
                    city.Add(MeshKit.RoundedBox(new Vector3(width, height, depth), .1f, 1, 1), skin, lot + Vector3.up * height / 2, turn, Vector3.one, false);
                    city.Add(MeshKit.RoundedBox(new Vector3(width + .3f, .5f, depth + .3f), .05f, 1, 1), random.NextDouble() < .6 ? roofTop : roofGray,
                        lot + Vector3.up * (height + .25f), turn, Vector3.one, false);
                    if (tower || random.NextDouble() < .1)
                        beacons.Add(Visuals.Mesh("Baliza", MeshKit.Sphere(8, 6), t, lot + Vector3.up * (height + 1.2f), Vector3.one * .7f, red, false));
                    int tanks = random.Next(3);
                    for (int k = 0; k < tanks; k++)
                        city.Add(tinaco, tank, lot + turn * new Vector3(width * (.3f - k * .25f), height + .5f, depth * .25f), Quaternion.identity, Vector3.one * 1.1f, false);
                }
            city.Build(t, "Ciudad");
            BuildLandmarks(t);
            // Volcanoes on the horizon with snow and haze.
            Material rock = Visuals.Surface(Surfaces.Rock(Visuals.Hex("6E5C78"), Visuals.Hex("4A3E52"), 101, .4f, 0, 40), new Vector2(4, 2));
            Material snow = Visuals.Paint(Visuals.Hex("F6EDF4"), .35f);
            Mesh cone = MeshKit.Lathe("volcan", MeshKit.SmoothProfile(new[] { new Vector2(0, 1), new Vector2(.3f, .78f), new Vector2(.6f, .42f), new Vector2(.95f, .12f), new Vector2(1, .08f) }), 36);
            Mesh cap = MeshKit.Lathe("nieve", MeshKit.SmoothProfile(new[] { new Vector2(.7f, .32f), new Vector2(.86f, .2f), new Vector2(.97f, .1f), new Vector2(1, .07f), new Vector2(1.001f, 0) }), 36);
            Visuals.Mesh("Popocatépetl", cone, t, new Vector3(-120, -40, 260), new Vector3(120, 95, 120), rock, false);
            Visuals.Mesh("Nieve", cap, t, new Vector3(-120, -40, 260), new Vector3(120.5f, 95, 120.5f), snow, false);
            Visuals.Mesh("Iztaccíhuatl", cone, t, new Vector3(-35, -40, 290), new Vector3(150, 66, 70), rock, false);
            Visuals.Mesh("Nieve", cap, t, new Vector3(-35, -40, 290), new Vector3(150.5f, 66, 70.5f), snow, false);
            StageEffects.Smoke(t, new Vector3(-120, 56, 260), new Color(.75f, .7f, .7f, .5f), .6f, 14, 2, 30);
            // Warm smog banks over the city and the street glow far below.
            var haze = new List<Vector4>();
            for (int i = 0; i < 70; i++)
            {
                float a = Mathf.Lerp(-2.3f, 2.3f, (float)random.NextDouble());
                float d = 60 + (float)random.NextDouble() * 140;
                haze.Add(new Vector4(Mathf.Sin(a) * d, -22 + (float)random.NextDouble() * 12, Mathf.Cos(a) * d + 20, 18 + (float)random.NextDouble() * 22));
            }
            StageEffects.Puffs(t, "Esmog", haze, Visuals.Hex("FFC2A0"), Visuals.Hex("A07890"), .35f, 8);
            Visuals.Mesh("Calle", MeshKit.RoundedBox(new Vector3(320, 1, 320), .1f, 1, 8), t, new Vector3(0, street - .5f, 60), Vector3.one,
                Visuals.Surface(Surfaces.Concrete(Visuals.Hex("2A2630"), 17, .4f, .3f, 8)), false);
            var lamps = new Decor.Batch();
            Material streetLight = Visuals.Glow(Visuals.Hex("FFB35C"), 7);
            for (int i = 0; i < 60; i++)
                lamps.Add(MeshKit.Sphere(6, 4), streetLight, new Vector3(-90 + i * 3, street + 4.5f, 9), Quaternion.identity, Vector3.one * .5f, false);
            for (int i = 0; i < 40; i++)
                lamps.Add(MeshKit.Sphere(6, 4), streetLight, new Vector3(-7.5f, street + 4.5f, 12 + i * 4), Quaternion.identity, Vector3.one * .5f, false);
            lamps.Build(t, "Alumbrado");
            // Pigeons circling and an airliner on approach with its lights.
            StageEffects.Flock(t, new Vector3(6, 4, 14), 16, 3, 9, Visuals.Hex("5A5560"), 4, .45f);
            BuildPlane(t);
        }

        // A colonial church with a Talavera dome and tezontle towers, plus billboards on nearby rooftops.
        private void BuildLandmarks(Transform t)
        {
            var batch = new Decor.Batch();
            Material tezontle = Visuals.Surface(Surfaces.Tezontle(17, 3), new Vector2(1, 1));
            Material quarry = Visuals.Surface(Surfaces.Masonry(Visuals.Hex("C8BCA4"), Visuals.Hex("8E8676"), 3, 18, .1f, null, .4f, 2), new Vector2(1, 1));
            Material talavera = Visuals.Surface(Surfaces.Talavera(Visuals.Hex("1E3FA8"), Visuals.Hex("F2B21E"), 19, 4, 1.2f), new Vector2(10, 5));
            Material gold = Visuals.Paint(Visuals.Hex("D8A63A"), .7f, 1);
            var church = new Vector3(-38, -32, 70);
            batch.Add(MeshKit.RoundedBox(new Vector3(14, 22, 30), .1f, 1, 3), tezontle, church + new Vector3(0, 11, 0), Quaternion.identity, Vector3.one, false);
            for (int side = -1; side <= 1; side += 2)
            {
                var tower = church + new Vector3(side * 5.5f, 0, -15);
                batch.Add(MeshKit.RoundedBox(new Vector3(6, 30, 6), .1f, 1, 3), tezontle, tower + Vector3.up * 15, Quaternion.identity, Vector3.one, false);
                batch.Add(MeshKit.Extrude("campanario", MeshKit.ArchOutline(5.4f, 6, 2.4f, 3.2f), 5.4f, 2), quarry, tower + Vector3.up * 30, Quaternion.identity, Vector3.one, false);
                batch.Add(MeshKit.Extrude("campanario", MeshKit.ArchOutline(5.4f, 6, 2.4f, 3.2f), 5.4f, 2), quarry, tower + Vector3.up * 30, Quaternion.Euler(0, 90, 0), Vector3.one, false);
                batch.Add(MeshKit.Lathe("cupulin", MeshKit.SmoothProfile(new[] { new Vector2(0, 1), new Vector2(.5f, .85f), new Vector2(1, .3f), new Vector2(1.2f, 0) }), 16),
                    talavera, tower + Vector3.up * 36, Quaternion.identity, new Vector3(3.2f, 3.4f, 3.2f), false);
            }
            batch.Add(MeshKit.Cylinder(24), quarry, church + new Vector3(0, 24.5f, 6), Quaternion.identity, new Vector3(10, 5, 10), false);
            batch.Add(MeshKit.Lathe("cupula", MeshKit.SmoothProfile(new[] { new Vector2(0, 1), new Vector2(.4f, .92f), new Vector2(.75f, .66f), new Vector2(.95f, .3f), new Vector2(1, 0) }), 32),
                talavera, church + new Vector3(0, 27, 6), Quaternion.identity, new Vector3(9.6f, 8, 9.6f), false);
            batch.Add(MeshKit.Cylinder(12), quarry, church + new Vector3(0, 35.5f, 6), Quaternion.identity, new Vector3(2, 2.2f, 2), false);
            batch.Add(MeshKit.RoundedBox(new Vector3(.3f, 2.4f, .3f), .05f), gold, church + new Vector3(0, 38, 6), Quaternion.identity, Vector3.one, false);
            batch.Add(MeshKit.RoundedBox(new Vector3(1.4f, .3f, .3f), .05f), gold, church + new Vector3(0, 38.4f, 6), Quaternion.identity, Vector3.one, false);
            batch.Build(t, "Iglesia");
            Light(t, "Luz de la cúpula", church + new Vector3(0, 30, -6), Visuals.Hex("FFC88A"), 18, 24);
            // Billboards on rooftops: original ads in the pixel font.
            string[] ads = { "LUCHA LIBRE HOY", "TAMALES OAXAQUEÑOS", "GANGFIGHT 2026" };
            Color[] backs = { Visuals.Hex("C8202C"), Visuals.Hex("1D3FB8"), Visuals.Hex("12121A") };
            Color[] inks = { Visuals.Hex("FFF3D6"), Visuals.Hex("FFD23F"), Visuals.Hex("13E5E8") };
            Vector3[] spots = { new(24, -12, 38), new(-30, -10, 34), new(40, -4, 80) };
            Material frame = Visuals.Paint(Visuals.Hex("2A2A30"), .5f, .6f);
            for (int i = 0; i < ads.Length; i++)
            {
                var ad = TextureKit.Sign(ads[i], backs[i], inks[i], true, 12);
                Material board = Visuals.Textured(ad.albedo, Color.white, .3f, 0, null, ad.emission, Color.white * (i == 2 ? 3.5f : 1.6f));
                float w = 12;
                Quaternion face = Quaternion.LookRotation(new Vector3(-spots[i].x, 0, -spots[i].z).normalized * -1);
                Box(t, "Espectacular", spots[i], new Vector3(w, w / ad.aspect, .2f), board, .05f, face, 0, false, 1);
                for (int side = -1; side <= 1; side += 2)
                    Box(t, "Estructura", spots[i] + face * new Vector3(side * w * .35f, -w / ad.aspect / 2 - 2.5f, .2f), new Vector3(.25f, 5, .25f), frame, .03f, face, 0, false, 1);
            }
        }

        private void BuildPlane(Transform t)
        {
            var plane = Group("Avión", t);
            Material body = Visuals.Paint(Visuals.Hex("C8CCD4"), .6f, .3f);
            Visuals.Mesh("Fuselaje", MeshKit.Capsule(.9f, 9, 14, 4), plane, Vector3.zero, Quaternion.Euler(90, 0, 0), Vector3.one, body, false);
            Visuals.Mesh("Ala", MeshKit.RoundedBox(new Vector3(14, .2f, 2.2f), .1f), plane, new Vector3(0, -.2f, .5f), Vector3.one, body, false);
            Visuals.Mesh("Cola", MeshKit.RoundedBox(new Vector3(.2f, 2.6f, 1.8f), .08f), plane, new Vector3(0, 1.4f, -5), Vector3.one, body, false);
            Renderer left = Visuals.Mesh("Luz", MeshKit.Sphere(6, 4), plane, new Vector3(-7, -.2f, .5f), Vector3.one * .5f, Visuals.Glow(Visuals.Hex("FF2A2A"), 12), false);
            Renderer right = Visuals.Mesh("Luz", MeshKit.Sphere(6, 4), plane, new Vector3(7, -.2f, .5f), Vector3.one * .5f, Visuals.Glow(Visuals.Hex("2AFF6A"), 12), false);
            Renderer strobe = Visuals.Mesh("Destello", MeshKit.Sphere(6, 4), plane, new Vector3(0, -1, 0), Vector3.one * .7f, Visuals.Glow(Color.white, 20), false);
            StageMotion.On(t).Add(time =>
            {
                float s = Mathf.Repeat(time * .012f, 1);
                plane.localPosition = Vector3.Lerp(new Vector3(-160, 70, 150), new Vector3(160, 38, 110), s);
                plane.localRotation = Quaternion.LookRotation(new Vector3(320, -32, -40).normalized) * Quaternion.Euler(0, 0, -4);
                strobe.enabled = Mathf.Repeat(time, 1.2f) < .08f;
            });
        }
    }
}
