using System.Collections.Generic;
using UnityEngine;

namespace GangFight
{
    // The Mexico City neighborhood around the rooftop: blocks of contiguous buildings in painted render, brick and
    // block with framed windows, ironwork and shops at street level; roofs crowded with water tanks, service rooms,
    // solar heaters, gas tanks and laundry; streets with jacarandas, parked cars, a tianguis and traffic; a parish
    // church with a talavera dome; rooftop billboards; a far skyline and the two volcanoes in the haze.
    internal sealed class AzoteaCity
    {
        public const float Street = -32;
        private const float FloorBase = 3.3f;
        private readonly Transform parent;
        private readonly System.Random random = new(2107);
        private readonly AzoteaGeoSet near = new(), far = new();
        private readonly Decor.Batch leavesNear = new(), leavesFar = new();
        private readonly List<Lot> lots = new();
        private readonly List<Rect> reserved = new();
        public readonly List<Renderer> Beacons = new();
        private int keys;

        private Material[] paints, mosaics, awnings;
        private Material brick, block, concrete, windows, shops, roofRed, roofWhite, roofGray, roofGreen, cap, tankBlack, tankGray, tankBeige,
            whiteMetal, steel, rust, props, tubes, street, ground, jacaranda, greenLeaves, bark, clay, lampGlow, railing, sand, wire;

        // Flat colors for small things: laundry, drums, tarps, cars, people.
        private static readonly Color[] Things =
        {
            Visuals.Hex("F2F0EA"), Visuals.Hex("1E1E22"), Visuals.Hex("C8202C"), Visuals.Hex("2A55B8"), Visuals.Hex("F2C230"), Visuals.Hex("D9307A"),
            Visuals.Hex("1FA6A6"), Visuals.Hex("2E8A4A"), Visuals.Hex("F07A22"), Visuals.Hex("7A4AB0"), Visuals.Hex("8C8C90"), Visuals.Hex("D8C8A8"),
            Visuals.Hex("3A5A8A"), Visuals.Hex("6A4A30"), Visuals.Hex("8CC8E8"), Visuals.Hex("141A22"), Visuals.Hex("B8BCC2"), Visuals.Hex("E2457E"),
            Visuals.Hex("3A8A4A"), Visuals.Hex("E8E8E4"), Visuals.Hex("7A1A22"), Visuals.Hex("222224"), Visuals.Hex("2F5DB8"), Visuals.Hex("E8B830"),
            Visuals.Hex("D63A82"), Visuals.Hex("E8742A"), Visuals.Hex("3A9A5A"), Visuals.Hex("2A60C0"), Visuals.Hex("C68B5E"), Visuals.Hex("2A1A12"),
            Visuals.Hex("5A6470"), Visuals.Hex("A8743C")
        };
        private const int White = 0, Black = 1, Red = 2, Blue = 3, Yellow = 4, Pink = 5, Teal = 6, Green = 7, Orange = 8, Purple = 9, Gray = 10,
            Beige = 11, Denim = 12, Brown = 13, Sky = 14, Glass = 15, Silver = 16, Taxi = 17, Micro = 18, CarWhite = 19, Maroon = 20, Tire = 21,
            TarpBlue = 22, TarpYellow = 23, TarpPink = 24, TarpOrange = 25, TarpGreen = 26, Drum = 27, Skin = 28, Hair = 29, Slate = 30, Ochre = 31;

        // Streets: along X (z ranges) and along Z (x ranges), 14 m wide.
        private static readonly Vector2[] StreetsX = { new(-69, -55), new(5, 19), new(79, 93), new(153, 167), new(227, 241) };
        private static readonly Vector2[] StreetsZ = { new(-176, -162), new(-70, -56), new(50, 64), new(156, 170) };
        private const float CityX0 = -250, CityX1 = 250, CityZ0 = -140, CityZ1 = 300;

        private sealed class Lot
        {
            public float X0, Z0, X1, Z1, Roof, Parapet = .6f, Ground = FloorBase, Base = Street;
            public int Floors, Front, Wall, Style, Roofing;
            public bool Shops, Balconies, Bands, Unfinished, Near, SkipRoof, RawSides, Clutter = true;
            public readonly bool[] Party = new bool[4];
            public readonly float[] Neighbor = { Street, Street, Street, Street };
            public Rect Keep;
            public float FloorH => Floors > 1 ? (Roof - Base - Ground) / (Floors - 1) : Roof - Base;
        }

        public AzoteaCity(Transform parent)
        {
            this.parent = parent;
            Materials();
            Phase("materiales");
        }

        private float mark = Time.realtimeSinceStartup;

        private void Phase(string name)
        {
            if (Surfaces.Profile)
                Debug.Log($"GANGFIGHT_PHASE {(Time.realtimeSinceStartup - mark) * 1000:F0}ms ciudad/{name}");
            mark = Time.realtimeSinceStartup;
        }

        private float R() => (float)random.NextDouble();
        private static Color Lift(string hex, float k = 1.1f)
        {
            Color c = Visuals.Hex(hex) * k;
            return new Color(Mathf.Min(1, c.r), Mathf.Min(1, c.g), Mathf.Min(1, c.b), 1);
        }
        private static Vector2 Cell(int i) => Surfaces.PaletteCell(i);

        private void Materials()
        {
            string[] tints = { "DDA6A2", "D6AC66", "84B0A8", "EAE2D2", "D89C80", "B0BA8C", "98ACC6", "BBAAC6", "E8D6B0", "BE7C68" };
            Surface stuccoA = AzoteaKit.Stucco(1), stuccoB = AzoteaKit.Stucco(2);
            paints = new Material[tints.Length];
            for (int i = 0; i < tints.Length; i++)
                paints[i] = Visuals.Surface(i % 2 == 0 ? stuccoA : stuccoB, Vector2.one, Lift(tints[i]), 1, 1.2f);
            Surface mosaic = AzoteaKit.Mosaic();
            mosaics = new[]
            {
                Visuals.Surface(mosaic, Vector2.one, Lift("86A8AE")), Visuals.Surface(mosaic, Vector2.one, Lift("B88E6A")),
                Visuals.Surface(mosaic, Vector2.one, Lift("D6CDBA"))
            };
            brick = Visuals.Surface(AzoteaKit.Brick(), Vector2.one, null, 1, 1.3f);
            block = Visuals.Surface(AzoteaKit.Block(), Vector2.one, null, 1, 1.2f);
            concrete = Visuals.Surface(Surfaces.Concrete(Visuals.Hex("A9A49B"), 12, .5f, .5f, 3), Vector2.one);
            windows = Visuals.Surface(AzoteaKit.WindowAtlas(), Vector2.one, null, 1, 1.4f, Color.white * 1.6f);
            shops = Visuals.Surface(AzoteaKit.ShopAtlas(), Vector2.one, null, 1, 1.4f, Color.white * 1.4f);
            Surface coat = AzoteaKit.RoofCoat();
            roofRed = Visuals.Surface(coat, Vector2.one, Lift("B2654E", 1.16f));
            roofWhite = Visuals.Surface(coat, Vector2.one, Lift("D8D4CC", 1.16f));
            roofGreen = Visuals.Surface(coat, Vector2.one, Lift("7E9276", 1.16f));
            roofGray = Visuals.Surface(Surfaces.Concrete(Visuals.Hex("8E8A84"), 23, .75f, .5f, 6), Vector2.one);
            cap = Visuals.Surface(Surfaces.Concrete(Visuals.Hex("BDB7AD"), 24, .5f, .25f, 2), Vector2.one);
            tankBlack = Visuals.Surface(Surfaces.Concrete(Visuals.Hex("232327"), 61, .35f, 0, 1.2f), Vector2.one, null, .9f);
            tankGray = Visuals.Surface(Surfaces.Concrete(Visuals.Hex("8E8C86"), 61, .35f, 0, 1.2f), Vector2.one, null, .5f);
            tankBeige = Visuals.Surface(Surfaces.Concrete(Visuals.Hex("CDBFA6"), 61, .35f, 0, 1.2f), Vector2.one, null, .9f);
            whiteMetal = Visuals.Surface(Surfaces.PaintedMetal(Visuals.Hex("E2E0DA"), 35, .05f, .04f), new Vector2(3, 3));
            steel = Visuals.Surface(Surfaces.PaintedMetal(Visuals.Hex("4E545E"), 34, .4f, .55f), Vector2.one);
            rust = Visuals.Surface(Surfaces.PaintedMetal(Visuals.Hex("6A3A22"), 27, .9f, .9f), Vector2.one);
            props = Visuals.Palette(Surfaces.Palette(Things, "azotea-cosas"), .35f);
            tubes = Visuals.Paint(Visuals.Hex("1C2532"), .88f);
            street = Visuals.Surface(AzoteaKit.Street(), Vector2.one, null, 1, 1.2f);
            ground = Visuals.Surface(Surfaces.Concrete(Visuals.Hex("6A665E"), 23, .75f, .5f, 6), Vector2.one);
            jacaranda = Visuals.Foliage(Surfaces.Leaves(Visuals.Hex("4A3080"), Visuals.Hex("A992DE"), 66), Color.white);
            greenLeaves = Decor.Leaves(1);
            bark = Visuals.Surface(Surfaces.Bark(Visuals.Hex("5E5248"), 41), new Vector2(1, 3));
            clay = Visuals.Surface(Surfaces.Concrete(Visuals.Hex("B4603A"), 92, .3f, .2f, 1), Vector2.one, null, .7f);
            lampGlow = Visuals.Glow(Visuals.Hex("FFD9A8"), 3.2f);
            sand = Visuals.Surface(Surfaces.Ground(Visuals.Hex("B8A486"), Visuals.Hex("B8A486"), 33, 0, 0), Vector2.one);
            wire = Visuals.Paint(Visuals.Hex("17171A"), .3f);
            railing = Visuals.Foliage(IronTexture(), Color.white, .5f);
            awnings = new[]
            {
                Visuals.Textured(TextureKit.Stripes(Visuals.Hex("D8342C"), Visuals.Hex("F2EEE4"), 6), Color.white, .2f),
                Visuals.Textured(TextureKit.Stripes(Visuals.Hex("2A6AB8"), Visuals.Hex("F2EEE4"), 6), Color.white, .2f),
                Visuals.Textured(TextureKit.Stripes(Visuals.Hex("2E8A4A"), Visuals.Hex("F2D25A"), 6), Color.white, .2f)
            };
        }

        // Black wrought iron railing with a band of scrolls, as an alpha-tested card.
        private static Texture2D IronTexture()
        {
            Texture2D texture = AzoteaKit.Poster("azotea-barandal", 256, 128, (u, v) =>
            {
            float x = u * 1.9f, y = v * 1f;
            float bar = Mathf.Abs(Mathf.Repeat(x, .12f) - .06f) < .009f ? 1 : 0;
            float rail = Mathf.Abs(y - .96f) < .025f || Mathf.Abs(y - .05f) < .02f || Mathf.Abs(y - .74f) < .014f ? 1 : 0;
            Vector2 p = new(Mathf.Repeat(x, .24f) - .12f, y - .86f);
            float scroll = Mathf.Abs(p.magnitude - .07f) < .012f ? 1 : 0;
            float a = Mathf.Max(bar * (y < .74f ? 1 : 0), Mathf.Max(rail, scroll * (y > .74f ? 1 : 0)));
            return new Color(.09f, .09f, .1f, a);
            });
            texture.wrapMode = TextureWrapMode.Repeat;
            return texture;
        }

        // ---------- Layout ----------

        public void Reserve(Rect area) => reserved.Add(area);

        private bool Blocked(Rect area)
        {
            foreach (Rect r in reserved)
                if (r.Overlaps(area))
                    return true;
            return false;
        }

        // A building the stage needs in a given place (its own, the neighbor across the alley).
        public void Special(float x0, float z0, float x1, float z1, float roof, int floors, int wall, int style, int front, bool skipRoof, bool shops,
            Rect keep = default, bool[] party = null, float baseY = Street, bool bands = true)
        {
            var lot = new Lot
            {
                X0 = x0, Z0 = z0, X1 = x1, Z1 = z1, Roof = roof, Floors = floors, Wall = wall, Style = style, Front = front, SkipRoof = skipRoof,
                Shops = shops, Bands = bands, Near = true, Keep = keep, Parapet = .7f, Roofing = 1, Base = baseY
            };
            if (party != null)
                for (int i = 0; i < 4; i++)
                    lot.Party[i] = party[i];
            lots.Add(lot);
        }

        public void Build()
        {
            for (int bx = 0; bx <= StreetsZ.Length; bx++)
                for (int bz = 0; bz <= StreetsX.Length; bz++)
                {
                    float x0 = bx == 0 ? CityX0 : StreetsZ[bx - 1].y, x1 = bx == StreetsZ.Length ? CityX1 : StreetsZ[bx].x;
                    float z0 = bz == 0 ? CityZ0 : StreetsX[bz - 1].y, z1 = bz == StreetsX.Length ? CityZ1 : StreetsX[bz].x;
                    if (x1 - x0 < 20 || z1 - z0 < 20)
                        continue;
                    CityBlock(x0, z0, x1, z1);
                }
            Phase($"manzanas {lots.Count} lotes");
            foreach (Lot lot in lots)
            {
                AzoteaGeoSet g = lot.Near ? near : far;
                Facades(lot, g);
                if (!lot.SkipRoof)
                    Roof(lot, g);
            }
            Phase("edificios");
            Streets();
            Trees();
            Furniture();
            Tianguis();
            Traffic();
            Phase("calles");
            Church();
            Phase("iglesia");
            Billboards();
            Phase("espectaculares");
            Horizon();
            Phase("monumentos");
            int nearCount = near.Vertices, farCount = far.Vertices;
            near.Build(parent, "Ciudad cercana", true);
            far.Build(parent, "Ciudad lejana", false);
            Phase($"mallas {nearCount}+{farCount} vértices");
            leavesNear.Build(parent, "Árboles cercanos");
            leavesFar.Build(parent, "Árboles lejanos");
            Phase("árboles");
        }

        private void CityBlock(float x0, float z0, float x1, float z1)
        {
            float depth = z1 - z0;
            float rowDepth = Mathf.Min(22, depth * .42f);
            Row(x0, x1, z0, 1, rowDepth);
            Row(x0, x1, z1, -1, rowDepth);
            if (depth > rowDepth * 2 + 10)
            {
                Side(z0 + rowDepth + .5f, z1 - rowDepth - .5f, x0, 1);
                Side(z0 + rowDepth + .5f, z1 - rowDepth - .5f, x1, -1);
            }
            // A couple of trees in the patios.
            if (Mathf.Abs((x0 + x1) * .5f) < 140 && (z0 + z1) * .5f > -20)
                for (int i = 0; i < 2; i++)
                {
                    var foot = new Vector3(Mathf.Lerp(x0 + 22, x1 - 22, R()), Street, Mathf.Lerp(z0 + rowDepth + 3, z1 - rowDepth - 3, R()));
                    if (z1 - z0 > rowDepth * 2 + 8 && !Blocked(new Rect(foot.x - 3, foot.z - 3, 6, 6)))
                        Decor.Tree(Mathf.Abs(foot.x) < 70 && foot.z < 90 ? leavesNear : leavesFar, bark, R() < .5f ? greenLeaves : jacaranda, foot, 7 + R() * 4,
                            Decor.TreeKind.Broad, 900 + lots.Count + i);
                }
        }

        // Lots along a street edge: dir +1 has the street at z = edge on the -Z side, dir -1 on the +Z side.
        private void Row(float xa, float xb, float edge, int dir, float maxDepth)
        {
            float x = xa;
            Lot previous = null;
            while (xb - x > 3.5f)
            {
                float w = 7 + R() * 8;
                if (xb - x - w < 6)
                    w = xb - x;
                float d = 12 + R() * Mathf.Max(0, maxDepth - 12);
                float za = dir > 0 ? edge : edge - d, zb = dir > 0 ? edge + d : edge;
                // Stop at a reserved building and continue after it, so the row stays contiguous.
                bool skipped = false;
                foreach (Rect r in reserved)
                    if (r.yMin < zb && r.yMax > za && r.xMin < x + w && r.xMax > x)
                    {
                        if (r.xMin - x >= 4)
                            w = r.xMin - x;
                        else
                        {
                            x = Mathf.Max(x, r.xMax);
                            skipped = true;
                        }
                        break;
                    }
                if (skipped)
                {
                    previous = null;
                    continue;
                }
                var lot = NewLot(x, za, x + w, zb, dir > 0 ? 0 : 1);
                x += w;
                if (lot == null)
                {
                    previous = null;
                    continue;
                }
                lot.Party[2] = previous != null || x - w > xa + .1f;
                lot.Party[3] = x < xb - .1f;
                if (previous != null)
                {
                    lot.Neighbor[2] = previous.Roof;
                    previous.Neighbor[3] = lot.Roof;
                }
                previous = lot;
            }
        }

        // Lots along the side streets between the two rows: dir +1 faces -X at x = edge, dir -1 faces +X.
        private void Side(float za, float zb, float edge, int dir)
        {
            float z = za;
            while (zb - z > 3.5f)
            {
                float w = 8 + R() * 7;
                if (zb - z - w < 6)
                    w = zb - z;
                float d = 10 + R() * 8;
                float xa = dir > 0 ? edge : edge - d, xb = dir > 0 ? edge + d : edge;
                bool skipped = false;
                foreach (Rect r in reserved)
                    if (r.xMin < xb && r.xMax > xa && r.yMin < z + w && r.yMax > z)
                    {
                        if (r.yMin - z >= 4)
                            w = r.yMin - z;
                        else
                        {
                            z = Mathf.Max(z, r.yMax);
                            skipped = true;
                        }
                        break;
                    }
                if (skipped)
                    continue;
                Lot lot = NewLot(xa, z, xb, z + w, dir > 0 ? 2 : 3);
                z += w;
                if (lot == null)
                    continue;
                lot.Party[0] = lot.Party[1] = true;
            }
        }

        private Lot NewLot(float x0, float z0, float x1, float z1, int front)
        {
            var area = new Rect(x0, z0, x1 - x0, z1 - z0);
            if (Blocked(area))
                return null;
            var c = new Vector2((x0 + x1) * .5f, (z0 + z1) * .5f);
            float r = R();
            int floors = r < .12f ? 2 : r < .36f ? 3 : r < .62f ? 4 : r < .8f ? 5 : r < .9f ? 6 : r < .96f ? 7 : 8 + random.Next(5);
            // Keep the street around the fight low so falling fighters drop out of sight, and the far rows taller.
            float closest = Mathf.Max(0, Mathf.Max(Mathf.Abs(c.x) - 6.5f - (x1 - x0) * .5f, Mathf.Abs(c.y) - 5 - (z1 - z0) * .5f));
            if (closest < 14)
                floors = Mathf.Min(floors, 6);
            // Around the roof the neighborhood stays low so the view opens over the rooftops.
            if (c.magnitude < 45)
                floors = Mathf.Min(floors, 5);
            else if (c.magnitude < 80)
                floors = Mathf.Min(floors, 7);
            var lot = new Lot { X0 = x0, Z0 = z0, X1 = x1, Z1 = z1, Front = front, Floors = floors };
            float floorH = 2.85f + R() * .3f;
            lot.Roof = Street + lot.Ground + (floors - 1) * floorH;
            lot.Near = c.magnitude < 80 && c.y > -25;
            float w = R();
            int[] painted = { 0, 1, 2, 3, 3, 3, 4, 5, 6, 7, 8, 8, 9 };
            lot.Wall = w < .66f ? painted[random.Next(painted.Length)] : w < .78f ? 10 : w < .87f ? 11 : w < .94f ? 12 : 13 + random.Next(3);
            lot.Style = lot.Wall == 12 && floors >= 7 ? 5 : random.Next(5);
            lot.RawSides = R() < .55f;
            lot.Shops = R() < .7f;
            lot.Balconies = lot.Style == 3 || R() < .15f;
            lot.Bands = R() < .45f;
            lot.Unfinished = floors <= 5 && R() < .12f;
            lot.Parapet = .45f + R() * .6f;
            float k = R();
            lot.Roofing = k < .42f ? 0 : k < .72f ? 1 : k < .93f ? 2 : 3;
            lots.Add(lot);
            return lot;
        }

        // ---------- Buildings ----------

        private Material WallMaterial(int wall) => wall < 10 ? paints[wall] : wall == 10 ? brick : wall == 11 ? block : wall == 12 ? concrete : mosaics[wall - 13];
        private static float WallTile(int wall) => wall < 10 ? 5 : wall == 12 ? 3 : 2.4f;

        private static void FaceFrame(Lot l, int s, out Vector3 o, out Vector3 r, out Vector3 n, out float w)
        {
            switch (s)
            {
                case 0: o = new Vector3(l.X0, 0, l.Z0); r = Vector3.right; n = Vector3.back; w = l.X1 - l.X0; break;
                case 1: o = new Vector3(l.X1, 0, l.Z1); r = Vector3.left; n = Vector3.forward; w = l.X1 - l.X0; break;
                case 2: o = new Vector3(l.X0, 0, l.Z1); r = Vector3.back; n = Vector3.left; w = l.Z1 - l.Z0; break;
                default: o = new Vector3(l.X1, 0, l.Z0); r = Vector3.forward; n = Vector3.right; w = l.Z1 - l.Z0; break;
            }
        }

        private void Facades(Lot l, AzoteaGeoSet g)
        {
            Material wall = WallMaterial(l.Wall);
            float tile = WallTile(l.Wall);
            int sideWall = l.RawSides ? (l.Wall % 2 == 0 ? 10 : 11) : l.Wall;
            Vector2 offset = new(R() * 7, R() * 7);
            float floorH = l.FloorH;
            for (int s = 0; s < 4; s++)
            {
                FaceFrame(l, s, out Vector3 o, out Vector3 r, out Vector3 n, out float w);
                bool party = l.Party[s];
                int material = party ? sideWall : l.Wall;
                float bottom = party ? Mathf.Max(l.Base, l.Neighbor[s]) : l.Base;
                if (bottom < l.Roof - .05f)
                {
                    Vector3 bl = o + Vector3.up * bottom, br = bl + r * w, tl = o + Vector3.up * l.Roof, tr = tl + r * w;
                    float t = WallTile(material);
                    g[WallMaterial(material)].Quad(bl, br, tr, tl, new Vector2(Vector3.Dot(bl, r), bl.y) / t + offset, new Vector2(Vector3.Dot(tr, r), tr.y) / t + offset);
                }
                if (party)
                    continue;
                int bays = Mathf.Max(1, Mathf.RoundToInt(w / 3.3f));
                float bayW = w / bays;
                bool front = s == l.Front;
                for (int f = 0; f < l.Floors; f++)
                {
                    float yf = f == 0 ? l.Base : l.Base + l.Ground + (f - 1) * floorH;
                    if (f > 0 && l.Bands)
                        g[cap].Box(o + r * (w * .5f) + Vector3.up * yf + n * .03f, new Vector3(w + .04f, .16f, .06f), Quaternion.LookRotation(n), 2, offset);
                    for (int b = 0; b < bays; b++)
                    {
                        Vector3 at = o + r * ((b + .5f) * bayW) + Vector3.up * yf + n * .016f;
                        if (f == 0)
                        {
                            if (front)
                                StreetFront(l, g, at, r, n, bayW);
                            else if (R() < .55f)
                                Window(l, g, at, r, n, bayW, floorH, false);
                            continue;
                        }
                        Window(l, g, at, r, n, bayW, floorH, front);
                    }
                }
            }
        }

        private void Window(Lot l, AzoteaGeoSet g, Vector3 at, Vector3 r, Vector3 n, float bayW, float floorH, bool front)
        {
            if (l.Style == 5)
            {
                g[windows].Panel(at + Vector3.up * (floorH * .5f) - n * .006f, r * (bayW * .5f), Vector3.up * (floorH * .5f),
                    AzoteaKit.Cell(AzoteaKit.WinGlass + (R() < .3f ? 1 : 0), R() < .5f));
                return;
            }
            bool balcony = front && l.Balconies && bayW > 2.2f;
            int cell = l.Style switch
            {
                0 => R() < .15f ? AzoteaKit.WinSmall : AzoteaKit.WinSliding,
                1 => R() < .18f ? AzoteaKit.WinPlants : AzoteaKit.WinGrille,
                2 => bayW > 2.8f ? AzoteaKit.WinWide : AzoteaKit.WinSliding,
                3 => AzoteaKit.WinGrille,
                _ => AzoteaKit.WinColonial
            };
            if (balcony)
                cell = AzoteaKit.WinBalcony;
            if (l.Unfinished && R() < .2f)
                cell = AzoteaKit.WinBoarded;
            if (AzoteaKit.WindowHasLitTwin(cell) && R() < .12f)
                cell++;
            Vector2 size = AzoteaKit.WindowSize(cell);
            float w = Mathf.Min(size.x, bayW - .5f);
            float sill = cell is AzoteaKit.WinBalcony or AzoteaKit.WinBalcony + 1 ? .03f : cell is AzoteaKit.WinSmall or AzoteaKit.WinSmall + 1 ? 1.5f
                : cell is AzoteaKit.WinColonial or AzoteaKit.WinColonial + 1 ? .5f : .92f;
            g[windows].Panel(at + Vector3.up * (sill + size.y * .5f), r * (w * .5f), Vector3.up * (size.y * .5f), AzoteaKit.Cell(cell, R() < .5f));
            if (balcony)
            {
                Quaternion q = Quaternion.LookRotation(n);
                Vector3 foot = at - n * .016f;
                g[cap].Box(foot + n * .45f - Vector3.up * .07f, new Vector3(1.9f, .14f, .9f), q, 2, Vector2.zero);
                if (l.Style == 3 || R() < .5f)
                {
                    g[railing].Panel(foot + n * .88f + Vector3.up * .5f, r * .95f, Vector3.up * .5f, new Rect(0, 0, 1, 1));
                    g[railing].Panel(foot + n * .45f + r * .93f + Vector3.up * .5f, n * .43f, Vector3.up * .5f, new Rect(0, 0, .45f, 1));
                    g[railing].Panel(foot + n * .45f - r * .93f + Vector3.up * .5f, -n * .43f, Vector3.up * .5f, new Rect(0, 0, .45f, 1));
                }
                else
                    g[WallMaterial(l.Wall)].Box(foot + n * .87f + Vector3.up * .5f, new Vector3(1.9f, 1, .07f), q, WallTile(l.Wall), Vector2.zero, 4);
                if (R() < .35f && l.Near)
                    Decor.PottedPlant(l.Near ? leavesNear : leavesFar, clay, greenLeaves, foot + n * .6f + r * (R() - .5f) * 1.2f, .45f, keys++);
            }
        }

        private void StreetFront(Lot l, AzoteaGeoSet g, Vector3 at, Vector3 r, Vector3 n, float bayW)
        {
            int cell;
            float k = R();
            if (!l.Shops)
                cell = k < .55f ? AzoteaKit.ShopDoor + random.Next(2) : AzoteaKit.ShopGate + random.Next(2);
            else
            {
                int[] open = { 1, 3, 5, 11, 12, 14 }, closed = { 0, 2, 4, 10, 13, 15 };
                cell = k < .42f ? open[random.Next(open.Length)] : k < .8f ? closed[random.Next(closed.Length)] : k < .9f ? AzoteaKit.ShopGate + random.Next(2)
                    : AzoteaKit.ShopDoor + random.Next(2);
            }
            Vector2 size = AzoteaKit.FrontSize(cell);
            float w = Mathf.Min(size.x, bayW - .3f);
            g[shops].Panel(at + Vector3.up * (size.y * .5f), r * (w * .5f), Vector3.up * (size.y * .5f), AzoteaKit.Cell(cell));
            if (AzoteaKit.FrontKind(cell) == 1 && R() < .45f)
            {
                Quaternion q = Quaternion.LookRotation(n) * Quaternion.Euler(16, 0, 0);
                g[awnings[random.Next(awnings.Length)]].Box(at + Vector3.up * 2.62f + n * .52f, new Vector3(w + .1f, .04f, 1.1f), q, 0, Vector2.zero);
            }
        }

        // ---------- Roofs ----------

        private void Roof(Lot l, AzoteaGeoSet g)
        {
            Material roofing = l.Roofing switch { 0 => roofRed, 1 => roofWhite, 2 => roofGray, _ => roofGreen };
            Vector2 off = new(R() * 9, R() * 9);
            float y = l.Roof;
            g[roofing].Quad(new Vector3(l.X0, y, l.Z0), new Vector3(l.X1, y, l.Z0), new Vector3(l.X1, y, l.Z1), new Vector3(l.X0, y, l.Z1),
                new Vector2(l.X0, l.Z0) / 6 + off, new Vector2(l.X1, l.Z1) / 6 + off);
            if (l.Unfinished)
            {
                ObraNegra(l, g);
                return;
            }
            Material wall = WallMaterial(l.Wall);
            float tile = WallTile(l.Wall), p = l.Parapet, t = .15f, cx = (l.X0 + l.X1) * .5f, cz = (l.Z0 + l.Z1) * .5f;
            Vector2 wo = new(R() * 5, R() * 5);
            g[wall].Box(new Vector3(cx, y + p * .5f, l.Z0 + t * .5f), new Vector3(l.X1 - l.X0, p, t), Quaternion.identity, tile, wo, 4);
            g[wall].Box(new Vector3(cx, y + p * .5f, l.Z1 - t * .5f), new Vector3(l.X1 - l.X0, p, t), Quaternion.identity, tile, wo, 4);
            g[wall].Box(new Vector3(l.X0 + t * .5f, y + p * .5f, cz), new Vector3(t, p, l.Z1 - l.Z0 - t * 2), Quaternion.identity, tile, wo, 4 | 16 | 32);
            g[wall].Box(new Vector3(l.X1 - t * .5f, y + p * .5f, cz), new Vector3(t, p, l.Z1 - l.Z0 - t * 2), Quaternion.identity, tile, wo, 4 | 16 | 32);
            g[cap].Box(new Vector3(cx, y + p + .025f, l.Z0 + t * .5f), new Vector3(l.X1 - l.X0 + .02f, .05f, t + .02f), Quaternion.identity, 2, wo, 4);
            g[cap].Box(new Vector3(cx, y + p + .025f, l.Z1 - t * .5f), new Vector3(l.X1 - l.X0 + .02f, .05f, t + .02f), Quaternion.identity, 2, wo, 4);
            g[cap].Box(new Vector3(l.X0 + t * .5f, y + p + .025f, cz), new Vector3(t + .02f, .05f, l.Z1 - l.Z0 - t * 2), Quaternion.identity, 2, wo, 4 | 16 | 32);
            g[cap].Box(new Vector3(l.X1 - t * .5f, y + p + .025f, cz), new Vector3(t + .02f, .05f, l.Z1 - l.Z0 - t * 2), Quaternion.identity, 2, wo, 4 | 16 | 32);
            if (l.Clutter)
                Clutter(l, g);
        }

        // Rooftop life: water tanks on blocks, a service room or a stair box, solar heaters, gas, laundry, antennas,
        // dishes, drums, plants and rebar left for the next floor.
        private void Clutter(Lot l, AzoteaGeoSet g)
        {
            float m = .5f, y = l.Roof;
            var area = new Rect(l.X0 + m, l.Z0 + m, l.X1 - l.X0 - m * 2, l.Z1 - l.Z0 - m * 2);
            if (area.width < 2.5f || area.height < 2.5f)
                return;
            var taken = new List<Rect>();
            if (l.Keep.width > 0)
                taken.Add(l.Keep);
            bool detail = l.Near;
            Decor.Batch leaves = detail ? leavesNear : leavesFar;
            // The back edge (away from the street) holds the tanks.
            Vector3 back = l.Front switch { 0 => Vector3.forward, 1 => Vector3.back, 2 => Vector3.right, _ => Vector3.left };
            Quaternion facing = Quaternion.LookRotation(-back);
            if (area.width * area.height > 55 && R() < .45f)
            {
                Vector2 size = new(2.8f + R() * .8f, 2.4f + R() * .5f);
                if (Place(area, taken, size, back, .3f, out Vector2 at))
                    Cuarto(l, g, new Vector3(at.x, y, at.y), size, facing, detail);
            }
            else if (R() < .4f && Place(area, taken, new Vector2(1.7f, 2.4f), back, .5f, out Vector2 stair))
                Cuarto(l, g, new Vector3(stair.x, y, stair.y), new Vector2(1.6f, 2.3f), facing, detail);
            int tanks = 1 + (area.width * area.height > 60 ? random.Next(3) : random.Next(2));
            for (int i = 0; i < tanks; i++)
                if (Place(area, taken, new Vector2(1.3f, 1.3f), back, .8f, out Vector2 at))
                    Tinaco(g, new Vector3(at.x, y, at.y), detail, R() < .8f ? 0 : R() < .5f ? 1 : 2);
            if (R() < .3f && Place(area, taken, new Vector2(2.1f, 1.6f), back, .5f, out Vector2 heater))
                Heater(g, new Vector3(heater.x, y, heater.y), facing * Quaternion.Euler(0, 180, 0), detail);
            if (R() < .15f && Place(area, taken, new Vector2(2.4f, 1.1f), back, .2f, out Vector2 gasTank))
                GasTank(g, new Vector3(gasTank.x, y, gasTank.y), Quaternion.Euler(0, R() < .5f ? 0 : 90, 0));
            else if (R() < .4f && Place(area, taken, new Vector2(.9f, .5f), back, .4f, out Vector2 gas))
                for (int i = 0; i < 1 + random.Next(2); i++)
                {
                    var at = new Vector3(gas.x + i * .4f - .2f, y, gas.y);
                    if (detail)
                        g[whiteMetal].Add(GasCylinder(), at, Quaternion.Euler(0, R() * 360, 0), Vector3.one * .95f);
                    else
                        g[whiteMetal].Add(MeshKit.Cylinder(8), at + Vector3.up * .62f, Quaternion.identity, new Vector3(.36f, 1.24f, .36f));
                }
            if (R() < .4f && Place(area, taken, new Vector2(4.2f, .6f), Vector3.zero, 0, out Vector2 line))
                Clothesline(g, new Vector3(line.x - 1.9f, y, line.y), new Vector3(line.x + 1.9f, y, line.y));
            if (detail && R() < .35f && Place(area, taken, new Vector2(.6f, .6f), back, .3f, out Vector2 mast))
                Antenna(g, new Vector3(mast.x, y, mast.y));
            if (R() < .22f && Place(area, taken, new Vector2(.9f, .9f), back, .2f, out Vector2 dish))
                Dish(g, new Vector3(dish.x, y, dish.y), R() * 360);
            if (R() < .22f && Place(area, taken, new Vector2(.8f, .8f), Vector3.zero, 0, out Vector2 drum))
                g[props].Add(MeshKit.Cylinder(12), Matrix4x4.TRS(new Vector3(drum.x, y + .44f, drum.y), Quaternion.identity, new Vector3(.58f, .88f, .58f)), Vector2.zero,
                    Cell(Drum));
            if (detail && R() < .3f)
                for (int i = 0; i < 2 + random.Next(4); i++)
                {
                    Vector2 p = new(Mathf.Lerp(area.xMin, area.xMax, R()), area.yMin + .1f);
                    if (!Overlaps(taken, new Rect(p.x - .3f, p.y - .3f, .6f, .6f)))
                        Decor.PottedPlant(leaves, clay, R() < .3f ? jacaranda : greenLeaves, new Vector3(p.x, y, p.y), .5f + R() * .3f, keys++);
                }
            if (R() < .25f)
                Castillos(l, g, detail);
        }

        private static bool Overlaps(List<Rect> taken, Rect r)
        {
            foreach (Rect t in taken)
                if (t.Overlaps(r))
                    return true;
            return false;
        }

        // Finds a free spot of `size`, biased toward the `toward` edge by `bias` (0 anywhere, 1 against it).
        private bool Place(Rect area, List<Rect> taken, Vector2 size, Vector3 toward, float bias, out Vector2 center)
        {
            for (int attempt = 0; attempt < 14; attempt++)
            {
                float u = R(), v = R();
                if (toward.x > .5f) u = Mathf.Lerp(u, 1, bias);
                if (toward.x < -.5f) u = Mathf.Lerp(u, 0, bias);
                if (toward.z > .5f) v = Mathf.Lerp(v, 1, bias);
                if (toward.z < -.5f) v = Mathf.Lerp(v, 0, bias);
                float x = Mathf.Lerp(area.xMin + size.x * .5f, area.xMax - size.x * .5f, u);
                float z = Mathf.Lerp(area.yMin + size.y * .5f, area.yMax - size.y * .5f, v);
                var r = new Rect(x - size.x * .5f - .15f, z - size.y * .5f - .15f, size.x + .3f, size.y + .3f);
                if (area.width < size.x || area.height < size.y || Overlaps(taken, r))
                    continue;
                taken.Add(r);
                center = new Vector2(x, z);
                return true;
            }
            center = default;
            return false;
        }

        private static Mesh tinacoNear, tinacoFar, tinacoOld, gasCylinder, dishMesh;

        // The black ribbed polyethylene water tank of every Mexican roof.
        public static Mesh TinacoMesh(bool detail)
        {
            if (detail ? tinacoNear : tinacoFar)
                return detail ? tinacoNear : tinacoFar;
            if (!detail)
                return tinacoFar = MeshKit.Lathe("tinaco-azotea-lejos", new[]
                {
                    new Vector2(0, 0), new Vector2(.02f, .5f), new Vector2(.1f, .545f), new Vector2(.65f, .55f), new Vector2(1.15f, .545f), new Vector2(1.27f, .5f),
                    new Vector2(1.4f, .3f), new Vector2(1.47f, .22f), new Vector2(1.5f, 0)
                }, 10);
            var profile = new List<Vector2> { new(0, 0), new(.015f, .47f), new(.05f, .52f) };
            int ribs = 9;
            for (int i = 0; i < ribs; i++)
            {
                float y = .12f + i * (1.08f / ribs);
                profile.Add(new Vector2(y, .54f));
                profile.Add(new Vector2(y + .54f / ribs, .556f));
            }
            profile.AddRange(new[] { new Vector2(1.22f, .545f), new Vector2(1.3f, .5f), new Vector2(1.37f, .41f), new Vector2(1.42f, .28f),
                new Vector2(1.44f, .25f), new Vector2(1.47f, .245f), new Vector2(1.49f, .2f), new Vector2(1.5f, 0) });
            Mesh mesh = MeshKit.Lathe(detail ? "tinaco-azotea" : "tinaco-azotea-lejos", profile.ToArray(), detail ? 28 : 12);
            return detail ? tinacoNear = mesh : tinacoFar = mesh;
        }

        private static Mesh OldTinaco() => tinacoOld ? tinacoOld : tinacoOld = MeshKit.Lathe("tinaco-asbesto", new[]
        {
            new Vector2(0, 0), new Vector2(.01f, .5f), new Vector2(1.05f, .5f), new Vector2(1.07f, .53f), new Vector2(1.1f, .52f), new Vector2(1.3f, .12f),
            new Vector2(1.32f, 0)
        }, 16);

        public static Mesh GasCylinder() => gasCylinder ? gasCylinder : gasCylinder = MeshKit.Lathe("cilindro-gas-azotea", MeshKit.SmoothProfile(new[]
        {
            new Vector2(0, 0), new Vector2(.02f, .17f), new Vector2(.1f, .18f), new Vector2(1.05f, .18f), new Vector2(1.2f, .12f), new Vector2(1.26f, .04f),
            new Vector2(1.3f, .04f), new Vector2(1.31f, 0)
        }), 16);

        public static Mesh DishMesh() => dishMesh ? dishMesh : dishMesh = MeshKit.Lathe("parabola-azotea", new[]
        {
            new Vector2(0, 0), new Vector2(.04f, .18f), new Vector2(.1f, .3f), new Vector2(.17f, .4f), new Vector2(.175f, .41f)
        }, 20);

        private void Tinaco(AzoteaGeoSet g, Vector3 p, bool detail, int kind)
        {
            float baseH = .28f;
            g[block].Box(p + new Vector3(-.28f, baseH * .5f, 0), new Vector3(.38f, baseH, 1.05f), Quaternion.identity, 2.4f, Vector2.zero, 4);
            g[block].Box(p + new Vector3(.28f, baseH * .5f, 0), new Vector3(.38f, baseH, 1.05f), Quaternion.identity, 2.4f, Vector2.zero, 4);
            Quaternion spin = Quaternion.Euler(0, R() * 360, 0);
            float s = .85f + R() * .2f;
            if (kind == 1)
                g[tankGray].Add(OldTinaco(), p + Vector3.up * baseH, spin, Vector3.one * s);
            else
                g[kind == 0 ? tankBlack : tankBeige].Add(TinacoMesh(detail), p + Vector3.up * baseH, spin, Vector3.one * s);
            if (detail)
            {
                // Float valve feed and the outlet pipe down to the roof.
                g[props].Add(MeshKit.Cylinder(6), Matrix4x4.TRS(p + new Vector3(.45f * s, baseH + .6f, 0), Quaternion.identity, new Vector3(.05f, 1.2f, .05f)),
                    Vector2.zero, Cell(White));
            }
        }

        // A service room (cuarto de azotea) or a stair box: walls, a door, a small window and its own slab.
        private void Cuarto(Lot l, AzoteaGeoSet g, Vector3 c, Vector2 size, Quaternion facing, bool detail)
        {
            float h = 2.35f + R() * .2f;
            int wallIndex = R() < .4f ? 11 : l.Wall;
            Material wall = WallMaterial(wallIndex);
            Vector2 off = new(R() * 5, R() * 5);
            g[wall].Box(c + Vector3.up * (h * .5f), new Vector3(size.x, h, size.y), facing, WallTile(wallIndex), off, 4);
            g[cap].Box(c + Vector3.up * (h + .06f), new Vector3(size.x + .2f, .12f, size.y + .2f), facing, 2, off);
            Vector3 n = facing * Vector3.forward, r = facing * Vector3.left;
            Vector3 face = c + n * (size.y * .5f + .014f);
            g[shops].Panel(face + r * (-size.x * .22f) + Vector3.up * 1.15f, r * .55f, Vector3.up * 1.15f, AzoteaKit.Cell(AzoteaKit.ShopDoor + random.Next(2)));
            if (size.x > 2)
                g[windows].Panel(face + r * (size.x * .25f) + Vector3.up * 1.6f, r * .4f, Vector3.up * .35f,
                    AzoteaKit.Cell(AzoteaKit.WinSmall + (R() < .25f ? 1 : 0)));
            // A small window and a vent pipe at the back, a light over the door.
            Vector3 back = c - n * (size.y * .5f + .014f);
            g[windows].Panel(back + r * (size.x * .15f) + Vector3.up * 1.6f, -r * .4f, Vector3.up * .35f, AzoteaKit.Cell(AzoteaKit.WinSmall));
            g[steel].Add(MeshKit.Cylinder(6), c + r * (size.x * .5f - .2f) - n * (size.y * .5f - .2f) + Vector3.up * (h + .45f), Quaternion.identity, new Vector3(.08f, .9f, .08f));
            if (detail)
                g[lampGlow].Add(MeshKit.Sphere(6, 4), face + r * (-size.x * .22f) + Vector3.up * 2.4f + n * .08f, Quaternion.identity, Vector3.one * .09f);
            if (size.x > 2 && R() < .45f)
                Tinaco(g, c + Vector3.up * (h + .12f) + facing * new Vector3(0, 0, -size.y * .2f), detail, 0);
        }

        // Solar water heater: a rack of evacuated glass tubes under a white tank.
        private void Heater(AzoteaGeoSet g, Vector3 p, Quaternion q, bool detail)
        {
            Vector3 tank = p + q * new Vector3(0, 1.2f, .45f);
            g[whiteMetal].Add(MeshKit.Capsule(.2f, 1.55f, 12, 3), tank, q * Quaternion.Euler(0, 0, 90), Vector3.one);
            if (detail)
                for (int i = 0; i < 13; i++)
                {
                    Vector3 x = q * new Vector3(-.75f + i * .125f, 0, 0);
                    Vector3 top = tank + x + q * new Vector3(0, -.1f, -.12f), bottom = p + x + q * new Vector3(0, .22f, -.8f);
                    g[tubes].Add(MeshKit.Cylinder(6), (top + bottom) * .5f, Quaternion.FromToRotation(Vector3.up, top - bottom),
                        new Vector3(.058f, (top - bottom).magnitude, .058f));
                }
            else
                g[tubes].Box(p + q * new Vector3(0, .7f, -.18f), new Vector3(1.6f, .06f, 1.25f), q * Quaternion.Euler(-48, 0, 0), 0, Vector2.zero);
            foreach (float side in new[] { -.85f, .85f })
            {
                g[steel].Box(p + q * new Vector3(side, .6f, .45f), new Vector3(.04f, 1.2f, .04f), q, 0, Vector2.zero);
                g[steel].Box(p + q * new Vector3(side, .5f, -.2f), new Vector3(.04f, .04f, 1.45f), q * Quaternion.Euler(-48, 0, 0), 0, Vector2.zero);
            }
        }

        private void GasTank(AzoteaGeoSet g, Vector3 p, Quaternion q)
        {
            g[whiteMetal].Add(MeshKit.Capsule(.42f, 1.45f, 16, 4), p + Vector3.up * .62f, q * Quaternion.Euler(0, 0, 90), Vector3.one);
            foreach (float side in new[] { -.5f, .5f })
                g[steel].Box(p + q * new Vector3(side, .14f, 0), new Vector3(.12f, .28f, .7f), q, 0, Vector2.zero);
            g[props].Add(MeshKit.Cylinder(10), Matrix4x4.TRS(p + Vector3.up * 1.08f, q, new Vector3(.22f, .1f, .22f)), Vector2.zero, Cell(Yellow));
        }

        private void Clothesline(AzoteaGeoSet g, Vector3 a, Vector3 b)
        {
            foreach (Vector3 post in new[] { a, b })
                g[steel].Add(MeshKit.Cylinder(6), post + Vector3.up * .9f, Quaternion.identity, new Vector3(.05f, 1.8f, .05f));
            Vector3 ta = a + Vector3.up * 1.74f, tb = b + Vector3.up * 1.74f;
            g[wire].Add(MeshKit.Tube($"tendedero-ciudad-{keys++}", MeshKit.Cable(ta, tb, .08f, 8), .01f, 4), Vector3.zero, Quaternion.identity, Vector3.one);
            Quaternion yaw = Quaternion.LookRotation(Vector3.Cross(tb - ta, Vector3.up).normalized);
            int garments = 3 + random.Next(4);
            int[] colors = { White, Red, Blue, Yellow, Pink, Teal, Denim, Orange, Purple, Beige, Black, Sky };
            for (int i = 0; i < garments; i++)
            {
                float t = (i + .5f + (R() - .5f) * .3f) / garments;
                float h = .45f + R() * .45f, w = .35f + R() * .3f;
                Vector3 hang = MeshKit.Sag(ta, tb, .08f, t) + Vector3.down * (h * .5f + .02f);
                g[props].Add(AzoteaKit.SimpleBox(), Matrix4x4.TRS(hang, yaw * Quaternion.Euler(R() * 10 - 5, 0, 0), new Vector3(w, h, .03f)),
                    Vector2.zero, Cell(colors[random.Next(colors.Length)]));
            }
        }

        private void Antenna(AzoteaGeoSet g, Vector3 p)
        {
            float h = 2.4f + R() * 1.6f;
            g[steel].Add(MeshKit.Cylinder(6), p + Vector3.up * (h * .5f), Quaternion.identity, new Vector3(.05f, h, .05f));
            Quaternion yaw = Quaternion.Euler(0, R() * 360, 0);
            g[steel].Add(MeshKit.Cylinder(5), p + Vector3.up * (h - .1f), yaw * Quaternion.Euler(90, 0, 0), new Vector3(.03f, 1.3f, .03f));
            for (int i = 0; i < 6; i++)
                g[steel].Add(MeshKit.Cylinder(4), p + Vector3.up * (h - .1f) + yaw * new Vector3(0, 0, -.6f + i * .24f), yaw * Quaternion.Euler(0, 0, 90),
                    new Vector3(.022f, .75f - i * .07f, .022f));
        }

        private void Dish(AzoteaGeoSet g, Vector3 p, float yaw)
        {
            Quaternion q = Quaternion.Euler(0, yaw, 0);
            g[steel].Add(MeshKit.Cylinder(6), p + Vector3.up * .35f, Quaternion.identity, new Vector3(.05f, .7f, .05f));
            g[whiteMetal].Add(DishMesh(), p + Vector3.up * .72f, q * Quaternion.Euler(-62, 0, 0), Vector3.one * 1.5f);
            g[steel].Add(MeshKit.Cylinder(5), p + Vector3.up * .72f + q * new Vector3(0, .15f, .22f), q * Quaternion.Euler(-30, 0, 0), new Vector3(.025f, .5f, .025f));
        }

        // Columns left with their rebar sticking out for the next floor.
        private void Castillos(Lot l, AzoteaGeoSet g, bool detail)
        {
            float y = l.Roof;
            foreach (Vector2 c in new[] { new Vector2(l.X0 + .2f, l.Z0 + .2f), new Vector2(l.X1 - .2f, l.Z0 + .2f), new Vector2(l.X0 + .2f, l.Z1 - .2f),
                         new Vector2(l.X1 - .2f, l.Z1 - .2f) })
            {
                float h = l.Parapet + .15f + R() * .4f;
                g[concrete].Box(new Vector3(c.x, y + h * .5f, c.y), new Vector3(.25f, h, .25f), Quaternion.identity, 2, Vector2.zero, 4);
                if (!detail)
                    continue;
                for (int i = 0; i < 4; i++)
                {
                    var o = new Vector3((i % 2) * .14f - .07f, 0, (i / 2) * .14f - .07f);
                    float len = .5f + R() * .6f;
                    g[rust].Add(MeshKit.Cylinder(4), new Vector3(c.x, y + h + len * .5f, c.y) + o, Quaternion.Euler(R() * 10 - 5, 0, R() * 10 - 5),
                        new Vector3(.018f, len, .018f));
                }
            }
        }

        // An unfinished upper floor: columns with rebar, half-built block walls and a pile of blocks and sand.
        private void ObraNegra(Lot l, AzoteaGeoSet g)
        {
            float y = l.Roof, h = 2.6f;
            var posts = new List<Vector3>();
            foreach (var (a, b) in new[] { (new Vector2(l.X0, l.Z0), new Vector2(l.X1, l.Z0)), (new Vector2(l.X1, l.Z0), new Vector2(l.X1, l.Z1)),
                         (new Vector2(l.X1, l.Z1), new Vector2(l.X0, l.Z1)), (new Vector2(l.X0, l.Z1), new Vector2(l.X0, l.Z0)) })
            {
                int spans = Mathf.Max(1, Mathf.RoundToInt((b - a).magnitude / 3.5f));
                Vector2 inward = new Vector2(-(b - a).y, (b - a).x).normalized * .13f;
                for (int i = 0; i < spans; i++)
                {
                    Vector2 p0 = Vector2.Lerp(a, b, (float)i / spans) + inward, p1 = Vector2.Lerp(a, b, (float)(i + 1) / spans) + inward;
                    posts.Add(new Vector3(p0.x, y, p0.y));
                    float wall = R();
                    if (wall < .65f)
                    {
                        float wh = wall < .3f ? h : .4f + R() * 1.6f;
                        Vector2 mid = (p0 + p1) * .5f;
                        Quaternion q = Quaternion.LookRotation(new Vector3(inward.x, 0, inward.y));
                        g[block].Box(new Vector3(mid.x, y + wh * .5f, mid.y), new Vector3((p1 - p0).magnitude - .25f, wh, .15f), q, 2.4f, Vector2.zero, 4);
                    }
                }
            }
            foreach (Vector3 p in posts)
            {
                g[concrete].Box(p + Vector3.up * (h * .5f), new Vector3(.25f, h, .25f), Quaternion.identity, 2, Vector2.zero, 4);
                if (l.Near)
                    for (int i = 0; i < 4; i++)
                        g[rust].Add(MeshKit.Cylinder(4), p + new Vector3((i % 2) * .14f - .07f, h + .35f, (i / 2) * .14f - .07f), Quaternion.Euler(R() * 8 - 4, 0, R() * 8 - 4),
                            new Vector3(.018f, .7f, .018f));
            }
            var pile = new Vector3(Mathf.Lerp(l.X0 + 2, l.X1 - 2, R()), y, Mathf.Lerp(l.Z0 + 2, l.Z1 - 2, R()));
            g[sand].Add(MeshKit.Lathe("arena-obra", MeshKit.SmoothProfile(new[] { new Vector2(0, 1), new Vector2(.35f, .7f), new Vector2(.7f, .25f), new Vector2(.8f, 0) }), 14),
                pile, Quaternion.Euler(0, R() * 360, 0), new Vector3(1.1f, .9f, 1.1f));
            for (int i = 0; i < 9; i++)
                g[block].Box(pile + new Vector3(1.6f + (i % 3) * .42f, .1f + (i / 3) * .2f, -.5f), new Vector3(.4f, .2f, .2f), Quaternion.identity, 2.4f, Vector2.zero, 4);
        }

        // ---------- Streets ----------

        private void Streets()
        {
            AzoteaGeo ground = far[this.ground];
            float y = Street - .03f;
            ground.Quad(new Vector3(-560, y, -560), new Vector3(560, y, -560), new Vector3(560, y, 560), new Vector3(-560, y, 560), new Vector2(-70, -70), new Vector2(70, 70));
            AzoteaGeo road = far[street];
            float yr = Street + .01f;
            foreach (Vector2 sz in StreetsX)
            {
                float xa = CityX0;
                foreach (Vector2 cross in StreetsZ)
                {
                    StreetX(road, xa, cross.x, sz.x, sz.y, yr);
                    road.Quad(new Vector3(cross.x, yr, sz.x), new Vector3(cross.y, yr, sz.x), new Vector3(cross.y, yr, sz.y), new Vector3(cross.x, yr, sz.y),
                        new Vector2(.22f, 0), new Vector2(.45f, .3f));
                    xa = cross.y;
                }
                StreetX(road, xa, CityX1, sz.x, sz.y, yr);
            }
            foreach (Vector2 sx in StreetsZ)
            {
                float za = CityZ0;
                foreach (Vector2 cross in StreetsX)
                {
                    StreetZ(road, za, cross.x, sx.x, sx.y, yr);
                    za = cross.y;
                }
                StreetZ(road, za, CityZ1, sx.x, sx.y, yr);
            }
        }

        private static void StreetX(AzoteaGeo road, float xa, float xb, float z0, float z1, float y) =>
            road.Quad(new Vector3(xa, y, z0), new Vector3(xb, y, z0), new Vector3(xb, y, z1), new Vector3(xa, y, z1),
                new Vector2(0, xa / 14), new Vector2(0, xb / 14), new Vector2(1, xb / 14), new Vector2(1, xa / 14));

        private static void StreetZ(AzoteaGeo road, float za, float zb, float x0, float x1, float y) =>
            road.Quad(new Vector3(x0, y, za), new Vector3(x1, y, za), new Vector3(x1, y, zb), new Vector3(x0, y, zb),
                new Vector2(0, za / 14), new Vector2(1, za / 14), new Vector2(1, zb / 14), new Vector2(0, zb / 14));

        private bool InCrossing(float x, float z)
        {
            foreach (Vector2 s in StreetsZ)
                if (x > s.x - 2 && x < s.y + 2)
                    foreach (Vector2 t in StreetsX)
                        if (z > t.x - 2 && z < t.y + 2)
                            return true;
            return false;
        }

        private static bool Visible(Vector3 p) => p.z > -30 && Mathf.Abs(p.x) < 215 && p.z < 245;

        // Jacarandas in bloom and ash trees along the sidewalks.
        private void Trees()
        {
            int seed = 0;
            foreach (Vector2 s in StreetsX)
                foreach (float z in new[] { s.x + 1.25f, s.y - 1.25f })
                    for (float x = CityX0 + 6; x < CityX1; x += 10 + R() * 5)
                        PlantTree(new Vector3(x, Street, z), seed++);
            foreach (Vector2 s in StreetsZ)
                foreach (float x in new[] { s.x + 1.25f, s.y - 1.25f })
                    for (float z = CityZ0 + 6; z < CityZ1; z += 10 + R() * 5)
                        PlantTree(new Vector3(x, Street, z), seed++);
        }

        private void PlantTree(Vector3 foot, int seed)
        {
            if (!Visible(foot) || InCrossing(foot.x, foot.z) || R() < .3f || Blocked(new Rect(foot.x - 1, foot.z - 1, 2, 2)))
                return;
            bool close = foot.magnitude < 75;
            Decor.Tree(close ? leavesNear : leavesFar, bark, R() < .66f ? jacaranda : greenLeaves, foot, 7.5f + R() * 4, Decor.TreeKind.Broad, 300 + seed % 40);
        }

        // Street lamps, concrete poles and the cables strung between them.
        private void Furniture()
        {
            foreach (Vector2 s in StreetsX)
            {
                float z = s.x + .6f;
                Vector3 previous = Vector3.zero;
                for (float x = CityX0 + 10; x < CityX1; x += 26)
                {
                    var foot = new Vector3(x, Street, z);
                    if (!Visible(foot) || InCrossing(x, z))
                    {
                        previous = Vector3.zero;
                        continue;
                    }
                    AzoteaGeo pole = (foot.magnitude < 75 ? near : far)[concrete];
                    pole.Add(MeshKit.Cylinder(8, true, .6f), foot + Vector3.up * 4.5f, Quaternion.identity, new Vector3(.26f, 9, .26f));
                    (foot.magnitude < 75 ? near : far)[steel].Add(MeshKit.Tube("brazo-lampara", new[] { new Vector3(0, 8.4f, 0), new Vector3(0, 8.9f, .6f), new Vector3(0, 8.9f, 1.8f) }, .05f, 5),
                        foot, Quaternion.identity, Vector3.one);
                    far[lampGlow].Add(MeshKit.RoundedBox(new Vector3(.32f, .12f, .6f), .04f, 1), foot + new Vector3(0, 8.82f, 1.9f), Quaternion.identity, Vector3.one);
                    Vector3 top = foot + Vector3.up * 8.6f;
                    if (previous != Vector3.zero)
                        for (int i = 0; i < 2; i++)
                            far[wire].Add(MeshKit.Tube($"cable-calle-{keys++}", MeshKit.Cable(previous + Vector3.up * i * .3f, top + Vector3.up * i * .3f, .6f + i * .2f, 8), .025f, 4),
                                Vector3.zero, Quaternion.identity, Vector3.one);
                    previous = top;
                }
            }
        }

        // A tianguis: rows of pink, blue and yellow tarps over the stalls on a street, with shoppers.
        private void Tianguis()
        {
            Vector2 s = StreetsX[2];
            int[] tarps = { TarpPink, TarpPink, TarpBlue, TarpYellow, TarpOrange, TarpGreen, TarpPink, White };
            int[] shirts = { White, Red, Blue, Yellow, Pink, Teal, Green, Orange, Purple, Denim, Black, Beige };
            Mesh cube = AzoteaKit.SimpleBox();
            Vector3 tarp = new(2.9f, .04f, 2.7f), table = new(2.4f, .7f, 1.1f);
            Mesh body = MeshKit.Capsule(.2f, .55f, 8, 2), head = MeshKit.Sphere(8, 6);
            foreach (float row in new[] { s.x + 4.3f, s.y - 4.3f })
            {
                float slope = row < (s.x + s.y) * .5f ? -9 : 9;
                for (float x = -46; x < 36; x += 3.05f)
                {
                    if (R() < .08f)
                        continue;
                    var at = new Vector3(x, Street, row);
                    float hgt = 2.35f + R() * .35f;
                    far[props].Add(cube, Matrix4x4.TRS(at + Vector3.up * hgt, Quaternion.Euler(slope + R() * 4 - 2, R() * 4 - 2, 0), tarp), Vector2.zero,
                        Cell(tarps[random.Next(tarps.Length)]));
                    far[props].Add(cube, Matrix4x4.TRS(at + Vector3.up * .45f + new Vector3(0, 0, slope > 0 ? -.4f : .4f), Quaternion.identity, table), Vector2.zero,
                        Cell(shirts[random.Next(shirts.Length)]));
                }
            }
            for (int i = 0; i < 70; i++)
            {
                var at = new Vector3(-45 + R() * 80, Street, (s.x + s.y) * .5f + (R() - .5f) * 4.5f);
                int shirt = shirts[random.Next(shirts.Length)];
                far[props].Add(body, Matrix4x4.TRS(at + Vector3.up * .75f, Quaternion.identity, Vector3.one), Vector2.zero, Cell(shirt));
                far[props].Add(head, Matrix4x4.TRS(at + Vector3.up * 1.48f, Quaternion.identity, Vector3.one * .26f), Vector2.zero, Cell(R() < .7f ? Hair : Skin));
            }
        }

        // Parked cars along the curbs and a little traffic on the far avenue.
        private void Traffic()
        {
            int[] colors = { CarWhite, CarWhite, Silver, Silver, Red, Maroon, Black, Blue, Taxi, Taxi, Gray, Sky };
            foreach (Vector2 s in StreetsZ)
                foreach (float x in new[] { s.x + 3.6f, s.y - 3.6f })
                    for (float z = CityZ0 + 8; z < CityZ1; z += 5.5f + R() * 4)
                    {
                        var p = new Vector3(x, Street, z);
                        if (!Visible(p) || InCrossing(x, z) || R() < .35f)
                            continue;
                        Car(p.magnitude < 75 ? near : far, p, Quaternion.Euler(0, R() < .5f ? 0 : 180, 0), colors[random.Next(colors.Length)]);
                    }
            foreach (Vector2 s in StreetsX)
            {
                if (s.x == StreetsX[2].x)
                    continue;
                foreach (float z in new[] { s.x + 3.6f, s.y - 3.6f })
                    for (float x = CityX0 + 8; x < CityX1; x += 5.5f + R() * 4)
                    {
                        var p = new Vector3(x, Street, z);
                        if (!Visible(p) || InCrossing(x, z) || R() < .4f)
                            continue;
                        Car(p.magnitude < 75 ? near : far, p, Quaternion.Euler(0, R() < .5f ? 90 : 270, 0), colors[random.Next(colors.Length)]);
                    }
            }
            // Moving cars and a green microbus on two avenues.
            var moving = new List<(Transform car, Vector3 start, Vector3 direction, float length, float speed, float phase)>();
            for (int i = 0; i < 10; i++)
            {
                bool alongZ = i < 6;
                Vector2 s = alongZ ? StreetsZ[2] : StreetsX[3];
                bool forward = i % 2 == 0;
                float lane = forward ? s.x + 5.6f : s.y - 5.6f;
                var host = new GameObject("Coche").transform;
                host.SetParent(parent, false);
                var geo = new AzoteaGeoSet();
                bool micro = i == 1 || i == 6;
                Car(geo, Vector3.zero, Quaternion.identity, micro ? Micro : colors[random.Next(colors.Length)], micro);
                geo.Build(host, "Coche", false);
                Vector3 direction = alongZ ? (forward ? Vector3.forward : Vector3.back) : (forward ? Vector3.right : Vector3.left);
                Vector3 start = alongZ ? new Vector3(lane, Street, forward ? -40 : 240) : new Vector3(forward ? -220 : 220, Street, lane);
                moving.Add((host, start, direction, alongZ ? 280 : 440, (alongZ ? 7 : 9) + R() * 4, R() * 400));
            }
            StageMotion.On(parent).Add(time =>
            {
                foreach (var (car, start, direction, length, speed, phase) in moving)
                {
                    car.localPosition = start + direction * Mathf.Repeat(time * speed + phase, length);
                    car.localRotation = Quaternion.LookRotation(direction);
                }
            });
        }

        private void Car(AzoteaGeoSet g, Vector3 p, Quaternion q, int color, bool micro = false)
        {
            AzoteaGeo geo = g[props];
            if (g == far)
            {
                // From afar a car is a painted body, a dark cabin and a roof.
                Mesh cube = AzoteaKit.SimpleBox();
                float l = 4.2f + R() * .4f;
                geo.Add(cube, Matrix4x4.TRS(p + q * new Vector3(0, .6f, 0), q, new Vector3(1.75f, .7f, l)), Vector2.zero, Cell(color));
                geo.Add(cube, Matrix4x4.TRS(p + q * new Vector3(0, 1.15f, -.15f), q, new Vector3(1.55f, .45f, l * .5f)), Vector2.zero, Cell(Glass));
                geo.Add(cube, Matrix4x4.TRS(p + q * new Vector3(0, 1.39f, -.15f), q, new Vector3(1.4f, .04f, l * .42f)), Vector2.zero, Cell(color == Taxi ? White : color));
                return;
            }
            if (micro)
            {
                geo.Add(MeshKit.RoundedBox(new Vector3(2.3f, 1.9f, 7.2f), .25f, 2), Matrix4x4.TRS(p + q * new Vector3(0, 1.35f, 0), q, Vector3.one), Vector2.zero, Cell(Micro));
                geo.Add(MeshKit.RoundedBox(new Vector3(2.32f, .55f, 6.6f), .1f, 1), Matrix4x4.TRS(p + q * new Vector3(0, 1.75f, .1f), q, Vector3.one), Vector2.zero, Cell(Glass));
                geo.Add(MeshKit.RoundedBox(new Vector3(2.1f, .08f, 6.8f), .03f, 1), Matrix4x4.TRS(p + q * new Vector3(0, 2.33f, 0), q, Vector3.one), Vector2.zero, Cell(White));
                return;
            }
            float length = 4.1f + R() * .5f;
            geo.Add(MeshKit.RoundedBox(new Vector3(1.75f, .62f, length), .18f, 2), Matrix4x4.TRS(p + q * new Vector3(0, .58f, 0), q, Vector3.one), Vector2.zero, Cell(color));
            geo.Add(MeshKit.RoundedBox(new Vector3(1.56f, .52f, length * .5f), .14f, 2), Matrix4x4.TRS(p + q * new Vector3(0, 1.12f, -.15f), q, Vector3.one), Vector2.zero,
                Cell(Glass));
            geo.Add(MeshKit.RoundedBox(new Vector3(1.4f, .05f, length * .42f), .02f, 1), Matrix4x4.TRS(p + q * new Vector3(0, 1.38f, -.15f), q, Vector3.one), Vector2.zero,
                Cell(color == Taxi ? White : color));
            foreach (float side in new[] { -.8f, .8f })
                foreach (float axle in new[] { -length * .32f, length * .32f })
                    geo.Add(MeshKit.Cylinder(10), Matrix4x4.TRS(p + q * new Vector3(side, .33f, axle), q * Quaternion.Euler(0, 0, 90), new Vector3(.62f, .22f, .62f)), Vector2.zero,
                        Cell(Tire));
        }

        // ---------- Landmarks ----------

        // The parish church across the street: tezontle nave with a white vault, two bell towers with talavera
        // cupolas and a dome of yellow and blue glazed tiles on a drum with windows.
        private void Church()
        {
            Material tezontle = Visuals.Surface(Surfaces.Tezontle(17, 3), Vector2.one, null, 1, 1.3f);
            Material cantera = Visuals.Surface(Surfaces.Masonry(Visuals.Hex("C9BBA0"), Visuals.Hex("8E8676"), 3, 18, .15f, null, .4f, 2), Vector2.one);
            Material vault = Visuals.Surface(AzoteaKit.Stucco(3), Vector2.one, Lift("E4D8BE"), 1, 1.1f);
            Material tiles = Visuals.Surface(AzoteaKit.DomeTiles(), Vector2.one, null, 1, 1.2f);
            Material cupolin = tiles;
            Material gold = Visuals.Paint(Visuals.Hex("D8A63A"), .7f, 1);
            Material bronze = Visuals.Paint(Visuals.Hex("4A3A26"), .5f, .8f);
            Material dark = Visuals.Paint(Visuals.Hex("16141A"), .3f);
            AzoteaGeoSet g = near;
            float cx = -24, front = 26, back = 62, half = 6.5f, wallTop = Street + 11, crossing = 45;
            Vector2 o = new(.3f, .7f);
            // Nave walls and the vault, with buttresses along the sides.
            g[tezontle].Box(new Vector3(cx, (Street + wallTop) * .5f, (front + back) * .5f), new Vector3(half * 2, wallTop - Street, back - front), Quaternion.identity, 3, o, 4);
            Mesh barrel = MeshKit.Sheet("boveda-iglesia", 16, 8, (u, v) => new Vector3(Mathf.Cos(u * Mathf.PI) * half, Mathf.Sin(u * Mathf.PI) * half * .55f, v * (back - front)),
                (u, v) => new Vector2(u * half * 2 / 5, v * (back - front) / 5), true);
            g[vault].Add(barrel, new Vector3(cx, wallTop, front), Quaternion.identity, Vector3.one);
            for (float z = front + 4; z < back - 2; z += 6)
                foreach (float side in new[] { -1f, 1f })
                    g[tezontle].Box(new Vector3(cx + side * (half + .5f), (Street + wallTop - 1.5f) * .5f, z), new Vector3(1, wallTop - 1.5f - Street, 1.4f), Quaternion.identity, 3, o, 4);
            // Transept arms at the crossing.
            g[tezontle].Box(new Vector3(cx, (Street + wallTop) * .5f, crossing), new Vector3(half * 2 + 8, wallTop - Street, 9), Quaternion.identity, 3, o, 4);
            g[vault].Box(new Vector3(cx, wallTop + .3f, crossing), new Vector3(half * 2 + 8.2f, .6f, 9.2f), Quaternion.identity, 5, o, 4);
            g[cantera].Box(new Vector3(cx, wallTop - .2f, (front + back) * .5f), new Vector3(half * 2 + .3f, .4f, back - front + .3f), Quaternion.identity, 2, o, 4 | 8);
            // Drum with windows, the tiled dome, the lantern and the cross.
            float drumY = wallTop + half * .55f - .4f;
            g[cantera].Add(MeshKit.Cylinder(16), new Vector3(cx, drumY + 1.9f, crossing), Quaternion.identity, new Vector3(9.4f, 3.8f, 9.4f));
            for (int i = 0; i < 8; i++)
            {
                Quaternion turn = Quaternion.Euler(0, i * 45 + 22.5f, 0);
                g[dark].Box(new Vector3(cx, drumY + 2, crossing) + turn * new Vector3(0, 0, 4.72f), new Vector3(.9f, 1.8f, .1f), turn, 0, Vector2.zero);
                g[cantera].Box(new Vector3(cx, drumY + 1.9f, crossing) + turn * Quaternion.Euler(0, 22.5f, 0) * new Vector3(0, 0, 4.75f), new Vector3(.45f, 3.8f, .4f),
                    turn * Quaternion.Euler(0, 22.5f, 0), 2, o);
            }
            g[cantera].Add(MeshKit.Torus(4.75f, .18f, 32, 6), new Vector3(cx, drumY + 3.85f, crossing), Quaternion.identity, Vector3.one);
            Mesh dome = MeshKit.Lathe("cupula-azotea", MeshKit.SmoothProfile(new[]
            {
                new Vector2(0, 1), new Vector2(.3f, .97f), new Vector2(.6f, .83f), new Vector2(.85f, .52f), new Vector2(.97f, .2f), new Vector2(1, 0)
            }), 40);
            g[tiles].Add(dome, new Vector3(cx, drumY + 3.9f, crossing), Quaternion.identity, new Vector3(4.7f, 4.6f, 4.7f));
            float lantern = drumY + 8.4f;
            g[cantera].Add(MeshKit.Cylinder(10), new Vector3(cx, lantern + .7f, crossing), Quaternion.identity, new Vector3(1.6f, 1.4f, 1.6f));
            g[cupolin].Add(dome, new Vector3(cx, lantern + 1.4f, crossing), Quaternion.identity, new Vector3(.9f, .9f, .9f));
            g[gold].Box(new Vector3(cx, lantern + 3.0f, crossing), new Vector3(.12f, 1.5f, .12f), Quaternion.identity, 0, Vector2.zero);
            g[gold].Box(new Vector3(cx, lantern + 3.3f, crossing), new Vector3(.8f, .12f, .12f), Quaternion.identity, 0, Vector2.zero);
            // Facade and the twin bell towers.
            g[cantera].Box(new Vector3(cx, (Street + wallTop + 4.6f) * .5f, front - .3f), new Vector3(half * 2 - 2, wallTop + 4.6f - Street, .8f), Quaternion.identity, 2, o, 4);
            g[tezontle].Box(new Vector3(cx, wallTop + 1.9f, back + .3f), new Vector3(half * 2, 3.8f, .6f), Quaternion.identity, 3, o, 4);
            g[dark].Box(new Vector3(cx, Street + 2.4f, front - .72f), new Vector3(2.4f, 4.8f, .1f), Quaternion.identity, 0, Vector2.zero);
            g[dark].Add(MeshKit.Cylinder(16), new Vector3(cx, wallTop - 2.2f, front - .72f), Quaternion.Euler(90, 0, 0), new Vector3(2, .1f, 2));
            foreach (float side in new[] { -1f, 1f })
            {
                var tower = new Vector3(cx + side * (half - 1.6f), 0, front + 1.2f);
                float body = wallTop + 3.5f;
                g[tezontle].Box(new Vector3(tower.x, (Street + body) * .5f, tower.z), new Vector3(4.6f, body - Street, 4.6f), Quaternion.identity, 3, o, 4);
                g[cantera].Box(new Vector3(tower.x, body + .2f, tower.z), new Vector3(5, .4f, 5), Quaternion.identity, 2, o);
                Mesh arch = MeshKit.Extrude("campanario-azotea", MeshKit.ArchOutline(4.2f, 4.2f, 1.9f, 2.4f), .5f, 2);
                for (int k = 0; k < 4; k++)
                {
                    Quaternion turn = Quaternion.Euler(0, k * 90, 0);
                    g[cantera].Add(arch, new Vector3(tower.x, body + .4f, tower.z) + turn * new Vector3(0, 0, 1.85f), turn, Vector3.one);
                }
                g[bronze].Add(MeshKit.Lathe("campana", MeshKit.SmoothProfile(new[] { new Vector2(0, .5f), new Vector2(.2f, .42f), new Vector2(.6f, .3f), new Vector2(.9f, .2f), new Vector2(1, 0) }), 14),
                    new Vector3(tower.x, body + 1.3f, tower.z), Quaternion.identity, new Vector3(1.4f, 1.2f, 1.4f));
                g[cantera].Box(new Vector3(tower.x, body + 4.75f, tower.z), new Vector3(4.6f, .3f, 4.6f), Quaternion.identity, 2, o);
                g[cupolin].Add(dome, new Vector3(tower.x, body + 4.9f, tower.z), Quaternion.identity, new Vector3(1.9f, 2.1f, 1.9f));
                g[gold].Box(new Vector3(tower.x, body + 7.6f, tower.z), new Vector3(.1f, 1.1f, .1f), Quaternion.identity, 0, Vector2.zero);
                g[gold].Box(new Vector3(tower.x, body + 7.8f, tower.z), new Vector3(.55f, .1f, .1f), Quaternion.identity, 0, Vector2.zero);
            }
            // Atrium: stone pavement, a low wall with a gate and trees.
            Material pavement = Visuals.Surface(Surfaces.Masonry(Visuals.Hex("9C948A"), Visuals.Hex("6E6860"), 6, 25, .3f, null, .5f, 3), Vector2.one);
            g[pavement].Quad(new Vector3(cx - 10, Street + .02f, StreetsX[1].y), new Vector3(cx + 10, Street + .02f, StreetsX[1].y), new Vector3(cx + 10, Street + .02f, front),
                new Vector3(cx - 10, Street + .02f, front), new Vector2(0, 0), new Vector2(20 / 3f, (front - StreetsX[1].y) / 3));
            foreach (float side in new[] { -1f, 1f })
                g[cantera].Box(new Vector3(cx + side * 6, Street + .7f, StreetsX[1].y + .2f), new Vector3(8, 1.4f, .4f), Quaternion.identity, 2, o, 4);
            foreach (float side in new[] { -1f, 1f })
                Decor.Tree(leavesNear, bark, jacaranda, new Vector3(cx + side * 7.5f, Street, front - 3.5f), 8, Decor.TreeKind.Broad, 77 + (int)side);
        }

        // Rooftop billboards (espectaculares) on steel frames, with a catwalk and lamps.
        private void Billboards()
        {
            Texture2D lucha = LuchaPoster(), rent = RentPoster(), tamales = TamalesPoster();
            Board(new Vector3(17, -13.5f, 30), 0, 12, 4.2f, lucha, 1.3f);
            Board(new Vector3(-44, -15, 34), 28, 10, 3.6f, rent, .9f);
            Board(new Vector3(40, -12, 62), -18, 12, 4.2f, tamales, 1);
        }

        private void Board(Vector3 foot, float yaw, float width, float height, Texture2D art, float glow)
        {
            Quaternion q = Quaternion.Euler(0, yaw, 0);
            float lift = 5.5f;
            AzoteaGeoSet g = near;
            var reach = new Rect(foot.x - width * .6f, foot.z - 2.5f, width * 1.2f, 5);
            // Make sure it stands on a roof: raise the roof under it to its foot if needed.
            foreach (Lot lot in lots)
                if (!lot.SkipRoof && new Rect(lot.X0, lot.Z0, lot.X1 - lot.X0, lot.Z1 - lot.Z0).Contains(new Vector2(foot.x, foot.z)))
                {
                    foot.y = lot.Roof;
                    break;
                }
            for (int i = 0; i < 3; i++)
            {
                float x = (i - 1) * width * .38f;
                g[steel].Box(foot + q * new Vector3(x, lift * .5f, .6f), new Vector3(.28f, lift, .28f), q, 0, Vector2.zero);
                g[steel].Box(foot + q * new Vector3(x, lift * .35f, 1.6f), new Vector3(.16f, lift * .8f, .16f), q * Quaternion.Euler(-24, 0, 0), 0, Vector2.zero);
            }
            g[steel].Box(foot + q * new Vector3(0, lift + height * .5f, .75f), new Vector3(width + .3f, height + .3f, .2f), q, 0, Vector2.zero);
            g[steel].Box(foot + q * new Vector3(0, lift - .1f, -.15f), new Vector3(width, .08f, .9f), q, 0, Vector2.zero);
            g[railing].Panel(foot + q * new Vector3(0, lift + .45f, -.58f), q * Vector3.right * (width * .5f), Vector3.up * .45f, new Rect(0, 0, width / 1.9f, 1));
            for (int i = 0; i < 4; i++)
            {
                float x = (i - 1.5f) * width * .28f;
                g[steel].Add(MeshKit.Tube("cuello-lampara", new[] { new Vector3(0, 0, 0), new Vector3(0, .5f, -.6f), new Vector3(0, .45f, -1.2f) }, .04f, 5),
                    foot + q * new Vector3(x, lift + height + .1f, .55f), q, Vector3.one);
                far[lampGlow].Add(MeshKit.RoundedBox(new Vector3(.4f, .12f, .25f), .03f, 1), foot + q * new Vector3(x, lift + height + .5f, -.68f), q, Vector3.one);
            }
            Material face = Visuals.Textured(art, new Color(.9f, .88f, .86f), .35f, 0, null, art, Color.white * glow * .12f, unique: true);
            Visuals.Mesh("Espectacular", MeshKit.Quad(), parent, foot + q * new Vector3(0, lift + height * .5f, .64f), q, new Vector3(width, height, 1), face, true);
        }

        // A text rectangle in poster UVs that keeps the stamp's proportions (aspect = texture width / height).
        private static Rect Fit(TextureKit.Stamp stamp, float x, float y, float width, float aspect)
        {
            float height = width * aspect / (stamp.Width / (float)stamp.Height);
            return new Rect(x, y - height * .5f, width, height);
        }

        private static Texture2D LuchaPoster()
        {
            TextureKit.Stamp title = TextureKit.TextStamp("LUCHA LIBRE", 8, 1), sub = TextureKit.TextStamp("VIERNES 8 PM - ARENA GANGFIGHT", 4, 1);
            return AzoteaKit.Poster("espectacular-lucha", 1024, 360, (u, v) =>
            {
                Color c = Color.Lerp(AzoteaKit.Hx("6A1418"), AzoteaKit.Hx("A82A2C"), v * .8f + Mathf.Sin(u * 40 + v * 12) * .02f);
                // Sunburst behind the mask.
                Vector2 m = new((u - .17f) * 2.84f, (v - .5f));
                float ray = Mathf.Repeat(Mathf.Atan2(m.y, m.x) / (Mathf.PI * 2) * 18, 1) < .5f ? 1 : 0;
                c = Color.Lerp(c, AzoteaKit.Hx("C04A30"), ray * .4f * Mathf.Clamp01(1.4f - m.magnitude));
                AzoteaKit.MaskShape(new Vector2(m.x / .42f, m.y / .42f), out float mask, out float holes, out float trim);
                c = Color.Lerp(c, AzoteaKit.Hx("F4F0E6"), mask);
                c = Color.Lerp(c, AzoteaKit.Hx("2346A0"), trim);
                c = Color.Lerp(c, AzoteaKit.Hx("101014"), holes * mask);
                Rect titleArea = Fit(title, .34f, .6f, .62f, 1024 / 360f), subArea = Fit(sub, .36f, .24f, .58f, 1024 / 360f);
                c = Color.Lerp(c, AzoteaKit.Hx("2A0A0E"), title.Sample(u - .005f, v + .014f, titleArea));
                c = Color.Lerp(c, AzoteaKit.Hx("FFD23F"), title.Sample(u, v, titleArea));
                c = Color.Lerp(c, AzoteaKit.Hx("FFF4E0"), sub.Sample(u, v, subArea));
                float frame = Mathf.Min(Mathf.Min(u, 1 - u) * 2.84f, Mathf.Min(v, 1 - v));
                c = Color.Lerp(c, AzoteaKit.Hx("F2C230"), frame < .03f ? 1 : 0);
                return c;
            });
        }

        private static Texture2D RentPoster()
        {
            TextureKit.Stamp title = TextureKit.TextStamp("SE RENTA", 8, 1), phone = TextureKit.TextStamp("55 1234 5678", 6, 1);
            return AzoteaKit.Poster("espectacular-renta", 1024, 360, (u, v) =>
            {
                Color c = AzoteaKit.Hx("F2EFE8") * (.9f + Mathf.PerlinNoise(u * 9, v * 5) * .1f);
                c.a = 1;
                c = Color.Lerp(c, AzoteaKit.Hx("C8202C"), title.Sample(u, v, Fit(title, .14f, .64f, .72f, 1024 / 360f)));
                c = Color.Lerp(c, AzoteaKit.Hx("16161A"), phone.Sample(u, v, Fit(phone, .22f, .24f, .56f, 1024 / 360f)));
                float stain = Mathf.Clamp01(Mathf.PerlinNoise(u * 4, 3.3f) * 1.6f - .9f) * (1 - v);
                c = Color.Lerp(c, AzoteaKit.Hx("8E7A64"), stain * .5f);
                return c;
            });
        }

        private static Texture2D TamalesPoster()
        {
            TextureKit.Stamp title = TextureKit.TextStamp("TAMALES DOÑA LUPE", 6, 1), sub = TextureKit.TextStamp("VERDES - ROJOS - DULCES", 4, 1);
            return AzoteaKit.Poster("espectacular-tamales", 1024, 360, (u, v) =>
            {
                Color c = Color.Lerp(AzoteaKit.Hx("1E6A3A"), AzoteaKit.Hx("2E8A4A"), v);
                // A corn husk drawing on the right.
                Vector2 p = new((u - .87f) * 2.84f, v - .5f);
                float husk = new Vector2(p.x / .16f, p.y / .38f).magnitude;
                c = Color.Lerp(c, AzoteaKit.Hx("E8CF8A"), husk < 1 ? 1 : 0);
                c = Color.Lerp(c, AzoteaKit.Hx("C9A85C"), husk < 1 && Mathf.Repeat(p.x * 40, 1) < .2f ? .6f : 0);
                c = Color.Lerp(c, AzoteaKit.Hx("FFF4D6"), title.Sample(u, v, Fit(title, .04f, .62f, .74f, 1024 / 360f)));
                c = Color.Lerp(c, AzoteaKit.Hx("F2C230"), sub.Sample(u, v, Fit(sub, .1f, .26f, .58f, 1024 / 360f)));
                return c;
            });
        }

        // A glass tower: every face covered with curtain-wall modules of about 6 m.
        private void GlassTower(AzoteaGeoSet g, Vector3 center, Vector3 size)
        {
            float y0 = center.y - size.y * .5f;
            for (int s = 0; s < 4; s++)
            {
                Vector3 n = s switch { 0 => Vector3.back, 1 => Vector3.forward, 2 => Vector3.left, _ => Vector3.right };
                Vector3 r = Vector3.Cross(n, Vector3.up);
                float w = s < 2 ? size.x : size.z, d = s < 2 ? size.z : size.x;
                int cols = Mathf.Max(1, Mathf.RoundToInt(w / 6)), rows = Mathf.Max(1, Mathf.RoundToInt(size.y / 6));
                float cw = w / cols, rh = size.y / rows;
                Vector3 o = new Vector3(center.x, y0, center.z) + n * (d * .5f) - r * (w * .5f);
                for (int i = 0; i < cols; i++)
                    for (int j = 0; j < rows; j++)
                        g[windows].Panel(o + r * ((i + .5f) * cw) + Vector3.up * ((j + .5f) * rh), r * (cw * .5f), Vector3.up * (rh * .5f),
                            AzoteaKit.Cell(AzoteaKit.WinGlass + (R() < .25f ? 1 : 0)));
            }
        }

        // The far city: low blocks and a few glass towers with beacons fading into the haze, and the volcanoes
        // Iztaccíhuatl and Popocatépetl to the east.
        private void Horizon()
        {
            AzoteaGeoSet g = far;
            int[] walls = { 0, 1, 3, 4, 8, 10, 11, 12, 3, 6 };
            for (int i = 0; i < 260; i++)
            {
                float a = R() * Mathf.PI * 2, d = 270 + R() * 190;
                var c = new Vector2(Mathf.Sin(a) * d, Mathf.Cos(a) * d + 60);
                if (c.y < -60)
                    continue;
                float w = 12 + R() * 18, depth = 12 + R() * 18, h = 8 + R() * 22;
                bool tower = R() < .1f;
                if (tower)
                {
                    w = 18 + R() * 12;
                    depth = w;
                    h = 50 + R() * 70;
                }
                Vector3 center = new(c.x, Street + h * .5f, c.y);
                int wall = walls[random.Next(walls.Length)];
                if (tower)
                    GlassTower(g, center, new Vector3(w, h, depth));
                else
                    g[WallMaterial(wall)].Box(center, new Vector3(w, h, depth), Quaternion.identity, WallTile(wall), new Vector2(R(), R()), 4 | 8);
                g[tower ? roofGray : R() < .6f ? roofRed : roofWhite].Box(center + Vector3.up * (h * .5f + .2f), new Vector3(w + .2f, .4f, depth + .2f), Quaternion.identity, 6,
                    new Vector2(R(), R()), 4);
                if (tower)
                    Beacons.Add(Visuals.Mesh("Baliza", MeshKit.Sphere(8, 6), parent, center + Vector3.up * (h * .5f + 1.4f), Vector3.one * 1.4f,
                        Visuals.Glow(Visuals.Hex("FF2A2A"), 8), false));
            }
            // Iztaccihuatl, the sleeping woman, lies north-south; Popocatépetl is the perfect cone to her right.
            Material rock = Visuals.Surface(Surfaces.Rock(Visuals.Hex("6C6A80"), Visuals.Hex("4E4A60"), 101, .3f, 0, 40), new Vector2(6, 3));
            Material snow = Visuals.Paint(Visuals.Hex("F4E8EC"), .45f);
            Mesh cone = MeshKit.Lathe("volcan-azotea", MeshKit.SmoothProfile(new[] { new Vector2(0, 1), new Vector2(.35f, .7f), new Vector2(.7f, .36f), new Vector2(.93f, .12f), new Vector2(1, .05f) }), 40);
            Mesh cap = MeshKit.Lathe("nieve-azotea", MeshKit.SmoothProfile(new[] { new Vector2(.62f, .43f), new Vector2(.75f, .3f), new Vector2(.9f, .15f), new Vector2(1, .05f), new Vector2(1.005f, 0) }), 40);
            var popo = new Vector3(300, -62, -30);
            Visuals.Mesh("Popocatépetl", cone, parent, popo, new Vector3(120, 100, 120), rock, false);
            Visuals.Mesh("Nieve del Popocatépetl", cap, parent, popo, new Vector3(120.6f, 100, 120.6f), snow, false);
            StageEffects.Smoke(parent, popo + Vector3.up * 101, new Color(.82f, .78f, .8f, .45f), .5f, 16, 2, 30);
            (Vector3 at, Vector3 scale)[] izta =
            {
                (new Vector3(286, -62, 120), new Vector3(52, 82, 46)), (new Vector3(292, -62, 88), new Vector3(70, 92, 52)),
                (new Vector3(296, -62, 56), new Vector3(58, 84, 44)), (new Vector3(300, -62, 30), new Vector3(46, 70, 40))
            };
            foreach (var (at, scale) in izta)
            {
                Visuals.Mesh("Iztaccíhuatl", cone, parent, at, scale, rock, false);
                Visuals.Mesh("Nieve del Iztaccíhuatl", cap, parent, at, scale + new Vector3(.5f, 0, .5f), snow, false);
            }
        }
    }
}
