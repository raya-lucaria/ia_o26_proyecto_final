using System.Collections.Generic;
using UnityEngine;

namespace GangFight
{
    // The ruins of San Juan Parangaricutiro, the church whose bell tower and facade still rise from the lava of
    // Paricutín (born in a cornfield in Michoacán in 1943). Basalt outcrops are a jump away, the bell tower base is
    // a ledge, and when the volcano rumbles glowing rocks rain on the atrium; they cool down and can be thrown.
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
        // armed: an eruption runs from its warning to the impact. announced: its warning went up, so the circles and
        // the rumble only show for eruptions that really happen.
        private bool armed, announced;
        private Material lavaMaterial, craterGlow, bocaGlow;
        private Light ventLight, boltLight, glowLight, bocaLight;
        private Renderer bolt;
        private ParticleSystem crater, fountain, splash, sparks, dust, bocaSpray, spatter, eruption;
        private Vector3 craterTop;
        private bool erupting;
        private float skyLight;
        private readonly Renderer[] shadows = new Renderer[PerEruption];
        private readonly ParticleSystem[] trails = new ParticleSystem[Bombs];
        private readonly Vector3[] trailAt = new Vector3[Bombs];
        private readonly Vector3[] lastSeen = new Vector3[Bombs];
        // Animate runs every frame, so its colors are parsed once.
        private static readonly Color CraterColor = Visuals.Hex("FF6A1A"), BocaColor = Visuals.Hex("FF7A22");
        private static readonly List<ConfigurableJoint> holds = new();
        private readonly bool[] down = new bool[Bombs];
        private readonly Renderer[] scorches = new Renderer[Bombs];
        private readonly float[] scorchAge = new float[Bombs];
        private readonly List<Vector3> hotSpots = new();
        private MaterialPropertyBlock block;
        private int nextScorch;
        private float nextSpatter;

        public override string Id => "volcan";
        public override float KillHeight => -2f;
        public override float HalfSize => 5.4f;
        public override Vector3 CameraDirection => new Vector3(.1f, .64f, -1).normalized;

        // Dusk after the eruption began: a cool lavender key from the last light of the sky, a deep blue fill and the
        // lava's orange glow from below. The haze is smoke, not red fog.
        public override Ambience Ambience => new()
        {
            SkyTop = Visuals.Hex("121831"), SkyHorizon = Visuals.Hex("7A4236"), SkyBottom = Visuals.Hex("170C0C"),
            SunColor = Visuals.Hex("C2CCE0"), SunDirection = new Vector3(-.42f, .62f, -.66f), SunIntensity = 1.5f, SunSize = 0, HorizonGlow = .8f,
            Stars = .22f, Clouds = .62f, CloudColor = Visuals.Hex("5A4146"), CloudShade = Visuals.Hex("181016"), CloudScale = 1.3f, ShadowStrength = .78f,
            AmbientSky = Visuals.Hex("2E4064"), AmbientEquator = Visuals.Hex("4A3C3A"), AmbientGround = Visuals.Hex("A05A22"),
            AmbientIntensity = 1.05f, Bounce = Visuals.Hex("A85A1C"),
            FogColor = Visuals.Hex("2E2428"), FogDensity = .0135f, Reflections = .7f, ProbeOffset = new Vector3(0, 1.2f, 0),
            Exposure = .55f, Bloom = .8f, BloomThreshold = 1.05f, Saturation = 4, Contrast = 14, Vignette = .34f,
            LensDirt = .4f, Grain = .12f, Fringe = .05f, ShadowTone = Visuals.Hex("585C6A"), HighlightTone = Visuals.Hex("A89888"), ToneBalance = -5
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
            // The church front (BuildFacade: 9 m wide, 1.2 m thick, its face at z 7.8, 1.65 m past the last outcrop) as a
            // wall, so a rival thrown at it hits stone instead of flying through. The doorway stays open, as drawn.
            // Brawls only: training and evaluation keep the original layout, so their runs stay comparable.
            if (options.Brawl)
            {
                Solid(root, "Fachada", new Vector3(-4.45f, 1.52f, 8.4f), new Vector3(3.1f, 8.64f, 1.2f), layer: 0);
                Solid(root, "Fachada", new Vector3(1.45f, .125f, 8.4f), new Vector3(3.1f, 5.85f, 1.2f), layer: 0);
                Solid(root, "Fachada", new Vector3(-1f, 4.17f, 8.4f), new Vector3(3.8f, 3.34f, 1.2f), layer: 0);
            }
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
            armed = announced = false;
            for (int i = 0; i < Bombs; i++)
            {
                bombs[i].gameObject.SetActive(false);
                heat[i] = 0;
                // Burns belong to the round that made them.
                if (scorches[i])
                    scorches[i].enabled = false;
                scorchAge[i] = 99;
            }
            nextScorch = 0;
            for (int i = 0; i < PerEruption; i++)
            {
                if (markers[i])
                    markers[i].enabled = false;
                if (shadows[i])
                    shadows[i].enabled = false;
            }
        }

        public override void Step(float dt)
        {
            base.Step(dt);
            float cycle = Cycle;
            // A decided round gets no more eruptions: rocks would rain on the celebration and the quake would rumble the
            // pads on the results screen. Training resets on the very next tick, so it never sees the difference.
            if (arena.Finished)
                armed = announced = false;
            else if (cycle >= 0 && cycle < Warning)
            {
                if (!armed)
                {
                    armed = announced = true;
                    // The rumble's flash and lava spurts play from the event, so a joining computer shows them too.
                    arena.Notify("retumbo", -1, -1, arena.Center + craterTop);
                    // Pick landing spots on the atrium, away from each other.
                    for (int i = 0; i < PerEruption; i++)
                    {
                        targets[i] = arena.Center + new Vector3(((float)random.NextDouble() * 2 - 1) * (FloorX - .8f), .05f,
                            (i - 1) * 2.1f + ((float)random.NextDouble() - .5f) * 1.2f);
                        arena.Notify("objetivo", i, -1, targets[i]);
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

        private void Launch()
        {
            int used = 0;
            for (int i = 0; i < PerEruption; i++)
            {
                int index = NextBomb(used);
                used |= 1 << index;
                nextBomb = (index + 1) % Bombs;
                Rigidbody bomb = bombs[index];
                heat[index] = 1;
                // The rock jumps to the sky: a hand still jointed to it would be yanked up after it.
                for (int s = 0; s < arena.Count; s++)
                    arena.Get(s).ReleaseBody(bomb);
                arena.Notify("lanzamiento", index, -1, targets[i]);
                bomb.gameObject.SetActive(true);
                bomb.position = targets[i] + Vector3.up * 7 + new Vector3(.4f, 0, .6f);
                bomb.rotation = Quaternion.Euler((float)random.NextDouble() * 360, (float)random.NextDouble() * 360, 0);
                bomb.linearVelocity = new Vector3(-.4f, -2, -.6f);
                bomb.angularVelocity = new Vector3((float)random.NextDouble() * 6 - 3, (float)random.NextDouble() * 6 - 3, 0);
            }
        }

        // Rocks are reused oldest first, as before, but one in a fighter's hands is skipped while another is free.
        // Only when every candidate is held does the oldest go anyway (Launch makes its holders let go).
        private int NextBomb(int used)
        {
            int fallback = -1;
            for (int step = 0; step < Bombs; step++)
            {
                int index = (nextBomb + step) % Bombs;
                if ((used & 1 << index) != 0)
                    continue;
                if (!bombs[index].gameObject.activeSelf || !Held(bombs[index]))
                    return index;
                if (fallback < 0)
                    fallback = index;
            }
            return fallback;
        }

        // Grips are joints on the fighters' limbs whose connected body is what they hold.
        private bool Held(Rigidbody bomb)
        {
            for (int s = 0; s < arena.Count; s++)
                for (int k = 0; k < Fighter.BodyCount; k++)
                {
                    arena.Get(s).BodyAt(k).GetComponents(holds);
                    foreach (ConfigurableJoint joint in holds)
                        if (joint.connectedBody == bomb)
                            return true;
                }
            return false;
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

        private float R(System.Random r) => (float)r.NextDouble();

        public override void BuildScenery()
        {
            Transform t = Group("Volcán");
            var field = new LavaField();
            BuildLava(t, field);
            BuildAtrium(t);
            BuildFacade(t);
            BuildTower(t);
            BuildOutcrops(t);
            BuildMalpais(t, field);
            BuildVolcano(t);
            BuildBombs(t);
            BuildAir(t, field);
            StageMotion.On(t).Add(Animate);
            arena.Happened += OnEvent;
        }

        // The lava sea: one big surface drawn by the lava shader from the field map.
        private void BuildLava(Transform t, LavaField field)
        {
            const float plates = 9;
            var (crust, slope) = VolcanoKit.Crust(plates);
            lavaMaterial = Visuals.Custom("GangFightLavaField");
            lavaMaterial.SetTexture("_Crust", crust);
            lavaMaterial.SetTexture("_CrustNormal", slope);
            lavaMaterial.SetTexture("_Field", field.Bake(384));
            Vector3 origin = root.position;
            lavaMaterial.SetVector("_FieldRect", new Vector4(LavaField.Rect.x + origin.x, LavaField.Rect.y + origin.z, LavaField.Rect.z, LavaField.Rect.w));
            lavaMaterial.SetFloat("_PlateSize", plates);
            Mesh surface = MeshKit.Terrain("lava-paricutin", 240, 240, 120, 120, (x, z) => field.At(x, z).Height, 4);
            Visuals.Mesh("Lava", surface, t, new Vector3(0, Lava, 0), Vector3.one, lavaMaterial, false);
            // Places where the melt is open enough to spit.
            for (float z = -16; z <= 26; z += 1.5f)
                for (float x = -20; x <= 20; x += 1.5f)
                {
                    LavaField.Sample s = field.At(x, z);
                    if (s.Heat > .9f && (Mathf.Abs(x) > FloorX + 1.5f || Mathf.Abs(z) > FloorZ + 1.5f))
                        hotSpots.Add(new Vector3(x, Lava + s.Height, z));
                }
        }

        // The raised atrium: andesite paving inside a cantera curb, on tezontle retaining walls with lava rubble at their foot.
        private void BuildAtrium(Transform t)
        {
            var batch = new Decor.Batch();
            var random = new System.Random(131);
            Material paving = Visuals.Surface(VolcanoKit.Flagstones(), Vector2.one, null, 1, 1.3f);
            Material cantera = Visuals.Surface(VolcanoKit.Cantera(), Vector2.one, null, 1, 1.2f);
            Material tezontle = Visuals.Surface(VolcanoKit.Tezontle(), Vector2.one, null, 1, 1.25f);
            Material scoria = Visuals.Surface(VolcanoKit.Scoria(), Vector2.one, null, 1, 1.4f);
            const float curb = .25f;
            Visuals.Mesh("Atrio", MeshKit.Grid(FloorX * 2 - curb * 2, FloorZ * 2 - curb * 2, 1), t, Vector3.zero, Vector3.one, paving, false);
            // Curb stones of varied length around the edge, flush with the atrium sides.
            for (int side = 0; side < 4; side++)
            {
                bool alongX = side < 2;
                float sign = side % 2 == 0 ? 1 : -1;
                float length = alongX ? FloorX * 2 : FloorZ * 2 - curb * 2;
                float position = -length / 2;
                while (position < length / 2 - .01f)
                {
                    float piece = Mathf.Min(length / 2 - position, .65f + R(random) * .6f);
                    if (length / 2 - position - piece < .35f)
                        piece = length / 2 - position;
                    float mid = position + piece / 2;
                    Vector3 center = alongX ? new Vector3(mid, -.2f, sign * (FloorZ - curb / 2)) : new Vector3(sign * (FloorX - curb / 2), -.2f, mid);
                    Vector3 size = alongX ? new Vector3(piece - .014f, .4f, curb) : new Vector3(curb, .4f, piece - .014f);
                    batch.Add(MeshKit.RoundedBox(size, .022f, 2, 1.6f), cantera, center, Quaternion.identity, Vector3.one);
                    position += piece;
                }
            }
            // Retaining walls down into the lava.
            float top = -.4f, bottom = Lava - .6f, height = top - bottom, middle = (top + bottom) / 2;
            batch.Add(MeshKit.RoundedBox(new Vector3(FloorX * 2, height, .5f), .03f, 2, 2.4f), tezontle, new Vector3(0, middle, -FloorZ + .25f), Quaternion.identity, Vector3.one);
            batch.Add(MeshKit.RoundedBox(new Vector3(FloorX * 2, height, .5f), .03f, 2, 2.4f), tezontle, new Vector3(0, middle, FloorZ - .25f), Quaternion.identity, Vector3.one);
            for (int s = -1; s <= 1; s += 2)
                batch.Add(MeshKit.RoundedBox(new Vector3(.5f, height, FloorZ * 2 - 1), .03f, 2, 2.4f), tezontle, new Vector3(s * (FloorX - .25f), middle, 0), Quaternion.identity, Vector3.one);
            // A cantera band where the curb meets the wall.
            batch.Add(MeshKit.RoundedBox(new Vector3(FloorX * 2 + .06f, .12f, FloorZ * 2 + .06f), .03f, 2, 1.6f), cantera, new Vector3(0, -.46f, 0), Quaternion.identity, Vector3.one);
            // Lava rubble piled against the foot of the walls.
            for (int i = 0; i < 64; i++)
            {
                float s = R(random) * 2 * (FloorX + FloorZ) * 2;
                float along = s % (2 * (FloorX + FloorZ));
                bool front = s < 2 * (FloorX + FloorZ);
                Vector3 p = along < FloorX * 2
                    ? new Vector3(along - FloorX, 0, (front ? -1 : 1) * (FloorZ + .3f + R(random) * .9f))
                    : new Vector3((front ? -1 : 1) * (FloorX + .3f + R(random) * .9f), 0, along - FloorX * 2 - FloorZ);
                float size = .5f + R(random) * .75f;
                batch.Add(VolcanoKit.Chunk(600 + i % 12), scoria, new Vector3(p.x, Lava - size * .3f, p.z), Quaternion.Euler(R(random) * 24 - 12, R(random) * 360, R(random) * 24 - 12),
                    new Vector3(size * 1.35f, size * .7f, size), false);
            }
            // The broken nave walls: rubble cores with cantera coping, flat on top like their colliders.
            NaveWall(batch, tezontle, cantera, new Vector3(-3, .3f, FloorZ - .2f), new Vector3(3.6f, .6f, .4f), random);
            NaveWall(batch, tezontle, cantera, new Vector3(-FloorX + .2f, .25f, -1.6f), new Vector3(.4f, .5f, 3.2f), random);
            // Grit and small fallen stones in the corners, low enough to walk over.
            Decor.Rocks(batch, scoria, new Vector3(-3.2f, 0, FloorZ - .62f), new Vector2(3, .3f), 14, .07f, 141, .55f, p => -.015f);
            Decor.Rocks(batch, cantera, new Vector3(-FloorX + .65f, 0, -1.6f), new Vector2(.25f, 2.8f), 8, .07f, 142, .55f, p => -.015f);
            Decor.Rocks(batch, scoria, new Vector3(3.8f, 0, -2.9f), new Vector2(1.6f, .5f), 7, .06f, 143, .6f, p => -.015f);
            // Fallen pieces of the church outside the play area: a column drum, voussoirs and a charred beam.
            Material wood = Visuals.Surface(Surfaces.Planks(Visuals.Hex("2A2220"), Visuals.Hex("0E0B0A"), 1, 145, null, 0, 2), Vector2.one, null, 1, 1.4f);
            batch.Add(MeshKit.Cylinder(14), cantera, new Vector3(-6.4f, Lava + .15f, 3.6f), Quaternion.Euler(0, 30, 84), new Vector3(.62f, .9f, .62f));
            batch.Add(MeshKit.Cylinder(14), cantera, new Vector3(-5.9f, Lava + .05f, 4.7f), Quaternion.Euler(12, -20, 90), new Vector3(.62f, .5f, .62f));
            batch.Add(MeshKit.RoundedBox(new Vector3(.24f, .24f, 3.2f), .03f, 2, 2), wood, new Vector3(8.9f, Lava + .02f, -1.8f), Quaternion.Euler(6, 28, 4), Vector3.one);
            batch.Add(MeshKit.RoundedBox(new Vector3(.5f, .36f, .7f), .04f, 2, 1.6f), cantera, new Vector3(5.9f, Lava + .02f, -4.4f), Quaternion.Euler(10, 40, -14), Vector3.one);
            batch.Add(MeshKit.RoundedBox(new Vector3(.46f, .32f, .6f), .04f, 2, 1.6f), cantera, new Vector3(-7.3f, Lava + .05f, -4.1f), Quaternion.Euler(-12, 10, 18), Vector3.one);
            batch.Build(t, "Atrio");
            StageEffects.Embers(t, new Vector3(8.9f, Lava + .2f, -1.8f), new Vector3(2.4f, .1f, .5f), 5, .7f);
        }

        private void NaveWall(Decor.Batch batch, Material rubble, Material coping, Vector3 center, Vector3 size, System.Random random)
        {
            float cap = .09f;
            batch.Add(MeshKit.RoundedBox(new Vector3(size.x - .04f, size.y - cap, size.z - .04f), .03f, 2, 2.4f), rubble,
                center + Vector3.down * cap / 2, Quaternion.identity, Vector3.one);
            bool alongX = size.x > size.z;
            float length = alongX ? size.x : size.z, position = -length / 2;
            while (position < length / 2 - .01f)
            {
                float piece = Mathf.Min(length / 2 - position, .4f + R(random) * .4f);
                if (length / 2 - position - piece < .25f)
                    piece = length / 2 - position;
                float mid = position + piece / 2;
                Vector3 p = center + (alongX ? new Vector3(mid, 0, 0) : new Vector3(0, 0, mid)) + Vector3.up * (size.y / 2 - cap / 2);
                Vector3 s = alongX ? new Vector3(piece - .012f, cap, size.z) : new Vector3(size.x, cap, piece - .012f);
                batch.Add(MeshKit.RoundedBox(s, .02f, 2, 1.6f), coping, p, Quaternion.Euler(0, R(random) * 1.2f - .6f, 0), Vector3.one);
                position += piece;
            }
        }

        // The church front: a carved tezontle and cantera facade, half buried, sooted, cracked and broken at the top right.
        private void BuildFacade(Transform t)
        {
            var batch = new Decor.Batch();
            var random = new System.Random(151);
            const float width = 9, depth = 1.2f, heroHeight = 11;
            var origin = new Vector3(-1.5f, -2.8f, 8.4f);
            float front = origin.z - depth / 2;
            Material hero = Visuals.Surface(VolcanoKit.FacadeWall(width, heroHeight), Vector2.one, null, 1, 1.3f);
            Material cantera = Visuals.Surface(VolcanoKit.Cantera(), Vector2.one, null, 1, 1.2f);
            Material sooted = Visuals.Surface(VolcanoKit.Cantera(), Vector2.one, Visuals.Hex("6E6460"), 1, 1.2f);
            Material tezontle = Visuals.Surface(VolcanoKit.Tezontle(), Vector2.one, null, 1, 1.25f);
            Material scoria = Visuals.Surface(VolcanoKit.Scoria(), Vector2.one, null, 1, 1.4f);
            Material ash = Visuals.Surface(VolcanoKit.Ash(), Vector2.one, null, 1, 1);
            Material iron = Visuals.Surface(Surfaces.Steel(Visuals.Hex("2E2A28"), 152, .7f), Vector2.one);
            var heroOrigin = new Vector2(-width / 2, 0);
            var heroSize = new Vector2(width, heroHeight);

            // Lower body with the arched doorway.
            var lower = new List<Vector2> { new(-4.5f, 0), new(-1.4f, 0), new(-1.4f, 3.9f) };
            for (int i = 1; i < 14; i++)
            {
                float a = Mathf.PI - Mathf.PI * i / 14;
                lower.Add(new Vector2(Mathf.Cos(a) * 1.4f, 3.9f + Mathf.Sin(a) * 1.4f));
            }
            lower.AddRange(new Vector2[] { new(1.4f, 3.9f), new(1.4f, 0), new(4.5f, 0), new(4.5f, 5.85f), new(4.15f, 6.12f), new(3.85f, 5.92f), new(3.5f, 6.5f), new(-4.5f, 6.5f) });
            // Upper body with the choir window, broken away on the right.
            var upper = new List<Vector2> { new(-4.5f, 6.5f), new(-.6f, 6.5f), new(-.6f, 7.1f) };
            for (int i = 1; i < 10; i++)
            {
                float a = Mathf.PI - Mathf.PI * i / 10;
                upper.Add(new Vector2(Mathf.Cos(a) * .6f, 7.1f + Mathf.Sin(a) * .6f));
            }
            upper.AddRange(new Vector2[] { new(.6f, 7.1f), new(.6f, 6.5f), new(3.5f, 6.5f), new(3.05f, 7.05f), new(2.8f, 6.98f), new(2.55f, 7.75f), new(2.42f, 8.35f), new(2.3f, 8.64f), new(-4.5f, 8.64f) });
            foreach (var (name, outline) in new[] { ("fachada-baja", lower.ToArray()), ("fachada-alta", upper.ToArray()) })
            {
                batch.Add(VolcanoKit.Slab(name, outline, depth, heroOrigin, heroSize, 2.4f, 1), hero, origin, Quaternion.identity, Vector3.one);
                batch.Add(VolcanoKit.Slab(name, outline, depth, heroOrigin, heroSize, 2.4f, 2), tezontle, origin, Quaternion.identity, Vector3.one);
            }
            Vector3 Local(float x, float y, float z = 0) => origin + new Vector3(x, y, z);

            // Doorway: cantera jambs and voussoirs, the opening choked with hardened lava.
            for (float y = 0; y < 3.9f - .05f; y += .52f)
            {
                float h = Mathf.Min(.52f, 3.9f - y);
                for (int s = -1; s <= 1; s += 2)
                    batch.Add(MeshKit.RoundedBox(new Vector3(.42f + (y % 1.04f < .5f ? .1f : 0), h - .012f, depth + .06f), .02f, 2, 1.6f), cantera,
                        Local(s * (1.4f + .21f + (y % 1.04f < .5f ? .05f : 0)), y + h / 2), Quaternion.identity, Vector3.one);
            }
            batch.Add(VolcanoKit.Voussoirs("puerta", 1.4f, .44f, 13, depth + .06f), cantera, Local(0, 3.9f), Quaternion.identity, Vector3.one);
            for (int i = 0; i < 9; i++)
            {
                float size = .6f + R(random) * .55f;
                var p = Local((R(random) - .5f) * 2.4f, .4f + R(random) * 1.1f, (R(random) - .5f) * .9f);
                batch.Add(VolcanoKit.Chunk(620 + i), scoria, p, Quaternion.Euler(R(random) * 40 - 20, R(random) * 360, R(random) * 40 - 20), new Vector3(size * 1.2f, size * .9f, size));
            }

            // Pilasters flanking the door, on pedestals half sunk in the lava, with stepped capitals.
            foreach (float x in new[] { -3.45f, -2.2f, 2.2f, 3.45f })
            {
                float px = x;
                batch.Add(MeshKit.RoundedBox(new Vector3(.66f, .7f, .36f), .03f, 2, 1.6f), sooted, Local(px, .6f, -depth / 2 - .17f), Quaternion.identity, Vector3.one);
                batch.Add(MeshKit.RoundedBox(new Vector3(.5f, 4.3f, .24f), .025f, 2, 1.6f), cantera, Local(px, 3.1f, -depth / 2 - .12f), Quaternion.identity, Vector3.one);
                batch.Add(MeshKit.RoundedBox(new Vector3(.6f, .12f, .3f), .02f, 2, 1.6f), cantera, Local(px, 5.3f, -depth / 2 - .15f), Quaternion.identity, Vector3.one);
                batch.Add(MeshKit.RoundedBox(new Vector3(.7f, .1f, .36f), .02f, 2, 1.6f), cantera, Local(px, 5.43f, -depth / 2 - .18f), Quaternion.identity, Vector3.one);
            }
            // Entablature and first cornice.
            var cornice = new[]
            {
                new Vector2(0, 0), new Vector2(.08f, 0), new Vector2(.08f, .1f), new Vector2(.12f, .12f), new Vector2(.12f, .22f), new Vector2(.2f, .26f),
                new Vector2(.3f, .3f), new Vector2(.36f, .36f), new Vector2(.36f, .42f), new Vector2(.3f, .44f), new Vector2(0, .44f)
            };
            batch.Add(VolcanoKit.Molding("cornisa", cornice, 9.4f), cantera, new Vector3(origin.x, origin.y + 5.48f, front), Quaternion.identity, Vector3.one);
            batch.Add(MeshKit.RoundedBox(new Vector3(9.2f, .035f, .3f), .012f, 1, 1.2f), ash, new Vector3(origin.x, origin.y + 5.93f, front - .2f), Quaternion.identity, Vector3.one, false);

            // Second level: choir window with a cantera frame and an iron grille, between two slim pilasters.
            for (float y = 6.5f; y < 7.05f; y += .3f)
                for (int s = -1; s <= 1; s += 2)
                    batch.Add(MeshKit.RoundedBox(new Vector3(.24f, .29f, depth + .05f), .015f, 2, 1.6f), cantera, Local(s * (.6f + .12f), y + .15f), Quaternion.identity, Vector3.one);
            batch.Add(VolcanoKit.Voussoirs("coro", .6f, .26f, 9, depth + .05f), cantera, Local(0, 7.1f), Quaternion.identity, Vector3.one);
            batch.Add(MeshKit.RoundedBox(new Vector3(1.6f, .12f, depth + .14f), .02f, 2, 1.6f), cantera, Local(0, 6.44f), Quaternion.identity, Vector3.one);
            batch.Add(MeshKit.RoundedBox(new Vector3(1.5f, .03f, .3f), .01f, 1, 1.2f), ash, Local(0, 6.515f, -depth / 2 - .02f), Quaternion.identity, Vector3.one, false);
            for (int k = -1; k <= 1; k++)
                batch.Add(MeshKit.Cylinder(8), iron, Local(k * .3f, 7.05f, 0), Quaternion.identity, new Vector3(.035f, 1.1f - Mathf.Abs(k) * .3f, .035f));
            batch.Add(MeshKit.Cylinder(8), iron, Local(0, 7.0f, 0), Quaternion.Euler(0, 0, 90), new Vector3(.03f, 1.2f, .03f));
            foreach (float x in new[] { -1.25f, 1.25f })
            {
                batch.Add(MeshKit.RoundedBox(new Vector3(.36f, 2.2f, .16f), .02f, 2, 1.6f), cantera, Local(x, 7.05f, -depth / 2 - .08f), Quaternion.identity, Vector3.one);
                batch.Add(MeshKit.RoundedBox(new Vector3(.46f, .1f, .22f), .015f, 2, 1.6f), cantera, Local(x, 8.13f, -depth / 2 - .11f), Quaternion.identity, Vector3.one);
            }
            // Second cornice, snapped off where the wall broke.
            batch.Add(VolcanoKit.Molding("cornisa", cornice, 7.05f), cantera, new Vector3(origin.x - 1.125f, origin.y + 8.2f, front), Quaternion.identity, Vector3.one);
            batch.Add(MeshKit.RoundedBox(new Vector3(6.9f, .035f, .3f), .012f, 1, 1.2f), ash, new Vector3(origin.x - 1.15f, origin.y + 8.65f, front - .2f), Quaternion.identity, Vector3.one, false);

            // The crowning gable with a niche and an iron cross, its right shoulder broken away.
            var gable = new List<Vector2> { new(-2.6f, 8.64f), new(1.75f, 8.64f), new(1.95f, 8.95f), new(1.72f, 9.3f), new(1.86f, 9.62f) };
            for (int i = 6; i <= 18; i++)
            {
                float s = i / 18f;
                gable.Add(new Vector2(2.6f * (1 - s), GableHeight(s)));
            }
            for (int i = 17; i >= 0; i--)
            {
                float s = i / 18f;
                gable.Add(new Vector2(-2.6f * (1 - s), GableHeight(s)));
            }
            batch.Add(VolcanoKit.Slab("remate", gable.ToArray(), .8f, heroOrigin, heroSize, 2.4f, 1), hero, Local(0, 0, .12f), Quaternion.identity, Vector3.one);
            batch.Add(VolcanoKit.Slab("remate", gable.ToArray(), .8f, heroOrigin, heroSize, 2.4f, 2), tezontle, Local(0, 0, .12f), Quaternion.identity, Vector3.one);
            // Niche: a dark arched recess with a saint whose head broke off.
            var niche = new List<Vector2> { new(-.38f, 9.05f), new(.38f, 9.05f), new(.38f, 9.75f) };
            for (int i = 1; i < 8; i++)
            {
                float a = Mathf.PI * i / 8;
                niche.Add(new Vector2(Mathf.Cos(a) * .38f, 9.75f + Mathf.Sin(a) * .38f));
            }
            niche.Add(new Vector2(-.38f, 9.75f));
            batch.Add(VolcanoKit.Slab("nicho", niche.ToArray(), .02f, heroOrigin, heroSize, 2.4f), Visuals.Paint(Visuals.Hex("120D0C"), .1f), Local(0, 0, -.29f),
                Quaternion.identity, Vector3.one, false);
            batch.Add(MeshKit.RoundedBox(new Vector3(.9f, .08f, .2f), .015f, 2, 1.6f), cantera, Local(0, 9.03f, -.38f), Quaternion.identity, Vector3.one);
            batch.Add(MeshKit.Lathe("santo", MeshKit.SmoothProfile(new[] { new Vector2(0, .16f), new Vector2(.15f, .14f), new Vector2(.45f, .12f), new Vector2(.62f, .13f),
                new Vector2(.72f, .1f), new Vector2(.74f, .001f) }), 12), cantera, Local(0, 9.07f, -.38f), Quaternion.Euler(0, 20, 0), Vector3.one);
            // Iron cross on a small plinth, bent a little by the heat.
            batch.Add(MeshKit.RoundedBox(new Vector3(.4f, .22f, .4f), .02f, 2, 1.6f), cantera, Local(0, 10.62f, .12f), Quaternion.identity, Vector3.one);
            Quaternion bend = Quaternion.Euler(0, 0, 7);
            batch.Add(MeshKit.RoundedBox(new Vector3(.08f, 1.3f, .08f), .015f, 2, .8f), iron, Local(0, 10.73f, .12f) + bend * new Vector3(0, .65f, 0), bend, Vector3.one);
            batch.Add(MeshKit.RoundedBox(new Vector3(.72f, .07f, .07f), .015f, 2, .8f), iron, Local(0, 10.73f, .12f) + bend * new Vector3(0, .95f, 0), bend, Vector3.one);
            foreach (Vector3 tip in new[] { new Vector3(0, 1.32f, 0), new Vector3(-.38f, .95f, 0), new Vector3(.38f, .95f, 0) })
                batch.Add(MeshKit.Sphere(10, 6), iron, Local(0, 10.73f, .12f) + bend * tip, Quaternion.identity, Vector3.one * .11f);

            // Pinnacles: the left one still stands; the right one lies broken in the lava.
            Mesh urn = MeshKit.Lathe("pinaculo", MeshKit.SmoothProfile(new[]
            {
                new Vector2(0, .2f), new Vector2(.12f, .2f), new Vector2(.16f, .12f), new Vector2(.32f, .17f), new Vector2(.5f, .12f), new Vector2(.6f, .06f),
                new Vector2(.68f, .09f), new Vector2(.76f, .06f), new Vector2(.82f, .001f)
            }), 12);
            batch.Add(MeshKit.RoundedBox(new Vector3(.46f, .32f, .46f), .02f, 2, 1.6f), cantera, Local(-4.3f, 8.8f, -.3f), Quaternion.identity, Vector3.one);
            batch.Add(urn, cantera, Local(-4.3f, 8.96f, -.3f), Quaternion.identity, Vector3.one * 1.2f);
            batch.Add(MeshKit.RoundedBox(new Vector3(.46f, .32f, .46f), .02f, 2, 1.6f), sooted, new Vector3(2.4f, Lava + .02f, 6.6f), Quaternion.Euler(14, 25, 8), Vector3.one);
            batch.Add(urn, sooted, new Vector3(3.1f, Lava + .12f, 6.2f), Quaternion.Euler(0, 40, 96), Vector3.one * 1.2f);
            // Fallen blocks and lava heaped at the foot of the facade.
            for (int i = 0; i < 16; i++)
            {
                float size = .45f + R(random) * .8f;
                var p = new Vector3(origin.x + (R(random) - .5f) * 10, Lava - size * .25f, front - .2f - R(random) * 1.2f);
                if (Mathf.Abs(p.x - origin.x) < 1.6f)
                    continue;
                batch.Add(VolcanoKit.Chunk(630 + i % 10), i % 3 == 0 ? sooted : scoria, p, Quaternion.Euler(R(random) * 30, R(random) * 360, R(random) * 30),
                    new Vector3(size * 1.3f, size * .8f, size));
            }
            batch.Build(t, "Fachada");

            // Soot rising up the lower pilasters.
            Material soot = VolcanoKit.Mark(VolcanoKit.SootMask(), new Color(.02f, .015f, .015f, .8f));
            foreach (float x in new[] { -3.45f, -2.2f, 2.2f, 3.45f })
                Visuals.Mesh("Hollín", MeshKit.Quad(), t, Local(x, 2.9f, -depth / 2 - .245f), Quaternion.identity, new Vector3(.56f, 4.6f, 1), soot, false);
        }

        private static float GableHeight(float s)
        {
            // From the shoulder (s = 0) to the peak (s = 1): a short rise, a concave neck and a round crown.
            float shoulder = 8.64f + .42f;
            float neck = Surfaces.Smooth(0, .4f, s) * .45f;
            float crown = s > .4f ? Mathf.Sin((s - .4f) / .6f * Mathf.PI / 2) * 1.05f : 0;
            return shoulder + neck + crown;
        }

        // The bell tower: rubble shaft with cantera quoins, a stopped clock, an open belfry with its bell and a tiled cupola.
        private void BuildTower(Transform t)
        {
            var batch = new Decor.Batch();
            var random = new System.Random(161);
            Material cantera = Visuals.Surface(VolcanoKit.Cantera(), Vector2.one, null, 1, 1.2f);
            Material tezontle = Visuals.Surface(VolcanoKit.Tezontle(), Vector2.one, null, 1, 1.25f);
            Material scoria = Visuals.Surface(VolcanoKit.Scoria(), Vector2.one, null, 1, 1.4f);
            Material ash = Visuals.Surface(VolcanoKit.Ash(), Vector2.one, null, 1, 1);
            Material bronze = Visuals.Surface(VolcanoKit.Bronze(), Vector2.one);
            Material iron = Visuals.Surface(Surfaces.Steel(Visuals.Hex("2E2A28"), 152, .7f), Vector2.one);
            Material wood = Visuals.Surface(Surfaces.Planks(Visuals.Hex("5A4030"), Visuals.Hex("2A1E16"), 2, 162, null, 0, 1.2f), Vector2.one);
            Material tiles = Visuals.Surface(Surfaces.Talavera(Visuals.Hex("2E4E8C"), Visuals.Hex("D9A23A"), 163, 4, .6f), new Vector2(4, 3), Visuals.Hex("A8A4A0"), .8f);
            Material face = Visuals.Paint(Visuals.Hex("D9D0BC"), .3f);
            var c = new Vector3(6.9f, 0, 3);

            // The ledge (collider 3 x 1.2 x 3 at (6.9, 0.2, 2.6)): a cantera top course on a rubble block.
            batch.Add(MeshKit.RoundedBox(new Vector3(3, .3f, 3), .03f, 2, 1.6f), cantera, new Vector3(6.9f, .65f, 2.6f), Quaternion.identity, Vector3.one);
            batch.Add(MeshKit.RoundedBox(new Vector3(2.94f, .9f, 2.94f), .04f, 2, 2.4f), tezontle, new Vector3(6.9f, .05f, 2.6f), Quaternion.identity, Vector3.one);
            batch.Add(MeshKit.RoundedBox(new Vector3(3.1f, 2.4f, 3.1f), .1f, 2, 2.4f), tezontle, new Vector3(6.9f, -1.6f, 2.6f), Quaternion.Euler(0, 4, 0), Vector3.one);
            for (int i = 0; i < 18; i++)
            {
                float a = R(random) * Mathf.PI * 2, size = .55f + R(random) * .8f;
                var p = new Vector3(6.9f + Mathf.Cos(a) * (1.75f + R(random) * .7f), Lava - size * .28f, 2.6f + Mathf.Sin(a) * (1.75f + R(random) * .7f));
                batch.Add(VolcanoKit.Chunk(640 + i % 10), scoria, p, Quaternion.Euler(R(random) * 30, R(random) * 360, R(random) * 30), new Vector3(size * 1.3f, size * .75f, size), false);
            }

            // Shaft: a rubble core with long-and-short quoins up every corner, a plinth and a string course.
            batch.Add(MeshKit.RoundedBox(new Vector3(2.06f, 6.2f, 2.06f), .03f, 2, 2.4f), tezontle, c + Vector3.up * 3.9f, Quaternion.identity, Vector3.one);
            batch.Add(MeshKit.RoundedBox(new Vector3(2.32f, .42f, 2.32f), .03f, 2, 1.6f), cantera, c + Vector3.up * 1.01f, Quaternion.identity, Vector3.one);
            for (int course = 0; ; course++)
            {
                float y0 = 1.22f + course * .42f;
                if (y0 + .42f > 6.95f)
                    break;
                for (int corner = 0; corner < 4; corner++)
                {
                    float sx = corner % 2 == 0 ? -1 : 1, sz = corner < 2 ? -1 : 1;
                    bool longX = (course + corner) % 2 == 0;
                    var size = longX ? new Vector3(.62f, .4f, .3f) : new Vector3(.3f, .4f, .62f);
                    var p = c + new Vector3(sx * (1.1f - size.x / 2), y0 + .21f, sz * (1.1f - size.z / 2));
                    batch.Add(MeshKit.RoundedBox(size, .025f, 2, 1.6f), cantera, p, Quaternion.identity, Vector3.one);
                }
            }
            batch.Add(MeshKit.RoundedBox(new Vector3(2.36f, .14f, 2.36f), .02f, 2, 1.6f), cantera, c + Vector3.up * 4.22f, Quaternion.identity, Vector3.one);
            batch.Add(MeshKit.RoundedBox(new Vector3(2.28f, .08f, 2.28f), .02f, 2, 1.6f), cantera, c + Vector3.up * 4.32f, Quaternion.identity, Vector3.one);
            // The clock stopped when the volcano was born (about half past four in the afternoon).
            Vector3 clock = c + new Vector3(0, 5.6f, -1.1f);
            batch.Add(MeshKit.Torus(.42f, .07f, 28, 8), cantera, clock + Vector3.back * .02f, Quaternion.Euler(90, 0, 0), Vector3.one);
            batch.Add(MeshKit.Cylinder(28), face, clock + Vector3.back * .01f, Quaternion.Euler(90, 0, 0), new Vector3(.84f, .02f, .84f));
            for (int h = 0; h < 12; h++)
            {
                Quaternion turn = Quaternion.Euler(0, 0, -h * 30);
                batch.Add(MeshKit.RoundedBox(new Vector3(.03f, h % 3 == 0 ? .1f : .06f, .01f), .004f, 1), iron, clock + Vector3.back * .025f + turn * new Vector3(0, .34f, 0), turn, Vector3.one, false);
            }
            Quaternion hour = Quaternion.Euler(0, 0, -135), minute = Quaternion.Euler(0, 0, -180);
            batch.Add(MeshKit.RoundedBox(new Vector3(.045f, .22f, .012f), .005f, 1), iron, clock + Vector3.back * .035f + hour * new Vector3(0, .1f, 0), hour, Vector3.one, false);
            batch.Add(MeshKit.RoundedBox(new Vector3(.03f, .3f, .012f), .005f, 1), iron, clock + Vector3.back * .04f + minute * new Vector3(0, .14f, 0), minute, Vector3.one, false);
            // Stepped cornice under the belfry.
            Cornice(batch, cantera, ash, c + Vector3.up * 7, 2.5f);

            // Belfry: corner piers, an arch on every face with voussoirs, the bell on its wooden yoke.
            const float belfry = 7.4f;
            for (int corner = 0; corner < 4; corner++)
            {
                float sx = corner % 2 == 0 ? -1 : 1, sz = corner < 2 ? -1 : 1;
                batch.Add(MeshKit.RoundedBox(new Vector3(.46f, 2.3f, .46f), .025f, 2, 1.6f), cantera, c + new Vector3(sx * .87f, belfry + 1.15f, sz * .87f), Quaternion.identity, Vector3.one);
            }
            Vector2[] archOutline = MeshKit.ArchOutline(1.3f, 2.3f, 1.0f, 1.3f, 12);
            Mesh arch = VolcanoKit.Slab("campanario-arco", archOutline, .3f, Vector2.zero, new Vector2(2.4f, 2.4f), 2.4f);
            Mesh archStones = VolcanoKit.Voussoirs("campanario", .5f, .17f, 9, .36f);
            for (int side = 0; side < 4; side++)
            {
                Quaternion turn = Quaternion.Euler(0, side * 90, 0);
                batch.Add(arch, tezontle, c + Vector3.up * belfry + turn * new Vector3(0, 0, -.95f), turn, Vector3.one);
                batch.Add(archStones, cantera, c + Vector3.up * (belfry + 1.3f) + turn * new Vector3(0, 0, -.95f), turn, Vector3.one);
            }
            batch.Add(MeshKit.RoundedBox(new Vector3(1.9f, .16f, .18f), .02f, 2, 1.2f), wood, c + Vector3.up * (belfry + 1.62f), Quaternion.identity, Vector3.one);
            batch.Add(VolcanoKit.Bell(), bronze, c + Vector3.up * (belfry + .62f), Quaternion.Euler(0, 15, 3), Vector3.one * .92f);
            batch.Add(MeshKit.Sphere(10, 8), iron, c + Vector3.up * (belfry + .7f), Quaternion.identity, Vector3.one * .12f);
            Cornice(batch, cantera, ash, c + Vector3.up * (belfry + 2.3f), 2.5f);
            // Pinnacles on three corners; the fourth broke off.
            Mesh urn = MeshKit.Lathe("pinaculo", MeshKit.SmoothProfile(new[]
            {
                new Vector2(0, .2f), new Vector2(.12f, .2f), new Vector2(.16f, .12f), new Vector2(.32f, .17f), new Vector2(.5f, .12f), new Vector2(.6f, .06f),
                new Vector2(.68f, .09f), new Vector2(.76f, .06f), new Vector2(.82f, .001f)
            }), 12);
            float roof = belfry + 2.3f + .42f;
            for (int corner = 0; corner < 3; corner++)
            {
                float sx = corner % 2 == 0 ? -1 : 1, sz = corner < 2 ? -1 : 1;
                batch.Add(urn, cantera, c + new Vector3(sx * 1.05f, roof, sz * 1.05f), Quaternion.identity, Vector3.one * .9f);
            }
            batch.Add(MeshKit.RoundedBox(new Vector3(.2f, .18f, .2f), .02f, 2, 1.6f), cantera, c + new Vector3(1.05f, roof + .06f, 1.05f), Quaternion.Euler(8, 20, -12), Vector3.one);
            // Cupola: an octagonal drum, a Talavera-tiled dome dulled by ash, a small lantern and a cross.
            batch.Add(MeshKit.Lathe("tambor", new[] { new Vector2(0, .86f), new Vector2(.55f, .86f), new Vector2(.55f, .92f), new Vector2(.66f, .92f), new Vector2(.66f, .001f) }, 8),
                cantera, c + Vector3.up * roof, Quaternion.Euler(0, 22.5f, 0), Vector3.one);
            batch.Add(MeshKit.Lathe("cupula", MeshKit.SmoothProfile(new[] { new Vector2(0, .82f), new Vector2(.35f, .72f), new Vector2(.7f, .42f), new Vector2(.88f, .12f), new Vector2(.9f, .001f) }), 24),
                tiles, c + Vector3.up * (roof + .66f), Quaternion.identity, Vector3.one);
            batch.Add(MeshKit.Cylinder(8), cantera, c + Vector3.up * (roof + 1.68f), Quaternion.Euler(0, 22.5f, 0), new Vector3(.32f, .34f, .32f));
            batch.Add(MeshKit.Lathe("linternilla", MeshKit.SmoothProfile(new[] { new Vector2(0, .2f), new Vector2(.12f, .14f), new Vector2(.22f, .001f) }), 12),
                cantera, c + Vector3.up * (roof + 1.85f), Quaternion.identity, Vector3.one);
            batch.Add(MeshKit.RoundedBox(new Vector3(.05f, .6f, .05f), .01f, 1), iron, c + Vector3.up * (roof + 2.3f), Quaternion.identity, Vector3.one);
            batch.Add(MeshKit.RoundedBox(new Vector3(.32f, .05f, .05f), .01f, 1), iron, c + Vector3.up * (roof + 2.42f), Quaternion.identity, Vector3.one);

            // The altar the faithful keep at the foot of the tower: candles, marigolds, a wooden cross and a clay jar.
            List<Vector3> flames = Decor.Candles(batch, new Vector3(6.15f, .8f, 1.42f), .32f, 11, 164);
            Decor.Marigolds(batch, new Vector3(6.45f, .84f, 1.32f), new Vector3(1.3f, .05f, .28f), 34, 165, .085f);
            Quaternion lean = Quaternion.Euler(10, 0, 0);
            batch.Add(MeshKit.RoundedBox(new Vector3(.06f, .9f, .05f), .01f, 1, .8f), wood, new Vector3(6.95f, .8f, 1.72f) + lean * new Vector3(0, .45f, 0), lean, Vector3.one);
            batch.Add(MeshKit.RoundedBox(new Vector3(.42f, .06f, .05f), .01f, 1, .8f), wood, new Vector3(6.95f, .8f, 1.72f) + lean * new Vector3(0, .66f, 0), lean, Vector3.one);
            Material clay = Visuals.Surface(Surfaces.Concrete(Visuals.Hex("A0583A"), 3, .2f, 0, 1), Vector2.one);
            batch.Add(MeshKit.Lathe("jarro", MeshKit.SmoothProfile(new[] { new Vector2(0, .05f), new Vector2(.02f, .1f), new Vector2(.12f, .13f), new Vector2(.24f, .08f), new Vector2(.28f, .1f),
                new Vector2(.3f, .09f) }), 14), clay, new Vector3(7.45f, .8f, 1.4f), Quaternion.identity, Vector3.one);
            Decor.Marigolds(batch, new Vector3(7.45f, 1.12f, 1.4f), new Vector3(.18f, .1f, .18f), 9, 166, .07f);
            batch.Build(t, "Campanario");
            foreach (Vector3 flame in flames)
                StageEffects.Flame(t, flame, .035f, 12);
            Light altar = StageEffects.Lamp(t, "Velas", new Vector3(6.2f, 1.4f, 1.15f), Visuals.Hex("FFB050"), 1.5f, 4.5f);
            StageEffects.Flicker(t, altar, 1.5f, .25f, 6, 2);

            // Soot climbing the front and left faces, and a crack running down from the belfry.
            Material soot = VolcanoKit.Mark(VolcanoKit.SootMask(), new Color(.02f, .015f, .015f, .75f));
            Material crack = VolcanoKit.Mark(VolcanoKit.CrackMask(), new Color(.03f, .02f, .02f, .9f));
            Visuals.Mesh("Hollín", MeshKit.Quad(), t, c + new Vector3(-.2f, 2.6f, -1.11f), Quaternion.identity, new Vector3(2.3f, 3.6f, 1), soot, false);
            Visuals.Mesh("Hollín", MeshKit.Quad(), t, c + new Vector3(-1.11f, 2.4f, .1f), Quaternion.Euler(0, 90, 0), new Vector3(2.3f, 3.2f, 1), soot, false);
            Visuals.Mesh("Grieta", MeshKit.Quad(), t, c + new Vector3(.45f, 5.6f, -1.115f), Quaternion.identity, new Vector3(.9f, 2.8f, 1), crack, false);
        }

        private static void Cornice(Decor.Batch batch, Material stone, Material ash, Vector3 at, float size)
        {
            batch.Add(MeshKit.RoundedBox(new Vector3(size, .16f, size), .02f, 2, 1.6f), stone, at + Vector3.up * .08f, Quaternion.identity, Vector3.one);
            batch.Add(MeshKit.RoundedBox(new Vector3(size + .14f, .14f, size + .14f), .025f, 2, 1.6f), stone, at + Vector3.up * .23f, Quaternion.identity, Vector3.one);
            batch.Add(MeshKit.RoundedBox(new Vector3(size + .02f, .1f, size + .02f), .02f, 2, 1.6f), stone, at + Vector3.up * .35f, Quaternion.identity, Vector3.one);
            batch.Add(MeshKit.RoundedBox(new Vector3(size - .1f, .03f, size - .1f), .01f, 1, 1.2f), ash, at + Vector3.up * .41f, Quaternion.identity, Vector3.one, false);
        }

        // Basalt outcrops in the lava: clusters of hexagonal columns whose tops inside the collider are flat and level.
        private void BuildOutcrops(Transform t)
        {
            var batch = new Decor.Batch();
            Material sides = Visuals.Surface(VolcanoKit.Basalt(), Vector2.one, null, 1, 1.3f);
            Material tops = Visuals.Surface(VolcanoKit.Basalt(462, 1.8f, .8f), Vector2.one, null, 1, 1.2f);
            Outcrop(batch, tops, sides, new Vector3(-6.7f, -.35f, -1.1f), new Vector3(2.2f, .9f, 2.4f), 171);
            Outcrop(batch, tops, sides, new Vector3(.4f, -.32f, -5.3f), new Vector3(3, .9f, 1.5f), 172);
            Outcrop(batch, tops, sides, new Vector3(-3.4f, -.4f, 5.3f), new Vector3(2.6f, .9f, 1.7f), 173);
            batch.Build(t, "Basalto");
        }

        private void Outcrop(Decor.Batch batch, Material tops, Material sides, Vector3 center, Vector3 size, int seed)
        {
            float top = center.y + size.y / 2;
            // Inside the collider the column tops are level with it. Outside it only stumps break the lava, below the line
            // where a fall ends the round: steps above the lava between the rocks would look solid but have no collider.
            for (int part = 1; part <= 2; part++)
            {
                var random = new System.Random(seed);
                float Top(Vector2 c, float outside) => outside <= 0 ? top + (R(random) - .5f) * .02f : Lava - .04f - outside * .3f + R(random) * .14f;
                batch.Add(VolcanoKit.Columns($"basalto-{seed}", new Vector2(center.x, center.z), new Vector2(size.x, size.z), .54f, .35f, seed, Top, Lava - .45f, 1.8f, part),
                    part == 1 ? tops : sides, Vector3.zero, Quaternion.identity, Vector3.one);
            }
        }

        // Blocky malpaís: fractured lava blocks heaped where the flow has cooled, as levees along the hot channels and
        // in rising fields toward the volcano.
        private void BuildMalpais(Transform t, LavaField field)
        {
            var near = new Decor.Batch();
            var far = new Decor.Batch();
            Material scoria = Visuals.Surface(VolcanoKit.Scoria(), Vector2.one, null, 1, 1.4f);
            Material rusty = Visuals.Surface(VolcanoKit.Scoria(), Vector2.one, Visuals.Hex("C49A86"), 1, 1.4f);
            var random = new System.Random(181);
            int placed = 0;
            for (float z = -16; z < 95; z += 2.1f)
            {
                for (float x = -75; x < 75; x += 2.1f)
                {
                    float px = x + (R(random) - .5f) * 2, pz = z + (R(random) - .5f) * 2;
                    float r = Mathf.Sqrt(px * px + pz * pz);
                    // Leave the ruins, the outcrops and the facade clear.
                    if (Mathf.Abs(px) < FloorX + 2.2f && Mathf.Abs(pz) < FloorZ + 2.2f)
                        continue;
                    if (px > 4 && px < 9.8f && pz > -.2f && pz < 5.4f)
                        continue;
                    if (px > -7.4f && px < 4.4f && pz > 6.6f && pz < 10.4f)
                        continue;
                    LavaField.Sample s = field.At(px, pz);
                    if (s.Heat > .55f)
                        continue;
                    float levee = Surfaces.Smooth(.25f, .45f, s.Heat) * (1 - Surfaces.Smooth(.45f, .55f, s.Heat));
                    float chance = Mathf.Pow(s.Rubble, 2.6f) * 2.2f + levee * .9f;
                    if (r < 14)
                        chance *= .45f;
                    chance *= Mathf.Clamp(28 / r, .3f, 1) * .8f;
                    if (R(random) > chance)
                        continue;
                    float size = (.6f + R(random) * .9f) * (1 + Mathf.Max(0, r - 10) / 16) * (.6f + s.Rubble * .8f);
                    float y = Lava + s.Height - size * (.18f + R(random) * .14f);
                    if (r < 16)
                        y = Mathf.Min(y, Lava - size * .3f + .15f);
                    (r < 32 ? near : far).Add(VolcanoKit.Chunk(700 + placed % 16), placed % 4 == 0 ? rusty : scoria, new Vector3(px, y, pz),
                        Quaternion.Euler(R(random) * 30 - 15, R(random) * 360, R(random) * 30 - 15), new Vector3(size * (1.1f + R(random) * .5f), size * (.55f + R(random) * .35f), size), r < 32);
                    if (++placed >= 950)
                        break;
                }
                if (placed >= 950)
                    break;
            }
            near.Build(t, "Malpaís");
            far.Build(t, "Malpaís lejano");
            if (Surfaces.Profile)
                Debug.Log($"GANGFIGHT_MALPAIS chunks={placed}");
        }

        // Height and radius of the cone, from its foot to the rim and down into the crater.
        private static readonly Vector2[] ConeProfile =
        {
            new(0, 60), new(5, 52), new(12, 41), new(20, 28), new(28, 17), new(33.6f, 11.5f), new(35.3f, 10.2f), new(34.6f, 8.6f), new(31.5f, 6)
        };

        internal static readonly Vector3 ConeFoot = new(-75, Lava - 3, 250);
        internal const float ConeScale = 2.1f;

        // Where a point of the plan, relative to the arena center, falls on Paricutín's flank: radians around the cone (0 faces
        // the arena, positive to the right as seen from there), height (0 at the foot, 33 at the rim) and radius, the last
        // two in the cone's own units.
        internal static Vector3 OnFlank(float x, float z)
        {
            float dx = (x - ConeFoot.x) / ConeScale, dz = (ConeFoot.z - z) / ConeScale, radius = Mathf.Sqrt(dx * dx + dz * dz), height = 0;
            for (int k = 0; k < 6; k++)
                if (radius <= ConeProfile[k].y && radius >= ConeProfile[k + 1].y)
                    height = Mathf.Lerp(ConeProfile[k].x, ConeProfile[k + 1].x, Mathf.InverseLerp(ConeProfile[k].y, ConeProfile[k + 1].y, radius));
            return new Vector3(Mathf.Atan2(dx, dz), height, radius);
        }

        // The cone of Paricutín on the horizon and a boca at its foot feeding the river that reaches the church.
        private void BuildVolcano(Transform t)
        {
            Material scoria = Visuals.Surface(VolcanoKit.Scoria(), new Vector2(4, 4), Visuals.Hex("8A7A74"), 1, 1.2f);
            var foot = new Vector3(-75, Lava - 3, 250);
            const float scale = 2.1f;
            Mesh cone = MeshKit.Cavern("paricutin", ConeProfile, 72, .05f, 191, 9);
            Visuals.Mesh("Volcán", cone, t, foot, Vector3.one * scale, scoria, false);
            craterTop = foot + Vector3.up * 35.5f * scale;
            float ConeHeight(float radius)
            {
                for (int k = 0; k < ConeProfile.Length - 1; k++)
                    if (radius <= ConeProfile[k].y && radius >= ConeProfile[k + 1].y)
                        return Mathf.Lerp(ConeProfile[k].x, ConeProfile[k + 1].x, Mathf.InverseLerp(ConeProfile[k].y, ConeProfile[k + 1].y, radius));
                return 0;
            }
            craterGlow = Visuals.Glow(CraterColor, 6, null, true);
            Visuals.Mesh("Cráter", MeshKit.Cylinder(32), t, foot + Vector3.up * 34.2f * scale, new Vector3(12.5f, .3f, 12.5f) * scale, craterGlow, false);
            // Lava runs down the flank in a few incandescent tongues.
            Material flow = Visuals.Glow(Visuals.Hex("FF5A12"), 3.2f, Visuals.Hex("2A0A04"));
            var batch = new Decor.Batch();
            for (int i = 0; i < 4; i++)
            {
                float a = -1.05f + i * .62f;
                var path = new Vector3[12];
                for (int k = 0; k < path.Length; k++)
                {
                    float f = k / (path.Length - 1f);
                    float radius = Mathf.Lerp(10.4f, 58, f);
                    float y = ConeHeight(radius) + .35f;
                    float wiggle = Mathf.Sin(f * 5 + i * 2.1f) * .07f;
                    path[k] = foot + new Vector3(Mathf.Sin(a + wiggle) * radius, y, -Mathf.Cos(a + wiggle) * radius) * scale;
                }
                batch.Add(MeshKit.Tube($"rio-lava{i}", path, 1.2f, 6, 2.6f), flow, Vector3.zero, Quaternion.identity, Vector3.one, false);
            }
            batch.Build(t, "Ríos de lava");
            // The ash plume, lit orange from below.
            var plume = new List<Vector4>();
            var random = new System.Random(133);
            for (int i = 0; i < 110; i++)
            {
                float h = (float)random.NextDouble();
                float spread = 7 + h * 40;
                plume.Add(new Vector4(craterTop.x + ((float)random.NextDouble() - .5f) * spread * 1.5f + h * h * 60, craterTop.y + 4 + h * 150,
                    craterTop.z + ((float)random.NextDouble() - .5f) * spread, (12 + h * 34) * 1.3f));
            }
            StageEffects.Puffs(t, "Fumarola", plume, Visuals.Hex("4A3C3E"), Visuals.Hex("161014"), .94f, 10, Visuals.Hex("7A2408"), 2.8f, new Vector3(-.3f, -.2f, 1).normalized, .3f);
            crater = StageEffects.Embers(t, craterTop, new Vector3(16, 1, 16), 30, 16);
            eruption = StageEffects.Burst(t, "Erupción", TextureKit.SoftDot(), true, 4.5f, 1.4f, 40, 1.2f);
            if (eruption)
            {
                var shape = eruption.shape;
                shape.shapeType = ParticleSystemShapeType.Cone;
                shape.angle = 25;
                shape.radius = 6;
            }
            ventLight = StageEffects.Lamp(t, "Brillo del cráter", craterTop + Vector3.up * 8, Visuals.Hex("FF5A14"), 1200, 160);
            // The eruption's glow reaches the ruins from behind the bell tower.
            var glowHost = new GameObject("Resplandor del volcán");
            glowHost.transform.SetParent(t, false);
            glowHost.transform.localPosition = new Vector3(-22, 26, 52);
            glowHost.transform.LookAt(root.TransformPoint(new Vector3(1, 0, 2)));
            glowLight = glowHost.AddComponent<Light>();
            glowLight.type = LightType.Spot;
            glowLight.color = Visuals.Hex("FF6A2A");
            glowLight.intensity = 0;
            glowLight.range = 110;
            glowLight.spotAngle = 30;
            glowLight.innerSpotAngle = 8;
            glowLight.shadows = LightShadows.None;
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
                boltPath[k] = craterTop + new Vector3(30 + ((k % 2) * 2 - 1) * (4 + k * .8f), 120 - k * 12, -8 + k);
            bolt = Visuals.Mesh("Rayo", MeshKit.Tube("rayo", boltPath, .7f, 4, .2f), t, Vector3.zero, Vector3.one, Visuals.Glow(Visuals.Hex("C8D8FF"), 14), false);
            bolt.enabled = false;
            boltLight = StageEffects.Lamp(t, "Relámpago", craterTop + new Vector3(30, 70, -20), Visuals.Hex("B8C8FF"), 0, 260);

            // The boca: a spatter cone at the head of the river, glowing and spitting.
            var boca = new Vector3(-17.5f, Lava - .3f, 31);
            Mesh spatterCone = MeshKit.Cavern("boca", new[]
            {
                new Vector2(0, 7.5f), new Vector2(1.1f, 5.6f), new Vector2(2.4f, 3.6f), new Vector2(3.3f, 2.3f), new Vector2(3.55f, 1.8f), new Vector2(3.2f, 1.35f),
                new Vector2(2.3f, .95f)
            }, 40, .14f, 192, 3);
            Visuals.Mesh("Boca", spatterCone, t, boca, Vector3.one, Visuals.Surface(VolcanoKit.Scoria(), Vector2.one, Visuals.Hex("B08070"), 1, 1.4f), true);
            bocaGlow = Visuals.Glow(BocaColor, 5, Visuals.Hex("3A0E04"), true);
            Visuals.Mesh("Boca encendida", MeshKit.Cylinder(20), t, boca + Vector3.up * 2.4f, new Vector3(2.4f, .15f, 2.4f), bocaGlow, false);
            bocaLight = StageEffects.Lamp(t, "Luz de la boca", boca + Vector3.up * 4.5f, Visuals.Hex("FF6A1E"), 60, 30);
            bocaSpray = StageEffects.Burst(t, "Chorro de la boca", TextureKit.SoftDot(), true, 2.2f, .55f, 12, 1);
            if (bocaSpray)
            {
                var shape = bocaSpray.shape;
                shape.shapeType = ParticleSystemShapeType.Cone;
                shape.angle = 18;
                shape.radius = .8f;
                shape.rotation = new Vector3(-90, 0, 0);
                bocaSpray.transform.localPosition = boca + Vector3.up * 2.4f;
                var main = bocaSpray.main;
                main.startColor = new ParticleSystem.MinMaxGradient(new Color(1, .55f, .15f), new Color(1, .85f, .45f));
                var emission = bocaSpray.emission;
                emission.rateOverTime = 45;
                main.loop = true;
                bocaSpray.Play();
            }
            StageEffects.Smoke(t, boca + Vector3.up * 3, new Color(.26f, .21f, .2f, .5f), 3, 4, 1.6f, 9);
        }

        // Burning rocks, their smoke and spark trails, landing marks and the warning circles with a growing shadow.
        private void BuildBombs(Transform t)
        {
            block = new MaterialPropertyBlock();
            Surface crust = VolcanoKit.Bomb();
            Mesh rock = MeshKit.Rock(141, .35f, 2);
            Material trail = Visuals.Particles(TextureKit.SoftDot(), true);
            for (int i = 0; i < Bombs; i++)
            {
                bombGlow[i] = Visuals.Surface(crust, Vector2.one, null, 1, 1.4f, Color.white * 3, true);
                Transform visual = Smoothing.Follow(bombs[i], arena.VisualRoot, "Piedra volcánica");
                Visuals.Mesh("Piedra", rock, visual, Vector3.zero, Vector3.one * .62f, bombGlow[i]);
                fumes[i] = StageEffects.Smoke(visual, Vector3.zero, new Color(.25f, .2f, .18f, .5f), 9, .45f, .1f, 1.6f);
                trails[i] = Particles(visual, "Estela", trail, 160);
                var main = trails[i].main;
                main.startLifetime = new ParticleSystem.MinMaxCurve(.35f, .8f);
                main.startSpeed = new ParticleSystem.MinMaxCurve(.1f, .6f);
                main.startSize = new ParticleSystem.MinMaxCurve(.04f, .11f);
                main.startColor = new ParticleSystem.MinMaxGradient(new Color(1, .5f, .12f), new Color(1, .8f, .35f));
                main.gravityModifier = .25f;
                var shape = trails[i].shape;
                shape.shapeType = ParticleSystemShapeType.Sphere;
                shape.radius = .22f;
                var emission = trails[i].emission;
                emission.rateOverTime = 0;
                emission.rateOverDistance = 0;
                trails[i].Play();
            }
            Material ring = Visuals.Particles(MarkerTexture(), true, new Color(1, .62f, .18f, 1));
            Material blob = Visuals.Particles(TextureKit.SoftDot(), false, new Color(0, 0, 0, .7f));
            for (int i = 0; i < PerEruption; i++)
            {
                markers[i] = Visuals.Mesh("Aviso", MeshKit.Quad(), t, Vector3.zero, Quaternion.Euler(90, 0, 0), Vector3.one, ring, false);
                markers[i].enabled = false;
                shadows[i] = Visuals.Mesh("Sombra de la piedra", MeshKit.Quad(), t, Vector3.zero, Quaternion.Euler(90, 0, 0), Vector3.one, blob, false);
                shadows[i].enabled = false;
            }
            Material scorch = VolcanoKit.Mark(VolcanoKit.ScorchMask(), new Color(.02f, .015f, .015f, .85f));
            for (int i = 0; i < Bombs; i++)
            {
                scorches[i] = Visuals.Mesh("Quemadura", MeshKit.Quad(), t, Vector3.zero, Quaternion.Euler(90, 0, 0), Vector3.one, scorch, false);
                scorches[i].enabled = false;
                scorchAge[i] = 99;
            }
            sparks = StageEffects.Burst(t, "Chispas", TextureKit.SoftDot(), true, .9f, .09f, 6, .9f);
            dust = StageEffects.Burst(t, "Polvo", TextureKit.Puff(), false, 1.6f, .9f, 1.6f, -.05f);
            splash = StageEffects.Burst(t, "Salpicadura", TextureKit.SoftDot(), true, 1.4f, .16f, 7, 1);
            spatter = StageEffects.Burst(t, "Burbuja", TextureKit.SoftDot(), true, 1.1f, .12f, 4.5f, 1);
        }

        // A target ring with tick marks for where a rock will land.
        private static Texture2D MarkerTexture() => VolcanoKit.Data("vk-marker", 256, false, (u, v) =>
        {
            var p = new Vector2(u - .5f, v - .5f) * 2;
            float r = p.magnitude, angle = Mathf.Atan2(p.y, p.x);
            float outer = Mathf.Exp(-Mathf.Pow((r - .86f) * 22, 2));
            float tick = Mathf.Abs(Mathf.Repeat(angle / (Mathf.PI * 2) * 8, 1) - .5f) < .06f && r > .64f && r < .8f ? 1 : 0;
            float inner = Mathf.Exp(-Mathf.Pow((r - .5f) * 40, 2)) * (Mathf.Repeat(angle / (Mathf.PI * 2) * 16, 1) < .5f ? .8f : 0);
            float fill = (1 - Surfaces.Smooth(.2f, .9f, r)) * .18f;
            return new Color(1, 1, 1, Mathf.Clamp01(outer + tick * .9f + inner + fill));
        });

        private static ParticleSystem Particles(Transform parent, string name, Material material, int max)
        {
            var host = new GameObject(name);
            host.transform.SetParent(parent, false);
            var system = host.AddComponent<ParticleSystem>();
            system.Stop(true, ParticleSystemStopBehavior.StopEmittingAndClear);
            var main = system.main;
            main.loop = true;
            main.maxParticles = max;
            main.simulationSpace = ParticleSystemSimulationSpace.World;
            main.scalingMode = ParticleSystemScalingMode.Hierarchy;
            var renderer = system.GetComponent<ParticleSystemRenderer>();
            renderer.sharedMaterial = material;
            renderer.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            renderer.receiveShadows = false;
            var fade = system.colorOverLifetime;
            fade.enabled = true;
            var gradient = new Gradient();
            gradient.SetKeys(new[] { new GradientColorKey(Color.white, 0), new GradientColorKey(new Color(1, .5f, .3f), 1) },
                new[] { new GradientAlphaKey(1, 0), new GradientAlphaKey(.8f, .5f), new GradientAlphaKey(0, 1) });
            fade.color = gradient;
            return system;
        }

        // Embers over the hot channels, smoke wisps, falling ash and the lava's light around the ruins.
        private void BuildAir(Transform t, LavaField field)
        {
            StageEffects.Embers(t, new Vector3(0, Lava, 2), new Vector3(36, .2f, 30), 26, 1.5f);
            foreach (var (at, size) in new[]
            {
                (new Vector3(-10, Lava, 3), new Vector3(3, .2f, 12)), (new Vector3(11, Lava, -1), new Vector3(3, .2f, 12)),
                (new Vector3(-2, Lava, 7.3f), new Vector3(9, .2f, 1.2f)), (new Vector3(-13, Lava, 18), new Vector3(4, .2f, 12))
            })
                StageEffects.Embers(t, at, size, 14, 2.2f);
            StageEffects.Flakes(t, new Vector3(0, 9, 4), new Vector3(36, 2, 28), new Color(.45f, .43f, .42f, .85f), 70, .45f, .045f);
            StageEffects.Mist(t, new Vector3(0, Lava + .9f, 14), new Vector2(110, 90), Visuals.Hex("4A3430"), .32f, .07f, .025f, 1.6f);
            foreach (Vector3 at in new[] { new Vector3(-9.8f, Lava, 6), new Vector3(10.8f, Lava, -4), new Vector3(-1.5f, Lava, 7.6f), new Vector3(-12, Lava, 15), new Vector3(14, Lava, 10) })
                StageEffects.Smoke(t, at, new Color(.32f, .25f, .23f, .28f), 1.6f, 2.6f, .5f, 8);
            // Lava light from the channels and the pool around the ruins.
            foreach (var at in new[] { new Vector3(-10.4f, Lava + .9f, -3.2f), new Vector3(9.6f, Lava + .9f, -2.5f), new Vector3(-1.5f, Lava + .9f, 6.6f),
                new Vector3(-9.5f, Lava + .9f, 6.5f), new Vector3(4.2f, Lava + .9f, -9.5f) })
            {
                Light glow = StageEffects.Lamp(t, "Brillo de lava", at, Visuals.Hex("FF5A14"), 6, 10);
                StageEffects.Flicker(t, glow, 6, .2f, 1.3f, at.x);
            }
        }

        private void Animate(float time)
        {
            float cycle = Cycle;
            // Only an eruption that Step actually announced rumbles and shows its circles (none once the round is decided).
            bool warning = announced && cycle >= 0 && cycle < Warning + .9f;
            float rumble = warning ? 1 + Mathf.Sin(cycle * 20) * .3f : 0;
            if (lavaMaterial)
                lavaMaterial.SetFloat("_Pulse", 1 + Mathf.Sin(time * .9f) * .06f + rumble * .3f);
            if (craterGlow)
                craterGlow.SetColor("_EmissionColor", CraterColor * (6 + Mathf.PerlinNoise(time * 2, 3) * 3 + rumble * 4));
            if (ventLight)
                ventLight.intensity = 1000 + Mathf.PerlinNoise(time * 1.5f, 7) * 500 + rumble * 900;
            if (glowLight)
                glowLight.intensity = 1600 + Mathf.PerlinNoise(time * .8f, 11) * 900 + rumble * 2600;
            if (bocaGlow)
                bocaGlow.SetColor("_EmissionColor", BocaColor * (4 + Mathf.PerlinNoise(time * 2.3f, 5) * 3));
            if (bocaLight)
                bocaLight.intensity = 45 + Mathf.PerlinNoise(time * 2.1f, 9) * 35;
            if (crater)
            {
                var emission = crater.emission;
                emission.rateOverTime = warning ? 120 : 30;
            }
            if (announced && cycle >= 0 && cycle < Warning && !erupting)
            {
                erupting = true;
                // craterTop is in the stage's frame; particles are emitted in world space.
                StageEffects.Emit(eruption, arena.Center + craterTop, 160, new Color(1, .55f, .2f, 1));
            }
            else if (cycle < 0 || cycle >= Warning)
                erupting = false;
            // Lightning: a short double flash every few seconds.
            float strike = Mathf.Repeat(time, 6.3f);
            bool flash = strike < .08f || strike > .16f && strike < .22f;
            if (bolt)
                bolt.enabled = flash;
            if (boltLight)
                boltLight.intensity = flash ? 2500 : 0;
            // The lightning's flash reaches the ruins as a brief lift of the sky light.
            Light sky = Atmosphere.Sun;
            if (sky)
            {
                if (skyLight <= 0)
                    skyLight = sky.intensity;
                sky.intensity = skyLight * (flash ? 1.3f : 1);
            }
            // Warning circles shrink onto the landing spot while the rock's shadow darkens and tightens under it.
            bool show = announced && cycle >= 0 && cycle < Warning + .2f;
            for (int i = 0; i < PerEruption; i++)
            {
                if (!markers[i])
                    continue;
                markers[i].enabled = show;
                shadows[i].enabled = show;
                if (!show)
                    continue;
                float grow = Mathf.Clamp01(cycle / Warning);
                Transform marker = markers[i].transform;
                marker.position = targets[i] + Vector3.up * .03f;
                marker.localScale = Vector3.one * Mathf.Lerp(2.2f, 1.1f, grow) * (1 + Mathf.Sin(time * 18) * .06f);
                float fall = Mathf.Clamp01((cycle - (Warning - 1.05f)) / 1.05f);
                Transform blob = shadows[i].transform;
                blob.position = targets[i] + Vector3.up * .025f;
                blob.localScale = Vector3.one * Mathf.Lerp(1.6f, .75f, fall);
                block.SetColor("_BaseColor", new Color(0, 0, 0, Mathf.Lerp(.15f, .75f, fall)));
                shadows[i].SetPropertyBlock(block);
            }
            for (int i = 0; i < Bombs; i++)
            {
                if (bombGlow[i])
                    bombGlow[i].SetColor("_EmissionColor", Color.white * (.08f + heat[i] * heat[i] * 4.5f));
                if (fumes[i])
                {
                    var emission = fumes[i].emission;
                    emission.rateOverTime = heat[i] * 12;
                }
                Rigidbody bomb = bombs[i];
                bool active = bomb && bomb.gameObject.activeInHierarchy;
                if (trails[i])
                {
                    // A recycled rock jumps to the sky: first its body, a frame later its visual. A trail emitting over
                    // that distance would draw a line of sparks along the jump, so it stays off both frames and drops
                    // whatever it had.
                    Vector3 at = trails[i].transform.position;
                    bool jumped = (at - trailAt[i]).sqrMagnitude > 4 || active && (bomb.position - at).sqrMagnitude > 4;
                    trailAt[i] = at;
                    if (jumped)
                        trails[i].Clear();
                    var emission = trails[i].emission;
                    emission.rateOverDistance = active && !jumped && heat[i] > .6f ? 16 * heat[i] : 0;
                }
                if (!active)
                {
                    down[i] = false;
                    continue;
                }
                Vector3 p = bomb.position;
                // A hot rock hitting the atrium leaves a scorch mark, sparks and dust.
                if (!down[i] && heat[i] > .7f && lastSeen[i].y - p.y < .02f && p.y < arena.Center.y + .6f && lastSeen[i] != Vector3.zero)
                {
                    down[i] = true;
                    Vector3 local = p - arena.Center;
                    if (Mathf.Abs(local.x) < FloorX - .2f && Mathf.Abs(local.z) < FloorZ - .2f)
                    {
                        Renderer mark = scorches[nextScorch];
                        mark.transform.position = new Vector3(p.x, arena.Center.y + .012f + nextScorch * .002f, p.z);
                        mark.transform.rotation = Quaternion.Euler(90, Random.value * 360, 0);
                        mark.transform.localScale = Vector3.one * (1.3f + Random.value * .5f);
                        mark.enabled = true;
                        scorchAge[nextScorch] = 0;
                        nextScorch = (nextScorch + 1) % Bombs;
                        StageEffects.Emit(sparks, new Vector3(p.x, arena.Center.y + .1f, p.z), 40, new Color(1, .7f, .3f, 1));
                        StageEffects.Emit(dust, new Vector3(p.x, arena.Center.y + .15f, p.z), 6, new Color(.35f, .32f, .3f, .55f));
                    }
                }
                if (p.y > arena.Center.y + 1.5f)
                    down[i] = false;
                lastSeen[i] = p;
            }
            // Scorch marks fade over half a minute.
            float dt = Time.deltaTime;
            for (int i = 0; i < Bombs; i++)
            {
                if (!scorches[i] || !scorches[i].enabled)
                    continue;
                scorchAge[i] += dt;
                block.SetColor("_BaseColor", new Color(.02f, .015f, .015f, .85f * (1 - Surfaces.Smooth(20, 32, scorchAge[i]))));
                scorches[i].SetPropertyBlock(block);
                if (scorchAge[i] > 32)
                    scorches[i].enabled = false;
            }
            // The melt bubbles and spits here and there.
            if (time > nextSpatter && hotSpots.Count > 0 && spatter)
            {
                nextSpatter = time + .4f + Random.value * 1.2f;
                Vector3 at = arena.Center + hotSpots[Random.Range(0, hotSpots.Count)];
                StageEffects.Emit(spatter, at, 10 + Random.Range(0, 14), new Color(1, .6f, .2f, 1));
            }
        }

        // On a joining computer the rocks cool down here instead of in Step.
        internal override void FollowHost(float hostClock, float dt)
        {
            base.FollowHost(hostClock, dt);
            for (int i = 0; i < Bombs; i++)
                heat[i] = Mathf.Max(0, heat[i] - dt / 7);
            // Once an eruption's effects are over, wait for the host's next "retumbo": a decided round has none.
            float cycle = Cycle;
            if (cycle < 0 || cycle >= Warning + .9f)
                announced = false;
        }

        private void OnEvent(ArenaEvent e)
        {
            if (e.Type == "retumbo")
            {
                // The warning shows only for eruptions the host really starts; a joining computer learns it here.
                announced = true;
                // Lava spurts up around the ruins as the volcano rumbles.
                if (fountain)
                    for (int k = 0; k < 3; k++)
                    {
                        float a = Random.value * Mathf.PI * 2, d = 7 + Random.value * 5;
                        var at = arena.Center + new Vector3(Mathf.Cos(a) * d, Lava, Mathf.Sin(a) * d * .8f + 1);
                        StageEffects.Emit(fountain, at, 70, new Color(1, .62f, .22f, 1));
                    }
            }
            else if (e.Type == "objetivo" && e.Slot >= 0 && e.Slot < PerEruption)
                targets[e.Slot] = e.Position;
            else if (e.Type == "lanzamiento" && e.Slot >= 0 && e.Slot < Bombs)
                heat[e.Slot] = 1;
            if (e.Type == "fell" || e.Type == "prop_lost")
            {
                var at = new Vector3(e.Position.x, arena.Center.y + Lava + .1f, e.Position.z);
                if (splash)
                    StageEffects.Emit(splash, at, 60, new Color(1, .6f, .2f, 1));
                if (dust)
                    StageEffects.Emit(dust, at + Vector3.up * .3f, 5, new Color(.3f, .26f, .24f, .5f));
            }
        }
    }
}
