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
        private readonly List<(Light light, float phase)> torches = new();

        public override string Id => "templo";
        public override float KillHeight => -2.45f;
        public override float HalfSize => Radius;
        public override Vector3 CameraDirection => new Vector3(.1f, .7f, -1).normalized;

        public override Ambience Ambience => new()
        {
            SkyTop = Visuals.Hex("07142A"), SkyHorizon = Visuals.Hex("23485A"), SkyBottom = Visuals.Hex("040A10"),
            SunColor = Visuals.Hex("B9D2FF"), SunDirection = new Vector3(-.5f, .6f, .62f), SunIntensity = .85f, SunSize = .02f,
            Stars = .9f, Clouds = .3f, CloudColor = Visuals.Hex("2C4A5A"), ShadowStrength = .75f,
            AmbientSky = Visuals.Hex("4C6FA0"), AmbientEquator = Visuals.Hex("3E5B4E"), AmbientGround = Visuals.Hex("1B2420"),
            AmbientIntensity = 1.05f, FogColor = Visuals.Hex("16323C"), FogDensity = .022f,
            Exposure = .3f, Bloom = .9f, BloomThreshold = .9f, Saturation = 14, Contrast = 14, Vignette = .32f, Temperature = -6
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
            foreach (var (light, phase) in torches)
                if (light)
                    light.intensity = 3.2f + Mathf.PerlinNoise(clock * 7, phase) * 1.8f;
        }

        public override (Vector3 position, Vector3 facing) Spawn(int order, int count, float baseAngle)
        {
            float angle = order * (2 * Mathf.PI / count);
            var away = new Vector3(Mathf.Sin(angle), 0, -Mathf.Cos(angle));
            return (away * 2.1f, -away);
        }

        public override void BuildScenery()
        {
            Transform t = new GameObject("Templo").transform;
            t.SetParent(root, false);
            Material carved = Visuals.Textured(TextureKit.Carving(Visuals.Hex("A89C8C"), Visuals.Hex("4E453E"), Visuals.Hex("C8693A")), Color.white, .2f);
            Material stone = Visuals.Textured(TextureKit.Concrete(Visuals.Hex("8E8476"), 31), Color.white, .15f, 0, new Vector2(.35f, .35f));
            Material edge = Visuals.Paint(Visuals.Hex("6F665B"), .15f);
            Material moss = Visuals.Paint(Visuals.Hex("3F6B45"), .1f);

            Transform visual = Smoothing.Follow(disk, arena.VisualRoot, "Piedra del sol");
            Visuals.Mesh("Disco", MeshKit.Cylinder(64), visual, Vector3.down * Thickness / 2, Quaternion.identity,
                new Vector3(Radius * 2, Thickness, Radius * 2), carved);
            Visuals.Mesh("Canto", MeshKit.Torus(Radius - .02f, .09f, 64, 10), visual, Vector3.down * .03f, Quaternion.identity, Vector3.one, edge);
            Material pillar = Visuals.Textured(TextureKit.Concrete(Visuals.Hex("9A8E7C"), 33), Color.white, .15f);
            Material jade = Visuals.Glow(Visuals.Hex("5BF0B5"), 2.2f, Visuals.Hex("2E7A5E"));
            for (int i = 0; i < 4; i++)
            {
                float angle = i * 90 + 45;
                Quaternion turn = Quaternion.Euler(0, angle, 0);
                Vector3 at = turn * new Vector3(0, .8f, Radius - .75f);
                Visuals.Mesh("Pilar", MeshKit.RoundedBox(new Vector3(.62f, 1.6f, .62f), .07f), visual, at, turn, Vector3.one, pillar);
                Visuals.Mesh("Remate", MeshKit.RoundedBox(new Vector3(.8f, .2f, .8f), .05f), visual, at + Vector3.up * .86f, turn, Vector3.one, pillar);
                Visuals.Mesh("Jade", MeshKit.Sphere(16, 10), visual, at + turn * new Vector3(0, .2f, -.32f), Vector3.one * .18f, jade, false);
            }

            Visuals.Mesh("Cima", MeshKit.RoundedBox(new Vector3(8, 1, 8), .08f, 4, 2), t, new Vector3(0, -1, 0), Vector3.one, stone);
            for (int step = 0; step < 6; step++)
            {
                float half = 5.2f + step * 1.25f, topY = -1.3f - step * 1f;
                Visuals.Mesh("Escalón", MeshKit.RoundedBox(new Vector3(half * 2, 1, half * 2), .08f, 4, 2), t, new Vector3(0, topY - .5f, 0),
                    Vector3.one, stone);
                for (int side = 0; side < 4; side++)
                {
                    Quaternion turn = Quaternion.Euler(0, side * 90, 0);
                    Visuals.Mesh("Musgo", MeshKit.RoundedBox(new Vector3(half * 2 - .2f, .06f, .3f), .03f), t,
                        turn * new Vector3(0, topY + .01f, half - .2f), turn, Vector3.one, moss, false);
                }
            }
            // A stair down the front face.
            for (int i = 0; i < 12; i++)
                Visuals.Mesh("Escalinata", MeshKit.RoundedBox(new Vector3(2.4f, .5f, .55f), .04f), t,
                    new Vector3(0, -1.3f - i * .5f, -4.6f - i * .55f), Vector3.one, edge, false);

            // Torches at the corners of the summit.
            Material wood = Visuals.Paint(Visuals.Hex("4A3428"), .3f);
            for (int i = 0; i < 4; i++)
            {
                float angle = i * 90 + 45;
                Vector3 at = Quaternion.Euler(0, angle, 0) * new Vector3(0, -.5f, 5.55f);
                Visuals.Mesh("Poste", MeshKit.Cylinder(10, true, .7f), t, at + Vector3.up * .9f, new Vector3(.16f, 1.8f, .16f), wood);
                Visuals.Mesh("Brasero", MeshKit.Lathe("brasero", new[] { new Vector2(0, .05f), new Vector2(.2f, .28f), new Vector2(.32f, .34f) }, 18), t,
                    at + Vector3.up * 1.75f, Vector3.one, edge);
                Effects.Fire(t, at + Vector3.up * 2.05f);
                if (Visuals.Enabled)
                {
                    var host = new GameObject("Antorcha");
                    host.transform.SetParent(t, false);
                    host.transform.localPosition = at + Vector3.up * 2.4f;
                    var light = host.AddComponent<Light>();
                    light.type = LightType.Point;
                    light.color = Visuals.Hex("FF9A3C");
                    light.range = 9;
                    light.intensity = 4;
                    light.shadows = LightShadows.None;
                    torches.Add((light, i * 3.1f));
                }
            }

            BuildJungle(t);
        }

        private void BuildJungle(Transform t)
        {
            var random = new System.Random(57);
            Material[] leaves = { Visuals.Paint(Visuals.Hex("1F4A33"), .1f), Visuals.Paint(Visuals.Hex("2B5E3E"), .1f), Visuals.Paint(Visuals.Hex("17392A"), .1f) };
            Material trunk = Visuals.Paint(Visuals.Hex("3B2C24"), .2f);
            Mesh canopy = MeshKit.Lathe("ceiba", MeshKit.SmoothProfile(new[]
            {
                new Vector2(0, .2f), new Vector2(.15f, .8f), new Vector2(.45f, 1f), new Vector2(.75f, .8f), new Vector2(.95f, .35f), new Vector2(1, 0)
            }), 16);
            for (int i = 0; i < 70; i++)
            {
                float angle = (float)random.NextDouble() * Mathf.PI * 2;
                float distance = 17 + (float)random.NextDouble() * 38;
                var foot = new Vector3(Mathf.Sin(angle) * distance, -9 + (float)random.NextDouble() * 2, Mathf.Cos(angle) * distance);
                float height = 7 + (float)random.NextDouble() * 9;
                Visuals.Mesh("Tronco", MeshKit.Cylinder(8, true, .6f), t, foot + Vector3.up * height * .35f, new Vector3(.7f, height * .7f, .7f), trunk, false);
                float width = 4 + (float)random.NextDouble() * 4;
                Visuals.Mesh("Copa", canopy, t, foot + Vector3.up * height * .55f, new Vector3(width, height * .55f, width), leaves[random.Next(leaves.Length)], false);
            }
            Visuals.Mesh("Suelo", MeshKit.RoundedBox(new Vector3(160, 1, 160), .1f), t, new Vector3(0, -9.5f, 0), Vector3.one, Visuals.Paint(Visuals.Hex("13251B"), .1f), false);
            Visuals.Mesh("Luna", MeshKit.Sphere(24, 14), t, new Vector3(-60, 55, 85), Vector3.one * 8, Visuals.Glow(Visuals.Hex("E8EEFF"), 2.2f), false);
            Effects.Fireflies(t);
        }
    }
}
