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
            SkyTop = Visuals.Hex("23306E"), SkyHorizon = Visuals.Hex("FF9A62"), SkyBottom = Visuals.Hex("4A2C4E"),
            SunColor = Visuals.Hex("FFB476"), SunDirection = new Vector3(-.62f, .17f, .77f), SunIntensity = 1.75f, SunSize = .04f,
            Clouds = .55f, CloudColor = Visuals.Hex("FFB8A0"),
            AmbientSky = Visuals.Hex("7A7FC9"), AmbientEquator = Visuals.Hex("E29A86"), AmbientGround = Visuals.Hex("4A3550"),
            FogColor = Visuals.Hex("E39A84"), FogDensity = .0062f, Exposure = .12f, Bloom = .75f, Saturation = 14, Temperature = 6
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

            Material drum = Visuals.Paint(Visuals.Hex("2E6FD8"), .45f);
            Material lid = Visuals.Paint(Visuals.Hex("1B3E8A"), .45f);
            for (int i = 0; i < 2; i++)
                Drum(new Vector3(-1.5f + i * .9f, .42f, 1.6f + i * .4f), drum, lid);
            Material crate = Visuals.Textured(TextureKit.Wood(Visuals.Hex("C99558"), Visuals.Hex("7A4E2B"), 4, 11), Color.white, .25f);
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
            Transform t = new GameObject("Ciudad").transform;
            t.SetParent(root, false);
            gustStreaks = Effects.Gust(t);
            Material concrete = Visuals.Textured(TextureKit.Concrete(Visuals.Hex("B9AFA6")), Color.white, .2f, 0, new Vector2(3, 2.3f));
            Material parapet = Visuals.Paint(Visuals.Hex("D9C9B8"), .25f);
            Material trim = Visuals.Paint(Visuals.Hex("A8553E"), .3f);
            var facade = TextureKit.Windows(3, Visuals.Hex("C7B49A"), .35f);
            Material building = Visuals.Textured(facade.albedo, Color.white, .25f, 0, new Vector2(1 / 18f, 1 / 48f), facade.emission,
                Color.white * 2.2f);

            Visuals.Mesh("Techo", MeshKit.RoundedBox(new Vector3(Width, .5f, Depth), .04f), t, new Vector3(0, -.25f, 0), Vector3.one, concrete);
            Visuals.Mesh("Edificio", MeshKit.RoundedBox(new Vector3(Width - .1f, 30, Depth - .1f), .05f, 2, 1), t, new Vector3(0, -15.5f, 0),
                Vector3.one, building, false);
            void Wall(Vector3 center, Vector3 size) =>
                Visuals.Mesh("Pretil", MeshKit.RoundedBox(size, .05f), t, center, Vector3.one, parapet);
            Wall(new Vector3(0, Parapet / 2, Depth / 2 - .125f), new Vector3(Width, Parapet, .25f));
            Wall(new Vector3(0, Parapet / 2, -Depth / 2 + .125f), new Vector3(Width, Parapet, .25f));
            Wall(new Vector3(-Width / 2 + .125f, Parapet / 2, 0), new Vector3(.25f, Parapet, Depth));
            Wall(new Vector3(Width / 2 - .125f, Parapet / 2, .85f + 2.075f), new Vector3(.25f, Parapet, 4.15f));
            Wall(new Vector3(Width / 2 - .125f, Parapet / 2, -.85f - 2.075f), new Vector3(.25f, Parapet, 4.15f));

            // Stairwell with a door and the neon billboard.
            Material stucco = Visuals.Paint(Visuals.Hex("E8A15A"), .2f);
            Visuals.Mesh("Cubo", MeshKit.RoundedBox(new Vector3(2.8f, 2.3f, 2.6f), .06f), t, new Vector3(-4.3f, 1.15f, 2.9f), Vector3.one, stucco);
            Visuals.Mesh("Puerta", MeshKit.RoundedBox(new Vector3(.95f, 1.9f, .08f), .03f), t, new Vector3(-4.3f, .95f, 1.58f), Vector3.one,
                Visuals.Paint(Visuals.Hex("5B3A2A"), .35f));
            Visuals.Mesh("Foco de puerta", MeshKit.Sphere(12, 8), t, new Vector3(-4.3f, 2.05f, 1.55f), Vector3.one * .14f, Visuals.Glow(Visuals.Hex("FFD9A0"), 5), false);
            Light(t, "Luz de puerta", new Vector3(-4.3f, 1.9f, 1.2f), Visuals.Hex("FFC27A"), 2.4f, 6);
            Material steel = Visuals.Paint(Visuals.Hex("3B3E48"), .55f, .7f);
            for (int side = -1; side <= 1; side += 2)
                Visuals.Mesh("Poste", MeshKit.RoundedBox(new Vector3(.1f, 1.3f, .1f), .02f), t, new Vector3(-4.3f + side * 1.4f, 2.95f, 3.6f), Vector3.one, steel);
            var neon = TextureKit.Sign("TACOS EL GÜERO", Visuals.Hex("1A0F1E"), Visuals.Hex("FF4FA3"), true, 12);
            Material sign = Visuals.Textured(neon.albedo, Color.white, .3f, 0, null, neon.emission, Color.white * 4.5f);
            Visuals.Mesh("Letrero", MeshKit.RoundedBox(new Vector3(3.2f, 3.2f / neon.aspect, .12f), .03f), t, new Vector3(-4.3f, 3.45f, 3.6f), Vector3.one, sign);
            Light(t, "Neón", new Vector3(-4.3f, 3.2f, 3.1f), Visuals.Hex("FF4FA3"), 6, 9);

            // Water tanks on their stand.
            Material tank = Visuals.Paint(Visuals.Hex("1E1E24"), .35f);
            Visuals.Mesh("Base", MeshKit.RoundedBox(new Vector3(2.6f, .12f, 1.4f), .03f), t, new Vector3(4.4f, 1f, 3.3f), Vector3.one, steel);
            foreach (float x in new[] { 3.25f, 5.55f })
                foreach (float z in new[] { 2.75f, 3.85f })
                    Visuals.Mesh("Pata", MeshKit.RoundedBox(new Vector3(.1f, .94f, .1f), .02f), t, new Vector3(x, .47f, z), Vector3.one, steel);
            Mesh tinaco = MeshKit.Lathe("tinaco", MeshKit.SmoothProfile(new[]
            {
                new Vector2(0, 0), new Vector2(.02f, .5f), new Vector2(.25f, .55f), new Vector2(.5f, .54f), new Vector2(.75f, .55f),
                new Vector2(.98f, .5f), new Vector2(1.12f, .3f), new Vector2(1.18f, .14f), new Vector2(1.2f, 0)
            }), 32);
            for (int i = 0; i < 2; i++)
                Visuals.Mesh("Tinaco", tinaco, t, new Vector3(3.75f + i * 1.3f, 1.06f, 3.3f), Vector3.one, tank);

            // Antenna with a blinking aviation light.
            Visuals.Mesh("Mástil", MeshKit.RoundedBox(new Vector3(.12f, 4.5f, .12f), .03f), t, new Vector3(5.5f, 2.25f, -3.9f), Vector3.one, steel);
            foreach (float height in new[] { 2.1f, 3.1f, 4f })
                Visuals.Mesh("Travesaño", MeshKit.RoundedBox(new Vector3(1.3f, .08f, .08f), .02f), t, new Vector3(5.5f, height, -3.9f), Vector3.one, steel);
            beacons.Add(Visuals.Mesh("Baliza", MeshKit.Sphere(12, 8), t, new Vector3(5.5f, 4.6f, -3.9f), Vector3.one * .16f,
                Visuals.Glow(Visuals.Hex("FF2A2A"), 7), false));
            Visuals.Mesh("Clima", MeshKit.RoundedBox(new Vector3(1.1f, .76f, .7f), .06f), t, new Vector3(-1.6f, .38f, -4.3f), Vector3.one,
                Visuals.Paint(Visuals.Hex("DDE2E6"), .4f, .2f));
            Visuals.Mesh("Rejilla", MeshKit.Cylinder(24), t, new Vector3(-1.6f, .4f, -4.66f), Quaternion.Euler(90, 0, 0),
                new Vector3(.5f, .02f, .5f), steel);

            // Satellite dish on the parapet corner.
            Visuals.Mesh("Antena parabólica", MeshKit.Lathe("parabola", new[] { new Vector2(0, 0), new Vector2(.05f, .2f), new Vector2(.12f, .32f), new Vector2(.2f, .4f) }, 24),
                t, new Vector3(-6.1f, 1.05f, -4.6f), Quaternion.Euler(-60, 30, 0), Vector3.one * 1.4f, Visuals.Paint(Visuals.Hex("E9ECEF"), .5f, .3f));

            // Clothesline swaying in the evening breeze.
            Visuals.Mesh("Poste", MeshKit.Cylinder(10), t, new Vector3(-5.9f, .9f, -1.2f), new Vector3(.06f, 1.8f, .06f), steel);
            Visuals.Mesh("Poste", MeshKit.Cylinder(10), t, new Vector3(-5.9f, .9f, -4.4f), new Vector3(.06f, 1.8f, .06f), steel);
            Visuals.Mesh("Cuerda", MeshKit.Cylinder(6), t, new Vector3(-5.9f, 1.75f, -2.8f), Quaternion.Euler(90, 0, 0), new Vector3(.015f, 3.2f, .015f),
                Visuals.Paint(Visuals.Hex("F5F5F5"), .2f), false);
            Color[] shirts = { Visuals.Hex("F2F2F2"), Visuals.Hex("FF7EB6"), Visuals.Hex("13B5B8"), Visuals.Hex("F6B93B"), Visuals.Hex("E8452C") };
            for (int i = 0; i < 5; i++)
            {
                var pivot = new GameObject("Ropa").transform;
                pivot.SetParent(t, false);
                pivot.localPosition = new Vector3(-5.9f, 1.74f, -1.6f - i * .6f);
                Visuals.Mesh("Prenda", MeshKit.RoundedBox(new Vector3(.03f, .55f + (i % 2) * .2f, .42f), .01f), pivot,
                    new Vector3(0, -.3f - (i % 2) * .1f, 0), Vector3.one, Visuals.Paint(shirts[i], .15f));
                clothes.Add((pivot, i * 1.3f));
            }

            // Lower roof and plank.
            var lower = TextureKit.Windows(8, Visuals.Hex("8E9FB5"), .3f);
            Material lowerBuilding = Visuals.Textured(lower.albedo, Color.white, .25f, 0, new Vector2(1 / 18f, 1 / 48f), lower.emission, Color.white * 2);
            Visuals.Mesh("Techo bajo", MeshKit.RoundedBox(new Vector3(6, .5f, 6), .04f), t, new Vector3(11.7f, -1.45f, 0), Vector3.one, concrete);
            Visuals.Mesh("Edificio bajo", MeshKit.RoundedBox(new Vector3(5.9f, 28.8f, 5.9f), .05f, 2, 1), t, new Vector3(11.7f, -16.1f, 0), Vector3.one, lowerBuilding, false);
            Material lowWall = Visuals.Paint(Visuals.Hex("9FB3C8"), .25f);
            Visuals.Mesh("Pretil", MeshKit.RoundedBox(new Vector3(.25f, .4f, 6), .04f), t, new Vector3(14.58f, -1, 0), Vector3.one, lowWall);
            Visuals.Mesh("Pretil", MeshKit.RoundedBox(new Vector3(6, .4f, .25f), .04f), t, new Vector3(11.7f, -1, 2.88f), Vector3.one, lowWall);
            Visuals.Mesh("Pretil", MeshKit.RoundedBox(new Vector3(6, .4f, .25f), .04f), t, new Vector3(11.7f, -1, -2.88f), Vector3.one, lowWall);
            float slope = Mathf.Atan2(1.2f, 2.2f) * Mathf.Rad2Deg;
            Material plank = Visuals.Textured(TextureKit.Wood(Visuals.Hex("B98A58"), Visuals.Hex("6E4A2B"), 1, 3), Color.white, .2f, 0, new Vector2(3, 1));
            Visuals.Mesh("Tablón", MeshKit.RoundedBox(new Vector3(3.2f, .1f, .56f), .02f), t, new Vector3(7.6f, -.55f, 0), Quaternion.Euler(0, 0, -slope),
                Vector3.one, plank);

            BuildSkyline(t);
        }

        private void BuildSkyline(Transform t)
        {
            var random = new System.Random(21);
            var facades = new[]
            {
                TextureKit.Windows(11, Visuals.Hex("6E6A8A"), .4f), TextureKit.Windows(12, Visuals.Hex("8B7466"), .45f),
                TextureKit.Windows(13, Visuals.Hex("4E5D7A"), .5f), TextureKit.Windows(14, Visuals.Hex("A58C78"), .35f)
            };
            // Window textures hold 6 by 16 windows; tile them every 18 m across and 48 m up.
            var materials = new Material[facades.Length];
            for (int i = 0; i < facades.Length; i++)
                materials[i] = Visuals.Textured(facades[i].albedo, Color.white, .2f, 0, new Vector2(1 / 18f, 1 / 48f), facades[i].emission, Color.white * 2.4f);
            Material roofDark = Visuals.Paint(Visuals.Hex("2A2433"), .2f);
            Material red = Visuals.Glow(Visuals.Hex("FF2A2A"), 6);
            for (int i = 0; i < 110; i++)
            {
                float angle = Mathf.Lerp(-2.1f, 2.1f, (float)random.NextDouble());
                float distance = 38 + (float)random.NextDouble() * 120;
                var foot = new Vector3(Mathf.Sin(angle) * distance, -32, Mathf.Cos(angle) * distance + 10);
                bool tower = distance > 85 && random.NextDouble() < .18;
                float height = tower ? 48 + (float)random.NextDouble() * 30 : 10 + (float)random.NextDouble() * (distance > 70 ? 30 : 22);
                float width = 6 + (float)random.NextDouble() * 10, depth = 6 + (float)random.NextDouble() * 10;
                Visuals.Mesh("Edificio", MeshKit.RoundedBox(new Vector3(width, height, depth), .1f, 2, 1), t, foot + Vector3.up * height / 2,
                    Quaternion.Euler(0, (float)random.NextDouble() * 20 - 10, 0), Vector3.one, materials[random.Next(materials.Length)], false);
                Visuals.Mesh("Azotea", MeshKit.RoundedBox(new Vector3(width + .2f, .4f, depth + .2f), .05f), t, foot + Vector3.up * (height + .2f),
                    Vector3.one, roofDark, false);
                if (tower || random.NextDouble() < .12)
                    beacons.Add(Visuals.Mesh("Baliza", MeshKit.Sphere(8, 6), t, foot + Vector3.up * (height + 1.2f), Vector3.one * .6f, red, false));
                else if (random.NextDouble() < .5)
                    Visuals.Mesh("Tinaco", MeshKit.Cylinder(12), t, foot + new Vector3(width * .25f, height + 1, 0), new Vector3(1.2f, 1.4f, 1.2f), roofDark, false);
            }
            // Distant volcanoes on the horizon.
            Material rock = Visuals.Paint(Visuals.Hex("6E5C7E"), .1f);
            Material snow = Visuals.Paint(Visuals.Hex("F3E9F2"), .25f);
            Mesh cone = MeshKit.Lathe("volcan", new[] { new Vector2(0, 1), new Vector2(.55f, .5f), new Vector2(.95f, .12f), new Vector2(1, .08f) }, 28);
            Mesh cap = MeshKit.Lathe("nieve", new[] { new Vector2(.72f, .3f), new Vector2(.95f, .12f), new Vector2(1, .08f), new Vector2(1.001f, 0) }, 28);
            Visuals.Mesh("Popocatépetl", cone, t, new Vector3(-120, -40, 260), new Vector3(120, 95, 120), rock, false);
            Visuals.Mesh("Nieve", cap, t, new Vector3(-120, -40, 260), new Vector3(120.5f, 95, 120.5f), snow, false);
            Visuals.Mesh("Iztaccíhuatl", cone, t, new Vector3(-35, -40, 280), new Vector3(150, 70, 70), rock, false);
            Visuals.Mesh("Nieve", cap, t, new Vector3(-35, -40, 280), new Vector3(150.5f, 70, 70.5f), snow, false);
            // Street grid far below.
            Visuals.Mesh("Calle", MeshKit.RoundedBox(new Vector3(260, 1, 260), .1f), t, new Vector3(0, -32.5f, 40), Vector3.one,
                Visuals.Paint(Visuals.Hex("1C1824"), .3f), false);
            Material streetLight = Visuals.Glow(Visuals.Hex("FFB35C"), 6);
            for (int i = 0; i < 40; i++)
                Visuals.Mesh("Farola", MeshKit.Sphere(6, 4), t, new Vector3(-60 + i * 4, -31.5f, 9), Vector3.one * .5f, streetLight, false);
        }
    }
}
