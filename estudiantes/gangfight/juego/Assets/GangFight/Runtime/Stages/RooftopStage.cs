using System.Collections.Generic;
using UnityEngine;

namespace GangFight
{
    // A Mexico City rooftop at golden hour: low parapets, a stairwell to climb, water tanks, an antenna mast and a
    // plank across the alley to a lower roof, above a neighborhood of painted buildings, jacarandas and a tiled dome.
    internal sealed class RooftopStage : Stage
    {
        private const float Width = 13, Depth = 10, Parapet = .45f;
        // The taco sign's board: 3.2 m wide at the 7.9:1 aspect of its pixel-font text. Its collider wraps the board and
        // the steel frame around it, so hands grip what you see.
        private const float SignBoard = .405f;
        // Scale of AzoteaCity's tinaco mesh on the stand and on the lower roof, shared by the visuals and the colliders.
        private static readonly Vector3 TankScale = new(1.02f, .8f, 1.02f);
        private const float LowerTankScale = .82f;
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

        // Golden hour: a low warm sun from the west behind the camera's left, a cool blue-violet sky fill and a
        // lavender smog haze that cools the city with distance.
        public override Ambience Ambience => new()
        {
            SkyTop = Visuals.Hex("40609E"), SkyHorizon = Visuals.Hex("E6B79A"), SkyBottom = Visuals.Hex("4C4858"),
            SunColor = Visuals.Hex("FFC68A"), SunDirection = new Vector3(-.80f, .25f, -.46f), SunIntensity = 2.35f, SunSize = .03f, HorizonGlow = 1.1f,
            Clouds = .5f, CloudColor = Visuals.Hex("FFD3BA"), CloudShade = Visuals.Hex("7E7698"), CloudScale = 1.1f, ShadowStrength = .86f,
            AmbientSky = Visuals.Hex("7A90C6"), AmbientEquator = Visuals.Hex("B3A09A"), AmbientGround = Visuals.Hex("4E4644"),
            AmbientIntensity = 1, Bounce = Visuals.Hex("8C6A52"),
            FogColor = Visuals.Hex("B2A6B8"), FogDensity = .0047f, Reflections = 1, ProbeOffset = new Vector3(0, 1.4f, 0),
            Exposure = 0, Bloom = .45f, BloomThreshold = 1.1f, Saturation = 0, Contrast = 10, Temperature = 4, Vignette = .22f, LensDirt = .15f,
            Grain = .08f, Fringe = .03f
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

            // Stairwell box to climb, with a billboard frame you can hang from and the two posts that hold it up.
            Solid(root, "Cubo de escalera", new Vector3(-4.3f, 1.15f, 2.9f), new Vector3(2.8f, 2.3f, 2.6f));
            Solid(root, "Letrero", new Vector3(-4.3f, 3.45f, 3.6f), new Vector3(3.3f, SignBoard + .12f, .16f), layer: 0);
            foreach (float side in new[] { -1.4f, 1.4f })
                Solid(root, "Poste del letrero", new Vector3(-4.3f + side, 2.95f, 3.6f), new Vector3(.1f, 1.3f, .1f), layer: 0);

            // Water tank stand. The tanks are solid in their visible shape, straight ribbed sides under a domed lid, so
            // hands and feet don't sink into them and the lid can be stood on.
            Solid(root, "Base de tinacos", new Vector3(4.4f, 1f, 3.3f), new Vector3(2.6f, .12f, 1.4f));
            for (int i = 0; i < 2; i++)
                Hull("Tinaco", new Vector3(3.75f + i * 1.3f, 1.06f, 3.3f), TankHull(), TankScale);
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
            // The tank, drum and gas cylinder dressing the lower roof are as solid as the ones up top.
            Hull("Tinaco bajo", new Vector3(13.6f, -1.2f, 2), TankHull(), Vector3.one * LowerTankScale);
            Hull("Tambo fijo", new Vector3(14.1f, -.76f, -1.4f), MeshKit.Cylinder(12), new Vector3(.58f, .88f, .58f));
            Hull("Cilindro de gas", new Vector3(14.1f, -1.2f, .6f), GasHull(), Vector3.one, 0);

            // Blue plastic water drums and a wooden crate (visuals only differ from the original look).
            Material drum = Visuals.Enabled ? Visuals.Surface(Surfaces.PaintedMetal(Visuals.Hex("2A5FC4"), 25, 0, .05f), new Vector2(1, 1), null, .9f) : null;
            Material lid = Visuals.Enabled ? Visuals.Paint(Visuals.Hex("1E46A0"), .5f) : null;
            for (int i = 0; i < 2; i++)
                Drum(new Vector3(-1.5f + i * .9f, .42f, 1.6f + i * .4f), drum, lid);
            Material crate = Visuals.Enabled ? Visuals.Surface(Surfaces.Planks(Visuals.Hex("C99558"), Visuals.Hex("7A4E2B"), 4, 11), new Vector2(1, 1)) : null;
            Prop("Caja", new Vector3(1.8f, .36f, -2.4f), new Vector3(.72f, .72f, .72f), 4, crate);
        }

        private static Mesh drumMesh;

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
            // A ribbed 200 L plastic drum with its two screw caps.
            if (!drumMesh)
                drumMesh = MeshKit.Lathe("tambo-plastico", MeshKit.SmoothProfile(new[]
                {
                    new Vector2(-.42f, 0), new Vector2(-.42f, .24f), new Vector2(-.4f, .285f), new Vector2(-.3f, .29f), new Vector2(-.2f, .3f), new Vector2(-.15f, .29f),
                    new Vector2(.15f, .29f), new Vector2(.2f, .3f), new Vector2(.3f, .29f), new Vector2(.4f, .285f), new Vector2(.42f, .25f), new Vector2(.42f, 0)
                }, 3), 28);
            Visuals.Mesh("Tambo", drumMesh, visual, Vector3.zero, Vector3.one, paint);
            foreach (float x in new[] { -.13f, .13f })
                Visuals.Mesh("Tapón", MeshKit.Cylinder(10), visual, new Vector3(x, .425f, .05f), new Vector3(.07f, .03f, .07f), lid);
        }

        // A static convex solid in the shape of a round decor mesh, which boxes and capsules fit badly.
        private void Hull(string name, Vector3 position, Mesh shape, Vector3 scale, int layer = Arena.FloorLayer)
        {
            var host = new GameObject(name);
            host.transform.SetParent(root, false);
            host.transform.localPosition = position;
            host.transform.localScale = scale;
            host.layer = layer;
            var hull = host.AddComponent<MeshCollider>();
            hull.sharedMesh = shape;
            hull.convex = true;
        }

        // Outlines (height, radius) of AzoteaCity's tinaco and gas cylinder, coarse enough for a convex collider.
        private static Mesh TankHull() => MeshKit.Lathe("tinaco-solido", new[]
        {
            new Vector2(0, 0), new Vector2(0, .556f), new Vector2(1.22f, .556f), new Vector2(1.3f, .5f), new Vector2(1.37f, .41f),
            new Vector2(1.42f, .28f), new Vector2(1.5f, .24f), new Vector2(1.5f, 0)
        }, 16);

        private static Mesh GasHull() => MeshKit.Lathe("cilindro-gas-solido", new[]
        {
            new Vector2(0, 0), new Vector2(0, .18f), new Vector2(1.05f, .18f), new Vector2(1.2f, .12f), new Vector2(1.31f, .03f), new Vector2(1.31f, 0)
        }, 12);

        public override (Vector3 position, Vector3 facing) Spawn(int order, int count, float baseAngle)
        {
            float angle = Mathf.PI / 3 + order * (2 * Mathf.PI / count);
            var away = new Vector3(Mathf.Sin(angle) * 1.25f, 0, -Mathf.Cos(angle));
            return (away * 2f + new Vector3(.2f, 0, -.6f), -away.normalized);
        }

        public override void Step(float dt)
        {
            base.Step(dt);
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
            Animate();
        }

        internal override void FollowHost(float hostClock, float dt)
        {
            base.FollowHost(hostClock, dt);
            Animate();
        }

        // Cloth flaps harder before and during a gust; the streaks show the wind and the beacons blink.
        private void Animate()
        {
            float flap = Blowing ? 4 : Warning ? 2.2f : 1;
            foreach (var (cloth, phase) in clothes)
                cloth.localRotation = Quaternion.Euler(Mathf.Sin(clock * 1.7f * flap + phase) * 9 * flap + Mathf.Sin(clock * 3.1f + phase * 2) * 3, 0, 0);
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

        // ---------- Scenery ----------

        private Material steel, rust, cement, white, props2, plaster, cap;
        private static readonly Color[] Bits =
        {
            Visuals.Hex("F2F0EA"), Visuals.Hex("1E1E22"), Visuals.Hex("C8202C"), Visuals.Hex("2A55B8"), Visuals.Hex("F2C230"), Visuals.Hex("E8457E"),
            Visuals.Hex("1FA6A6"), Visuals.Hex("3A5A8A"), Visuals.Hex("F07A22"), Visuals.Hex("E8B830"), Visuals.Hex("8C8C90"), Visuals.Hex("D8C8A8"),
            Visuals.Hex("6A4A30"), Visuals.Hex("F4A6C8"), Visuals.Hex("B8733A"), Visuals.Hex("3A8A4A")
        };

        private static Vector2 Bit(int i) => Surfaces.PaletteCell(i);

        public override void BuildScenery()
        {
            Transform t = Group("Ciudad");
            gustStreaks = Effects.Gust(t);
            var batch = new Decor.Batch();
            var geo = new AzoteaGeoSet();
            steel = Visuals.Surface(Surfaces.PaintedMetal(Visuals.Hex("4A505A"), 28, .35f, .45f), new Vector2(1, 2));
            rust = Visuals.Surface(Surfaces.PaintedMetal(Visuals.Hex("6A3A22"), 27, .9f, .9f), new Vector2(1, 4));
            cement = Visuals.Surface(Surfaces.Concrete(Visuals.Hex("A8A298"), 12, .5f, .5f, 3), Vector2.one);
            cap = Visuals.Surface(Surfaces.Concrete(Visuals.Hex("C2BBB0"), 24, .5f, .25f, 2), Vector2.one);
            white = Visuals.Paint(Visuals.Hex("D6D2C8"), .4f);
            props2 = Visuals.Palette(Surfaces.Palette(Bits, "azotea-techo"), .4f);
            // Our building is painted bone white; the render is chipped and streaked.
            plaster = Visuals.Surface(AzoteaKit.Stucco(1), Vector2.one, new Color(1, .97f, .9f), 1, 1.3f);

            float mark = Time.realtimeSinceStartup;
            void Phase(string name)
            {
                if (Surfaces.Profile)
                    Debug.Log($"GANGFIGHT_PHASE {(Time.realtimeSinceStartup - mark) * 1000:F0}ms {name}");
                mark = Time.realtimeSinceStartup;
            }
            BuildRoof(t, geo, batch);
            BuildStairwell(t, geo, batch);
            BuildTanks(t, geo, batch);
            BuildClutter(t, geo, batch);
            BuildLowerRoof(t, geo, batch);
            geo.Build(t, "Azotea", true);
            batch.Build(t, "Azotea");
            Phase("azotea");

            var city = new AzoteaCity(t);
            city.Reserve(new Rect(-6.5f, -5, 13, 10));
            city.Reserve(new Rect(6.5f, -22, 2.2f, 27));
            city.Reserve(new Rect(8.7f, -14, 13.3f, 19));
            city.Reserve(new Rect(-34, 19, 20, 47.5f));
            // Our building, ten floors of bone-white render with grilled windows and shops on the street side.
            city.Special(-6.5f, -5, 6.5f, 5, 0, 10, 3, 1, 1, true, true, default, new[] { false, false, true, false });
            // Across the alley: a seven-floor building whose roof carries the two-floor room we fight on.
            city.Special(8.7f, -14, 22, 5, -9, 7, 7, 0, 1, false, true, new Rect(8.4f, -3.4f, 6.7f, 6.8f), new[] { false, false, false, true });
            city.Special(8.72f, -3, 14.7f, 3, -1.7f, 2, 7, 0, 0, true, false, default, new[] { false, false, true, false }, -9, false);
            city.Build();
            Phase("ciudad");
            beacons.AddRange(city.Beacons);
            BuildMural(t);
            BuildAir(t);
            Phase("aire");
        }

        // The roof map, the parapets with their capping and the waterproofing turned up at their foot, and the
        // corner columns with rebar left for the next floor.
        private void BuildRoof(Transform t, AzoteaGeoSet geo, Decor.Batch batch)
        {
            Material roof = Visuals.Surface(AzoteaKit.RoofPlan(), Vector2.one, null, 1, 1.4f);
            geo[roof].Quad(new Vector3(-Width / 2, 0, -Depth / 2), new Vector3(Width / 2, 0, -Depth / 2), new Vector3(Width / 2, 0, Depth / 2),
                new Vector3(-Width / 2, 0, Depth / 2), Vector2.zero, Vector2.one);
            Material coat = Visuals.Surface(AzoteaKit.RoofCoat(), new Vector2(2, 2), Visuals.Hex("C68A76"), 1, 1.2f);
            Mesh fillet = MeshKit.Extrude("chaflan", new[] { new Vector2(0, 0), new Vector2(.1f, 0), new Vector2(0, .1f) }, 1, .5f);
            void Wall(Vector3 center, Vector3 size, Vector3 inward)
            {
                geo[plaster].Box(center + Vector3.down * .025f, size - new Vector3(0, .05f, 0), Quaternion.identity, 5, new Vector2(.3f, .6f), 4);
                geo[cap].Box(center + Vector3.up * (size.y / 2 - .025f), new Vector3(size.x + .06f, .05f, size.z + .06f), Quaternion.identity, 2, Vector2.zero, 4);
                // The waterproofing turns up the inner face on a little fillet (local X points into the roof).
                bool alongX = size.x > size.z;
                float length = alongX ? size.x - .5f : size.z - .5f;
                Vector3 foot = center + inward * (alongX ? size.z / 2 : size.x / 2) + Vector3.down * size.y / 2;
                Quaternion face = Quaternion.LookRotation(alongX ? Vector3.right : Vector3.forward, Vector3.up);
                float side = Vector3.Dot(inward, face * Vector3.right) > 0 ? 1 : -1;
                geo[coat].Add(fillet, Matrix4x4.TRS(foot, face, new Vector3(side, 1, length)), Vector2.one, Vector2.zero);
            }
            Wall(new Vector3(0, Parapet / 2, Depth / 2 - .125f), new Vector3(Width, Parapet, .25f), Vector3.back);
            Wall(new Vector3(0, Parapet / 2, -Depth / 2 + .125f), new Vector3(Width, Parapet, .25f), Vector3.forward);
            Wall(new Vector3(-Width / 2 + .125f, Parapet / 2, 0), new Vector3(.25f, Parapet, Depth), Vector3.right);
            Wall(new Vector3(Width / 2 - .125f, Parapet / 2, .85f + 2.075f), new Vector3(.25f, Parapet, 4.15f), Vector3.left);
            Wall(new Vector3(Width / 2 - .125f, Parapet / 2, -.85f - 2.075f), new Vector3(.25f, Parapet, 4.15f), Vector3.left);
            // Rebar sticking out of the corner columns for the next floor, the way it always is.
            foreach (var corner in new[] { new Vector3(-Width / 2 + .13f, 0, Depth / 2 - .13f), new Vector3(-Width / 2 + .13f, 0, -Depth / 2 + .13f),
                         new Vector3(Width / 2 - .13f, 0, -Depth / 2 + .13f), new Vector3(Width / 2 - .13f, 0, Depth / 2 - .13f) })
            {
                geo[cement].Box(corner + Vector3.up * .32f, new Vector3(.3f, .64f, .3f), Quaternion.identity, 2, new Vector2(corner.x, corner.z) * .1f, 4);
                for (int r = 0; r < 4; r++)
                {
                    var offset = new Vector3((r % 2) * .16f - .08f, 0, (r / 2) * .16f - .08f);
                    var path = new[] { Vector3.zero, Vector3.up * .5f, Vector3.up * .9f + offset * .6f, Vector3.up * 1.1f + offset * 1.6f };
                    geo[rust].Add(MeshKit.Tube($"varilla{r}", path, .009f, 5), corner + offset + Vector3.up * .64f, Quaternion.identity, Vector3.one);
                }
                // An upturned bottle on one of the rods, against the rain. Its mesh key is its own: the trajineras build
                // a "botella" of another size, and whichever stage loads first would set the shape for both.
                if (corner.x < 0 && corner.z > 0)
                    geo[props2].Add(MeshKit.Lathe("botella-azotea", MeshKit.SmoothProfile(new[] { new Vector2(0, 0), new Vector2(.02f, .035f), new Vector2(.14f, .035f),
                        new Vector2(.19f, .015f), new Vector2(.24f, .012f), new Vector2(.25f, 0) }), 10), Matrix4x4.TRS(corner + new Vector3(-.08f, 1.12f, .08f), Quaternion.Euler(180, 0, 0),
                        Vector3.one), Vector2.zero, Bit(2));
            }
        }

        private void BuildStairwell(Transform t, AzoteaGeoSet geo, Decor.Batch batch)
        {
            // Indigo-blue render, peeling to cement at the bottom.
            Material stucco = Visuals.Surface(AzoteaKit.Stucco(2), Vector2.one, Visuals.Hex("5576B4"), 1, 1.3f);
            Material door = Visuals.Surface(Surfaces.PaintedMetal(Visuals.Hex("2F6656"), 33, .18f, .12f), new Vector2(.6f, .6f));
            geo[stucco].Box(new Vector3(-4.3f, 1.15f, 2.9f), new Vector3(2.8f, 2.3f, 2.6f), Quaternion.identity, 5, new Vector2(.2f, .1f), 4);
            geo[cap].Box(new Vector3(-4.3f, 2.26f, 2.9f), new Vector3(3, .1f, 2.8f), Quaternion.identity, 2, Vector2.zero);
            geo[cement].Box(new Vector3(-4.3f, .02f, 1.55f), new Vector3(1.3f, .04f, .14f), Quaternion.identity, 2, Vector2.zero, 4);
            // Steel door in a frame, with a louver, a handle and a bare bulb over it.
            geo[door].Box(new Vector3(-4.3f, 1.02f, 1.585f), new Vector3(.95f, 1.9f, .05f), Quaternion.identity, 0, Vector2.zero);
            geo[steel].Box(new Vector3(-4.3f, 1.98f, 1.575f), new Vector3(1.1f, .07f, .07f), Quaternion.identity, 0, Vector2.zero);
            foreach (float side in new[] { -.51f, .51f })
                geo[steel].Box(new Vector3(-4.3f + side, 1.02f, 1.575f), new Vector3(.07f, 1.95f, .07f), Quaternion.identity, 0, Vector2.zero);
            for (int i = 0; i < 6; i++)
                geo[steel].Box(new Vector3(-4.3f, .3f + i * .07f, 1.555f), new Vector3(.6f, .025f, .03f), Quaternion.Euler(30, 0, 0), 0, Vector2.zero);
            Visuals.Mesh("Manija", MeshKit.Sphere(8, 6), t, new Vector3(-3.95f, .98f, 1.54f), Vector3.one * .06f, Visuals.Paint(Visuals.Hex("C8B26A"), .7f, .9f));
            Visuals.Mesh("Foco de puerta", MeshKit.Sphere(12, 8), t, new Vector3(-4.3f, 2.1f, 1.5f), Vector3.one * .12f, Visuals.Glow(Visuals.Hex("FFD9A0"), 5), false);
            Light(t, "Luz de puerta", new Vector3(-4.3f, 1.95f, 1.2f), Visuals.Hex("FFC27A"), 1.6f, 5);
            // Electric meter box and conduit, and a yellow gas pipe from the cylinder to the boiler behind the stairwell.
            geo[white].Box(new Vector3(-3.25f, 1.35f, 1.575f), new Vector3(.3f, .4f, .1f), Quaternion.identity, 0, Vector2.zero);
            geo[props2].Add(MeshKit.Tube("tubo-luz", new[] { new Vector3(-3.25f, 1.55f, 1.56f), new Vector3(-3.25f, 2.2f, 1.56f), new Vector3(-3.25f, 2.24f, 1.7f) }, .015f, 5),
                Matrix4x4.identity, Vector2.zero, Bit(10));
            geo[props2].Add(MeshKit.Tube("tubo-gas-calentador", new[] { new Vector3(-2.75f, 1.32f, 4.55f), new Vector3(-2.75f, 1.45f, 4.42f),
                new Vector3(-3.13f, 1.45f, 4.42f) }, .016f, 5), Matrix4x4.identity, Vector2.zero, Bit(4));
            // A small barred window on the side.
            Box(t, "Ventana", new Vector3(-5.71f, 1.5f, 2.9f), new Vector3(.04f, .6f, .8f), Visuals.Glass(new Color(.12f, .14f, .18f, .85f)), .01f);
            for (int i = 0; i < 4; i++)
                batch.Add(MeshKit.Cylinder(6), steel, new Vector3(-5.74f, 1.5f, 2.6f + i * .2f), Quaternion.identity, new Vector3(.02f, .62f, .02f));
            // Rebar on the stairwell slab too.
            foreach (Vector3 c in new[] { new Vector3(-5.6f, 2.3f, 1.7f), new Vector3(-3.0f, 2.3f, 4.1f) })
                for (int r = 0; r < 3; r++)
                    geo[rust].Add(MeshKit.Tube($"varilla-cubo{r}", new[] { Vector3.zero, Vector3.up * .35f + Vector3.right * .02f * r, Vector3.up * .55f + new Vector3(.05f, 0, .04f) * r },
                        .008f, 4), c + new Vector3(r * .07f, 0, 0), Quaternion.identity, Vector3.one);
            // The taco sign: painted steel board with neon letters on two posts.
            for (int side = -1; side <= 1; side += 2)
                geo[steel].Box(new Vector3(-4.3f + side * 1.4f, 2.95f, 3.6f), new Vector3(.1f, 1.3f, .1f), Quaternion.identity, 0, Vector2.zero);
            var neon = TextureKit.Sign("TACOS EL GÜERO", Visuals.Hex("1C1420"), Visuals.Hex("FF4FA3"), true, 12);
            Material sign = Visuals.Textured(neon.albedo, Color.white, .3f, 0, null, neon.emission, Color.white * 4f);
            // Board and frame use the same height as the collider built headless in Build.
            Box(t, "Letrero", new Vector3(-4.3f, 3.45f, 3.6f), new Vector3(3.2f, SignBoard, .12f), sign, .03f, null, 0, true, 2);
            geo[steel].Box(new Vector3(-4.3f, 3.45f + SignBoard / 2 + .03f, 3.6f), new Vector3(3.3f, .06f, .16f), Quaternion.identity, 0, Vector2.zero);
            geo[steel].Box(new Vector3(-4.3f, 3.45f - SignBoard / 2 - .03f, 3.6f), new Vector3(3.3f, .06f, .16f), Quaternion.identity, 0, Vector2.zero);
            Light(t, "Neón", new Vector3(-4.3f, 3.45f, 3.1f), Visuals.Hex("FF4FA3"), .5f, 3);
            // Bougainvillea spilling over the stairwell.
            Material flowers = Visuals.Foliage(Surfaces.Leaves(Visuals.Hex("8E1A5C"), Visuals.Hex("F04AA8"), 64), Color.white);
            Material leaves = Decor.Leaves(0);
            // It climbs from a big pot at the back corner and over the slab edge; at the front it hangs above head height
            // instead of out over the roof where people fight.
            Vector3[] spots =
            {
                new(-5.55f, 2.45f, 3.9f), new(-5.45f, 2.5f, 3.2f), new(-5.5f, 2.45f, 2.5f), new(-5.4f, 2.42f, 1.85f), new(-5.45f, 2.25f, 1.52f),
                new(-5.1f, 2.3f, 1.58f), new(-4.85f, 2.48f, 3.95f), new(-5.85f, 1.6f, 4.35f), new(-5.9f, .8f, 4.4f)
            };
            for (int i = 0; i < spots.Length; i++)
                batch.Add(MeshKit.Foliage($"bugambilia{i % 4}", 700 + i % 4, 24, .5f, .9f, .5f, 3, .6f), i % 4 == 3 ? leaves : flowers, spots[i],
                    Quaternion.Euler(0, i * 50, 0), Vector3.one * (.85f + (i % 3) * .12f), false);
            batch.Add(MeshKit.Tube("tronco-bugambilia", new[] { new Vector3(-5.95f, .3f, 4.45f), new Vector3(-5.85f, 1.4f, 4.3f), new Vector3(-5.6f, 2.35f, 4.0f),
                new Vector3(-5.5f, 2.4f, 2.8f), new Vector3(-5.45f, 2.38f, 1.7f) }, .03f, 5, .015f), Visuals.Surface(Surfaces.Bark(Visuals.Hex("5E4A3E"), 42), new Vector2(1, 2)),
                Vector3.zero, Quaternion.identity, Vector3.one);
            Decor.PottedPlant(batch, Visuals.Surface(Surfaces.Concrete(Visuals.Hex("B4603A"), 92, .3f, .2f, 1), Vector2.one, null, .7f), flowers,
                new Vector3(-5.98f, 0, 4.47f), .55f, 22);
        }

        private void BuildTanks(Transform t, AzoteaGeoSet geo, Decor.Batch batch)
        {
            Material tank = Visuals.Surface(Surfaces.Concrete(Visuals.Hex("232327"), 61, .35f, 0, 1.2f), new Vector2(1, 1), null, .9f);
            Material stand = Visuals.Surface(Surfaces.PaintedMetal(Visuals.Hex("5E6470"), 34, .4f, .55f, 8), new Vector2(1, 1));
            geo[stand].Box(new Vector3(4.4f, 1f, 3.3f), new Vector3(2.6f, .12f, 1.4f), Quaternion.identity, 0, Vector2.zero);
            foreach (float x in new[] { 3.25f, 5.55f })
                foreach (float z in new[] { 2.75f, 3.85f })
                {
                    geo[stand].Box(new Vector3(x, .47f, z), new Vector3(.1f, .94f, .1f), Quaternion.identity, 0, Vector2.zero);
                    geo[cement].Box(new Vector3(x, .03f, z), new Vector3(.22f, .06f, .22f), Quaternion.identity, 2, Vector2.zero, 4);
                }
            foreach (float z in new[] { 2.75f, 3.85f })
                geo[stand].Box(new Vector3(4.4f, .35f, z), new Vector3(2.3f, .06f, .06f), Quaternion.identity, 0, Vector2.zero);
            // Ribbed black tanks sized to their colliders.
            Mesh tinaco = AzoteaCity.TinacoMesh(true);
            for (int i = 0; i < 2; i++)
            {
                var foot = new Vector3(3.75f + i * 1.3f, 1.06f, 3.3f);
                geo[tank].Add(tinaco, foot, Quaternion.Euler(0, i * 70 + 20, 0), TankScale);
                geo[props2].Add(MeshKit.Cylinder(8), Matrix4x4.TRS(foot + new Vector3(.4f, .95f, -.25f), Quaternion.identity, new Vector3(.05f, .5f, .05f)), Vector2.zero, Bit(0));
            }
            // Plumbing down to the roof and into the stairwell.
            Material copper = Visuals.Paint(Visuals.Hex("B8733A"), .6f, .8f);
            geo[white].Add(MeshKit.Tube("tubo-tinaco", new[]
            {
                new Vector3(3.75f, 1.15f, 3.3f), new Vector3(3.75f, .9f, 3.3f), new Vector3(3.75f, .08f, 3.3f), new Vector3(1, .08f, 3.9f), new Vector3(-2.9f, .08f, 3.9f),
                new Vector3(-2.9f, 1.2f, 3.9f)
            }, .04f, 8), Vector3.zero, Quaternion.identity, Vector3.one);
            geo[copper].Add(MeshKit.Tube("tubo-cobre", new[] { new Vector3(5.05f, 1.15f, 3.3f), new Vector3(5.05f, .1f, 3.6f), new Vector3(6.2f, .1f, 3.6f) }, .025f, 6),
                Vector3.zero, Quaternion.identity, Vector3.one);
            // A white gas cylinder chained by the stairwell, and the boiler with its flue on the stairwell's back wall:
            // in the gap behind it there is nothing to walk into, out on the roof there was.
            Material gas = Visuals.Paint(Visuals.Hex("CFCDC6"), .42f, .1f);
            geo[gas].Add(AzoteaCity.GasCylinder(), new Vector3(-2.75f, 0, 4.55f), Quaternion.identity, Vector3.one);
            geo[copper].Add(MeshKit.Cylinder(10), new Vector3(-2.75f, 1.34f, 4.55f), Quaternion.identity, new Vector3(.08f, .1f, .08f));
            var boiler = new Vector3(-3.3f, 1.3f, 4.35f);
            geo[white].Box(boiler, new Vector3(.35f, .7f, .3f), Quaternion.identity, 0, Vector2.zero);
            geo[props2].Add(AzoteaKit.SimpleBox(), Matrix4x4.TRS(boiler + new Vector3(0, -.18f, .155f), Quaternion.identity, new Vector3(.16f, .12f, .01f)), Vector2.zero,
                Bit(1));
            // The flue clears the stairwell's slab, which overhangs the back wall by 10 cm.
            geo[steel].Add(MeshKit.Cylinder(8), boiler + new Vector3(0, .7f, .03f), Quaternion.identity, new Vector3(.1f, .7f, .1f));
            geo[steel].Add(MeshKit.Cylinder(8, true, 1.6f), boiler + new Vector3(0, 1.1f, .03f), Quaternion.identity, new Vector3(.16f, .1f, .16f));
        }

        private void BuildClutter(Transform t, AzoteaGeoSet geo, Decor.Batch batch)
        {
            Material plastic = Visuals.Paint(Visuals.Hex("C8202C"), .5f);
            Material clay = Visuals.Surface(Surfaces.Concrete(Visuals.Hex("B4603A"), 92, .3f, .2f, 1), new Vector2(1, 1), null, .7f);
            Material leaves = Decor.Leaves(1);
            // Antenna mast with a TV antenna, guy wires and its cable running down.
            geo[steel].Box(new Vector3(5.5f, 2.25f, -3.9f), new Vector3(.12f, 4.5f, .12f), Quaternion.identity, 0, Vector2.zero);
            foreach (float height in new[] { 2.1f, 3.1f, 4f })
                geo[steel].Box(new Vector3(5.5f, height, -3.9f), new Vector3(1.3f, .08f, .08f), Quaternion.identity, 0, Vector2.zero);
            geo[steel].Add(MeshKit.Cylinder(6), new Vector3(5.5f, 4.5f, -3.9f), Quaternion.Euler(90, 20, 0), new Vector3(.035f, 1.5f, .035f));
            for (int i = 0; i < 7; i++)
                geo[steel].Add(MeshKit.Cylinder(5), new Vector3(5.5f, 4.5f, -3.9f) + Quaternion.Euler(0, 20, 0) * new Vector3(0, 0, -.66f + i * .22f), Quaternion.Euler(0, 20, 90),
                    new Vector3(.018f, .85f - i * .07f, .018f));
            Material wire = Visuals.Paint(Visuals.Hex("141416"), .3f);
            // The guy wires are anchored at the foot of the parapets, so none of them cuts across the roof.
            Vector3[] anchors = { new(4.2f, .05f, -4.6f), new(6.2f, .05f, -2.4f), new(6.2f, .05f, -4.6f) };
            for (int i = 0; i < anchors.Length; i++)
                Decor.Cable(batch, wire, $"viento-antena{i}", new Vector3(5.5f, 3.6f, -3.9f), anchors[i], .02f, .005f);
            geo[wire].Add(MeshKit.Tube("cable-antena", new[] { new Vector3(5.56f, 4.4f, -3.86f), new Vector3(5.56f, .03f, -3.86f), new Vector3(4.5f, .03f, -4.62f),
                new Vector3(.5f, .03f, -4.62f) }, .008f, 4), Vector3.zero, Quaternion.identity, Vector3.one);
            // The laundry sink (lavadero) where the air conditioner used to be: a ribbed washboard, a basin of water,
            // a tap off the parapet, the pink soap bar and a scrub brush.
            geo[cement].Box(new Vector3(-1.6f, .32f, -4.3f), new Vector3(.95f, .64f, .5f), Quaternion.identity, 2, Vector2.zero, 4);
            // Washboard half: a slab with ribs. Basin half: a rim around a pool of soapy water.
            geo[cement].Box(new Vector3(-1.86f, .7f, -4.3f), new Vector3(.58f, .12f, .7f), Quaternion.identity, 2, Vector2.zero, 4);
            for (int i = 0; i < 9; i++)
                geo[cement].Box(new Vector3(-2.08f + i * .052f, .765f, -4.33f), new Vector3(.025f, .012f, .52f), Quaternion.identity, 2, Vector2.zero, 4);
            geo[cement].Box(new Vector3(-1.31f, .66f, -4.3f), new Vector3(.52f, .04f, .7f), Quaternion.identity, 2, Vector2.zero, 4);
            foreach (var (c, size) in new[] { (new Vector3(-1.31f, .71f, -3.98f), new Vector3(.52f, .1f, .06f)), (new Vector3(-1.31f, .71f, -4.62f), new Vector3(.52f, .1f, .06f)),
                         (new Vector3(-1.08f, .71f, -4.3f), new Vector3(.06f, .1f, .58f)) })
                geo[cement].Box(c, size, Quaternion.identity, 2, Vector2.zero, 4);
            geo[Visuals.Paint(Visuals.Hex("4A6670"), .96f)].Box(new Vector3(-1.32f, .725f, -4.3f), new Vector3(.46f, .01f, .58f), Quaternion.identity, 0, Vector2.zero);
            geo[props2].Add(MeshKit.RoundedBox(new Vector3(.12f, .04f, .07f), .015f, 1), Matrix4x4.TRS(new Vector3(-1.9f, .79f, -4.12f), Quaternion.Euler(0, 20, 0), Vector3.one),
                Vector2.zero, Bit(13));
            geo[props2].Add(MeshKit.RoundedBox(new Vector3(.16f, .04f, .06f), .015f, 1), Matrix4x4.TRS(new Vector3(-2.1f, .79f, -4.45f), Quaternion.Euler(0, -30, 0), Vector3.one),
                Vector2.zero, Bit(4));
            geo[steel].Add(MeshKit.Tube("llave-lavadero", new[] { new Vector3(-1.3f, .62f, -4.75f), new Vector3(-1.3f, 1.0f, -4.75f), new Vector3(-1.3f, 1.02f, -4.55f),
                new Vector3(-1.3f, .94f, -4.5f) }, .015f, 5), Vector3.zero, Quaternion.identity, Vector3.one);
            // Satellite dish on the parapet corner.
            geo[white].Add(AzoteaCity.DishMesh(), new Vector3(-6.1f, 1.05f, -4.6f), Quaternion.Euler(-60, 30, 0), Vector3.one * 1.6f);
            geo[steel].Add(MeshKit.Cylinder(8), new Vector3(-6.1f, .7f, -4.6f), Quaternion.identity, new Vector3(.05f, .7f, .05f));
            // Clothesline swaying in the evening breeze: a shirt, jeans, a towel, a dress and a luchador mask.
            geo[steel].Add(MeshKit.Cylinder(10), new Vector3(-5.9f, .9f, -1.2f), Quaternion.identity, new Vector3(.06f, 1.8f, .06f));
            geo[steel].Add(MeshKit.Cylinder(10), new Vector3(-5.9f, .9f, -4.4f), Quaternion.identity, new Vector3(.06f, 1.8f, .06f));
            Decor.Cable(batch, Visuals.Paint(Visuals.Hex("F5F5F5"), .2f), "tendedero", new Vector3(-5.9f, 1.76f, -1.2f), new Vector3(-5.9f, 1.76f, -4.4f), .06f, .008f);
            BuildLaundry(t, plastic);
            // Plastic chairs, a stool and potted plants along the parapets, out of the way of the fight.
            Decor.PlasticChair(batch, plastic, new Vector3(-2.6f, 0, -4.2f), 160);
            Decor.PlasticChair(batch, plastic, new Vector3(1.0f, 0, 4.3f), 20);
            for (int i = 0; i < 5; i++)
                Decor.PottedPlant(batch, clay, i == 2 ? Decor.Leaves(0) : leaves, new Vector3(-1.2f + i * .7f, 0, 4.55f), .55f + (i % 2) * .15f, i + 3);
            Decor.PottedPlant(batch, clay, leaves, new Vector3(-6.0f, 0, .4f), .7f, 8);
            Decor.PottedPlant(batch, clay, leaves, new Vector3(2.4f, 0, -4.55f), .6f, 9);
            // Old paint buckets used as planters.
            foreach (var (p, c) in new[] { (new Vector3(-6.02f, 0, -.55f), 0), (new Vector3(3.0f, 0, -4.6f), 3) })
            {
                geo[props2].Add(MeshKit.Cylinder(14), Matrix4x4.TRS(p + Vector3.up * .19f, Quaternion.identity, new Vector3(.3f, .38f, .3f)), Vector2.zero, Bit(c));
                Decor.PottedPlant(batch, clay, leaves, p + Vector3.up * .3f, .01f, 12 + c);
            }
            // Buckets, a broom against the stairwell, bricks and blocks for the next floor.
            Material bucket = Visuals.Paint(Visuals.Hex("2E6FD8"), .45f);
            Visuals.Mesh("Cubeta", MeshKit.Cylinder(16, true, 1.2f), t, new Vector3(3.6f, .17f, -4.45f), new Vector3(.28f, .34f, .28f), bucket);
            geo[props2].Add(MeshKit.Cylinder(6), Matrix4x4.TRS(new Vector3(-2.88f, .7f, 2.1f), Quaternion.Euler(0, 0, -14), new Vector3(.03f, 1.3f, .03f)), Vector2.zero, Bit(12));
            geo[props2].Add(MeshKit.RoundedBox(new Vector3(.3f, .12f, .08f), .02f, 1), Matrix4x4.TRS(new Vector3(-2.72f, .07f, 2.1f), Quaternion.Euler(0, 90, -14), Vector3.one),
                Vector2.zero, Bit(4));
            Material brick = Visuals.Surface(AzoteaKit.Brick(), new Vector2(.2f, .2f));
            for (int i = 0; i < 9; i++)
                batch.Add(MeshKit.RoundedBox(new Vector3(.24f, .07f, .12f), .01f, 1), brick, new Vector3(4.2f + (i % 3) * .25f, .04f + (i / 3) * .07f, -4.5f),
                    Quaternion.Euler(0, (i % 2) * 6, 0), Vector3.one);
            // The blocks are stacked under the tank stand, between its pipes, where nobody walks.
            Material block = Visuals.Surface(AzoteaKit.Block(), Vector2.one);
            for (int i = 0; i < 6; i++)
                geo[block].Box(new Vector3(4.2f + (i % 2) * .42f, .1f + (i / 2) * .2f, 3.3f), new Vector3(.4f, .2f, .2f), Quaternion.Euler(0, (i % 3) * 3, 0), 2.4f,
                    new Vector2(i * .1f, 0));
            // The tangle of power and phone cables from the pole at the corner.
            var pole = new Vector3(8.6f, -2, -6.5f);
            Visuals.Mesh("Poste de luz", MeshKit.Cylinder(12, true, .7f), t, pole + Vector3.up * 1.5f, new Vector3(.32f, 16, .32f),
                Visuals.Surface(Surfaces.Concrete(Visuals.Hex("9A948C"), 12, .5f, .5f, 3), new Vector2(1, 6)));
            geo[steel].Box(pole + new Vector3(0, 7.9f, -.35f), new Vector3(.5f, .8f, .45f), Quaternion.identity, 0, Vector2.zero);
            geo[steel].Box(pole + new Vector3(0, 9.0f, 0), new Vector3(1.6f, .1f, .1f), Quaternion.identity, 0, Vector2.zero);
            for (int i = 0; i < 6; i++)
            {
                Vector3 a = pole + new Vector3(0, 8.6f + (i % 3) * .25f, (i / 3) * .2f);
                Vector3 b = i < 3 ? new Vector3(6.3f, .6f + i * .1f, -4.9f + i * .2f) : new Vector3(14.7f, -.7f, -2.6f + i * .3f);
                Decor.Cable(batch, wire, $"cable{i}", a, b, .6f + i * .15f, .01f);
            }
            Decor.Cable(batch, wire, "cable-lejos", pole + Vector3.up * 8.8f, new Vector3(-30, 6, -40), 3, .012f);
            Decor.Cable(batch, wire, "cable-calle", pole + Vector3.up * 8.7f, new Vector3(9, -6, 30), 2.5f, .012f);
            // Both street cables run down the alley, 1.5 m clear of our roof and about 2 m over the head of anyone on the
            // plank, never across the roof where people fight.
            Decor.Cable(batch, wire, "cable-calle2", pole + Vector3.up * 8.9f, new Vector3(6.8f, -4.5f, 30), 3, .012f);
        }

        // Five garments on pegs that the gusts flap.
        private void BuildLaundry(Transform t, Material peg)
        {
            Material Cloth(string a, string b, int stripes) => Visuals.Textured(TextureKit.Stripes(Visuals.Hex(a), Visuals.Hex(b), stripes), Color.white, .12f);
            Material shirt = Cloth("F0EEE8", "E2DED6", 24), jeans = Cloth("3A5A8A", "34527E", 40), towel = Cloth("F07AAE", "F6D6E4", 8), dress = Cloth("F2C230", "EBB824", 30);
            Texture2D maskArt = AzoteaKit.Poster("mascara-tendedero", 128, 128, (u, v) =>
            {
                AzoteaKit.MaskShape(new Vector2(u * 2 - 1, v * 2 - 1), out float mask, out float holes, out float trim);
                Color c = Color.Lerp(AzoteaKit.Hx("C8202C"), AzoteaKit.Hx("F2C230"), trim);
                c = Color.Lerp(c, AzoteaKit.Hx("2A1A1A"), holes);
                c.a = Mathf.Max(mask, .0f);
                return c;
            });
            Material maskCloth = Visuals.Foliage(maskArt, Color.white, .5f);
            for (int i = 0; i < 5; i++)
            {
                var pivot = new GameObject("Ropa").transform;
                pivot.SetParent(t, false);
                pivot.localPosition = new Vector3(-5.9f, 1.72f, -1.6f - i * .6f);
                Quaternion side = Quaternion.Euler(0, 90, 0);
                switch (i)
                {
                    case 0: // T-shirt: body and sleeves
                        Visuals.Mesh("Playera", MeshKit.RoundedBox(new Vector3(.03f, .58f, .42f), .01f), pivot, new Vector3(0, -.33f, 0), Vector3.one, shirt);
                        Visuals.Mesh("Manga", MeshKit.RoundedBox(new Vector3(.03f, .16f, .62f), .01f), pivot, new Vector3(0, -.12f, 0), Vector3.one, shirt);
                        break;
                    case 1: // Jeans: waistband and two legs
                        Visuals.Mesh("Pantalón", MeshKit.RoundedBox(new Vector3(.035f, .2f, .4f), .01f), pivot, new Vector3(0, -.12f, 0), Vector3.one, jeans);
                        foreach (float z in new[] { -.1f, .1f })
                            Visuals.Mesh("Pierna", MeshKit.RoundedBox(new Vector3(.03f, .72f, .17f), .01f), pivot, new Vector3(0, -.55f, z), Quaternion.Euler(z * 20, 0, 0), Vector3.one,
                                jeans);
                        break;
                    case 2:
                        Visuals.Mesh("Toalla", MeshKit.RoundedBox(new Vector3(.025f, .7f, .5f), .01f), pivot, new Vector3(0, -.36f, 0), Vector3.one, towel);
                        break;
                    case 3:
                        Visuals.Mesh("Vestido", MeshKit.Lathe("vestido", new[] { new Vector2(-.85f, 0), new Vector2(-.84f, .26f), new Vector2(-.4f, .17f), new Vector2(-.1f, .14f),
                            new Vector2(0, .12f), new Vector2(.01f, 0) }, 14, .18f), pivot, new Vector3(0, -.02f, 0), side, Vector3.one, dress);
                        break;
                    default:
                        Visuals.Mesh("Máscara", MeshKit.Quad(), pivot, new Vector3(0, -.2f, 0), side, new Vector3(.32f, .38f, 1), maskCloth);
                        break;
                }
                foreach (float z in new[] { -.15f, .15f })
                    Visuals.Mesh("Pinza", MeshKit.RoundedBox(new Vector3(.03f, .06f, .02f), .005f), pivot, new Vector3(0, -.02f, i == 4 ? z * .4f : z), Vector3.one, peg, false);
                clothes.Add((pivot, i * 1.3f));
            }
        }

        private void BuildLowerRoof(Transform t, AzoteaGeoSet geo, Decor.Batch batch)
        {
            Material coat = Visuals.Surface(AzoteaKit.RoofCoat(), Vector2.one, new Color(1, .99f, .97f), 1, 1.2f);
            Material wall = Visuals.Surface(AzoteaKit.Stucco(1), Vector2.one, new Color(.86f, .74f, .92f), 1, 1.2f);
            geo[coat].Quad(new Vector3(8.7f, -1.2f, -3), new Vector3(14.7f, -1.2f, -3), new Vector3(14.7f, -1.2f, 3), new Vector3(8.7f, -1.2f, 3),
                new Vector2(8.7f, -3) / 4, new Vector2(14.7f, 3) / 4);
            geo[cement].Box(new Vector3(11.7f, -1.45f, 0), new Vector3(6.04f, .5f, 6.04f), Quaternion.identity, 2, Vector2.zero, 4 | 8);
            geo[wall].Box(new Vector3(14.58f, -1, 0), new Vector3(.25f, .4f, 6), Quaternion.identity, 5, Vector2.zero, 4);
            geo[wall].Box(new Vector3(11.5775f, -1, 2.88f), new Vector3(5.755f, .4f, .25f), Quaternion.identity, 5, Vector2.zero, 4 | 2);
            geo[wall].Box(new Vector3(11.5775f, -1, -2.88f), new Vector3(5.755f, .4f, .25f), Quaternion.identity, 5, Vector2.zero, 4 | 2);
            geo[cap].Box(new Vector3(14.58f, -.775f, 0), new Vector3(.29f, .05f, 6.04f), Quaternion.identity, 2, Vector2.zero, 4);
            geo[cap].Box(new Vector3(11.5675f, -.775f, 2.88f), new Vector3(5.735f, .05f, .29f), Quaternion.identity, 2, Vector2.zero, 4);
            geo[cap].Box(new Vector3(11.5675f, -.775f, -2.88f), new Vector3(5.735f, .05f, .29f), Quaternion.identity, 2, Vector2.zero, 4);
            float slope = Mathf.Atan2(1.2f, 2.2f) * Mathf.Rad2Deg;
            Material plank = Visuals.Surface(Surfaces.Planks(Visuals.Hex("B98A58"), Visuals.Hex("6E4A2B"), 1, 3), new Vector2(1.6f, 1));
            Visuals.Mesh("Tablón", MeshKit.RoundedBox(new Vector3(3.2f, .1f, .56f), .02f, 2, 2), t, new Vector3(7.6f, -.55f, 0), Quaternion.Euler(0, 0, -slope),
                Vector3.one, plank);
            Material black = Visuals.Surface(Surfaces.Concrete(Visuals.Hex("232327"), 61, .35f, 0, 1.2f), new Vector2(1, 1), null, .9f);
            geo[black].Add(AzoteaCity.TinacoMesh(true), new Vector3(13.6f, -1.2f, 2), Quaternion.Euler(0, 40, 0), Vector3.one * LowerTankScale);
            Decor.PottedPlant(batch, Visuals.Surface(Surfaces.Concrete(Visuals.Hex("B4603A"), 92, .3f, .2f, 1), new Vector2(1, 1), null, .7f), Decor.Leaves(1),
                new Vector3(13.9f, -1.2f, -2.4f), .7f, 11);
            geo[props2].Add(MeshKit.Cylinder(12), Matrix4x4.TRS(new Vector3(14.1f, -.76f, -1.4f), Quaternion.identity, new Vector3(.58f, .88f, .58f)), Vector2.zero, Bit(3));
            geo[white].Add(AzoteaCity.GasCylinder(), new Vector3(14.1f, -1.2f, .6f), Quaternion.identity, Vector3.one);
        }

        // A mural of a luchador mask on the wall across the alley, under the lower roof.
        private void BuildMural(Transform t)
        {
            TextureKit.Stamp words = TextureKit.TextStamp("ARRIBA LA LUCHA", 5, 1);
            Texture2D art = AzoteaKit.Poster("mural-callejon", 512, 512, (u, v) =>
            {
                Color sky = Color.Lerp(AzoteaKit.Hx("1FA6A6"), AzoteaKit.Hx("F2C230"), Mathf.Clamp01(v * 1.4f - .2f));
                Vector2 p = new((u - .5f) * 2, (v - .56f) * 2);
                float ray = Mathf.Repeat(Mathf.Atan2(p.y, p.x) / (Mathf.PI * 2) * 14, 1) < .5f ? 1 : 0;
                Color c = Color.Lerp(sky, AzoteaKit.Hx("F07A22"), ray * .35f);
                AzoteaKit.MaskShape(p / .78f, out float mask, out float holes, out float trim);
                c = Color.Lerp(c, AzoteaKit.Hx("D9307A"), mask);
                c = Color.Lerp(c, AzoteaKit.Hx("F4F0E6"), trim);
                c = Color.Lerp(c, AzoteaKit.Hx("1A1420"), holes * mask);
                c = Color.Lerp(c, AzoteaKit.Hx("1A1420"), words.Sample(u, v, new Rect(.06f, .04f, .88f, .1f)));
                // Peeling and fading toward the bottom.
                float peel = Mathf.Clamp01((Mathf.PerlinNoise(u * 14, v * 14) - .62f) * 6) + Mathf.Clamp01((.12f - v) * 4) * .4f;
                c = Color.Lerp(c, new Color(.78f, .72f, .82f), Mathf.Clamp01(peel) * .7f);
                c.a = 1;
                return c;
            });
            Material paint = Visuals.Textured(art, new Color(.92f, .9f, .9f), .2f, 0, null, null, null, true);
            Visuals.Mesh("Mural", MeshKit.Quad(), t, new Vector3(8.7f, -5.1f, 0), Quaternion.Euler(0, 90, 0), new Vector3(5.6f, 6f, 1), paint);
        }

        // Pigeons over the roof, a lavender smog haze over the city and an airliner on its approach.
        private void BuildAir(Transform t)
        {
            StageEffects.Flock(t, new Vector3(6, 4, 14), 16, 3, 9, Visuals.Hex("5A5560"), 4, .45f);
            var random = new System.Random(21);
            var haze = new List<Vector4>();
            for (int i = 0; i < 46; i++)
            {
                float a = Mathf.Lerp(-1.9f, 1.9f, (float)random.NextDouble());
                float d = 130 + (float)random.NextDouble() * 170;
                haze.Add(new Vector4(Mathf.Sin(a) * d, -24 + (float)random.NextDouble() * 10, Mathf.Cos(a) * d + 30, 22 + (float)random.NextDouble() * 22));
            }
            StageEffects.Puffs(t, "Esmog", haze, Visuals.Hex("E6C8B8"), Visuals.Hex("9690AE"), .22f, 8);
            BuildPlane(t);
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
