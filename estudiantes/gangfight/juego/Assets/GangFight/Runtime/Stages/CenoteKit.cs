using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using UnityEngine;

namespace GangFight
{
    // Art kit for the cenote: a layered limestone cave with an off-center opening the sun shines through,
    // weathered dock wood, rope, piles stained at the waterline, real refracted caustics, flowstone, roots,
    // fish and swallows. Presentation only: nothing here creates colliders.
    internal static class CenoteKit
    {
        public const float Water = -2.2f, Top = 22f, OpeningRadius = 4.9f;
        // The sun comes from high on the right and behind, so the beam leans across the shot and lands on the dock.
        public static readonly Vector3 SunRay = new Vector3(.28f, .94f, .19f).normalized;
        // The opening sits where the beam that lands on the dock center meets the roof.
        public static Vector3 Opening => SunRay * (Top / SunRay.y);

        private static Color Hex(string hex) => Visuals.Hex(hex);
        private static Color Mix(Color a, Color b, float t) => CanalKit.Mix(a, b, t);
        private static Color Shade(Color c, float k) => CanalKit.Shade(c, k);
        private static float S(float a, float b, float x) => Surfaces.Smooth(a, b, x);
        private static float Unit(uint h, int shift) => CanalKit.Unit(h, shift);

        // =====================================================================
        // Cave shape
        // =====================================================================

        // Radius profile of the cave by height: a narrow underwater pit, an undercut notch at the waterline, walls
        // that bulge into a jug-shaped dome and close around the opening.
        private static readonly Vector2[] Profile =
        {
            new(-14, 3.2f), new(-11, 7.6f), new(-7.5f, 11.2f), new(-4.6f, 12.7f), new(-2.7f, 13.3f), new(-2.3f, 14.1f), new(-1.7f, 14.2f), new(-1.1f, 13.5f),
            new(0, 13.5f), new(3, 13.9f), new(6, 15.1f), new(9, 16.2f), new(12, 16.4f), new(15, 14.8f), new(18, 11.4f), new(20.4f, 7.6f), new(22, OpeningRadius)
        };

        private static float ProfileRadius(float y)
        {
            int i = 0;
            while (i < Profile.Length - 2 && y > Profile[i + 1].x)
                i++;
            Vector2 p0 = Profile[Mathf.Max(0, i - 1)], p1 = Profile[i], p2 = Profile[i + 1], p3 = Profile[Mathf.Min(Profile.Length - 1, i + 2)];
            float t = Mathf.Clamp01((y - p1.x) / Mathf.Max(.001f, p2.x - p1.x));
            float t2 = t * t, t3 = t2 * t;
            return .5f * (2 * p1.y + (-p0.y + p2.y) * t + (2 * p0.y - 5 * p1.y + 4 * p2.y - p3.y) * t2 + (-p0.y + 3 * p1.y - 3 * p2.y + p3.y) * t3);
        }

        // Axis of the cave at height y: it drifts toward the opening as the dome closes.
        internal static Vector3 Axis(float y)
        {
            float k = Mathf.Pow(S(6, Top, y), 1.2f);
            Vector3 o = Opening;
            return new Vector3(o.x * k, y, o.z * k);
        }

        // A point on the wall. Angle 0 points to -z (behind the camera), so the texture seam is never seen.
        internal static Vector3 Wall(float angle, float y)
        {
            var around = new Vector3(-Mathf.Sin(angle), 0, -Mathf.Cos(angle));
            float r = ProfileRadius(y);
            // Beds of limestone: each bed is recessed toward its top and the next one juts out as a ledge.
            // Beds of uneven thickness: the height is warped so the ledges never repeat at a fixed pitch.
            float wave = Mathf.Sin(angle * 3 + y * .21f) * .3f + Mathf.Sin(angle * 7 + 1.3f) * .12f;
            float warped = y + wave + .45f * Mathf.Sin(y * .83f + angle * 1.7f) + .3f * Mathf.Sin(y * 2.1f + 1.3f);
            float bed = Mathf.Repeat(warped / 1.55f + .3f, 1);
            Vector3 probe = around * 3.2f + Vector3.up * y * .23f;
            float relief = .45f + .9f * MeshKit.Noise3(probe * .35f + Vector3.one * 5, 43);
            float strata = (S(.55f, 1, bed) - .35f) * .46f * relief * S(-3.5f, -1.5f, y) * (1 - S(14, 19, y));
            float noise = (MeshKit.Noise3(probe * .55f, 31) - .5f) * 1.5f + (MeshKit.Noise3(probe * 1.4f, 37) - .5f) * .7f +
                (MeshKit.Noise3(probe * 3.6f, 41) - .5f) * .25f;
            float lobes = Mathf.Sin(angle * 2 + .8f) * .7f + Mathf.Sin(angle * 5 + 2.1f) * .35f;
            float k = S(-12, -6, y) * (1 - S(19, Top, y) * .7f);
            return Axis(y) + around * Mathf.Max(1, r + (strata + noise + lobes * S(-5, 2, y)) * k);
        }

        internal static Vector3 WallNormal(float angle, float y)
        {
            const float e = .05f;
            Vector3 a = Wall(angle - e / 14, y), b = Wall(angle + e / 14, y), c = Wall(angle, y - e), d = Wall(angle, y + e);
            Vector3 n = Vector3.Cross(b - a, d - c).normalized;
            Vector3 inward = Axis(y) - Wall(angle, y);
            return Vector3.Dot(n, inward) < 0 ? -n : n;
        }

        // The cave as three meshes over one grid: the deep pit, the band around the waterline (its own texture with
        // the wet line, algae and moss) and the dome. Normals come from the whole grid so the seams do not show.
        // Cached: the menu rebuilds the stage on every visit and the grid never changes.
        internal static (Mesh deep, Mesh band, Mesh dome) Cave()
        {
            (Mesh deep, Mesh band, Mesh dome) built = default;
            Mesh Part(string key, int which) => CanalKit.Cached(key, () =>
            {
                if (!built.deep)
                    built = BuildCave();
                return which == 0 ? built.deep : which == 1 ? built.band : built.dome;
            });
            return (Part("cenote-pozo", 0), Part("cenote-banda", 1), Part("cenote-boveda", 2));
        }

        private static (Mesh deep, Mesh band, Mesh dome) BuildCave()
        {
            const int columns = 168;
            var rows = new List<float>();
            for (float y = -14; y < -4.5f; y += .8f)
                rows.Add(y);
            int bandStart = rows.Count;
            for (float y = -4.5f; y < 7.5f; y += .22f)
                rows.Add(y);
            int domeStart = rows.Count;
            for (float y = 7.5f; y < Top - .01f; y += .55f)
                rows.Add(y);
            rows.Add(Top);
            int count = rows.Count;
            var grid = new Vector3[count, columns + 1];
            Parallel.For(0, count, j =>
            {
                for (int i = 0; i <= columns; i++)
                    grid[j, i] = Wall(2 * Mathf.PI * (i % columns) / columns, rows[j]);
            });
            var normals = new Vector3[count, columns + 1];
            for (int j = 0; j < count; j++)
                for (int i = 0; i <= columns; i++)
                {
                    Vector3 left = grid[j, (i + columns - 1) % columns], right = grid[j, (i + 1) % columns];
                    Vector3 down = grid[Mathf.Max(0, j - 1), i], up = grid[Mathf.Min(count - 1, j + 1), i];
                    Vector3 n = Vector3.Cross(right - left, up - down).normalized;
                    if (Vector3.Dot(n, Axis(rows[j]) - grid[j, i]) < 0)
                        n = -n;
                    normals[j, i] = n;
                }
            Mesh Part(int from, int to, Func<float, float, Vector2> uv, string name)
            {
                var b = new CanalKit.MeshBuilder();
                for (int j = from; j <= to; j++)
                    for (int i = 0; i <= columns; i++)
                        b.Vertex(grid[j, i], normals[j, i], uv((float)i / columns, rows[j]));
                for (int j = 0; j < to - from; j++)
                    for (int i = 0; i < columns; i++)
                    {
                        int a = j * (columns + 1) + i, c = a + columns + 1;
                        Vector3 inward = normals[from + j, i];
                        b.Quad(a, a + 1, c + 1, c, inward);
                    }
                return b.Build(name);
            }
            Mesh deep = Part(0, bandStart, (u, y) => new Vector2(u * 18, y / 5), "cenote-pozo");
            Mesh band = Part(bandStart, domeStart, (u, y) => new Vector2(u * 10, (y + 4.5f) / 12), "cenote-banda");
            Mesh dome = Part(domeStart, count - 1, (u, y) => new Vector2(u * 18, y / 5), "cenote-boveda");
            return (deep, band, dome);
        }

        // =====================================================================
        // Textures
        // =====================================================================

        // The wall around the waterline, 8.8 m around by 12 m tall (y from -4.5 to 7.5): layered porous limestone
        // with bedding crevices, vugs, seepage streaks and flowstone, the dark wet band and algae at the water, moss
        // on the damp ledges above and the pale biofilm underwater.
        internal static Surface WallBand()
        {
            Color stone = Hex("D2C4A4"), grey = Hex("9A9486"), ochre = Hex("B48650"), flow = Hex("EDE5D0"), moss = Hex("56782E"), mossDark = Hex("34502A");
            Color algae = Hex("222E1E"), under = Hex("7C9488"), crevice = Hex("3A342C");
            return CanalKit.Bake("cenote-pared", 1024, 1024, 8.8f, 12, (float u, float v, ref Texel t) =>
            {
                float y = -4.5f + v * 12;
                float broad = Surfaces.Fbm(u, v, 4, 4, 711, 5);
                float medium = Surfaces.Fbm(u, v, 14, 18, 712, 4);
                float fine = Surfaces.Fbm(u, v, 60, 80, 713, 3);
                float wave = (Surfaces.Fbm(u, v, 6, 2, 714, 3) - .5f) * .7f;
                float bedPos = (y + wave) / 1.45f + .3f;
                int bedIndex = Mathf.FloorToInt(bedPos);
                float bed = bedPos - bedIndex;
                uint bh = Surfaces.HashBits(bedIndex, 9, 715);
                float crease = 1 - S(0, .05f, Mathf.Min(bed, 1 - bed) * 1.45f);
                Surfaces.Cells(u, v, 70, 96, 716, out float pf, out _, out uint pid, out _);
                float pore = (pid & 15) == 0 ? (1 - S(.03f, .2f, pf)) * (.4f + Unit(pid, 8) * .6f) : 0;
                Surfaces.Cells(u, v, 16, 22, 717, out float vf, out _, out uint vid, out _);
                float vug = (vid & 31) < 2 ? (1 - S(.08f, .34f, vf)) * S(.4f, .7f, medium) : 0;
                float streak = S(.56f, .82f, Surfaces.Fbm(u, v, 44, 2, 718, 3)) * S(.35f, .7f, Surfaces.Fbm(u, v, 3, 3, 719, 3));
                float flowstone = S(.62f, .78f, Surfaces.Fbm(u, v, 9, 3, 720, 4) + (1 - bed) * .08f) * (1 - S(5.5f, 7.5f, y));
                float iron = S(.6f, .8f, Surfaces.Fbm(u, v, 5, 5, 721, 4));
                Color c = Shade(stone, .84f + broad * .3f + (Unit(bh, 0) - .5f) * .14f);
                c = Mix(c, grey, S(.45f, .8f, medium) * .35f);
                c = Mix(c, ochre, iron * .4f);
                c = Mix(c, Shade(c, .62f), S(.6f, 1, bed) * .25f);
                c = Mix(c, crevice, crease * .75f);
                c = Mix(c, Shade(c, .55f), pore * .45f + vug * .6f);
                c = Mix(c, Shade(Hex2(c, .4f), 1), streak * .55f);
                c = Mix(c, Shade(flow, .9f + fine * .15f), flowstone * .85f);
                float smooth = .16f + fine * .06f + flowstone * .26f;
                float h = broad * .03f + medium * .01f + fine * .002f - crease * .02f - pore * .008f - vug * .02f + flowstone * .006f + S(.55f, 1, bed) * -.01f;
                // Water: algae at the line, a dark wet band, moss in the damp zone above and biofilm below.
                float line = Water + (medium - .5f) * .12f;
                float wet = S(.9f + broad * .6f, -.3f, y);
                c = Mix(c, Shade(c, .7f), wet * .75f);
                smooth = Mathf.Lerp(smooth, .55f, wet * (1 - pore));
                float mossy = S(.55f, .74f, Surfaces.Fbm(u, v, 9, 10, 722, 4) + (1 - bed) * .2f - streak * .2f) * S(2.4f, .1f, y) * S(line + .25f, line + .6f, y);
                c = Mix(c, Mix(mossDark, moss, fine * .6f + medium * .4f), mossy * .6f);
                smooth = Mathf.Lerp(smooth, .2f, mossy);
                h += mossy * .006f * fine;
                float slime = S(line - .3f, line, y) * (1 - S(line + .25f, line + .75f + (medium - .5f) * .5f, y));
                c = Mix(c, Shade(algae, .8f + fine * .4f), slime * .92f);
                if (y < line)
                {
                    float depth = S(line, line - 2.2f, y);
                    c = Mix(Mix(c, Shade(under, .8f + broad * .3f), .55f + depth * .3f), Shade(algae, 1.4f), S(.6f, .8f, medium) * .4f);
                    smooth = .42f;
                }
                t.Color = c;
                t.Height = h;
                t.Smoothness = smooth;
            }, tileU: true, tileV: false);
        }

        // Darkens a color toward a mineral grey (used for seepage streaks).
        private static Color Hex2(Color c, float k) => new(c.r * k * .9f, c.g * k * .92f, c.b * k, 1);

        // Sun-greyed dock boards: eight board lanes across v (0.2 m each) with grain along u over 1.6 m: raised grain,
        // checks, knots, nail holes with rust bleed over the joists, dirt in the cracks and worn lighter ridges.
        internal static Surface Boards()
        {
            Color silver = Hex("8C887E"), brown = Hex("6A5846"), fresh = Hex("9A7A56"), dirt = Hex("2E2820"), rust = Hex("5A2E16"), iron = Hex("2A2624");
            return CanalKit.Bake("cenote-tablas", 1024, 1024, 1.6f, 1.6f, (float u, float v, ref Texel t) =>
            {
                const int lanes = 8;
                float lanePos = v * lanes;
                int lane = Mathf.FloorToInt(lanePos);
                float across = lanePos - lane;
                uint h = Surfaces.HashBits(lane, 2, 731);
                float shift = Unit(h, 0);
                float along = Mathf.Repeat(u + shift, 1);
                float grain = Surfaces.Fbm(along, v, 3, lanes * 22, 732 + lane, 4);
                float rings = Mathf.Sin((grain * 22 + across * 3 + Unit(h, 8) * 9) * Mathf.PI);
                float ridge = S(.2f, .9f, rings);
                Surfaces.Cells(along, across / lanes + lane / (float)lanes, 2, lanes, 733, out float kd, out _, out uint kid, out Vector2 ko);
                float knot = (kid & 3) == 0 ? 1 - S(.06f, .2f, new Vector2(ko.x * .7f, ko.y * 2.2f).magnitude) : 0;
                float check = S(.88f, .96f, 1 - Mathf.Abs(Surfaces.Fbm(along, v, 4, lanes * 3, 734, 3) - .5f) * 2) * S(.45f, .7f, Surfaces.Fbm(along, v, 6, lanes, 735, 3));
                float edge = 1 - S(0, .08f, Mathf.Min(across, 1 - across));
                float tone = Unit(h, 16);
                Color wood = Mix(silver, brown, .25f + tone * .45f);
                wood = Mix(wood, fresh, S(.85f, 1, tone) * .5f);
                Color c = Shade(wood, .8f + ridge * .22f + (grain - .5f) * .2f);
                c = Mix(c, Shade(c, .55f), knot);
                c = Mix(c, dirt, check * .8f + edge * .45f);
                // Nails over the joists every 0.4 m, two per board, with a rust bleed along the grain.
                float joist = Mathf.Repeat(u * 1.6f / .4f, 1);
                float nu = Mathf.Abs(joist - .5f) * .4f, nv = Mathf.Min(Mathf.Abs(across - .28f), Mathf.Abs(across - .72f)) * .2f;
                float nail = 1 - S(.003f, .0055f, Mathf.Sqrt(nu * nu + nv * nv));
                float bleed = (1 - S(.004f, .03f, Mathf.Sqrt(nu * nu * .25f + nv * nv * 3))) * .6f;
                c = Mix(c, rust, bleed * .55f);
                c = Mix(c, iron, nail);
                float stain = S(.66f, .8f, Surfaces.Fbm(u, v, 5, 5, 736, 4));
                c = Mix(c, Shade(c, .72f), stain * .5f);
                t.Color = c;
                t.Height = ridge * .0012f + grain * .0008f - check * .0018f - knot * .0006f - edge * .002f + nail * .0006f;
                t.Smoothness = .12f + ridge * .05f + stain * .1f + nail * .35f;
            });
        }

        // A dock pile from 0.7 m under the water to the deck: grey wood above, a dark wet band and green-black slime
        // around the waterline, furry algae below. u around (0.8 m), v up over 2.6 m (y from -2.9 to -0.3).
        internal static Surface Pile()
        {
            Color dry = Hex("7E786C"), wet = Hex("3E3A32"), slime = Hex("1E2A1A"), green = Hex("3E5A2A");
            return CanalKit.Bake("cenote-pilote", 256, 512, .8f, 2.6f, (float u, float v, ref Texel t) =>
            {
                float y = -2.9f + v * 2.6f;
                float grain = Surfaces.Fbm(u, v, 12, 3, 741, 4);
                float crack = S(.9f, .97f, 1 - Mathf.Abs(Surfaces.Fbm(u, v, 9, 2, 742, 3) - .5f) * 2);
                float noise = Surfaces.Fbm(u, v, 6, 8, 743, 4);
                Color c = Shade(dry, .75f + grain * .4f);
                c = Mix(c, Shade(c, .4f), crack);
                float line = Water + (noise - .5f) * .18f;
                float damp = S(line + 1.1f, line + .15f, y);
                c = Mix(c, Shade(wet, .8f + grain * .3f), damp);
                float slimy = S(line + .2f, line - .05f, y);
                c = Mix(c, Mix(slime, green, noise * .7f), slimy);
                t.Color = c;
                t.Height = grain * .002f - crack * .002f + slimy * noise * .002f;
                t.Smoothness = Mathf.Lerp(.14f, .55f, Mathf.Max(damp * .6f, slimy));
            }, tileU: true, tileV: false);
        }

        // Three-strand hemp rope twisted along v; u wraps around. 12 cm of rope per tile.
        internal static Surface Rope()
        {
            Color hemp = Hex("A8905E"), shadow = Hex("4A3A22");
            return CanalKit.Bake("cenote-cuerda", 256, 256, .06f, .12f, (float u, float v, ref Texel t) =>
            {
                float strand = Mathf.Repeat(u * 3 + v * 4, 1);
                float round = Mathf.Sin(strand * Mathf.PI);
                float fibers = Surfaces.Fbm(u, v, 8, 64, 751, 3);
                t.Color = Mix(shadow, Shade(hemp, .85f + fibers * .3f), S(.05f, .5f, round));
                t.Height = round * .004f + fibers * .0006f;
                t.Smoothness = .15f + fibers * .05f;
            });
        }

        // A terracotta jar painted with a black band and a red step-fret over a cream slip, worn at the shoulder.
        internal static Surface Jar()
        {
            Color clay = Hex("A85A34"), slip = Hex("D8C4A0"), black = Hex("2A1E18"), red = Hex("8A2A1A");
            return CanalKit.Bake("cenote-cantaro", 512, 256, 1.6f, .64f, (float u, float v, ref Texel t) =>
            {
                float grain = Surfaces.Fbm(u, v, 16, 8, 761, 4);
                Color c = Shade(clay, .82f + grain * .3f);
                float band = Mathf.Abs(v - .62f);
                if (band < .09f)
                {
                    c = Shade(slip, .9f + grain * .15f);
                    float x = Mathf.Repeat(u * 12, 1), y = (v - .53f) / .18f;
                    bool fret = (x < .5f ? y < .5f : y > .5f) ^ (Mathf.Abs(x - .5f) < .12f);
                    if (fret && Mathf.Abs(y - .5f) < .38f)
                        c = Shade(red, .9f + grain * .2f);
                }
                if (Mathf.Abs(band - .095f) < .012f)
                    c = black;
                float wear = S(.62f, .74f, Surfaces.Fbm(u, v, 10, 4, 762, 4));
                c = Mix(c, Shade(clay, .7f + grain * .3f), wear * .8f);
                t.Color = c;
                t.Height = grain * .0008f - wear * .0003f;
                t.Smoothness = .22f + (1 - wear) * .1f;
            });
        }

        // Caustics made the physical way: light through a rippled surface is refracted onto a plane and gathered,
        // so the network has bright filaments of varying width instead of a regular cell pattern.
        private static Texture2D caustics;

        internal static Texture2D Caustics()
        {
            if (caustics)
                return caustics;
            float started = Time.realtimeSinceStartup;
            const int n = 512;
            var height = new float[n * n];
            (int kx, int ky, float amplitude, float phase)[] waves =
            {
                (3, 1, 1, .3f), (-2, 4, .8f, 1.7f), (5, -2, .55f, 2.9f), (1, 6, .45f, .6f), (-4, -3, .5f, 4.1f), (7, 3, .3f, 2.2f), (-6, 5, .25f, 5.3f)
            };
            Parallel.For(0, n, y =>
            {
                for (int x = 0; x < n; x++)
                {
                    float u = (float)x / n, v = (float)y / n, h = 0;
                    foreach (var w in waves)
                        h += Mathf.Sin((w.kx * u + w.ky * v) * Mathf.PI * 2 + w.phase) * w.amplitude / Mathf.Sqrt(w.kx * w.kx + w.ky * w.ky);
                    h += (Surfaces.Fbm(u, v, 6, 6, 771, 3) - .5f) * .9f;
                    height[y * n + x] = h;
                }
            });
            var gx = new float[n * n];
            var gy = new float[n * n];
            double sum = 0;
            for (int y = 0; y < n; y++)
                for (int x = 0; x < n; x++)
                {
                    float dx = height[y * n + (x + 1) % n] - height[y * n + (x + n - 1) % n];
                    float dy = height[((y + 1) % n) * n + x] - height[((y + n - 1) % n) * n + x];
                    gx[y * n + x] = dx;
                    gy[y * n + x] = dy;
                    sum += dx * dx + dy * dy;
                }
            float scale = 11 / Mathf.Sqrt((float)(sum / (n * n)));
            var light = new float[n * n];
            for (int y = 0; y < n; y++)
                for (int x = 0; x < n; x++)
                {
                    float px = x + gx[y * n + x] * scale, py = y + gy[y * n + x] * scale;
                    int ix = Mathf.FloorToInt(px), iy = Mathf.FloorToInt(py);
                    float fx = px - ix, fy = py - iy;
                    int x0 = ((ix % n) + n) % n, y0 = ((iy % n) + n) % n, x1 = (x0 + 1) % n, y1 = (y0 + 1) % n;
                    light[y0 * n + x0] += (1 - fx) * (1 - fy);
                    light[y0 * n + x1] += fx * (1 - fy);
                    light[y1 * n + x0] += (1 - fx) * fy;
                    light[y1 * n + x1] += fx * fy;
                }
            var pixels = new Color32[n * n];
            Parallel.For(0, n, y =>
            {
                for (int x = 0; x < n; x++)
                {
                    float s = 0;
                    for (int j = -1; j <= 1; j++)
                        for (int i = -1; i <= 1; i++)
                            s += light[((y + j + n) % n) * n + (x + i + n) % n] * (i == 0 && j == 0 ? .25f : i == 0 || j == 0 ? .125f : .0625f);
                    float value = Mathf.Pow(Mathf.Clamp01((s - .85f) / 2.6f), .75f);
                    byte b = Surfaces.Byte(value);
                    pixels[y * n + x] = new Color32(b, b, b, 255);
                }
            });
            caustics = new Texture2D(n, n, TextureFormat.RGBA32, true, true)
            {
                name = "Cáusticas del cenote",
                wrapMode = TextureWrapMode.Repeat,
                filterMode = FilterMode.Trilinear,
                anisoLevel = 4
            };
            caustics.SetPixels32(pixels);
            caustics.Apply(true, true);
            Surfaces.BakeSeconds += Time.realtimeSinceStartup - started;
            return caustics;
        }

        // =====================================================================
        // Meshes
        // =====================================================================

        // An open cylinder for the sun beam with the shaft shader: v runs 0.06 at the roof to 0.55 at the floor so the
        // beam fades gently instead of vanishing; the radius wavers like the ragged opening.
        internal static Mesh Beam(int seed) => CanalKit.Cached($"cenote-haz-{seed}", () =>
        {
            var b = new CanalKit.MeshBuilder();
            const int sides = 40, rows = 8;
            for (int j = 0; j <= rows; j++)
            {
                float t = (float)j / rows;
                for (int i = 0; i <= sides; i++)
                {
                    float a = 2 * Mathf.PI * i / sides;
                    float r = 1 + (MeshKit.Noise3(new Vector3(Mathf.Cos(a) * 2, Mathf.Sin(a) * 2, seed), seed) - .5f) * .24f;
                    var n = new Vector3(Mathf.Cos(a), 0, Mathf.Sin(a));
                    b.Vertex(new Vector3(n.x * r, -t, n.z * r), n, new Vector2((float)i / sides, Mathf.Lerp(.06f, .55f, t)));
                }
            }
            for (int j = 0; j < rows; j++)
                for (int i = 0; i < sides; i++)
                {
                    int a = j * (sides + 1) + i, c = a + sides + 1;
                    b.Quad(a, a + 1, c + 1, c, b.Normals[a]);
                }
            return b.Build("haz");
        });

        // A small fish along +z: a spindle body with a forked tail and a dorsal fin, 0.2 m long before scaling.
        internal static Mesh Fish() => CanalKit.Cached("cenote-pez", () =>
        {
            var b = new CanalKit.MeshBuilder();
            const int rings = 9, sides = 8;
            for (int j = 0; j <= rings; j++)
            {
                float t = (float)j / rings, z = Mathf.Lerp(-.08f, .1f, t);
                float r = Mathf.Sin(Mathf.Pow(t, .8f) * Mathf.PI) * .022f + .001f;
                for (int i = 0; i <= sides; i++)
                {
                    float a = 2 * Mathf.PI * i / sides;
                    b.Vertex(new Vector3(Mathf.Cos(a) * r * .7f, Mathf.Sin(a) * r, z), new Vector2((float)i / sides, t));
                }
            }
            for (int j = 0; j < rings; j++)
                for (int i = 0; i < sides; i++)
                {
                    int a = j * (sides + 1) + i, c = a + sides + 1;
                    Vector3 mid = (b.Vertices[a] + b.Vertices[c + 1]) / 2;
                    b.Quad(a, a + 1, c + 1, c, new Vector3(mid.x, mid.y, 0));
                }
            void Fin(Vector3 p0, Vector3 p1, Vector3 p2)
            {
                int a = b.Vertex(p0, new Vector2(0, 0)), c = b.Vertex(p1, new Vector2(1, 0)), d = b.Vertex(p2, new Vector2(0, 1));
                b.Triangle(a, c, d, Vector3.right);
                int a2 = b.Vertex(p0, new Vector2(0, 0)), c2 = b.Vertex(p1, new Vector2(1, 0)), d2 = b.Vertex(p2, new Vector2(0, 1));
                b.Triangle(a2, c2, d2, Vector3.left);
            }
            Fin(new Vector3(0, 0, -.075f), new Vector3(0, .035f, -.125f), new Vector3(0, .004f, -.1f));
            Fin(new Vector3(0, 0, -.075f), new Vector3(0, -.035f, -.125f), new Vector3(0, -.004f, -.1f));
            Fin(new Vector3(0, .018f, .02f), new Vector3(0, .038f, -.02f), new Vector3(0, .015f, -.04f));
            return b.Build("pez");
        });

        // A flowstone curtain hanging from the wall: a folded sheet that narrows and thins toward its dripping hem.
        internal static Mesh Curtain(float angle, float top, float length, float width, int seed) =>
            CanalKit.Cached($"cenote-cortina-{seed}", () =>
            {
                var b = new CanalKit.MeshBuilder();
                const int across = 14, down = 10;
                var random = new System.Random(seed);
                float folds = 3 + (float)random.NextDouble() * 3, phase = (float)random.NextDouble() * 6;
                for (int j = 0; j <= down; j++)
                {
                    float t = (float)j / down, y = top - t * length * (1 - .25f * Mathf.Abs(Mathf.Sin(phase + j)) * t);
                    float span = width * (1 - .55f * t);
                    for (int i = 0; i <= across; i++)
                    {
                        float s = (float)i / across - .5f;
                        float a = angle + s * span / 14;
                        Vector3 wall = Wall(a, y);
                        Vector3 inward = (Axis(y) - wall).normalized;
                        float hang = .1f + .22f * Mathf.Abs(Mathf.Sin(s * folds * Mathf.PI + phase)) * (.4f + t);
                        b.Vertex(wall + inward * (hang + t * .15f), new Vector2(s * span, top - y));
                    }
                }
                for (int j = 0; j < down; j++)
                    for (int i = 0; i < across; i++)
                    {
                        int a = j * (across + 1) + i, c = a + across + 1;
                        Vector3 p = b.Vertices[a];
                        b.Quad(a, a + 1, c + 1, c, Axis(p.y) - p);
                    }
                return b.Build("cortina");
            });

        // A stalactite: a tapering cone with a couple of rings of growth, unit length pointing down.
        internal static Mesh Stalactite(int variant) => MeshKit.Lathe($"cenote-estalactita-{variant}", MeshKit.SmoothProfile(new[]
        {
            new Vector2(-1, .006f), new Vector2(-.82f, .07f + variant * .01f), new Vector2(-.55f, .2f), new Vector2(-.3f, .32f + variant * .03f),
            new Vector2(-.1f, .4f), new Vector2(0, .5f)
        }), 10);

        // Points where the wall overhangs (the bed above juts out), good places for stalactites to hang.
        internal static List<(Vector3 point, Vector3 inward)> Overhangs(int count, float minY, float maxY, Func<float, bool> angleOk, int seed)
        {
            var result = new List<(Vector3, Vector3)>();
            var random = new System.Random(seed);
            for (int tries = 0; tries < count * 30 && result.Count < count; tries++)
            {
                float a = (float)random.NextDouble() * Mathf.PI * 2;
                if (!angleOk(a))
                    continue;
                float y = minY + (float)random.NextDouble() * (maxY - minY);
                Vector3 here = Wall(a, y), above = Wall(a, y + .25f);
                Vector3 inward = (Axis(y) - here).normalized;
                if (Vector3.Dot(above - here, inward) < .08f)
                    continue;
                result.Add((above + inward * .02f, inward));
            }
            return result;
        }
    }
}
