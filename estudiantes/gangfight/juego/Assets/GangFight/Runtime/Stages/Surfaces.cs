using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using UnityEngine;

namespace GangFight
{
    // A tileable PBR surface: albedo with smoothness in alpha, a tangent-space normal map and optional
    // metal and emission layers. Visuals.Surface turns it into a material.
    internal sealed class Surface
    {
        public Texture2D Albedo, Normal, Mask, Emission;
        // Multiplies the albedo: neutral bakes are shared and colored per material.
        public Color Tint = Color.white;
        public bool Metal => Mask != null;
        public bool Glows => Emission != null;

        public Surface Tinted(Color tint) => new() { Albedo = Albedo, Normal = Normal, Mask = Mask, Emission = Emission, Tint = tint };
    }

    // What a recipe writes for one texel. Height is in metres; colors are sRGB like Visuals.Hex.
    internal struct Texel
    {
        public Color Color, Glow;
        public float Height, Smoothness, Metallic;
    }

    // Procedural materials. Every texel is computed in parallel from tileable noise, and normals come
    // from the height field, so cracks, joints, grain and chips catch the light.
    internal static class Surfaces
    {
        internal delegate void Recipe(float u, float v, ref Texel texel);
        private static readonly Dictionary<string, Surface> cache = new();

        // With --gf-profile, every bake reports its cost.
        internal static readonly bool Profile = Array.IndexOf(Environment.GetCommandLineArgs(), "--gf-profile") >= 0;
        internal static float BakeSeconds;

        // While true, bakes run on a worker thread and their textures fill in when they finish (Pump), so a stage can be
        // built without stopping the game for its textures. The title's tour builds every stage this way as the game opens
        // and changes stage behind a still picture; nothing reads these textures back, only materials sample them. A stage
        // built the usual way that asks for a surface still on its way bakes it on the spot, as it always did.
        internal static bool Deferred;

        private sealed class Pixels
        {
            public Color32[] Albedo, Normals, Mask, Emission;
            public float Seconds;
        }

        // A bake on its way. Taken: a stage built the usual way needed it at once and baked it itself.
        private sealed class Job
        {
            public Surface Surface;
            public string Key;
            public Func<ParallelOptions, Pixels> Work;
            public Task<Pixels> Task;
            public volatile bool Taken;
        }

        private static readonly List<Job> pending = new();
        // The albedo of every surface still on its way: a surface is ready once its albedo is not here.
        private static readonly Dictionary<Texture2D, Job> baking = new();
        // Background bakes go one after another, on half the cores: the frames keep drawing meanwhile.
        private static Task queue = Task.CompletedTask;
        private static TaskCompletionSource<bool> gate;
        private static readonly ParallelOptions Everything = new(),
            Background = new() { MaxDegreeOfParallelism = Math.Max(1, Environment.ProcessorCount / 2) };
        // The surfaces still on their way that were asked for since TrackNeeds, and what waits for which (WhenReady).
        private static List<Texture2D> needs;
        private static readonly List<(List<Texture2D> Needs, Action Then)> waiting = new();

        internal static Surface Bake(string key, int size, float metres, Recipe recipe, bool metal = false,
            bool glow = false, bool tile = true)
        {
            if (cache.TryGetValue(key, out Surface found) && found.Albedo)
            {
                if (baking.TryGetValue(found.Albedo, out Job queued))
                {
                    if (Deferred)
                        needs?.Add(found.Albedo);
                    else
                        Take(queued);
                }
                return found;
            }
            Pixels now = Deferred ? null : Compute(size, metres, recipe, metal, glow, tile, Everything);
            TextureWrapMode wrap = tile ? TextureWrapMode.Repeat : TextureWrapMode.Clamp;
            var surface = new Surface
            {
                Albedo = Blank(size, false, wrap, key + " color"),
                Normal = Blank(size, true, wrap, key + " normal"),
                Mask = metal ? Blank(size, true, wrap, key + " metal") : null,
                Emission = glow ? Blank(size, false, wrap, key + " glow") : null
            };
            cache[key] = surface;
            if (now != null)
            {
                Fill(surface, key, now);
                return surface;
            }
            var job = new Job { Surface = surface, Key = key, Work = options => Compute(size, metres, recipe, metal, glow, tile, options) };
            job.Task = queue.ContinueWith(_ => job.Taken ? null : job.Work(Background), TaskScheduler.Default);
            queue = job.Task;
            pending.Add(job);
            baking[surface.Albedo] = job;
            needs?.Add(surface.Albedo);
            return surface;
        }

        // A stage built the usual way cannot wait its turn: it bakes the surface now, on every core, and the worker skips it.
        private static void Take(Job job)
        {
            job.Taken = true;
            pending.Remove(job);
            baking.Remove(job.Surface.Albedo);
            Fill(job.Surface, job.Key, job.Work(Everything));
            RunWaiting();
        }

        // Background bakes wait until Release: the stages built ahead of time as the game opens do not then compete with
        // their own textures for the processor.
        internal static void Hold()
        {
            if (gate != null)
                return;
            TaskCompletionSource<bool> opened = gate = new TaskCompletionSource<bool>();
            queue = queue.ContinueWith(_ => (Task)opened.Task, TaskScheduler.Default).Unwrap();
        }

        internal static void Release()
        {
            gate?.TrySetResult(true);
            gate = null;
        }

        // Starts noting which of the surfaces asked for are still on their way (see Needs).
        internal static void TrackNeeds() => needs = new List<Texture2D>();

        // The surfaces noted so far (all of those on their way if nothing is being noted); `stop` ends the noting.
        internal static List<Texture2D> Needs(bool stop)
        {
            var list = new List<Texture2D>(needs ?? (IEnumerable<Texture2D>)baking.Keys);
            if (stop)
                needs = null;
            return list;
        }

        internal static bool Ready(List<Texture2D> list)
        {
            foreach (Texture2D albedo in list)
                if (baking.ContainsKey(albedo))
                    return false;
            return true;
        }

        // Runs `then` once every surface in `list` has its textures: now, or when the last one fills in (Pump).
        internal static void WhenReady(List<Texture2D> list, Action then)
        {
            if (Ready(list))
                then();
            else
                waiting.Add((list, then));
        }

        // Fills the textures of the background bakes that finished, a few milliseconds' worth per frame, and runs whatever
        // was waiting for them (Atmosphere takes a stage's reflections then).
        internal static void Pump()
        {
            if (pending.Count == 0)
                return;
            var clock = System.Diagnostics.Stopwatch.StartNew();
            // They finish in order: stop at the first one still running.
            while (pending.Count > 0 && pending[0].Task.IsCompleted && clock.ElapsedMilliseconds < 5)
            {
                Job job = pending[0];
                pending.RemoveAt(0);
                Finish(job);
            }
            RunWaiting();
        }

        private static void RunWaiting()
        {
            for (int i = 0; i < waiting.Count; i++)
                if (Ready(waiting[i].Needs))
                {
                    Action then = waiting[i].Then;
                    waiting.RemoveAt(i--);
                    then();
                }
        }

        private static void Finish(Job job)
        {
            baking.Remove(job.Surface.Albedo);
            if (job.Task.IsFaulted)
            {
                Debug.LogException(job.Task.Exception);
                return;
            }
            // A texture can only be gone if the game is closing.
            if (job.Surface.Albedo && job.Task.Result != null)
                Fill(job.Surface, job.Key, job.Task.Result);
        }

        private static void Fill(Surface surface, string key, Pixels pixels)
        {
            float started = Time.realtimeSinceStartup;
            Put(surface.Albedo, pixels.Albedo);
            Put(surface.Normal, pixels.Normals);
            if (surface.Mask)
                Put(surface.Mask, pixels.Mask);
            if (surface.Emission)
                Put(surface.Emission, pixels.Emission);
            float spent = pixels.Seconds + Time.realtimeSinceStartup - started;
            BakeSeconds += spent;
            if (Profile)
                Debug.Log($"GANGFIGHT_BAKE {spent * 1000:F0}ms {surface.Albedo.width} {key}");
        }

        // Every texel of the recipe, its normal map from the height field, and the optional metal and glow layers.
        private static Pixels Compute(int size, float metres, Recipe recipe, bool metal, bool glow, bool tile, ParallelOptions options)
        {
            var clock = System.Diagnostics.Stopwatch.StartNew();
            int count = size * size;
            var albedo = new Color32[count];
            var mask = metal ? new Color32[count] : null;
            var emission = glow ? new Color32[count] : null;
            var height = new float[count];
            Parallel.For(0, size, options, y =>
            {
                float v = (y + .5f) / size;
                var texel = new Texel();
                for (int x = 0; x < size; x++)
                {
                    float u = (x + .5f) / size;
                    texel.Color = Color.gray;
                    texel.Glow = Color.black;
                    texel.Height = 0;
                    texel.Smoothness = .3f;
                    texel.Metallic = 0;
                    recipe(u, v, ref texel);
                    int i = y * size + x;
                    Color c = texel.Color;
                    albedo[i] = new Color32(Byte(c.r), Byte(c.g), Byte(c.b), Byte(metal ? 1 : texel.Smoothness));
                    if (metal)
                        mask[i] = new Color32(Byte(texel.Metallic), 255, 0, Byte(texel.Smoothness));
                    if (glow)
                        emission[i] = new Color32(Byte(texel.Glow.r), Byte(texel.Glow.g), Byte(texel.Glow.b), 255);
                    height[i] = texel.Height;
                }
            });
            // Slope of the height field: two texels apart, in metres.
            float scale = size / (2 * metres);
            var normals = new Color32[count];
            Parallel.For(0, size, options, y =>
            {
                int up = tile ? (y + 1) % size : Math.Min(size - 1, y + 1);
                int down = tile ? (y - 1 + size) % size : Math.Max(0, y - 1);
                for (int x = 0; x < size; x++)
                {
                    int right = tile ? (x + 1) % size : Math.Min(size - 1, x + 1);
                    int left = tile ? (x - 1 + size) % size : Math.Max(0, x - 1);
                    float dx = (height[y * size + right] - height[y * size + left]) * scale;
                    float dy = (height[up * size + x] - height[down * size + x]) * scale;
                    float inverse = 1 / Mathf.Sqrt(dx * dx + dy * dy + 1);
                    normals[y * size + x] = new Color32(Byte(-dx * inverse * .5f + .5f), Byte(-dy * inverse * .5f + .5f),
                        Byte(inverse * .5f + .5f), 255);
                }
            });
            return new Pixels { Albedo = albedo, Normals = normals, Mask = mask, Emission = emission, Seconds = (float)clock.Elapsed.TotalSeconds };
        }

        // A texture for a surface, filled when its bake finishes.
        private static Texture2D Blank(int size, bool linear, TextureWrapMode wrap, string name) =>
            new(size, size, TextureFormat.RGBA32, true, linear)
            {
                name = name,
                wrapMode = wrap,
                filterMode = FilterMode.Trilinear,
                anisoLevel = 8
            };

        private static void Put(Texture2D texture, Color32[] pixels)
        {
            texture.SetPixels32(pixels);
            texture.Apply(true, true);
        }

        internal static byte Byte(float value) => (byte)(Mathf.Clamp01(value) * 255 + .5f);

        // ---------- Noise (tileable over the unit square) ----------
        private static readonly float[] GradientX = new float[256], GradientY = new float[256];

        static Surfaces()
        {
            for (int i = 0; i < 256; i++)
            {
                float angle = i * 2.39996323f;
                GradientX[i] = Mathf.Cos(angle);
                GradientY[i] = Mathf.Sin(angle);
            }
        }

        internal static uint HashBits(int x, int y, int seed)
        {
            unchecked
            {
                uint h = (uint)(x * 374761393 + y * 668265263 + seed * 982451653);
                h = (h ^ (h >> 13)) * 1274126177;
                return h ^ (h >> 16);
            }
        }

        internal static float Hash(int x, int y, int seed) => (HashBits(x, y, seed) & 0xFFFFFF) / (float)0xFFFFFF;

        private static int Floor(float x)
        {
            int i = (int)x;
            return x < i ? i - 1 : i;
        }

        // Gradient noise in about [-1, 1], periodic over px by py cells.
        internal static float Perlin(float x, float y, int px, int py, int seed)
        {
            int ix = Floor(x), iy = Floor(y);
            float fx = x - ix, fy = y - iy;
            int x0 = ix % px, y0 = iy % py;
            if (x0 < 0)
                x0 += px;
            if (y0 < 0)
                y0 += py;
            int x1 = x0 + 1 == px ? 0 : x0 + 1, y1 = y0 + 1 == py ? 0 : y0 + 1;
            uint h00 = HashBits(x0, y0, seed) & 255, h10 = HashBits(x1, y0, seed) & 255;
            uint h01 = HashBits(x0, y1, seed) & 255, h11 = HashBits(x1, y1, seed) & 255;
            float n00 = GradientX[h00] * fx + GradientY[h00] * fy;
            float n10 = GradientX[h10] * (fx - 1) + GradientY[h10] * fy;
            float n01 = GradientX[h01] * fx + GradientY[h01] * (fy - 1);
            float n11 = GradientX[h11] * (fx - 1) + GradientY[h11] * (fy - 1);
            float ux = fx * fx * fx * (fx * (fx * 6 - 15) + 10), uy = fy * fy * fy * (fy * (fy * 6 - 15) + 10);
            float a = n00 + (n10 - n00) * ux, b = n01 + (n11 - n01) * ux;
            return (a + (b - a) * uy) * 1.41f;
        }

        // Fractal noise in [0, 1]; cx and cy are the cells across the tile for the first octave.
        internal static float Fbm(float u, float v, int cx, int cy, int seed, int octaves = 4, float gain = .5f)
        {
            float sum = 0, amplitude = 1, total = 0;
            for (int o = 0; o < octaves; o++)
            {
                int px = cx << o, py = cy << o;
                sum += Perlin(u * px, v * py, px, py, seed + o * 131) * amplitude;
                total += amplitude;
                amplitude *= gain;
            }
            float value = sum / total * .5f + .5f;
            return value < 0 ? 0 : value > 1 ? 1 : value;
        }

        internal static float Fbm(float u, float v, int cells, int seed, int octaves = 4) => Fbm(u, v, cells, cells, seed, octaves);

        // Sharp creases where the noise crosses zero: rock seams, cracks and veins.
        internal static float Ridged(float u, float v, int cx, int cy, int seed, int octaves = 3)
        {
            float sum = 0, amplitude = 1, total = 0;
            for (int o = 0; o < octaves; o++)
            {
                int px = cx << o, py = cy << o;
                float n = Perlin(u * px, v * py, px, py, seed + o * 71);
                sum += (1 - (n < 0 ? -n : n)) * amplitude;
                total += amplitude;
                amplitude *= .5f;
            }
            return sum / total;
        }

        // Tileable Worley noise: distances to the nearest and second nearest feature, in cell units.
        internal static void Cells(float u, float v, int cx, int cy, int seed, out float f1, out float f2, out uint id,
            out Vector2 offset)
        {
            float x = u * cx, y = v * cy;
            int ix = Floor(x), iy = Floor(y);
            float d1 = 81, d2 = 81, ox = 0, oy = 0;
            id = 0;
            for (int j = -1; j <= 1; j++)
            {
                int gy = iy + j, wy = gy % cy;
                if (wy < 0)
                    wy += cy;
                for (int i = -1; i <= 1; i++)
                {
                    int gx = ix + i, wx = gx % cx;
                    if (wx < 0)
                        wx += cx;
                    uint h = HashBits(wx, wy, seed);
                    float dx = gx + .15f + (h & 1023) * (.7f / 1023) - x, dy = gy + .15f + ((h >> 10) & 1023) * (.7f / 1023) - y;
                    float d = dx * dx + dy * dy;
                    if (d < d1)
                    {
                        d2 = d1;
                        d1 = d;
                        id = h;
                        ox = dx;
                        oy = dy;
                    }
                    else if (d < d2)
                        d2 = d;
                }
            }
            f1 = Mathf.Sqrt(d1);
            f2 = Mathf.Sqrt(d2);
            offset = new Vector2(ox, oy);
        }

        internal static float Smooth(float a, float b, float x)
        {
            float t = Mathf.Clamp01((x - a) / (b - a));
            return t * t * (3 - 2 * t);
        }

        private static Color Mix(Color a, Color b, float t) => Color.LerpUnclamped(a, b, Mathf.Clamp01(t));
        // Color to apply over a bake made with a neutral gray of the given value.
        private static Color Over(Color tone, float neutral) => new(tone.r / neutral, tone.g / neutral, tone.b / neutral, 1);
        private static Color Shade(Color c, float k) => new(c.r * k, c.g * k, c.b * k, 1);
        private static float Unit(uint h, int shift) => ((h >> shift) & 255) / 255f;

        // ---------- Recipes ----------

        // Cast concrete: aggregate grain, pores, stains and hairline cracks.
        public static Surface Concrete(Color tone, int seed = 1, float stains = .5f, float cracks = .5f, float metres = 3) =>
            ConcreteBake(seed % 4, Mathf.Round(stains * 4) / 4, Mathf.Round(cracks * 4) / 4, metres).Tinted(Over(tone, .9f));

        private static Surface ConcreteBake(int seed, float stains, float cracks, float metres)
        {
            Color tone = new(.9f, .9f, .9f);
            return Bake($"concrete-{seed}-{stains:F2}-{cracks:F2}-{metres:F1}", 512, metres, (float u, float v, ref Texel t) =>
            {
                float broad = Fbm(u, v, 4, seed, 5);
                float grain = Fbm(u, v, 48, seed + 1, 2);
                Cells(u, v, 40, 40, seed + 2, out float pf1, out _, out uint pid, out _);
                float pore = (pid & 7) == 0 ? 1 - Smooth(.05f, .14f, pf1) : 0;
                float stain = Smooth(.5f, .8f, Fbm(u, v, 3, seed + 3, 4)) * stains;
                Cells(u, v, 5, 5, seed + 4, out float f1, out float f2, out _, out _);
                float crack = (1 - Smooth(0, .035f, f2 - f1)) * Smooth(.55f, .7f, Fbm(u, v, 6, seed + 5, 3)) * cracks;
                Color c = Shade(tone, .8f + broad * .3f) * (.93f + grain * .14f);
                c = Mix(c, Shade(c, .62f), stain * .7f);
                c = Mix(c, Shade(c, .45f), pore * .8f + crack * .85f);
                t.Color = c;
                t.Height = broad * .004f + grain * .0006f - pore * .0015f - crack * .0025f;
                t.Smoothness = .14f + stain * .16f + grain * .06f;
            });
        }

        // Painted plaster on a wall: brush texture, water streaks running down and bare patches.
        public static Surface Plaster(Color paint, Color under, int seed = 3, float wear = .4f, float metres = 3) =>
            PlasterBake(seed % 3, Mathf.Round(wear * 4) / 4, metres).Tinted(Over(paint, .92f));

        private static Surface PlasterBake(int seed, float wear, float metres)
        {
            Color paint = new(.92f, .92f, .92f), under = new(.66f, .64f, .62f);
            return Bake($"plaster-{seed}-{wear:F2}-{metres:F1}", 512, metres, (float u, float v, ref Texel t) =>
            {
                float lumps = Fbm(u, v, 6, seed, 5);
                float brush = Fbm(u, v, 3, 40, seed + 1, 3);
                float streak = Fbm(u, v, 24, 2, seed + 2, 3);
                float bare = Smooth(.62f - wear * .2f, .66f - wear * .2f, Fbm(u, v, 4, seed + 3, 5));
                Color c = Shade(paint, .88f + lumps * .2f + (brush - .5f) * .08f);
                c = Mix(c, Shade(c, .7f), Smooth(.55f, .9f, streak) * (1 - v) * .8f);
                c = Mix(c, Shade(under, .85f + lumps * .3f), bare);
                t.Color = c;
                t.Height = lumps * .003f + brush * .0006f + (1 - bare) * .0012f;
                t.Smoothness = Mathf.Lerp(.32f, .12f, bare);
            });
        }

        // Red waterproof roof coating with repair patches, peeling and optional puddles.
        public static Surface RoofCoat(Color coat, Color concrete, int seed = 5, float puddles = .4f, float metres = 6) =>
            Bake($"roofcoat-{coat}-{concrete}-{seed}-{puddles:F2}", 512, metres, (float u, float v, ref Texel t) =>
            {
                float broad = Fbm(u, v, 3, seed, 5);
                float grain = Fbm(u, v, 64, seed + 1, 2);
                float strokes = Fbm(u, v, 6, 48, seed + 2, 3);
                Cells(u, v, 4, 4, seed + 3, out float f1, out float f2, out uint id, out _);
                bool patch = (id & 7) == 0;
                float patchEdge = (1 - Smooth(0, .02f, f2 - f1)) * .5f;
                float peel = Smooth(.7f, .74f, Fbm(u, v, 5, seed + 4, 5));
                float wet = Smooth(.62f, .66f, 1 - Fbm(u, v, 2, seed + 5, 4)) * puddles;
                Color c = Shade(coat, .8f + broad * .3f + (strokes - .5f) * .12f);
                if (patch)
                    c = Shade(Mix(c, new Color(.7f, .36f, .28f), .2f), 1.04f);
                c = Mix(c, Shade(c, .78f), patchEdge * .5f);
                c = Mix(c, Shade(concrete, .8f + grain * .3f), peel);
                c = Mix(c, Shade(c, .55f), Smooth(.4f, .1f, broad) * .5f);
                c = Mix(c, Shade(c, .55f), wet);
                t.Color = c;
                t.Height = (1 - peel) * .0015f + strokes * .0004f + grain * .0003f - patchEdge * .0008f;
                t.Height = Mathf.Lerp(t.Height, .0006f, wet);
                t.Smoothness = Mathf.Lerp(.34f + grain * .1f - peel * .2f, .93f, wet);
            });

        // Wooden planks along u: grain, knots, gaps, nails and an optional chipped paint coat.
        public static Surface Planks(Color light, Color dark, int planks = 6, int seed = 7, Color? paint = null,
            float wear = .35f, float metres = 2) => paint.HasValue
            ? PlanksBake(light, dark, planks, seed, true, wear, metres).Tinted(Over(paint.Value, .92f))
            : PlanksBake(light, dark, planks, seed, false, wear, metres);

        private static Surface PlanksBake(Color light, Color dark, int planks, int seed, bool painted, float wear, float metres)
        {
            Color? paint = painted ? new Color(.92f, .92f, .92f) : null;
            return Bake($"planks-{light}-{dark}-{planks}-{seed}-{painted}-{wear:F2}-{metres:F1}", 512, metres, (float u, float v, ref Texel t) =>
            {
                float row = v * planks;
                int index = Mathf.FloorToInt(row);
                float across = row - index;
                uint h = HashBits(index, 0, seed);
                float shift = Unit(h, 0), tint = Unit(h, 8);
                float along = Mathf.Repeat(u + shift, 1);
                int pieces = 1 + (int)(h >> 24 & 1);
                float joint = Mathf.Repeat(along * pieces, 1);
                float grain = Fbm(along, v, 2, planks * 12, seed + index, 4);
                float rings = Mathf.Sin((grain * 14 + across * 3 + tint * 6) * Mathf.PI) * .5f + .5f;
                Cells(along, across / planks + index / (float)planks, 3, planks, seed + 9, out float kd, out _, out uint kid, out _);
                float knot = (kid & 3) == 0 ? 1 - Smooth(.05f, .2f, kd) : 0;
                Color wood = Mix(dark, light, .35f + rings * .35f + (tint - .5f) * .3f - knot * .5f);
                float gap = Smooth(.0f, .035f, Mathf.Min(across, 1 - across)) * Smooth(0, .006f * pieces, Mathf.Min(joint, 1 - joint));
                float nailU = Mathf.Min(Mathf.Abs(joint - .012f), Mathf.Abs(joint - .988f)) * metres / pieces;
                float nailV = Mathf.Min(Mathf.Abs(across - .25f), Mathf.Abs(across - .75f)) * metres / planks;
                float nail = 1 - Smooth(.004f, .007f, Mathf.Sqrt(nailU * nailU + nailV * nailV));
                float scuff = Fbm(u, v, 8, seed + 3, 3);
                t.Color = Shade(wood, .55f + .45f * gap) * (.92f + scuff * .16f);
                t.Height = gap * .004f + grain * .0006f - knot * .0005f;
                t.Smoothness = .2f + rings * .08f;
                if (paint.HasValue)
                {
                    float chip = Smooth(.6f - wear * .3f, .64f - wear * .3f, Fbm(u, v, 6, seed + 4, 5) + (1 - gap) * .25f);
                    Color coat = Shade(paint.Value, .9f + scuff * .15f);
                    t.Color = Mix(Shade(coat, .6f + .4f * gap), t.Color, chip);
                    t.Height += (1 - chip) * .0008f;
                    t.Smoothness = Mathf.Lerp(.42f, t.Smoothness, chip);
                }
                if (nail > 0)
                {
                    t.Color = Mix(t.Color, new Color(.32f, .3f, .3f), nail);
                    t.Smoothness = Mathf.Lerp(t.Smoothness, .55f, nail);
                    t.Height += nail * .0006f;
                }
            });
        }

        // Dressed stone blocks in courses, with chamfered edges, mortar, moss and lichen.
        public static Surface Masonry(Color stone, Color mortar, int rows = 4, int seed = 11, float moss = .4f,
            Color? mossColor = null, float pits = .5f, float metres = 2.4f) =>
            Bake($"masonry-{stone}-{mortar}-{rows}-{seed}-{moss:F2}-{mossColor}-{pits:F2}", 512, metres, (float u, float v, ref Texel t) =>
            {
                float course = v * rows;
                int r = Mathf.FloorToInt(course);
                float inRow = course - r;
                uint rowHash = HashBits(r, 3, seed);
                int blocks = 2 + (int)(rowHash % 3);
                float x = Mathf.Repeat(u + Unit(rowHash, 4), 1) * blocks;
                int b = Mathf.FloorToInt(x);
                float inBlock = x - b;
                uint blockHash = HashBits(b, r, seed + 1);
                float edgeU = Mathf.Min(inBlock, 1 - inBlock) * metres / blocks;
                float edgeV = Mathf.Min(inRow, 1 - inRow) * metres / rows;
                float edge = Mathf.Min(edgeU, edgeV);
                float joint = Smooth(.004f, .012f, edge);
                float bevel = Smooth(.004f, .03f, edge);
                float surface = Fbm(u, v, 10, seed + 2, 5);
                float pit = Smooth(.66f, .74f, Fbm(u, v, 24, seed + 3, 2)) * pits;
                float tint = Unit(blockHash, 0) - .5f;
                Color c = Shade(stone, .86f + tint * .22f + (surface - .5f) * .3f);
                c = Mix(c, Shade(c, .6f), pit);
                float green = Smooth(.5f, .75f, Fbm(u, v, 5, seed + 4, 4) + (1 - joint) * .35f + (1 - inRow) * .15f) * moss;
                c = Mix(c, mossColor ?? new Color(.27f, .38f, .2f), green * .85f);
                Cells(u, v, 18, 18, seed + 5, out float lf, out _, out uint lid, out _);
                float lichen = (lid & 7) == 0 ? (1 - Smooth(.2f, .35f, lf)) * .5f : 0;
                c = Mix(c, new Color(.78f, .76f, .62f), lichen * (1 - green));
                c = Mix(Shade(mortar, .8f + surface * .3f), c, joint);
                t.Color = c;
                t.Height = bevel * .012f + surface * .004f - pit * .0015f + green * .001f;
                t.Smoothness = Mathf.Lerp(.08f, .26f + surface * .1f, joint) - green * .12f;
            });

        // Natural rock face: facets, seams and optional strata or vesicles.
        public static Surface Rock(Color tone, Color seams, int seed = 13, float strata = 0, float vesicles = 0, float metres = 4,
            Color? moss = null, float mossAmount = 0) =>
            Bake($"rock-{tone}-{seams}-{seed}-{strata:F2}-{vesicles:F2}-{moss}-{mossAmount:F2}", 512, metres, (float u, float v, ref Texel t) =>
            {
                Cells(u, v, 6, 6, seed, out float f1, out float f2, out uint id, out _);
                float facet = Smooth(0, .4f, f2 - f1);
                float broad = Fbm(u, v, 4, seed + 1, 5);
                float detail = Fbm(u, v, 32, seed + 2, 3);
                float ridge = Ridged(u, v, 5, 5, seed + 3, 4);
                float band = strata > 0 ? Mathf.Sin((v * 14 + broad * 1.6f) * Mathf.PI * 2) * .5f + .5f : 0;
                Cells(u, v, 60, 60, seed + 4, out float vf, out _, out uint vid, out _);
                float hole = (vid & 3) == 0 ? (1 - Smooth(.12f, .3f, vf)) * vesicles : 0;
                Color c = Shade(tone, .75f + broad * .35f + (Unit(id, 0) - .5f) * .15f);
                c = Mix(c, Shade(seams, .9f), (1 - facet) * .32f + Smooth(.82f, .95f, ridge) * .35f);
                c = Mix(c, Shade(c, .78f + band * .3f), strata);
                c = Mix(c, Shade(c, .4f), hole);
                if (moss.HasValue && mossAmount > 0)
                    c = Mix(c, moss.Value, Smooth(.55f, .7f, Fbm(u, v, 6, seed + 6, 4) + (1 - facet) * .2f) * mossAmount);
                t.Color = c * (.92f + detail * .16f);
                t.Height = facet * .02f + broad * .05f + detail * .004f - Smooth(.82f, .95f, ridge) * .012f - hole * .006f + band * strata * .01f;
                t.Smoothness = .14f + detail * .1f + (1 - facet) * .05f;
            });

        // Volcanic tezontle: porous red-brown stone used on colonial buildings.
        public static Surface Tezontle(int seed = 17, float metres = 2.4f) =>
            Masonry(new Color(.47f, .2f, .16f), new Color(.62f, .58f, .52f), 4, seed, .1f, new Color(.25f, .3f, .18f), 1.4f, metres);

        // Glazed Talavera tiles: cobalt patterns over a creamy glaze, grout and fine crazing.
        public static Surface Talavera(Color blue, Color accent, int seed = 19, int tiles = 4, float metres = 1.2f) =>
            Bake($"talavera-{blue}-{accent}-{seed}-{tiles}", 512, metres, (float u, float v, ref Texel t) =>
            {
                float x = u * tiles, y = v * tiles;
                int tx = Mathf.FloorToInt(x), ty = Mathf.FloorToInt(y);
                float lx = x - tx - .5f, ly = y - ty - .5f;
                float grout = Mathf.Max(Mathf.Abs(lx), Mathf.Abs(ly));
                float inside = 1 - Smooth(.47f, .485f, grout);
                float bevel = 1 - Smooth(.43f, .485f, grout);
                // Pattern in tile coordinates: rosette, quarter circles at corners and a dotted ring.
                float r = Mathf.Sqrt(lx * lx + ly * ly), a = Mathf.Atan2(ly, lx);
                float petals = r - (.2f + .09f * Mathf.Cos(a * 8));
                float rosette = 1 - Smooth(-.01f, .01f, petals);
                float core = 1 - Smooth(.05f, .065f, r);
                float corner = Mathf.Sqrt((.5f - Mathf.Abs(lx)) * (.5f - Mathf.Abs(lx)) + (.5f - Mathf.Abs(ly)) * (.5f - Mathf.Abs(ly)));
                float arc = 1 - Smooth(.012f, .022f, Mathf.Abs(corner - .22f));
                float leaf = 1 - Smooth(-.01f, .01f, corner - .12f);
                float ring = 1 - Smooth(.008f, .018f, Mathf.Abs(r - .34f));
                float dots = 1 - Smooth(.015f, .025f, Mathf.Abs(Mathf.Repeat(a / (Mathf.PI * 2) * 16, 1) - .5f) * r * .4f + Mathf.Abs(r - .34f));
                float ink = Mathf.Max(rosette * (1 - core), Mathf.Max(arc, Mathf.Max(leaf, Mathf.Max(ring * .0f, dots))));
                float wobble = Fbm(u, v, 16, seed, 3);
                Color glaze = Shade(new Color(.96f, .94f, .86f), .95f + wobble * .08f);
                Color c = Mix(glaze, Shade(blue, .85f + wobble * .3f), ink);
                c = Mix(c, accent, core);
                Cells(u, v, 30, 30, seed + 2, out float cf1, out float cf2, out _, out _);
                float craze = (1 - Smooth(0, .03f, cf2 - cf1)) * .25f;
                c = Mix(c, Shade(c, .75f), craze);
                c = Mix(Shade(new Color(.55f, .53f, .5f), .8f + wobble * .3f), c, inside);
                t.Color = c;
                t.Height = bevel * .003f + inside * .001f;
                t.Smoothness = Mathf.Lerp(.15f, .88f - craze * .2f, inside);
            });

        // Painted steel with chipped paint, rust blooms and rivets. Uses the metal layer.
        public static Surface PaintedMetal(Color paint, int seed = 23, float wear = .35f, float rust = .3f, float rivets = 0,
            float metres = 2, int size = 256) =>
            Bake($"metal-{paint}-{seed}-{wear:F2}-{rust:F2}-{rivets:F2}-{size}", size, metres, (float u, float v, ref Texel t) =>
            {
                float peel = Fbm(u, v, 5, seed, 5);
                float orange = Fbm(u, v, 40, seed + 1, 2);
                float chip = Smooth(.66f - wear * .25f, .69f - wear * .25f, peel);
                float bloom = Smooth(.58f - rust * .3f, .75f - rust * .3f, peel + Fbm(u, v, 12, seed + 2, 3) * .2f) * rust;
                float drip = Smooth(.6f, .85f, Fbm(u, v, 20, 2, seed + 3, 3)) * rust * Smooth(.2f, .9f, peel);
                Color c = Shade(paint, .92f + (orange - .5f) * .06f);
                float metallic = 0, smooth = .48f + orange * .06f;
                Color rustColor = Mix(new Color(.42f, .2f, .09f), new Color(.6f, .33f, .14f), orange);
                c = Mix(c, rustColor, Mathf.Max(bloom, drip * .6f));
                smooth = Mathf.Lerp(smooth, .22f, Mathf.Max(bloom, drip * .5f));
                c = Mix(c, new Color(.56f, .57f, .58f), chip);
                metallic = chip;
                smooth = Mathf.Lerp(smooth, .62f, chip);
                float bump = 0;
                if (rivets > 0)
                {
                    float gx = Mathf.Repeat(u * rivets, 1) - .5f, gy = Mathf.Repeat(v * 2, 1) - .5f;
                    float d = Mathf.Sqrt(gx * gx / (rivets * rivets) * 4 + gy * gy * 4) * metres;
                    bump = 1 - Smooth(.006f, .012f, d);
                    c = Mix(c, Shade(c, 1.1f), bump * .4f);
                }
                t.Color = c;
                t.Metallic = metallic;
                t.Smoothness = smooth;
                t.Height = (1 - chip) * .0006f + bloom * .0004f + bump * .004f + orange * .0002f;
            }, metal: true);

        // Bare brushed metal, for poles, trusses and machinery.
        public static Surface Steel(Color tone, int seed = 29, float grime = .3f, float metres = 1.5f) =>
            Bake($"steel-{tone}-{seed}-{grime:F2}", 256, metres, (float u, float v, ref Texel t) =>
            {
                float brushed = Fbm(u, v, 2, 64, seed, 3);
                float dirt = Smooth(.5f, .8f, Fbm(u, v, 4, seed + 1, 4)) * grime;
                t.Color = Mix(Shade(tone, .92f + brushed * .12f), Shade(tone, .45f), dirt);
                t.Metallic = 1 - dirt * .7f;
                t.Smoothness = .7f - dirt * .4f + brushed * .08f;
                t.Height = brushed * .0003f;
            }, metal: true);

        // Ground: soil, grass tufts, pebbles and leaf litter, mixed by noise.
        public static Surface Ground(Color soil, Color grass, int seed = 31, float grassAmount = .5f, float litter = .3f,
            Color? leaves = null, float metres = 4) =>
            Bake($"ground-{soil}-{grass}-{seed}-{grassAmount:F2}-{litter:F2}-{leaves}", 512, metres, (float u, float v, ref Texel t) =>
            {
                float broad = Fbm(u, v, 4, seed, 5);
                float fine = Fbm(u, v, 64, seed + 1, 2);
                float blades = Fbm(u, v, 160, 40, seed + 2, 2);
                float cover = Smooth(.5f - grassAmount * .4f, .62f - grassAmount * .4f, broad + fine * .2f);
                Cells(u, v, 36, 36, seed + 3, out float pf, out _, out uint pid, out _);
                float pebble = (pid & 3) == 0 ? 1 - Smooth(.18f, .3f, pf) : 0;
                Cells(u, v, 22, 22, seed + 4, out float lf, out _, out uint lid, out Vector2 lo);
                float leaf = litter > 0 && (lid & 1) == 0 ? 1 - Smooth(.25f, .32f, Mathf.Abs(lo.x * 1.8f) + Mathf.Abs(lo.y * .9f)) : 0;
                leaf *= Smooth(.4f, .6f, Fbm(u, v, 6, seed + 5, 3)) * litter;
                Color dirt = Shade(soil, .75f + broad * .4f + fine * .1f);
                dirt = Mix(dirt, Shade(soil, 1.35f), pebble * .7f);
                Color green = Shade(grass, .7f + blades * .5f + fine * .1f);
                Color c = Mix(dirt, green, cover);
                c = Mix(c, Shade(leaves ?? new Color(.42f, .3f, .16f), .8f + Unit(lid, 0) * .5f), leaf);
                t.Color = c;
                t.Height = broad * .02f + fine * .002f + pebble * .006f + cover * blades * .006f + leaf * .002f;
                t.Smoothness = .08f + fine * .08f + pebble * .1f;
            });

        // Lava: dark crust plates split by glowing cracks. The glow goes in the emission layer.
        public static Surface Lava(int seed = 37, float metres = 10) =>
            Bake($"lava-{seed}-{metres:F0}", 512, metres, (float u, float v, ref Texel t) =>
            {
                // Warped plates of crust split by cracks of varying width, hotter in some zones than others.
                float wu = u + (Fbm(u, v, 3, seed + 3, 3) - .5f) * .16f, wv = v + (Fbm(u, v, 3, seed + 4, 3) - .5f) * .16f;
                Cells(wu, wv, 6, 6, seed, out float f1, out float f2, out uint id, out _);
                float width = .02f + Fbm(u, v, 5, seed + 1, 3) * .07f;
                float crack = 1 - Smooth(width * .3f, width, f2 - f1);
                Cells(wu, wv, 17, 17, seed + 6, out float g1, out float g2, out _, out _);
                float fine = (1 - Smooth(.005f, .03f, g2 - g1)) * .55f;
                float heat = Smooth(.35f, .75f, Fbm(u, v, 2, seed + 5, 3));
                float crust = Fbm(u, v, 24, seed + 2, 3);
                float hot = Mathf.Clamp01(Mathf.Max(crack, fine * heat) * (.35f + heat * .9f));
                Color rock = Shade(Mix(new Color(.12f, .1f, .1f), new Color(.2f, .12f, .1f), heat), .7f + crust * .6f + (Unit(id, 0) - .5f) * .2f);
                t.Color = Mix(rock, new Color(.45f, .12f, .03f), hot);
                Color ember = Mix(new Color(.5f, .05f, 0), new Color(1, .4f, .05f), hot);
                t.Glow = Mix(ember, new Color(1, .82f, .4f), Smooth(.7f, 1, hot)) * hot + new Color(.22f, .03f, 0) * heat * (1 - hot) * .6f;
                t.Height = (1 - crack) * .06f + crust * .008f - fine * .01f;
                t.Smoothness = .16f + crust * .1f + hot * .3f;
            }, glow: true);

        // Tree bark with vertical fissures.
        public static Surface Bark(Color tone, int seed = 41, float metres = 1.5f) =>
            Bake($"bark-{tone}-{seed}", 512, metres, (float u, float v, ref Texel t) =>
            {
                float fissure = Ridged(u, v, 10, 2, seed, 3);
                float fine = Fbm(u, v, 24, 6, seed + 1, 3);
                t.Color = Shade(tone, .55f + fissure * .5f + fine * .15f);
                t.Height = fissure * .015f + fine * .003f;
                t.Smoothness = .12f + fine * .06f;
            });

        // A woven Rarámuri-style blanket: bold bands with stepped diamonds.
        public static Surface Blanket(Color[] colors, int seed = 49, float metres = 1.6f) =>
            Bake($"blanket-{colors[0]}-{colors.Length}-{seed}", 256, metres, (float u, float v, ref Texel t) =>
            {
                float band = v * colors.Length * 2;
                int index = Mathf.FloorToInt(band) % colors.Length;
                float local = band - Mathf.Floor(band);
                float dx = Mathf.Abs(Mathf.Repeat(u * 6, 1) - .5f) * 2, dy = Mathf.Abs(local - .5f) * 2;
                bool diamond = Mathf.Floor((dx + dy) * 3) % 2 == 0 && index % 2 == 0;
                Color c = colors[diamond ? (index + 1) % colors.Length : index];
                float weave = (Mathf.Sin(u * 512) * Mathf.Sin(v * 512)) * .5f + .5f;
                float fuzz = Fbm(u, v, 32, seed, 2);
                t.Color = Shade(c, .82f + weave * .1f + fuzz * .12f);
                t.Height = weave * .0012f + fuzz * .0008f;
                t.Smoothness = .12f;
            });

        // Woven palm mat (petate) for seats and shade roofs.
        public static Surface Petate(Color tone, int seed = 43, float metres = .8f) =>
            Bake($"petate-{tone}-{seed}", 512, metres, (float u, float v, ref Texel t) =>
            {
                float a = (u + v) * 24, b = (u - v) * 24;
                int ia = Mathf.FloorToInt(a), ib = Mathf.FloorToInt(b);
                bool over = ((ia + ib) & 1) == 0;
                float fa = a - ia, fb = b - ib;
                float strand = over ? Mathf.Sin(fa * Mathf.PI) : Mathf.Sin(fb * Mathf.PI);
                float tint = Fbm(u, v, 8, seed, 3);
                t.Color = Shade(tone, .6f + strand * .45f + (tint - .5f) * .2f);
                t.Height = strand * .0015f;
                t.Smoothness = .22f + strand * .1f;
            });

        // Ring canvas: stitched panels, scuffs, sweat stains and a printed logo, spanning the whole mat.
        public static Surface Canvas(Color tone, string logo, Color ink, int seed = 47)
        {
            TextureKit.Stamp stamp = TextureKit.TextStamp(logo, 10, 3);
            return Bake($"canvas-{tone}-{logo}-{ink}-{seed}", 1024, 8, (float u, float v, ref Texel t) =>
            {
                float wrinkle = Ridged(u, v, 3, 3, seed, 3);
                float weave = Fbm(u, v, 128, seed + 1, 1);
                float scuffs = Smooth(.58f, .8f, Fbm(u, v, 9, seed + 2, 4));
                float sweat = Smooth(.62f, .8f, Fbm(u, v, 5, seed + 3, 4));
                float seam = Mathf.Min(Mathf.Abs(u - .33f), Mathf.Abs(u - .67f));
                float stitch = (1 - Smooth(.0015f, .003f, seam));
                Vector2 p = new(u - .5f, v - .5f);
                float wear = Smooth(.35f, .05f, p.magnitude) * .25f + scuffs * .5f;
                Color c = Shade(tone, .94f + (weave - .5f) * .05f - wear * .14f);
                c = Mix(c, Shade(c, .82f), sweat * .5f);
                float print = stamp.Sample(u, v, new Rect(.18f, .42f, .64f, .16f));
                c = Mix(c, Shade(ink, 1 - wear * .3f), print * (1 - scuffs * .4f) * .92f);
                c = Mix(c, Shade(c, .7f), stitch);
                t.Color = c;
                t.Height = wrinkle * .006f + weave * .0005f - stitch * .001f;
                t.Smoothness = .2f + sweat * .12f + print * .08f;
            }, tile: false);
        }

        // Rubber court mat for the training platform: tiles, painted lines, scuffs and the star.
        public static Surface Court(Color mat, Color line, Color accent, int seed = 3) =>
            Bake($"court-{mat}-{line}-{accent}-{seed}", 1024, 12, (float u, float v, ref Texel t) =>
            {
                float grain = Fbm(u, v, 16, seed, 4);
                float fine = Fbm(u, v, 160, seed + 1, 1);
                Vector2 p = new(u - .5f, v - .5f);
                float tileU = Mathf.Repeat(u * 6, 1), tileV = Mathf.Repeat(v * 6, 1);
                float seamDistance = Mathf.Min(Mathf.Min(tileU, 1 - tileU), Mathf.Min(tileV, 1 - tileV)) / 6;
                float seam = 1 - Smooth(.0006f, .0016f, seamDistance);
                uint tileHash = HashBits(Mathf.FloorToInt(u * 6), Mathf.FloorToInt(v * 6), seed);
                float border = Mathf.Abs(Mathf.Max(Mathf.Abs(p.x), Mathf.Abs(p.y)) - .43f) - .006f;
                float circle = Mathf.Abs(p.magnitude - .14f) - .005f;
                float middle = Mathf.Max(Mathf.Abs(p.x) - .004f, Mathf.Abs(p.y) - .43f);
                float px = 1f / 1024;
                float lineMask = Mathf.Clamp01(.5f - Mathf.Min(border, Mathf.Min(circle, middle)) / px);
                float star = Mathf.Clamp01(.5f - TextureKit.StarDistance(p, .085f, .45f) / px);
                float scuff = Smooth(.6f, .85f, Fbm(u, v, 20, 6, seed + 2, 3)) * Smooth(.45f, .1f, p.magnitude);
                float lineWear = Smooth(.55f, .75f, Fbm(u, v, 40, seed + 3, 3));
                Color c = Shade(mat, .9f + grain * .16f + (Unit(tileHash, 0) - .5f) * .06f) * (.97f + fine * .06f);
                c = Mix(c, line, lineMask * (1 - lineWear * .35f));
                c = Mix(c, accent, star);
                c = Mix(c, Shade(c, .72f), scuff * .6f);
                c = Mix(c, Shade(c, .6f), seam);
                t.Color = c;
                t.Height = -seam * .002f + grain * .0008f + fine * .0002f + (lineMask + star) * .0003f;
                t.Smoothness = .3f + lineMask * .14f + star * .1f - scuff * .1f + fine * .04f;
            }, tile: false);

        // The carved sun stone: concentric bands, rays, glyph blocks and a central face, in relief.
        public static Surface SunStone(Color stone, Color paint, int seed = 53) =>
            Bake($"sunstone-{stone}-{paint}-{seed}", 1024, 9.2f, (float u, float v, ref Texel t) =>
            {
                var p = new Vector2(u * 2 - 1, v * 2 - 1);
                float r = p.magnitude, a = Mathf.Atan2(p.y, p.x);
                float grain = Fbm(u, v, 10, seed, 5);
                float pits = Smooth(.68f, .76f, Fbm(u, v, 40, seed + 1, 2));
                float cut = 1;
                foreach (float ring in new[] { .17f, .3f, .46f, .62f, .78f, .93f })
                    cut = Mathf.Min(cut, Mathf.Abs(r - ring) - .007f);
                float blocks = r > .62f && r < .93f ? Mathf.Abs(Mathf.Repeat(a / (2 * Mathf.PI) * 40, 1) - .5f) * 2 * Mathf.PI * r / 40 - .005f : 1;
                float teeth = r > .3f && r < .46f ? Mathf.Abs(Mathf.Repeat(a / (2 * Mathf.PI) * 16, 1) - .5f) * 2 * Mathf.PI * r / 16 - .006f : 1;
                float ray = 1;
                if (r > .46f && r < .62f)
                {
                    float sector = Mathf.Repeat(a / (2 * Mathf.PI) * 8, 1) - .5f;
                    ray = Mathf.Abs(sector) - (.62f - r) / .16f * .32f;
                }
                // Glyph dots in the outer band.
                float glyph = 1;
                if (r > .79f && r < .92f)
                {
                    float sector = Mathf.Repeat(a / (2 * Mathf.PI) * 40, 1) - .5f;
                    float local = new Vector2(sector * 2 * Mathf.PI * r / 40, r - .855f).magnitude;
                    glyph = local - .018f;
                }
                float face = Mathf.Min(TextureKit.CircleDistance(p, new Vector2(-.06f, .04f), .03f), Mathf.Min(TextureKit.CircleDistance(p, new Vector2(.06f, .04f), .03f),
                    Mathf.Max(Mathf.Abs(p.y + .06f) - .012f, Mathf.Abs(p.x) - .06f)));
                float groove = Mathf.Min(cut, Mathf.Min(blocks, Mathf.Min(teeth, face)));
                float grooveMask = 1 - Smooth(-.004f, .004f, groove);
                float rayMask = 1 - Smooth(-.006f, .006f, ray);
                float glyphMask = 1 - Smooth(-.006f, .006f, glyph);
                float centre = 1 - Smooth(.165f, .175f, r);
                Color c = Shade(stone, .84f + grain * .26f);
                c = Mix(c, Shade(stone, .48f), grooveMask * .8f);
                c = Mix(c, Shade(paint, .85f + grain * .2f), rayMask * .85f + centre * .5f);
                c = Mix(c, Shade(c, .7f), glyphMask * .6f);
                c = Mix(c, Shade(c, .7f), pits);
                c = Shade(c, 1 - Smooth(.95f, 1, r) * .35f);
                t.Color = c;
                t.Height = -grooveMask * .02f + rayMask * .008f + centre * .006f - glyphMask * .006f + grain * .004f - pits * .002f;
                t.Smoothness = .18f + grain * .08f - grooveMask * .06f;
            }, tile: false);

        // A building facade: wall, framed windows (some lit) and sills. Emission holds the lit windows.
        public static Surface Facade(Color wall, int seed, float lit, int columns = 6, int rows = 8, float metres = 18,
            float glassTint = .1f) => FacadeBake(seed, lit, columns, rows, metres, glassTint).Tinted(Over(wall, .85f));

        private static Surface FacadeBake(int seed, float lit, int columns, int rows, float metres, float glassTint)
        {
            Color wall = new(.85f, .85f, .85f);
            return Bake($"facade-{seed}-{lit:F2}-{columns}-{rows}-{metres:F0}-{glassTint:F2}", 512, metres, (float u, float v, ref Texel t) =>
            {
                int cx = Mathf.FloorToInt(u * columns), cy = Mathf.FloorToInt(v * rows);
                float lx = u * columns - cx, ly = v * rows - cy;
                uint h = HashBits(cx, cy, seed);
                bool window = lx > .2f && lx < .8f && ly > .25f && ly < .82f;
                bool frame = lx > .17f && lx < .83f && ly > .22f && ly < .85f && !window;
                bool sill = lx > .14f && lx < .86f && ly > .17f && ly < .23f;
                bool on = Unit(h, 0) < lit;
                float stain = Fbm(u, v, 6, seed, 4);
                float streak = Smooth(.55f, .9f, Fbm(u, v, 40, 3, seed + 1, 3));
                Color c = Shade(wall, .8f + stain * .3f);
                c = Mix(c, Shade(c, .7f), streak * .5f);
                t.Smoothness = .2f;
                t.Height = stain * .01f;
                if (window)
                {
                    float curtain = Unit(h, 8);
                    Color glass = new Color(.05f + glassTint, .07f + glassTint, .1f + glassTint);
                    c = on ? Mix(new Color(.85f, .72f, .5f), new Color(.6f, .7f, .85f), Unit(h, 16)) : glass;
                    if (curtain > .6f && Mathf.Abs(lx - .5f) > .1f + (curtain - .6f))
                        c = Shade(Mix(new Color(.7f, .3f, .3f), new Color(.3f, .5f, .6f), Unit(h, 24)), on ? .9f : .4f);
                    bool mullion = Mathf.Abs(lx - .5f) < .012f || Mathf.Abs(ly - .55f) < .012f;
                    if (mullion)
                        c = Shade(wall, .4f);
                    t.Smoothness = mullion ? .3f : .9f;
                    t.Height = -.03f;
                    if (on && !mullion)
                    {
                        Color[] lights = { new(1, .78f, .45f), new(1, .9f, .72f), new(.62f, .78f, 1), new(1, .6f, .38f) };
                        t.Glow = Shade(lights[(h >> 20) % 4], .5f + Unit(h, 12) * .5f);
                    }
                }
                else if (frame)
                {
                    c = Shade(wall, .55f);
                    t.Height = .01f;
                    t.Smoothness = .35f;
                }
                if (sill)
                {
                    c = Shade(wall, 1.15f);
                    t.Height = .03f;
                }
                t.Color = c;
            }, glow: true);
        }

        // ---------- Plain textures ----------

        // Leaf cards for foliage, 4 by 4 cells with alpha: broad leaves, fronds, ferns and small twigs.
        public static Texture2D Leaves(Color dark, Color light, int seed = 61) => CachedTexture($"leaves-{dark}-{light}-{seed}", () =>
        {
            const int size = 512, cells = 4;
            var pixels = new Color32[size * size];
            Parallel.For(0, size, y =>
            {
                for (int x = 0; x < size; x++)
                {
                    int cx = x * cells / size, cy = y * cells / size;
                    float lx = (x - cx * size / cells + .5f) / (size / cells) * 2 - 1;
                    float ly = (y - cy * size / cells + .5f) / (size / cells) * 2 - 1;
                    int kind = cy % 4;
                    uint h = HashBits(cx, cy, seed);
                    float alpha = 0, vein = 0, shade = Unit(h, 0);
                    // Several leaves per card, each an ellipse rotated around the stem.
                    int count = kind switch { 0 => 9, 1 => 11, 2 => 16, _ => 13 };
                    for (int i = 0; i < count; i++)
                    {
                        uint lh = HashBits(cx * 31 + i, cy, seed + 1);
                        float along = kind == 1 || kind == 2 ? (i + .5f) / count * 1.7f - .85f : (Unit(lh, 0) - .5f) * 1.3f;
                        float side = kind == 1 || kind == 2 ? (i % 2 == 0 ? 1 : -1) : (Unit(lh, 8) - .5f) * 1.4f;
                        float angle = kind == 1 || kind == 2 ? side * (.9f + Unit(lh, 16) * .3f) : Unit(lh, 16) * 6.28f;
                        float length = kind switch { 0 => .55f, 1 => .45f, 2 => .3f, _ => .32f } * (.8f + Unit(lh, 24) * .4f);
                        float width = kind switch { 0 => .3f, 1 => .1f, 2 => .08f, _ => .17f } * (.8f + Unit(lh, 4) * .4f);
                        var origin = kind == 1 || kind == 2 ? new Vector2(0, along) : new Vector2(side * .4f, along);
                        var dir = new Vector2(Mathf.Sin(angle), Mathf.Cos(angle));
                        var d = new Vector2(lx, ly) - origin;
                        float s = Vector2.Dot(d, dir), q = d.x * dir.y - d.y * dir.x;
                        if (s < 0 || s > length)
                            continue;
                        float profile = width * Mathf.Sin(s / length * Mathf.PI) * (kind == 0 ? 1.1f : 1);
                        if (Mathf.Abs(q) < profile)
                        {
                            alpha = 1;
                            vein = Mathf.Max(vein, 1 - Mathf.Abs(q) / Mathf.Max(.002f, profile));
                            shade = Unit(lh, 12);
                        }
                    }
                    if ((kind == 1 || kind == 2) && Mathf.Abs(lx) < .025f && ly > -.9f && ly < .9f)
                    {
                        alpha = 1;
                        vein = .3f;
                    }
                    float n = Fbm((float)x / size, (float)y / size, 32, seed + 3, 3);
                    Color c = Mix(dark, light, shade * .6f + n * .3f + Mathf.Pow(vein, 6) * .3f);
                    pixels[y * size + x] = new Color32(Byte(c.r), Byte(c.g), Byte(c.b), (byte)(alpha * 255));
                }
            });
            return UploadPlain(size, size, pixels, false, TextureWrapMode.Clamp, "Hojas", true);
        });

        // A 16 by 16 palette for merged meshes: each cell is one flat color, sampled at its center.
        public static Texture2D Palette(Color[] colors, string key) => CachedTexture($"palette-{key}", () =>
        {
            var pixels = new Color32[16 * 16];
            for (int i = 0; i < pixels.Length; i++)
            {
                Color c = colors[Mathf.Min(i, colors.Length - 1)];
                pixels[i] = new Color32(Byte(c.r), Byte(c.g), Byte(c.b), Byte(c.a));
            }
            Texture2D texture = UploadPlain(16, 16, pixels, false, TextureWrapMode.Clamp, "Paleta", false);
            texture.filterMode = FilterMode.Point;
            return texture;
        });

        public static Vector2 PaletteCell(int index) => new(((index % 16) + .5f) / 16, ((index / 16) + .5f) / 16);

        // Smudges and specks on the lens for night bloom.
        public static Texture2D LensDirt() => CachedTexture("lens-dirt", () =>
        {
            const int size = 512;
            var pixels = new Color32[size * size];
            Parallel.For(0, size, y =>
            {
                for (int x = 0; x < size; x++)
                {
                    float u = (x + .5f) / size, v = (y + .5f) / size;
                    float smudge = Smooth(.55f, .85f, Fbm(u, v, 4, 71, 5)) * .5f;
                    Cells(u, v, 18, 18, 72, out float f1, out _, out uint id, out _);
                    float speck = (id & 3) == 0 ? (1 - Smooth(.05f, .28f, f1)) * (.3f + Unit(id, 8) * .7f) : 0;
                    float edge = Smooth(.2f, .75f, new Vector2(u - .5f, v - .5f).magnitude);
                    float value = Mathf.Clamp01((smudge + speck) * (.35f + edge));
                    pixels[y * size + x] = new Color32(Byte(value), Byte(value * .97f), Byte(value * .92f), 255);
                }
            });
            return UploadPlain(size, size, pixels, false, TextureWrapMode.Clamp, "Suciedad de lente", true);
        });

        // Animated-looking water caustics, tileable: bright webs where cells meet.
        public static Texture2D Caustics() => CachedTexture("caustics", () =>
        {
            const int size = 512;
            var pixels = new Color32[size * size];
            Parallel.For(0, size, y =>
            {
                for (int x = 0; x < size; x++)
                {
                    float u = (x + .5f) / size, v = (y + .5f) / size;
                    float wu = u + (Fbm(u, v, 3, 81, 3) - .5f) * .08f, wv = v + (Fbm(u, v, 3, 82, 3) - .5f) * .08f;
                    Cells(wu, wv, 7, 7, 83, out float f1, out float f2, out _, out _);
                    Cells(wu, wv, 11, 11, 84, out float g1, out float g2, out _, out _);
                    float web = Mathf.Pow(1 - Smooth(0, .22f, f2 - f1), 3) + Mathf.Pow(1 - Smooth(0, .2f, g2 - g1), 3) * .6f;
                    float value = Mathf.Clamp01(web);
                    pixels[y * size + x] = new Color32(Byte(value), Byte(value), Byte(value), 255);
                }
            });
            return UploadPlain(size, size, pixels, true, TextureWrapMode.Repeat, "Cáusticas", true);
        });

        private static readonly Dictionary<string, Texture2D> plain = new();

        private static Texture2D CachedTexture(string key, Func<Texture2D> build)
        {
            if (plain.TryGetValue(key, out Texture2D texture) && texture)
                return texture;
            float started = Time.realtimeSinceStartup;
            texture = build();
            plain[key] = texture;
            float spent = Time.realtimeSinceStartup - started;
            BakeSeconds += spent;
            if (Profile)
                Debug.Log($"GANGFIGHT_BAKE {spent * 1000:F0}ms {texture.width} {key}");
            return texture;
        }

        private static Texture2D UploadPlain(int width, int height, Color32[] pixels, bool linear, TextureWrapMode wrap, string name,
            bool mipmaps)
        {
            var texture = new Texture2D(width, height, TextureFormat.RGBA32, mipmaps, linear)
            {
                name = name,
                wrapMode = wrap,
                filterMode = FilterMode.Trilinear,
                anisoLevel = 4
            };
            texture.SetPixels32(pixels);
            texture.Apply(mipmaps, true);
            return texture;
        }
    }
}
