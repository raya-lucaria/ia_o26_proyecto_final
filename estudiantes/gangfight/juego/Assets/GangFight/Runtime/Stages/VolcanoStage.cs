using System.Collections.Generic;
using UnityEngine;

namespace GangFight
{
    // The ruins of a stone church half buried by lava under an erupting volcano (inspired by Paricutín, which
    // was born in a cornfield in Michoacán). Basalt outcrops are a jump away, the bell tower base is a ledge,
    // and when the volcano rumbles glowing rocks rain on the atrium; they cool down and can be thrown.
    internal sealed class VolcanoStage : Stage
    {
        private const float FloorX = 5, FloorZ = 3.6f, Lava = -2.2f;
        private const float FirstEruption = 9, EruptionPeriod = 11, Warning = 1.6f;
        private const int Bombs = 6, PerEruption = 3;
        private readonly Rigidbody[] bombs = new Rigidbody[Bombs];
        private readonly Vector3[] targets = new Vector3[PerEruption];
        private readonly float[] heat = new float[Bombs];
        private readonly Material[] bombGlow = new Material[Bombs];
        private readonly Renderer[] markers = new Renderer[PerEruption];
        private readonly ParticleSystem[] fumes = new ParticleSystem[Bombs];
        private System.Random random = new(7);
        private int eruptions, nextBomb;
        private bool armed;
        private Material lavaMaterial, craterGlow;
        private Light ventLight, boltLight;
        private Renderer bolt;
        private ParticleSystem burst, crater, fountain;

        public override string Id => "volcan";
        public override float KillHeight => -2f;
        public override float HalfSize => 5.4f;
        public override Vector3 CameraDirection => new Vector3(.1f, .64f, -1).normalized;

        public override Ambience Ambience => new()
        {
            SkyTop = Visuals.Hex("0A0610"), SkyHorizon = Visuals.Hex("3A1410"), SkyBottom = Visuals.Hex("1A0806"),
            SunColor = Visuals.Hex("C8C0E0"), SunDirection = new Vector3(-.3f, .72f, -.62f), SunIntensity = 1.05f, SunSize = 0, HorizonGlow = .6f,
            Stars = .35f, Clouds = .55f, CloudColor = Visuals.Hex("3A2422"), CloudShade = Visuals.Hex("120A0C"), CloudScale = 1.4f, ShadowStrength = .7f,
            AmbientSky = Visuals.Hex("3A3448"), AmbientEquator = Visuals.Hex("6A3420"), AmbientGround = Visuals.Hex("C84A18"),
            AmbientIntensity = 1.2f, Bounce = Visuals.Hex("A8400E"),
            FogColor = Visuals.Hex("2A1410"), FogDensity = .02f, Reflections = .8f, ProbeOffset = new Vector3(0, 1.2f, 0),
            Exposure = .5f, Bloom = 1f, BloomThreshold = 1f, Saturation = 12, Contrast = 18, Vignette = .38f, Temperature = 8,
            LensDirt = .5f, Grain = .16f, Fringe = .06f, ShadowTone = Visuals.Hex("3A3A6E"), HighlightTone = Visuals.Hex("FF8A3A"), ToneBalance = -10
        };

        private float Cycle => clock < FirstEruption ? -1 : Mathf.Repeat(clock - FirstEruption, EruptionPeriod);

        public override void Build()
        {
            Solid(root, "Atrio", new Vector3(0, -.3f, 0), new Vector3(FloorX * 2, .6f, FloorZ * 2));
            // Broken walls of the nave: low cover on two sides, open elsewhere.
            Solid(root, "Muro", new Vector3(-3, .3f, FloorZ - .2f), new Vector3(3.6f, .6f, .4f), layer: 0);
            Solid(root, "Muro", new Vector3(-FloorX + .2f, .25f, -1.6f), new Vector3(.4f, .5f, 3.2f), layer: 0);
            // The bell tower stands on its own rock with a ledge you can reach from the atrium.
            Solid(root, "Base del campanario", new Vector3(6.9f, .2f, 2.6f), new Vector3(3, 1.2f, 3));
            Solid(root, "Campanario", new Vector3(6.9f, 4.8f, 3.0f), new Vector3(2.2f, 8, 2.2f), layer: 0);
            // Basalt outcrops in the lava.
            Solid(root, "Basalto", new Vector3(-6.7f, -.35f, -1.1f), new Vector3(2.2f, .9f, 2.4f));
            Solid(root, "Basalto", new Vector3(.4f, -.32f, -5.3f), new Vector3(3, .9f, 1.5f));
            Solid(root, "Basalto", new Vector3(-3.4f, -.4f, 5.3f), new Vector3(2.6f, .9f, 1.7f));
            for (int i = 0; i < Bombs; i++)
            {
                var host = new GameObject("Piedra volcánica");
                host.transform.SetParent(root, false);
                host.transform.localPosition = new Vector3(0, -30 - i, 0);
                host.AddComponent<BoxCollider>().size = Vector3.one * .5f;
                Rigidbody body = bombs[i] = host.AddComponent<Rigidbody>();
                body.mass = 3.5f;
                body.linearDamping = .05f;
                body.angularDamping = .3f;
                body.collisionDetectionMode = CollisionDetectionMode.ContinuousSpeculative;
                props.Add(body);
                arena.RegisterProp(body, host.transform.localPosition, Quaternion.identity, managedByStage: true);
                host.SetActive(false);
            }
        }

        public override void ResetProps()
        {
            random = new System.Random(arena.Round * 7919 + 3);
            eruptions = nextBomb = 0;
            armed = false;
            for (int i = 0; i < Bombs; i++)
            {
                bombs[i].gameObject.SetActive(false);
                heat[i] = 0;
            }
            foreach (Renderer marker in markers)
                if (marker)
                    marker.enabled = false;
        }

        public override void Step(float dt)
        {
            base.Step(dt);
            float cycle = Cycle;
            if (cycle >= 0 && cycle < Warning)
            {
                if (!armed)
                {
                    armed = true;
                    arena.Notify("retumbo", -1, -1, CraterTop);
                    // Pick landing spots on the atrium, away from each other.
                    for (int i = 0; i < PerEruption; i++)
                        targets[i] = arena.Center + new Vector3(((float)random.NextDouble() * 2 - 1) * (FloorX - .8f), .05f,
                            (i - 1) * 2.1f + ((float)random.NextDouble() - .5f) * 1.2f);
                    if (burst)
                        StageEffects.Emit(burst, CraterTop, 120, new Color(1, .55f, .2f, 1));
                    // Lava spurts up around the ruins as the volcano rumbles.
                    if (fountain)
                        for (int k = 0; k < 3; k++)
                        {
                            float a = Random.value * Mathf.PI * 2, d = 7 + Random.value * 5;
                            var at = arena.Center + new Vector3(Mathf.Cos(a) * d, Lava, Mathf.Sin(a) * d * .8f + 1);
                            StageEffects.Emit(fountain, at, 70, new Color(1, .62f, .22f, 1));
                        }
                }
                // The rocks are launched so they land as the warning ends.
                if (cycle + dt >= Warning - 1.05f && cycle < Warning - 1.05f)
                    Launch();
            }
            else if (armed && cycle >= Warning)
            {
                armed = false;
                eruptions++;
                arena.Notify("impacto", -1, -1, targets[0]);
            }
            for (int i = 0; i < Bombs; i++)
                heat[i] = Mathf.Max(0, heat[i] - dt / 7);
        }

        private Vector3 CraterTop => arena.Center + new Vector3(-30, 34, 95);

        private void Launch()
        {
            for (int i = 0; i < PerEruption; i++)
            {
                Rigidbody bomb = bombs[nextBomb];
                heat[nextBomb] = 1;
                nextBomb = (nextBomb + 1) % Bombs;
                bomb.gameObject.SetActive(true);
                bomb.position = targets[i] + Vector3.up * 7 + new Vector3(.4f, 0, .6f);
                bomb.rotation = Quaternion.Euler((float)random.NextDouble() * 360, (float)random.NextDouble() * 360, 0);
                bomb.linearVelocity = new Vector3(-.4f, -2, -.6f);
                bomb.angularVelocity = new Vector3((float)random.NextDouble() * 6 - 3, (float)random.NextDouble() * 6 - 3, 0);
            }
        }

        public override (Vector3 position, Vector3 facing) Spawn(int order, int count, float baseAngle)
        {
            float angle = Mathf.PI / 4 + order * (2 * Mathf.PI / count);
            var away = new Vector3(Mathf.Sin(angle) * 1.5f, 0, -Mathf.Cos(angle));
            return (away * 1.9f, -away.normalized);
        }

        public override bool IsOut(Vector3 position) =>
            position.y < arena.Center.y + KillHeight || (position - arena.Center).sqrMagnitude > 40 * 40;

        // ---------- Scenery ----------

        public override void BuildScenery()
        {
            Transform t = Group("Volcán");
            BuildLava(t);
            BuildChurch(t);
            BuildVolcano(t);
            BuildBombs(t);
            StageMotion.On(t).Add(Animate);
            arena.Happened += OnEvent;
        }

        private void BuildLava(Transform t)
        {
            Surface lava = Surfaces.Lava(37);
            lavaMaterial = Visuals.Surface(lava, new Vector2(1, 1), null, 1, 1.4f, Color.white * 4.5f, true);
            float Height(float x, float z) => Mathf.PerlinNoise(x * .06f + 5, z * .06f) * .7f + Mathf.PerlinNoise(x * .2f, z * .2f + 3) * .15f;
            Visuals.Mesh("Lava", MeshKit.Terrain("lava", 220, 220, 90, 90, Height, 10), t, new Vector3(0, Lava - .25f, 0), Vector3.one, lavaMaterial, false);
            // Cooled basalt ridges in the lava field.
            var batch = new Decor.Batch();
            Material basalt = Visuals.Surface(Surfaces.Rock(Visuals.Hex("2C2828"), Visuals.Hex("141212"), 91, 0, 1, 3), new Vector2(1, 1), null, 1, 1.3f);
            var random = new System.Random(92);
            for (int i = 0; i < 46; i++)
            {
                float a = (float)random.NextDouble() * Mathf.PI * 2, d = 9 + (float)random.NextDouble() * 55;
                var p = new Vector3(Mathf.Sin(a) * d, Lava - .2f, Mathf.Cos(a) * d);
                if (p.z < -9 && Mathf.Abs(p.x) < 12)
                    continue;
                float s = 1.4f + (float)random.NextDouble() * 3.5f;
                batch.Add(MeshKit.Rock(93 + i % 7, .5f, 2, .45f), basalt, p, Quaternion.Euler(0, (float)random.NextDouble() * 360, 0), new Vector3(s * 1.6f, s * .7f, s));
            }
            // The outcrops players can stand on.
            batch.Add(MeshKit.Rock(101, .3f, 2, .35f), basalt, new Vector3(-6.7f, -.6f, -1.1f), Quaternion.Euler(0, 20, 0), new Vector3(2.9f, 1.6f, 3.1f));
            batch.Add(MeshKit.Rock(102, .3f, 2, .35f), basalt, new Vector3(.4f, -.56f, -5.3f), Quaternion.Euler(0, 5, 0), new Vector3(3.8f, 1.6f, 2.2f));
            batch.Add(MeshKit.Rock(103, .3f, 2, .35f), basalt, new Vector3(-3.4f, -.66f, 5.3f), Quaternion.Euler(0, -15, 0), new Vector3(3.3f, 1.6f, 2.4f));
            batch.Add(MeshKit.Rock(104, .3f, 2, .2f), basalt, new Vector3(6.9f, -.9f, 2.6f), Quaternion.Euler(0, 40, 0), new Vector3(3.8f, 2.6f, 3.8f));
            batch.Build(t, "Basalto");
            StageEffects.Embers(t, new Vector3(0, Lava, 0), new Vector3(40, .2f, 40), 40, 1.6f);
            StageEffects.Flakes(t, new Vector3(0, 9, 4), new Vector3(34, 2, 26), new Color(.22f, .2f, .2f, .9f), 45, .5f, .05f);
            StageEffects.Smoke(t, new Vector3(-8, Lava, 6), new Color(.3f, .22f, .2f, .35f), 1.5f, 3, .4f, 9);
            StageEffects.Smoke(t, new Vector3(9, Lava, -4), new Color(.3f, .22f, .2f, .35f), 1.5f, 3, .4f, 9);
            // Lava light from around the ruins.
            foreach (var at in new[] { new Vector3(-7, Lava + .8f, -4), new Vector3(7, Lava + .8f, -3), new Vector3(0, Lava + .8f, 6.5f), new Vector3(-8, Lava + .8f, 4) })
            {
                Light glow = StageEffects.Lamp(t, "Brillo de lava", at, Visuals.Hex("FF5A14"), 7, 11);
                StageEffects.Flicker(t, glow, 7, .2f, 1.3f, at.x);
            }
        }

        private void BuildChurch(Transform t)
        {
            var batch = new Decor.Batch();
            Material floor = Visuals.Surface(Surfaces.Masonry(Visuals.Hex("A8927A"), Visuals.Hex("4A4038"), 5, 111, 0, null, .7f, 3), new Vector2(FloorX * 2 / 3, FloorZ * 2 / 3), null, 1, 1.3f);
            Material tezontle = Visuals.Surface(Surfaces.Tezontle(112, 2.4f), new Vector2(1, 1), null, 1, 1.2f);
            Material quarry = Visuals.Surface(Surfaces.Masonry(Visuals.Hex("A89A86"), Visuals.Hex("5A5248"), 3, 113, .05f, null, .6f, 1.6f), new Vector2(1, 1));
            Material soot = Visuals.Surface(Surfaces.Rock(Visuals.Hex("3A3230"), Visuals.Hex("1A1614"), 114, 0, .4f, 2), new Vector2(1, 1));
            batch.Add(MeshKit.RoundedBox(new Vector3(FloorX * 2, .6f, FloorZ * 2), .06f, 2, 0), floor, new Vector3(0, -.3f, 0), Quaternion.identity, Vector3.one);
            batch.Add(MeshKit.Rock(115, .3f, 2, .2f), soot, new Vector3(0, -1.6f, 0), Quaternion.identity, new Vector3(12.5f, 3.2f, 9.4f));
            // Low ruined walls of the nave with broken tops.
            batch.Add(MeshKit.RoundedBox(new Vector3(3.6f, .6f, .4f), .05f, 2, 2.4f), tezontle, new Vector3(-3, .3f, FloorZ - .2f), Quaternion.identity, Vector3.one);
            batch.Add(MeshKit.RoundedBox(new Vector3(.4f, .5f, 3.2f), .05f, 2, 2.4f), tezontle, new Vector3(-FloorX + .2f, .25f, -1.6f), Quaternion.identity, Vector3.one);
            Decor.Rocks(batch, tezontle, new Vector3(-3, .62f, FloorZ - .2f), new Vector2(3.4f, .3f), 6, .35f, 116, .2f, p => .62f);
            // The half-buried facade behind the atrium, with its arched doorway full of hardened lava.
            batch.Add(MeshKit.Extrude("fachada", MeshKit.ArchOutline(9, 7.5f, 3, 3.4f, 14), 1.2f, 2.4f), tezontle, new Vector3(-1.5f, -2.6f, 8.4f), Quaternion.identity, Vector3.one, false);
            batch.Add(MeshKit.RoundedBox(new Vector3(9.6f, .5f, 1.4f), .05f, 2, 1.6f), quarry, new Vector3(-1.5f, 5.1f, 8.4f), Quaternion.identity, Vector3.one, false);
            batch.Add(MeshKit.Extrude("remate", new[] { new Vector2(-3.2f, 0), new Vector2(3.2f, 0), new Vector2(1.6f, 1.6f), new Vector2(0, 2.3f), new Vector2(-1.6f, 1.6f) }, 1.1f, 1.6f),
                quarry, new Vector3(-1.5f, 5.35f, 8.4f), Quaternion.identity, Vector3.one, false);
            batch.Add(MeshKit.Rock(118, .35f, 2, .3f), soot, new Vector3(-1.5f, -1.9f, 8.6f), Quaternion.identity, new Vector3(3.6f, 3.4f, 2));
            // Bell tower: rock base, tezontle shaft, an open belfry with a bronze bell and a small dome.
            var tower = new Vector3(6.9f, 0, 3.0f);
            batch.Add(MeshKit.RoundedBox(new Vector3(3, 1.2f, 3), .08f, 2, 2.4f), quarry, new Vector3(6.9f, .2f, 2.6f), Quaternion.identity, Vector3.one);
            batch.Add(MeshKit.RoundedBox(new Vector3(2.2f, 6.2f, 2.2f), .05f, 2, 2.4f), tezontle, tower + Vector3.up * 3.9f, Quaternion.identity, Vector3.one);
            batch.Add(MeshKit.RoundedBox(new Vector3(2.5f, .3f, 2.5f), .05f, 2, 1.6f), quarry, tower + Vector3.up * 7.05f, Quaternion.identity, Vector3.one);
            Mesh belfry = MeshKit.Extrude("campanario-ruina", MeshKit.ArchOutline(2.2f, 2.4f, 1.1f, 1.3f, 10), .3f, 1.6f);
            for (int side = 0; side < 4; side++)
                batch.Add(belfry, quarry, tower + Vector3.up * 7.2f + Quaternion.Euler(0, side * 90, 0) * new Vector3(0, 0, 0.95f), Quaternion.Euler(0, side * 90, 0), Vector3.one);
            batch.Add(MeshKit.RoundedBox(new Vector3(2.5f, .3f, 2.5f), .05f, 2, 1.6f), quarry, tower + Vector3.up * 9.75f, Quaternion.identity, Vector3.one);
            batch.Add(MeshKit.Lathe("cupulin", MeshKit.SmoothProfile(new[] { new Vector2(0, 1), new Vector2(.5f, .85f), new Vector2(1, .3f), new Vector2(1.2f, 0) }), 16),
                quarry, tower + Vector3.up * 9.9f, Quaternion.identity, new Vector3(1.1f, 1.1f, 1.1f));
            Material bronze = Visuals.Surface(Surfaces.Steel(Visuals.Hex("7A5A2E"), 119, .6f), new Vector2(1, 1));
            batch.Add(MeshKit.Lathe("campana", MeshKit.SmoothProfile(new[] { new Vector2(0, .5f), new Vector2(.1f, .48f), new Vector2(.6f, .3f), new Vector2(.95f, .22f), new Vector2(1, 0) }), 20),
                bronze, tower + Vector3.up * 8.9f, Quaternion.Euler(180, 0, 0), new Vector3(.9f, .9f, .9f));
            // A little altar of candles and marigolds the faithful still leave by the tower.
            List<Vector3> flames = Decor.Candles(batch, new Vector3(5.9f, .8f, 1.5f), .35f, 9, 120);
            Decor.Marigolds(batch, new Vector3(6.1f, .86f, 1.2f), new Vector3(1.4f, .05f, .4f), 30, 121, .09f);
            batch.Build(t, "Iglesia");
            foreach (Vector3 flame in flames)
                StageEffects.Flame(t, flame, .035f, 12);
            Light altar = StageEffects.Lamp(t, "Velas", new Vector3(5.9f, 1.3f, 1.4f), Visuals.Hex("FFB050"), 2.2f, 5);
            StageEffects.Flicker(t, altar, 2.2f, .25f, 6, 2);
        }

        private void BuildVolcano(Transform t)
        {
            Vector3 foot = new(-30, Lava - 1, 95);
            Material ash = Visuals.Surface(Surfaces.Rock(Visuals.Hex("3A3230"), Visuals.Hex("1E1A18"), 131, .5f, .3f, 30), new Vector2(3, 2));
            Mesh cone = MeshKit.Lathe("paricutin", MeshKit.SmoothProfile(new[]
            {
                new Vector2(0, 1), new Vector2(.35f, .72f), new Vector2(.75f, .3f), new Vector2(.92f, .16f), new Vector2(.96f, .2f), new Vector2(.97f, .001f)
            }), 48);
            Visuals.Mesh("Volcán", cone, t, foot, new Vector3(60, 36, 60), ash, false);
            craterGlow = Visuals.Glow(Visuals.Hex("FF6A1A"), 6, null, true);
            Visuals.Mesh("Cráter", MeshKit.Cylinder(32), t, foot + Vector3.up * 34.4f, new Vector3(11, .3f, 11), craterGlow, false);
            // Lava streams down the slope.
            var batch = new Decor.Batch();
            for (int i = 0; i < 5; i++)
            {
                float a = -1.2f + i * .55f;
                var path = new Vector3[10];
                for (int k = 0; k < path.Length; k++)
                {
                    float f = k / (path.Length - 1f);
                    float r = Mathf.Lerp(6, 52, f);
                    float y = 34.6f * (1 - Mathf.Pow(f, .8f)) + .3f;
                    path[k] = foot + new Vector3(Mathf.Sin(a + Mathf.Sin(f * 4 + i) * .08f) * r, y, -Mathf.Cos(a + Mathf.Sin(f * 4 + i) * .08f) * r);
                }
                batch.Add(MeshKit.Tube($"rio-lava{i}", path, 1.1f, 6, 2.2f), craterGlow, Vector3.zero, Quaternion.identity, Vector3.one, false);
            }
            batch.Build(t, "Ríos de lava");
            // The ash plume, lit orange from below.
            var plume = new List<Vector4>();
            var random = new System.Random(133);
            for (int i = 0; i < 90; i++)
            {
                float h = (float)random.NextDouble();
                float spread = 6 + h * 34;
                plume.Add(new Vector4(foot.x + ((float)random.NextDouble() - .5f) * spread + h * 18, foot.y + 38 + h * 70, foot.z + ((float)random.NextDouble() - .5f) * spread * .6f,
                    9 + h * 18));
            }
            StageEffects.Puffs(t, "Fumarola", plume, Visuals.Hex("5A4440"), Visuals.Hex("1A1214"), .92f, 10, Visuals.Hex("6A1C08"), 2.5f, new Vector3(-.3f, -.2f, 1).normalized, .3f);
            crater = StageEffects.Embers(t, foot + Vector3.up * 35, new Vector3(8, 1, 8), 30, 9);
            burst = StageEffects.Burst(t, "Erupción", TextureKit.SoftDot(), true, 3.5f, .7f, 22, 1.2f);
            if (burst)
            {
                var shape = burst.shape;
                shape.shapeType = ParticleSystemShapeType.Cone;
                shape.angle = 25;
                shape.radius = 3;
            }
            ventLight = StageEffects.Lamp(t, "Brillo del cráter", foot + Vector3.up * 40, Visuals.Hex("FF5A14"), 30, 90);
            fountain = StageEffects.Burst(t, "Fuente de lava", TextureKit.SoftDot(), true, 1.8f, .22f, 9, 1.1f);
            if (fountain)
            {
                var shape = fountain.shape;
                shape.shapeType = ParticleSystemShapeType.Cone;
                shape.angle = 14;
                shape.radius = .35f;
                shape.rotation = new Vector3(-90, 0, 0);
            }
            // Volcanic lightning inside the plume.
            var boltPath = new Vector3[9];
            for (int k = 0; k < boltPath.Length; k++)
                boltPath[k] = foot + new Vector3(12 + ((k % 2) * 2 - 1) * (2 + k * .4f), 95 - k * 6.5f, -4 + k * .5f);
            bolt = Visuals.Mesh("Rayo", MeshKit.Tube("rayo", boltPath, .35f, 4, .1f), t, Vector3.zero, Vector3.one, Visuals.Glow(Visuals.Hex("C8D8FF"), 14), false);
            bolt.enabled = false;
            boltLight = StageEffects.Lamp(t, "Relámpago", foot + new Vector3(12, 80, -10), Visuals.Hex("B8C8FF"), 0, 120);
        }

        private void BuildBombs(Transform t)
        {
            Surface lava = Surfaces.Lava(37);
            Mesh rock = MeshKit.Rock(141, .35f, 2);
            for (int i = 0; i < Bombs; i++)
            {
                bombGlow[i] = Visuals.Surface(lava, new Vector2(.12f, .12f), null, 1, 1.2f, Color.white * 3, true);
                Transform visual = Smoothing.Follow(bombs[i], arena.VisualRoot, "Piedra volcánica");
                Visuals.Mesh("Piedra", rock, visual, Vector3.zero, Vector3.one * .62f, bombGlow[i]);
                fumes[i] = StageEffects.Smoke(visual, Vector3.zero, new Color(.25f, .2f, .18f, .5f), 9, .45f, .1f, 1.6f);
            }
            Material ring = Visuals.Particles(TextureKit.Ring(), true, new Color(1, .45f, .1f, 1));
            for (int i = 0; i < PerEruption; i++)
            {
                markers[i] = Visuals.Mesh("Aviso", MeshKit.Quad(), t, Vector3.zero, Quaternion.Euler(90, 0, 0), Vector3.one, ring, false);
                markers[i].enabled = false;
            }
        }

        private void Animate(float time)
        {
            float cycle = Cycle;
            bool warning = cycle >= 0 && cycle < Warning + .9f;
            float rumble = warning ? 1 + Mathf.Sin(cycle * 20) * .3f : 0;
            if (lavaMaterial)
            {
                lavaMaterial.SetTextureOffset("_BaseMap", new Vector2(time * .006f, time * .004f));
                lavaMaterial.SetColor("_EmissionColor", Color.white * (4 + Mathf.Sin(time * .9f) * .6f + rumble * 1.5f));
            }
            if (craterGlow)
                craterGlow.SetColor("_EmissionColor", Visuals.Hex("FF6A1A") * (6 + Mathf.PerlinNoise(time * 2, 3) * 3 + rumble * 4));
            if (ventLight)
                ventLight.intensity = 26 + Mathf.PerlinNoise(time * 1.5f, 7) * 10 + rumble * 20;
            if (crater)
            {
                var emission = crater.emission;
                emission.rateOverTime = warning ? 120 : 30;
            }
            // Lightning: a short double flash every few seconds.
            float strike = Mathf.Repeat(time, 6.3f);
            bool flash = strike < .08f || strike > .16f && strike < .22f;
            if (bolt)
                bolt.enabled = flash;
            if (boltLight)
                boltLight.intensity = flash ? 18 : 0;
            for (int i = 0; i < PerEruption; i++)
            {
                if (!markers[i])
                    continue;
                bool show = cycle >= 0 && cycle < Warning + .2f;
                markers[i].enabled = show;
                if (show)
                {
                    float grow = Mathf.Clamp01(cycle / Warning);
                    Transform marker = markers[i].transform;
                    marker.position = targets[i] + Vector3.up * .03f;
                    marker.localScale = Vector3.one * Mathf.Lerp(2.2f, 1.1f, grow) * (1 + Mathf.Sin(time * 18) * .06f);
                }
            }
            for (int i = 0; i < Bombs; i++)
            {
                if (bombGlow[i])
                    bombGlow[i].SetColor("_EmissionColor", Color.white * (.15f + heat[i] * 4));
                if (fumes[i])
                {
                    var emission = fumes[i].emission;
                    emission.rateOverTime = heat[i] * 12;
                }
            }
        }

        private void OnEvent(ArenaEvent e)
        {
            if (e.Type == "fell" || e.Type == "prop_lost")
            {
                var at = new Vector3(e.Position.x, arena.Center.y + Lava + .1f, e.Position.z);
                if (burst)
                    StageEffects.Emit(burst, at, 50, new Color(1, .6f, .2f, 1));
            }
        }
    }
}
