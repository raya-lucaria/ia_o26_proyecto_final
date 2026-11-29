using System.Collections.Generic;
using UnityEngine;

namespace GangFight
{
    // A sacred cenote in Yucatán: a wooden deck over clear turquoise water inside a limestone cavern, lit by a
    // shaft of sun from the opening above. Two plank platforms hang from ropes and swing at the sides, and a rock
    // shelf at the back is a jump away. Falling into the water ends the round.
    internal sealed class CenoteStage : Stage
    {
        private const float DeckX = 4.1f, DeckZ = 3.4f, Water = -2.2f, SwingHeight = 13f, SwingAngle = 4.2f, SwingPeriod = 6.5f;
        private readonly Rigidbody[] swings = new Rigidbody[2];
        private readonly MovingPlatform[] swingMotion = new MovingPlatform[2];
        private ParticleSystem splash, ripples;
        // Nearly overhead, so the beam through the opening lands on the deck.
        private static readonly Vector3 SunRay = new Vector3(.14f, .96f, .2f).normalized;

        public override string Id => "cenote";
        public override float KillHeight => -2.6f;
        public override float HalfSize => 4.6f;
        public override Vector3 CameraDirection => new Vector3(.08f, .72f, -1).normalized;
        internal override bool HasWater => true;
        internal float WaterLevel => arena.Center.y + Water;

        public override Ambience Ambience => new()
        {
            SkyTop = Visuals.Hex("3C7AD8"), SkyHorizon = Visuals.Hex("BFE2F2"), SkyBottom = Visuals.Hex("3A5A4A"),
            SunColor = Visuals.Hex("FFF1D2"), SunDirection = SunRay, SunIntensity = 2.6f, SunSize = .03f,
            Clouds = .35f, CloudColor = Visuals.Hex("FFFFFF"), CloudShade = Visuals.Hex("A8B8C8"), ShadowStrength = .92f,
            AmbientSky = Visuals.Hex("4E6A78"), AmbientEquator = Visuals.Hex("2E4A48"), AmbientGround = Visuals.Hex("2A8A8E"),
            AmbientIntensity = .85f, Bounce = Visuals.Hex("3AA6A0"),
            FogColor = Visuals.Hex("2E5A5C"), FogDensity = .018f, Reflections = 1.1f, ProbeOffset = new Vector3(0, .4f, 0),
            Exposure = .35f, Bloom = .75f, BloomThreshold = 1f, Saturation = 14, Contrast = 18, Vignette = .32f,
            LensDirt = .2f, Grain = .1f, ShadowTone = Visuals.Hex("2E7A88"), HighlightTone = Visuals.Hex("FFE0A8"), ToneBalance = 10
        };

        private (Vector3 position, Quaternion rotation) SwingPose(int side, float time)
        {
            // Each platform hangs from a pivot near the ceiling and swings along the cave, out of phase.
            float angle = Mathf.Sin(time * 2 * Mathf.PI / SwingPeriod + side * 1.6f) * SwingAngle * (side == 0 ? 1 : -1);
            Quaternion turn = Quaternion.Euler(angle, 0, angle * .35f);
            var pivot = new Vector3(side == 0 ? -6.25f : 6.25f, SwingHeight, 0);
            return (arena.Center + pivot + turn * new Vector3(0, -SwingHeight, 0), turn);
        }

        public override void Build()
        {
            Solid(root, "Plataforma", new Vector3(0, -.2f, 0), new Vector3(DeckX * 2, .4f, DeckZ * 2));
            // Corner posts you can grab when you are thrown over the edge.
            for (int x = -1; x <= 1; x += 2)
                for (int z = -1; z <= 1; z += 2)
                    Solid(root, "Poste", new Vector3(x * (DeckX - .12f), .45f, z * (DeckZ - .12f)), new Vector3(.18f, .9f, .18f), layer: 0);
            // A limestone shelf behind the deck, a short jump up.
            Solid(root, "Repisa", new Vector3(0, .1f, DeckZ + 2.15f), new Vector3(5.4f, 1, 2.3f));
            for (int i = 0; i < 2; i++)
            {
                var (position, rotation) = SwingPose(i, 0);
                Rigidbody swing = swings[i] = Platform(i == 0 ? "Columpio poniente" : "Columpio oriente", position - arena.Center, rotation);
                swingMotion[i] = swing.GetComponent<MovingPlatform>();
                Solid(swing.transform, "Tablas", new Vector3(0, -.15f, 0), new Vector3(2.5f, .3f, 2.7f));
            }
            Material clay = Visuals.Enabled ? Visuals.Surface(Surfaces.Concrete(Visuals.Hex("B0603A"), 2, .3f, .2f, 1), new Vector2(1, 1), null, .7f) : null;
            Prop("Cántaro", new Vector3(-2.6f, .32f, 2.3f), new Vector3(.5f, .64f, .5f), 3, clay, .2f, visual: false);
            Prop("Cántaro", new Vector3(2.9f, .32f, -2.2f), new Vector3(.5f, .64f, .5f), 3, clay, .2f, visual: false);
            Material crate = Visuals.Enabled ? Visuals.Surface(Surfaces.Planks(Visuals.Hex("C99558"), Visuals.Hex("7A4E2B"), 4, 11), new Vector2(1, 1)) : null;
            Prop("Caja", new Vector3(1.4f, .36f, 2.5f), new Vector3(.72f, .72f, .72f), 4, crate);
        }

        public override void ResetMotion()
        {
            base.ResetMotion();
            for (int i = 0; i < 2; i++)
            {
                var (position, rotation) = SwingPose(i, 0);
                swingMotion[i].Teleport(position, rotation);
                if (Visuals.Enabled)
                    Smoothing.Snap(swings[i]);
            }
        }

        public override void Step(float dt)
        {
            base.Step(dt);
            for (int i = 0; i < 2; i++)
            {
                var (position, rotation) = SwingPose(i, clock);
                swingMotion[i].MoveTo(position, rotation, dt);
            }
        }

        public override (Vector3 position, Vector3 facing) Spawn(int order, int count, float baseAngle)
        {
            float angle = Mathf.PI / 4 + order * (2 * Mathf.PI / count);
            var away = new Vector3(Mathf.Sin(angle) * 1.15f, 0, -Mathf.Cos(angle));
            return (away * 2f, -away.normalized);
        }

        public override bool IsOut(Vector3 position) =>
            position.y < arena.Center.y + KillHeight || (position - arena.Center).sqrMagnitude > 30 * 30;

        // ---------- Scenery ----------

        public override void BuildScenery()
        {
            Transform t = Group("Cenote");
            BuildCave(t);
            BuildWater(t);
            BuildDeck(t);
            BuildSwings();
            BuildLife(t);
            arena.Happened += OnEvent;
        }

        private void BuildCave(Transform t)
        {
            Material limestone = Visuals.Surface(Surfaces.Rock(Visuals.Hex("C2B49A"), Visuals.Hex("7A6E5C"), 71, .6f, .2f, 5, Visuals.Hex("4E6A3A"), .25f),
                new Vector2(1, 1), null, 1, 1.4f);
            Material wet = Visuals.Surface(Surfaces.Rock(Visuals.Hex("8A8270"), Visuals.Hex("4A463A"), 72, .3f, .3f, 4, Visuals.Hex("2E5A4A"), .55f),
                new Vector2(1, 1), null, 1.4f, 1.2f);
            // Walls from the sunlit opening down past the water line.
            Vector2[] walls =
            {
                new(23.5f, 7.6f), new(22.5f, 8.4f), new(21, 11), new(19, 14.5f), new(16.5f, 17), new(13, 18), new(9, 17.2f), new(5, 16), new(2, 15.2f),
                new(0, 14.8f)
            };
            MeshRenderer cave = Visuals.Mesh("Bóveda", MeshKit.Cavern("cenote-arriba", walls, 72, .1f, 31, 5), t, Vector3.zero, Vector3.one, limestone);
            cave.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.TwoSided;
            Vector2[] below = { new(0, 14.8f), new(-1.4f, 14.4f), new(Water + .3f, 14.1f), new(-4, 13.4f), new(-7, 12), new(-10, 10), new(-12, 6), new(-12.6f, .1f) };
            MeshRenderer pit = Visuals.Mesh("Pozo", MeshKit.Cavern("cenote-abajo", below, 72, .08f, 32, 4), t, Vector3.zero, Vector3.one, wet);
            pit.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.TwoSided;
            // The ground around the opening above, with the jungle's edge.
            Material topsoil = Visuals.Surface(Surfaces.Ground(Visuals.Hex("6A5A40"), Visuals.Hex("4A7A36"), 73, .6f, .5f, Visuals.Hex("8A6A30")), new Vector2(1, 1));
            Visuals.Mesh("Borde de arriba", MeshKit.Lathe("cenote-borde", new[] { new Vector2(23.8f, 60), new Vector2(23.8f, 30), new Vector2(23.6f, 9f), new Vector2(23.4f, 7.6f) }, 48),
                t, Vector3.zero, Vector3.one, topsoil, false);
            var batch = new Decor.Batch();
            Material bark = Visuals.Surface(Surfaces.Bark(Visuals.Hex("7A6A58"), 74), new Vector2(1, 1));
            var random = new System.Random(75);
            for (int i = 0; i < 16; i++)
            {
                float a = i / 16f * Mathf.PI * 2 + (float)random.NextDouble() * .2f;
                float d = 9.5f + (float)random.NextDouble() * 6;
                Decor.Tree(batch, bark, i % 3 == 0 ? Decor.Leaves(1) : Decor.Leaves(0), new Vector3(Mathf.Sin(a) * d, 23.6f, Mathf.Cos(a) * d), 7 + (float)random.NextDouble() * 5,
                    i % 4 == 0 ? Decor.TreeKind.Ceiba : Decor.TreeKind.Broad, 4000 + i);
            }
            // Roots hanging from the rim all the way to the water, and stalactites under the vault.
            Material root = Visuals.Surface(Surfaces.Bark(Visuals.Hex("5E5244"), 76), new Vector2(1, 4));
            for (int i = 0; i < 26; i++)
            {
                float a = (float)random.NextDouble() * Mathf.PI * 2;
                float r = 7.4f + (float)random.NextDouble() * 1.6f;
                var top = new Vector3(Mathf.Sin(a) * r, 22.8f, Mathf.Cos(a) * r);
                float length = 12 + (float)random.NextDouble() * 12;
                var path = new Vector3[8];
                for (int k = 0; k < path.Length; k++)
                {
                    float f = k / (path.Length - 1f);
                    path[k] = top + new Vector3(Mathf.Sin(f * 3 + i) * .3f, -f * length, Mathf.Cos(f * 2.3f + i) * .3f) - new Vector3(top.x, 0, top.z).normalized * f * f * 1.5f;
                }
                // Keep the hanging roots out of the view over the deck: none on the far side behind it.
                if (top.z > 0 && Mathf.Abs(top.x) < 6.5f)
                    continue;
                batch.Add(MeshKit.Tube($"raiz-cenote{i}", path, .03f + (float)random.NextDouble() * .05f, 5, .01f), root, Vector3.zero, Quaternion.identity, Vector3.one, false);
            }
            Mesh spike = MeshKit.Lathe("estalactita", MeshKit.SmoothProfile(new[] { new Vector2(-1, .01f), new Vector2(-.85f, .2f), new Vector2(-.5f, .55f), new Vector2(0, 1) }), 10);
            for (int i = 0; i < 70; i++)
            {
                float a = (float)random.NextDouble() * Mathf.PI * 2;
                float r = 10 + (float)random.NextDouble() * 7;
                float y = Mathf.Lerp(18.5f, 11.5f, (r - 10) / 7) - .3f;
                float s = .3f + (float)random.NextDouble() * .6f;
                batch.Add(spike, limestone, new Vector3(Mathf.Sin(a) * r, y, Mathf.Cos(a) * r), Quaternion.identity, new Vector3(s, s * (2 + (float)random.NextDouble() * 3), s));
            }
            // Fallen boulders at the foot of the walls, some breaking the surface.
            Decor.Rocks(batch, wet, new Vector3(0, Water - .3f, 0), new Vector2(26, 26), 40, 1.6f, 77, .4f, p =>
            {
                float d = new Vector2(p.x, p.z).magnitude;
                return d < 10 ? -20 : Water - .6f - (14 - d) * .3f;
            });
            batch.Build(t, "Cueva");
            Visuals.Mesh("Fondo", MeshKit.RoundedBox(new Vector3(30, 1, 30), .2f, 1, 4), t, new Vector3(0, -12.6f, 0), Vector3.one, wet, false);
            // Sunbeams through the opening, with dust drifting in them.
            Vector3 sun = SunRay;
            StageEffects.Shaft(t, new Vector3(0, -.2f, 0) + sun * 26, new Vector3(0, -.4f, 0), 6.5f, Visuals.Hex("FFF2D6"), .11f, .8f, 1.5f);
            StageEffects.Shaft(t, new Vector3(-2, -1, 1.5f) + sun * 27, new Vector3(-2, -1, 1.5f), 2.4f, Visuals.Hex("FFF6E4"), .08f, .7f, 1.5f);
            StageEffects.Shaft(t, new Vector3(2.5f, -1.5f, -1) + sun * 27, new Vector3(2.5f, -1.5f, -1), 1.8f, Visuals.Hex("FFF6E4"), .07f, .7f, 1.5f);
            StageEffects.Motes(t, new Vector3(1.5f, 6, 1.5f), new Vector3(9, 14, 9), new Color(1, .95f, .8f, .8f), 30, 1.2f);
            // Light bouncing off the water onto the vault.
            Light(t, "Rebote del agua", new Vector3(0, Water + .6f, 0), Visuals.Hex("5AD8D0"), 7, 16);
            Light(t, "Luz de la bóveda", new Vector3(0, 12, -8), Visuals.Hex("FFE6C0"), 3, 16);
        }

        private void BuildWater(Transform t)
        {
            Material water = Visuals.Custom("GangFightWater");
            water.SetColor("_Deep", Visuals.Hex("03304A"));
            water.SetColor("_Shallow", Visuals.Hex("3EE0D0"));
            water.SetColor("_Reflection", Visuals.Hex("5A7A70"));
            water.SetColor("_Foam", Visuals.Hex("E8FFFA"));
            water.SetFloat("_WaveHeight", .015f);
            water.SetFloat("_WaveScale", 1.4f);
            water.SetFloat("_Choppy", .28f);
            water.SetFloat("_Clarity", 5.5f);
            water.SetFloat("_Refraction", .05f);
            water.SetFloat("_FoamDistance", .14f);
            water.SetFloat("_Gloss", 3200);
            water.SetFloat("_FresnelBias", .03f);
            MeshRenderer sheet = Visuals.Mesh("Agua", MeshKit.Grid(34, 34, 70), t, new Vector3(0, Water, 0), Vector3.one, water, false);
            sheet.receiveShadows = false;
            sheet.gameObject.layer = Visuals.WaterLayer;
            StageEffects.Caustics(t, new Vector3(0, Water - 3, 0), new Vector3(34, 14, 34), arena.Center.y + Water, Visuals.Hex("9CF0E4"), .55f, .3f, 9, .35f);
            StageEffects.Mist(t, new Vector3(0, Water + .35f, 0), new Vector2(30, 30), Visuals.Hex("CFEDEA"), .12f, .12f, .03f, .6f);
        }

        private void BuildDeck(Transform t)
        {
            var batch = new Decor.Batch();
            Material planks = Visuals.Surface(Surfaces.Planks(Visuals.Hex("B88A5A"), Visuals.Hex("6A4628"), 9, 78), new Vector2(DeckX, DeckZ), null, 1, 1.2f);
            Material beam = Visuals.Surface(Surfaces.Planks(Visuals.Hex("8A6A48"), Visuals.Hex("4A3420"), 2, 79), new Vector2(1, 1));
            Material pile = Visuals.Surface(Surfaces.Bark(Visuals.Hex("5A4A3A"), 80), new Vector2(1, 2));
            Material rope = Visuals.Surface(Surfaces.Petate(Visuals.Hex("C8A870"), 81), new Vector2(1, 2));
            batch.Add(MeshKit.RoundedBox(new Vector3(DeckX * 2, .14f, DeckZ * 2), .04f, 2, 0), planks, new Vector3(0, -.07f, 0), Quaternion.identity, Vector3.one);
            for (int side = -1; side <= 1; side += 2)
            {
                batch.Add(MeshKit.RoundedBox(new Vector3(DeckX * 2 + .1f, .26f, .2f), .03f, 2, 1), beam, new Vector3(0, -.24f, side * (DeckZ - .1f)), Quaternion.identity, Vector3.one);
                batch.Add(MeshKit.RoundedBox(new Vector3(.2f, .26f, DeckZ * 2), .03f, 2, 1), beam, new Vector3(side * (DeckX - .1f), -.24f, 0), Quaternion.identity, Vector3.one);
            }
            for (int x = -2; x <= 2; x++)
                for (int z = -1; z <= 1; z++)
                {
                    float px = x * (DeckX - .3f) / 2, pz = z * (DeckZ - .3f);
                    batch.Add(MeshKit.Cylinder(10), pile, new Vector3(px, -3.4f, pz), Quaternion.Euler(0, 0, (x + z) % 2 * 2), new Vector3(.24f, 6.4f, .24f));
                }
            Material post = Visuals.Surface(Surfaces.Bark(Visuals.Hex("6A5440"), 82), new Vector2(1, 1));
            for (int x = -1; x <= 1; x += 2)
                for (int z = -1; z <= 1; z += 2)
                {
                    var at = new Vector3(x * (DeckX - .12f), .45f, z * (DeckZ - .12f));
                    batch.Add(MeshKit.Cylinder(10, true, .9f), post, at, Quaternion.identity, new Vector3(.2f, .9f, .2f));
                    batch.Add(MeshKit.Sphere(10, 6), post, at + Vector3.up * .47f, Quaternion.identity, Vector3.one * .2f);
                }
            // A rope run between posts on the back corners only, so throws over the front stay clean.
            for (int x = -1; x <= 1; x += 2)
                batch.Add(MeshKit.Tube($"cuerda-cenote{x}", MeshKit.Cable(new Vector3(x * (DeckX - .12f), .8f, DeckZ - .12f), new Vector3(x * (DeckX - .12f), .8f, -DeckZ + .12f), .25f, 12),
                    .025f, 6), rope, Vector3.zero, Quaternion.identity, Vector3.one, false);
            // A ladder down into the water from the front edge.
            for (int side = -1; side <= 1; side += 2)
                batch.Add(MeshKit.Cylinder(8), post, new Vector3(-.9f + side * .3f, -1.3f, -DeckZ - .12f), Quaternion.Euler(-8, 0, 0), new Vector3(.06f, 2.8f, .06f));
            for (int i = 0; i < 5; i++)
                batch.Add(MeshKit.Cylinder(8), post, new Vector3(-.9f, -.4f - i * .45f, -DeckZ - .1f - i * .06f), Quaternion.Euler(0, 0, 90), new Vector3(.05f, .6f, .05f));
            // The limestone shelf at the back.
            Material shelf = Visuals.Surface(Surfaces.Rock(Visuals.Hex("BCAE94"), Visuals.Hex("6E644E"), 83, .4f, .1f, 2.5f, Visuals.Hex("4E6A3A"), .3f), new Vector2(1, 1), null, 1, 1.3f);
            batch.Add(MeshKit.RoundedBox(new Vector3(5.4f, 1, 2.3f), .18f, 3, 2.5f), shelf, new Vector3(0, .1f, DeckZ + 2.15f), Quaternion.identity, Vector3.one);
            batch.Add(MeshKit.Rock(84, .35f, 2, .2f), shelf, new Vector3(0, -2.2f, DeckZ + 2.3f), Quaternion.identity, new Vector3(6.4f, 4.4f, 3.2f));
            // Offerings on the shelf: candles, marigolds and clay bowls.
            List<Vector3> flames = Decor.Candles(batch, new Vector3(-1.6f, .6f, DeckZ + 2.6f), .35f, 6, 85);
            flames.AddRange(Decor.Candles(batch, new Vector3(1.8f, .6f, DeckZ + 2.7f), .3f, 5, 86));
            foreach (Vector3 flame in flames)
                StageEffects.Flame(t, flame, .035f, 12);
            Decor.Marigolds(batch, new Vector3(0, .66f, DeckZ + 2.9f), new Vector3(4, .05f, .6f), 40, 87, .09f);
            batch.Build(t, "Muelle");
            // The clay pots and crate that can be thrown.
            Material clay = Visuals.Surface(Surfaces.Concrete(Visuals.Hex("B0603A"), 2, .3f, .2f, 1), new Vector2(1, 1), null, .7f);
            Mesh pot = MeshKit.Lathe("cantaro", MeshKit.SmoothProfile(new[]
            {
                new Vector2(-.32f, .001f), new Vector2(-.3f, .14f), new Vector2(-.12f, .25f), new Vector2(.08f, .24f), new Vector2(.2f, .12f), new Vector2(.26f, .08f),
                new Vector2(.32f, .1f)
            }), 20);
            foreach (Rigidbody prop in props)
                if (prop.name == "Cántaro")
                    Visuals.Mesh("Cántaro", pot, Smoothing.Follow(prop, arena.VisualRoot, "Cántaro"), Vector3.zero, Vector3.one, clay);
        }

        private void BuildSwings()
        {
            Material planks = Visuals.Surface(Surfaces.Planks(Visuals.Hex("A88458"), Visuals.Hex("5E4024"), 5, 88), new Vector2(1.3f, 1.3f));
            Material rope = Visuals.Surface(Surfaces.Petate(Visuals.Hex("C8A870"), 81), new Vector2(1, 2));
            for (int i = 0; i < 2; i++)
            {
                Transform visual = Smoothing.Follow(swings[i], arena.VisualRoot, "Columpio");
                Visuals.Mesh("Tablas", MeshKit.RoundedBox(new Vector3(2.5f, .3f, 2.7f), .05f, 2, 0), visual, new Vector3(0, -.15f, 0), Vector3.one, planks);
                for (int x = -1; x <= 1; x += 2)
                    for (int z = -1; z <= 1; z += 2)
                    {
                        var corner = new Vector3(x * 1.1f, 0, z * 1.2f);
                        Visuals.Mesh("Cuerda", MeshKit.Tube($"columpio-cuerda{x}{z}", new[] { corner, new Vector3(x * .25f, SwingHeight, z * .25f) }, .035f, 6), visual,
                            Vector3.zero, Vector3.one, rope);
                    }
            }
        }

        private void BuildLife(Transform t)
        {
            StageEffects.Flock(t, new Vector3(0, 9, 0), 9, 2, 8, Visuals.Hex("1E2430"), 21, .28f);
            // Little black catfish circling in the clear water.
            Material fish = Visuals.Paint(Visuals.Hex("1C2224"), .5f);
            var school = new List<(Transform fish, float radius, float speed, float phase, float depth)>();
            var random = new System.Random(89);
            for (int i = 0; i < 14; i++)
            {
                var host = Group("Pez", t);
                Visuals.Mesh("Cuerpo", MeshKit.Capsule(.05f, .22f, 8, 3), host, Vector3.zero, Quaternion.Euler(90, 0, 0), Vector3.one, fish, false);
                Visuals.Mesh("Cola", MeshKit.RoundedBox(new Vector3(.02f, .1f, .08f), .01f), host, new Vector3(0, 0, -.17f), Vector3.one, fish, false);
                school.Add((host, 5.5f + (float)random.NextDouble() * 5, .2f + (float)random.NextDouble() * .2f, (float)random.NextDouble() * 6.28f, Water - .6f - (float)random.NextDouble() * 2.5f));
            }
            StageMotion.On(t).Add(time =>
            {
                foreach (var (body, radius, speed, phase, depth) in school)
                {
                    float a = time * speed + phase;
                    body.localPosition = new Vector3(Mathf.Cos(a) * radius, depth + Mathf.Sin(a * 3) * .1f, Mathf.Sin(a) * radius);
                    body.localRotation = Quaternion.LookRotation(new Vector3(-Mathf.Sin(a), 0, Mathf.Cos(a))) * Quaternion.Euler(0, Mathf.Sin(time * 9 + phase) * 12, 0);
                }
            });
            splash = StageEffects.Burst(t, "Salpicadura", TextureKit.SoftDot(), false, .9f, .16f, 5.5f, 1.6f);
            ripples = StageEffects.Burst(t, "Ondas", TextureKit.Ring(), false, 1.1f, .5f, 0, 0);
            if (ripples)
            {
                var grow = ripples.sizeOverLifetime;
                grow.enabled = true;
                grow.size = new ParticleSystem.MinMaxCurve(1, AnimationCurve.EaseInOut(0, .3f, 1, 4));
                ripples.GetComponent<ParticleSystemRenderer>().renderMode = ParticleSystemRenderMode.HorizontalBillboard;
            }
            // Drips from the vault make rings on the water now and then.
            StageMotion.On(t).Add(time =>
            {
                if (Mathf.Repeat(time, 2.3f) < Time.deltaTime && ripples)
                {
                    float a = time * 1.7f;
                    StageEffects.Emit(ripples, arena.Center + new Vector3(Mathf.Cos(a) * 7, Water + .02f, Mathf.Sin(a) * 6.5f), 1, new Color(.9f, 1, 1, .6f));
                }
            });
        }

        private void OnEvent(ArenaEvent e)
        {
            if ((e.Type == "fell" || e.Type == "prop_lost") && splash)
            {
                var at = new Vector3(e.Position.x, WaterLevel + .05f, e.Position.z);
                StageEffects.Emit(splash, at, 46, new Color(.9f, 1, .98f, .95f));
                StageEffects.Emit(ripples, at, 2, new Color(.9f, 1, 1, .8f));
            }
        }
    }
}
