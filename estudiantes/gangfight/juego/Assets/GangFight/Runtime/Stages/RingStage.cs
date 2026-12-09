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
        // The entrance ramp climbs through the middle of the far stands to a lit portal.
        private const float AisleHalf = 2.4f, PortalHalf = 3.3f;
        private const int AisleTiers = 6;
        private Material ledBoard, screenLoop, portalScreen;
        private readonly List<(Transform head, Light light, float phase, float speed, float sweep)> movers = new();
        private readonly List<Collider> ropes = new();
        private readonly List<(Transform rope, float height)> ropeVisuals = new();
        // The tie at the middle of each side, which follows its ropes down when they go slack.
        private readonly List<Transform> ties = new();
        private bool legsFreed, slack;
        // In sudden death the ropes go slack and drop onto the apron, so a stalled round always ends.
        private const float SlackPressure = .05f;

        public override string Id => "coliseo";
        public override float KillHeight => -3.2f;
        public override float HalfSize => Ring;
        public override float CameraDistanceScale => .92f;
        public override Vector3 CameraDirection => new Vector3(0, .58f, -1).normalized;

        // Broadcast lighting: a dim top fill, the ring lit by hard white spots through haze, the arena falling
        // into a cool dark with distance. Neutral grade; the color comes from the LEDs, ropes and crowd.
        public override Ambience Ambience => new()
        {
            SkyTop = Visuals.Hex("05060A"), SkyHorizon = Visuals.Hex("0B0D15"), SkyBottom = Visuals.Hex("030305"),
            SunColor = Visuals.Hex("FFF3E4"), SunDirection = new Vector3(.12f, .97f, -.22f), SunIntensity = .6f, SunSize = 0,
            Clouds = 0, Stars = 0, ShadowStrength = .75f, HorizonGlow = 0,
            AmbientSky = Visuals.Hex("232A40"), AmbientEquator = Visuals.Hex("171B2A"), AmbientGround = Visuals.Hex("0A0A0E"),
            AmbientIntensity = 1.12f, Bounce = Visuals.Hex("3A3438"),
            FogColor = Visuals.Hex("0D1019"), FogDensity = .019f, Reflections = .7f, ProbeOffset = new Vector3(0, 2.2f, 0),
            Exposure = .05f, Bloom = .75f, BloomThreshold = 1, Contrast = 14, Saturation = 4, Vignette = .3f, LensDirt = .3f,
            Grain = .1f, Fringe = .03f, Flares = .2f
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
            BuildEntrance(t);
            BuildRig(t);
            BuildShow(t);
            StageMotion.On(t).Add(Animate);
        }

        private static Mesh[] ropeMeshes;

        private void BuildRing(Transform t)
        {
            Material canvas = Visuals.Surface(ColiseoKit.Canvas(), Vector2.one, null, 1, 1.2f);
            Material apronTop = Visuals.Surface(Surfaces.Concrete(Visuals.Hex("1C2036"), 1, .5f, 0, 2), new Vector2(1, 1), null, 1.3f);
            Material skirt = Visuals.Textured(ColiseoKit.Skirt(), Color.white, .45f);
            Material vinylRed = Visuals.Paint(Visuals.Hex("B81E2A"), .72f);
            Material vinylBlue = Visuals.Paint(Visuals.Hex("1C2A7A"), .7f);
            Material steel = Visuals.Surface(Surfaces.Steel(Visuals.Hex("B9C0C8"), 30, .15f), new Vector2(1, 2));
            Material[] pads = { Visuals.Paint(Visuals.Hex("C8202C"), .62f), Visuals.Paint(Visuals.Hex("ECECEA"), .62f), Visuals.Paint(Visuals.Hex("128A44"), .62f) };
            Material strip = Visuals.Glow(Visuals.Hex("FF2E8A"), 2.2f);
            // Ropes in the colors of the flag, wrapped in black tape every metre or so.
            Material rope = Visuals.Palette(Surfaces.Palette(new[] { Visuals.Hex("D8202C"), Visuals.Hex("F4F4F2"), Visuals.Hex("128A44"), Visuals.Hex("1A1A1E") },
                "coliseo-cuerdas"), .72f);
            if (ropeMeshes == null)
            {
                ropeMeshes = new Mesh[RopeHeights.Length];
                for (int r = 0; r < RopeHeights.Length; r++)
                {
                    var geo = new AzoteaGeo();
                    geo.Add(MeshKit.Capsule(.055f, Ring * 2 - .3f, 14, 4), Matrix4x4.identity, Vector2.zero, Surfaces.PaletteCell(r));
                    foreach (float along in new[] { -2.7f, -1.35f, 0, 1.35f, 2.7f })
                        geo.Add(MeshKit.Cylinder(14), Matrix4x4.TRS(new Vector3(0, along, 0), Quaternion.identity, new Vector3(.122f, .08f, .122f)), Vector2.zero,
                            Surfaces.PaletteCell(3));
                    ropeMeshes[r] = geo.Build($"cuerda-{r}");
                }
            }

            Visuals.Mesh("Lona", MeshKit.RoundedBox(new Vector3(Ring * 2 + .3f, .2f, Ring * 2 + .3f), .06f), t, new Vector3(0, -.1f, 0), Vector3.one, canvas);
            Visuals.Mesh("Delantal", MeshKit.RoundedBox(new Vector3(Apron * 2, .22f, Apron * 2), .08f, 3, 2.2f), t, new Vector3(0, -.12f, 0), Vector3.one, apronTop);
            Visuals.Mesh("Faldón", MeshKit.RoundedBox(new Vector3(Apron * 2 - .05f, 1.1f, Apron * 2 - .05f), .05f, 2), t, new Vector3(0, -.78f, 0), Vector3.one, skirt);
            Visuals.Mesh("Base", MeshKit.RoundedBox(new Vector3(Apron * 2 - .3f, 5, Apron * 2 - .3f), .05f, 2, 2), t, new Vector3(0, -3.8f, 0), Vector3.one,
                Visuals.Surface(Surfaces.PaintedMetal(Visuals.Hex("16161C"), 24, .2f, .1f, 6), new Vector2(1, 1)));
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
                    // Turnbuckle hooks between the pads and the post.
                    for (int r = 0; r < RopeHeights.Length; r++)
                        Visuals.Mesh("Tensor", MeshKit.Cylinder(8), t, post + Vector3.up * RopeHeights[r] + new Vector3(-x, 0, -z).normalized * .2f,
                            Quaternion.LookRotation(new Vector3(-x, 0, -z)) * Quaternion.Euler(90, 0, 0), new Vector3(.035f, .14f, .035f), steel, false);
                }
            for (int side = 0; side < 4; side++)
            {
                Quaternion turn = Quaternion.Euler(0, side * 90, 0);
                for (int r = 0; r < RopeHeights.Length; r++)
                    ropeVisuals.Add((Visuals.Mesh("Cuerda", ropeMeshes[r], t, turn * new Vector3(0, RopeHeights[r], Ring), turn * Quaternion.Euler(0, 0, 90),
                        Vector3.one, rope).transform, RopeHeights[r]));
                // Turnbuckle ties between the ropes at the middle of each side.
                ties.Add(Visuals.Mesh("Amarre", MeshKit.Cylinder(8), t, turn * new Vector3(0, .69f, Ring), turn, new Vector3(.03f, .82f, .03f), pads[1]).transform);
            }
        }

        private void BuildPit(Transform t)
        {
            Material floor = Visuals.Surface(Surfaces.Concrete(Visuals.Hex("26262C"), 71, .7f, .6f), new Vector2(1, 1));
            Visuals.Mesh("Fondo del foso", MeshKit.RoundedBox(new Vector3(60, 1, 60), .1f, 1, 4), t, new Vector3(0, PitFloor - .5f, 0), Vector3.one, floor);
            // Stage smoke pooling in the pit, cool and faintly lit from the ring above.
            var puffs = new List<Vector4>();
            var random = new System.Random(19);
            for (int i = 0; i < 44; i++)
            {
                float a = (float)random.NextDouble() * Mathf.PI * 2, d = Apron + .8f + (float)random.NextDouble() * (StandStart - Apron - 1.4f);
                puffs.Add(new Vector4(Mathf.Cos(a) * d, PitFloor + .8f + (float)random.NextDouble() * 1.8f, Mathf.Sin(a) * d, 1.4f + (float)random.NextDouble() * 1.6f));
            }
            StageEffects.Puffs(t, "Humo del foso", puffs, Visuals.Hex("3A3E4E"), Visuals.Hex("0C0E14"), .5f, 1.5f, Visuals.Hex("161C30"), 1.2f);
            // Lucha libre posters pasted along the pit walls under the LED boards.
            var posters = new AzoteaGeo();
            for (int side = 0; side < 4; side++)
            {
                Quaternion turn = Quaternion.Euler(0, side * 90, 0);
                Vector3 right = turn * Vector3.right, normal = turn * Vector3.back;
                int count = 0;
                for (float x = -StandStart + 1.1f; x < StandStart - 1; x += 1.32f + (float)random.NextDouble() * .25f, count++)
                {
                    Vector3 at = turn * new Vector3(x, -2.15f + (float)random.NextDouble() * .12f, StandStart - .012f);
                    int cell = (side * 5 + count * 3 + (int)(random.NextDouble() * 2)) % ColiseoKit.Posters;
                    Quaternion tilt = Quaternion.AngleAxis(((float)random.NextDouble() - .5f) * 4, normal);
                    posters.Panel(at, tilt * right * .5f, tilt * Vector3.up * .72f, ColiseoKit.PosterCell(cell));
                }
            }
            Visuals.Mesh("Carteles", posters.Build("carteles"), t, Vector3.zero, Vector3.one, Visuals.Textured(ColiseoKit.PosterAtlas(), new Color(.92f, .9f, .88f), .2f), false);
        }

        // Whether a fan or a seat at x on tier k of a side stands where the entrance cuts through the far stands.
        private static bool InEntrance(int side, int k, float x) => side == 0 && ((k >= 1 && k < AisleTiers && Mathf.Abs(x) < AisleHalf + .1f) ||
            (k >= AisleTiers && Mathf.Abs(x) < PortalHalf + .3f));

        private void BuildStands(Transform t)
        {
            Material concrete = Visuals.Surface(Surfaces.Concrete(Visuals.Hex("34353E"), 72, .4f, .3f), new Vector2(1, 1));
            Material seats = Visuals.Palette(Surfaces.Palette(Decor.CrowdColors, "multitud"), .45f);
            Material rail = Visuals.Surface(Surfaces.Steel(Visuals.Hex("9AA0AA"), 31, .25f), new Vector2(1, 1));
            Material barricade = Visuals.Foliage(ColiseoKit.Barricade(), new Color(.78f, .8f, .84f), .5f);
            var led = ColiseoKit.LedBoard();
            ledBoard = Visuals.Textured(led.albedo, Color.white, .3f, 0, new Vector2(1 / (.7f * 1024 / 48f), 1 / .7f), led.glow, Color.white * 2.6f, unique: true);
            ledBoard.SetTextureOffset("_BaseMap", new Vector2(0, .5f));
            var crowd = new List<MeshKit.Part>();
            var stand = new Decor.Batch();
            var fences = new AzoteaGeo();
            var random = new System.Random(9);
            for (int side = 0; side < 4; side++)
            {
                Quaternion turn = Quaternion.Euler(0, side * 90, 0);
                bool wide = side % 2 == 0;
                for (int k = 0; k < Tiers; k++)
                {
                    float z0 = StandStart + k * TierDepth, top = FirstTier + k * TierRise;
                    float half = wide ? z0 + TierDepth : z0;
                    // The far stands open in the middle for the entrance ramp (lower tiers only; the portal covers the rest).
                    bool cut = side == 0 && k >= 1 && k < AisleTiers;
                    foreach (var (from, to) in cut ? new[] { (-half, -AisleHalf), (AisleHalf, half) } : new[] { (-half, half) })
                    {
                        float mid = (from + to) * .5f, width = to - from;
                        stand.Add(MeshKit.RoundedBox(new Vector3(width, top - PitFloor, TierDepth), .02f, 1, 3), concrete,
                            turn * new Vector3(mid, (top + PitFloor) / 2, z0 + TierDepth / 2), turn, Vector3.one);
                        // A continuous seat row; people stand in front of it.
                        int color = Decor.SeatRed - (k % 3 == 0 ? 1 : 0);
                        stand.Add(MeshKit.RoundedBox(new Vector3(width - .2f, .12f, .38f), .03f, 1), seats, turn * new Vector3(mid, top + .42f, z0 + TierDepth - .25f), turn,
                            Vector3.one, true, color);
                        stand.Add(MeshKit.RoundedBox(new Vector3(width - .2f, .4f, .06f), .02f, 1), seats, turn * new Vector3(mid, top + .62f, z0 + TierDepth - .08f), turn,
                            Vector3.one, true, color);
                    }
                    int people = Mathf.FloorToInt(half * 2 / .58f);
                    for (int i = 0; i < people; i++)
                    {
                        if (random.NextDouble() < .07)
                            continue;
                        float x = -half + (i + .5f) * (half * 2 / people) + ((float)random.NextDouble() - .5f) * .12f;
                        if (InEntrance(side, k, x))
                            continue;
                        Vector3 feet = turn * new Vector3(x, top, z0 + .38f + (float)random.NextDouble() * .1f);
                        Vector3 toward = -(turn * Vector3.forward) + new Vector3(-feet.x, 0, -feet.z).normalized * .3f;
                        Decor.Fan(crowd, random, feet, toward.normalized, 1 + k * .03f);
                    }
                }
                // LED board along the front of the first tier with a steel barricade on top; the far side leaves
                // room for the ramp.
                foreach (var (from, to) in side == 0 ? new[] { (-StandStart, -AisleHalf), (AisleHalf, StandStart) } : new[] { (-StandStart, StandStart) })
                {
                    float mid = (from + to) * .5f, width = to - from;
                    Vector3 board = turn * new Vector3(mid, FirstTier + .35f, StandStart - .08f);
                    var mesh = MeshKit.RoundedBox(new Vector3(width, .7f, .12f), .02f, 1, 1);
                    MeshRenderer screen = Visuals.Mesh("Pantalla LED", mesh, t, board, turn, Vector3.one, ledBoard, false);
                    Vector3 right = turn * Vector3.right;
                    fences.Panel(turn * new Vector3(mid, FirstTier + 1.25f, StandStart - .1f), right * (width * .5f), Vector3.up * .55f,
                        new Rect(from / 2.2f, 0, width / 2.2f, 1));
                    stand.Add(MeshKit.Tube($"baranda-{side}-{from:F1}", new[] { new Vector3(from, 0, 0), new Vector3(to, 0, 0) }, .035f, 8), rail,
                        turn * new Vector3(0, FirstTier + 1.79f, StandStart - .1f), turn, Vector3.one);
                }
            }
            stand.Build(t, "Gradas");
            Visuals.Mesh("Vallas", fences.Build("vallas"), t, Vector3.zero, Vector3.one, barricade, false);
            // Fan banners hung over the barricades.
            var banners = new AzoteaGeo();
            (int side, float x, int cell)[] hung = { (0, -6.2f, 6), (0, 4.6f, 7), (1, -3.4f, 3), (1, 5.1f, 0), (3, 2.2f, 6), (3, -5.6f, 5), (0, -4.0f, 1) };
            foreach (var (side, x, cell) in hung)
            {
                Quaternion turn = Quaternion.Euler(0, side * 90, 0);
                Vector3 right = turn * Vector3.right;
                banners.Panel(turn * new Vector3(x, FirstTier + 1.32f, StandStart - .16f), right * .42f, Vector3.up * .6f, ColiseoKit.PosterCell(cell));
            }
            Visuals.Mesh("Mantas", banners.Build("mantas"), t, Vector3.zero, Vector3.one, Visuals.Textured(ColiseoKit.PosterAtlas(), new Color(.88f, .86f, .84f), .15f), false);
            Material audience = Visuals.Custom("GangFightCrowd", "multitud");
            audience.SetTexture("_BaseMap", Surfaces.Palette(Decor.CrowdColors, "multitud"));
            audience.SetColor("_Wash", Visuals.Hex("1A1E30"));
            audience.SetColor("_Spot", Visuals.Hex("5A6696") * .8f);
            for (int start = 0; start < crowd.Count; start += 2400)
            {
                Mesh mesh = MeshKit.Combine(crowd.GetRange(start, Mathf.Min(2400, crowd.Count - start)), "Público");
                // The shader moves people up and down, so pad the bounds.
                Bounds bounds = mesh.bounds;
                bounds.Expand(new Vector3(0, .8f, 0));
                mesh.bounds = bounds;
                Visuals.Mesh("Público", mesh, t, Vector3.zero, Vector3.one, audience, false);
            }
            StageEffects.Flashes(t, new Vector3(0, 2.5f, 15), new Vector3(34, 6, 9), 9);
            StageEffects.Flashes(t, new Vector3(15, 2.5f, 0), new Vector3(9, 6, 30), 5);
            StageEffects.Flashes(t, new Vector3(-15, 2.5f, 0), new Vector3(9, 6, 30), 5);
            // Dim house lights on the front rows so the barricades, banners and posters read in the dark.
            Light(t, "Luz de gradas", new Vector3(0, 8, 5.6f), Visuals.Hex("BFC8FF"), 9, 16, LightType.Spot, new Vector3(0, -.75f, .66f), 75);
            Light(t, "Luz de gradas", new Vector3(5.6f, 8, 0), Visuals.Hex("FFC9E4"), 6, 15, LightType.Spot, new Vector3(.66f, -.75f, 0), 75);
            Light(t, "Luz de gradas", new Vector3(-5.6f, 8, 0), Visuals.Hex("BFE8FF"), 6, 15, LightType.Spot, new Vector3(-.66f, -.75f, 0), 75);
        }

        // The entrance: a carpeted ramp with LED edges climbing through the far stands to a portal whose back
        // wall is a screen, with smoke and two beams on it.
        private void BuildEntrance(Transform t)
        {
            float z0 = StandStart, y0 = FirstTier, z1 = StandStart + AisleTiers * TierDepth, y1 = FirstTier + AisleTiers * TierRise;
            float length = new Vector2(z1 - z0, y1 - y0).magnitude, pitch = Mathf.Atan2(y1 - y0, z1 - z0) * Mathf.Rad2Deg;
            Quaternion slope = Quaternion.Euler(-pitch, 0, 0);
            var middle = new Vector3(0, (y0 + y1) * .5f - .08f, (z0 + z1) * .5f);
            Material carpet = Visuals.Surface(Surfaces.Planks(Visuals.Hex("4E1018"), Visuals.Hex("300810"), 1, 77, null, 0, 1.5f), new Vector2(1, 3), null, .6f);
            Material frame = Visuals.Surface(Surfaces.Steel(Visuals.Hex("3A3E48"), 33, .2f), new Vector2(1, 1));
            Material pinkGlow = Visuals.Glow(Visuals.Hex("FF4F9A"), 2), cyanGlow = Visuals.Glow(Visuals.Hex("3CE0FF"), 2), warm = Visuals.Glow(Visuals.Hex("FFD9A0"), 4);
            Box(t, "Rampa", middle, new Vector3(AisleHalf * 2 - .1f, .16f, length + .1f), carpet, .02f, slope, 0, true, 1);
            foreach (float side in new[] { -1f, 1f })
            {
                Box(t, "Orilla de la rampa", middle + new Vector3(side * (AisleHalf - .12f), .14f, 0), new Vector3(.08f, .1f, length), side < 0 ? pinkGlow : cyanGlow, .02f, slope,
                    0, false, 1);
                // Light posts along the ramp.
                for (int i = 1; i < 5; i++)
                {
                    float f = i / 5f;
                    var at = new Vector3(side * (AisleHalf - .05f), Mathf.Lerp(y0, y1, f), Mathf.Lerp(z0, z1, f));
                    Box(t, "Poste de luz", at + Vector3.up * .45f, new Vector3(.12f, .9f, .12f), frame, .02f, null, 0, false, 1);
                    Visuals.Mesh("Foco", MeshKit.Sphere(10, 8), t, at + Vector3.up * .95f, Vector3.one * .14f, warm, false);
                }
            }
            // The portal: steel pillars and lintel with chasing light bars, the tunnel and its screen.
            float top = y1 + 3.6f, zp = z1 + .1f;
            foreach (float side in new[] { -1f, 1f })
            {
                Box(t, "Pilar", new Vector3(side * PortalHalf, (y1 + top) * .5f, zp), new Vector3(.6f, top - y1, .7f), frame, .04f, null, 0, true, 1);
                Box(t, "Barra de luz", new Vector3(side * (PortalHalf - .32f), (y1 + top) * .5f, zp - .3f), new Vector3(.08f, top - y1 - .3f, .08f), side < 0 ? pinkGlow : cyanGlow,
                    .02f, null, 0, false, 1);
            }
            Box(t, "Dintel", new Vector3(0, top + .35f, zp), new Vector3(PortalHalf * 2 + .6f, .7f, .7f), frame, .04f, null, 0, true, 1);
            for (int i = 0; i < 14; i++)
                Visuals.Mesh("Foco", MeshKit.Sphere(8, 6), t, new Vector3(-PortalHalf + .1f + i * (PortalHalf * 2 - .2f) / 13, top + .35f, zp - .37f), Vector3.one * .16f, warm, false);
            Box(t, "Túnel", new Vector3(0, (y1 + top) * .5f, zp + 1.6f), new Vector3(PortalHalf * 2 - .6f, top - y1, .1f), Visuals.Paint(Visuals.Hex("08080C"), .2f), .02f, null, 0,
                false, 1);
            Box(t, "Techo del túnel", new Vector3(0, top - .05f, zp + .8f), new Vector3(PortalHalf * 2 - .6f, .1f, 1.6f), Visuals.Paint(Visuals.Hex("08080C"), .2f), .02f, null, 0,
                false, 1);
            portalScreen = Visuals.Textured(ColiseoKit.EntranceScreen(), Color.white, .2f, 0, null, ColiseoKit.EntranceScreen(), Color.white * 2.2f, unique: true);
            Visuals.Mesh("Pantalla de entrada", MeshKit.Quad(), t, new Vector3(0, y1 + 1.9f, zp + 1.5f), Quaternion.identity, new Vector3(PortalHalf * 2 - .8f, 3.2f, 1),
                portalScreen, false);
            StageEffects.Smoke(t, new Vector3(-PortalHalf + .6f, y1 + .1f, zp + .2f), new Color(.75f, .78f, .9f, .25f), 1.5f, 1.4f, .25f, 5);
            StageEffects.Smoke(t, new Vector3(PortalHalf - .6f, y1 + .1f, zp + .2f), new Color(.75f, .78f, .9f, .25f), 1.5f, 1.4f, .25f, 5);
            // Two spots from the rig crossing on the ramp.
            foreach (float side in new[] { -1f, 1f })
            {
                var from = new Vector3(side * 4.2f, 8.2f, 5.4f);
                StageEffects.Shaft(t, from, new Vector3(0, y0 + 1.2f, z0 + 2.2f), .9f, Visuals.Hex("FFF1D6"), .14f, .7f, .6f);
            }
        }

        private void BuildRig(Transform t)
        {
            var rig = new Decor.Batch();
            Material truss = Visuals.Surface(Surfaces.Steel(Visuals.Hex("8C929C"), 32, .2f), new Vector2(1, 1));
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
                // Chain hoists up into the dark.
                rig.Add(MeshKit.Tube("colgante", new[] { Vector3.zero, Vector3.up * 9 }, .02f, 4), truss, turn * new Vector3(half, height, half), Quaternion.identity, Vector3.one, false);
            }
            // Four hard key lights at the corners, through the haze, and par cans along the sides.
            for (int i = 0; i < 4; i++)
            {
                float angle = Mathf.PI / 4 + i * Mathf.PI / 2;
                var position = new Vector3(Mathf.Sin(angle) * half * 1.2f, height - .35f, Mathf.Cos(angle) * half * 1.2f);
                Vector3 direction = (new Vector3(0, .6f, 0) - position).normalized;
                Light(t, "Reflector", position, Visuals.Hex("FFF1DE"), 40, 24, LightType.Spot, direction, 48, i < 2);
                Quaternion aim = Quaternion.FromToRotation(Vector3.down, direction);
                rig.Add(MeshKit.Cylinder(16, true, .85f), housing, position - direction * .25f, aim, new Vector3(.55f, .55f, .55f));
                rig.Add(MeshKit.Cylinder(16), lens, position + direction * .02f, aim, new Vector3(.42f, .03f, .42f), false);
                StageEffects.Shaft(t, position, new Vector3(0, -.2f, 0), 2.8f, Visuals.Hex("FFF3E0"), .26f, .6f, .6f);
            }
            for (int side = 0; side < 4; side++)
            {
                Quaternion turn = Quaternion.Euler(0, side * 90, 0);
                for (int i = 0; i < 5; i++)
                {
                    Vector3 position = turn * new Vector3(-3.2f + i * 1.6f, height - .45f, half);
                    Vector3 target = turn * new Vector3(-2.4f + i * 1.2f, 0, 2.2f);
                    Vector3 direction = (target - position).normalized;
                    Quaternion aim = Quaternion.FromToRotation(Vector3.down, direction);
                    rig.Add(MeshKit.Cylinder(12, true, .9f), housing, position, aim, new Vector3(.26f, .32f, .26f));
                    rig.Add(MeshKit.Cylinder(12), Visuals.Glow(i % 2 == 0 ? Visuals.Hex("FFF1D6") : Visuals.Hex("FF4FA3"), 5), position + direction * .17f, aim,
                        new Vector3(.2f, .02f, .2f), false);
                    // The middle can of each side throws a narrow beam that crowns the ring with light.
                    if (i == 2)
                        StageEffects.Shaft(t, position + direction * .2f, target, .75f, Visuals.Hex("FFE8D0"), .14f, .7f, .5f);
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
                MeshRenderer beam = StageEffects.Shaft(head, Vector3.zero, Vector3.down * 18, 2.4f, colors[i], .12f, .4f, .5f);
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
                    light.intensity = 12;
                    light.range = 26;
                    light.spotAngle = 22;
                    light.innerSpotAngle = 10;
                    light.shadows = LightShadows.None;
                }
                movers.Add((head, light, i * 1.7f, .35f + i * .07f, i % 2 == 0 ? 1 : -1));
            }
            rig.Build(t, "Armazón");
            Light(t, "Contraluz", new Vector3(0, 6, 14), Visuals.Hex("5A6CFF"), 9, 22);
        }

        private void BuildShow(Transform t)
        {
            // Center-hung screen showing the arena mask.
            screenLoop = Visuals.Textured(ColiseoKit.EntranceScreen(), Color.white, .2f, 0, null, ColiseoKit.EntranceScreen(), Color.white * 2.4f, unique: true);
            Material frame = Visuals.Paint(Visuals.Hex("101116"), .5f, .5f);
            float h = 12.6f;
            Visuals.Mesh("Marcador", MeshKit.RoundedBox(new Vector3(5, 2.6f, 5), .1f), t, new Vector3(0, h, 0), Vector3.one, frame, false);
            for (int side = 0; side < 4; side++)
            {
                Quaternion turn = Quaternion.Euler(0, side * 90, 0);
                Visuals.Mesh("Pantalla", MeshKit.Quad(), t, turn * new Vector3(0, h, -2.52f), turn, new Vector3(4.6f, 2.3f, 1), screenLoop, false);
            }
            // Giant banners of the arena's stars hung from the roof over the stands.
            Material posters = Visuals.Textured(ColiseoKit.PosterAtlas(), Color.white, .25f);
            var banners = new AzoteaGeo();
            float wallZ = StandStart + Tiers * TierDepth + .6f, wallY = FirstTier + Tiers * TierRise + 3.2f;
            for (int i = 0; i < 6; i++)
            {
                float x = -12.5f + i * 5;
                banners.Panel(new Vector3(x, wallY, wallZ - 1.5f), Vector3.right * 1.6f, Vector3.up * 2.3f, ColiseoKit.PosterCell(i));
                Visuals.Mesh("Asta", MeshKit.Cylinder(8), t, new Vector3(x, wallY + 2.45f, wallZ - 1.5f), Quaternion.Euler(0, 0, 90), new Vector3(.08f, 3.6f, .08f), frame, false);
            }
            Visuals.Mesh("Estandartes", banners.Build("estandartes"), t, Vector3.zero, Vector3.one, posters, false);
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
            // Each tie spans its side's ropes (14 cm under the bottom one, 2 cm over the top one), so it drops onto the
            // apron with them in sudden death and stands back up when the next round tightens them.
            int count = RopeHeights.Length;
            for (int side = 0; side < ties.Count; side++)
            {
                float low = Mathf.Max(.01f, ropeVisuals[side * count].rope.localPosition.y - .14f);
                float high = ropeVisuals[side * count + count - 1].rope.localPosition.y + .02f;
                Transform tie = ties[side];
                Vector3 at = tie.localPosition;
                at.y = (low + high) * .5f;
                tie.localPosition = at;
                tie.localScale = new Vector3(.03f, high - low, .03f);
            }
            if (ledBoard)
                ledBoard.SetTextureOffset("_BaseMap", new Vector2(time * .02f, .5f));
            if (screenLoop)
                screenLoop.SetColor("_EmissionColor", Color.white * (2.1f + Mathf.Sin(time * 2.4f) * .5f));
            if (portalScreen)
                portalScreen.SetColor("_EmissionColor", Color.white * (1.9f + Mathf.Sin(time * 1.3f) * .5f));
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
