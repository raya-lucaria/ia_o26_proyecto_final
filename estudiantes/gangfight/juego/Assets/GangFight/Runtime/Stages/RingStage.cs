using System.Collections.Generic;
using UnityEngine;

namespace GangFight
{
    // A lucha libre ring above a dark pit. Elastic ropes push fighters back into the ring; to win you lift
    // a rival over the top rope or slide them out under the bottom one, then off the apron.
    internal sealed class RingStage : Stage
    {
        private const float Ring = 3.6f, Apron = 4.1f;
        private static readonly float[] RopeHeights = { .48f, .9f, 1.3f };
        private readonly List<(Transform person, float baseY, float phase, float speed)> crowd = new();

        public override string Id => "coliseo";
        public override float KillHeight => -3.2f;
        public override float HalfSize => Ring;
        public override float CameraDistanceScale => .92f;
        public override Vector3 CameraDirection => new Vector3(0, .58f, -1).normalized;

        public override Ambience Ambience => new()
        {
            SkyTop = Visuals.Hex("07060F"), SkyHorizon = Visuals.Hex("1D1236"), SkyBottom = Visuals.Hex("050409"),
            SunColor = Visuals.Hex("C9D6FF"), SunDirection = new Vector3(.25f, .9f, -.35f), SunIntensity = .55f, SunSize = 0,
            Clouds = 0, Stars = 0, ShadowStrength = .55f,
            AmbientSky = Visuals.Hex("3A3168"), AmbientEquator = Visuals.Hex("2A1E3A"), AmbientGround = Visuals.Hex("0D0A14"),
            AmbientIntensity = 1.15f, FogColor = Visuals.Hex("150E26"), FogDensity = .018f,
            Exposure = .2f, Bloom = .95f, BloomThreshold = 1f, Contrast = 16, Saturation = 18, Vignette = .34f
        };

        public override void Build()
        {
            // Mat and apron share one level; the ring sits on a tall base over the pit.
            Solid(root, "Lona", new Vector3(0, -.6f, 0), new Vector3(Apron * 2, 1.2f, Apron * 2));
            var bouncy = new PhysicsMaterial("Cuerda")
            {
                bounciness = .78f,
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
            // Rope elasticity: a fighter pressed into the ropes below the top rope is pushed back in.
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
                    fighter.BodyAt(0).AddForce(push * 160, ForceMode.Acceleration);
            }
            float t = clock;
            foreach (var (person, baseY, phase, speed) in crowd)
            {
                Vector3 local = person.localPosition;
                local.y = baseY + Mathf.Abs(Mathf.Sin(t * speed + phase)) * .14f;
                person.localPosition = local;
            }
        }

        public override void BuildScenery()
        {
            Transform t = new GameObject("Arena de lucha").transform;
            t.SetParent(root, false);
            Material canvas = Visuals.Textured(TextureKit.Canvas(Visuals.Hex("E9E4DA"), "GANGFIGHT", Visuals.Hex("C8323C")), Color.white, .25f);
            Material skirt = Visuals.Textured(TextureKit.Stripes(Visuals.Hex("1D2B6B"), Visuals.Hex("2A3D8F"), 14), Color.white, .35f,
                0, new Vector2(6, 1));
            Material apronEdge = Visuals.Paint(Visuals.Hex("C8323C"), .4f);
            Material steel = Visuals.Paint(Visuals.Hex("B8C0CC"), .75f, .9f);
            Material pad = Visuals.Paint(Visuals.Hex("C8323C"), .5f);
            Material[] ropes = { Visuals.Paint(Visuals.Hex("D8323A"), .55f), Visuals.Paint(Visuals.Hex("F2F2F2"), .55f), Visuals.Paint(Visuals.Hex("1E9A4E"), .55f) };

            Visuals.Mesh("Lona", MeshKit.RoundedBox(new Vector3(Ring * 2 + .3f, .2f, Ring * 2 + .3f), .06f), t, new Vector3(0, -.1f, 0), Vector3.one, canvas);
            Visuals.Mesh("Delantal", MeshKit.RoundedBox(new Vector3(Apron * 2, .22f, Apron * 2), .08f), t, new Vector3(0, -.12f, 0), Vector3.one, apronEdge);
            Visuals.Mesh("Faldón", MeshKit.RoundedBox(new Vector3(Apron * 2 - .05f, 3.2f, Apron * 2 - .05f), .05f), t, new Vector3(0, -1.85f, 0), Vector3.one, skirt);
            Visuals.Mesh("Base", MeshKit.Cylinder(8), t, new Vector3(0, -6, 0), Quaternion.Euler(0, 22.5f, 0),
                new Vector3(Apron * 2.2f, 5, Apron * 2.2f), Visuals.Paint(Visuals.Hex("120E1C"), .2f));

            for (int x = -1; x <= 1; x += 2)
                for (int z = -1; z <= 1; z += 2)
                {
                    var post = new Vector3(x * Ring, 0, z * Ring);
                    Visuals.Mesh("Poste", MeshKit.Cylinder(20), t, post + Vector3.up * .82f, new Vector3(.2f, 1.72f, .2f), steel);
                    Visuals.Mesh("Remate", MeshKit.Sphere(16, 10), t, post + Vector3.up * 1.7f, Vector3.one * .24f, steel);
                    foreach (float height in RopeHeights)
                        Visuals.Mesh("Esquinero", MeshKit.RoundedBox(new Vector3(.3f, .26f, .3f), .1f), t, post + Vector3.up * height,
                            Quaternion.Euler(0, 45, 0), Vector3.one, pad);
                }
            for (int side = 0; side < 4; side++)
            {
                Quaternion turn = Quaternion.Euler(0, side * 90, 0);
                for (int r = 0; r < RopeHeights.Length; r++)
                    Visuals.Mesh("Cuerda", MeshKit.Capsule(.055f, Ring * 2 - .3f), t, turn * new Vector3(0, RopeHeights[r], Ring),
                        turn * Quaternion.Euler(0, 0, 90), Vector3.one, ropes[r]);
            }
            // Ring steps on one corner.
            Material stepPaint = Visuals.Paint(Visuals.Hex("2A2E3D"), .5f, .6f);
            for (int i = 0; i < 3; i++)
                Visuals.Mesh("Escalón", MeshKit.RoundedBox(new Vector3(1.2f, .35f, .5f), .05f), t,
                    new Vector3(-Apron - .4f - i * .45f, -.3f - i * .45f, -Apron + .9f), Quaternion.Euler(0, 0, 0), Vector3.one, stepPaint);

            BuildStands(t);
            BuildLights(t);
        }

        private void BuildStands(Transform t)
        {
            // A stepped seating bowl; the profile runs from the top row down so the steps face the ring.
            const int tiers = 7;
            var profile = new List<Vector2>();
            for (int tier = tiers - 1; tier >= 0; tier--)
            {
                float radius = 11.2f + tier * 1.7f, height = -3.6f + tier * 1.15f;
                profile.Add(new Vector2(height, radius + 1.7f));
                profile.Add(new Vector2(height, radius));
                profile.Add(new Vector2(height - 1.15f, radius));
            }
            Material bowl = Visuals.Paint(Visuals.Hex("3A2F66"), .25f);
            Visuals.Mesh("Gradas", MeshKit.Lathe("gradas", profile.ToArray(), 72), t, Vector3.zero, Vector3.one, bowl, false);
            Material rail = Visuals.Glow(Visuals.Hex("FF3C8E"), 2.6f);
            Visuals.Mesh("Barandal", MeshKit.Torus(11.15f, .05f, 72, 6), t, new Vector3(0, -3.6f + .55f, 0), Quaternion.identity, Vector3.one, rail, false);
            Visuals.Mesh("Barandal", MeshKit.Torus(11.2f + (tiers - 1) * 1.7f + 1.6f, .06f, 96, 6), t, new Vector3(0, -3.6f + (tiers - 1) * 1.15f + .9f, 0),
                Quaternion.identity, Vector3.one, Visuals.Glow(Visuals.Hex("3CD6FF"), 2.4f), false);

            Mesh body = MeshKit.Capsule(.2f, .32f, 10, 4);
            Mesh head = MeshKit.Sphere(10, 6);
            Color[] shirts =
            {
                Visuals.Hex("E8452C"), Visuals.Hex("13B5B8"), Visuals.Hex("F6B93B"), Visuals.Hex("9B6CF2"), Visuals.Hex("F2F2F2"),
                Visuals.Hex("1E9A4E"), Visuals.Hex("FF7EB6"), Visuals.Hex("2D4BD8")
            };
            Color[] skins = { Visuals.Hex("C98B5E"), Visuals.Hex("8D5A3B"), Visuals.Hex("E3AE86"), Visuals.Hex("6B4630") };
            var random = new System.Random(9);
            for (int tier = 0; tier < tiers; tier++)
            {
                float radius = 11.2f + tier * 1.7f + .75f;
                float height = -3.6f + tier * 1.15f;
                int people = 44 + tier * 9;
                for (int i = 0; i < people; i++)
                {
                    if (random.NextDouble() < .1)
                        continue;
                    float angle = (i + (float)random.NextDouble() * .5f) / people * Mathf.PI * 2;
                    var position = new Vector3(Mathf.Sin(angle) * radius, height, Mathf.Cos(angle) * radius);
                    var person = new GameObject("Aficionado").transform;
                    person.SetParent(t, false);
                    person.localPosition = position;
                    person.localRotation = Quaternion.LookRotation(-new Vector3(position.x, 0, position.z));
                    Color shirt = shirts[random.Next(shirts.Length)];
                    Visuals.Mesh("Cuerpo", body, person, Vector3.up * .36f, Vector3.one, Visuals.Paint(shirt, .3f), false);
                    Visuals.Mesh("Cabeza", head, person, Vector3.up * .82f, Vector3.one * .3f, Visuals.Paint(skins[random.Next(skins.Length)], .3f), false);
                    crowd.Add((person, position.y, (float)random.NextDouble() * 6.28f, 3 + (float)random.NextDouble() * 4));
                }
            }
            // Soft fill on the crowd so the stands read in the dark.
            for (int i = 0; i < 4; i++)
            {
                float angle = i * Mathf.PI / 2 + Mathf.PI / 4;
                Light(t, "Luz de gradas", new Vector3(Mathf.Sin(angle) * 15, 4, Mathf.Cos(angle) * 15), i % 2 == 0 ? Visuals.Hex("8C6CFF") : Visuals.Hex("FF6FB0"), 9, 16);
            }
        }

        private void BuildLights(Transform t)
        {
            Material truss = Visuals.Paint(Visuals.Hex("2B2F3A"), .6f, .8f);
            float trussHeight = 9.5f;
            for (int side = 0; side < 4; side++)
            {
                Quaternion turn = Quaternion.Euler(0, side * 90, 0);
                Visuals.Mesh("Armazón", MeshKit.RoundedBox(new Vector3(9.5f, .35f, .35f), .04f), t,
                    turn * new Vector3(0, trussHeight, 4.6f), turn, Vector3.one, truss, false);
            }
            Material shaft = Visuals.Custom("GangFightShaft");
            shaft.SetColor("_Color", Visuals.Hex("FFF1D6"));
            shaft.SetFloat("_Intensity", .11f);
            Material lamp = Visuals.Glow(Visuals.Hex("FFF4DC"), 8);
            for (int i = 0; i < 4; i++)
            {
                float angle = Mathf.PI / 4 + i * Mathf.PI / 2;
                var position = new Vector3(Mathf.Sin(angle) * 4.6f, trussHeight - .3f, Mathf.Cos(angle) * 4.6f);
                Vector3 direction = (new Vector3(0, 0, 0) - position).normalized;
                Light(t, "Reflector", position, Visuals.Hex("FFE9CC"), 15, 22, LightType.Spot, direction, 52, i < 2);
                Visuals.Mesh("Foco", MeshKit.Cylinder(16), t, position, Quaternion.FromToRotation(Vector3.down, direction),
                    new Vector3(.5f, .3f, .5f), lamp, false);
                Visuals.Mesh("Haz", MeshKit.Shaft(), t, position, Quaternion.FromToRotation(Vector3.down, direction),
                    new Vector3(3.1f, position.magnitude * 1.05f, 3.1f), shaft, false);
            }
            Light(t, "Contraluz rosa", new Vector3(-9, 4, 9), Visuals.Hex("FF3C8E"), 18, 26);
            Light(t, "Contraluz azul", new Vector3(9, 4, 9), Visuals.Hex("3CD6FF"), 18, 26);

            // Big screens on two sides.
            var (albedo, emission, aspect) = TextureKit.Sign("¡LUCHA!", Visuals.Hex("0A0814"), Visuals.Hex("FFD23F"), true, 14);
            Material screen = Visuals.Textured(albedo, Color.white, .2f, 0, null, emission, Color.white * 3.5f);
            for (int side = -1; side <= 1; side += 2)
                Visuals.Mesh("Pantalla", MeshKit.RoundedBox(new Vector3(6.5f, 6.5f / aspect, .2f), .05f), t,
                    new Vector3(side * 14, 7.5f, 14), Quaternion.Euler(0, side * 45, 0), Vector3.one, screen, false);
            var banner = TextureKit.Sign("ARENA GANGFIGHT", Visuals.Hex("C8323C"), Visuals.Hex("FFF3D6"), true, 12);
            Material bannerPaint = Visuals.Textured(banner.albedo, Color.white, .3f, 0, null, banner.emission, Color.white * 1.6f);
            Visuals.Mesh("Manta", MeshKit.RoundedBox(new Vector3(12, 12 / banner.aspect, .1f), .03f), t,
                new Vector3(0, 8.6f, 19.5f), Quaternion.identity, Vector3.one, bannerPaint, false);
        }
    }
}
