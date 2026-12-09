using System.Collections.Generic;
using System.Threading.Tasks;
using UnityEngine;

namespace GangFight
{
    // The Barranca del Cobre built by code: a meandering canyon whose volcanic walls step down in cliffs and
    // vegetated ledges, two rock towers carrying the lookouts and the hanging bridge, rims of pine-oak forest,
    // the Urique river with rapids, and the morning mist. CanyonStage places it; nothing here has colliders.
    internal static partial class CanyonKit
    {
        public const float Bed = -96, ZMin = -300, ZMax = 660;
        private const int CapRows = 10;

        // Rock layers from the rim down: top height, whether it weathers into a vegetated slope, color. The
        // same table shapes the wall profiles and paints the strata, so ledges sit on the soft bands.
        private static readonly (float top, bool slope, string hex)[] Layers =
        {
            (80, false, "AD7A58"),
            (1.5f, false, "C2A98F"),
            (-3, true, "958A68"),
            (-11, false, "9E8A80"),
            (-26, true, "898762"),
            (-33, false, "A66C4C"),
            (-47, false, "74594A"),
            (-51, true, "B38F5D"),
            (-59, false, "818E78"),
            (-75, true, "877B57"),
            (-81, false, "6F6357"),
            (-93, true, "7B6B59"),
        };

        private static int LayerAt(float y)
        {
            for (int i = Layers.Length - 1; i >= 0; i--)
                if (y <= Layers[i].top)
                    return i;
            return 0;
        }

        // ---------- Layout ----------

        // The river meanders away from the bridge in both directions, so the far canyon closes in interlocking spurs.
        public static float Center(float z)
        {
            float ahead = 36 * StrataKit.Smooth(45, 175, z) * Mathf.Sin((z - 45) / 82f);
            float behind = 24 * StrataKit.Smooth(-50, -190, z) * Mathf.Sin((z + 50) / 70f);
            return ahead + behind;
        }

        // Half width at the rim on each side (-1 west, +1 east): a narrow gorge at the bridge that opens up.
        public static float HalfTop(float z, int side)
        {
            float open = 72 * StrataKit.Smooth(26, 250, z) + 46 * StrataKit.Smooth(-26, -170, z);
            float far = StrataKit.Smooth(22, 90, Mathf.Abs(z));
            float wobble = (StrataKit.Fbm(z * .011f, side * 3.1f + 10, 41) - .5f) * 26 * far +
                (StrataKit.Fbm(z * .07f, side * 5.3f + 20, 43) - .5f) * 3;
            return 19.5f + open + wobble;
        }

        public static float HalfBottom(float z) => 6 + 6 * StrataKit.Smooth(25, 200, Mathf.Abs(z));

        public static float RimY(float z, int side) =>
            3.5f + (side > 0 ? 24 : 17) * StrataKit.Smooth(40, 330, z) + 12 * StrataKit.Smooth(-40, -260, z) +
            (StrataKit.Fbm(z * .02f, side * 7.7f + 30, 47) - .5f) * 6 * StrataKit.Smooth(15, 70, Mathf.Abs(z));

        public static float BedY(float z) => Bed - 3 * StrataKit.Smooth(0, 600, z) + 2 * StrataKit.Smooth(0, -300, z);

        public static float WaterY(float z) => BedY(z) + 1.4f;

        // Row heights below the rim cap: every band boundary plus fill so rows are at most 1.7 m apart.
        private static float[] levels;

        private static float[] Levels()
        {
            if (levels != null)
                return levels;
            var list = new List<float>();
            float y = Layers[1].top;
            list.Add(y);
            var marks = new List<float>();
            for (int i = 2; i < Layers.Length; i++)
                marks.Add(Layers[i].top);
            marks.Add(Bed - 8);
            foreach (float mark in marks)
            {
                int steps = Mathf.Max(1, Mathf.CeilToInt((y - mark) / 1.7f));
                for (int s = 1; s <= steps; s++)
                    list.Add(Mathf.Lerp(y, mark, (float)s / steps));
                y = mark;
            }
            return levels = list.ToArray();
        }

        // Columns along the canyon: dense near the bridge, sparse far away.
        private static float[] columns;

        private static float[] Columns()
        {
            if (columns != null)
                return columns;
            var list = new List<float>();
            for (float z = ZMin; z <= ZMax;)
            {
                list.Add(z);
                z += Mathf.Lerp(1.1f, 4.5f, StrataKit.Smooth(30, 240, Mathf.Abs(z)));
            }
            return columns = list.ToArray();
        }

        // Points of one wall at one column, from the rim down below the river. Also reports which rows sit on
        // a vegetated slope, and per-vertex extras for the rock material.
        private static void Profile(float z, int side, Vector3[] points, Vector4[] extras, bool[] slope)
        {
            float[] lv = Levels();
            int rows = points.Length;
            float rim = RimY(z, side), bed = BedY(z), top = HalfTop(z, side), bottom = HalfBottom(z), center = Center(z);
            var ys = new float[rows];
            var weight = new float[rows];
            var layer = new int[rows];
            for (int j = 0; j < rows; j++)
                ys[j] = j < CapRows ? Mathf.Lerp(rim, lv[0], (float)j / CapRows) : lv[j - CapRows];
            float hc = 0, hs = 0;
            for (int j = 0; j < rows - 1; j++)
            {
                float a = ys[j], b = Mathf.Max(ys[j + 1], bed);
                int l = layer[j] = LayerAt((ys[j] + ys[j + 1]) / 2);
                float vary = .55f + .9f * StrataKit.Fbm(z * .012f + l * 3.7f, side * 2.3f + l, 53);
                weight[j] = Mathf.Max(0, a - b) * vary;
                if (Layers[l].slope)
                    hs += weight[j];
                else
                    hc += weight[j];
            }
            float total = top - bottom;
            float cc = Mathf.Min(.15f, total / Mathf.Max(1, hc + hs) * .9f);
            float cs = hs > .1f ? Mathf.Max(cc, (total - hc * cc) / hs) : cc;
            float inset = 0;
            float farWalls = StrataKit.Smooth(70, 180, Mathf.Abs(z));
            for (int j = 0; j < rows; j++)
            {
                if (j > 0)
                    inset += weight[j - 1] * (Layers[layer[j - 1]].slope ? cs : cc);
                float y = ys[j];
                int l = LayerAt(y - .01f);
                bool soft = Layers[l].slope && cs > .5f;
                slope[j] = soft;
                float half = top - inset;
                // Ribs and gullies down the cliffs, big interlocking spurs on the far walls, rough noise.
                float ribAmp = soft ? .8f : 2.3f;
                float ridge = StrataKit.Ridged(z / 8.5f + side * 41, y / 38f + l * .4f, 59 + side);
                float rib = (ridge - .42f) * 2 * ribAmp;
                float depth = Mathf.Clamp01((rim - y) / Mathf.Max(1, rim - bed));
                float spur = 22 * Mathf.Pow(Mathf.Max(0, Mathf.Sin(z / 46f + side * 2.2f + .7f)), 3) *
                    Mathf.Pow(Mathf.Sin(depth * Mathf.PI), .7f) * farWalls;
                spur = Mathf.Min(spur, .5f * Mathf.Max(0, half - bottom));
                float rough = (MeshKit.Noise3(new Vector3(z * .3f, y * .3f, side * 9), 61) - .5f) * 1.5f;
                float d = rib + spur + rough;
                if (y < bed)
                    d = Mathf.Min(d, 0);
                points[j] = new Vector3(center + side * (half - d), y, z);
                float groove = Mathf.Clamp01(.45f - ridge) * (soft ? .3f : .8f);
                extras[j] = new Vector4(groove * .6f + (y < bed + 2 ? .25f : 0), soft ? .35f : -.3f,
                    (MeshKit.Noise3(new Vector3(z * .05f, y * .08f, side), 63) - .5f) * .18f, 0);
            }
        }

        // ---------- Landforms ----------

        // Sampled wall points kept for placing vegetation on ledges: [side][column][row].
        private static Vector3[][][] wallPoints;
        private static bool[][][] wallSlopes;

        public static void Walls(Transform parent, Material rock)
        {
            float[] zs = Columns();
            int rows = CapRows + Levels().Length;
            wallPoints = new Vector3[2][][];
            wallSlopes = new bool[2][][];
            for (int s = 0; s < 2; s++)
            {
                int side = s == 0 ? -1 : 1;
                var grid = new Vector3[zs.Length][];
                var extra = new Vector4[zs.Length][];
                var soft = new bool[zs.Length][];
                Parallel.For(0, zs.Length, c =>
                {
                    grid[c] = new Vector3[rows];
                    extra[c] = new Vector4[rows];
                    soft[c] = new bool[rows];
                    Profile(zs[c], side, grid[c], extra[c], soft[c]);
                });
                wallPoints[s] = grid;
                wallSlopes[s] = soft;
                var builder = new StrataKit.Builder();
                for (int r = 0; r < rows; r++)
                    for (int c = 0; c < zs.Length; c++)
                        builder.Add(grid[c][r], extra[c][r]);
                builder.Grid(0, rows, zs.Length, side < 0);
                Visuals.Mesh(side < 0 ? "Pared poniente" : "Pared oriente", builder.Build($"barranca-pared{side}"), parent,
                    Vector3.zero, Vector3.one, rock, true);
            }
        }

        // Distances from the rim edge outward for the rim terrain rows.
        private static readonly float[] RimRows = { 0, .5f, 1.4f, 2.8f, 4.6f, 7, 10, 14, 19, 25, 33, 43, 56, 72, 92, 118, 150, 190, 240, 300 };

        // A point on the rim terrain, `away` metres out from the edge.
        public static Vector3 RimPoint(float z, int side, float away)
        {
            float edge = Center(z) + side * HalfTop(z, side);
            float x = edge + side * away;
            float y = RimY(z, side) + .7f * StrataKit.Smooth(0, 5, away) + away * .05f +
                (StrataKit.Fbm(x / 140, z / 140, 71) - .45f) * 46 * StrataKit.Smooth(30, 170, away) +
                (StrataKit.Fbm(x / 9, z / 9, 73) - .5f) * 1.6f * StrataKit.Smooth(.5f, 6, away);
            return new Vector3(x, y, z);
        }

        // Bare rock shows through near the edge and in patches further back.
        private static float RimRock(float x, float z, float away) =>
            StrataKit.Smooth(.52f, .68f, StrataKit.Fbm(x / 16, z / 16, 75)) * .9f + StrataKit.Smooth(6, 0, away) * .55f;

        public static void Rims(Transform parent, Material rock)
        {
            float[] zs = Columns();
            for (int s = 0; s < 2; s++)
            {
                int side = s == 0 ? -1 : 1;
                var builder = new StrataKit.Builder();
                var points = new Vector3[RimRows.Length * zs.Length];
                var extras = new Vector4[points.Length];
                Parallel.For(0, zs.Length, c =>
                {
                    for (int r = 0; r < RimRows.Length; r++)
                    {
                        Vector3 p = r == 0 ? wallPoints[s][c][0] : RimPoint(zs[c], side, RimRows[r]);
                        points[r * zs.Length + c] = p;
                        extras[r * zs.Length + c] = new Vector4(0, .25f - RimRock(p.x, p.z, RimRows[r]), 0, 0);
                    }
                });
                for (int i = 0; i < points.Length; i++)
                    builder.Add(points[i], extras[i]);
                builder.Grid(0, RimRows.Length, zs.Length, side > 0);
                Visuals.Mesh(side < 0 ? "Cumbre poniente" : "Cumbre oriente", builder.Build($"barranca-cumbre{side}"), parent,
                    Vector3.zero, Vector3.one, rock, true);
            }
        }

        // A rock tower under each lookout. Its top is the ledge (y = 0) and, down to the kill height, it keeps
        // inside the ledge colliders so a falling fighter never passes through rock. Lower down it flares into
        // a buttress that joins the canyon wall below a notch.
        public static void Tower(Transform parent, Material rock, int side)
        {
            float[] heights =
            {
                0, -.14f, -.5f, -1.1f, -1.8f, -2.6f, -3.5f, -4.5f, -5.4f, -6.6f, -8, -9.6f, -11.3f, -13, -14.1f, -14.6f, -15.8f,
                -18, -21, -25, -30, -36, -43, -51, -60, -70, -80, -90, -101
            };
            const int around = 120;
            var builder = new StrataKit.Builder();
            for (int h = 0; h < heights.Length; h++)
            {
                float y = heights[h];
                float front, back, half, power;
                if (y > -5.45f)
                {
                    front = 5.52f;
                    back = 12.1f;
                    half = 4.1f;
                    power = h == 0 ? 12 : y > -1 ? 9 : 6;
                }
                else if (y > -14.3f)
                {
                    float t = (-5.45f - y) / 8.85f;
                    front = 5.5f - .45f * t;
                    back = 12.1f + .5f * t;
                    half = 4.1f + .7f * t;
                    power = 6;
                }
                else
                {
                    float t = StrataKit.Smooth(-14.3f, -101, y);
                    front = 5.05f - 1.9f * t;
                    back = 27;
                    half = 4.8f + 10.5f * t;
                    power = 4.5f;
                }
                float middle = (front + back) / 2, reach = (back - front) / 2;
                float perimeter = 4 * (reach + half);
                bool top = y > -5.45f;
                for (int k = 0; k < around; k++)
                {
                    float a = (k + .5f) / around * Mathf.PI * 2;
                    float c = Mathf.Cos(a), s = Mathf.Sin(a);
                    // Superellipse: a rounded rectangle whose sides stay flat.
                    float ux = Mathf.Sign(c) * Mathf.Pow(Mathf.Abs(c), 2 / power), uz = Mathf.Sign(s) * Mathf.Pow(Mathf.Abs(s), 2 / power);
                    var outward = new Vector2(Mathf.Sign(c) * Mathf.Pow(Mathf.Abs(ux), power - 1) / reach,
                        Mathf.Sign(s) * Mathf.Pow(Mathf.Abs(uz), power - 1) / half).normalized;
                    float along = (float)k / around * perimeter;
                    float ridge = StrataKit.Ridged(along / 2.4f + side * 13, y / 22f, 820 + side);
                    float bump = (MeshKit.Noise3(new Vector3(along * .45f, y * .45f, side * 5), 830) - .5f);
                    float d;
                    if (top)
                    {
                        // Only inward up here: the top edge follows the walkable ledge, and below it the cap
                        // overhangs a little, away from anyone falling past.
                        bool facing = ux < -.9f, landing = facing && Mathf.Abs(uz * half) < 1.6f;
                        float edge = landing ? .02f : facing ? .05f : .2f;
                        float amount = edge + Mathf.Clamp01((-y - .1f) / 2.5f) * (landing ? .35f : 1.1f);
                        d = -amount * (ridge * .7f + (bump + .5f) * .3f) - (h == 1 ? .05f : 0);
                    }
                    else
                    {
                        float amp = StrataKit.Smooth(-5.4f, -12, y) * 1.4f + .25f;
                        d = (ridge - .4f) * 2 * amp + bump * amp * 1.2f;
                    }
                    var p = new Vector2(middle + ux * reach, uz * half) + outward * d;
                    builder.Add(new Vector3(side * p.x, y, p.y), new Vector4(Mathf.Clamp01(.42f - ridge) * .7f, -.25f, bump * .12f, 0));
                }
            }
            // Side walls: rings from top to bottom.
            for (int h = 0; h < heights.Length - 1; h++)
                for (int k = 0; k < around; k++)
                {
                    int a = h * around + k, b = (h + 1) * around + k, a1 = h * around + (k + 1) % around, b1 = (h + 1) * around + (k + 1) % around;
                    if (side > 0)
                    {
                        builder.Triangle(a, a1, b);
                        builder.Triangle(a1, b1, b);
                    }
                    else
                    {
                        builder.Triangle(a, b, a1);
                        builder.Triangle(a1, b, b1);
                    }
                }
            // The flat top: concentric copies of the first ring so the ground can vary (bare rock patches, a worn
            // path to the bridge) while the edge stays crisp.
            var middle0 = new Vector3(side * 8.8f, 0, 0);
            const int rings = 7;
            int first = builder.Count;
            for (int ring = 0; ring <= rings; ring++)
            {
                float f = 1 - (float)ring / rings;
                for (int k = 0; k < around; k++)
                {
                    Vector3 edgePoint = builder.Vertices[k];
                    Vector3 p = Vector3.Lerp(middle0, new Vector3(edgePoint.x, 0, edgePoint.z), f);
                    float patch = StrataKit.Fbm(p.x / 2.3f, p.z / 2.3f, 840 + side);
                    float path = StrataKit.Smooth(1.6f, .6f, Mathf.Abs(p.z)) * StrataKit.Smooth(11, 6, Mathf.Abs(p.x));
                    float bias = .2f - StrataKit.Smooth(.52f, .66f, patch) * 1.1f - path * .35f - (ring == 0 ? .15f : 0);
                    builder.Add(new Vector3(p.x, 0, p.z), new Vector4(.05f, bias, 0, 0));
                }
            }
            for (int ring = 0; ring < rings; ring++)
                for (int k = 0; k < around; k++)
                {
                    int a = first + ring * around + k, b = first + ring * around + (k + 1) % around;
                    int c = a + around, d = b + around;
                    if (side > 0)
                    {
                        builder.Triangle(a, c, b);
                        builder.Triangle(b, c, d);
                    }
                    else
                    {
                        builder.Triangle(a, b, c);
                        builder.Triangle(b, d, c);
                    }
                }
            Visuals.Mesh(side < 0 ? "Peñón poniente" : "Peñón oriente", builder.Build($"barranca-peñon{side}"), parent, Vector3.zero,
                Vector3.one, rock, true);
        }

        // ---------- Water and mist ----------

        public static void River(Transform parent)
        {
            Material water = Visuals.Custom("GangFightWater");
            water.SetColor("_Deep", Visuals.Hex("1E4A44"));
            water.SetColor("_Shallow", Visuals.Hex("6FB0A0"));
            water.SetColor("_Reflection", Visuals.Hex("8FA6B8"));
            water.SetColor("_Foam", Visuals.Hex("F4F2EA"));
            water.SetFloat("_ReflectionStrength", .55f);
            water.SetFloat("_WaveHeight", .06f);
            water.SetFloat("_WaveScale", 1.6f);
            water.SetFloat("_Choppy", 2.2f);
            water.SetFloat("_Clarity", 1.1f);
            water.SetFloat("_FoamDistance", .9f);
            water.SetFloat("_Gloss", 300);
            var builder = new StrataKit.Builder();
            int across = 5, count = 0;
            for (float z = ZMin; z <= ZMax; z += 3)
            {
                float half = HalfBottom(z) + 2.5f, center = Center(z), y = WaterY(z);
                for (int i = 0; i < across; i++)
                    builder.Add(new Vector3(center + Mathf.Lerp(-half, half, (float)i / (across - 1)), y, z), default, new Vector2((float)i / (across - 1), z / 20));
                count++;
            }
            builder.Grid(0, count, across);
            for (int i = 0; i < builder.Count; i++)
                builder.Normals[i] = Vector3.up;
            Mesh mesh = builder.Build("barranca-rio", false);
            mesh.bounds = new Bounds(mesh.bounds.center, mesh.bounds.size + new Vector3(0, 2, 0));
            MeshRenderer river = Visuals.Mesh("Río Urique", mesh, parent, Vector3.zero, Vector3.one, water, false);
            river.gameObject.layer = Visuals.WaterLayer;

            // Rapids: churning white water over boulder bars, where the river narrows or bends.
            float[] rapids = { 18, 72, 128, 205, 262, 340, 418, 505 };
            foreach (float z in rapids)
            {
                float ahead = (Center(z + 4) - Center(z - 4)) / 8;
                float yaw = Mathf.Atan(ahead) * Mathf.Rad2Deg;
                float width = HalfBottom(z) * 2 + 2;
                MeshRenderer foam = StageEffects.Mist(parent, new Vector3(Center(z), WaterY(z) + .12f, z), new Vector2(width, 26),
                    Visuals.Hex("F6F3EC"), .9f, .75f, .55f, .25f);
                foam.transform.localRotation = Quaternion.Euler(0, yaw, 0);
                foam.sharedMaterial.SetFloat("_EdgeFade", 5);
                foam.sharedMaterial.SetFloat("_NearFade", 0);
            }
        }

        // Morning mist lying in the canyon, thick near the river and thinning upward, plus banks along the walls.
        public static void Mist(Transform parent)
        {
            for (float z = 50; z < 600; z += 80)
            {
                float zc = z + 40;
                float ahead = (Center(zc + 10) - Center(zc - 10)) / 20;
                float yaw = Mathf.Atan(ahead) * Mathf.Rad2Deg;
                float width = HalfBottom(zc) * 2 + 40 + 40 * StrataKit.Smooth(30, 200, zc);
                MeshRenderer low = StageEffects.Mist(parent, new Vector3(Center(zc), BedY(zc) + 6, zc), new Vector2(width, 84),
                    Visuals.Hex("A7B1C2"), .17f, .03f, .02f, 6);
                low.transform.localRotation = Quaternion.Euler(0, yaw, 0);
                low.sharedMaterial.SetFloat("_EdgeFade", 12);
                if (zc > 150)
                {
                    MeshRenderer high = StageEffects.Mist(parent, new Vector3(Center(zc), BedY(zc) + 24, zc), new Vector2(width + 30, 84),
                        Visuals.Hex("C8C6C6"), .07f, .022f, .015f, 8);
                    high.transform.localRotation = Quaternion.Euler(0, yaw, 0);
                    high.sharedMaterial.SetFloat("_EdgeFade", 16);
                }
            }
            // A thin, cool layer down in the slot under the bridge, where the sun never reaches.
            MeshRenderer slot = StageEffects.Mist(parent, new Vector3(0, BedY(0) + 5, -5), new Vector2(40, 110), Visuals.Hex("8C97AA"), .14f, .035f, .015f, 6);
            slot.sharedMaterial.SetFloat("_EdgeFade", 12);
            // Banks of mist hugging the walls, some catching the sun.
            var banks = new List<Vector4>();
            var random = new System.Random(905);
            for (int i = 0; i < 34; i++)
            {
                float z = 70 + (float)random.NextDouble() * 480;
                int side = random.NextDouble() < .5 ? -1 : 1;
                float depth = (float)random.NextDouble();
                float y = Mathf.Lerp(BedY(z) + 6, -28, depth * depth);
                float up = Mathf.Clamp01((y - BedY(z)) / (RimY(z, side) - BedY(z)));
                float half = Mathf.Lerp(HalfBottom(z), HalfTop(z, side), up);
                float x = Center(z) + side * half * (.55f + .3f * (float)random.NextDouble());
                banks.Add(new Vector4(x, y, z, 9 + (float)random.NextDouble() * 16));
            }
            StageEffects.Puffs(parent, "Neblina de la barranca", banks, Visuals.Hex("F2E0CC"), Visuals.Hex("7E879E"), .14f, 10, null, 0,
                new Vector3(0, -.45f, 1).normalized, .45f);
        }

        // ---------- Materials ----------

        public static Texture2D StrataTexture()
        {
            var bands = new (float top, Color color)[Layers.Length];
            for (int i = 0; i < Layers.Length; i++)
                bands[i] = (Layers[i].top, Visuals.Hex(Layers[i].hex));
            return StrataKit.Strata("barranca", -112, 84, bands, 701, .42f);
        }

        // Welded volcanic tuff, neutral so the strata can color it: discontinuous vertical joints, faint bedding
        // partings, flattened pumice lenses, grain and sparse lichen. Mean value about 0.5 because the shader
        // doubles it under the strata tint.
        public static Surface Ignimbrite() => Surfaces.Bake("barranca-ignimbrita", 1024, 7, (float u, float v, ref Texel t) =>
        {
            const int columns = 5, rows = 9;
            // Vertical joints: one wavy line per column that fades in and out along its length.
            float x = u * columns;
            int col = Mathf.FloorToInt(x);
            float joint = 0, near = 9;
            int owner = col;
            for (int k = col - 1; k <= col + 1; k++)
            {
                int wrapped = ((k % columns) + columns) % columns;
                float jx = k + .15f + .7f * Surfaces.Hash(wrapped, 0, 721) + (Surfaces.Fbm(u, v, 3, 5, 722 + wrapped, 3) - .5f) * .45f;
                float d = Mathf.Abs(x - jx);
                float visible = Surfaces.Smooth(.38f, .6f, Surfaces.Fbm(u, v, 1, 4, 730 + wrapped, 3));
                joint = Mathf.Max(joint, (1 - Surfaces.Smooth(.008f, .045f, d)) * visible);
                if (x < jx && k - 1 < col)
                    owner = Mathf.Min(owner, k);
                near = Mathf.Min(near, d);
            }
            // Bedding partings: thin, patchy horizontal cracks.
            float y = v * rows;
            int row = Mathf.FloorToInt(y);
            float parting = 0;
            for (int k = row - 1; k <= row + 1; k++)
            {
                int wrapped = ((k % rows) + rows) % rows;
                float py = k + .5f + (Surfaces.Fbm(u, v, 4, 1, 740 + wrapped, 3) - .5f) * .5f;
                float visible = Surfaces.Smooth(.5f, .66f, Surfaces.Fbm(u, v, 5, 1, 750 + wrapped, 3));
                parting = Mathf.Max(parting, (1 - Surfaces.Smooth(.01f, .05f, Mathf.Abs(y - py))) * visible);
            }
            float block = Surfaces.Hash(((owner % columns) + columns) % columns, ((row % rows) + rows) % rows, 760) - .5f;
            float broad = Surfaces.Fbm(u, v, 4, 713, 5);
            float medium = Surfaces.Fbm(u, v, 16, 714, 3);
            float grain = Surfaces.Fbm(u, v, 96, 715, 2);
            Surfaces.Cells(u, v, 16, 44, 716, out float lf, out _, out uint lid, out _);
            float lens = (lid & 7) == 0 ? 1 - Surfaces.Smooth(.2f, .45f, lf) : 0;
            Surfaces.Cells(u, v, 30, 30, 717, out float cf, out _, out uint cid, out _);
            float blot = 1 - Surfaces.Smooth(.15f, .4f, cf + (Surfaces.Fbm(u, v, 40, 718, 2) - .5f) * .35f);
            float orange = (cid & 31) == 0 ? blot : 0, pale = (cid & 15) == 1 ? blot : 0;
            float tone = .45f + (broad - .5f) * .14f + (medium - .5f) * .1f + block * .05f + (grain - .5f) * .1f;
            var c = new Color(tone * 1.02f, tone, tone * .97f);
            c = Color.Lerp(c, c * .62f, lens * .6f);
            c = Color.Lerp(c, c * .5f, joint * .75f);
            c = Color.Lerp(c, c * .72f, parting * .5f);
            c = Color.Lerp(c, new Color(.6f, .5f, .32f), orange * .45f);
            c = Color.Lerp(c, new Color(.57f, .58f, .52f), pale * .4f);
            t.Color = c;
            float edge = Surfaces.Smooth(0, .18f, near);
            t.Height = edge * .012f + broad * .03f + medium * .008f + grain * .0015f - lens * .003f - joint * .012f - parting * .005f;
            t.Smoothness = .15f + grain * .08f + lens * .04f;
        });

        public static Material Rock(bool canyon)
        {
            var look = new StrataKit.Look
            {
                RockMetres = 7.5f, VariationMetres = 29, GroundMetres = 4.5f, PatchMetres = 17,
                StrataBottom = -112, StrataTop = 84, StrataWarp = 2.2f, StrataDip = .012f,
                GroundStart = .58f, GroundWidth = .2f, GroundNoise = .45f, GroundAmount = 1,
                Streaks = .4f, StreakScale = 1, Variation = .3f, Relief = 1.15f,
                GorgeDark = -88, GorgeLit = -22, GorgeAmbient = .62f, GorgeSun = .8f, GorgeTint = new Color(.72f, .82f, 1),
                MistBase = -80, MistFalloff = 14, MistDensity = canyon ? .005f : 0, SunGlowPower = 5,
                MistColor = Visuals.Hex("9FACC0"), SunGlow = new Color(1, .82f, .6f, .65f),
                GroundTint = new Color(.94f, .92f, .88f)
            };
            Surface ground = Surfaces.Ground(Visuals.Hex("6E5440"), Visuals.Hex("767445"), 731, .5f, .45f, Visuals.Hex("5E4430"), 4.5f);
            return StrataKit.Material("barranca", Ignimbrite(), ground, StrataTexture(), look);
        }
    }
}
