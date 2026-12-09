using System.Collections.Generic;
using UnityEngine;

namespace GangFight
{
    // A carved stone disk turning slowly on top of a talud-tablero pyramid in a moonlit jungle. Pillars on the
    // disk sweep fighters toward the edge; the first steps below give a last chance to climb back. The pyramid,
    // braziers, jungle and ruins are built by TempleKit.
    internal sealed class TempleStage : Stage
    {
        private const float Radius = 4.6f, Thickness = .5f, TurnSpeed = 13;
        private Rigidbody disk;
        private MovingPlatform motion;

        public override string Id => "templo";
        public override float KillHeight => -2.45f;
        public override float HalfSize => Radius;
        public override Vector3 CameraDirection => new Vector3(.1f, .7f, -1).normalized;

        // Night: a cool moon from the left behind the camera fills the stone, while four braziers give the arena a
        // warm key; mist lies on the plaza and moonbeams fall through the canopy.
        public override Ambience Ambience => new()
        {
            SkyTop = Visuals.Hex("050D1F"), SkyHorizon = Visuals.Hex("1A3850"), SkyBottom = Visuals.Hex("03070B"),
            SunColor = Visuals.Hex("A2BCEC"), SunDirection = new Vector3(-.55f, .6f, -.35f), SunIntensity = 1.45f, SunSize = 0,
            Stars = 1, MilkyWay = 1, Clouds = .25f, CloudColor = Visuals.Hex("2A4458"), CloudShade = Visuals.Hex("0E1824"), ShadowStrength = .8f,
            MoonDirection = new Vector3(-.55f, .6f, -.35f), MoonSize = .0022f,
            AmbientSky = Visuals.Hex("34507C"), AmbientEquator = Visuals.Hex("26383A"), AmbientGround = Visuals.Hex("141810"),
            AmbientIntensity = 1.5f, Bounce = Visuals.Hex("4A2A12"),
            FogColor = Visuals.Hex("15212C"), FogDensity = .017f, Reflections = .8f, ProbeOffset = new Vector3(0, 1.5f, 0),
            Exposure = .95f, Bloom = .8f, BloomThreshold = 1, Saturation = 6, Contrast = 14, Vignette = .3f, Temperature = -4,
            LensDirt = .3f, Grain = .12f, ShadowTone = Visuals.Hex("30507A"), HighlightTone = Visuals.Hex("FFB46A"), ToneBalance = -10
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

            // The braziers on the platform corners (TempleKit draws them there): a pedestal and its bowl, square to
            // the disk so their inner faces stay clear of anyone riding its rim. Not floor, like the pillars.
            for (int i = 0; i < 4; i++)
            {
                Vector3 at = TempleKit.BrazierAt(i);
                Quaternion turn = TempleKit.BrazierTurn(i);
                Solid(root, "Pedestal del brasero", at + Vector3.up * (TempleKit.BrazierRim / 2), new Vector3(.56f, TempleKit.BrazierRim, .56f), turn, 0);
                Solid(root, "Cuenco del brasero", at + Vector3.up * (TempleKit.BrazierRim + .25f), new Vector3(.9f, .5f, .9f), turn, 0);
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
            Material stone = TempleKit.Stone();
            Material jade = Visuals.Paint(Visuals.Hex("1F8A62"), .85f);
            BuildDisk(jade);
            TempleKit.Pyramid(t, stone);
            TempleKit.Stair(t, stone, jade);
            BuildFire(t, stone);
            TempleKit.JungleMaterials jungle = TempleKit.Jungle(stone, TempleKit.Floor());
            TempleKit.Selva(t, jungle);
            Material glyphs = Visuals.Surface(TempleKit.Glyphs(3150, 2, 5), new Vector2(1, 1), null, 1, 1.4f);
            TempleKit.Ruin(t, stone, glyphs, jungle, new Vector3(-10, TempleKit.Plaza, 33), 8);
            TempleKit.Ruin(t, stone, glyphs, jungle, new Vector3(30, TempleKit.Plaza - .2f, 24), -38);
            BuildNight(t);
        }

        // The turning sun stone: carved face, a frieze of glyphs round its edge and four glyph pillars with jade
        // inlays. Everything here turns with the disk, so it uses object-space materials.
        private void BuildDisk(Material jade)
        {
            Material carved = Visuals.Surface(Surfaces.SunStone(Visuals.Hex("9C9382"), Visuals.Hex("9A4E36")), null, null, 1, 1.5f);
            Material frieze = Visuals.Surface(TempleKit.Glyphs(3151, 1, 1), new Vector2(26, 1), null, 1, 1.4f);
            Material glyphs = Visuals.Surface(TempleKit.Glyphs(3152, 2, 5), new Vector2(1, 1), null, 1, 1.4f);
            Material blocks = Visuals.Surface(Surfaces.Masonry(Visuals.Hex("A09886"), Visuals.Hex("5A544A"), 2, 12, .3f, Visuals.Hex("3E5A32"), .5f, 1.2f),
                new Vector2(1, 1));
            Material edge = Visuals.Surface(Surfaces.Rock(Visuals.Hex("7E7466"), Visuals.Hex("3E3A34"), 14, 0, 0, 2), new Vector2(1, 1));
            Transform visual = Smoothing.Follow(disk, arena.VisualRoot, "Piedra del sol");
            Visuals.Mesh("Disco", MeshKit.Cylinder(72), visual, Vector3.down * Thickness / 2, Quaternion.identity, new Vector3(Radius * 2, Thickness, Radius * 2), carved);
            Visuals.Mesh("Friso", MeshKit.Cylinder(72, false), visual, Vector3.down * (Thickness / 2 + .02f), Quaternion.identity,
                new Vector3(Radius * 2 + .02f, Thickness * .8f, Radius * 2 + .02f), frieze);
            Visuals.Mesh("Canto", MeshKit.Torus(Radius - .02f, .1f, 72, 10), visual, Vector3.down * .04f, Quaternion.identity, Vector3.one, edge);
            for (int i = 0; i < 4; i++)
            {
                float angle = i * 90 + 45;
                Quaternion turn = Quaternion.Euler(0, angle, 0);
                Vector3 at = turn * new Vector3(0, .8f, Radius - .75f);
                Visuals.Mesh("Pilar", MeshKit.RoundedBox(new Vector3(.62f, 1.6f, .62f), .04f, 2), visual, at, turn, Vector3.one, glyphs);
                Visuals.Mesh("Remate", MeshKit.RoundedBox(new Vector3(.8f, .2f, .8f), .05f, 2, 1), visual, at + Vector3.up * .88f, turn, Vector3.one, blocks);
                Visuals.Mesh("Base", MeshKit.RoundedBox(new Vector3(.76f, .12f, .76f), .04f, 2, 1), visual, at + Vector3.down * .75f, turn, Vector3.one, blocks);
                Visuals.Mesh("Jade", MeshKit.Sphere(16, 10), visual, at + turn * new Vector3(0, .5f, -.32f), Vector3.one * .14f, jade, false);
                Visuals.Mesh("Jade", MeshKit.Sphere(16, 10), visual, at + turn * new Vector3(0, .5f, .32f), Vector3.one * .14f, jade, false);
            }
        }

        // Braziers with fire, embers and smoke, the warm key lights on the arena, and torches by the stair.
        private static void BuildFire(Transform t, Material stone)
        {
            List<Vector3> fires = TempleKit.Braziers(t, stone);
            for (int i = 0; i < fires.Count; i++)
            {
                Vector3 at = fires[i];
                Effects.Fire(t, at);
                StageEffects.Embers(t, at + Vector3.up * .2f, new Vector3(.35f, .1f, .35f), 7, 1.5f);
                StageEffects.Smoke(t, at + Vector3.up * 1.2f, new Color(.1f, .1f, .1f, .3f), 2, .8f, .5f, 5);
                // The light sits well above the flames so the brazier itself does not burn out to white.
                Light light = StageEffects.Lamp(t, "Brasero", at + Vector3.up * 2.6f, Visuals.Hex("FF9E52"), 19, 16);
                StageEffects.Flicker(t, light, 19, .16f, 6, i * 3.1f);
            }
            var torches = new Decor.Batch();
            Material wood = Visuals.Paint(Visuals.Hex("3E2C20"), .3f);
            for (int side = -1; side <= 1; side += 2)
            {
                var foot = new Vector3(side * 2.15f, TempleKit.Top(2), -TempleKit.Half(2) + .35f);
                torches.Add(MeshKit.Cylinder(8, true, .75f), wood, foot + Vector3.up * .55f, Quaternion.identity, new Vector3(.1f, 1.1f, .1f));
                torches.Add(MeshKit.Lathe("antorcha", new[] { new Vector2(0, .05f), new Vector2(.15f, .12f), new Vector2(.2f, .1f) }, 10), wood,
                    foot + Vector3.up * 1.05f, Quaternion.identity, Vector3.one);
                Effects.Fire(t, foot + Vector3.up * 1.3f);
            }
            torches.Build(t, "Antorchas");
            Light glow = StageEffects.Lamp(t, "Antorchas de la escalinata", new Vector3(0, TempleKit.Top(2) + 1.6f, -TempleKit.Half(2) - .6f), Visuals.Hex("FF9A3C"), 4, 9);
            StageEffects.Flicker(t, glow, 4, .25f, 5, 9);
        }

        // Mist on the plaza, moonbeams through the canopy, fireflies, motes and bats.
        private static void BuildNight(Transform t)
        {
            StageEffects.Mist(t, new Vector3(0, TempleKit.Plaza + 1, 0), new Vector2(150, 150), Visuals.Hex("56676E"), .2f, .05f, .025f, 2);
            StageEffects.Mist(t, new Vector3(0, TempleKit.Plaza + 3.4f, 24), new Vector2(150, 90), Visuals.Hex("56666E"), .08f, .04f, .02f, 2.5f);
            Vector3 moon = new Vector3(-.55f, .6f, -.35f).normalized;
            Vector3[] spots = { new(-14, 0, 22), new(9, 0, 30), new(24, 0, 8), new(-26, 0, 4), new(2, 0, 44) };
            for (int i = 0; i < spots.Length; i++)
            {
                Vector3 ground = spots[i] + Vector3.up * TempleKit.Plaza;
                StageEffects.Shaft(t, ground + moon * 30, ground, 3 + i % 3, Visuals.Hex("9CC4FF"), .085f, .7f, 2);
            }
            Effects.Fireflies(t);
            StageEffects.Motes(t, new Vector3(0, -6, 10), new Vector3(46, 6, 30), new Color(.75f, 1, .55f, .7f), 12, 1.5f);
            StageEffects.Flock(t, new Vector3(0, 8, 28), 26, 5, 6, Visuals.Hex("0C1014"), 9, .55f);
        }
    }
}
