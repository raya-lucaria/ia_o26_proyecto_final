using System.Collections.Generic;
using UnityEngine;

namespace GangFight
{
    // A carved stone disk turning slowly on top of a stepped pyramid in a night jungle. Pillars on the disk
    // sweep fighters toward the edge; the first steps below give a last chance to climb back.
    internal sealed class TempleStage : Stage
    {
        private const float Radius = 4.6f, Thickness = .5f, TurnSpeed = 13;
        private Rigidbody disk;
        private MovingPlatform motion;

        public override string Id => "templo";
        public override float KillHeight => -2.45f;
        public override float HalfSize => Radius;
        public override Vector3 CameraDirection => new Vector3(.1f, .7f, -1).normalized;

        public override Ambience Ambience => new()
        {
            SkyTop = Visuals.Hex("050E22"), SkyHorizon = Visuals.Hex("1E4256"), SkyBottom = Visuals.Hex("03080C"),
            SunColor = Visuals.Hex("A8C4FF"), SunDirection = new Vector3(-.45f, .62f, .64f), SunIntensity = 1.15f, SunSize = 0,
            Stars = 1, MilkyWay = 1, Clouds = .25f, CloudColor = Visuals.Hex("2A4A5E"), CloudShade = Visuals.Hex("0E1A24"), ShadowStrength = .8f,
            MoonDirection = new Vector3(-.45f, .62f, .64f), MoonSize = .0018f,
            AmbientSky = Visuals.Hex("3E5E8C"), AmbientEquator = Visuals.Hex("2E4A40"), AmbientGround = Visuals.Hex("141C16"),
            AmbientIntensity = 1, Bounce = Visuals.Hex("4A2A14"),
            FogColor = Visuals.Hex("142C34"), FogDensity = .024f, Reflections = .9f, ProbeOffset = new Vector3(0, 1.5f, 0),
            Exposure = .55f, Bloom = .9f, BloomThreshold = .95f, Saturation = 10, Contrast = 16, Vignette = .32f, Temperature = -6,
            LensDirt = .35f, Grain = .14f, ShadowTone = Visuals.Hex("3E6A8E"), HighlightTone = Visuals.Hex("FFB060"), ToneBalance = -20
        };

        private Quaternion Turn(float time) => Quaternion.Euler(0, time * TurnSpeed, 0);

        public override void Build()
        {
            disk = Platform("Piedra del sol", Vector3.zero, Quaternion.identity);
            motion = disk.GetComponent<MovingPlatform>();
            Transform d = disk.transform;
            var top = new GameObject("Superficie");
            top.transform.SetParent(d, false);
            top.transform.localPosition = Vector3.down * Thickness / 2;
            top.layer = Arena.FloorLayer;
            // The round top is a convex cylinder mesh scaled to the disk.
            var shape = top.AddComponent<MeshCollider>();
            shape.sharedMesh = MeshKit.Cylinder(40);
            shape.convex = true;
            top.transform.localScale = new Vector3(Radius * 2, Thickness, Radius * 2);
            for (int i = 0; i < 4; i++)
            {
                float angle = i * 90 + 45;
                Vector3 at = Quaternion.Euler(0, angle, 0) * new Vector3(0, .8f, Radius - .75f);
                Solid(d, "Pilar", at, new Vector3(.62f, 1.6f, .62f), Quaternion.Euler(0, angle, 0), 0);
            }

            // Stepped pyramid under the disk.
            Solid(root, "Cima", new Vector3(0, -.5f - .5f, 0), new Vector3(8, 1, 8));
            for (int step = 0; step < 6; step++)
            {
                float half = 5.2f + step * 1.25f, topY = -1.3f - step * 1f;
                Solid(root, "Escalón", new Vector3(0, topY - .5f, 0), new Vector3(half * 2, 1, half * 2));
            }
        }

        public override void ResetMotion()
        {
            base.ResetMotion();
            motion.Teleport(arena.Center, Turn(0));
            if (Visuals.Enabled)
                Smoothing.Snap(disk);
        }

        public override void Step(float dt)
        {
            base.Step(dt);
            motion.MoveTo(arena.Center, Turn(clock), dt);
        }

        public override (Vector3 position, Vector3 facing) Spawn(int order, int count, float baseAngle)
        {
            float angle = order * (2 * Mathf.PI / count);
            var away = new Vector3(Mathf.Sin(angle), 0, -Mathf.Cos(angle));
            return (away * 2.1f, -away);
        }

        public override void BuildScenery()
        {
            Transform t = Group("Templo");
            Material carved = Visuals.Surface(Surfaces.SunStone(Visuals.Hex("ABA08E"), Visuals.Hex("B8603A")), null, null, 1, 1.4f);
            Material blocks = Visuals.Surface(Surfaces.Masonry(Visuals.Hex("948A78"), Visuals.Hex("4E4A40"), 3, 11, .55f, Visuals.Hex("3E5A32"), .6f, 2.5f),
                new Vector2(1, 1), null, 1, 1.3f);
            Material pillarStone = Visuals.Surface(Surfaces.Masonry(Visuals.Hex("A49A86"), Visuals.Hex("5A544A"), 4, 12, .3f, Visuals.Hex("3E5A32"), .5f, 1.6f),
                new Vector2(1, 1));
            Material edge = Visuals.Surface(Surfaces.Rock(Visuals.Hex("7A7062"), Visuals.Hex("3E3A34"), 14, 0, 0, 2), new Vector2(1, 1));
            Material jade = Visuals.Glow(Visuals.Hex("4BF0B0"), 2.6f, Visuals.Hex("1E6A50"));

            Transform visual = Smoothing.Follow(disk, arena.VisualRoot, "Piedra del sol");
            Visuals.Mesh("Disco", MeshKit.Cylinder(72), visual, Vector3.down * Thickness / 2, Quaternion.identity, new Vector3(Radius * 2, Thickness, Radius * 2), carved);
            Visuals.Mesh("Canto", MeshKit.Torus(Radius - .02f, .1f, 72, 10), visual, Vector3.down * .04f, Quaternion.identity, Vector3.one, edge);
            for (int i = 0; i < 4; i++)
            {
                float angle = i * 90 + 45;
                Quaternion turn = Quaternion.Euler(0, angle, 0);
                Vector3 at = turn * new Vector3(0, .8f, Radius - .75f);
                Visuals.Mesh("Pilar", MeshKit.RoundedBox(new Vector3(.62f, 1.6f, .62f), .06f, 2, 1.6f), visual, at, turn, Vector3.one, pillarStone);
                Visuals.Mesh("Remate", MeshKit.RoundedBox(new Vector3(.82f, .22f, .82f), .05f, 2, 1), visual, at + Vector3.up * .88f, turn, Vector3.one, pillarStone);
                Visuals.Mesh("Base", MeshKit.RoundedBox(new Vector3(.78f, .14f, .78f), .04f, 2, 1), visual, at + Vector3.down * .74f, turn, Vector3.one, pillarStone);
                Visuals.Mesh("Jade", MeshKit.Sphere(16, 10), visual, at + turn * new Vector3(0, .25f, -.32f), Vector3.one * .18f, jade, false);
                Visuals.Mesh("Jade", MeshKit.RoundedBox(new Vector3(.36f, .06f, .04f), .02f), visual, at + turn * new Vector3(0, -.25f, -.32f), turn, Vector3.one, jade, false);
            }

            Visuals.Mesh("Cima", MeshKit.RoundedBox(new Vector3(8, 1, 8), .06f, 2, 2.5f), t, new Vector3(0, -1, 0), Vector3.one, blocks);
            for (int step = 0; step < 6; step++)
            {
                float half = 5.2f + step * 1.25f, topY = -1.3f - step * 1f;
                Visuals.Mesh("Escalón", MeshKit.RoundedBox(new Vector3(half * 2, 1, half * 2), .06f, 2, 2.5f), t, new Vector3(0, topY - .5f, 0), Vector3.one, blocks);
            }
            BuildStair(t, blocks, edge);
            BuildBraziers(t);
            BuildOvergrowth(t);
            BuildJungle(t);
        }

        // The grand stair down the front with balustrades ending in feathered serpent heads.
        private void BuildStair(Transform t, Material blocks, Material edge)
        {
            var batch = new Decor.Batch();
            Material dark = Visuals.Surface(Surfaces.Masonry(Visuals.Hex("7E7464"), Visuals.Hex("3E3A32"), 2, 15, .4f, Visuals.Hex("3E5A32"), .5f, 1.2f), new Vector2(1, 1));
            for (int i = 0; i < 12; i++)
                batch.Add(MeshKit.RoundedBox(new Vector3(2.4f, .5f, .56f), .03f, 2, 1.2f), dark, new Vector3(0, -1.3f - i * .5f, -4.6f - i * .55f), Quaternion.identity, Vector3.one);
            float slope = Mathf.Atan2(.5f, .55f) * Mathf.Rad2Deg;
            for (int side = -1; side <= 1; side += 2)
            {
                batch.Add(MeshKit.RoundedBox(new Vector3(.55f, .6f, 9.4f), .05f, 2, 1.2f), edge, new Vector3(side * 1.5f, -3.95f, -7.6f), Quaternion.Euler(-slope, 0, 0), Vector3.one);
                Serpent(batch, edge, new Vector3(side * 1.5f, -7.1f, -11.15f));
            }
            batch.Build(t, "Escalinata");
        }

        // A stylized serpent head carved in stone: snout, brow, open jaw, fangs and a feathered crest.
        private static void Serpent(Decor.Batch batch, Material stone, Vector3 at)
        {
            Material paint = Visuals.Paint(Visuals.Hex("2E8A6A"), .3f);
            Material red = Visuals.Paint(Visuals.Hex("A8342A"), .3f);
            Material fang = Visuals.Paint(Visuals.Hex("E8E0CC"), .4f);
            batch.Add(MeshKit.RoundedBox(new Vector3(.9f, .7f, 1.1f), .22f, 3), stone, at + new Vector3(0, .1f, -.1f), Quaternion.identity, Vector3.one);
            batch.Add(MeshKit.RoundedBox(new Vector3(.82f, .26f, .7f), .12f, 3), stone, at + new Vector3(0, -.32f, -.38f), Quaternion.Euler(8, 0, 0), Vector3.one);
            batch.Add(MeshKit.RoundedBox(new Vector3(.95f, .2f, .5f), .08f, 3), stone, at + new Vector3(0, .5f, .05f), Quaternion.Euler(-12, 0, 0), Vector3.one);
            batch.Add(MeshKit.RoundedBox(new Vector3(.7f, .12f, .4f), .05f, 2), red, at + new Vector3(0, -.12f, -.55f), Quaternion.identity, Vector3.one);
            for (int side = -1; side <= 1; side += 2)
            {
                batch.Add(MeshKit.Sphere(12, 8), paint, at + new Vector3(side * .3f, .3f, -.5f), Quaternion.identity, Vector3.one * .16f);
                batch.Add(MeshKit.Lathe("colmillo", new[] { new Vector2(0, .5f), new Vector2(.6f, .35f), new Vector2(1, 0) }, 8), fang,
                    at + new Vector3(side * .22f, -.08f, -.62f), Quaternion.Euler(180, 0, 0), new Vector3(.12f, .18f, .12f));
            }
            for (int f = 0; f < 7; f++)
            {
                float a = (f - 3) * 20;
                batch.Add(MeshKit.RoundedBox(new Vector3(.14f, .55f, .08f), .04f, 2), f % 2 == 0 ? paint : stone,
                    at + Quaternion.Euler(0, 0, a) * new Vector3(0, .6f, 0) + new Vector3(0, .1f, .45f), Quaternion.Euler(0, 0, a), Vector3.one);
            }
        }

        private void BuildBraziers(Transform t)
        {
            var batch = new Decor.Batch();
            Material bronze = Visuals.Surface(Surfaces.Steel(Visuals.Hex("8A5A2E"), 39, .5f), new Vector2(1, 1));
            Material stone = Visuals.Surface(Surfaces.Masonry(Visuals.Hex("8E8472"), Visuals.Hex("4A463E"), 2, 16, .3f, null, .5f, 1), new Vector2(1, 1));
            Material coals = Visuals.Glow(Visuals.Hex("FF5A14"), 1.6f, Visuals.Hex("2A120A"));
            for (int i = 0; i < 4; i++)
            {
                float angle = i * 90 + 45;
                Vector3 at = Quaternion.Euler(0, angle, 0) * new Vector3(0, -.5f, 5.55f);
                batch.Add(MeshKit.RoundedBox(new Vector3(.5f, 1.4f, .5f), .05f, 2, 1), stone, at + Vector3.up * .7f, Quaternion.Euler(0, angle, 0), Vector3.one);
                batch.Add(MeshKit.Lathe("brasero", MeshKit.SmoothProfile(new[] { new Vector2(0, .08f), new Vector2(.12f, .3f), new Vector2(.32f, .42f), new Vector2(.36f, .44f) }), 20),
                    bronze, at + Vector3.up * 1.4f, Quaternion.identity, Vector3.one);
                batch.Add(MeshKit.Sphere(12, 6), coals, at + Vector3.up * 1.68f, Quaternion.identity, new Vector3(.62f, .14f, .62f), false);
                Effects.Fire(t, at + Vector3.up * 1.85f);
                StageEffects.Embers(t, at + Vector3.up * 1.9f, new Vector3(.3f, .1f, .3f), 6, 1.4f);
                StageEffects.Smoke(t, at + Vector3.up * 2.6f, new Color(.12f, .11f, .1f, .35f), 2, .7f, .5f, 5);
                Light light = StageEffects.Lamp(t, "Antorcha", at + Vector3.up * 2.3f, Visuals.Hex("FF9A3C"), 4, 10);
                StageEffects.Flicker(t, light, 4, .3f, 7, i * 3.1f);
            }
            batch.Build(t, "Braseros");
        }

        // The jungle reclaiming the pyramid: ferns and grass on every terrace and small torches on the corners.
        private void BuildOvergrowth(Transform t)
        {
            var batch = new Decor.Batch();
            Material ferns = Decor.Leaves(1), grass = Decor.Leaves(0);
            var random = new System.Random(64);
            for (int step = 0; step < 6; step++)
            {
                float half = 5.2f + step * 1.25f, topY = -1.3f - step * 1f;
                for (int side = 0; side < 4; side++)
                {
                    Quaternion turn = Quaternion.Euler(0, side * 90, 0);
                    int count = 6 + step * 2;
                    for (int i = 0; i < count; i++)
                    {
                        float along = ((float)random.NextDouble() * 2 - 1) * (half - .4f);
                        // Leave the front stair clear.
                        if (side == 2 && Mathf.Abs(along) < 1.9f)
                            continue;
                        var at = turn * new Vector3(along, topY, half - .35f - (float)random.NextDouble() * .5f);
                        Mesh clump = MeshKit.Foliage($"terraza-{(step + i) % 5}", 900 + (step + i) % 5, 8, .35f, .2f, .9f, i % 3 == 0 ? 0 : 2, .5f);
                        batch.Add(clump, i % 3 == 0 ? grass : ferns, at, Quaternion.Euler(0, (float)random.NextDouble() * 360, 0),
                            Vector3.one * (.7f + (float)random.NextDouble() * .6f), false);
                    }
                }
                if (step == 2 || step == 4)
                    for (int c = 0; c < 4; c++)
                    {
                        Quaternion corner = Quaternion.Euler(0, c * 90 + 45, 0);
                        Vector3 at = corner * new Vector3(0, topY, (half - .5f) * 1.414f);
                        batch.Add(MeshKit.Cylinder(8, true, .7f), Visuals.Paint(Visuals.Hex("4A3428"), .3f), at + Vector3.up * .5f, Quaternion.identity, new Vector3(.1f, 1, .1f));
                        Effects.Fire(t, at + Vector3.up * 1.1f);
                    }
            }
            batch.Build(t, "Maleza");
            Light glow = StageEffects.Lamp(t, "Antorchas de la terraza", new Vector3(0, -3, -9), Visuals.Hex("FF9A3C"), 3, 12);
            StageEffects.Flicker(t, glow, 3, .25f, 5, 9);
        }

        private void BuildJungle(Transform t)
        {
            var random = new System.Random(57);
            var jungle = new Decor.Batch();
            Material bark = Visuals.Surface(Surfaces.Bark(Visuals.Hex("6A665C"), 44), new Vector2(1, 1));
            Material palmBark = Visuals.Surface(Surfaces.Bark(Visuals.Hex("7A6A54"), 45), new Vector2(2, 1));
            Material leaves = Decor.Leaves(0), light = Decor.Leaves(1);
            Material floor = Visuals.Surface(Surfaces.Ground(Visuals.Hex("2A2218"), Visuals.Hex("22381E"), 46, .4f, .6f, Visuals.Hex("4A3A1E")), new Vector2(1, 1));
            float Ground(float x, float z) => -9.2f + Mathf.PerlinNoise(x * .05f + 3, z * .05f) * 2.4f;
            Visuals.Mesh("Suelo", MeshKit.Terrain("selva", 200, 200, 60, 60, (x, z) => Ground(x, z) - (-9.2f), 4), t, new Vector3(0, -9.2f, 0), Vector3.one, floor, false);
            for (int i = 0; i < 64; i++)
            {
                float angle = (float)random.NextDouble() * Mathf.PI * 2;
                float distance = 18 + (float)random.NextDouble() * 40;
                var foot = new Vector3(Mathf.Sin(angle) * distance, 0, Mathf.Cos(angle) * distance);
                // Keep the space behind the camera clear of tall trunks.
                if (foot.z < -12 && Mathf.Abs(foot.x) < 16)
                    continue;
                foot.y = Ground(foot.x, foot.z);
                float roll = (float)random.NextDouble();
                if (roll < .2f)
                    Decor.Tree(jungle, bark, leaves, foot, 16 + (float)random.NextDouble() * 6, Decor.TreeKind.Ceiba, 2000 + i);
                else if (roll < .5f)
                    Decor.Tree(jungle, palmBark, light, foot, 9 + (float)random.NextDouble() * 5, Decor.TreeKind.Palm, 2100 + i);
                else
                    Decor.Tree(jungle, bark, random.NextDouble() < .5 ? leaves : light, foot, 10 + (float)random.NextDouble() * 6, Decor.TreeKind.Broad, 2200 + i);
            }
            Decor.Plants(jungle, light, new Vector3(0, 0, 18), new Vector2(70, 30), 260, 2, 1.4f, 61, p => Ground(p.x, p.z));
            Decor.Plants(jungle, leaves, new Vector3(-24, 0, 0), new Vector2(18, 50), 140, 0, 1.6f, 62, p => Ground(p.x, p.z));
            Decor.Plants(jungle, leaves, new Vector3(24, 0, 0), new Vector2(18, 50), 140, 0, 1.6f, 63, p => Ground(p.x, p.z));
            Decor.Rocks(jungle, Visuals.Surface(Surfaces.Rock(Visuals.Hex("6E6A60"), Visuals.Hex("3A3832"), 47, 0, 0, 2, Visuals.Hex("3A5A30"), .5f)),
                new Vector3(0, 0, 0), new Vector2(60, 60), 50, 1.4f, 48, .3f, p => Ground(p.x, p.z));
            // Vines hanging from the nearby canopy.
            Material vine = Visuals.Paint(Visuals.Hex("2E3A22"), .2f);
            for (int i = 0; i < 18; i++)
            {
                float angle = .8f + i * .26f;
                var top = new Vector3(Mathf.Sin(angle) * 19, 4 + (float)random.NextDouble() * 4, Mathf.Cos(angle) * 19 + 4);
                var path = new[] { top, top + new Vector3(.3f, -2.5f, .2f), top + new Vector3(-.2f, -5.5f, .4f), top + new Vector3(.1f, -8f, .1f) };
                jungle.Add(MeshKit.Tube($"liana{i}", path, .035f, 5), vine, Vector3.zero, Quaternion.identity, Vector3.one, false);
                jungle.Add(MeshKit.Foliage($"hojas-liana{i % 3}", 800 + i % 3, 10, .2f, 5, .45f, 3, .8f), light, path[3] + Vector3.up * .5f, Quaternion.identity, Vector3.one, false);
            }
            jungle.Build(t, "Selva");

            // Distant pyramids in the fog.
            Material far = Visuals.Surface(Surfaces.Masonry(Visuals.Hex("6E6A5E"), Visuals.Hex("3A382F"), 3, 17, .6f, Visuals.Hex("2E4A2A"), .5f, 4), new Vector2(1, 1));
            foreach (var (place, size) in new[] { (new Vector3(-48, -9, 60), 1f), (new Vector3(55, -9, 72), .8f), (new Vector3(-10, -9, 95), 1.3f) })
                for (int step = 0; step < 6; step++)
                {
                    float half = (10 - step * 1.4f) * size, h = 2.4f * size;
                    Visuals.Mesh("Pirámide lejana", MeshKit.RoundedBox(new Vector3(half * 2, h, half * 2), .1f, 1, 4), t, place + Vector3.up * (step * h + h / 2), Vector3.one, far, false);
                }
            // Low mist among the trees and moonbeams through it.
            StageEffects.Mist(t, new Vector3(0, -7.6f, 0), new Vector2(140, 140), Visuals.Hex("7AA2B0"), .55f, .06f, .03f, 2);
            StageEffects.Mist(t, new Vector3(0, -5.2f, 12), new Vector2(140, 90), Visuals.Hex("6A8E9C"), .3f, .045f, .02f, 2.5f);
            Vector3 moon = new Vector3(-.45f, .62f, .64f).normalized;
            for (int i = 0; i < 3; i++)
            {
                var ground = new Vector3(-8 + i * 9, -8.5f, 14 + i * 5);
                StageEffects.Shaft(t, ground + moon * 26, ground, 3.5f + i, Visuals.Hex("9CC4FF"), .1f, .7f, 2);
            }
            Effects.Fireflies(t);
            StageEffects.Motes(t, new Vector3(0, -2, 8), new Vector3(30, 8, 20), new Color(.7f, 1, .8f, .6f), 10, 1.4f);
            StageEffects.Flock(t, new Vector3(0, 6, 30), 30, 6, 5, Visuals.Hex("101418"), 9, .7f);
        }
    }
}
