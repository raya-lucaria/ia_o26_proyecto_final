using System.Collections.Generic;
using UnityEngine;

namespace GangFight
{
    // A plank-and-steel suspension bridge across the Barranca del Cobre at sunrise, between two lookouts walled
    // in dry stone on top of rock towers. The wind rocks the bridge from side to side, harder in gusts. Toss
    // rivals under or over the hand ropes into the canyon, or off the lookouts' canyon edge. The scenery
    // (canyon, forest, river, teleférico) is built by CanyonKit.
    internal sealed class CanyonStage : Stage
    {
        private const float Span = 5.5f, Width = 2.2f, LedgeEnd = 11.5f, LedgeHalf = 3.5f, RailHeight = 1.05f;
        private Rigidbody bridge;
        private MovingPlatform motion;

        public override string Id => "barranca";
        public override float KillHeight => -5;
        public override float HalfSize => 8;
        public override float CameraDistanceScale => .95f;
        public override Vector3 CameraDirection => new Vector3(.05f, .62f, -1).normalized;

        // Sunrise behind the camera's right shoulder: the low sun rakes along the walls and throws long shadows up
        // the canyon, the far spurs fade into blue haze and mist lies in the bottom of the gorge.
        public override Ambience Ambience => new()
        {
            SkyTop = Visuals.Hex("4E7EC4"), SkyHorizon = Visuals.Hex("F4CDA6"), SkyBottom = Visuals.Hex("8C8280"),
            SunColor = Visuals.Hex("FFC994"), SunDirection = new Vector3(.62f, .34f, -.55f), SunIntensity = 2.75f, SunSize = .03f, HorizonGlow = 1.2f,
            Clouds = .4f, CloudColor = Visuals.Hex("FFE2CC"), CloudShade = Visuals.Hex("8E8EAA"), ShadowStrength = .86f,
            AmbientSky = Visuals.Hex("7E9ED6"), AmbientEquator = Visuals.Hex("B9A28E"), AmbientGround = Visuals.Hex("6A5242"),
            AmbientIntensity = 1.15f, Bounce = Visuals.Hex("B4794E"),
            FogColor = Visuals.Hex("9DAAC2"), FogDensity = .003f, Reflections = .8f, ProbeOffset = new Vector3(0, 2, 0),
            Exposure = .12f, Bloom = .42f, BloomThreshold = 1.1f, Saturation = 4, Contrast = 14, Vignette = .24f, LensDirt = .12f, Grain = .07f,
            ShadowTone = Visuals.Hex("5E6E9C"), HighlightTone = Visuals.Hex("FFD2A4"), ToneBalance = 0
        };

        // Gentle roll most of the time, stronger when a gust comes down the canyon.
        private Quaternion Sway(float time)
        {
            float gust = Mathf.SmoothStep(0, 1, Mathf.Clamp01(Mathf.Sin(time * 2 * Mathf.PI / 16) * 1.4f));
            float roll = Mathf.Sin(time * 2 * Mathf.PI / 3.1f) * (2.2f + gust * 4);
            float yaw = Mathf.Sin(time * 2 * Mathf.PI / 5.3f + 1) * .6f * (1 + gust);
            return Quaternion.Euler(roll, yaw, 0);
        }

        private Vector3 Bob(float time) => Vector3.up * (Mathf.Sin(time * 2 * Mathf.PI / 3.1f * 2) * .03f);

        public override void Build()
        {
            for (int side = -1; side <= 1; side += 2)
            {
                float middle = side * (Span + LedgeEnd) / 2;
                Solid(root, "Risco", new Vector3(middle, -1, 0), new Vector3(LedgeEnd - Span, 2, LedgeHalf * 2));
                // Boulders close the ledge at the back and the sides; only the canyon edge is open.
                Solid(root, "Peñasco", new Vector3(side * (LedgeEnd + .3f), .6f, 0), new Vector3(.6f, 1.4f, LedgeHalf * 2 + 1.2f), layer: 0);
                Solid(root, "Peñasco", new Vector3(middle, .55f, LedgeHalf + .3f), new Vector3(LedgeEnd - Span, 1.3f, .6f), layer: 0);
                Solid(root, "Peñasco", new Vector3(middle, .55f, -LedgeHalf - .3f), new Vector3(LedgeEnd - Span, 1.3f, .6f), layer: 0);
                // Posts anchoring the bridge on each ledge, as tall as CanyonKit.BridgeRig draws them, and the portal
                // beam joining their tops, so a thrown fighter hits what it sees.
                for (int z = -1; z <= 1; z += 2)
                    Solid(root, "Poste del puente", new Vector3(side * (Span + .3f), (CanyonKit.PostTop + .05f) / 2, z * (Width / 2 + .15f)),
                        new Vector3(.22f, CanyonKit.PostTop + .05f, .22f), layer: 0);
                Solid(root, "Viga del portal", new Vector3(side * (Span + .3f), CanyonKit.PostTop - .05f, 0), new Vector3(.2f, .2f, Width + .8f), layer: 0);
            }
            bridge = Platform("Puente colgante", Vector3.zero, Quaternion.identity);
            motion = bridge.GetComponent<MovingPlatform>();
            Transform b = bridge.transform;
            Solid(b, "Tablones", new Vector3(0, -.1f, 0), new Vector3(Span * 2 + .2f, .2f, Width));
            for (int z = -1; z <= 1; z += 2)
            {
                var rail = new GameObject("Pasamanos");
                rail.transform.SetParent(b, false);
                rail.transform.SetLocalPositionAndRotation(new Vector3(0, RailHeight, z * Width / 2), Quaternion.Euler(0, 0, 90));
                var capsule = rail.AddComponent<CapsuleCollider>();
                capsule.radius = .05f;
                capsule.height = Span * 2;
            }
            Material crate = Visuals.Enabled ? Visuals.Surface(CanyonKit.Crate(151), null, Visuals.Hex("E8DCCB")) : null;
            Prop("Caja", new Vector3(-9.6f, .36f, 2.2f), new Vector3(.72f, .72f, .72f), 4, crate);
            Prop("Caja", new Vector3(9.4f, .36f, -2.3f), new Vector3(.72f, .72f, .72f), 4, crate);
        }

        public override void ResetMotion()
        {
            base.ResetMotion();
            motion.Teleport(arena.Center, Sway(0));
            if (Visuals.Enabled)
                Smoothing.Snap(bridge);
        }

        public override void Step(float dt)
        {
            base.Step(dt);
            motion.MoveTo(arena.Center + Bob(clock), Sway(clock), dt);
        }

        public override (Vector3 position, Vector3 facing) Spawn(int order, int count, float baseAngle)
        {
            Vector3[] seats = { new(-8.2f, 0, -1.3f), new(8.2f, 0, 1.3f), new(-8.2f, 0, 1.5f), new(8.2f, 0, -1.5f) };
            Vector3 seat = seats[order % seats.Length];
            return (seat, seat.x < 0 ? Vector3.right : Vector3.left);
        }

        public override bool IsOut(Vector3 position) =>
            position.y < arena.Center.y + KillHeight || (position - arena.Center).sqrMagnitude > 40 * 40;

        // ---------- Scenery ----------

        public override void BuildScenery()
        {
            Transform t = Group("Barranca");
            Material rock = CanyonKit.Rock(true);
            CanyonKit.Walls(t, rock);
            CanyonKit.Rims(t, rock);
            for (int side = -1; side <= 1; side += 2)
                CanyonKit.Tower(t, rock, side);
            CanyonKit.River(t);
            CanyonKit.Mist(t);
            CanyonKit.FloraMaterials flora = CanyonKit.Flora(rock);
            CanyonKit.Forest(t, flora);
            Material[] blankets =
            {
                Visuals.Surface(Surfaces.Blanket(new[] { Visuals.Hex("C8202C"), Visuals.Hex("F2B32E"), Visuals.Hex("1D3FB8"), Visuals.Hex("F4E9D0") }, 185), new Vector2(1, 1), null, 1, 1.2f),
                Visuals.Surface(Surfaces.Blanket(new[] { Visuals.Hex("1E8A47"), Visuals.Hex("E0459A"), Visuals.Hex("F2B32E"), Visuals.Hex("222226") }, 187), new Vector2(1, 1), null, 1, 1.2f)
            };
            BuildLookouts(t, flora, blankets);
            BuildBridge(t, blankets);
            CanyonKit.Hawks(t, 4);
        }

        private static void BuildLookouts(Transform t, CanyonKit.FloraMaterials flora, Material[] blankets)
        {
            var batch = new Decor.Batch();
            for (int side = -1; side <= 1; side += 2)
                CanyonKit.Lookout(batch, flora, side);
            Material weave = Visuals.Surface(Surfaces.Petate(Visuals.Hex("C9A46C"), 2701), new Vector2(3, 2));
            Material weaveDark = Visuals.Surface(Surfaces.Petate(Visuals.Hex("6A3E22"), 2702), new Vector2(6, 1));
            CanyonKit.Crafts(batch, weave, weaveDark, blankets);
            Material post = Visuals.Surface(CanyonKit.Board(2831), null, Visuals.Hex("8A7460"));
            CanyonKit.Sign(batch, post, "BARRANCA DEL COBRE", new Vector3(-9.4f, 1.45f, -3.72f), 2.6f);
            batch.Build(t, "Miradores");
        }

        private void BuildBridge(Transform t, Material[] blankets)
        {
            Transform visual = Smoothing.Follow(bridge, arena.VisualRoot, "Puente colgante");
            Material[] boards =
            {
                Visuals.Surface(CanyonKit.Board(2811), null, Color.white),
                Visuals.Surface(CanyonKit.Board(2812), null, Visuals.Hex("E2D6C4")),
                Visuals.Surface(CanyonKit.Board(2813), null, Visuals.Hex("D2A27A"))
            };
            Material steel = Visuals.Surface(Surfaces.Steel(Visuals.Hex("8E9296"), 2821, .45f), new Vector2(1, 1));
            Material dark = Visuals.Surface(Surfaces.Steel(Visuals.Hex("55585C"), 2822, .6f), new Vector2(1, 4));
            CanyonKit.BridgeDeck(visual, boards, steel, dark);
            Material post = Visuals.Surface(CanyonKit.Board(2832), null, Visuals.Hex("7A6656"));
            Material cable = Visuals.Paint(Visuals.Hex("8C9094"), .5f, .85f);
            Material concrete = Visuals.Surface(Surfaces.Concrete(Visuals.Hex("6E6862"), 2, .8f, .6f, 1.5f), new Vector2(1, 1));
            CanyonKit.BridgeRig(t, visual, post, steel, cable, concrete, blankets);
            CanyonKit.Teleferico(t, concrete, steel);
        }
    }
}
