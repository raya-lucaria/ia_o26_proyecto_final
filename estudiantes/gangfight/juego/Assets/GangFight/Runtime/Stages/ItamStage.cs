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
            // Four wide concrete risers across the whole plaza.
            Material concrete = Visuals.Surface(Surfaces.Concrete(Visuals.Hex("B3ADA3"), 6, .4f, .25f, 2), new Vector2(1, 1), null, 1.1f);
            for (int step = 0; step < 3; step++)
            {
                float top = Plaza - .17f * (step + 1), bottom = Lower - .3f;
                Box(t, "Escalón", new Vector3(0, (top + bottom) / 2, StepsZ + .21f + step * .42f), new Vector3(Wall * 2, top - bottom, .42f), concrete, .02f, null, 2);
            }
            // The river-stone circle in the upper plaza, ringed by a granite band.
            Material cobbles = Visuals.Surface(ItamKit.Cobbles(), new Vector2(1, 1), null, 1, 1.2f);
            Material granite = Visuals.Surface(Surfaces.Concrete(Visuals.Hex("8E8B85"), 9, .3f, .2f, 2), new Vector2(1, 1), null, .9f);
            Vector3 oval = new(0, Plaza + .004f, 6.65f);
            const float radius = 2.4f;
            Mesh inner = MeshKit.Sheet("ovalo-itam", 64, 8, (a, r) =>
            {
                float angle = a * Mathf.PI * 2;
                return new Vector3(Mathf.Cos(angle) * radius * r * .9f, 0, Mathf.Sin(angle) * radius * r * .9f);
            }, (a, r) =>
            {
                float angle = a * Mathf.PI * 2;
                return new Vector2(Mathf.Cos(angle) * radius * r * .9f / 1.6f, Mathf.Sin(angle) * radius * r * .9f / 1.6f);
            }, true);
            Visuals.Mesh("Círculo", inner, t, oval, Vector3.one, cobbles);
            Mesh ring = MeshKit.Sheet("anillo-itam", 64, 1, (a, r) =>
            {
                float angle = a * Mathf.PI * 2, k = Mathf.Lerp(.9f, 1, r);
                return new Vector3(Mathf.Cos(angle) * radius * k, .002f, Mathf.Sin(angle) * radius * k);
            }, (a, r) => new Vector2(a * 20, r), true);
            Visuals.Mesh("Cenefa", ring, t, oval, Vector3.one, granite);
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

        // The travertine portal: a block one storey taller than its neighbours, a central volume that projects over the
        // glass entrance and a recessed square panel with the ITAM letters in grey aluminum.
        private void BuildPortal(Transform t, Decor.Batch batch)
        {
            Material travertine = Visuals.Surface(ItamKit.Travertine(), new Vector2(1, 1), null, 1, 1.1f);
            Material recess = Visuals.Surface(ItamKit.Travertine(), new Vector2(1, 1), Visuals.Hex("D2C4A8"), .9f, 1.1f);
            // The letters read as pale grey stone on the gold travertine.
            Material aluminum = Visuals.Surface(Surfaces.Concrete(Visuals.Hex("D3D2CD"), 17, .15f, 0, 1), new Vector2(1, 1), null, .8f);
            Material frames = Visuals.Paint(Visuals.Hex("3A3C40"), .5f, .6f);
            Material jamb = Visuals.Surface(Surfaces.Concrete(ItamKit.Cream, 16, .2f, .05f, 1.5f), new Vector2(1, 1));
            Texture2D interior = ItamKit.ShopWindow();
            Material shop = Visuals.Textured(interior, Visuals.Hex("2E2822"), .92f, 0, null, interior, Color.white * .9f);
            float y0 = Lower, top = Lower + 9.6f, lintel = Lower + 3.4f;
            const float half = 3.2f, center = 1.95f, door = 1.7f, back = PortalZ + .3f;
            float tall = top - y0;
            // Main block: piers either side of the entrance and the mass behind.
            Box(t, "Pórtico", new Vector3(-(half + door) / 2, y0 + tall / 2, back + 1.5f), new Vector3(half - door, tall, 3), travertine, .02f, null, 3.6f, true, 1);
            Box(t, "Pórtico", new Vector3((half + door) / 2, y0 + tall / 2, back + 1.5f), new Vector3(half - door, tall, 3), travertine, .02f, null, 3.6f, true, 1);
            Box(t, "Pórtico", new Vector3(0, (lintel + top) / 2, back + 1.8f), new Vector3(door * 2, top - lintel, 2.4f), travertine, .02f, null, 3.6f, true, 1);
            Box(t, "Remate", new Vector3(0, top + .05f, back + 1.5f), new Vector3(half * 2 + .1f, .1f, 3.1f), recess, .02f, null, 3.6f, true, 1);
            // The central volume over the entrance, with a square recess for the letters.
            float panelBottom = Lower + 5.0f, panelTop = Lower + 7.0f, panelHalf = 1.4f;
            Box(t, "Volumen", new Vector3(0, (lintel + top) / 2, back - .07f), new Vector3(center * 2, top - lintel, .14f), recess, .01f, null, 3.6f, true, 1);
            Box(t, "Marco", new Vector3(-(center + panelHalf) / 2, (lintel + top) / 2, PortalZ + .08f), new Vector3(center - panelHalf, top - lintel, .16f),
                travertine, .01f, null, 3.6f, true, 1);
            Box(t, "Marco", new Vector3((center + panelHalf) / 2, (lintel + top) / 2, PortalZ + .08f), new Vector3(center - panelHalf, top - lintel, .16f),
                travertine, .01f, null, 3.6f, true, 1);
            Box(t, "Marco", new Vector3(0, (lintel + panelBottom) / 2, PortalZ + .08f), new Vector3(panelHalf * 2, panelBottom - lintel, .16f),
                travertine, .01f, null, 3.6f, true, 1);
            Box(t, "Marco", new Vector3(0, (panelTop + top) / 2, PortalZ + .08f), new Vector3(panelHalf * 2, top - panelTop, .16f),
                travertine, .01f, null, 3.6f, true, 1);
            const float letterHeight = .7f;
            float letters = ItamKit.LettersWidth(letterHeight);
            ItamKit.Letters(batch, aluminum, new Vector3(-letters / 2, (panelBottom + panelTop) / 2 - letterHeight / 2 - .03f, back - .14f - .07f), letterHeight, .07f);
            // The glass entrance: cream jambs, a transom, doors and the warm hall beyond.
            Box(t, "Vidriera", new Vector3(0, y0 + 1.7f, back + .6f), new Vector3(door * 2, 3.4f, .04f), shop, .005f, null, 0, false, 1);
            Box(t, "Jamba", new Vector3(-door - .06f, y0 + 1.7f, back + .25f), new Vector3(.12f, 3.4f, .7f), jamb, .01f, null, 0, true, 1);
            Box(t, "Jamba", new Vector3(door + .06f, y0 + 1.7f, back + .25f), new Vector3(.12f, 3.4f, .7f), jamb, .01f, null, 0, true, 1);
            Box(t, "Dintel", new Vector3(0, lintel - .06f, back + .25f), new Vector3(door * 2 + .24f, .12f, .7f), jamb, .01f, null, 0, true, 1);
            foreach (float x in new[] { -door + .04f, -1.1f, 0, 1.1f, door - .04f })
                batch.Add(MeshKit.RoundedBox(new Vector3(.07f, 3.4f, .08f), .01f), frames, new Vector3(x, y0 + 1.7f, back + .56f), Quaternion.identity, Vector3.one);
            batch.Add(MeshKit.RoundedBox(new Vector3(door * 2, .14f, .08f), .01f), frames, new Vector3(0, y0 + 2.62f, back + .56f), Quaternion.identity, Vector3.one);
            batch.Add(MeshKit.RoundedBox(new Vector3(door * 2, .06f, .08f), .01f), frames, new Vector3(0, y0 + .03f, back + .56f), Quaternion.identity, Vector3.one);
        }

        private void BuildFacades(Transform t, Decor.Batch batch)
        {
            Material red = Visuals.Surface(ItamKit.Stucco(), new Vector2(1, 1), ItamKit.Red);
            Material ochre = Visuals.Surface(ItamKit.Stucco(), new Vector2(1, 1), ItamKit.Ochre);
            Material stone = Visuals.Surface(Surfaces.Concrete(ItamKit.Cream, 12, .35f, .15f, 2), new Vector2(1, 1));
            Material surround = Visuals.Surface(Surfaces.Concrete(Visuals.Hex("BDB7AB"), 13, .3f, .1f, 1.5f), new Vector2(1, 1));
            Material frame = Visuals.Paint(Visuals.Hex("F2F1EC"), .5f);
            Material glass = Visuals.Paint(Visuals.Hex("3C4652"), .92f, .25f);
            Material curtain = Visuals.Paint(Visuals.Hex("E9C9C4"), .3f);
            Material lit = Visuals.Glow(Visuals.Hex("FFD9A8"), .42f, Visuals.Hex("3A322A"));
            Material dark = Visuals.Paint(Visuals.Hex("2B2E33"), .5f, .5f);
            Material pipe = Visuals.Paint(Visuals.Hex("EDEBE6"), .45f);
            var random = new System.Random(77);

            // A block of red or ochre stucco: a glazed ground floor between cream pilasters, floors of grey-framed
            // casements above, a cornice over the ground floor and another at the roofline, and white downspouts.
            void Building(Vector3 start, Vector3 along, float length, Material wall, int bays, int floors, float baseY, float windowWidth, float windowHeight)
            {
                Vector3 inward = Vector3.Cross(Vector3.up, along).normalized;
                Quaternion facing = Quaternion.LookRotation(inward);
                const float ground = 4.2f, floor = 3.4f;
                float roof = ground + floor * floors + .9f;
                Vector3 middle = start + along * length / 2;
                Vector3 Span(float thickness, float height) => new(Mathf.Abs(along.x) * length + Mathf.Abs(inward.x) * thickness, height,
                    Mathf.Abs(along.z) * length + Mathf.Abs(inward.z) * thickness);
                Box(t, "Muro", middle + Vector3.up * (baseY + roof / 2) - inward * .3f, Span(.6f, roof), wall, .02f, null, 3);
                float bay = length / bays;
                for (int i = 0; i <= bays; i++)
                    batch.Add(MeshKit.RoundedBox(new Vector3(.5f, ground, .26f), .02f, 2, 1), stone, start + along * (bay * i) + Vector3.up * (baseY + ground / 2) + inward * .13f,
                        facing, Vector3.one);
                for (int i = 0; i < bays; i++)
                {
                    Vector3 at = start + along * (bay * (i + .5f));
                    // Storefront: glass with a transom bar and a middle mullion, some lit from inside.
                    Material shopGlass = random.NextDouble() < .35 ? lit : glass;
                    batch.Add(MeshKit.RoundedBox(new Vector3(bay - .5f, ground - .7f, .03f), .005f, 1), shopGlass,
                        at + Vector3.up * (baseY + (ground - .7f) / 2) + inward * .012f, facing, Vector3.one, false);
                    batch.Add(MeshKit.RoundedBox(new Vector3(.06f, ground - .7f, .07f), .01f), dark, at + Vector3.up * (baseY + (ground - .7f) / 2) + inward * .04f,
                        facing, Vector3.one);
                    batch.Add(MeshKit.RoundedBox(new Vector3(bay - .5f, .07f, .07f), .01f), dark, at + Vector3.up * (baseY + ground - 1.45f) + inward * .04f,
                        facing, Vector3.one);
                    for (int f = 0; f < floors; f++)
                    {
                        float y = baseY + ground + floor * f + floor * .5f;
                        double roll = random.NextDouble();
                        ItamKit.Window(batch, surround, frame, roll < .22 ? lit : roll < .38 ? curtain : glass, at + Vector3.up * y, facing, windowWidth, windowHeight);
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
            Building(new Vector3(-Wall, 0, FarZ), Vector3.forward, 26, red, 8, 2, Plaza, 1.2f, 1.65f);
            Building(new Vector3(-Wall, 0, -14), Vector3.forward, 15, ochre, 5, 2, Plaza, 1.2f, 1.65f);
            Building(new Vector3(-Wall, 0, 6.4f), Vector3.forward, 11.6f, red, 4, 2, Lower, 1.2f, 1.65f);
            // Right side (facing -X): red by the portal, a yellow block, red again.
            Building(new Vector3(Wall, 0, PortalZ + 1), Vector3.back, 16, red, 5, 2, Lower, 1.2f, 1.65f);
            Building(new Vector3(Wall, 0, 2), Vector3.back, 12, ochre, 4, 2, Plaza, 1.2f, 1.65f);
            Building(new Vector3(Wall, 0, -10), Vector3.back, 30, red, 9, 2, Plaza, 1.2f, 1.65f);
            // Two-storey red buildings either side of the portal, with square casements.
            Building(new Vector3(-Wall, 0, PortalZ + 1), Vector3.right, Wall - 3.2f, red, 2, 1, Lower, 1.25f, 1.3f);
            Building(new Vector3(3.2f, 0, PortalZ + 1), Vector3.right, Wall - 3.2f, red, 2, 1, Lower, 1.25f, 1.3f);

            // The stone-clad tower on the left, stepping back as it rises.
            Material travertine = Visuals.Surface(ItamKit.Travertine(), new Vector2(1, 1), null, 1, 1.1f);
            Box(t, "Torre", new Vector3(-Wall + 1.35f, Plaza + 6.2f, 3.7f), new Vector3(2.7f, 12.4f, 5.4f), travertine, .02f, null, 3.6f, true, 1);
            Box(t, "Torre", new Vector3(-Wall + 1.0f, Plaza + 13.4f, 3.9f), new Vector3(2, 2, 4.4f), travertine, .02f, null, 3.6f, true, 1);
            for (int floor = 0; floor < 3; floor++)
                Box(t, "Ventana angosta", new Vector3(-Wall + 2.72f, Plaza + 5.2f + floor * 3.4f, 3.7f), new Vector3(.04f, 1.7f, .5f), glass, .01f);
        }

        private void BuildGreenery(Transform t, Decor.Batch batch)
        {
            Material bark = Visuals.Surface(Surfaces.Bark(Visuals.Hex("6E665C"), 41), new Vector2(1, 3));
            Material ash = Visuals.Foliage(Surfaces.Leaves(Visuals.Hex("2E4A26"), Visuals.Hex("86A84E"), 64), Color.white);
            Material cypress = Visuals.Foliage(Surfaces.Leaves(Visuals.Hex("16301E"), Visuals.Hex("3E6436"), 65), Color.white);
            Material hedge = Visuals.Foliage(Surfaces.Leaves(Visuals.Hex("22401F"), Visuals.Hex("5E8A3C"), 66), Color.white);
            Material concrete = Visuals.Surface(Surfaces.Concrete(Visuals.Hex("C9BFA8"), 14, .4f, .15f, 1.5f), new Vector2(1, 1));
            Material coping = Visuals.Surface(Surfaces.Concrete(ItamKit.Cream, 15, .3f, .1f, 1.2f), new Vector2(1, 1));
            Material soil = Visuals.Surface(Surfaces.Ground(Visuals.Hex("3A2A20"), Visuals.Hex("3E5A2A"), 31, .5f, .3f), new Vector2(1, 1));
            int seed = 0;
            // Slender ash trees in front of the portal, as in every photo of the plaza, and rows toward Pastitos.
            var trees = new List<(Vector3 foot, float height)>
            {
                (new Vector3(-2.9f, Lower, 14.4f), 14.5f), (new Vector3(-5.3f, Lower, 13.4f), 13), (new Vector3(2.7f, Lower, 13.9f), 14),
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
            Material lantern = Visuals.Glow(Visuals.Hex("FFE0B8"), 1.9f, Visuals.Hex("C9C2B4"));
            Material[] bannerSet =
            {
                Visuals.Textured(ItamKit.Banner("25", "MAESTRÍA", "ADMINISTRACIÓN"), Color.white, .22f),
                Visuals.Textured(ItamKit.Banner("45", "MATEMÁTICAS", "APLICADAS"), Color.white, .22f),
                Visuals.Textured(ItamKit.Banner("25", "MAESTRÍA", "POLÍTICAS PÚBLICAS"), Color.white, .22f),
                Visuals.Textured(ItamKit.Banner("80", "ITAM", "1946 2026"), Color.white, .22f)
            };
            var lamps = new List<(Vector3 foot, float yaw, bool light)>
            {
                (new Vector3(-2.3f, Lower, 16.1f), 0, true), (new Vector3(2.3f, Lower, 16.1f), 180, true),
                (new Vector3(-5.4f, Lower, 12.5f), 0, false), (new Vector3(5.4f, Lower, 12.5f), 180, false),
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
            Texture2D valanceText = ItamKit.WordmarkStrip(ItamKit.Green, Color.white, 4);
            Material canopy = Visuals.Foliage(Texture2D.whiteTexture, Visuals.Hex("214F3E"), .05f);
            Material valance = Visuals.Foliage(valanceText, Color.white, .05f);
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
                ItamKit.Student(parts, random, new Vector3(-1.9f + i * .95f, Lower, 15.7f + (i % 2) * .3f), Vector3.back, 3);
            ItamKit.Student(parts, random, new Vector3(.3f, Lower, 12.4f), Vector3.forward, 1);
            if (!Visuals.Enabled)
                return;
            Material people = Visuals.Palette(Surfaces.Palette(ItamKit.StudentColors, "itam-estudiantes"), .35f);
            Visuals.Mesh("Estudiantes", MeshKit.Combine(parts, "Estudiantes"), t, Vector3.zero, Vector3.one, people);
        }
    }
}
