using System;
using System.Collections.Generic;
using UnityEngine;

namespace GangFight
{
    // The title screen writes the game's name into the stage behind the menu, in something that already belongs to the place:
    // carved on a sunken slab, on a boat's flower arch, in the volcano's lava, printed on the ring's canvas, in candles lit in
    // the pyramid's niches, in the bridge's own beams, on party pennants, in clouds and in balloons. Each one has its own
    // lettering and size, and its own shot that shows it with the fight. Positions are relative to the arena center.
    // --gf-shot x,y,z,tx,ty,tz[,fov] moves the camera without a rebuild.
    internal static class TitleSigns
    {
        private const string Name = "GANGFIGHT";

        internal readonly struct Shot
        {
            public readonly Vector3 Position, Target;
            public readonly float Fov;

            public Shot(Vector3 position, Vector3 target, float fov = 0)
            {
                Position = position;
                Target = target;
                Fov = fov;
            }
        }

        // Builds the name for `arena`'s stage under its root (so it goes away with it) and says how to frame it.
        public static GameObject Build(Arena arena, out Shot shot)
        {
            shot = new Shot(new Vector3(0, 5, -13), new Vector3(0, 1, 2));
            if (!Visuals.Enabled)
                return null;
            var root = new GameObject("Título en el escenario");
            root.transform.SetParent(arena.Root.transform, false);
            root.transform.position = arena.Center;
            Transform t = root.transform;
            shot = arena.Stage.Id switch
            {
                "cenote" => Inscription(t),
                "trajineras" => Boat(t),
                "volcan" => Lava(arena),
                "azotea" => Clouds(t),
                "coliseo" => Canvas(arena),
                "templo" => Candles(t),
                "barranca" => Bridge(arena, t),
                "itam" => Pennants(t),
                _ => Balloons(t)
            };
            float[] camera = Numbers(RunOptions.Read(Environment.GetCommandLineArgs(), "--gf-shot"));
            if (camera != null && camera.Length >= 6)
                shot = new Shot(new Vector3(camera[0], camera[1], camera[2]), new Vector3(camera[3], camera[4], camera[5]),
                    camera.Length > 6 ? camera[6] : shot.Fov);
            return root;
        }

        // ---------- Cenote: an inscription on a broken slab at the bottom ----------
        // Three pieces of an old carved slab resting on boulders under the turquoise water, split by two cracks, with the sun
        // falling on them.
        private static Shot Inscription(Transform t)
        {
            Material stone = Visuals.Surface(Surfaces.Rock(Hex("7E8268"), Hex("444C3A"), 84, .25f, .2f, 2.2f, Hex("3F5C30"), .5f), Vector2.one);
            Material carved = Visuals.Surface(Surfaces.Rock(Hex("FBF4E0"), Hex("D8CDB0"), 86, .12f, .1f, 2, Hex("7E9A62"), .2f), Vector2.one);
            Material edge = Visuals.Surface(Surfaces.Rock(Hex("8E8A70"), Hex("5E6450"), 87, .2f, .1f, 2, Hex("55733E"), .3f), Vector2.one);
            Material dark = Visuals.Surface(Surfaces.Rock(Hex("8E927C"), Hex("4E5A48"), 85, .3f, .3f, 2.5f, Hex("4E6A3A"), .45f), Vector2.one);
            var site = new GameObject("Inscripción hundida").transform;
            site.SetParent(t, false);
            site.localPosition = new Vector3(.9f, -3.5f, -7.1f);
            string[] parts = { "GAN", "GFI", "GHT" }, font = { "Silom", "Krungthep", "Arial Black" };
            var tilt = new[] { new Vector3(-2, -3, 1.6f), new Vector3(1.5f, 1.5f, -1.1f), new Vector3(-1, 3, .8f) };
            var shove = new[] { new Vector3(0, .05f, 0), new Vector3(0, -.06f, .12f), new Vector3(0, .06f, -.08f) };
            const float letter = 1.28f, gap = .07f;
            var widths = new float[3];
            float total = gap * 2;
            for (int i = 0; i < 3; i++)
                total += widths[i] = TitleSign.Width(parts[i], font, letter, .06f) + .14f;
            float at = -total / 2;
            for (int i = 0; i < 3; i++)
            {
                float width = widths[i];
                var slab = new GameObject("Lápida " + parts[i]).transform;
                slab.SetParent(site, false);
                slab.localPosition = new Vector3(at + width / 2, 0, 0) + shove[i];
                at += width + gap;
                slab.localRotation = Quaternion.Euler(62 + tilt[i].x, tilt[i].y, tilt[i].z);
                Visuals.Mesh("Piedra", MeshKit.Extrude($"lapida-{i}", Slab(width, 2.15f, 31 + i), .5f, 1), slab, Vector3.zero, Vector3.one, stone);
                TitleSign.Word(slab, parts[i], new Vector3(0, -letter * .5f, -.42f), Quaternion.identity, letter, .2f, new[] { carved }, edge,
                    font, 0, .06f);
                // A carved border near the rim of the slab.
                for (int side = -1; side <= 1; side += 2)
                    Visuals.Mesh("Moldura", MeshKit.RoundedBox(new Vector3(width - .3f, .055f, .06f), .015f), slab, new Vector3(0, side * .98f, -.26f), Vector3.one, edge);
            }
            // Boulders under and around the slab, so it rests on the bottom instead of floating.
            var random = new System.Random(57);
            float R() => (float)random.NextDouble();
            var batch = new Decor.Batch();
            for (int i = 0; i < 40; i++)
            {
                // In front of the slab, so its foot rests on them, and lower behind it, so none pokes over the letters.
                float x = Mathf.Lerp(-7.6f, 7.6f, (i + R()) / 40), z = i % 2 == 0 ? Mathf.Lerp(-2.5f, -.9f, R()) : Mathf.Lerp(.5f, 2.2f, R());
                float size = 1 + R() * 1.4f, sink = z < 0 ? -1.35f - R() * .45f : -2.1f - R() * .6f;
                batch.Add(MeshKit.Rock(900 + i % 9, .4f, 2, .35f), i % 3 == 0 ? stone : dark, new Vector3(x, sink, z),
                    Quaternion.Euler(R() * 20, R() * 360, R() * 20), new Vector3(size * 1.3f, size, size));
            }
            batch.Build(site, "Rocas");
            // The sun finds the slab from the side, so every letter throws its shadow on the stone.
            var sun = new GameObject("Rayo de sol").transform;
            sun.SetParent(t, false);
            sun.localPosition = site.localPosition + new Vector3(-6, 7.2f, 2.9f);
            sun.LookAt(site.position);
            var light = sun.gameObject.AddComponent<Light>();
            light.type = LightType.Spot;
            light.color = Hex("FFF0CC");
            light.intensity = 150;
            light.range = 34;
            light.spotAngle = 84;
            light.innerSpotAngle = 62;
            light.shadows = LightShadows.Soft;
            return new Shot(new Vector3(0, 8.4f, -13.4f), new Vector3(.4f, -2.2f, -4.2f), 54);
        }

        // The outline of a broken slab: a rectangle with chipped, uneven edges, counterclockwise.
        private static Vector2[] Slab(float width, float height, int seed)
        {
            var random = new System.Random(seed);
            float R() => (float)random.NextDouble() - .5f;
            var points = new List<Vector2>();
            const int steps = 8;
            for (int i = 0; i < steps; i++)
                points.Add(new Vector2(Mathf.Lerp(-width / 2, width / 2, i / (float)steps) + R() * .1f, -height / 2 + R() * .16f));
            for (int i = 0; i < steps; i++)
                points.Add(new Vector2(width / 2 + R() * .14f, Mathf.Lerp(-height / 2, height / 2, i / (float)steps) + R() * .08f));
            for (int i = 0; i < steps; i++)
                points.Add(new Vector2(Mathf.Lerp(width / 2, -width / 2, i / (float)steps) + R() * .1f, height / 2 + R() * .16f));
            for (int i = 0; i < steps; i++)
                points.Add(new Vector2(-width / 2 + R() * .14f, Mathf.Lerp(height / 2, -height / 2, i / (float)steps) + R() * .08f));
            return points.ToArray();
        }

        // ---------- Trajineras: the boat's own flower arch ----------
        // A trajinera named GANGFIGHT: we sit inside it and watch the fight through its bow arch.
        private static Shot Boat(Transform t)
        {
            var boat = new GameObject("Trajinera GANGFIGHT").transform;
            boat.SetParent(t, false);
            boat.localPosition = new Vector3(0, 0, -9.35f);
            boat.localRotation = Quaternion.Euler(0, -90, 0);
            var model = new Decor.Batch();
            var detail = new Decor.Batch();
            var lights = new List<Light>();
            CanalKit.Trajinera(boat, new CanalKit.Sink(model), new CanalKit.Sink(detail), CanalKit.Styles[3], Name, true, 77, lights);
            model.Build(boat, "Barca");
            detail.Build(boat, "Mesa");
            // From inside the boat, its string of bulbs and the lantern at the bow would cross the arch and the fight.
            Material[] clutter = { Visuals.Glow(Hex("FFB466"), 2.4f, Hex("8A5A2A")), Visuals.Paint(Hex("1E1C1A"), .3f),
                Visuals.Glow(Hex("FF8A2E"), .8f, Color.Lerp(Hex("FF8A2E"), Color.white, .15f)) };
            foreach (MeshRenderer part in boat.GetComponentsInChildren<MeshRenderer>())
                if (Array.IndexOf(clutter, part.sharedMaterial) >= 0)
                    part.enabled = false;
            for (int i = 0; i < lights.Count; i++)
                StageEffects.Flicker(lights[i].transform.parent, lights[i], lights[i].intensity, .1f, 2.4f, i * 3.7f);
            // It rocks a little on the water.
            boat.gameObject.AddComponent<SignBob>().Begin(.018f, 0, .28f);
            return new Shot(new Vector3(.12f, 1.9f, -9.6f), new Vector3(0, 1.3f, 0), 49);
        }

        // ---------- Volcán: lava running down the cone ----------
        private static readonly Dictionary<char, Vector2[][]> Strokes = new()
        {
            ['G'] = new[] { new Vector2[] { new(.94f, .8f), new(.76f, .97f), new(.45f, 1), new(.16f, .88f), new(.03f, .6f), new(.06f, .28f), new(.27f, .05f), new(.58f, 0), new(.88f, .12f), new(.95f, .46f), new(.56f, .46f) } },
            ['A'] = new[] { new Vector2[] { new(0, 0), new(.5f, 1), new(1, 0) }, new Vector2[] { new(.2f, .36f), new(.8f, .36f) } },
            ['N'] = new[] { new Vector2[] { new(0, 0), new(0, 1), new(1, 0), new(1, 1) } },
            ['F'] = new[] { new Vector2[] { new(0, 0), new(0, 1), new(.95f, 1) }, new Vector2[] { new(0, .52f), new(.74f, .52f) } },
            ['I'] = new[] { new Vector2[] { new(.5f, 0), new(.5f, 1) } },
            ['H'] = new[] { new Vector2[] { new(0, 0), new(0, 1) }, new Vector2[] { new(1, 0), new(1, 1) }, new Vector2[] { new(0, .5f), new(1, .5f) } },
            ['T'] = new[] { new Vector2[] { new(0, 1), new(1, 1) }, new Vector2[] { new(.5f, 1), new(.5f, 0) } }
        };

        // The eruption writes the name on Paricutín's dark flank, in the same lava that runs past the church: streams shaped
        // like letters, fed from the crater and dripping on downhill.
        private static Shot Lava(Arena arena)
        {
            foreach (MeshRenderer part in arena.Root.GetComponentsInChildren<MeshRenderer>(true))
            {
                if (part.name == "Volcán")
                    part.sharedMaterial = LavaName(arena.Center);
                // The stage's own tongues of lava would run across the letters.
                if (part.name == "Ríos de lava")
                    part.enabled = false;
            }
            return new Shot(new Vector3(-4.3f, 8.3f, -21), new Vector3(-11, 2.1f, 12), 56);
        }

        // One straight piece of a lava stream on the cone: each end is (how far to the side, -1 to 1 of the visible flank;
        // height), with its half width.
        private struct Stream
        {
            public Vector2 A, B;
            public float WidthA, WidthB, Heat;
        }

        private static void LavaLine(List<Stream> streams, string text, float foot, float height, float span, float width, int seed)
        {
            var random = new System.Random(seed);
            float R() => (float)random.NextDouble();
            float Wide(char c) => c == 'I' ? .34f : 1;
            const float gap = .3f;
            float total = -gap;
            foreach (char c in text)
                total += Wide(c) + gap;
            float unit = 2 * span / total, left = -span;
            foreach (char c in text)
            {
                foreach (Vector2[] stroke in Strokes[c])
                {
                    Vector2 At(Vector2 p) => new(left + (c == 'I' ? .5f : p.x) * Wide(c) * unit, foot + p.y * height);
                    for (int s = 0; s < stroke.Length - 1; s++)
                        streams.Add(new Stream { A = At(stroke[s]), B = At(stroke[s + 1]), WidthA = width, WidthB = width, Heat = 1 });
                    // The lower end of a stroke drips on down the slope, thinner and cooler.
                    Vector2 low = At(stroke[0].y < stroke[^1].y ? stroke[0] : stroke[^1]);
                    if (low.y > foot + height * .1f)
                        continue;
                    float drop = 1.6f + R() * 2.6f;
                    var bend = new Vector2(low.x + (R() - .5f) * .03f, low.y - drop * .5f);
                    streams.Add(new Stream { A = low, B = bend, WidthA = width * .85f, WidthB = width * .55f, Heat = .95f });
                    streams.Add(new Stream { A = bend, B = new Vector2(low.x + (R() - .5f) * .05f, low.y - drop), WidthA = width * .55f, WidthB = width * .3f, Heat = .8f });
                }
                left += (Wide(c) + gap) * unit;
            }
        }

        private static Material LavaName(Vector3 origin)
        {
            var list = new List<Stream>();
            // The side of the cone that faces the title's camera, in radians around it.
            const float middle = .26f;
            LavaLine(list, "GANG", 16.6f, 8.2f, .66f, 1.1f, 41);
            LavaLine(list, "FIGHT", 5.4f, 8.6f, .62f, 1.35f, 43);
            // It comes from the crater.
            foreach (Vector4 feed in new Vector4[] { new(-.42f, 34, -.5f, 24), new(.3f, 34, .42f, 24.6f) })
                list.Add(new Stream { A = new Vector2(feed.x, feed.y), B = new Vector2(feed.z, feed.w), WidthA = .3f, WidthB = .55f, Heat = .9f });
            Stream[] streams = list.ToArray();
            var area = new Rect(-170, 120, 220, 118);
            Texture2D field = VolcanoKit.Data("vk-lava-nombre", 512, false, (u, v) =>
            {
                Vector3 flank = VolcanoStage.OnFlank(area.x + u * area.width, area.y + v * area.height);
                var p = new Vector2(Mathf.Sin(flank.x - middle) * flank.z, flank.y);
                float heat = 0, wobble = float.NaN;
                foreach (Stream s in streams)
                {
                    // Most of the cone is far from any stream.
                    if (p.y < Mathf.Min(s.A.y, s.B.y) - 2 || p.y > Mathf.Max(s.A.y, s.B.y) + 2)
                        continue;
                    Vector2 a = new(s.A.x * flank.z, s.A.y), along = new Vector2(s.B.x * flank.z, s.B.y) - a;
                    float t = Mathf.Clamp01(Vector2.Dot(p - a, along) / Mathf.Max(1e-4f, along.sqrMagnitude));
                    float n = Vector2.Distance(p, a + along * t) / Mathf.Lerp(s.WidthA, s.WidthB, t);
                    if (n > 1.7f)
                        continue;
                    if (float.IsNaN(wobble))
                        wobble = (MeshKit.Noise3(new Vector3(p.x * .3f, p.y * .3f, 1), 51) - .5f) * .5f + (MeshKit.Noise3(new Vector3(p.x * .9f, p.y * .9f, 2), 52) - .5f) * .25f;
                    heat = Mathf.Max(heat, (1 - Surfaces.Smooth(.6f, 1.2f, n + wobble)) * s.Heat);
                }
                return new Color(Mathf.Sin(flank.x) * .5f + .5f, -Mathf.Cos(flank.x) * .5f + .5f, heat, .4f);
            });
            Material lava = Visuals.Custom("GangFightLavaField", "nombre");
            var (crust, slope) = VolcanoKit.Crust(9);
            lava.SetTexture("_Crust", crust);
            lava.SetTexture("_CrustNormal", slope);
            lava.SetTexture("_Field", field);
            lava.SetVector("_FieldRect", new Vector4(area.x + origin.x, area.y + origin.z, area.width, area.height));
            lava.SetFloat("_Glow", 26);
            // The smoke would hide a cone this far away: here it is thinner.
            lava.SetVector("_GangFightFog", new Vector4(.0075f, 0, 0, 0));
            lava.SetColor("_GangFightFogColor", Hex("120C10"));
            lava.SetColor("_Ash", Hex("3A3436"));
            return lava;
        }

        // ---------- Azotea: clouds ----------
        private static Shot Clouds(Transform t)
        {
            Material cloud = Visuals.Custom("GangFightCumulus", "letras-azotea");
            cloud.SetColor("_Lit", Hex("FFE6CC"));
            cloud.SetColor("_Shade", Hex("A896C4"));
            cloud.SetColor("_Under", Hex("8E84B8"));
            cloud.SetColor("_Haze", Hex("F4C6AE"));
            cloud.SetColor("_HazeSun", Hex("FFCF96"));
            cloud.SetFloat("_HazeDensity", .0025f);
            TitleSign.Clouds(t, Name, new Vector3(0, 9.5f, 32), Quaternion.identity, 4.6f, cloud, new[] { "Arial Rounded MT Bold", "Arial Black" }, .55f);
            return Beside(new Vector3(1, 3.6f, -10.5f), new Vector3(0, 6.5f, 18), 44);
        }

        // ---------- Coliseo: the ring's canvas ----------
        // The name printed across the canvas in two lines, worn by boots and sweat, with the fight on top of it.
        private static Shot Canvas(Arena arena)
        {
            MeshRenderer renderer = null;
            foreach (MeshRenderer part in arena.Root.GetComponentsInChildren<MeshRenderer>(true))
                if (part.name == "Lona")
                    renderer = part;
            if (renderer)
            {
                string[] poster = { "Phosphate Solid", "Impact", "Arial Black" };
                renderer.sharedMaterial = Visuals.Surface(ColiseoKit.NamedCanvas(TitleSign.Stamp("GANG", poster), TitleSign.Stamp("FIGHT", poster)),
                    Vector2.one, null, 1, 1.2f);
            }
            return new Shot(new Vector3(0, 7.9f, -4.6f), new Vector3(0, -.2f, .5f), 50);
        }

        // ---------- Templo: candles in the niches ----------
        // The pyramid's tiers are rows of niches, as at El Tajín. Behind the sun stone, where it is darkest, someone lit a candle
        // in some of them.
        private static readonly Dictionary<char, string[]> Lit = new()
        {
            ['G'] = new[] { ".###.", "#...#", "#....", "#.###", "#...#", "#...#", ".###." },
            ['A'] = new[] { ".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#" },
            ['N'] = new[] { "#...#", "##..#", "#.#.#", "#.#.#", "#..##", "#...#", "#...#" },
            ['F'] = new[] { "#####", "#....", "#....", "####.", "#....", "#....", "#...." },
            ['I'] = new[] { "###", ".#.", ".#.", ".#.", ".#.", ".#.", "###" },
            ['H'] = new[] { "#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#" },
            ['T'] = new[] { "#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.." }
        };
        private static Material[] candlelight;
        private static Mesh niche;

        private static Shot Candles(Transform t)
        {
            const int rows = 7, groups = 5;
            const float depth = .11f, bar = .03f;
            float pitch = (TempleKit.Height(0) - bar) / rows, opening = pitch - bar, half = TempleKit.Half(0);
            var wall = new GameObject("Nichos con velas").transform;
            wall.SetParent(t, false);
            // Seen from behind the pyramid: local +x is the reader's right and -z comes toward the reader.
            wall.localPosition = new Vector3(0, TempleKit.Top(0), half + depth + .04f);
            wall.localRotation = Quaternion.Euler(0, 180, 0);

            // The stone between the niches.
            Material stone = TempleKit.Stone();
            Mesh cube = TempleKit.Cube();
            var edge = new Vector4(.05f, -.9f, 0, 0);
            var random = new System.Random(23);
            float R() => (float)random.NextDouble();
            int columns = Mathf.FloorToInt((half * 2 - bar) / pitch);
            float width = columns * pitch + bar;
            var lattice = new Decor.Batch();
            for (int r = 0; r <= rows; r++)
                lattice.Add(cube, stone, new Vector3(0, -bar / 2 - r * pitch, depth / 2), Quaternion.identity, new Vector3(half * 2, bar, depth), true, -1, edge);
            for (int c = 0; c <= columns; c++)
                lattice.Add(cube, stone, new Vector3(-width / 2 + bar / 2 + c * pitch + (R() - .5f) * .008f, -(rows * pitch + bar) / 2, depth / 2), Quaternion.Euler(0, 0, (R() - .5f) * .8f),
                    new Vector3(bar, rows * pitch, depth), true, -1, edge);
            lattice.Add(cube, Visuals.Paint(Hex("0C0907"), .02f), new Vector3(0, -(rows * pitch + bar) / 2, depth + .016f), Quaternion.identity, new Vector3(half * 2, rows * pitch, .02f));
            lattice.Build(wall, "Celosía de nichos");

            // A candle in every niche that belongs to a letter.
            if (candlelight == null || !candlelight[0])
            {
                Color soot = Hex("160602"), ember = Hex("7A2408"), amber = Hex("F58A1E"), bright = Hex("FFE3A0");
                Texture2D ramp = VolcanoKit.Data("luz-de-vela", 64, false, (u, v) =>
                {
                    Color c = Color.Lerp(soot, ember, Surfaces.Smooth(0, .35f, u));
                    c = Color.Lerp(c, amber, Surfaces.Smooth(.3f, .62f, u));
                    return Color.Lerp(c, bright, Surfaces.Smooth(.62f, 1, u));
                }, false);
                candlelight = new Material[groups];
                for (int i = 0; i < groups; i++)
                    candlelight[i] = new Material(Visuals.Palette(ramp, .1f, ramp, 1));
            }
            Material wax = Visuals.Glow(Hex("F2D9A4"), .5f, Hex("EFE0BE")), flame = Visuals.Glow(Hex("FFD27A"), 7, Hex("FFF0C0"));
            var lights = new Decor.Batch();
            int used = -1;
            foreach (char c in Name)
                used += Lit[c][0].Length + 1;
            int column = (columns - used) / 2;
            foreach (char c in Name)
            {
                for (int r = 0; r < rows; r++)
                    for (int k = 0; k < Lit[c][r].Length; k++)
                    {
                        if (Lit[c][r][k] != '#')
                            continue;
                        var at = new Vector3(-width / 2 + bar / 2 + (column + k + .5f) * pitch, -bar / 2 - (r + .5f) * pitch, 0);
                        lights.Add(Niche(opening, depth), candlelight[random.Next(groups)], at, Quaternion.identity, Vector3.one, false);
                        Vector3 foot = at + new Vector3((R() - .5f) * .03f, -opening / 2, depth * .62f);
                        float tall = opening * (.24f + R() * .14f);
                        lights.Add(MeshKit.Cylinder(8), wax, foot + Vector3.up * tall / 2, Quaternion.identity, new Vector3(.026f, tall, .026f), false);
                        lights.Add(MeshKit.Sphere(8, 6), flame, foot + Vector3.up * (tall + .017f), Quaternion.identity, new Vector3(.017f, .04f, .017f), false);
                    }
                column += Lit[c][0].Length + 1;
            }
            lights.Build(wall, "Velas");
            StageMotion.On(wall).Add(time =>
            {
                for (int i = 0; i < groups; i++)
                    candlelight[i].SetColor("_EmissionColor", Color.white * (.77f + .66f * Mathf.PerlinNoise(time * 2.6f, i * 7.3f)));
            });
            // Their light on the stone in front.
            for (int i = -1; i <= 1; i++)
            {
                Light lamp = StageEffects.Lamp(wall, "Luz de las velas", new Vector3(i * 2.5f, -.55f, -.95f), Hex("FFA14A"), 1.7f, 3.4f);
                StageEffects.Flicker(wall, lamp, lamp.intensity, .14f, 2.4f, i * 4.1f);
            }
            return new Shot(new Vector3(1.2f, .9f, 11.8f), new Vector3(1.2f, -.9f, 0), 50);
        }

        // The inside of a niche with a candle in it, open toward -z: u is how much of the light reaches each point.
        private static Mesh Niche(float size, float depth)
        {
            if (niche)
                return niche;
            var b = new MeshBuilder();
            float s = size / 2;
            Vector2 U(float light) => new(light, .5f);
            var back = new[] { new Vector3(-s, -s, depth), new Vector3(s, -s, depth), new Vector3(s, s, depth), new Vector3(-s, s, depth) };
            float[] far = { .74f, .74f, .5f, .5f }, near = { .5f, .5f, .22f, .22f };
            Vector3[] inward = { Vector3.up, Vector3.left, Vector3.down, Vector3.right };
            for (int i = 0; i < 4; i++)
            {
                int next = (i + 1) % 4;
                b.Triangle(new Vector3(0, -s * .3f, depth), back[i], back[next], U(1), U(far[i]), U(far[next]), Vector3.back);
                Vector3 a = back[i], c = back[next], front = Vector3.back * depth;
                b.Quad(a, c, c + front, a + front, U(far[i]), U(far[next]), U(near[next]), U(near[i]), inward[i]);
            }
            return niche = b.Build("Nicho con vela");
        }

        // ---------- Barranca: the bridge's own beams ----------
        // The beams between the deck and the main cable spell the name, tall by the towers and low at mid-span as the cable
        // hangs. They swing with the bridge.
        private static readonly Dictionary<char, Vector4[]> Beams = new()
        {
            ['G'] = new Vector4[] { new(0, 0, 0, 1), new(0, 1, 1, 1), new(0, 0, 1, 0), new(1, 0, 1, .5f), new(1, .5f, .5f, .5f) },
            ['A'] = new Vector4[] { new(0, 0, .5f, 1), new(1, 0, .5f, 1), new(.22f, .38f, .78f, .38f) },
            ['N'] = new Vector4[] { new(0, 0, 0, 1), new(1, 0, 1, 1), new(0, 1, 1, 0) },
            ['F'] = new Vector4[] { new(0, 0, 0, 1), new(0, 1, 1, 1), new(0, .5f, .8f, .5f) },
            ['I'] = new Vector4[] { new(.5f, 0, .5f, 1) },
            ['H'] = new Vector4[] { new(0, 0, 0, 1), new(1, 0, 1, 1), new(0, .5f, 1, .5f) },
            ['T'] = new Vector4[] { new(.5f, 0, .5f, 1), new(0, 1, 1, 1) }
        };

        private static readonly Vector4[] TallG = { new(0, 0, 0, 1), new(0, 1, 1, 1), new(1, 1, 1, .8f), new(0, 0, 1, 0), new(1, 0, 1, .42f), new(1, .42f, .56f, .42f) };

        private static Shot Bridge(Arena arena, Transform t)
        {
            var web = new GameObject("Vigas con el nombre").transform;
            web.SetParent(t, false);
            if (Find(arena, "Puente colgante") is { } bridge)
                web.gameObject.AddComponent<SignFollow>().Begin(bridge);
            Material wood = Visuals.Surface(CanyonKit.Board(2841), null, Hex("B08A62"), 1, 1.2f);
            Material steel = Visuals.Surface(Surfaces.Steel(Hex("6A6E72"), 2822, .6f), Vector2.one);
            const float reach = 4.8f, gap = .28f, thick = .2f;
            float wide = (reach * 2 - gap * (Name.Length - 1) - thick) / (Name.Length - 1);
            // The main cable over the near edge of the deck, as CanyonKit hangs it.
            float end = CanyonKit.Span + .3f, high = CanyonKit.PostTop - .05f;
            float Cable(float x) => MeshKit.Sag(new Vector3(-end, high, 0), new Vector3(end, high, 0), high - CanyonKit.RailHeight - .02f, (x + end) / (2 * end)).y;
            var batch = new Decor.Batch();
            float left = -reach;
            foreach (char c in Name)
            {
                float width = c == 'I' ? thick : wide;
                Vector3 At(float u, float v)
                {
                    // Beams are drawn down their middle, so they stay half their thickness inside the letter.
                    float x = left + Mathf.Lerp(thick / 2, width - thick / 2, c == 'I' ? .5f : u);
                    return new Vector3(x, Mathf.Lerp(.06f + thick / 2, Cable(x) - thick * .6f, v), 0);
                }
                int layer = 0;
                // Beside the towers a G is so tall that it needs its upper lip and a lower tongue to read as one.
                bool tall = c == 'G' && Cable(left + width / 2) > 1.7f;
                foreach (Vector4 beam in tall ? TallG : Beams[c])
                {
                    Vector3 a = At(beam.x, beam.y), b = At(beam.z, beam.w), along = b - a;
                    // Crossing beams lie one over the other, like boards bolted together.
                    var at = new Vector3(0, 0, -CanyonKit.Width / 2 - .16f - layer++ % 2 * .035f);
                    Quaternion turn = Quaternion.Euler(0, 0, Mathf.Atan2(along.y, along.x) * Mathf.Rad2Deg);
                    batch.Add(MeshKit.RoundedBox(new Vector3(along.magnitude + thick, thick, .09f), .012f, 2), wood, (a + b) / 2 + at, turn, Vector3.one);
                    foreach (Vector3 joint in new[] { a, b })
                        batch.Add(MeshKit.Cylinder(8), steel, joint + at + Vector3.back * .048f, Quaternion.Euler(90, 0, 0), new Vector3(.05f, .016f, .05f), false);
                }
                left += width + gap;
            }
            batch.Build(web, "Vigas");
            // From far off, so the posts of the other side stay behind the near ones and out of the letters.
            return new Shot(new Vector3(-2.4f, -2.6f, -24), new Vector3(-1.5f, .6f, 0), 24.5f);
        }

        // ---------- ITAM: party pennants ----------
        // Hand-painted pennants, one letter each, strung between the stage's two lighting towers for the campus party.
        private static Shot Pennants(Transform t)
        {
            const float span = 6.6f, top = 4.25f, sag = 1.15f;
            var left = new Vector3(-span, top, -.2f);
            var right = new Vector3(span, top, -.2f);
            Visuals.Mesh("Cordel", MeshKit.Tube("banderines", MeshKit.Cable(left, right, sag, 40), .016f, 5), t, Vector3.zero, Vector3.one, Visuals.Paint(Hex("3A332C"), .1f));
            const float width = 1.12f, tall = 1.5f, letter = .86f;
            var cloth = new[] { Hex("0E7A52"), Hex("F4EEDF"), Hex("C8102E") };
            var paint = new[] { Hex("F4EEDF"), Hex("0E5A3E"), Hex("F4EEDF") };
            Mesh flag = MeshKit.Extrude("banderin-itam", new Vector2[]
            {
                new(-width / 2, 0), new(-width / 2, -tall), new(0, -tall + .3f), new(width / 2, -tall), new(width / 2, 0)
            }, .018f);
            for (int i = 0; i < Name.Length; i++)
            {
                float u = Mathf.Lerp(.085f, .915f, i / (Name.Length - 1f));
                var hinge = new GameObject($"Banderín {Name[i]}").transform;
                hinge.SetParent(t, false);
                hinge.localPosition = MeshKit.Sag(left, right, sag, u);
                int hue = i % cloth.Length;
                Visuals.Mesh("Tela", flag, hinge, Vector3.zero, Vector3.one, Visuals.Paint(cloth[hue], .08f));
                TitleSign.Word(hinge, Name[i].ToString(), new Vector3(0, -.2f - letter, -.022f), Quaternion.identity, letter, .012f, new[] { Visuals.Paint(paint[hue], .08f) },
                    null, new[] { "Marker Felt Wide", "Chalkboard SE Bold" });
                hinge.gameObject.AddComponent<SignSway>().Begin(new Vector3(13, 3, 2), 1.7f, i * .8f);
            }
            return new Shot(new Vector3(-.6f, 2.6f, -13.5f), new Vector3(-.7f, 3.2f, 0), 50);
        }

        // ---------- Plataforma: balloons ----------
        private static Shot Balloons(Transform t)
        {
            Material Shiny(string hex) => Visuals.Paint(Hex(hex), .86f);
            Material[] balloons = { Shiny("FF3D7F"), Shiny("FFC93C"), Shiny("2D5BE3"), Shiny("2BB673"), Shiny("FF8C1A"), Shiny("9B6CF2") };
            TitleSign.Balloons(t, Name, new Vector3(-1, 1.4f, 15), Quaternion.identity, 2.7f, balloons, new[] { "Arial Rounded MT Bold", "Arial Black" });
            return Beside(new Vector3(1.5f, 4.6f, -13.5f), new Vector3(0, 1.8f, 4), 40);
        }

        // A shot slid aside, so a name centered in the stage sits right of the menu's column.
        private static Shot Beside(Vector3 position, Vector3 target, float fov)
        {
            Vector3 slide = -Vector3.Cross(Vector3.up, target - position).normalized * (target - position).magnitude * .11f;
            return new Shot(position + slide, target + slide, fov);
        }

        private static Transform Find(Arena arena, string name)
        {
            foreach (Transform root in new[] { arena.VisualRoot, arena.Root.transform })
                foreach (Transform child in root.GetComponentsInChildren<Transform>(true))
                    if (child.name == name)
                        return child;
            return null;
        }

        private static Color Hex(string hex) => Visuals.Hex(hex);

        private static float[] Numbers(string value)
        {
            if (value == null)
                return null;
            string[] parts = value.Split(',');
            var numbers = new float[parts.Length];
            for (int i = 0; i < parts.Length; i++)
                numbers[i] = float.Parse(parts[i], System.Globalization.CultureInfo.InvariantCulture);
            return numbers;
        }
    }
}
