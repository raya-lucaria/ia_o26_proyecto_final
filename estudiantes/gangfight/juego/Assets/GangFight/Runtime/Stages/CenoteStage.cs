using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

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
        private readonly Vector2[] propPlacements = new Vector2[3];
        private ParticleSystem splash, ripples;
        // High on the right and behind: the beam leans across the shot and lands on the deck.
        private static readonly Vector3 SunRay = CenoteKit.SunRay;

        public override string Id => "cenote";
        public override float KillHeight => -2.6f;
        public override float HalfSize => 4.6f;
        public override Vector3 CameraDirection => new Vector3(.08f, .72f, -1).normalized;
        internal override bool HasWater => true;
        internal float WaterLevel => arena.Center.y + Water;

        // Warm sun through the opening is the key; the cave fills with sky light from above, warm bounce off the
        // limestone and turquoise light off the water. Dominant hue: turquoise; accent: sunlit gold.
        public override Ambience Ambience => new()
        {
            SkyTop = Visuals.Hex("3C7AD8"), SkyHorizon = Visuals.Hex("BFE2F2"), SkyBottom = Visuals.Hex("3A4A40"),
            SunColor = Visuals.Hex("FFEFD2"), SunDirection = SunRay, SunIntensity = 2.7f, SunSize = .03f,
            Clouds = .35f, CloudColor = Visuals.Hex("FFFFFF"), CloudShade = Visuals.Hex("A8B8C8"), ShadowStrength = .9f,
            AmbientSky = Visuals.Hex("66787E"), AmbientEquator = Visuals.Hex("6E6250"), AmbientGround = Visuals.Hex("2A6866"),
            AmbientIntensity = 1.1f, Bounce = Visuals.Hex("6A5030"),
            FogColor = Visuals.Hex("34443E"), FogDensity = .013f, Reflections = 1, ProbeOffset = new Vector3(0, .5f, 0),
            Exposure = .38f, Bloom = .6f, BloomThreshold = 1.1f, Saturation = 6, Contrast = 15, Vignette = .34f,
            LensDirt = .2f, Grain = .1f, ShadowTone = Visuals.Hex("5E6E72"), HighlightTone = Visuals.Hex("F4DEB8"), ToneBalance = 5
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
            Prop("Caja", new Vector3(1.4f, .36f, 2.5f), new Vector3(.72f, .72f, .72f), 4, crate, visual: false);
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

        public override void ResetProps()
        {
            if (!options.PlacementSeed.HasValue)
                return;

            // Keep the layout RNG independent of spawning and opponents.
            int seed = unchecked((options.PlacementSeed.Value * 16777619 ^ arena.ArenaIndex) * 16777619 ^ arena.Round);
            var placement = new System.Random(seed);
            for (int i = 0; i < propPlacements.Length; i++)
                if (!TryPlace(placement, i, i, 0f, out propPlacements[i]))
                    throw new System.InvalidOperationException("No se pudo colocar un objeto de Cenote.");

            int moved = options.PerturbedProp;
            if (moved >= 0 && !TryPlace(placement, moved, propPlacements.Length, 1.4f, out propPlacements[moved]))
                throw new System.InvalidOperationException("No se pudo cambiar la posición del objeto de Cenote.");

            for (int i = 0; i < propPlacements.Length; i++)
            {
                Rigidbody body = Props[i];
                Vector2 point = propPlacements[i];
                body.position = new Vector3(arena.Center.x + point.x, body.position.y, arena.Center.z + point.y);
                if (Visuals.Enabled)
                    Smoothing.Snap(body);
            }
        }

        private bool TryPlace(System.Random random, int prop, int installed, float minChange, out Vector2 point)
        {
            Vector2 original = propPlacements[prop];
            for (int attempt = 0; attempt < 128; attempt++)
            {
                point = new Vector2((float)(2 * random.NextDouble() - 1) * (DeckX - .65f),
                    (float)(2 * random.NextDouble() - 1) * (DeckZ - .55f));
                if (minChange > 0 && (point - original).sqrMagnitude < minChange * minChange)
                    continue;
                bool clear = true;
                for (int slot = 0; slot < arena.Count && clear; slot++)
                {
                    Vector3 p = arena.Get(slot).Position - arena.Center;
                    clear = (point - new Vector2(p.x, p.z)).sqrMagnitude >= 1.10f * 1.10f;
                }
                for (int i = 0; i < installed && clear; i++)
                    clear = i == prop || (point - propPlacements[i]).sqrMagnitude >= 1.05f * 1.05f;
                if (clear)
                    return true;
            }
            point = default;
            return false;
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
            BuildShelf(t);
            BuildSwings();
            BuildLife(t);
            arena.Happened += OnEvent;
        }

        // Keeps hanging roots and vines out of the action: clear of the deck, the swings, the shelf and the view.
        private static bool Clear(float x, float z) =>
            !(Mathf.Abs(x) < 5.4f && Mathf.Abs(z) < 4.6f) && !(Mathf.Abs(x) < 3.8f && z > 3.6f && z < 7.8f) &&
            !(Mathf.Abs(Mathf.Abs(x) - 6.25f) < 2.9f && Mathf.Abs(z) < 3.8f) && !(z < -2 && Mathf.Abs(x) < 11);

        private void BuildCave(Transform t)
        {
            var (deep, band, dome) = CenoteKit.Cave();
            Material wall = Visuals.Surface(CenoteKit.WallBand(), Vector2.one, null, 1, 1.5f);
            // The rock bulges and folds, and a fold seen from its back would be a hole to the sky.
            wall.SetFloat("_Cull", 0);
            Material vault = Visuals.Surface(Surfaces.Rock(Visuals.Hex("CABEA6"), Visuals.Hex("7A6E5A"), 71, .7f, .3f, 5, Visuals.Hex("4E6A3A"), .2f),
                Vector2.one, null, 1, 1.4f);
            Material pit = Visuals.Surface(Surfaces.Rock(Visuals.Hex("6E8478"), Visuals.Hex("3A4A42"), 72, .4f, .3f, 4, Visuals.Hex("2E4A36"), .45f),
                Vector2.one, null, 1.4f, 1.2f);
            Visuals.Mesh("Pozo", deep, t, Vector3.zero, Vector3.one, pit, false);
            Visuals.Mesh("Fondo del pozo", MeshKit.Cylinder(16), t, new Vector3(0, -14.1f, 0), new Vector3(7.5f, .4f, 7.5f), pit, false);
            // Only the ground around the opening blocks the sun (see BuildRim): one flat layer in the shadow map instead
            // of the whole two-sided vault.
            Visuals.Mesh("Paredes", band, t, Vector3.zero, Vector3.one, wall, false);
            Visuals.Mesh("Bóveda", dome, t, Vector3.zero, Vector3.one, vault, false);
            BuildRim(t);
            var batch = new Decor.Batch();
            var random = new System.Random(75);
            float R() => (float)random.NextDouble();
            Vector3 opening = CenoteKit.Opening;
            // Roots of the trees above hang through the opening down to the water, and creep down the far wall.
            Material roots = Visuals.Surface(Surfaces.Bark(Visuals.Hex("4E443A"), 76), new Vector2(1, 8));
            for (int i = 0, made = 0; i < 600 && made < 30; i++)
            {
                float a = R() * Mathf.PI * 2, r = CenoteKit.OpeningRadius * (.8f + R() * .25f);
                var top = new Vector3(opening.x + Mathf.Cos(a) * r, CenoteKit.Top - .4f, opening.z + Mathf.Sin(a) * r);
                if (!Clear(top.x, top.z))
                    continue;
                float bottom = R() < .65f ? Water - .1f : Water + 2 + R() * 9;
                float length = top.y - bottom;
                var path = new Vector3[16];
                float phase = R() * 6, sway = .15f + R() * .35f;
                for (int k = 0; k < path.Length; k++)
                {
                    float f = (float)k / (path.Length - 1);
                    path[k] = top + new Vector3(Mathf.Sin(f * 4 + phase) * sway * f, -f * length, Mathf.Cos(f * 3 + phase) * sway * f);
                }
                float thick = .02f + R() * .045f;
                batch.Add(MeshKit.Tube($"cenote-raiz-{i}", path, thick, 5, thick * .4f), roots, Vector3.zero, Quaternion.identity, Vector3.one, false);
                made++;
            }
            for (int i = 0; i < 14; i++)
            {
                float a = Mathf.PI + (R() - .5f) * 2.6f, y0 = 9 + R() * 7;
                var path = new List<Vector3>();
                for (float y = y0; y > Water - .2f; y -= .6f)
                {
                    Vector3 w = CenoteKit.Wall(a + Mathf.Sin(y * .7f + i) * .012f, y);
                    path.Add(w + (CenoteKit.Axis(y) - w).normalized * .5f);
                }
                if (path.Count > 2)
                    batch.Add(MeshKit.Tube($"cenote-raiz-pared-{i}", path.ToArray(), .03f + R() * .03f, 5, .012f), roots, Vector3.zero, Quaternion.identity, Vector3.one, false);
            }
            // Stalactites: big ones under the dome, small ones dripping from the ledges near the water, and flowstone.
            Material dripstone = Visuals.Surface(Surfaces.Rock(Visuals.Hex("E2D8C0"), Visuals.Hex("A89A7C"), 73, 0, .1f, 2), new Vector2(1, 1), null, 1.8f, 1);
            for (int i = 0; i < 40; i++)
            {
                float a = R() * Mathf.PI * 2, y = 12 + R() * 7;
                Vector3 w = CenoteKit.Wall(a, y);
                Vector3 p = Vector3.Lerp(w, CenoteKit.Axis(y), .04f + R() * .12f);
                p.y = Mathf.Min(y, 21) + .2f;
                float s = .25f + R() * .5f;
                Quaternion turn = Quaternion.Euler(0, R() * 360, 0);
                float length = 2.5f + R() * 3;
                // None on the camera side (angle 0 is behind it): zoomed far out the camera reaches that wall and they
                // would hang in front of the fight. The draws above still run so the rest of the cave stays the same.
                if (Mathf.Abs(Mathf.DeltaAngle(0, a * Mathf.Rad2Deg)) < 50)
                    continue;
                batch.Add(CenoteKit.Stalactite(i % 3), dripstone, p, turn, new Vector3(s, s * length, s), false);
            }
            foreach (var (point, inward) in CenoteKit.Overhangs(70, .3f, 6.8f, a => Mathf.Abs(a - Mathf.PI) < 1.9f, 77))
            {
                float s = .05f + R() * .12f;
                batch.Add(CenoteKit.Stalactite(random.Next(3)), dripstone, point + inward * .05f, Quaternion.Euler(0, R() * 360, 0), new Vector3(s, s * (3 + R() * 5), s), false);
            }
            for (int i = 0; i < 8; i++)
            {
                float a = Mathf.PI + (i - 3.5f) * .36f + (R() - .5f) * .15f;
                batch.Add(CenoteKit.Curtain(a, 5.4f + R() * 1.8f, 2.4f + R() * 2.2f, 1 + R() * 1.6f, 790 + i), dripstone, Vector3.zero, Quaternion.identity, Vector3.one, false);
            }
            // Ferns and mosses cling to the damp ledges just above the water.
            Material ferns = Decor.Leaves(1);
            for (int i = 0; i < 90; i++)
            {
                float a = Mathf.PI + (R() - .5f) * 4.4f, y = Water + .4f + R() * 4;
                Vector3 w = CenoteKit.Wall(a, y);
                Vector3 p = w + (CenoteKit.Axis(y) - w).normalized * .25f;
                Decor.Plants(batch, ferns, p, Vector2.zero, 1, 2, .45f + R() * .35f, 3100 + i);
            }
            batch.Build(t, "Cueva");
            // The sun beam: a soft column from the opening to the deck with brighter cores and drifting dust.
            Beam(t, Vector3.zero, CenoteKit.OpeningRadius * .86f, .26f, 1);
            Beam(t, new Vector3(-.6f, 0, .5f), 1.8f, .12f, 2);
            StageEffects.Motes(t, new Vector3(1.1f, 3.6f, .8f), new Vector3(6, 7, 5), new Color(1, .95f, .82f, .7f), 26, 1.1f);
            // Turquoise light thrown off the water onto the walls, and the warm glow of the offerings.
            Light(t, "Rebote del agua", new Vector3(0, Water + .5f, 9.5f), Visuals.Hex("4ACCC0"), 3.2f, 14);
            Light(t, "Rebote poniente", new Vector3(-9.5f, Water + .5f, -1), Visuals.Hex("4ACCC0"), 2.2f, 12);
            // Sunlight bouncing off the bright deck warms the walls and the undersides of everything around it.
            Light(t, "Rebote del muelle", new Vector3(0, -.3f, 0), Visuals.Hex("FFD8A4"), 2.2f, 16);
        }

        // An additive beam column along the sun ray, landing at `foot` on the deck.
        private void Beam(Transform t, Vector3 foot, float radius, float intensity, int seed)
        {
            Material material = Visuals.Custom("GangFightShaft");
            material.SetColor("_Color", Visuals.Hex("FFF0D2"));
            material.SetFloat("_Intensity", intensity);
            material.SetFloat("_Dust", .75f);
            material.SetFloat("_Softness", 1.2f);
            material.SetFloat("_NearFade", 3);
            float length = (CenoteKit.Top + .6f) / SunRay.y;
            Vector3 top = foot + Vector3.down * .6f + SunRay * length;
            MeshRenderer beam = Visuals.Mesh("Haz de sol", CenoteKit.Beam(seed), t, top, Quaternion.FromToRotation(Vector3.down, -SunRay),
                new Vector3(radius, length, radius), material, false);
            beam.receiveShadows = false;
            beam.gameObject.layer = Visuals.WaterLayer;
        }

        // The jungle around the opening: soil and leaf litter, trees leaning over the hole and vines spilling down,
        // whose leaves dapple the beam.
        private void BuildRim(Transform t)
        {
            Vector3 o = CenoteKit.Opening;
            Mesh rim = CanalKit.Cached("cenote-borde", () =>
            {
                var b = new CanalKit.MeshBuilder();
                const int sides = 96;
                float[] reach = { 0, .6f, 2.5f, 7, 16, 40 };
                for (int k = 0; k < reach.Length; k++)
                    for (int i = 0; i <= sides; i++)
                    {
                        float a = 2 * Mathf.PI * (i % sides) / sides;
                        Vector3 edge = CenoteKit.Wall(a, CenoteKit.Top);
                        Vector3 outward = (edge - CenoteKit.Axis(CenoteKit.Top)).normalized;
                        Vector3 p = edge + outward * reach[k] + Vector3.up * (k == 0 ? 0 : .25f + Mathf.PerlinNoise(a * 3, k) * .5f * Mathf.Min(1, k));
                        b.Vertex(p, new Vector2(p.x, p.z) / 4);
                    }
                for (int k = 0; k < reach.Length - 1; k++)
                    for (int i = 0; i < sides; i++)
                    {
                        int a = k * (sides + 1) + i, c = a + sides + 1;
                        b.Quad(a, a + 1, c + 1, c, Vector3.up);
                    }
                return b.Build("borde");
            });
            Material soil = Visuals.Surface(Surfaces.Ground(Visuals.Hex("5A4A34"), Visuals.Hex("4A7A36"), 73, .6f, .5f, Visuals.Hex("8A6A30")), new Vector2(1, 1));
            Visuals.Mesh("Borde de arriba", rim, t, Vector3.zero, Vector3.one, soil).shadowCastingMode = ShadowCastingMode.TwoSided;
            var batch = new Decor.Batch();
            var random = new System.Random(74);
            float R() => (float)random.NextDouble();
            Material bark = Visuals.Surface(Surfaces.Bark(Visuals.Hex("7A6A58"), 74), new Vector2(1, 1));
            for (int i = 0; i < 12; i++)
            {
                float a = i / 12f * Mathf.PI * 2 + R() * .3f, d = 2.5f + R() * 7;
                Vector3 edge = CenoteKit.Wall(a * 1, CenoteKit.Top);
                Vector3 outward = (edge - CenoteKit.Axis(CenoteKit.Top)).normalized;
                Vector3 foot = edge + outward * d + Vector3.up * .3f;
                Decor.Tree(batch, bark, i % 3 == 0 ? Decor.Leaves(1) : Decor.Leaves(0), foot, 7 + R() * 6, i % 4 == 0 ? Decor.TreeKind.Ceiba : Decor.TreeKind.Broad, 4000 + i);
            }
            Decor.Plants(batch, Decor.Leaves(2), new Vector3(o.x, CenoteKit.Top + .3f, o.z), new Vector2(26, 26), 160, 2, 1.1f, 4100,
                p => (new Vector2(p.x - o.x, p.z - o.z)).magnitude < CenoteKit.OpeningRadius + 1.2f ? -40 : CenoteKit.Top + .3f);
            batch.Build(t, "Selva");
            foreach (Transform child in t)
                if (child.name == "Selva" && child.TryGetComponent(out MeshRenderer jungle))
                    jungle.shadowCastingMode = ShadowCastingMode.Off;
            // Vines spill over the edge: strands of leaf cards that cast the dappled shadows in the beam.
            var cards = new List<CanalKit.Card>();
            for (int i = 0; i < 56; i++)
            {
                float a = R() * Mathf.PI * 2;
                Vector3 edge = CenoteKit.Wall(a, CenoteKit.Top);
                Vector3 inward = (CenoteKit.Axis(CenoteKit.Top) - edge).normalized;
                float drop = 1.5f + R() * 5.5f;
                int count = Mathf.RoundToInt(drop / .45f);
                for (int k = 0; k < count; k++)
                {
                    float f = (float)k / count;
                    Vector3 p = edge + inward * (.25f + f * .3f + R() * .4f) + Vector3.down * (f * drop) + new Vector3(R() - .5f, 0, R() - .5f) * .3f;
                    Quaternion turn = Quaternion.LookRotation(inward + new Vector3(R() - .5f, 0, R() - .5f), Vector3.up) * Quaternion.Euler(R() * 40 - 20, 0, R() * 60 - 30);
                    cards.Add(new CanalKit.Card(p, turn, .55f + R() * .4f, new Vector2(random.Next(4) * .25f, .75f), inward));
                }
            }
            Visuals.Mesh("Enredaderas", CanalKit.Cards("cenote-enredaderas", cards), t, Vector3.zero, Vector3.one, Decor.Leaves(0)).shadowCastingMode = ShadowCastingMode.On;
        }

        private void BuildWater(Transform t)
        {
            // Crystal water: deep blue in the pit, turquoise over the pale ledges, the bottom clearly visible.
            Material water = Visuals.Custom("GangFightWater");
            water.SetColor("_Deep", Visuals.Hex("05385A"));
            water.SetColor("_Shallow", Visuals.Hex("4CD6D8"));
            water.SetColor("_Reflection", Visuals.Hex("6A8A82"));
            water.SetColor("_Foam", Visuals.Hex("A8CCC8"));
            water.SetFloat("_WaveHeight", .008f);
            water.SetFloat("_WaveScale", 1.5f);
            water.SetFloat("_Choppy", .22f);
            water.SetFloat("_Clarity", 11);
            water.SetFloat("_Refraction", .045f);
            water.SetFloat("_FoamDistance", .05f);
            water.SetFloat("_Gloss", 3000);
            water.SetFloat("_FresnelBias", .02f);
            water.SetFloat("_Glitter", .8f);
            water.SetFloat("_ReflectionStrength", .9f);
            MeshRenderer sheet = Visuals.Mesh("Agua", MeshKit.Grid(38, 38, 76), t, new Vector3(0, Water, 0), Vector3.one, water, false);
            sheet.receiveShadows = false;
            sheet.gameObject.layer = Visuals.WaterLayer;
            MeshRenderer caustics = StageEffects.Caustics(t, new Vector3(0, Water - 3, 0), new Vector3(36, 14, 36), arena.Center.y + Water, Visuals.Hex("B4F4EA"), .2f, .16f, 9, .09f);
            if (caustics)
                caustics.sharedMaterial.SetTexture("_Pattern", CenoteKit.Caustics());
            StageEffects.Mist(t, new Vector3(0, Water + .3f, 0), new Vector2(30, 30), Visuals.Hex("D2EAE4"), .09f, .12f, .03f, .6f);
            // The bottom: boulders and pale silt on the ledge around the walls, sunken trunks, then the blue pit.
            var batch = new Decor.Batch();
            var random = new System.Random(79);
            float R() => (float)random.NextDouble();
            Material rock = Visuals.Surface(Surfaces.Rock(Visuals.Hex("A8A890"), Visuals.Hex("5E6A58"), 84, .3f, .3f, 2.5f, Visuals.Hex("4E6A3A"), .35f), new Vector2(1, 1));
            Material logBark = Visuals.Surface(Surfaces.Bark(Visuals.Hex("3E3A2E"), 85), new Vector2(1, 2));
            for (int i = 0; i < 46; i++)
            {
                float a = R() * Mathf.PI * 2, r = 9.6f + R() * 3.6f;
                var p = new Vector3(Mathf.Sin(a) * r, 0, Mathf.Cos(a) * r);
                if (Mathf.Abs(p.x) < 5 && p.z > 3 && p.z < 8)
                    continue;
                p.y = Mathf.Lerp(-8.5f, Water - .9f, Surfaces.Smooth(9.6f, 13.2f, r));
                float s = .5f + R() * 1.6f;
                batch.Add(MeshKit.Rock(840 + i % 7, .4f, 2, .35f), rock, p, Quaternion.Euler(R() * 20, R() * 360, R() * 20), new Vector3(s * 1.3f, s, s));
            }
            for (int i = 0; i < 4; i++)
            {
                float a = 1.2f + i * 1.4f + R() * .4f, r = 10.5f + R() * 1.5f;
                var p = new Vector3(Mathf.Sin(a) * r, Mathf.Lerp(-7, -4, R()), Mathf.Cos(a) * r);
                Vector3 along = Quaternion.Euler(0, R() * 180, 0) * Vector3.right * (1.6f + R() * 1.6f);
                batch.Add(MeshKit.Tube($"cenote-tronco-{i}", new[] { p - along, p + along * .2f + Vector3.up * .3f, p + along }, .14f + R() * .1f, 7, .08f), logBark,
                    Vector3.zero, Quaternion.identity, Vector3.one, false);
            }
            batch.Build(t, "Fondo");
        }

        // Grey weathered boards with dark gaps and nail lines over the joists, darker wet boards at the edges, a rim
        // of fascia boards, beams and round piles stained at the waterline, rope rails, a ladder and a swimmer's things.
        private void BuildDeck(Transform t)
        {
            var batch = new Decor.Batch();
            var random = new System.Random(78);
            float R() => (float)random.NextDouble();
            Surface wood = CenoteKit.Boards();
            Material boards = Visuals.Surface(wood, Vector2.one, null, 1, 1.5f);
            Material wet = Visuals.Surface(wood, Vector2.one, new Color(.6f, .58f, .55f), 2.6f, 1.5f);
            Material fresh = Visuals.Surface(wood, Vector2.one, new Color(1.08f, .96f, .82f), 1.1f, 1.5f);
            const float width = .2f, tile = 1.6f;
            int rows = Mathf.RoundToInt(DeckZ * 2 / width);
            for (int row = 0; row < rows; row++)
            {
                float z = -DeckZ + width * (row + .5f);
                bool edge = row == 0 || row == rows - 1;
                float x = -DeckX, first = .7f + R() * 2.2f;
                while (x < DeckX - .02f)
                {
                    float length = x <= -DeckX + .001f ? first : 1.6f + R() * 2.2f;
                    if (DeckX - (x + length) < .55f)
                        length = DeckX - x;
                    float cx = x + length / 2;
                    bool flip = R() < .5f;
                    var offset = new Vector2((flip ? -cx : cx) / tile + random.Next(4) * .25f, random.Next(8) / 8f + 1 / 16f);
                    Mesh plank = CanalKit.Board(new Vector3(length - .012f, .05f, width - .014f), offset, tile, .007f);
                    Material material = edge ? wet : R() < .07f ? fresh : boards;
                    batch.Add(plank, material, new Vector3(cx, -.025f + (R() - .5f) * .004f, z), Quaternion.Euler(0, flip ? 180 : 0, (R() - .5f) * .3f), Vector3.one);
                    x += length;
                }
            }
            // Fascia boards, joists and beams.
            for (int side = -1; side <= 1; side += 2)
            {
                batch.Add(CanalKit.Board(new Vector3(DeckX * 2 + .1f, .3f, .05f), new Vector2(.3f * side, .31f), tile), wet, new Vector3(0, -.2f, side * (DeckZ + .025f)),
                    Quaternion.identity, Vector3.one);
                batch.Add(CanalKit.Board(new Vector3(DeckZ * 2, .3f, .05f), new Vector2(.6f * side, .56f), tile), wet, new Vector3(side * (DeckX + .025f), -.2f, 0),
                    Quaternion.Euler(0, 90, 0), Vector3.one);
            }
            for (int i = -4; i <= 4; i++)
                batch.Add(CanalKit.Board(new Vector3(DeckZ * 2 - .1f, .24f, .07f), new Vector2(i * .13f, .19f), tile), boards, new Vector3(i * .9f + .2f, -.17f, 0),
                    Quaternion.Euler(0, 90, 0), Vector3.one, false);
            Material pileTop = Visuals.Surface(CenoteKit.Pile(), Vector2.one, null, 1, 1.4f);
            Material pileDeep = Visuals.Surface(Surfaces.Bark(Visuals.Hex("2E3A2A"), 80), new Vector2(1, 4));
            for (int x = -2; x <= 2; x++)
                for (int z = -1; z <= 1; z++)
                {
                    var foot = new Vector3(x * (DeckX - .15f) / 2, 0, z * (DeckZ - .15f));
                    Quaternion lean = Quaternion.Euler((R() - .5f) * 2, R() * 360, (R() - .5f) * 2);
                    batch.Add(CanalKit.Board(new Vector3(.24f, .22f, .24f), Vector2.zero, tile), wet, foot + new Vector3(0, -.45f, 0), Quaternion.identity, Vector3.one, false);
                    batch.Add(MeshKit.Cylinder(12, false), pileTop, foot + Vector3.down * 1.62f, lean, new Vector3(.26f, 2.56f, .26f));
                    batch.Add(MeshKit.Cylinder(10), pileDeep, foot + Vector3.down * 7.4f, lean, new Vector3(.27f, 9.1f, .27f), false);
                }
            for (int side = -1; side <= 1; side += 2)
                batch.Add(CanalKit.Board(new Vector3(DeckX * 2, .2f, .16f), new Vector2(.2f, .44f), tile), wet, new Vector3(0, -.48f, side * (DeckZ - .15f)),
                    Quaternion.identity, Vector3.one, false);
            // Corner posts with rope wound near the top, rope rails along the sides.
            Material rope = Visuals.Surface(CenoteKit.Rope(), new Vector2(1, 8.3f), null, 1, 1.2f);
            Mesh coil = MeshKit.Torus(.105f, .022f, 18, 6);
            for (int x = -1; x <= 1; x += 2)
                for (int z = -1; z <= 1; z += 2)
                {
                    var at = new Vector3(x * (DeckX - .12f), .45f, z * (DeckZ - .12f));
                    batch.Add(CanalKit.Board(new Vector3(.95f, .18f, .18f), new Vector2(R(), .06f + random.Next(8) / 8f), tile, .02f), boards, at + Vector3.down * .025f,
                        Quaternion.Euler(0, 0, 90), Vector3.one);
                    for (int k = 0; k < 3; k++)
                        batch.Add(coil, rope, at + Vector3.up * (.28f + k * .04f), Quaternion.Euler(R() * 6, R() * 360, R() * 6), Vector3.one);
                }
            for (int x = -1; x <= 1; x += 2)
                batch.Add(MeshKit.Tube($"cenote-baranda{x}", MeshKit.Cable(new Vector3(x * (DeckX - .12f), .78f, DeckZ - .12f), new Vector3(x * (DeckX - .12f), .78f, -DeckZ + .12f), .3f, 16),
                    .024f, 7), rope, Vector3.zero, Quaternion.identity, Vector3.one);
            // A wet ladder down into the water at the front.
            for (int side = -1; side <= 1; side += 2)
                batch.Add(CanalKit.Board(new Vector3(2.9f, .07f, .05f), new Vector2(.1f * side, .7f), tile), wet, new Vector3(-.9f + side * .28f, -1.25f, -DeckZ - .1f),
                    Quaternion.Euler(-8, 0, 90), Vector3.one);
            for (int i = 0; i < 5; i++)
                batch.Add(MeshKit.Cylinder(8), wet, new Vector3(-.9f, -.45f - i * .48f, -DeckZ - .1f - i * .067f), Quaternion.Euler(0, 0, 90), new Vector3(.045f, .58f, .045f));
            // A life ring on the front post, a coil of rope and someone's sandals and towel.
            Material orange = Visuals.Paint(Visuals.Hex("E8581E"), .5f), white = Visuals.Paint(Visuals.Hex("ECE6DA"), .45f);
            var ring = new Vector3(-DeckX + .12f, .52f, -DeckZ - .03f);
            batch.Add(MeshKit.Torus(.2f, .055f, 24, 10), orange, ring, Quaternion.Euler(90, 0, 0), Vector3.one);
            for (int k = 0; k < 4; k++)
            {
                float a = k * 90 + 45;
                batch.Add(MeshKit.Cylinder(12, false), white, ring + Quaternion.Euler(0, 0, a) * Vector3.up * .2f, Quaternion.Euler(0, 0, a + 90), new Vector3(.125f, .06f, .125f));
            }
            for (int k = 0; k < 5; k++)
                batch.Add(MeshKit.Torus(.2f - k * .025f, .02f, 20, 6), rope, new Vector3(DeckX - .55f, .022f + k * .006f, DeckZ - .6f), Quaternion.Euler(0, k * 40, 0), Vector3.one);
            Material sandal = Visuals.Paint(Visuals.Hex("2A6ACC"), .4f), towel = CanalKit.Painted(Visuals.Hex("D84A6A"));
            for (int k = 0; k < 2; k++)
                batch.Add(MeshKit.RoundedBox(new Vector3(.1f, .02f, .26f), .01f, 2), sandal, new Vector3(-DeckX + .7f + k * .14f, .01f, DeckZ - .45f), Quaternion.Euler(0, 12 - k * 20, 0), Vector3.one);
            batch.Add(MeshKit.RoundedBox(new Vector3(.62f, .025f, .34f), .012f, 2), towel, new Vector3(-DeckX + .9f, .012f, DeckZ - .95f), Quaternion.Euler(0, 8, 0), Vector3.one);
            batch.Build(t, "Muelle");
            // The jars and the crate that can be thrown.
            Material jar = Visuals.Surface(CenoteKit.Jar(), Vector2.one, null, 1, 1);
            Mesh pot = MeshKit.Lathe("cantaro-cenote", MeshKit.SmoothProfile(new[]
            {
                new Vector2(-.32f, .001f), new Vector2(-.3f, .14f), new Vector2(-.12f, .25f), new Vector2(.08f, .24f), new Vector2(.2f, .12f), new Vector2(.26f, .08f),
                new Vector2(.32f, .1f)
            }), 20);
            Mesh handle = MeshKit.Torus(.05f, .014f, 12, 6);
            Material terracotta = Visuals.Paint(Visuals.Hex("9A4A2A"), .3f);
            foreach (Rigidbody prop in props)
            {
                Transform host = Smoothing.Follow(prop, arena.VisualRoot, prop.name);
                if (prop.name == "Cántaro")
                {
                    Visuals.Mesh("Cántaro", pot, host, Vector3.zero, Vector3.one, jar);
                    for (int side = -1; side <= 1; side += 2)
                        Visuals.Mesh("Asa", handle, host, new Vector3(side * .2f, .17f, 0), Quaternion.Euler(0, 0, 90), Vector3.one, terracotta);
                }
                else
                    Crate(host, wood);
            }
        }

        // A huacal: a slatted crate of rough pine, open on top, with limes and mangos inside. 0.72 m like its collider.
        private static void Crate(Transform host, Surface wood)
        {
            var batch = new Decor.Batch();
            Material pine = Visuals.Surface(wood, Vector2.one, new Color(1.3f, 1.16f, .95f), .8f, 1.2f);
            const float h = .36f, tile = 1.6f;
            for (int x = -1; x <= 1; x += 2)
                for (int z = -1; z <= 1; z += 2)
                    batch.Add(CanalKit.Board(new Vector3(.72f, .045f, .045f), new Vector2(.1f * x, .3f), tile), pine, new Vector3(x * (h - .022f), 0, z * (h - .022f)),
                        Quaternion.Euler(0, 0, 90), Vector3.one);
            for (int k = 0; k < 3; k++)
            {
                float y = -h + .07f + k * .29f;
                for (int side = -1; side <= 1; side += 2)
                {
                    batch.Add(CanalKit.Board(new Vector3(.72f, .12f, .018f), new Vector2(.2f * k, .44f + side * .02f), tile), pine, new Vector3(0, y, side * (h - .009f)),
                        Quaternion.identity, Vector3.one);
                    batch.Add(CanalKit.Board(new Vector3(.68f, .12f, .018f), new Vector2(.3f * k, .69f), tile), pine, new Vector3(side * (h - .009f), y, 0),
                        Quaternion.Euler(0, 90, 0), Vector3.one);
                }
                batch.Add(CanalKit.Board(new Vector3(.68f, .018f, .14f), new Vector2(.15f * k, .19f), tile), pine, new Vector3(0, -h + .02f, -.24f + k * .24f),
                    Quaternion.identity, Vector3.one);
            }
            Material lime = Visuals.Paint(Visuals.Hex("4E9A2A"), .55f), mango = Visuals.Paint(Visuals.Hex("E8A02A"), .5f);
            var random = new System.Random(91);
            for (int k = 0; k < 16; k++)
            {
                var p = new Vector3(((float)random.NextDouble() - .5f) * .55f, .16f + (float)random.NextDouble() * .1f, ((float)random.NextDouble() - .5f) * .55f);
                batch.Add(MeshKit.Sphere(10, 7), k % 3 == 0 ? mango : lime, p, Quaternion.Euler(0, k * 40, 0), k % 3 == 0 ? new Vector3(.12f, .1f, .09f) : Vector3.one * .07f);
            }
            batch.Build(host, "Huacal");
        }

        // The limestone shelf rising from the water behind the deck, with offerings of candles, marigolds, copal and
        // clay bowls of corn. Its sides share the wall's waterline texture so the wet band and algae line up.
        private void BuildShelf(Transform t)
        {
            var center = new Vector3(0, 0, DeckZ + 2.15f);
            Mesh shelf = CanalKit.Cached("cenote-repisa", () =>
            {
                var b = new CanalKit.MeshBuilder();
                const int sides = 72;
                const float hx = 2.7f, hz = 1.15f, bottom = -.4f;
                float[] heights = { .6f, .57f, .5f, .38f, .2f, 0, -.3f, -.7f, -1.2f, -1.7f, -2.1f, -2.5f, -3.2f, -4.2f };
                // The rings walk the collider's outline (half extents 2.7 by 1.15 m) with a vertex on every corner, so the
                // cap covers exactly what can be stood on and the faces stay on the box down to its bottom: a fighter
                // hanging from the edge stays in front of the rock. Below the box the faces lean out a little, and the
                // ledges only flare toward the water under a hanging fighter's feet.
                Vector2[] corners = { new(hx, 0), new(hx, hz), new(-hx, hz), new(-hx, -hz), new(hx, -hz), new(hx, 0) };
                Vector2[] faces = { Vector2.right, Vector2.up, Vector2.left, Vector2.down, Vector2.right };
                int[] steps = { 6, 25, 10, 25, 6 };
                var outline = new Vector2[sides + 1];
                var outward = new Vector2[sides + 1];
                for (int s = 0, n = 0; s < steps.Length; s++)
                    for (int j = 0; j < steps[s]; j++, n++)
                    {
                        outline[n] = Vector2.Lerp(corners[s], corners[s + 1], (float)j / steps[s]);
                        outward[n] = j == 0 && s > 0 ? new Vector2(Mathf.Sign(outline[n].x), Mathf.Sign(outline[n].y)).normalized : faces[s];
                    }
                outline[sides] = outline[0];
                outward[sides] = outward[0];
                var along = new float[sides + 1];
                for (int i = 1; i <= sides; i++)
                    along[i] = along[i - 1] + Vector2.Distance(outline[i - 1], outline[i]);
                for (int k = 0; k < heights.Length; k++)
                {
                    float y = heights[k], drop = Mathf.Max(0, bottom - y);
                    for (int i = 0; i <= sides; i++)
                    {
                        Vector2 f = outline[i];
                        float a = Mathf.Atan2(f.y, f.x);
                        var probe = new Vector3(Mathf.Cos(a) * 2.2f, y * .9f, Mathf.Sin(a) * 2.2f);
                        float lump = MeshKit.Noise3(probe, 91) * .7f + MeshKit.Noise3(probe * 2.6f, 92) * .3f;
                        float flare = drop * .1f + Surfaces.Smooth(.9f, 1.8f, drop) * (.3f + lump * .5f);
                        float bed = drop > .9f && Mathf.Repeat(y / .85f + .2f + lump * .3f, 1) > .72f ? -.08f : 0;
                        // Always outward: a thin rind of lumps over the box, more below it.
                        Vector2 offset = outward[i] * (.008f + lump * .025f + flare + bed);
                        var p = new Vector3(f.x + offset.x, y, center.z + f.y + offset.y * .8f);
                        b.Vertex(p, new Vector2(along[i] / along[sides] * 2, (y + 4.5f) / 12));
                    }
                }
                for (int k = 0; k < heights.Length - 1; k++)
                    for (int i = 0; i < sides; i++)
                    {
                        int a = k * (sides + 1) + i, c = a + sides + 1;
                        Vector3 p = b.Vertices[a];
                        b.Quad(a, a + 1, c + 1, c, new Vector3(p.x, 0, p.z - center.z));
                    }
                return b.Build("repisa");
            });
            Mesh cap = CanalKit.Cached("cenote-repisa-tapa", () =>
            {
                // The walkable top: a fan over the top ring, flat at the collider's height.
                var b = new CanalKit.MeshBuilder();
                Vector3[] ring = shelf.vertices;
                int middle = b.Vertex(new Vector3(0, .6f, center.z), new Vector2(0, center.z) / 2);
                for (int i = 0; i <= 72; i++)
                {
                    Vector3 p = ring[i];
                    b.Vertex(p, new Vector2(p.x, p.z) / 2);
                }
                for (int i = 0; i < 72; i++)
                    b.Triangle(middle, middle + 1 + i, middle + 2 + i, Vector3.up);
                return b.Build("repisa-tapa");
            });
            Material sides = Visuals.Surface(CenoteKit.WallBand(), Vector2.one, null, 1, 1.5f);
            Visuals.Mesh("Repisa", shelf, t, Vector3.zero, Vector3.one, sides);
            Material top = Visuals.Surface(Surfaces.Rock(Visuals.Hex("C8BCA2"), Visuals.Hex("7A6E5A"), 83, .3f, .2f, 2, Visuals.Hex("5A7A3A"), .25f), new Vector2(1, 1), null, 1, 1.2f);
            Visuals.Mesh("Repisa arriba", cap, t, Vector3.zero, Vector3.one, top);
            var batch = new Decor.Batch();
            List<Vector3> flames = Decor.Candles(batch, new Vector3(-1.7f, .6f, center.z + .45f), .32f, 6, 85);
            flames.AddRange(Decor.Candles(batch, new Vector3(1.9f, .6f, center.z + .55f), .28f, 5, 86));
            for (int i = 0; i < flames.Count; i += 2)
                StageEffects.Flame(t, flames[i], .035f, 12);
            Decor.Marigolds(batch, new Vector3(0, .65f, center.z + .75f), new Vector3(4.2f, .05f, .5f), 46, 87, .09f);
            Material clay = Visuals.Paint(Visuals.Hex("9A4A2A"), .3f), corn = Visuals.Paint(Visuals.Hex("E8C040"), .45f);
            Mesh bowl = MeshKit.Lathe("cajete", MeshKit.SmoothProfile(new[] { new Vector2(0, .001f), new Vector2(.02f, .5f), new Vector2(.4f, .9f), new Vector2(.5f, 1) }), 14);
            foreach (float x in new[] { -.7f, .6f })
            {
                batch.Add(bowl, clay, new Vector3(x, .6f, center.z + .6f), Quaternion.identity, new Vector3(.22f, .1f, .22f));
                for (int k = 0; k < 10; k++)
                    batch.Add(MeshKit.Sphere(6, 4), corn, new Vector3(x + Mathf.Cos(k * 2.4f) * .06f, .66f + (k % 3) * .008f, center.z + .6f + Mathf.Sin(k * 2.4f) * .06f),
                        Quaternion.identity, Vector3.one * .03f, false);
            }
            // A copal burner with its smoke curling up into the beam.
            var censer = new Vector3(.05f, .6f, center.z + .35f);
            batch.Add(MeshKit.Lathe("sahumerio", MeshKit.SmoothProfile(new[] { new Vector2(0, .1f), new Vector2(.06f, .04f), new Vector2(.12f, .05f), new Vector2(.2f, .12f), new Vector2(.24f, .13f) }), 14),
                clay, censer, Quaternion.identity, Vector3.one);
            batch.Add(MeshKit.Rock(88, .4f, 1), Visuals.Glow(Visuals.Hex("FF6A28"), 3.5f, Visuals.Hex("3A2016")), censer + Vector3.up * .2f, Quaternion.identity, Vector3.one * .1f, false);
            StageEffects.Smoke(t, censer + Vector3.up * .25f, new Color(.92f, .9f, .86f, .3f), 2.2f, .35f, .3f, 6);
            batch.Build(t, "Ofrenda");
            Light glow = StageEffects.Lamp(t, "Luz de la ofrenda", new Vector3(0, 1.1f, center.z + .2f), Visuals.Hex("FFA050"), 1.3f, 4.5f);
            StageEffects.Flicker(t, glow, 1.3f, .15f, 4, 1.7f);
        }

        // Plank platforms on four hemp ropes: five boards on three battens, knots at the corners.
        private void BuildSwings()
        {
            Surface wood = CenoteKit.Boards();
            Material planks = Visuals.Surface(wood, Vector2.one, new Color(.92f, .9f, .86f), 1.2f, 1.5f);
            Material rope = Visuals.Surface(CenoteKit.Rope(), new Vector2(1, 8.3f), null, 1, 1.2f);
            Material iron = Visuals.Paint(Visuals.Hex("2E2824"), .5f, .7f);
            for (int i = 0; i < 2; i++)
            {
                Transform visual = Smoothing.Follow(swings[i], arena.VisualRoot, "Columpio");
                var batch = new Decor.Batch();
                for (int k = 0; k < 13; k++)
                {
                    float z = -1.35f + 2.7f / 13 * (k + .5f);
                    batch.Add(CanalKit.Board(new Vector3(2.5f, .06f, .195f), new Vector2(.37f * k + i * .5f, (k * 3 % 8) / 8f + 1 / 16f), 1.6f, .007f), planks,
                        new Vector3(0, -.03f, z), Quaternion.Euler(0, k % 2 * 180, 0), Vector3.one);
                }
                for (int k = -1; k <= 1; k++)
                    batch.Add(CanalKit.Board(new Vector3(2.7f, .24f, .1f), new Vector2(.2f * k, .56f), 1.6f, .01f), planks, new Vector3(k * 1.1f, -.18f, 0),
                        Quaternion.Euler(0, 90, 0), Vector3.one);
                for (int x = -1; x <= 1; x += 2)
                    for (int z = -1; z <= 1; z += 2)
                    {
                        var corner = new Vector3(x * 1.1f, .02f, z * 1.2f);
                        Vector3 up = new Vector3(x * .25f, SwingHeight, z * .25f) - corner;
                        batch.Add(MeshKit.Tube($"columpio-cuerda-{x}{z}", new[] { corner, corner + up * .5f, corner + up }, .03f, 7), rope, Vector3.zero, Quaternion.identity, Vector3.one);
                        batch.Add(MeshKit.Sphere(10, 7), rope, corner + Vector3.up * .05f, Quaternion.identity, new Vector3(.1f, .12f, .1f));
                        batch.Add(MeshKit.Torus(.04f, .01f, 12, 5), iron, corner + Vector3.down * .01f, Quaternion.identity, Vector3.one);
                    }
                batch.Build(visual, "Columpio");
            }
        }

        private void BuildLife(Transform t)
        {
            // Swallows dart through the cave, skimming the water and climbing back toward the light.
            var random = new System.Random(89);
            float R() => (float)random.NextDouble();
            Material plumage = Visuals.Paint(Visuals.Hex("141A2A"), .35f), belly = Visuals.Paint(Visuals.Hex("E8E0D0"), .3f);
            Mesh wing = MeshKit.RoundedBox(new Vector3(.17f, .008f, .055f), .003f, 1);
            Mesh body = MeshKit.Capsule(.022f, .08f, 8, 3);
            var birds = new List<(Transform bird, Transform left, Transform right, float phase, float speed, float radius, float height)>();
            for (int i = 0; i < 9; i++)
            {
                var bird = new GameObject("Golondrina").transform;
                bird.SetParent(t, false);
                Visuals.Mesh("Cuerpo", body, bird, Vector3.zero, Quaternion.Euler(90, 0, 0), Vector3.one, plumage, false);
                Visuals.Mesh("Pecho", body, bird, new Vector3(0, -.008f, .01f), Quaternion.Euler(90, 0, 0), new Vector3(.8f, .7f, .9f), belly, false);
                Visuals.Mesh("Cola", MeshKit.RoundedBox(new Vector3(.05f, .006f, .08f), .002f, 1), bird, new Vector3(0, 0, -.09f), Vector3.one, plumage, false);
                var left = new GameObject("Ala").transform;
                left.SetParent(bird, false);
                Visuals.Mesh("Ala", wing, left, new Vector3(-.085f, 0, 0), Quaternion.Euler(0, -12, 0), Vector3.one, plumage, false);
                var right = new GameObject("Ala").transform;
                right.SetParent(bird, false);
                Visuals.Mesh("Ala", wing, right, new Vector3(.085f, 0, 0), Quaternion.Euler(0, 12, 0), Vector3.one, plumage, false);
                birds.Add((bird, left, right, R() * 6.28f, .35f + R() * .25f, 8 + R() * 3.5f, 4 + R() * 6));
            }
            StageMotion.On(t).Add(time =>
            {
                foreach (var (bird, left, right, phase, speed, radius, height) in birds)
                {
                    float a = time * speed + phase;
                    float dip = Mathf.Pow(Mathf.Abs(Mathf.Sin(a * 1.3f + phase)), 3);
                    float y = Mathf.Lerp(height, Water + .5f, dip);
                    var p = new Vector3(Mathf.Cos(a) * radius, y, Mathf.Sin(a) * radius * .6f + 3.5f);
                    float next = a + .05f;
                    var q = new Vector3(Mathf.Cos(next) * radius, Mathf.Lerp(height, Water + .5f, Mathf.Pow(Mathf.Abs(Mathf.Sin(next * 1.3f + phase)), 3)), Mathf.Sin(next) * radius * .6f + 3.5f);
                    bird.localPosition = p;
                    bird.localRotation = Quaternion.LookRotation(q - p) * Quaternion.Euler(0, 0, -30);
                    float flap = Mathf.Sin(time * 22 + phase * 7) * (Mathf.Sin(time * 1.1f + phase) > .2f ? 35 : 8);
                    left.localRotation = Quaternion.Euler(0, 0, flap);
                    right.localRotation = Quaternion.Euler(0, 0, -flap);
                }
            });
            // Schools of little silver fish and a few dark catfish near the bottom.
            Mesh fishMesh = CenoteKit.Fish();
            Material silver = Visuals.Paint(Visuals.Hex("8A9A96"), .7f, .35f), dark = Visuals.Paint(Visuals.Hex("1E2424"), .5f);
            var school = new List<(Transform fish, int group, Vector3 offset, float phase, float scale)>();
            for (int i = 0; i < 34; i++)
            {
                int group = i < 30 ? i % 3 : 3;
                var host = new GameObject("Pez").transform;
                host.SetParent(t, false);
                float scale = group == 3 ? 2.6f : .9f + R() * .4f;
                Visuals.Mesh("Pez", fishMesh, host, Vector3.zero, Quaternion.identity, Vector3.one * scale, group == 3 ? dark : silver, false);
                school.Add((host, group, new Vector3(R() - .5f, (R() - .5f) * .5f, R() - .5f) * (group == 3 ? 6 : 1.6f), R() * 6.28f, scale));
            }
            StageMotion.On(t).Add(time =>
            {
                foreach (var (fish, group, offset, phase, scale) in school)
                {
                    float speed = group == 3 ? .05f : .11f + group * .025f;
                    float a = time * speed + group * 2.1f + (group == 3 ? phase : 0);
                    float radius = group == 3 ? 9.5f : 8.4f + group * 1.1f;
                    float depth = group == 3 ? -6.5f : Water - 1.1f - group * .8f;
                    Vector3 Center(float s) => new Vector3(Mathf.Cos(s) * radius, depth + Mathf.Sin(s * 2.3f) * .4f, Mathf.Sin(s) * radius * .85f);
                    Vector3 p = Center(a) + offset + new Vector3(Mathf.Sin(time * 1.3f + phase), Mathf.Sin(time * .9f + phase) * .3f, Mathf.Cos(time * 1.1f + phase)) * .25f;
                    Vector3 ahead = Center(a + .02f) - Center(a);
                    fish.localPosition = p;
                    fish.localRotation = Quaternion.LookRotation(ahead.sqrMagnitude > 1e-6f ? ahead : Vector3.forward) * Quaternion.Euler(0, Mathf.Sin(time * 11 + phase) * 9, 0);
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
            // Drips from the roots and the vault make rings on the water now and then.
            StageMotion.On(t).Add(time =>
            {
                if (Mathf.Repeat(time, 1.7f) < Time.deltaTime && ripples)
                {
                    float a = time * 1.7f;
                    var at = new Vector3(Mathf.Cos(a) * 9.5f, Water + .02f, Mathf.Sin(a) * 8 + 2);
                    StageEffects.Emit(ripples, arena.Center + at, 1, new Color(.9f, 1, 1, .28f));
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
