using System.Collections.Generic;
using UnityEngine;

namespace GangFight
{
    // A lucha libre ring above a dark pit. Elastic ropes push fighters back into the ring; to win you lift
    // a rival over the top rope or slide them out under the bottom one, then off the apron.
    internal sealed class RingStage : Stage
    {
        // The apron is only a narrow ledge outside the ropes, so tossed fighters rarely find their footing there.
        private const float Ring = 3.6f, Apron = 3.9f;
        // Scaled to the fighters: the top rope sits at chest height, like on a real ring.
        private static readonly float[] RopeHeights = { .42f, .76f, 1.08f };
        // Rope spring in m/s² per metre of push; it fades out during sudden death so stalled rounds end.
        private const float RopeSpring = 30, SpringFade = .5f;
        private const float PitFloor = -6, StandStart = 9, TierDepth = .95f, TierRise = .6f, FirstTier = -1.2f;
        private const int Tiers = 12;
        private Material ledBoard, screenLoop;
        private readonly List<(Transform head, Light light, float phase, float speed, float sweep)> movers = new();
        private readonly List<Collider> ropes = new();
        private readonly List<(Transform rope, float height)> ropeVisuals = new();
        private bool legsFreed, slack;
        // In sudden death the ropes go slack and drop onto the apron, so a stalled round always ends.
        private const float SlackPressure = .05f;

        public override string Id => "coliseo";
        public override float KillHeight => -3.2f;
        public override float HalfSize => Ring;
        public override float CameraDistanceScale => .92f;
        public override Vector3 CameraDirection => new Vector3(0, .58f, -1).normalized;

        public override Ambience Ambience => new()
        {
            SkyTop = Visuals.Hex("05040B"), SkyHorizon = Visuals.Hex("120B22"), SkyBottom = Visuals.Hex("030206"),
            SunColor = Visuals.Hex("FFF1DC"), SunDirection = new Vector3(.12f, .97f, -.22f), SunIntensity = 1.15f, SunSize = 0,
            Clouds = 0, Stars = 0, ShadowStrength = .78f, HorizonGlow = 0,
            AmbientSky = Visuals.Hex("2E2752"), AmbientEquator = Visuals.Hex("221935"), AmbientGround = Visuals.Hex("0C0912"),
            AmbientIntensity = 1.1f, Bounce = Visuals.Hex("3A2230"),
            FogColor = Visuals.Hex("120C22"), FogDensity = .021f, Reflections = .8f, ProbeOffset = new Vector3(0, 2.2f, 0),
            Exposure = .25f, Bloom = 1f, BloomThreshold = .95f, Contrast = 18, Saturation = 16, Vignette = .36f, LensDirt = .45f,
            Grain = .14f, Fringe = .05f, Flares = .35f, ShadowTone = Visuals.Hex("6A5AA0"), HighlightTone = Visuals.Hex("F2C48A"), ToneBalance = -10
        };

        public override void Build()
        {
            // Mat and apron share one level; the ring sits on a tall base over the pit.
            Solid(root, "Lona", new Vector3(0, -.6f, 0), new Vector3(Apron * 2, 1.2f, Apron * 2));
            var bouncy = new PhysicsMaterial("Cuerda")
            {
                bounciness = .4f,
                bounceCombine = PhysicsMaterialCombine.Maximum,
                dynamicFriction = .25f,
                staticFriction = .3f
            };
            for (int x = -1; x <= 1; x += 2)
                for (int z = -1; z <= 1; z += 2)
                {
                    var post = new GameObject("Poste");
                    post.transform.SetParent(root, false);
                    post.transform.localPosition = new Vector3(x * Ring, .82f, z * Ring);
                    var capsule = post.AddComponent<CapsuleCollider>();
                    capsule.radius = .11f;
                    capsule.height = 1.7f;
                }
            for (int side = 0; side < 4; side++)
            {
                Quaternion turn = Quaternion.Euler(0, side * 90, 0);
                foreach (float height in RopeHeights)
                {
                    var rope = new GameObject("Cuerda");
                    rope.transform.SetParent(root, false);
                    rope.transform.SetLocalPositionAndRotation(turn * new Vector3(0, height, Ring), turn * Quaternion.Euler(0, 0, 90));
                    var capsule = rope.AddComponent<CapsuleCollider>();
                    capsule.radius = .06f;
                    capsule.height = Ring * 2;
                    capsule.sharedMaterial = bouncy;
                    ropes.Add(capsule);
                }
            }
        }

        public override (Vector3 position, Vector3 facing) Spawn(int order, int count, float baseAngle)
        {
            float angle = Mathf.PI / 4 + order * (2 * Mathf.PI / count);
            var away = new Vector3(Mathf.Sin(angle), 0, -Mathf.Cos(angle));
            return (away * 2.1f, -away);
        }

        public override void Step(float dt)
        {
            base.Step(dt);
            if (!legsFreed)
                FreeLegs();
            bool loose = arena.Pressure > SlackPressure;
            if (loose != slack)
            {
                slack = loose;
                foreach (Collider rope in ropes)
                    rope.enabled = !slack;
            }
            // Rope elasticity: a fighter pressed into the ropes below the top rope is pushed back in.
            float spring = RopeSpring * Mathf.Clamp01(1 - arena.Pressure / SpringFade);
            if (spring <= 0)
                return;
            for (int i = 0; i < arena.Count; i++)
            {
                Fighter fighter = arena.Get(i);
                if (fighter.Eliminated)
                    continue;
                Vector3 p = fighter.Position - arena.Center;
                if (p.y < .2f || p.y > RopeHeights[2] + .05f)
                    continue;
                Vector3 push = Vector3.zero;
                float limit = Ring - .32f;
                if (Mathf.Abs(p.x) > limit && Mathf.Abs(p.x) < Ring + .25f && Mathf.Abs(p.z) < Ring)
                    push.x = -Mathf.Sign(p.x) * (Mathf.Abs(p.x) - limit);
                if (Mathf.Abs(p.z) > limit && Mathf.Abs(p.z) < Ring + .25f && Mathf.Abs(p.x) < Ring)
                    push.z = -Mathf.Sign(p.z) * (Mathf.Abs(p.z) - limit);
                if (push.sqrMagnitude > 0)
                    fighter.BodyAt(0).AddForce(push * spring, ForceMode.Acceleration);
            }
        }

        // A rival tossed over the top rope should not snag it with a dangling leg: the ropes only stop the body
        // and the arms. Body parts below the trunk at the start of the first round count as legs.
        private void FreeLegs()
        {
            legsFreed = true;
            for (int i = 0; i < arena.Count; i++)
            {
                Fighter fighter = arena.Get(i);
                float trunk = fighter.BodyAt(0).position.y;
                for (int part = 1; part < Fighter.BodyCount; part++)
                {
                    Rigidbody body = fighter.BodyAt(part);
                    if (!body || body.position.y > trunk - .25f)
                        continue;
                    foreach (Collider leg in body.GetComponents<Collider>())
                        foreach (Collider rope in ropes)
                            Physics.IgnoreCollision(leg, rope);
                }
            }
        }

        public override void BuildScenery()
        {
            Transform t = Group("Arena de lucha");
            BuildRing(t);
            BuildPit(t);
            BuildStands(t);
            BuildRig(t);
            BuildShow(t);
            StageMotion.On(t).Add(Animate);
        }

        private void BuildRing(Transform t)
        {
            Material canvas = Visuals.Surface(Surfaces.Canvas(Visuals.Hex("ECE7DC"), "GANGFIGHT", Visuals.Hex("C8323C")), smoothness: 1, bump: 1.2f);
            Material apronTop = Visuals.Surface(Surfaces.Concrete(Visuals.Hex("2B2E3A"), 1, .5f, 0, 2), new Vector2(1, 1), null, 1.3f);
            var skirtText = TextureKit.Sign("LUCHA LIBRE - GANGFIGHT - ", Visuals.Hex("17205A"), Visuals.Hex("F4EFE2"), false, 10);
            Material skirt = Visuals.Textured(skirtText.albedo, Color.white, .55f, 0, new Vector2(1 / (1.1f * skirtText.aspect), 1 / 1.1f), unique: true);
            skirt.SetTextureOffset("_BaseMap", new Vector2(0, .5f));
            Material vinylRed = Visuals.Paint(Visuals.Hex("C8202C"), .72f);
            Material vinylBlue = Visuals.Paint(Visuals.Hex("1C2A7A"), .7f);
            Material steel = Visuals.Surface(Surfaces.Steel(Visuals.Hex("B9C0C8"), 30, .15f), new Vector2(1, 2));
            Material[] ropes = { Visuals.Paint(Visuals.Hex("D8202C"), .78f), Visuals.Paint(Visuals.Hex("F4F4F2"), .78f), Visuals.Paint(Visuals.Hex("128A44"), .78f) };
            Material[] pads = { Visuals.Paint(Visuals.Hex("C8202C"), .7f), Visuals.Paint(Visuals.Hex("F2F2F0"), .7f), Visuals.Paint(Visuals.Hex("128A44"), .7f) };
            Material strip = Visuals.Glow(Visuals.Hex("FF2E8A"), 3.2f);

            Visuals.Mesh("Lona", MeshKit.RoundedBox(new Vector3(Ring * 2 + .3f, .2f, Ring * 2 + .3f), .06f), t, new Vector3(0, -.1f, 0), Vector3.one, canvas);
            Visuals.Mesh("Delantal", MeshKit.RoundedBox(new Vector3(Apron * 2, .22f, Apron * 2), .08f, 3, 2.2f), t, new Vector3(0, -.12f, 0), Vector3.one, apronTop);
            Visuals.Mesh("Faldón", MeshKit.RoundedBox(new Vector3(Apron * 2 - .05f, 1.1f, Apron * 2 - .05f), .05f, 2, 1), t, new Vector3(0, -.78f, 0), Vector3.one, skirt);
            Visuals.Mesh("Base", MeshKit.RoundedBox(new Vector3(Apron * 2 - .3f, 5, Apron * 2 - .3f), .05f, 2, 2), t, new Vector3(0, -3.8f, 0), Vector3.one,
                Visuals.Surface(Surfaces.PaintedMetal(Visuals.Hex("1B1A22"), 24, .2f, .1f, 6), new Vector2(1, 1)));
            // A glowing strip under the apron edge.
            for (int side = 0; side < 4; side++)
            {
                Quaternion turn = Quaternion.Euler(0, side * 90, 0);
                Box(t, "Luz del delantal", turn * new Vector3(0, -1.36f, Apron - .04f), new Vector3(Apron * 2 - .1f, .05f, .05f), strip, .02f, turn, shadows: false);
            }

            for (int x = -1; x <= 1; x += 2)
                for (int z = -1; z <= 1; z += 2)
                {
                    var post = new Vector3(x * Ring, 0, z * Ring);
                    Visuals.Mesh("Poste", MeshKit.Cylinder(20), t, post + Vector3.up * .82f, new Vector3(.2f, 1.72f, .2f), steel);
                    Visuals.Mesh("Remate", MeshKit.Sphere(16, 10), t, post + Vector3.up * 1.7f, Vector3.one * .24f, steel);
                    for (int r = 0; r < RopeHeights.Length; r++)
                        Visuals.Mesh("Esquinero", MeshKit.RoundedBox(new Vector3(.3f, .27f, .3f), .1f), t, post + Vector3.up * RopeHeights[r],
                            Quaternion.Euler(0, 45, 0), Vector3.one, pads[r]);
                    Visuals.Mesh("Funda", MeshKit.Cylinder(16), t, post + Vector3.up * .2f, new Vector3(.3f, .4f, .3f), x * z > 0 ? vinylRed : vinylBlue);
                }
            for (int side = 0; side < 4; side++)
            {
                Quaternion turn = Quaternion.Euler(0, side * 90, 0);
                for (int r = 0; r < RopeHeights.Length; r++)
                    ropeVisuals.Add((Visuals.Mesh("Cuerda", MeshKit.Capsule(.055f, Ring * 2 - .3f, 14, 4), t, turn * new Vector3(0, RopeHeights[r], Ring),
                        turn * Quaternion.Euler(0, 0, 90), Vector3.one, ropes[r]).transform, RopeHeights[r]));
                // Turnbuckle ties between the ropes at the middle of each side.
                Visuals.Mesh("Amarre", MeshKit.Cylinder(8), t, turn * new Vector3(0, .69f, Ring), turn, new Vector3(.03f, .82f, .03f), ropes[1]);
            }
        }

        private void BuildPit(Transform t)
        {
            Material floor = Visuals.Surface(Surfaces.Concrete(Visuals.Hex("3A3640"), 71, .7f, .6f), new Vector2(1, 1));
            Visuals.Mesh("Fondo del foso", MeshKit.RoundedBox(new Vector3(60, 1, 60), .1f, 1, 4), t, new Vector3(0, PitFloor - .5f, 0), Vector3.one, floor);
            // Red haze glowing up from the pit.
            var puffs = new List<Vector4>();
            var random = new System.Random(19);
            for (int i = 0; i < 60; i++)
            {
                float a = (float)random.NextDouble() * Mathf.PI * 2, d = Apron + .6f + (float)random.NextDouble() * (StandStart - Apron - 1);
                puffs.Add(new Vector4(Mathf.Cos(a) * d, PitFloor + .8f + (float)random.NextDouble() * 1.8f, Mathf.Sin(a) * d, 1.4f + (float)random.NextDouble() * 1.6f));
            }
            StageEffects.Puffs(t, "Humo del foso", puffs, Visuals.Hex("3B1426"), Visuals.Hex("12070F"), .55f, 1.5f, Visuals.Hex("8A1C34"), 1.5f);
            Light(t, "Brillo del foso", new Vector3(0, PitFloor + 1.4f, 5.5f), Visuals.Hex("FF2850"), 12, 13);
        }

        private void BuildStands(Transform t)
        {
            Material concrete = Visuals.Surface(Surfaces.Concrete(Visuals.Hex("4B4756"), 72, .4f, .3f), new Vector2(1, 1));
            Material seats = Visuals.Palette(Surfaces.Palette(Decor.CrowdColors, "multitud"), .45f);
            Material rail = Visuals.Surface(Surfaces.Steel(Visuals.Hex("9AA0AA"), 31, .25f), new Vector2(1, 1));
            var sign = TextureKit.Sign("   LUCHA LIBRE - GANGFIGHT - ARENA DE LA IA - ARRIBA MEXICO -   ", Visuals.Hex("05040A"), Visuals.Hex("FFC23C"), true, 8);
            ledBoard = Visuals.Textured(sign.albedo, Color.white, .3f, 0, new Vector2(1 / (.7f * sign.aspect), 1 / .7f), sign.emission, Color.white * 3.2f, unique: true);
            ledBoard.SetTextureOffset("_BaseMap", new Vector2(0, .5f));
            var crowd = new List<MeshKit.Part>();
            var seatParts = new Decor.Batch();
            var random = new System.Random(9);
            for (int side = 0; side < 4; side++)
            {
                Quaternion turn = Quaternion.Euler(0, side * 90, 0);
                bool wide = side % 2 == 0;
                for (int k = 0; k < Tiers; k++)
                {
                    float z0 = StandStart + k * TierDepth, top = FirstTier + k * TierRise;
                    float half = wide ? z0 + TierDepth : z0;
                    Vector3 center = turn * new Vector3(0, (top + PitFloor) / 2, z0 + TierDepth / 2);
                    Visuals.Mesh("Grada", MeshKit.RoundedBox(new Vector3(half * 2, top - PitFloor, TierDepth), .02f, 1, 3), t, center, turn, Vector3.one, concrete);
                    // A continuous seat row; people stand in front of it.
                    seatParts.Add(MeshKit.RoundedBox(new Vector3(half * 2 - .2f, .12f, .38f), .03f, 1), seats,
                        turn * new Vector3(0, top + .42f, z0 + TierDepth - .25f), turn, Vector3.one, true, Decor.SeatRed - (k % 3 == 0 ? 1 : 0));
                    seatParts.Add(MeshKit.RoundedBox(new Vector3(half * 2 - .2f, .4f, .06f), .02f, 1), seats,
                        turn * new Vector3(0, top + .62f, z0 + TierDepth - .08f), turn, Vector3.one, true, Decor.SeatRed - (k % 3 == 0 ? 1 : 0));
                    int people = Mathf.FloorToInt(half * 2 / .58f);
                    for (int i = 0; i < people; i++)
                    {
                        if (random.NextDouble() < .07)
                            continue;
                        float x = -half + (i + .5f) * (half * 2 / people) + ((float)random.NextDouble() - .5f) * .12f;
                        Vector3 feet = turn * new Vector3(x, top, z0 + .38f + (float)random.NextDouble() * .1f);
                        Vector3 toward = -(turn * Vector3.forward) + new Vector3(-feet.x, 0, -feet.z).normalized * .3f;
                        Decor.Fan(crowd, random, feet, toward.normalized, 1 + k * .03f);
                    }
                }
                // Barrier with an LED board along the front of the first tier.
                Visuals.Mesh("Pantalla LED", MeshKit.RoundedBox(new Vector3((StandStart) * 2, .7f, .12f), .02f, 1, 1), t,
                    turn * new Vector3(0, FirstTier + .35f, StandStart - .08f), turn, Vector3.one, ledBoard, false);
                seatParts.Add(MeshKit.Tube($"baranda-{side}", new[] { new Vector3(-StandStart, 0, 0), new Vector3(StandStart, 0, 0) }, .04f, 8), rail,
                    turn * new Vector3(0, FirstTier + 1.05f, StandStart + .05f), turn, Vector3.one);
            }
            seatParts.Build(t, "Asientos");
            Material audience = Visuals.Custom("GangFightCrowd", "multitud");
            audience.SetTexture("_BaseMap", Surfaces.Palette(Decor.CrowdColors, "multitud"));
            audience.SetColor("_Wash", Visuals.Hex("120E22"));
            audience.SetColor("_Spot", Visuals.Hex("7A5CFF") * .9f);
            for (int start = 0; start < crowd.Count; start += 2400)
            {
                Mesh mesh = MeshKit.Combine(crowd.GetRange(start, Mathf.Min(2400, crowd.Count - start)), "Público");
                // The shader moves people up and down, so pad the bounds.
                Bounds bounds = mesh.bounds;
                bounds.Expand(new Vector3(0, .8f, 0));
                mesh.bounds = bounds;
                Visuals.Mesh("Público", mesh, t, Vector3.zero, Vector3.one, audience, false);
            }
            StageEffects.Flashes(t, new Vector3(0, 2, 16), new Vector3(34, 6, 6), 5);
            StageEffects.Flashes(t, new Vector3(16, 2, 0), new Vector3(6, 6, 30), 3);
            StageEffects.Flashes(t, new Vector3(-16, 2, 0), new Vector3(6, 6, 30), 3);
            // Soft washes so the crowd reads in the dark.
            Light(t, "Luz de gradas", new Vector3(0, 9, 17), Visuals.Hex("8C6CFF"), 9, 18);
            Light(t, "Luz de gradas", new Vector3(17, 9, 0), Visuals.Hex("FF6FB0"), 7, 16);
            Light(t, "Luz de gradas", new Vector3(-17, 9, 0), Visuals.Hex("4FD0FF"), 7, 16);
        }

        private void BuildRig(Transform t)
        {
            var rig = new Decor.Batch();
            Material truss = Visuals.Surface(Surfaces.Steel(Visuals.Hex("2C2F38"), 32, .2f), new Vector2(1, 1));
            Material housing = Visuals.Paint(Visuals.Hex("16171C"), .5f, .4f);
            Material lens = Visuals.Glow(Visuals.Hex("FFF4DC"), 9);
            float height = 8.6f, half = 5.4f;
            // Box truss: four chords and zig-zag braces on each side of the square.
            for (int side = 0; side < 4; side++)
            {
                Quaternion turn = Quaternion.Euler(0, side * 90, 0);
                for (int c = 0; c < 4; c++)
                {
                    var offset = new Vector3(0, (c / 2) * .4f - .2f, (c % 2) * .4f - .2f);
                    rig.Add(MeshKit.Tube("cuerda-armazon", new[] { new Vector3(-half - .2f, 0, 0), new Vector3(half + .2f, 0, 0) }, .03f, 6), truss,
                        turn * (new Vector3(0, height, half) + offset), turn, Vector3.one);
                }
                for (int i = 0; i < 27; i++)
                {
                    float x0 = -half + i * .4f;
                    rig.Add(MeshKit.Tube("diagonal", new[] { new Vector3(0, -.2f, 0), new Vector3(.4f, .2f, 0) }, .015f, 4), truss,
                        turn * new Vector3(x0, height, half - .2f), turn, Vector3.one, false);
                    rig.Add(MeshKit.Tube("diagonal", new[] { new Vector3(0, -.2f, 0), new Vector3(.4f, .2f, 0) }, .015f, 4), truss,
                        turn * new Vector3(x0, height, half + .2f), turn, Vector3.one, false);
                }
                // Hanging cables up into the dark.
                rig.Add(MeshKit.Tube("colgante", new[] { Vector3.zero, Vector3.up * 9 }, .02f, 4), truss, turn * new Vector3(half, height, half), Quaternion.identity, Vector3.one, false);
            }
            // Fixed key lights at the corners and par cans along the sides.
            for (int i = 0; i < 4; i++)
            {
                float angle = Mathf.PI / 4 + i * Mathf.PI / 2;
                var position = new Vector3(Mathf.Sin(angle) * half * 1.2f, height - .35f, Mathf.Cos(angle) * half * 1.2f);
                Vector3 direction = (new Vector3(0, .6f, 0) - position).normalized;
                Light(t, "Reflector", position, Visuals.Hex("FFE9CC"), 26, 24, LightType.Spot, direction, 50, i < 2);
                Quaternion aim = Quaternion.FromToRotation(Vector3.down, direction);
                rig.Add(MeshKit.Cylinder(16, true, .85f), housing, position - direction * .25f, aim, new Vector3(.55f, .55f, .55f));
                rig.Add(MeshKit.Cylinder(16), lens, position + direction * .02f, aim, new Vector3(.42f, .03f, .42f), false);
                StageEffects.Shaft(t, position, new Vector3(0, -.2f, 0), 2.6f, Visuals.Hex("FFF1D6"), .22f, .6f, .6f);
            }
            for (int side = 0; side < 4; side++)
            {
                Quaternion turn = Quaternion.Euler(0, side * 90, 0);
                for (int i = 0; i < 5; i++)
                {
                    Vector3 position = turn * new Vector3(-3.2f + i * 1.6f, height - .45f, half);
                    Vector3 direction = (new Vector3(0, 0, 0) - position).normalized;
                    Quaternion aim = Quaternion.FromToRotation(Vector3.down, direction);
                    rig.Add(MeshKit.Cylinder(12, true, .9f), housing, position, aim, new Vector3(.26f, .32f, .26f));
                    rig.Add(MeshKit.Cylinder(12), Visuals.Glow(i % 2 == 0 ? Visuals.Hex("FF4FA3") : Visuals.Hex("6FD8FF"), 5), position + direction * .17f, aim,
                        new Vector3(.2f, .02f, .2f), false);
                }
            }
            // Moving heads on the far side that sweep colored beams over the crowd.
            Color[] colors = { Visuals.Hex("FF3C8E"), Visuals.Hex("3CD6FF"), Visuals.Hex("B06CFF"), Visuals.Hex("FFC23C") };
            for (int i = 0; i < 4; i++)
            {
                var head = new GameObject("Cabeza móvil").transform;
                head.SetParent(t, false);
                head.localPosition = new Vector3(-6 + i * 4, height + .3f, 12.5f);
                Visuals.Mesh("Cuerpo", MeshKit.RoundedBox(new Vector3(.4f, .5f, .4f), .08f), head, Vector3.zero, Vector3.one, housing);
                Visuals.Mesh("Lente", MeshKit.Cylinder(12), head, new Vector3(0, -.26f, 0), new Vector3(.28f, .02f, .28f), Visuals.Glow(colors[i], 8), false);
                MeshRenderer beam = StageEffects.Shaft(head, Vector3.zero, Vector3.down * 18, 2.4f, colors[i], .14f, .4f, .5f);
                beam.transform.localPosition = Vector3.zero;
                beam.transform.localRotation = Quaternion.identity;
                beam.transform.localScale = new Vector3(2.4f, 18, 2.4f);
                Light light = null;
                if (i == 1)
                {
                    var host = new GameObject("Luz móvil");
                    host.transform.SetParent(head, false);
                    host.transform.localRotation = Quaternion.LookRotation(Vector3.down, Vector3.forward);
                    light = host.AddComponent<Light>();
                    light.type = LightType.Spot;
                    light.color = colors[i];
                    light.intensity = 14;
                    light.range = 26;
                    light.spotAngle = 22;
                    light.innerSpotAngle = 10;
                    light.shadows = LightShadows.None;
                }
                movers.Add((head, light, i * 1.7f, .35f + i * .07f, i % 2 == 0 ? 1 : -1));
            }
            rig.Build(t, "Armazón");
            Light(t, "Contraluz rosa", new Vector3(-9, 5, 9), Visuals.Hex("FF3C8E"), 16, 24);
            Light(t, "Contraluz azul", new Vector3(9, 5, 9), Visuals.Hex("3CD6FF"), 16, 24);
        }

        private void BuildShow(Transform t)
        {
            // Center-hung screen.
            var screenText = TextureKit.Sign("GANGFIGHT", Visuals.Hex("08060F"), Visuals.Hex("FFD23F"), true, 14);
            screenLoop = Visuals.Textured(screenText.albedo, Color.white, .2f, 0, null, screenText.emission, Color.white * 3, unique: true);
            Material frame = Visuals.Paint(Visuals.Hex("101116"), .5f, .5f);
            float h = 12.6f;
            Visuals.Mesh("Marcador", MeshKit.RoundedBox(new Vector3(5, 2.6f, 5), .1f), t, new Vector3(0, h, 0), Vector3.one, frame, false);
            for (int side = 0; side < 4; side++)
            {
                Quaternion turn = Quaternion.Euler(0, side * 90, 0);
                Visuals.Mesh("Pantalla", MeshKit.Quad(), t, turn * new Vector3(0, h, -2.52f), turn, new Vector3(4.6f, 4.6f / screenText.aspect * 1.6f, 1), screenLoop, false);
            }
            // Giant entrance wall on the far side with the four champions' masks.
            var wallText = TextureKit.Sign("ARENA GANGFIGHT", Visuals.Hex("C8202C"), Visuals.Hex("FFF3D6"), true, 12);
            Material wall = Visuals.Textured(wallText.albedo, Color.white, .3f, 0, null, wallText.emission, Color.white * 1.8f);
            float wallZ = StandStart + Tiers * TierDepth + .6f, wallY = FirstTier + Tiers * TierRise + 2.6f;
            Visuals.Mesh("Manta", MeshKit.RoundedBox(new Vector3(14, 14 / wallText.aspect, .12f), .03f), t, new Vector3(0, wallY, wallZ), Quaternion.identity, Vector3.one, wall, false);
            for (int i = 0; i < 4; i++)
            {
                Texture2D face = FighterLook.Masks(i)[(int)Expression.Angry];
                var banner = Visuals.Textured(face, Color.white, .35f, 0, new Vector2(.42f, .72f), unique: true);
                banner.SetTextureOffset("_BaseMap", new Vector2(.29f, .16f));
                float x = (i < 2 ? -1 : 1) * (11 + (i % 2) * 5);
                Vector3 at = new(x, wallY + 1.2f, wallZ - 1.5f);
                Visuals.Mesh("Estandarte", MeshKit.Quad(), t, at, Quaternion.identity, new Vector3(3.6f, 5.2f, 1), banner, false);
                Visuals.Mesh("Asta", MeshKit.Cylinder(8), t, at + Vector3.up * 2.7f, Quaternion.Euler(0, 0, 90), new Vector3(.08f, 4, .08f), frame, false);
            }
            // Papel picado across the far half, high above the action.
            for (int i = 0; i < 4; i++)
            {
                float z = 4 + i * 4;
                Decor.PapelPicado(t, $"arena{i}", new Vector3(-18, 9.5f + i * .6f, z), new Vector3(18, 9.5f + i * .6f, z + 1.5f), 1.6f, .5f);
            }
            for (int i = 0; i < 3; i++)
            {
                float x = -14 + i * 14;
                Decor.PapelPicado(t, $"lado{i}", new Vector3(x, 10.5f, -2), new Vector3(x + 2, 10.5f, 18), 1.8f, .5f);
            }
            // Ceiling far above, lost in the haze.
            Visuals.Mesh("Techo", MeshKit.RoundedBox(new Vector3(70, 1, 70), .1f, 1), t, new Vector3(0, 19, 0), Vector3.one, Visuals.Paint(Visuals.Hex("0B0A10"), .2f), false);
        }

        private void Animate(float time)
        {
            foreach (var (rope, height) in ropeVisuals)
            {
                Vector3 p = rope.localPosition;
                p.y = Mathf.MoveTowards(p.y, slack ? .08f + height * .05f : height, Time.deltaTime * 2.5f);
                rope.localPosition = p;
            }
            if (ledBoard)
                ledBoard.SetTextureOffset("_BaseMap", new Vector2(time * .02f, .5f));
            if (screenLoop)
                screenLoop.SetColor("_EmissionColor", Color.white * (2.4f + Mathf.Sin(time * 2.4f) * .6f));
            foreach (var (head, light, phase, speed, sweep) in movers)
            {
                if (!head)
                    continue;
                float a = time * speed + phase;
                head.localRotation = Quaternion.Euler(Mathf.Sin(a) * 38 - 20, Mathf.Sin(a * .7f) * 50 * sweep, 0);
            }
        }
    }
}
