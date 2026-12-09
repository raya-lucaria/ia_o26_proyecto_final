using System.Collections.Generic;
using UnityEngine;

namespace GangFight
{
    // Plaza Roja at ITAM, Río Hondo campus, on a cloudy rainy-season afternoon, modelled on the campus tour and photos
    // of the plaza. A festival stage stands on the wet clay pavers of the upper plaza; behind it the river-stone circle,
    // four wide steps down to the lower plaza and the honey travertine portal with the ITAM letters, between two-storey
    // red buildings. Three-storey red and ochre buildings with grey-framed casements line the sides, with a stone-clad
    // tower on the left, slender ash trees, cypresses, cast-iron lanterns with anniversary banners and green umbrellas.
    // Students crowd around to film the fight and graduates pose at the portal. Falling off the stage onto the plaza is a
    // ring-out; the stage edge can be grabbed and climbed.
    internal sealed class ItamStage : Stage
    {
        private const float Width = 11, Depth = 8, Rise = 2.9f, Plaza = -Rise;
        // The lower plaza in front of the portal, four risers down from the upper plaza.
        private const float Lower = Plaza - .68f;
        // Side walls at ±Wall; the steps begin at StepsZ; the portal face at PortalZ; open toward Pastitos at FarZ.
        private const float Wall = 8, StepsZ = 10, PortalZ = 17, FarZ = -40;
        // The portal's axis, a little left of the plaza's.
        private const float PortalX = -.9f;
        private readonly List<(Transform banner, float phase)> banners = new();
        private readonly List<(Light light, float baseIntensity, float seed)> lanterns = new();

        public override string Id => "itam";
        // Hanging from the stage edge keeps the body above this line; standing on the pavers puts it below.
        public override float KillHeight => -1.95f;
        public override float HalfSize => 5.5f;
        public override Vector3 CameraDirection => new Vector3(.15f, .44f, -1).normalized;
        // The plaza is a narrow street of buildings: the menu camera swings only a little so it never enters a facade.
        public override float OrbitSwing => 11;

        public override Ambience Ambience => new()
        {
            // A cloudy afternoon right after the downpour: soft light, saturated reds and pavers shining like mirrors.
            SkyTop = Visuals.Hex("8E9BB0"), SkyHorizon = Visuals.Hex("E3DFD8"), SkyBottom = Visuals.Hex("6E6A68"),
            SunColor = Visuals.Hex("FFE7CF"), SunDirection = new Vector3(-.52f, .62f, -.58f), SunIntensity = 1.25f, SunSize = .02f,
            ShadowStrength = .62f, HorizonGlow = .55f, Clouds = .96f, CloudColor = Visuals.Hex("EEECE8"), CloudShade = Visuals.Hex("9EA1AC"),
            CloudScale = 1.15f,
            AmbientSky = Visuals.Hex("C2CAD9"), AmbientEquator = Visuals.Hex("B8AFA6"), AmbientGround = Visuals.Hex("6C4C45"),
            AmbientIntensity = 1.12f, Bounce = Visuals.Hex("7A4A3E"),
            FogColor = Visuals.Hex("CDC9C4"), FogDensity = .0068f, Reflections = 1.2f, ProbeOffset = new Vector3(0, .5f, -2),
            Exposure = .22f, Bloom = .32f, BloomThreshold = 1.2f, Saturation = 6, Contrast = 9, Vignette = .2f,
            LensDirt = .08f, Grain = .06f, Fringe = .015f
        };

        public override void Build()
        {
            // The stage is one solid block: its top is the arena and its edges can be grabbed.
            Solid(root, "Templete", new Vector3(0, -Rise / 2, 0), new Vector3(Width, Rise, Depth));
            Podium(new Vector3(-3.4f, .575f, 2.5f));
            Chair(new Vector3(3.3f, .43f, 2.7f), 205);
            Chair(new Vector3(4.1f, .43f, 1.7f), 160);
            Monitor(new Vector3(-2.4f, .2f, -3.1f), 8);
            Monitor(new Vector3(2.4f, .2f, -3.1f), -8);
        }

        // ---------- Throwable props ----------

        // A wooden lectern with a navy front panel carrying the ITAM wordmark, like the ones in the auditoriums.
        private void Podium(Vector3 position)
        {
            Rigidbody body = Prop("Podio", position, new Vector3(.62f, 1.15f, .48f), 9, null, visual: false);
            if (!Visuals.Enabled)
                return;
            Transform look = Smoothing.Follow(body, arena.VisualRoot, "Podio");
            Material wood = Visuals.Surface(Surfaces.Planks(Visuals.Hex("A0603A"), Visuals.Hex("6A3A22"), 3, 21), new Vector2(1, 1), null, .9f);
            Material panel = Visuals.Paint(Visuals.Hex("2B2E4A"), .4f);
            Material letters = Visuals.Paint(Visuals.Hex("F2F2F0"), .5f);
            Visuals.Mesh("Pedestal", MeshKit.RoundedBox(new Vector3(.5f, .9f, .36f), .02f), look, new Vector3(0, -.1f, 0), Vector3.one, panel);
            Visuals.Mesh("Atril", MeshKit.RoundedBox(new Vector3(.66f, .16f, .5f), .02f), look, new Vector3(0, .46f, -.02f),
                Quaternion.Euler(-10, 0, 0), Vector3.one, wood);
            Visuals.Mesh("Base", MeshKit.RoundedBox(new Vector3(.6f, .08f, .46f), .02f), look, new Vector3(0, -.54f, 0), Vector3.one, wood);
            var batch = new Decor.Batch();
            ItamKit.Letters(batch, letters, new Vector3(-ItamKit.LettersWidth(.1f) / 2, -.05f, -.19f), .1f, .012f);
            batch.Build(look, "Logotipo");
            Visuals.Mesh("Micrófono", MeshKit.Tube("microfono", new[] { new Vector3(0, .52f, .05f), new Vector3(0, .7f, .02f), new Vector3(0, .76f, -.1f) },
                .008f, 6), look, Vector3.zero, Vector3.one, Visuals.Paint(ItamKit.Iron, .5f, .6f));
            Visuals.Mesh("Cápsula", MeshKit.Sphere(10, 8), look, new Vector3(0, .76f, -.12f), new Vector3(.035f, .035f, .05f), Visuals.Paint(ItamKit.Iron, .4f, .7f));
        }

        private void Chair(Vector3 position, float yaw)
        {
            Rigidbody body = Prop("Silla", position, new Vector3(.46f, .86f, .46f), 2.5f, null, rotation: Quaternion.Euler(0, yaw, 0), visual: false);
            if (!Visuals.Enabled)
                return;
            Transform look = Smoothing.Follow(body, arena.VisualRoot, "Silla");
            var batch = new Decor.Batch();
            Decor.PlasticChair(batch, Visuals.Paint(Visuals.Hex("C8262A"), .55f), new Vector3(0, -.43f, 0), 0);
            batch.Build(look, "Silla");
        }

        private void Monitor(Vector3 position, float yaw)
        {
            Rigidbody body = Prop("Monitor", position, new Vector3(.72f, .4f, .5f), 7, null, rotation: Quaternion.Euler(0, yaw, 0), visual: false);
            if (!Visuals.Enabled)
                return;
            Transform look = Smoothing.Follow(body, arena.VisualRoot, "Monitor");
            Material black = Visuals.Paint(Visuals.Hex("1B1B1E"), .3f);
            Material grille = Visuals.Surface(Surfaces.PaintedMetal(Visuals.Hex("2A2A2E"), 51, .2f, 0, 30), new Vector2(3, 2));
            Visuals.Mesh("Caja", MeshKit.RoundedBox(new Vector3(.72f, .4f, .5f), .04f), look, Vector3.zero, Vector3.one, black);
            Visuals.Mesh("Rejilla", MeshKit.RoundedBox(new Vector3(.64f, .32f, .02f), .01f), look, new Vector3(0, .02f, .24f), Quaternion.Euler(-28, 0, 0),
                Vector3.one, grille);
        }

        public override void Step(float dt)
        {
            base.Step(dt);
            Animate();
        }

        internal override void FollowHost(float hostClock, float dt)
        {
            base.FollowHost(hostClock, dt);
            Animate();
        }

        // Banners sway and the lanterns flicker with the stage clock.
        private void Animate()
        {
            foreach (var (banner, phase) in banners)
                if (banner)
                    banner.localRotation = Quaternion.Euler(Mathf.Sin(clock * 1.3f + phase) * 4 + Mathf.Sin(clock * 3.1f + phase * 2) * 1.5f, 0, 0);
            foreach (var (light, baseIntensity, seed) in lanterns)
                if (light)
                    light.intensity = baseIntensity * (.94f + .06f * Mathf.PerlinNoise(clock * 2.3f, seed));
        }

        // ---------- Scenery ----------

        public override void BuildScenery()
        {
            Transform t = Group("Plaza Roja");
            var batch = new Decor.Batch();
            BuildGround(t, batch);
            BuildStage(t, batch);
            BuildPortal(t, batch);
            BuildFacades(t, batch);
            BuildGreenery(t, batch);
            BuildFurniture(t, batch);
            BuildPeople(t);
            batch.Build(t, "Plaza");
            StageEffects.Flock(t, new Vector3(-1, 13, 4), 8, 2.5f, 7, Visuals.Hex("5A5C64"), 31, .45f);
        }

        private void BuildGround(Transform t, Decor.Batch batch)
        {
            Material pavers = Visuals.Surface(ItamKit.WetPavers(), new Vector2(1, 1), null, 1, 1.1f);
            // Upper plaza up to the steps, and the lower plaza in front of the portal.
            float upperLength = StepsZ - FarZ + 4;
            Visuals.Mesh("Adoquín", MeshKit.RoundedBox(new Vector3(Wall * 2 + 1, .3f, upperLength), .01f, 1, 4.8f), t,
                new Vector3(0, Plaza - .15f, StepsZ - upperLength / 2), Vector3.one, pavers);
            float lowerStart = StepsZ + 1.26f;
            Visuals.Mesh("Adoquín bajo", MeshKit.RoundedBox(new Vector3(Wall * 2 + 1, .3f, PortalZ + 4 - lowerStart), .01f, 1, 4.8f), t,
                new Vector3(0, Lower - .15f, (lowerStart + PortalZ + 4) / 2), Vector3.one, pavers);
            // Four wide risers of grey stone across the whole plaza, and the cast iron grate of the trench drain at their foot.
            Material concrete = Visuals.Surface(Surfaces.Concrete(Visuals.Hex("A9A49C"), 6, .4f, .25f, 2), new Vector2(1, 1), null, 1.1f);
            for (int step = 0; step < 3; step++)
            {
                float top = Plaza - .17f * (step + 1), bottom = Lower - .3f;
                Box(t, "Escalón", new Vector3(0, (top + bottom) / 2, StepsZ + .21f + step * .42f), new Vector3(Wall * 2, top - bottom, .42f), concrete, .02f, null, 2);
            }
            Material grate = Visuals.Surface(ItamKit.Grate(), Vector2.one, null, 1);
            Visuals.Mesh("Rejilla", MeshKit.RoundedBox(new Vector3(Wall * 2, .02f, .22f), .004f, 1, .5f), t, new Vector3(0, Lower - .006f, lowerStart + .13f),
                Vector3.one, grate);
            // The circle of river stones in the upper plaza, on the portal's axis and about four metres across, edged by
            // a thin band of cantera where it meets the pavers.
            Material cobbles = Visuals.Surface(ItamKit.Cobbles(), new Vector2(1, 1), null, 1, 1.4f);
            Material edging = Visuals.Surface(ItamKit.Cantera(), Vector2.one, Visuals.Hex("A8A49C"), .9f);
            Vector3 oval = new(PortalX, Plaza + .004f, 6.65f);
            const float radius = 2.1f, rim = .96f;
            Mesh inner = MeshKit.Sheet("ovalo-itam", 64, 8, (a, r) =>
            {
                float angle = a * Mathf.PI * 2;
                return new Vector3(Mathf.Cos(angle) * radius * r * rim, 0, Mathf.Sin(angle) * radius * r * rim);
            }, (a, r) =>
            {
                float angle = a * Mathf.PI * 2;
                return new Vector2(Mathf.Cos(angle) * radius * r * rim / 1.6f, Mathf.Sin(angle) * radius * r * rim / 1.6f);
            }, true);
            Visuals.Mesh("Círculo", inner, t, oval, Vector3.one, cobbles);
            Mesh ring = MeshKit.Sheet("anillo-itam", 64, 1, (a, r) =>
            {
                float angle = a * Mathf.PI * 2, k = Mathf.Lerp(rim, 1, r);
                return new Vector3(Mathf.Cos(angle) * radius * k, .002f, Mathf.Sin(angle) * radius * k);
            }, (a, r) => new Vector2(a * 26, r * .1f), true);
            Visuals.Mesh("Cenefa", ring, t, oval, Vector3.one, edging);
        }

        private void BuildStage(Transform t, Decor.Batch batch)
        {
            Material deck = Visuals.Surface(ItamKit.StageDeck(), new Vector2(1, 1));
            Material skirt = Visuals.Surface(ItamKit.Skirt(), new Vector2(1, 1));
            Material aluminum = Visuals.Surface(Surfaces.Steel(Visuals.Hex("B9BCC0"), 33, .25f), new Vector2(1, 1), null, .9f);
            Material black = Visuals.Paint(Visuals.Hex("1A1A1D"), .32f);
            Visuals.Mesh("Piso del templete", MeshKit.RoundedBox(new Vector3(Width, .06f, Depth), .01f, 1, 4.88f), t, new Vector3(0, -.03f, 0), Vector3.one, deck);
            // Aluminum nosing around the deck: the edge fighters grab.
            Box(t, "Canto", new Vector3(0, -.05f, -Depth / 2 - .015f), new Vector3(Width + .06f, .1f, .05f), aluminum, .01f, null, 0, true, 2);
            Box(t, "Canto", new Vector3(0, -.05f, Depth / 2 + .015f), new Vector3(Width + .06f, .1f, .05f), aluminum, .01f, null, 0, true, 2);
            Box(t, "Canto", new Vector3(-Width / 2 - .015f, -.05f, 0), new Vector3(.05f, .1f, Depth), aluminum, .01f, null, 0, true, 2);
            Box(t, "Canto", new Vector3(Width / 2 + .015f, -.05f, 0), new Vector3(.05f, .1f, Depth), aluminum, .01f, null, 0, true, 2);
            // Pleated green skirt down to the pavers with the anniversary banner.
            float skirtHeight = Rise - .1f;
            Box(t, "Faldón", new Vector3(0, -.1f - skirtHeight / 2, -Depth / 2 + .005f), new Vector3(Width - .02f, skirtHeight, .03f), skirt, .005f, null, 1.2f);
            Box(t, "Faldón", new Vector3(0, -.1f - skirtHeight / 2, Depth / 2 - .005f), new Vector3(Width - .02f, skirtHeight, .03f), skirt, .005f, null, 1.2f);
            Box(t, "Faldón", new Vector3(-Width / 2 + .005f, -.1f - skirtHeight / 2, 0), new Vector3(.03f, skirtHeight, Depth - .02f), skirt, .005f, null, 1.2f);
            Box(t, "Faldón", new Vector3(Width / 2 - .005f, -.1f - skirtHeight / 2, 0), new Vector3(.03f, skirtHeight, Depth - .02f), skirt, .005f, null, 1.2f);
            Texture2D title = ItamKit.WordmarkStrip(Visuals.Hex("F4F2EC"), ItamKit.Green, 1, "80 AÑOS");
            float bannerWidth = 5.2f, bannerHeight = bannerWidth * title.height / title.width;
            Visuals.Mesh("Manta", MeshKit.Quad(), t, new Vector3(0, -.95f, -Depth / 2 - .02f), Quaternion.identity, new Vector3(bannerWidth, bannerHeight, 1),
                Visuals.Textured(title, Color.white, .3f));

            // Stairs up the left side of the stage.
            for (int s = 0; s < 7; s++)
                Box(t, "Peldaño", new Vector3(-Width / 2 - 1.76f + s * .27f, Plaza + .41f * (s + 1) - .03f, 2), new Vector3(.3f, .06f, 1.2f), aluminum, .01f, null, 0, true, 2);
            for (int side = -1; side <= 1; side += 2)
                batch.Add(MeshKit.Tube($"pasamanos-{side}", new[]
                {
                    new Vector3(-Width / 2 - 1.98f, Plaza, 2 + side * .62f), new Vector3(-Width / 2 - 1.98f, Plaza + 1, 2 + side * .62f),
                    new Vector3(-Width / 2 - .1f, 1, 2 + side * .62f)
                }, .025f, 6), aluminum, Vector3.zero, Quaternion.identity, Vector3.one);

            // Speaker stacks at the front corners and two lighting towers at the sides.
            Material grille = Visuals.Surface(Surfaces.PaintedMetal(Visuals.Hex("2A2A2E"), 52, .15f, 0, 40), new Vector2(2, 2));
            for (int side = -1; side <= 1; side += 2)
            {
                for (int k = 0; k < 3; k++)
                {
                    Vector3 box = new(side * 6.4f, Plaza + .36f + k * .72f, -3.4f);
                    Quaternion aim = Quaternion.Euler(0, -side * 12, 0);
                    batch.Add(MeshKit.RoundedBox(new Vector3(.9f, .7f, .6f), .03f), black, box, aim, Vector3.one);
                    batch.Add(MeshKit.RoundedBox(new Vector3(.8f, .6f, .02f), .01f), grille, box + aim * new Vector3(0, 0, -.3f), aim, Vector3.one);
                }
                Vector3 foot = new(side * 6.85f, Plaza, -.2f);
                Truss(batch, aluminum, foot, 7.3f);
                batch.Add(MeshKit.RoundedBox(new Vector3(.35f, .35f, 2.2f), .02f), aluminum, foot + new Vector3(0, 7.3f, .2f), Quaternion.identity, Vector3.one);
                for (int k = 0; k < 3; k++)
                {
                    Vector3 can = foot + new Vector3(-side * .05f, 7.0f, -.6f + k * .8f);
                    Quaternion aimCan = Quaternion.LookRotation(new Vector3(0, .8f, 0) - can) * Quaternion.Euler(90, 0, 0);
                    batch.Add(MeshKit.Cylinder(14, true, 1.1f), black, can, aimCan, new Vector3(.26f, .38f, .26f));
                    batch.Add(MeshKit.Cylinder(14), Visuals.Glow(Visuals.Hex("FFE6C2"), 5), can + aimCan * Vector3.up * .2f, aimCan,
                        new Vector3(.22f, .02f, .22f), false);
                }
                Vector3 lamp = foot + new Vector3(-side * .2f, 6.9f, .2f);
                Light(t, "Reflector", lamp, Visuals.Hex("FFE8CC"), 4.5f, 20, LightType.Spot, new Vector3(0, 1, -.2f) - lamp, 64);
            }
        }

        // A square aluminum truss tower with zigzag bracing.
        private static void Truss(Decor.Batch batch, Material metal, Vector3 foot, float height)
        {
            const float half = .15f;
            Mesh chord = MeshKit.Cylinder(8);
            for (int i = 0; i < 4; i++)
            {
                var corner = new Vector3(i % 2 == 0 ? -half : half, 0, i < 2 ? -half : half);
                batch.Add(chord, metal, foot + corner + Vector3.up * height / 2, Quaternion.identity, new Vector3(.045f, height, .045f));
            }
            int bays = Mathf.RoundToInt(height / .3f);
            for (int b = 0; b < bays; b++)
            {
                float y0 = b * height / bays, y1 = (b + 1) * height / bays;
                for (int face = 0; face < 4; face++)
                {
                    Quaternion r = Quaternion.Euler(0, face * 90, 0);
                    Vector3 a = foot + r * new Vector3(-half, y0, -half), c = foot + r * new Vector3(half, y1, -half);
                    if (b % 2 == 1)
                        (a, c) = (foot + r * new Vector3(half, y0, -half), foot + r * new Vector3(-half, y1, -half));
                    Vector3 d = c - a;
                    batch.Add(MeshKit.Cylinder(6), metal, (a + c) / 2, Quaternion.FromToRotation(Vector3.up, d), new Vector3(.02f, d.magnitude, .02f));
                }
            }
        }

        // The portal, "el mural": a block of golden travertine a little taller than its red neighbours, faced in big honed
        // slabs on fine joints above a pale cantera plinth. A central volume projects 30 cm over the entrance under a
        // dark red metal coping; in it a recessed panel carries the ITAM letters in brushed aluminum, all four the same
        // height. Through the glass of the entrance, the lit hall: a white transom band, downlights, a cream column and
        // the shop counter. Measured on the campus tour and photos: 7.2 m wide and 9.6 m tall; the central volume 4.34 m
        // wide and 8.65 m tall; the entrance 4 by 3.25 m; the panel 2.46 by 2.28 m with letters 0.65 m tall, a little
        // below its middle. The portal stands left of the plaza's axis, so the red building on its right is the wider one.
        private void BuildPortal(Transform t, Decor.Batch batch)
        {
            Material travertine = Visuals.Surface(ItamKit.TravertineStone(), Vector2.one, null, 1, 1.3f);
            Material cantera = Visuals.Surface(ItamKit.Cantera(), Vector2.one, Visuals.Hex("C9C5BC"));
            Material joint = Visuals.Paint(Visuals.Hex("3B3127"), .1f);
            Material coping = Visuals.Surface(Surfaces.PaintedMetal(Visuals.Hex("6A2420"), 73, .12f, .05f), Vector2.one, null, .9f);
            Material aluminum = Visuals.Surface(ItamKit.Brushed(), Vector2.one);
            var random = new System.Random(1946);
            float px = PortalX, y0 = Lower, z = PortalZ;
            const float half = 3.6f, middle = 2.17f, door = 2f, top = 9.6f, crown = 8.65f, step = .3f, glassZ = .45f;
            const float socle = 1.07f, lintel = 3.25f, panelBottom = 5.1f, panelTop = 7.38f, panelHalf = 1.23f, recess = .15f;
            const float slab = .05f, gap = .008f;

            Vector2 Patch(float metres) => new((float)random.NextDouble() * 4 / metres, (float)random.NextDouble() * 4 / metres);
            // A slab facing the plaza (-Z): spans across the portal axis and up from the lower plaza, its face at depth zFace.
            void Face(Material material, float xa, float xb, float ya, float yb, float zFace, float metres = 4) =>
                batch.Add(ItamKit.Slab(new Vector3(xb - xa - gap, yb - ya - gap, slab), Patch(metres), metres), material,
                    new Vector3(px + (xa + xb) / 2, y0 + (ya + yb) / 2, zFace + slab / 2), Quaternion.identity, Vector3.one);
            // A slab facing +X (side 1) or -X (side -1) with its face at x, spanning za..zb in depth.
            void Side(Material material, float x, int side, float za, float zb, float ya, float yb, float metres = 4) =>
                batch.Add(ItamKit.Slab(new Vector3(zb - za - gap, yb - ya - gap, slab), Patch(metres), metres), material,
                    new Vector3(px + x - side * slab / 2, y0 + (ya + yb) / 2, (za + zb) / 2), Quaternion.Euler(0, side > 0 ? -90 : 90, 0), Vector3.one);
            // A slab facing up (side 1) or down (side -1) with its face at height y.
            void Flat(Material material, float xa, float xb, float y, int side, float za, float zb, float metres = 4) =>
                batch.Add(ItamKit.Slab(new Vector3(xb - xa - gap, zb - za - gap, slab), Patch(metres), metres), material,
                    new Vector3(px + (xa + xb) / 2, y0 + y - side * slab / 2, (za + zb) / 2), Quaternion.Euler(side > 0 ? 90 : -90, 0, 0), Vector3.one);
            void Core(float xa, float xb, float ya, float yb, float za, float zb) =>
                batch.Add(MeshKit.RoundedBox(new Vector3(xb - xa, yb - ya, zb - za), .01f, 1), joint,
                    new Vector3(px + (xa + xb) / 2, y0 + (ya + yb) / 2, (za + zb) / 2), Quaternion.identity, Vector3.one, false);

            // Dark masonry behind the cladding, so the joints read; the hall stays hollow.
            Core(-half, half, 3.5f, top, z + step + slab, z + 3.4f);
            Core(-half, -2.45f, 0, 3.5f, z + step + slab, z + 3.4f);
            Core(2.45f, half, 0, 3.5f, z + step + slab, z + 3.4f);
            Core(-middle + slab, middle - slab, lintel + slab, crown, z + recess + slab, z + step + slab);
            Core(-middle + slab, -door - slab, 0, lintel, z + slab, z + glassZ);
            Core(door + slab, middle - slab, 0, lintel, z + slab, z + glassZ);
            for (int side = -1; side <= 1; side += 2)
            {
                float outer = side * half, inner = side * middle;
                float xa = Mathf.Min(outer, inner), xb = Mathf.Max(outer, inner);
                // Piers: the plinth, then four courses up to the top.
                Face(cantera, xa, xb, 0, socle, z + step - .02f, 2);
                Face(travertine, xa, xb, socle, lintel, z + step);
                Face(travertine, xa, xb, lintel, panelBottom, z + step);
                Face(travertine, xa, xb, panelBottom, panelTop, z + step);
                Face(travertine, xa, xb, panelTop, top, z + step);
                // The central volume's flanks, the narrow jambs beside the entrance and its reveals.
                float ya = 0;
                foreach (float yb in new[] { socle, lintel, panelBottom, panelTop, crown })
                {
                    Side(ya < socle ? cantera : travertine, inner, side, z + slab, z + step + slab, ya, yb, ya < socle ? 2 : 4);
                    ya = yb;
                }
                float jambA = Mathf.Min(side * door, inner), jambB = Mathf.Max(side * door, inner);
                Face(cantera, jambA, jambB, 0, socle, z - .015f, 2);
                Face(travertine, jambA, jambB, socle, lintel, z);
                Side(cantera, side * door, -side, z + slab, z + glassZ, 0, socle, 2);
                Side(travertine, side * door, -side, z + slab, z + glassZ, socle, lintel);
            }
            // The central volume: a course over the entrance, the panel course and the course under the coping.
            foreach (var (ya, yb) in new[] { (lintel, panelBottom), (panelTop, crown) })
            {
                Face(travertine, -middle, -panelHalf, ya, yb, z);
                Face(travertine, -panelHalf, panelHalf, ya, yb, z);
                Face(travertine, panelHalf, middle, ya, yb, z);
            }
            Face(travertine, -middle, -panelHalf, panelBottom, panelTop, z);
            Face(travertine, panelHalf, middle, panelBottom, panelTop, z);
            Flat(travertine, -door, door, lintel, -1, z + slab, z + glassZ);
            // The recessed panel and its reveals.
            Face(travertine, -panelHalf, panelHalf, panelBottom, panelTop, z + recess);
            Flat(travertine, -panelHalf, panelHalf, panelTop, -1, z + slab, z + recess);
            Flat(travertine, -panelHalf, panelHalf, panelBottom, 1, z + slab, z + recess);
            Side(travertine, -panelHalf, 1, z + slab, z + recess, panelBottom, panelTop);
            Side(travertine, panelHalf, -1, z + slab, z + recess, panelBottom, panelTop);
            // Above the coping, the main block rises another storey-height in three slabs.
            Face(travertine, -middle, -panelHalf, crown, top, z + step);
            Face(travertine, -panelHalf, panelHalf, crown, top, z + step);
            Face(travertine, panelHalf, middle, crown, top, z + step);
            batch.Add(MeshKit.RoundedBox(new Vector3(middle * 2 + .07f, .2f, step + slab + .035f), .006f, 2), coping,
                new Vector3(px, y0 + crown + .1f, z + (step + slab - .035f) / 2), Quaternion.identity, Vector3.one);
            batch.Add(MeshKit.RoundedBox(new Vector3(half * 2 + .06f, .08f, 3.45f), .01f, 2), cantera,
                new Vector3(px, y0 + top + .04f, z + step + 1.7f), Quaternion.identity, Vector3.one);
            // Threshold of the entrance.
            batch.Add(MeshKit.RoundedBox(new Vector3(door * 2, .05f, glassZ + .3f), .008f, 2, 2), cantera,
                new Vector3(px, y0 + .025f, z + (glassZ - .3f) / 2), Quaternion.identity, Vector3.one);

            // The letters, 65 cm tall and 4.5 cm deep, standing on the back of the panel.
            const float letterHeight = .65f, letterDepth = .045f;
            ItamKit.Letters(batch, aluminum, new Vector3(px - ItamKit.LettersWidth(letterHeight) / 2, y0 + 6.18f - letterHeight / 2, z + recess - letterDepth),
                letterHeight, letterDepth);

            BuildHall(t, batch, new Vector3(px, y0, z + glassZ), door, lintel);
        }

        // Behind the portal glass: a dark bronze storefront with a white transom band and doors, and the warm hall of the
        // shop with a cream column, downlights in a dark ceiling, the counter and lit shelves.
        private void BuildHall(Transform t, Decor.Batch batch, Vector3 glass, float halfWidth, float height)
        {
            Material frame = Visuals.Paint(Visuals.Hex("2A2B2D"), .55f, .5f);
            Material band = Visuals.Paint(Visuals.Hex("EDEBE5"), .4f);
            Material pane = Visuals.Glass(new Color(.55f, .6f, .62f, .2f), .96f);
            Material floor = Visuals.Paint(Visuals.Hex("CFC5B2"), .7f);
            Material wall = Visuals.Paint(Visuals.Hex("E6DCCB"), .3f);
            Material ceiling = Visuals.Paint(Visuals.Hex("2C2B2A"), .3f);
            Material downlight = Visuals.Glow(Visuals.Hex("FFE2B8"), 3.2f);
            Material counter = Visuals.Paint(Visuals.Hex("3A2C22"), .45f);
            Texture2D shelves = ItamKit.ShopWindow();
            Material display = Visuals.Textured(shelves, Visuals.Hex("3A3028"), .5f, 0, null, shelves, Color.white * 1.1f);
            const float depth = 4.2f, wide = 2.45f, high = 3.5f;
            Vector3 P(float x, float y, float z) => glass + new Vector3(x, y, z);
            // The storefront: jambs, sill, head, mullions, the transom band and the doors' push bars.
            batch.Add(MeshKit.RoundedBox(new Vector3(.08f, height, .1f), .01f), frame, P(-halfWidth + .04f, height / 2, 0), Quaternion.identity, Vector3.one);
            batch.Add(MeshKit.RoundedBox(new Vector3(.08f, height, .1f), .01f), frame, P(halfWidth - .04f, height / 2, 0), Quaternion.identity, Vector3.one);
            batch.Add(MeshKit.RoundedBox(new Vector3(halfWidth * 2, .08f, .1f), .01f), frame, P(0, height - .04f, 0), Quaternion.identity, Vector3.one);
            batch.Add(MeshKit.RoundedBox(new Vector3(halfWidth * 2, .05f, .1f), .01f), frame, P(0, .025f, 0), Quaternion.identity, Vector3.one);
            foreach (float x in new[] { -1.0f, 0, 1.0f })
                batch.Add(MeshKit.RoundedBox(new Vector3(.06f, height, .09f), .01f), frame, P(x, height / 2, 0), Quaternion.identity, Vector3.one);
            batch.Add(MeshKit.RoundedBox(new Vector3(halfWidth * 2 - .1f, .28f, .14f), .01f), band, P(0, 2.54f, -.01f), Quaternion.identity, Vector3.one);
            foreach (float x in new[] { -.12f, .12f })
                batch.Add(MeshKit.RoundedBox(new Vector3(.03f, .8f, .04f), .012f), Visuals.Paint(Visuals.Hex("B8B9BB"), .7f, .9f), P(x, 1.05f, -.07f),
                    Quaternion.identity, Vector3.one);
            Visuals.Mesh("Cristal", MeshKit.Quad(), t, P(0, height / 2, .01f), Quaternion.identity, new Vector3(halfWidth * 2 - .1f, height - .1f, 1), pane, false);
            // The hall.
            batch.Add(MeshKit.RoundedBox(new Vector3(wide * 2, .1f, depth), .01f, 1, 2), floor, P(0, -.05f, depth / 2), Quaternion.identity, Vector3.one, false);
            batch.Add(MeshKit.RoundedBox(new Vector3(wide * 2, .1f, depth), .01f, 1), ceiling, P(0, high + .05f, depth / 2), Quaternion.identity, Vector3.one, false);
            batch.Add(MeshKit.RoundedBox(new Vector3(.1f, high, depth), .01f, 1), wall, P(-wide - .05f, high / 2, depth / 2), Quaternion.identity, Vector3.one, false);
            batch.Add(MeshKit.RoundedBox(new Vector3(.1f, high, depth), .01f, 1), wall, P(wide + .05f, high / 2, depth / 2), Quaternion.identity, Vector3.one, false);
            Visuals.Mesh("Anaqueles", MeshKit.Quad(), t, P(0, high / 2, depth), Quaternion.identity, new Vector3(wide * 2, high, 1), display, false);
            for (int i = 0; i < 3; i++)
                for (int j = 0; j < 3; j++)
                    batch.Add(MeshKit.Cylinder(16), downlight, P(-1.5f + i * 1.5f, high - .005f, .7f + j * 1.25f), Quaternion.identity,
                        new Vector3(.16f, .01f, .16f), false);
            batch.Add(MeshKit.Cylinder(24), wall, P(-1.45f, high / 2, .75f), Quaternion.identity, new Vector3(.36f, high, .36f));
            batch.Add(MeshKit.RoundedBox(new Vector3(2.6f, 1.02f, .62f), .02f), counter, P(.4f, .51f, depth - 1.3f), Quaternion.identity, Vector3.one);
            batch.Add(MeshKit.RoundedBox(new Vector3(2.7f, .04f, .7f), .01f), band, P(.4f, 1.04f, depth - 1.3f), Quaternion.identity, Vector3.one);
            Light(t, "Vestíbulo", P(0, high - .4f, 1.6f), Visuals.Hex("FFD9A6"), 2.2f, 6);
        }

        private void BuildFacades(Transform t, Decor.Batch batch)
        {
            Material red = Visuals.Surface(ItamKit.Stucco(), new Vector2(1, 1), ItamKit.Red);
            Material ochre = Visuals.Surface(ItamKit.Stucco(), new Vector2(1, 1), ItamKit.Ochre);
            Material stone = Visuals.Surface(Surfaces.Concrete(ItamKit.Cream, 12, .35f, .15f, 2), new Vector2(1, 1));
            Material surround = Visuals.Surface(Surfaces.Concrete(Visuals.Hex("BDB7AB"), 13, .3f, .1f, 1.5f), new Vector2(1, 1));
            Material frame = Visuals.Paint(Visuals.Hex("F2F1EC"), .5f);
            Material glass = Visuals.Paint(Visuals.Hex("56606A"), .94f, .3f);
            Material curtain = Visuals.Paint(Visuals.Hex("E9C9C4"), .3f);
            Material lit = Visuals.Glow(Visuals.Hex("FFD9A8"), .42f, Visuals.Hex("3A322A"));
            Material graphite = Visuals.Paint(Visuals.Hex("3C3F42"), .5f, .35f);
            Material pipe = Visuals.Paint(Visuals.Hex("EDEBE6"), .45f);
            Material conduit = Visuals.Paint(Visuals.Hex("8A2B2A"), .35f);
            Material cantera = Visuals.Surface(ItamKit.Cantera(), Vector2.one, Visuals.Hex("C9C5BC"));
            Material sky = Visuals.Paint(Visuals.Hex("7D8894"), .95f, .3f);
            Texture2D shelves = ItamKit.ShopWindow();
            Material interior = Visuals.Textured(shelves, Visuals.Hex("4A4038"), .9f, 0, null, shelves, Color.white * .75f);
            var random = new System.Random(77);

            // A block of red or ochre stucco on a pale cantera plinth: storefronts between cream pilasters (white frames,
            // some lit from inside) or plain wall with a window, floors of casements in thick grey surrounds above, a
            // cornice over the ground floor and another at the roofline, and white downspouts. shops picks which bays
            // have a storefront; frames and columns set the casements (white, or graphite with four lights across).
            void Building(Vector3 start, Vector3 along, float length, Material wall, int bays, int floors, float baseY, float windowWidth, float windowHeight,
                float ground = 4.2f, float floor = 3.4f, float parapet = .9f, Material frames = null, int columns = 1, string shops = null)
            {
                Vector3 inward = Vector3.Cross(Vector3.up, along).normalized;
                Quaternion facing = Quaternion.LookRotation(inward);
                float roof = ground + floor * floors + parapet;
                Vector3 middle = start + along * length / 2;
                Vector3 Span(float thickness, float height) => new(Mathf.Abs(along.x) * length + Mathf.Abs(inward.x) * thickness, height,
                    Mathf.Abs(along.z) * length + Mathf.Abs(inward.z) * thickness);
                Box(t, "Muro", middle + Vector3.up * (baseY + roof / 2) - inward * .3f, Span(.6f, roof), wall, .02f, null, 3);
                batch.Add(MeshKit.RoundedBox(Span(.07f, .5f), .01f, 1, 2), cantera, middle + Vector3.up * (baseY + .25f) + inward * .03f, Quaternion.identity, Vector3.one);
                float bay = length / bays;
                for (int i = 0; i <= bays; i++)
                    batch.Add(MeshKit.RoundedBox(new Vector3(.5f, ground, .26f), .02f, 2, 1), stone, start + along * (bay * i) + Vector3.up * (baseY + ground / 2) + inward * .13f,
                        facing, Vector3.one);
                for (int i = 0; i < bays; i++)
                {
                    Vector3 at = start + along * (bay * (i + .5f));
                    char kind = shops == null ? 's' : shops[i % shops.Length];
                    if (kind == 's')
                    {
                        // Storefront on a low sill: glass in white frames with a transom, some lit from inside.
                        float high = ground - .95f, width = bay - .5f;
                        Material shopGlass = random.NextDouble() < .5 ? interior : glass;
                        batch.Add(MeshKit.RoundedBox(new Vector3(width, high, .03f), .005f, 1), shopGlass,
                            at + Vector3.up * (baseY + .5f + high / 2) + inward * .012f, facing, Vector3.one, false);
                        foreach (float k in new[] { -.5f, 0, .5f })
                            batch.Add(MeshKit.RoundedBox(new Vector3(.07f, high, .08f), .01f), frame, at + along * (k * (width - .07f)) + Vector3.up * (baseY + .5f + high / 2) + inward * .04f,
                                facing, Vector3.one);
                        foreach (float y in new[] { .5f + .035f, .5f + high - .7f, .5f + high - .035f })
                            batch.Add(MeshKit.RoundedBox(new Vector3(width, .07f, .08f), .01f), frame, at + Vector3.up * (baseY + y) + inward * .04f,
                                facing, Vector3.one);
                    }
                    else if (kind == 'w')
                    {
                        // A plain bay: a window in the same grey surround as the floors above.
                        double roll = random.NextDouble();
                        ItamKit.Window(batch, surround, frames ?? frame, roll < .3 ? lit : glass, at + Vector3.up * (baseY + 2.1f), facing, windowWidth, windowHeight,
                            columns);
                    }
                    for (int f = 0; f < floors; f++)
                    {
                        float y = baseY + ground + floor * f + floor * .5f;
                        double roll = random.NextDouble();
                        ItamKit.Window(batch, surround, frames ?? frame, roll < .2 ? lit : roll < .34 ? curtain : roll < .6 ? sky : glass, at + Vector3.up * y, facing,
                            windowWidth, windowHeight, columns);
                    }
                }
                Box(t, "Cornisa", middle + Vector3.up * (baseY + ground + .05f) + inward * .12f, Span(.26f, .28f), surround, .03f, null, 2);
                Box(t, "Cornisa", middle + Vector3.up * (baseY + roof - .55f) + inward * .16f, Span(.34f, .36f), surround, .03f, null, 2);
                Box(t, "Pretil", middle + Vector3.up * (baseY + roof - .2f) + inward * .05f, Span(.12f, .42f), wall, .02f, null, 3);
                for (int i = 1; i < bays; i += 3)
                {
                    Vector3 spot = start + along * (bay * i) + inward * .12f;
                    batch.Add(MeshKit.Cylinder(8), pipe, spot + Vector3.up * (baseY + ground + (roof - ground) / 2), Quaternion.identity,
                        new Vector3(.1f, roof - ground - .7f, .1f));
                }
            }

            // Left side (facing +X): red toward Pastitos, the ochre block, then red down to the portal.
            Building(new Vector3(-Wall, 0, FarZ), Vector3.forward, 26, red, 8, 2, Plaza, 1.2f, 1.65f, shops: "swws");
            Building(new Vector3(-Wall, 0, -14), Vector3.forward, 15, ochre, 5, 2, Plaza, 1.2f, 1.65f, shops: "wsw");
            Building(new Vector3(-Wall, 0, 6.4f), Vector3.forward, 11.6f, red, 4, 2, Lower, 1.2f, 1.65f, shops: "ss");
            // Right side (facing -X): red by the portal, a yellow block, red again.
            Building(new Vector3(Wall, 0, PortalZ + 1), Vector3.back, 16, red, 5, 2, Lower, 1.2f, 1.65f, shops: "sws");
            Building(new Vector3(Wall, 0, 2), Vector3.back, 12, ochre, 4, 2, Plaza, 1.2f, 1.65f, shops: "ws");
            Building(new Vector3(Wall, 0, -10), Vector3.back, 30, red, 9, 2, Plaza, 1.2f, 1.65f, shops: "sww");
            // The two-storey red buildings either side of the portal, a little lower than it: a tall ground floor of
            // storefronts, then square casements in thick grey surrounds with graphite frames, four lights by three.
            float leftEnd = PortalX - 3.6f, rightStart = PortalX + 3.6f;
            Building(new Vector3(-Wall, 0, PortalZ + .55f), Vector3.right, leftEnd + Wall, red, 1, 1, Lower, 1.3f, 1.3f, 4.6f, 3.9f, .4f, graphite, 2, "s");
            Building(new Vector3(rightStart, 0, PortalZ + .55f), Vector3.right, Wall - rightStart, red, 2, 1, Lower, 1.3f, 1.3f, 4.6f, 3.9f, .4f, graphite, 2, "sp");
            // Red-painted conduit on the right-hand building, as in the tour: up from the ground floor and along under the windows.
            float cx = rightStart + (Wall - rightStart) * .62f, cz = PortalZ + .5f;
            batch.Add(MeshKit.Cylinder(8), conduit, new Vector3(cx, Lower + 3.9f, cz), Quaternion.identity, new Vector3(.05f, 2.2f, .05f));
            batch.Add(MeshKit.Cylinder(8), conduit, new Vector3((cx + Wall) / 2, Lower + 5.0f, cz), Quaternion.Euler(0, 0, 90), new Vector3(.05f, Wall - cx, .05f));

            // The stone-clad tower on the left, stepping back as it rises: honed travertine slabs on dark joints.
            Material travertine = Visuals.Surface(ItamKit.TravertineStone(), Vector2.one, null, 1, 1.3f);
            Material joint = Visuals.Paint(Visuals.Hex("3B3127"), .1f);
            var slabs = new System.Random(1985);
            void Clad(Vector3 corner, Vector3 right, float width, float height, float slabWidth)
            {
                Vector3 outward = Vector3.Cross(Vector3.up, right).normalized;
                Quaternion turn = Quaternion.LookRotation(-outward);
                int columns = Mathf.Max(1, Mathf.RoundToInt(width / slabWidth)), courses = Mathf.Max(1, Mathf.RoundToInt(height / 1.03f));
                float w = width / columns, h = height / courses;
                for (int i = 0; i < columns; i++)
                    for (int j = 0; j < courses; j++)
                    {
                        Vector2 patch = new((float)slabs.NextDouble(), (float)slabs.NextDouble());
                        batch.Add(ItamKit.Slab(new Vector3(w - .008f, h - .008f, .05f), patch, 4), travertine,
                            corner + right * (w * (i + .5f)) + Vector3.up * (h * (j + .5f)) - outward * .025f, turn, Vector3.one);
                    }
            }
            void Tower(Vector3 min, Vector3 max)
            {
                batch.Add(MeshKit.RoundedBox(max - min - new Vector3(.1f, 0, .1f), .01f, 1), joint, (min + max) / 2, Quaternion.identity, Vector3.one);
                Clad(new Vector3(min.x, min.y, min.z), Vector3.right, max.x - min.x, max.y - min.y, 1.35f);
                Clad(new Vector3(max.x, min.y, min.z), Vector3.forward, max.z - min.z, max.y - min.y, 1.35f);
                Clad(new Vector3(max.x, min.y, max.z), Vector3.left, max.x - min.x, max.y - min.y, 1.35f);
            }
            Tower(new Vector3(-Wall, Plaza, 1.0f), new Vector3(-Wall + 2.7f, Plaza + 12.4f, 6.4f));
            Tower(new Vector3(-Wall, Plaza + 12.4f, 1.7f), new Vector3(-Wall + 2.0f, Plaza + 14.4f, 6.1f));
            for (int floor = 0; floor < 3; floor++)
                Box(t, "Ventana angosta", new Vector3(-Wall + 2.72f, Plaza + 5.2f + floor * 3.4f, 3.7f), new Vector3(.04f, 1.7f, .5f), glass, .01f);
        }

        private void BuildGreenery(Transform t, Decor.Batch batch)
        {
            Material bark = Visuals.Surface(Surfaces.Bark(Visuals.Hex("6E665C"), 41), new Vector2(1, 3));
            // Fresno leaves as they look on the plaza: a soft olive green, lighter where the sky shows through.
            Material ash = Visuals.Foliage(Surfaces.Leaves(Visuals.Hex("3B4E2B"), Visuals.Hex("9CAB5C"), 64), Color.white);
            Material cypress = Visuals.Foliage(Surfaces.Leaves(Visuals.Hex("16301E"), Visuals.Hex("3E6436"), 65), Color.white);
            Material hedge = Visuals.Foliage(Surfaces.Leaves(Visuals.Hex("22401F"), Visuals.Hex("5E8A3C"), 66), Color.white);
            Material concrete = Visuals.Surface(Surfaces.Concrete(Visuals.Hex("C9BFA8"), 14, .4f, .15f, 1.5f), new Vector2(1, 1));
            Material coping = Visuals.Surface(Surfaces.Concrete(ItamKit.Cream, 15, .3f, .1f, 1.2f), new Vector2(1, 1));
            Material soil = Visuals.Surface(Surfaces.Ground(Visuals.Hex("3A2A20"), Visuals.Hex("3E5A2A"), 31, .5f, .3f), new Vector2(1, 1));
            int seed = 0;
            // Slender ash trees in front of the portal, as in every photo of the plaza, and rows toward Pastitos.
            var trees = new List<(Vector3 foot, float height)>
            {
                (new Vector3(PortalX - 2.0f, Lower, 14.3f), 14.5f), (new Vector3(-5.7f, Lower, 13.3f), 13), (new Vector3(PortalX + 2.5f, Lower, 13.9f), 14),
                (new Vector3(-6.6f, Plaza, -20.2f), 13), (new Vector3(6.6f, Plaza, -20.8f), 12.5f), (new Vector3(-6.6f, Plaza, -28.5f), 13.5f),
                (new Vector3(6.6f, Plaza, -29f), 13), (new Vector3(-6.6f, Plaza, -36.5f), 12.5f), (new Vector3(6.6f, Plaza, -37f), 13.5f)
            };
            foreach (var (foot, height) in trees)
            {
                ItamKit.Planter(batch, concrete, coping, soil, hedge, foot, new Vector2(1.3f, 1.3f), 300 + seed, .4f);
                ItamKit.Ash(batch, bark, ash, foot + Vector3.up * .4f, height, 610 + seed);
                seed++;
            }
            // Italian cypresses on the right.
            ItamKit.Planter(batch, concrete, coping, soil, hedge, new Vector3(7.05f, Plaza, 5.7f), new Vector2(1.5f, 3.6f), 400, .35f);
            foreach (float z in new[] { 4.6f, 6.8f })
                Decor.Tree(batch, bark, cypress, new Vector3(7.05f, Plaza + .4f, z), 11 + seed++ % 2, Decor.TreeKind.Columnar, 720 + seed);
            // Low planters with hedges at both ends of the steps, and a lawn by the portal.
            foreach (int side in new[] { -1, 1 })
                ItamKit.Planter(batch, concrete, coping, soil, hedge, new Vector3(side * 6.9f, Plaza, 8.9f), new Vector2(2.2f, 2.1f), 450 + side, .45f);
            ItamKit.Planter(batch, concrete, coping, soil, hedge, new Vector3(-5.6f, Lower, 16.0f), new Vector2(3.2f, 1.6f), 500, .2f);
        }

        private void BuildFurniture(Transform t, Decor.Batch batch)
        {
            Material iron = Visuals.Surface(Surfaces.PaintedMetal(ItamKit.Iron, 61, .25f, .15f), new Vector2(1, 2), null, .9f);
            Material lantern = Visuals.Glow(Visuals.Hex("FFE2BC"), .4f, Visuals.Hex("9EA19F"));
            Material[] bannerSet =
            {
                Visuals.Textured(ItamKit.Banner("25", "MAESTRÍA", "ADMINISTRACIÓN"), Color.white, .22f),
                Visuals.Textured(ItamKit.Banner("45", "MATEMÁTICAS", "APLICADAS"), Color.white, .22f),
                Visuals.Textured(ItamKit.Banner("25", "MAESTRÍA", "POLÍTICAS PÚBLICAS"), Color.white, .22f),
                Visuals.Textured(ItamKit.Banner("80", "ITAM", "1946 2026"), Color.white, .22f)
            };
            var lamps = new List<(Vector3 foot, float yaw, bool light)>
            {
                (new Vector3(PortalX - 2.7f, Lower, 14.9f), 0, true), (new Vector3(PortalX + 2.7f, Lower, 14.9f), 180, true),
                (new Vector3(-5.6f, Lower, 12.3f), 0, false), (new Vector3(4.8f, Lower, 12.3f), 180, false),
                (new Vector3(-4.4f, Plaza, 8.6f), 0, true), (new Vector3(4.4f, Plaza, 8.6f), 180, true),
                (new Vector3(-4.6f, Plaza, -6.6f), 0, false), (new Vector3(4.6f, Plaza, -6.6f), 180, false),
                (new Vector3(-4.6f, Plaza, -14.6f), 0, false), (new Vector3(4.6f, Plaza, -14.6f), 180, false),
                (new Vector3(-4.6f, Plaza, -22.6f), 0, false), (new Vector3(4.6f, Plaza, -22.6f), 180, false)
            };
            for (int i = 0; i < lamps.Count; i++)
            {
                var (foot, yaw, on) = lamps[i];
                ItamKit.Lamppost(batch, iron, lantern, bannerSet[i % bannerSet.Length], foot, yaw, out Vector3 glow, out Transform banner, t);
                banners.Add((banner, i * 1.7f));
                if (on && Visuals.Enabled)
                {
                    var host = new GameObject("Farol");
                    host.transform.SetParent(t, false);
                    host.transform.localPosition = glow;
                    var light = host.AddComponent<Light>();
                    light.type = LightType.Point;
                    light.color = Visuals.Hex("FFC48A");
                    light.intensity = 1.4f;
                    light.range = 6;
                    light.shadows = LightShadows.None;
                    lanterns.Add((light, light.intensity, i * 3.1f));
                }
            }
            // Green market umbrellas with red chairs, and recycling bins.
            // Octagonal market umbrellas in teal green, as on the plaza: plain cloth, a slightly darker hem.
            Material canopy = Visuals.Foliage(Texture2D.whiteTexture, Visuals.Hex("2C6A62"), .05f);
            Material valance = Visuals.Foliage(Texture2D.whiteTexture, Visuals.Hex("245A53"), .05f);
            Material pole = Visuals.Paint(Visuals.Hex("D8D6D0"), .5f, .3f);
            Material table = Visuals.Paint(Visuals.Hex("1D1D20"), .45f, .4f);
            Material plastic = Visuals.Paint(Visuals.Hex("C8262A"), .55f);
            int seed = 0;
            foreach (var (x, y, z) in new[] { (-6.3f, Plaza, -7.4f), (6.3f, Plaza, -8.0f), (-6.2f, Plaza, -16.2f), (6.2f, Plaza, -16.8f), (6.1f, Lower, 15.0f) })
                ItamKit.UmbrellaTable(batch, canopy, valance, pole, table, plastic, new Vector3(x, y, z), seed * 37, 3 + seed % 2, 800 + seed++);
            Material binBlack = Visuals.Paint(Visuals.Hex("3A3A3E"), .4f, .2f);
            Material binBlue = Visuals.Paint(Visuals.Hex("1E5BA8"), .45f);
            Material binGreen = Visuals.Paint(Visuals.Hex("2E7D46"), .45f);
            foreach (var (x, y, z) in new[] { (-5.4f, Plaza, -10.6f), (4.2f, Plaza, -10.9f), (3.3f, Lower, 16.6f) })
            {
                batch.Add(MeshKit.Cylinder(16, true, 1.08f), binBlack, new Vector3(x, y + .5f, z), Quaternion.identity, new Vector3(.5f, 1, .5f));
                batch.Add(MeshKit.RoundedBox(new Vector3(.5f, .95f, .5f), .05f), binBlue, new Vector3(x + .62f, y + .475f, z), Quaternion.identity, Vector3.one);
                batch.Add(MeshKit.RoundedBox(new Vector3(.5f, .95f, .5f), .05f), binGreen, new Vector3(x + 1.18f, y + .475f, z), Quaternion.identity, Vector3.one);
            }
        }

        private void BuildPeople(Transform t)
        {
            var parts = new List<MeshKit.Part>();
            var random = new System.Random(2026);
            // A crowd in front of the stage, many filming the fight, a few cheering.
            for (int i = 0; i < 30; i++)
            {
                float x = Mathf.Lerp(-4.1f, 4.1f, (float)random.NextDouble());
                float z = -4.8f - (float)random.NextDouble() * 5.4f;
                var feet = new Vector3(x, Plaza, z);
                Vector3 toward = new Vector3(-x * .6f, 0, -z).normalized + new Vector3((float)random.NextDouble() - .5f, 0, 0) * .3f;
                double roll = random.NextDouble();
                ItamKit.Student(parts, random, feet, toward, roll < .32 ? 1 : roll < .52 ? 2 : 0);
            }
            // Onlookers squeezed between the stage and the buildings.
            foreach (var (x, z) in new[] { (7.3f, -1.9f), (7.35f, 1.4f), (7.3f, 2.6f), (-7.35f, -2.0f) })
            {
                var feet = new Vector3(x, Plaza, z);
                ItamKit.Student(parts, random, feet, (new Vector3(0, Plaza, 0) - feet).normalized, random.NextDouble() < .35 ? 1 : 0);
            }
            // Graduates in gowns and green stoles posing at the portal, and a friend taking the photo.
            for (int i = 0; i < 5; i++)
                ItamKit.Student(parts, random, new Vector3(PortalX - 1.9f + i * .95f, Lower, 15.7f + (i % 2) * .3f), Vector3.back, 3);
            ItamKit.Student(parts, random, new Vector3(PortalX + .3f, Lower, 12.4f), Vector3.forward, 1);
            if (!Visuals.Enabled)
                return;
            Material people = Visuals.Palette(Surfaces.Palette(ItamKit.StudentColors, "itam-estudiantes"), .35f);
            Visuals.Mesh("Estudiantes", MeshKit.Combine(parts, "Estudiantes"), t, Vector3.zero, Vector3.one, people);
        }
    }
}
