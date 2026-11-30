using System;
using System.Collections.Generic;
using UnityEngine;

namespace GangFight
{
    // Procedural meshes shared by every visual in the game. Results are cached by their parameters.
    internal static class MeshKit
    {
        private static readonly Dictionary<string, Mesh> cache = new();

        private static Mesh Cached(string key, Func<Mesh> build)
        {
            if (cache.TryGetValue(key, out Mesh mesh) && mesh)
                return mesh;
            mesh = build();
            mesh.name = key;
            cache[key] = mesh;
            return mesh;
        }

        private static Mesh Finish(List<Vector3> vertices, List<Vector3> normals, List<Vector2> uvs, List<int> triangles,
            bool recalculateNormals = false)
        {
            var mesh = new Mesh();
            if (vertices.Count > 65000)
                mesh.indexFormat = UnityEngine.Rendering.IndexFormat.UInt32;
            mesh.SetVertices(vertices);
            if (uvs != null)
                mesh.SetUVs(0, uvs);
            mesh.SetTriangles(triangles, 0);
            if (recalculateNormals || normals == null)
                mesh.RecalculateNormals();
            else
                mesh.SetNormals(normals);
            mesh.RecalculateBounds();
            mesh.RecalculateTangents();
            return mesh;
        }

        // A unit-diameter UV sphere whose texture seam is at the back: u = 0.5 faces +Z.
        public static Mesh Sphere(int longitude = 40, int latitude = 24) => Cached($"sphere{longitude}x{latitude}", () =>
        {
            var vertices = new List<Vector3>();
            var normals = new List<Vector3>();
            var uvs = new List<Vector2>();
            var triangles = new List<int>();
            for (int y = 0; y <= latitude; y++)
            {
                float v = (float)y / latitude;
                float theta = (v - .5f) * Mathf.PI;
                for (int x = 0; x <= longitude; x++)
                {
                    float u = (float)x / longitude;
                    float phi = (u - .5f) * 2 * Mathf.PI;
                    var normal = new Vector3(Mathf.Sin(phi) * Mathf.Cos(theta), Mathf.Sin(theta), Mathf.Cos(phi) * Mathf.Cos(theta));
                    vertices.Add(normal * .5f);
                    normals.Add(normal);
                    uvs.Add(new Vector2(u, v));
                }
            }
            for (int y = 0; y < latitude; y++)
                for (int x = 0; x < longitude; x++)
                {
                    int a = y * (longitude + 1) + x, b = a + longitude + 1;
                    triangles.AddRange(new[] { a, a + 1, b, a + 1, b + 1, b });
                }
            return Finish(vertices, normals, uvs, triangles);
        });

        // Surface of revolution around Y. Each profile point is (height, radius).
        public static Mesh Lathe(string key, Vector2[] profile, int segments = 36, float depth = 1)
        {
            return Cached($"lathe-{key}-{segments}-{depth:F3}", () =>
            {
                var vertices = new List<Vector3>();
                var uvs = new List<Vector2>();
                var triangles = new List<int>();
                float length = 0;
                var distances = new float[profile.Length];
                for (int i = 1; i < profile.Length; i++)
                    distances[i] = length += Vector2.Distance(profile[i], profile[i - 1]);
                for (int i = 0; i < profile.Length; i++)
                    for (int s = 0; s <= segments; s++)
                    {
                        float angle = (float)s / segments * 2 * Mathf.PI;
                        vertices.Add(new Vector3(Mathf.Sin(angle) * profile[i].y, profile[i].x, Mathf.Cos(angle) * profile[i].y * depth));
                        uvs.Add(new Vector2((float)s / segments, length > 0 ? distances[i] / length : 0));
                    }
                for (int i = 0; i < profile.Length - 1; i++)
                    for (int s = 0; s < segments; s++)
                    {
                        int a = i * (segments + 1) + s, b = a + segments + 1;
                        triangles.AddRange(new[] { a, a + 1, b, a + 1, b + 1, b });
                    }
                return Finish(vertices, null, uvs, triangles, true);
            });
        }

        // Smooth profile from a few control points (Catmull-Rom), handy for organic shapes.
        public static Vector2[] SmoothProfile(Vector2[] points, int subdivisions = 4)
        {
            var result = new List<Vector2>();
            for (int i = 0; i < points.Length - 1; i++)
            {
                Vector2 p0 = points[Mathf.Max(0, i - 1)], p1 = points[i], p2 = points[i + 1],
                    p3 = points[Mathf.Min(points.Length - 1, i + 2)];
                for (int s = 0; s < subdivisions; s++)
                {
                    float t = (float)s / subdivisions;
                    float t2 = t * t, t3 = t2 * t;
                    result.Add(.5f * (2 * p1 + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 +
                        (-p0 + 3 * p1 - 3 * p2 + p3) * t3));
                }
            }
            result.Add(points[^1]);
            return result.ToArray();
        }

        // Capsule along Y: total length between the two sphere centers plus radius on each end.
        public static Mesh Capsule(float radius, float centerDistance, int segments = 24, int rings = 8)
        {
            return Cached($"capsule-{radius:F3}-{centerDistance:F3}-{segments}", () =>
            {
                var profile = new List<Vector2>();
                for (int i = 0; i <= rings; i++)
                {
                    float a = -Mathf.PI / 2 + Mathf.PI / 2 * i / rings;
                    profile.Add(new Vector2(-centerDistance / 2 + Mathf.Sin(a) * radius, Mathf.Cos(a) * radius));
                }
                for (int i = 0; i <= rings; i++)
                {
                    float a = Mathf.PI / 2 * i / rings;
                    profile.Add(new Vector2(centerDistance / 2 + Mathf.Sin(a) * radius, Mathf.Cos(a) * radius));
                }
                return LatheRaw(profile.ToArray(), segments);
            });
        }

        private static Mesh LatheRaw(Vector2[] profile, int segments)
        {
            var vertices = new List<Vector3>();
            var uvs = new List<Vector2>();
            var triangles = new List<int>();
            for (int i = 0; i < profile.Length; i++)
                for (int s = 0; s <= segments; s++)
                {
                    float angle = (float)s / segments * 2 * Mathf.PI;
                    vertices.Add(new Vector3(Mathf.Sin(angle) * profile[i].y, profile[i].x, Mathf.Cos(angle) * profile[i].y));
                    uvs.Add(new Vector2((float)s / segments, (float)i / (profile.Length - 1)));
                }
            for (int i = 0; i < profile.Length - 1; i++)
                for (int s = 0; s < segments; s++)
                {
                    int a = i * (segments + 1) + s, b = a + segments + 1;
                    triangles.AddRange(new[] { a, a + 1, b, a + 1, b + 1, b });
                }
            return Finish(vertices, null, uvs, triangles, true);
        }

        // Box with rounded edges and corners. Size is the full outer size.
        // Each face is mapped so that textures read correctly from outside; with metersPerTile > 0 the
        // coordinates are in world units instead of spanning the face once.
        public static Mesh RoundedBox(Vector3 size, float radius, int segments = 4, float metersPerTile = 0)
        {
            radius = Mathf.Clamp(radius, .0005f, Mathf.Min(size.x, Mathf.Min(size.y, size.z)) * .5f - .0005f);
            return Cached($"rbox-{size.x:F3}-{size.y:F3}-{size.z:F3}-{radius:F3}-{segments}-{metersPerTile:F2}", () =>
            {
                Vector3 half = size * .5f;
                Vector3 inner = half - Vector3.one * radius;
                var vertices = new List<Vector3>();
                var normals = new List<Vector3>();
                var uvs = new List<Vector2>();
                var triangles = new List<int>();
                for (int k = 0; k < 3; k++)
                    for (int sign = -1; sign <= 1; sign += 2)
                    {
                        int i = (k + 1) % 3, j = (k + 2) % 3;
                        float[] us = Coordinates(inner[i], half[i], segments);
                        float[] ws = Coordinates(inner[j], half[j], segments);
                        int start = vertices.Count;
                        for (int b = 0; b < ws.Length; b++)
                            for (int a = 0; a < us.Length; a++)
                            {
                                Vector3 v = default;
                                v[k] = sign * half[k];
                                v[i] = us[a];
                                v[j] = ws[b];
                                var core = new Vector3(Mathf.Clamp(v.x, -inner.x, inner.x),
                                    Mathf.Clamp(v.y, -inner.y, inner.y), Mathf.Clamp(v.z, -inner.z, inner.z));
                                Vector3 normal = v - core;
                                if (normal.sqrMagnitude < 1e-12f)
                                {
                                    normal = Vector3.zero;
                                    normal[k] = sign;
                                }
                                normal.Normalize();
                                Vector3 position = core + normal * radius;
                                vertices.Add(position);
                                normals.Add(normal);
                                // Horizontal axis seen from outside the face, then the vertical axis.
                                float u, w, su, sw;
                                if (k == 1)
                                {
                                    u = sign > 0 ? position.x : -position.x;
                                    w = position.z;
                                    su = size.x;
                                    sw = size.z;
                                }
                                else if (k == 0)
                                {
                                    u = sign > 0 ? position.z : -position.z;
                                    w = position.y;
                                    su = size.z;
                                    sw = size.y;
                                }
                                else
                                {
                                    u = sign > 0 ? -position.x : position.x;
                                    w = position.y;
                                    su = size.x;
                                    sw = size.y;
                                }
                                uvs.Add(metersPerTile > 0 ? new Vector2(u, w) / metersPerTile : new Vector2(u / su + .5f, w / sw + .5f));
                            }
                        int row = us.Length;
                        for (int b = 0; b < ws.Length - 1; b++)
                            for (int a = 0; a < row - 1; a++)
                            {
                                int p = start + b * row + a;
                                if (sign > 0)
                                    triangles.AddRange(new[] { p, p + 1, p + row, p + 1, p + row + 1, p + row });
                                else
                                    triangles.AddRange(new[] { p, p + row, p + 1, p + 1, p + row, p + row + 1 });
                            }
                    }
                return Finish(vertices, normals, uvs, triangles);
            });
        }

        private static float[] Coordinates(float inner, float half, int segments)
        {
            var list = new List<float>();
            for (int i = 0; i <= segments; i++)
                list.Add(Mathf.Lerp(-half, -inner, (float)i / segments));
            if (inner > 1e-4f)
                list.Add(0);
            for (int i = 0; i <= segments; i++)
                list.Add(Mathf.Lerp(inner, half, (float)i / segments));
            return list.ToArray();
        }

        // Open or capped cylinder along Y, unit height centered at the origin, unit diameter at the base.
        public static Mesh Cylinder(int segments = 32, bool caps = true, float topScale = 1) =>
            Cached($"cyl-{segments}-{caps}-{topScale:F3}", () =>
            {
                var vertices = new List<Vector3>();
                var normals = new List<Vector3>();
                var uvs = new List<Vector2>();
                var triangles = new List<int>();
                float slope = (1 - topScale) * .5f;
                for (int ring = 0; ring <= 1; ring++)
                    for (int s = 0; s <= segments; s++)
                    {
                        float angle = (float)s / segments * 2 * Mathf.PI;
                        float radius = .5f * (ring == 1 ? topScale : 1);
                        var around = new Vector3(Mathf.Sin(angle), 0, Mathf.Cos(angle));
                        vertices.Add(around * radius + Vector3.up * (ring - .5f));
                        normals.Add((around + Vector3.up * slope).normalized);
                        uvs.Add(new Vector2((float)s / segments, ring));
                    }
                for (int s = 0; s < segments; s++)
                    triangles.AddRange(new[] { s, s + 1, s + segments + 1, s + 1, s + segments + 2, s + segments + 1 });
                if (caps)
                    for (int top = 0; top <= 1; top++)
                    {
                        int center = vertices.Count;
                        float y = top - .5f;
                        float radius = .5f * (top == 1 ? topScale : 1);
                        Vector3 normal = top == 1 ? Vector3.up : Vector3.down;
                        vertices.Add(new Vector3(0, y, 0));
                        normals.Add(normal);
                        uvs.Add(new Vector2(.5f, .5f));
                        for (int s = 0; s <= segments; s++)
                        {
                            float angle = (float)s / segments * 2 * Mathf.PI;
                            vertices.Add(new Vector3(Mathf.Sin(angle) * radius, y, Mathf.Cos(angle) * radius));
                            normals.Add(normal);
                            uvs.Add(new Vector2(.5f + Mathf.Sin(angle) * .5f, .5f + Mathf.Cos(angle) * .5f));
                        }
                        for (int s = 0; s < segments; s++)
                            if (top == 1)
                                triangles.AddRange(new[] { center, center + 1 + s, center + 2 + s });
                            else
                                triangles.AddRange(new[] { center, center + 2 + s, center + 1 + s });
                    }
                return Finish(vertices, normals, uvs, triangles);
            });

        // Cone for light shafts: apex at the origin, opening toward -Y with unit length and unit radius.
        // The v coordinate runs from 0 at the apex to 1 at the base.
        public static Mesh Shaft(int segments = 32) => Cached($"shaft-{segments}", () =>
        {
            var vertices = new List<Vector3>();
            var uvs = new List<Vector2>();
            var triangles = new List<int>();
            for (int ring = 0; ring <= 1; ring++)
                for (int s = 0; s <= segments; s++)
                {
                    float angle = (float)s / segments * 2 * Mathf.PI;
                    float radius = ring == 0 ? .02f : 1;
                    vertices.Add(new Vector3(Mathf.Sin(angle) * radius, -ring, Mathf.Cos(angle) * radius));
                    uvs.Add(new Vector2((float)s / segments, ring));
                }
            for (int s = 0; s < segments; s++)
                triangles.AddRange(new[] { s, s + segments + 1, s + 1, s + 1, s + segments + 1, s + segments + 2 });
            return Finish(vertices, null, uvs, triangles, true);
        });

        // Flat extruded star with the given number of points, unit outer radius, lying in the XY plane.
        public static Mesh Star(int points = 5, float inner = .45f, float depth = .3f) => Cached($"star-{points}-{inner:F2}-{depth:F2}", () =>
        {
            var vertices = new List<Vector3>();
            var triangles = new List<int>();
            int count = points * 2;
            for (int face = 0; face < 2; face++)
            {
                float z = face == 0 ? depth / 2 : -depth / 2;
                int center = vertices.Count;
                vertices.Add(new Vector3(0, 0, z * 1.6f));
                for (int i = 0; i < count; i++)
                {
                    float angle = (float)i / count * 2 * Mathf.PI;
                    float radius = i % 2 == 0 ? 1 : inner;
                    vertices.Add(new Vector3(Mathf.Sin(angle) * radius, Mathf.Cos(angle) * radius, z));
                }
                for (int i = 0; i < count; i++)
                {
                    int a = center + 1 + i, b = center + 1 + (i + 1) % count;
                    if (face == 0)
                        triangles.AddRange(new[] { center, b, a });
                    else
                        triangles.AddRange(new[] { center, a, b });
                }
            }
            for (int i = 0; i < count; i++)
            {
                int a = 1 + i, b = 1 + (i + 1) % count, c = count + 2 + i, d = count + 2 + (i + 1) % count;
                triangles.AddRange(new[] { a, b, c, b, d, c });
            }
            return Finish(vertices, null, null, triangles, true);
        });

        // Torus in the XZ plane.
        public static Mesh Torus(float major, float minor, int segments = 40, int sides = 14) =>
            Cached($"torus-{major:F3}-{minor:F3}-{segments}-{sides}", () =>
            {
                var vertices = new List<Vector3>();
                var normals = new List<Vector3>();
                var uvs = new List<Vector2>();
                var triangles = new List<int>();
                for (int s = 0; s <= segments; s++)
                {
                    float a = (float)s / segments * 2 * Mathf.PI;
                    var center = new Vector3(Mathf.Sin(a), 0, Mathf.Cos(a)) * major;
                    for (int t = 0; t <= sides; t++)
                    {
                        float b = (float)t / sides * 2 * Mathf.PI;
                        Vector3 normal = new Vector3(Mathf.Sin(a) * Mathf.Cos(b), Mathf.Sin(b), Mathf.Cos(a) * Mathf.Cos(b));
                        vertices.Add(center + normal * minor);
                        normals.Add(normal);
                        uvs.Add(new Vector2((float)s / segments, (float)t / sides));
                    }
                }
                for (int s = 0; s < segments; s++)
                    for (int t = 0; t < sides; t++)
                    {
                        int a = s * (sides + 1) + t, b = a + sides + 1;
                        triangles.AddRange(new[] { a, b, a + 1, a + 1, b, b + 1 });
                    }
                return Finish(vertices, normals, uvs, triangles);
            });

        // Quad in the XY plane facing -Z (toward a camera looking along +Z), unit size.
        public static Mesh Quad() => Cached("quad", () => Finish(
            new List<Vector3> { new(-.5f, -.5f, 0), new(.5f, -.5f, 0), new(-.5f, .5f, 0), new(.5f, .5f, 0) },
            new List<Vector3> { Vector3.back, Vector3.back, Vector3.back, Vector3.back },
            new List<Vector2> { new(0, 0), new(1, 0), new(0, 1), new(1, 1) },
            new List<int> { 0, 2, 1, 1, 2, 3 }));

        // A string of small flags hanging along a sagging curve between two points (papel picado).
        public static Mesh Bunting(string key, Vector3 a, Vector3 b, float sag, int flags, float size) =>
            Cached($"bunting-{key}", () =>
            {
                var vertices = new List<Vector3>();
                var uvs = new List<Vector2>();
                var triangles = new List<int>();
                for (int i = 0; i < flags; i++)
                {
                    float t0 = (i + .1f) / flags, t1 = (i + .9f) / flags;
                    Vector3 p0 = Sag(a, b, sag, t0), p1 = Sag(a, b, sag, t1);
                    Vector3 mid = (p0 + p1) / 2 + Vector3.down * size * 1.2f;
                    int start = vertices.Count;
                    vertices.Add(p0);
                    vertices.Add(p1);
                    vertices.Add(p1 + Vector3.down * size);
                    vertices.Add(mid);
                    vertices.Add(p0 + Vector3.down * size);
                    float u = (i % 8) / 8f;
                    uvs.Add(new Vector2(u, 1));
                    uvs.Add(new Vector2(u + .125f, 1));
                    uvs.Add(new Vector2(u + .125f, .2f));
                    uvs.Add(new Vector2(u + .0625f, 0));
                    uvs.Add(new Vector2(u, .2f));
                    triangles.AddRange(new[] { start, start + 1, start + 2, start, start + 2, start + 3, start, start + 3, start + 4 });
                    triangles.AddRange(new[] { start, start + 2, start + 1, start, start + 3, start + 2, start, start + 4, start + 3 });
                }
                return Finish(vertices, null, uvs, triangles, true);
            });

        public static Vector3 Sag(Vector3 a, Vector3 b, float sag, float t) =>
            Vector3.Lerp(a, b, t) + Vector3.down * (sag * 4 * t * (1 - t));

        // A lumpy surface of revolution for caves and craters. Profile points are (height, radius); listing them
        // from top to bottom makes the walls face inward. UVs are in metres divided by metersPerTile.
        public static Mesh Cavern(string key, Vector2[] profile, int segments, float roughness, int seed, float metersPerTile = 4) =>
            Cached($"cavern-{key}", () =>
            {
                var vertices = new List<Vector3>();
                var uvs = new List<Vector2>();
                var triangles = new List<int>();
                for (int i = 0; i < profile.Length; i++)
                    for (int s = 0; s <= segments; s++)
                    {
                        float angle = (float)s / segments * 2 * Mathf.PI;
                        var around = new Vector3(Mathf.Sin(angle), 0, Mathf.Cos(angle));
                        float height = profile[i].x, radius = profile[i].y;
                        Vector3 probe = around * 3 + Vector3.up * height * .25f;
                        float n = Noise3(probe * .9f, seed) * .6f + Noise3(probe * 2.3f, seed + 5) * .3f + Noise3(probe * 5.1f, seed + 9) * .1f;
                        float r = radius * (1 + (n - .5f) * 2 * roughness);
                        vertices.Add(around * r + Vector3.up * (height + (Noise3(probe * 1.7f, seed + 13) - .5f) * roughness * 2));
                        uvs.Add(new Vector2((float)s / segments * 2 * Mathf.PI * radius / metersPerTile, height / metersPerTile));
                    }
                for (int i = 0; i < profile.Length - 1; i++)
                    for (int s = 0; s < segments; s++)
                    {
                        int a = i * (segments + 1) + s, b = a + segments + 1;
                        triangles.AddRange(new[] { a, a + 1, b, a + 1, b + 1, b });
                    }
                return Finish(vertices, null, uvs, triangles, true);
            });

        // A parametric sheet: point(u, v) and uv(u, v) over [0, 1]²; flip reverses the facing.
        public static Mesh Sheet(string key, int uCount, int vCount, Func<float, float, Vector3> point, Func<float, float, Vector2> uv, bool flip = false) =>
            Cached($"sheet-{key}", () =>
            {
                var vertices = new List<Vector3>();
                var uvs = new List<Vector2>();
                var triangles = new List<int>();
                for (int j = 0; j <= vCount; j++)
                    for (int i = 0; i <= uCount; i++)
                    {
                        float u = (float)i / uCount, v = (float)j / vCount;
                        vertices.Add(point(u, v));
                        uvs.Add(uv(u, v));
                    }
                for (int j = 0; j < vCount; j++)
                    for (int i = 0; i < uCount; i++)
                    {
                        int a = j * (uCount + 1) + i, b = a + uCount + 1;
                        if (flip)
                            triangles.AddRange(new[] { a, a + 1, b, a + 1, b + 1, b });
                        else
                            triangles.AddRange(new[] { a, b, a + 1, a + 1, b, b + 1 });
                    }
                return Finish(vertices, null, uvs, triangles, true);
            });

        // Points along a sagging cable from a to b.
        public static Vector3[] Cable(Vector3 a, Vector3 b, float sag, int segments = 12)
        {
            var points = new Vector3[segments + 1];
            for (int i = 0; i <= segments; i++)
                points[i] = Sag(a, b, sag, (float)i / segments);
            return points;
        }

        // Flat grid in XZ centered at the origin, for water. Bounds are padded for vertex waves.
        public static Mesh Grid(float width, float depth, int cells) => Cached($"grid-{width:F1}-{depth:F1}-{cells}", () =>
        {
            var vertices = new List<Vector3>();
            var uvs = new List<Vector2>();
            var triangles = new List<int>();
            for (int z = 0; z <= cells; z++)
                for (int x = 0; x <= cells; x++)
                {
                    vertices.Add(new Vector3((x / (float)cells - .5f) * width, 0, (z / (float)cells - .5f) * depth));
                    uvs.Add(new Vector2(x / (float)cells, z / (float)cells));
                }
            for (int z = 0; z < cells; z++)
                for (int x = 0; x < cells; x++)
                {
                    int a = z * (cells + 1) + x, b = a + cells + 1;
                    triangles.AddRange(new[] { a, b, a + 1, a + 1, b, b + 1 });
                }
            var normals = new List<Vector3>(vertices.Count);
            for (int i = 0; i < vertices.Count; i++)
                normals.Add(Vector3.up);
            Mesh mesh = Finish(vertices, normals, uvs, triangles);
            mesh.bounds = new Bounds(Vector3.zero, new Vector3(width, 4, depth));
            return mesh;
        });

        // Height field over a rectangle; UVs are in metres divided by metersPerTile.
        public static Mesh Terrain(string key, float width, float depth, int cellsX, int cellsZ, Func<float, float, float> height,
            float metersPerTile = 4) => Cached($"terrain-{key}", () =>
        {
            var vertices = new List<Vector3>();
            var uvs = new List<Vector2>();
            var triangles = new List<int>();
            for (int z = 0; z <= cellsZ; z++)
                for (int x = 0; x <= cellsX; x++)
                {
                    float px = (x / (float)cellsX - .5f) * width, pz = (z / (float)cellsZ - .5f) * depth;
                    vertices.Add(new Vector3(px, height(px, pz), pz));
                    uvs.Add(new Vector2(px, pz) / metersPerTile);
                }
            for (int z = 0; z < cellsZ; z++)
                for (int x = 0; x < cellsX; x++)
                {
                    int a = z * (cellsX + 1) + x, b = a + cellsX + 1;
                    triangles.AddRange(new[] { a, b, a + 1, a + 1, b, b + 1 });
                }
            return Finish(vertices, null, uvs, triangles, true);
        });

        // A lumpy rock: a subdivided icosahedron pushed by noise, mapped per face along its main axis so
        // tiled rock textures keep their scale. Unit size before scaling.
        public static Mesh Rock(int seed, float roughness = .35f, int detail = 2, float flatten = 0) =>
            Cached($"rock-{seed}-{roughness:F2}-{detail}-{flatten:F2}", () =>
            {
                var (points, faces) = Icosphere(detail);
                var displaced = new Vector3[points.Count];
                for (int i = 0; i < points.Count; i++)
                {
                    Vector3 p = points[i];
                    float n = Noise3(p * 1.6f, seed) * .65f + Noise3(p * 3.7f, seed + 7) * .35f;
                    float r = .5f * (1 + (n - .5f) * 2 * roughness);
                    Vector3 q = p * r;
                    q.y *= 1 - flatten;
                    if (q.y < -.5f * (1 - flatten) * .6f)
                        q.y = Mathf.Lerp(q.y, -.5f * (1 - flatten) * .6f, .7f);
                    displaced[i] = q;
                }
                // Smooth normals from the shared vertices, then split faces for planar mapping.
                var smooth = new Vector3[points.Count];
                foreach (int[] f in faces)
                {
                    Vector3 n = Vector3.Cross(displaced[f[1]] - displaced[f[0]], displaced[f[2]] - displaced[f[0]]);
                    smooth[f[0]] += n;
                    smooth[f[1]] += n;
                    smooth[f[2]] += n;
                }
                var vertices = new List<Vector3>();
                var normals = new List<Vector3>();
                var uvs = new List<Vector2>();
                var triangles = new List<int>();
                foreach (int[] f in faces)
                {
                    Vector3 n = Vector3.Cross(displaced[f[1]] - displaced[f[0]], displaced[f[2]] - displaced[f[0]]);
                    Vector3 a = new(Mathf.Abs(n.x), Mathf.Abs(n.y), Mathf.Abs(n.z));
                    foreach (int index in f)
                    {
                        Vector3 p = displaced[index];
                        triangles.Add(vertices.Count);
                        vertices.Add(p);
                        normals.Add(smooth[index].normalized);
                        uvs.Add(a.x >= a.y && a.x >= a.z ? new Vector2(p.z, p.y) : a.y >= a.z ? new Vector2(p.x, p.z) : new Vector2(p.x, p.y));
                    }
                }
                return Finish(vertices, normals, uvs, triangles);
            });

        private static (List<Vector3>, List<int[]>) Icosphere(int detail)
        {
            float t = (1 + Mathf.Sqrt(5)) / 2;
            var points = new List<Vector3>
            {
                new(-1, t, 0), new(1, t, 0), new(-1, -t, 0), new(1, -t, 0), new(0, -1, t), new(0, 1, t),
                new(0, -1, -t), new(0, 1, -t), new(t, 0, -1), new(t, 0, 1), new(-t, 0, -1), new(-t, 0, 1)
            };
            for (int i = 0; i < points.Count; i++)
                points[i] = points[i].normalized;
            var faces = new List<int[]>
            {
                new[] { 0, 11, 5 }, new[] { 0, 5, 1 }, new[] { 0, 1, 7 }, new[] { 0, 7, 10 }, new[] { 0, 10, 11 },
                new[] { 1, 5, 9 }, new[] { 5, 11, 4 }, new[] { 11, 10, 2 }, new[] { 10, 7, 6 }, new[] { 7, 1, 8 },
                new[] { 3, 9, 4 }, new[] { 3, 4, 2 }, new[] { 3, 2, 6 }, new[] { 3, 6, 8 }, new[] { 3, 8, 9 },
                new[] { 4, 9, 5 }, new[] { 2, 4, 11 }, new[] { 6, 2, 10 }, new[] { 8, 6, 7 }, new[] { 9, 8, 1 }
            };
            for (int level = 0; level < detail; level++)
            {
                var midpoints = new Dictionary<long, int>();
                int Mid(int a, int b)
                {
                    long key = a < b ? ((long)a << 32) | (uint)b : ((long)b << 32) | (uint)a;
                    if (midpoints.TryGetValue(key, out int index))
                        return index;
                    points.Add(((points[a] + points[b]) * .5f).normalized);
                    midpoints[key] = points.Count - 1;
                    return points.Count - 1;
                }
                var next = new List<int[]>();
                foreach (int[] f in faces)
                {
                    int ab = Mid(f[0], f[1]), bc = Mid(f[1], f[2]), ca = Mid(f[2], f[0]);
                    next.Add(new[] { f[0], ab, ca });
                    next.Add(new[] { f[1], bc, ab });
                    next.Add(new[] { f[2], ca, bc });
                    next.Add(new[] { ab, bc, ca });
                }
                faces = next;
            }
            return (points, faces);
        }

        // Smooth 3D value noise in [0, 1], used to shape rocks.
        public static float Noise3(Vector3 p, int seed)
        {
            int ix = Mathf.FloorToInt(p.x), iy = Mathf.FloorToInt(p.y), iz = Mathf.FloorToInt(p.z);
            float fx = p.x - ix, fy = p.y - iy, fz = p.z - iz;
            fx = fx * fx * (3 - 2 * fx);
            fy = fy * fy * (3 - 2 * fy);
            fz = fz * fz * (3 - 2 * fz);
            float H(int x, int y, int z) => Surfaces.Hash(x + z * 157, y - z * 311, seed);
            float a = Mathf.Lerp(Mathf.Lerp(H(ix, iy, iz), H(ix + 1, iy, iz), fx), Mathf.Lerp(H(ix, iy + 1, iz), H(ix + 1, iy + 1, iz), fx), fy);
            float b = Mathf.Lerp(Mathf.Lerp(H(ix, iy, iz + 1), H(ix + 1, iy, iz + 1), fx), Mathf.Lerp(H(ix, iy + 1, iz + 1), H(ix + 1, iy + 1, iz + 1), fx), fy);
            return Mathf.Lerp(a, b, fz);
        }

        // A tube swept along a path (cables, ropes, roots, vines, neon). UV u wraps around, v runs along in metres.
        public static Mesh Tube(string key, Vector3[] path, float radius, int sides = 8, float endRadius = -1) =>
            Cached($"tube-{key}-{radius:F3}-{sides}-{endRadius:F3}", () =>
            {
                var vertices = new List<Vector3>();
                var normals = new List<Vector3>();
                var uvs = new List<Vector2>();
                var triangles = new List<int>();
                Vector3 tangent = (path[1] - path[0]).normalized;
                Vector3 normal = Vector3.Cross(tangent, Mathf.Abs(tangent.y) < .9f ? Vector3.up : Vector3.right).normalized;
                float length = 0;
                for (int i = 0; i < path.Length; i++)
                {
                    Vector3 next = i < path.Length - 1 ? (path[i + 1] - path[i]).normalized : tangent;
                    Vector3 along = i == 0 ? next : (tangent + next).normalized;
                    // Parallel transport keeps the ring frames from twisting.
                    normal = Vector3.ProjectOnPlane(normal, along).normalized;
                    Vector3 binormal = Vector3.Cross(along, normal);
                    if (i > 0)
                        length += Vector3.Distance(path[i], path[i - 1]);
                    float r = endRadius < 0 ? radius : Mathf.Lerp(radius, endRadius, (float)i / (path.Length - 1));
                    for (int s = 0; s <= sides; s++)
                    {
                        float angle = (float)s / sides * Mathf.PI * 2;
                        Vector3 around = normal * Mathf.Cos(angle) + binormal * Mathf.Sin(angle);
                        vertices.Add(path[i] + around * r);
                        normals.Add(around);
                        uvs.Add(new Vector2((float)s / sides, length));
                    }
                    tangent = next;
                }
                for (int i = 0; i < path.Length - 1; i++)
                    for (int s = 0; s < sides; s++)
                    {
                        int a = i * (sides + 1) + s, b = a + sides + 1;
                        triangles.AddRange(new[] { a, a + 1, b, a + 1, b + 1, b });
                    }
                return Finish(vertices, normals, uvs, triangles);
            });

        // Extruded flat outline (counter-clockwise in XY), centered on Z with the given depth.
        public static Mesh Extrude(string key, Vector2[] outline, float depth, float metersPerTile = 1) => Cached($"extrude-{key}-{depth:F3}", () =>
        {
            var vertices = new List<Vector3>();
            var normals = new List<Vector3>();
            var uvs = new List<Vector2>();
            var triangles = new List<int>();
            List<int> cap = Triangulate(outline);
            for (int side = 0; side < 2; side++)
            {
                float z = side == 0 ? -depth / 2 : depth / 2;
                int start = vertices.Count;
                foreach (Vector2 p in outline)
                {
                    vertices.Add(new Vector3(p.x, p.y, z));
                    normals.Add(side == 0 ? Vector3.back : Vector3.forward);
                    uvs.Add(new Vector2(side == 0 ? p.x : -p.x, p.y) / metersPerTile);
                }
                for (int i = 0; i < cap.Count; i += 3)
                    if (side == 0)
                        triangles.AddRange(new[] { start + cap[i], start + cap[i + 2], start + cap[i + 1] });
                    else
                        triangles.AddRange(new[] { start + cap[i], start + cap[i + 1], start + cap[i + 2] });
            }
            float run = 0;
            for (int i = 0; i < outline.Length; i++)
            {
                Vector2 a = outline[i], b = outline[(i + 1) % outline.Length];
                Vector2 edge = b - a;
                var normal = new Vector3(edge.y, -edge.x, 0).normalized;
                int start = vertices.Count;
                vertices.Add(new Vector3(a.x, a.y, -depth / 2));
                vertices.Add(new Vector3(b.x, b.y, -depth / 2));
                vertices.Add(new Vector3(a.x, a.y, depth / 2));
                vertices.Add(new Vector3(b.x, b.y, depth / 2));
                for (int k = 0; k < 4; k++)
                    normals.Add(normal);
                float len = edge.magnitude;
                uvs.Add(new Vector2(run, 0) / metersPerTile);
                uvs.Add(new Vector2(run + len, 0) / metersPerTile);
                uvs.Add(new Vector2(run, depth) / metersPerTile);
                uvs.Add(new Vector2(run + len, depth) / metersPerTile);
                run += len;
                triangles.AddRange(new[] { start, start + 1, start + 2, start + 1, start + 3, start + 2 });
            }
            return Finish(vertices, normals, uvs, triangles);
        });

        // Ear clipping for a simple counter-clockwise polygon.
        private static List<int> Triangulate(Vector2[] polygon)
        {
            var result = new List<int>();
            var indices = new List<int>();
            for (int i = 0; i < polygon.Length; i++)
                indices.Add(i);
            float area = 0;
            for (int i = 0; i < polygon.Length; i++)
            {
                Vector2 a = polygon[i], b = polygon[(i + 1) % polygon.Length];
                area += a.x * b.y - b.x * a.y;
            }
            if (area < 0)
                indices.Reverse();
            int guard = 0;
            while (indices.Count > 3 && guard++ < 5000)
            {
                bool clipped = false;
                for (int i = 0; i < indices.Count; i++)
                {
                    int i0 = indices[(i + indices.Count - 1) % indices.Count], i1 = indices[i], i2 = indices[(i + 1) % indices.Count];
                    Vector2 a = polygon[i0], b = polygon[i1], c = polygon[i2];
                    if ((b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x) <= 0)
                        continue;
                    bool inside = false;
                    foreach (int j in indices)
                    {
                        if (j == i0 || j == i1 || j == i2)
                            continue;
                        if (InTriangle(polygon[j], a, b, c))
                        {
                            inside = true;
                            break;
                        }
                    }
                    if (inside)
                        continue;
                    result.AddRange(new[] { i0, i1, i2 });
                    indices.RemoveAt(i);
                    clipped = true;
                    break;
                }
                if (!clipped)
                    break;
            }
            if (indices.Count == 3)
                result.AddRange(new[] { indices[0], indices[1], indices[2] });
            return result;
        }

        private static bool InTriangle(Vector2 p, Vector2 a, Vector2 b, Vector2 c)
        {
            float d1 = (p.x - b.x) * (a.y - b.y) - (a.x - b.x) * (p.y - b.y);
            float d2 = (p.x - c.x) * (b.y - c.y) - (b.x - c.x) * (p.y - c.y);
            float d3 = (p.x - a.x) * (c.y - a.y) - (c.x - a.x) * (p.y - a.y);
            bool negative = d1 < 0 || d2 < 0 || d3 < 0, positive = d1 > 0 || d2 > 0 || d3 > 0;
            return !(negative && positive);
        }

        // Outline of a wall with a round-topped opening: width w, height h, opening width ow and spring height oh.
        public static Vector2[] ArchOutline(float w, float h, float ow, float oh, int segments = 12)
        {
            var points = new List<Vector2> { new(-w / 2, 0), new(-ow / 2, 0), new(-ow / 2, oh) };
            for (int i = 1; i < segments; i++)
            {
                float a = Mathf.PI - Mathf.PI * i / segments;
                points.Add(new Vector2(Mathf.Cos(a) * ow / 2, oh + Mathf.Sin(a) * ow / 2));
            }
            points.Add(new Vector2(ow / 2, oh));
            points.Add(new Vector2(ow / 2, 0));
            points.Add(new Vector2(w / 2, 0));
            points.Add(new Vector2(w / 2, h));
            points.Add(new Vector2(-w / 2, h));
            return points.ToArray();
        }

        // Clumps of crossed leaf cards. Each card picks a cell of a 4 by 4 leaf atlas row.
        public static Mesh Foliage(string key, int seed, int cards, float radius, float height, float cardSize, int row,
            float droop = .3f) => Cached($"foliage-{key}", () =>
        {
            var random = new System.Random(seed);
            var vertices = new List<Vector3>();
            var normals = new List<Vector3>();
            var uvs = new List<Vector2>();
            var triangles = new List<int>();
            for (int i = 0; i < cards; i++)
            {
                float angle = (float)random.NextDouble() * Mathf.PI * 2;
                float distance = Mathf.Sqrt((float)random.NextDouble()) * radius;
                var center = new Vector3(Mathf.Cos(angle) * distance, (float)random.NextDouble() * height, Mathf.Sin(angle) * distance);
                float yaw = (float)random.NextDouble() * 360, tilt = -droop * 60 + (float)random.NextDouble() * 50;
                Quaternion turn = Quaternion.Euler(tilt, yaw, (float)random.NextDouble() * 40 - 20);
                float size = cardSize * (.75f + (float)random.NextDouble() * .5f);
                int cell = random.Next(4);
                Vector2 uv0 = new(cell * .25f, row * .25f);
                Vector3 up = (center - new Vector3(0, center.y * .3f, 0)).normalized;
                if (up.sqrMagnitude < .01f)
                    up = Vector3.up;
                int start = vertices.Count;
                for (int k = 0; k < 4; k++)
                {
                    float x = (k % 2) - .5f, y = (k / 2) - .5f;
                    vertices.Add(center + turn * new Vector3(x * size, y * size, 0));
                    // Normals bend outward from the clump center so the canopy shades like a volume.
                    normals.Add((up + turn * Vector3.back * .4f).normalized);
                    uvs.Add(uv0 + new Vector2((k % 2) * .25f, (k / 2) * .25f));
                }
                triangles.AddRange(new[] { start, start + 2, start + 1, start + 1, start + 2, start + 3 });
            }
            return Finish(vertices, normals, uvs, triangles);
        });

        // Camera-facing puffs for clouds, mist and smoke. Each puff is a quad whose four corners share the
        // center (position), with the corner and size in uv1 and a random value in uv0.z via uv2.
        public static Mesh Puffs(string key, IList<Vector4> puffs, Vector3 sortDirection) => Cached($"puffs-{key}", () =>
        {
            var order = new List<int>();
            for (int i = 0; i < puffs.Count; i++)
                order.Add(i);
            // Far puffs first along the usual view direction so blending reads correctly.
            order.Sort((a, b) => Vector3.Dot((Vector3)puffs[b], sortDirection).CompareTo(Vector3.Dot((Vector3)puffs[a], sortDirection)));
            var vertices = new List<Vector3>();
            var uv0 = new List<Vector2>();
            var uv1 = new List<Vector4>();
            var triangles = new List<int>();
            Vector3 min = Vector3.positiveInfinity, max = Vector3.negativeInfinity;
            foreach (int i in order)
            {
                Vector4 puff = puffs[i];
                var center = (Vector3)puff;
                float size = puff.w;
                int start = vertices.Count;
                float seed = Surfaces.Hash(i, 7, 3);
                for (int k = 0; k < 4; k++)
                {
                    float x = (k % 2) * 2 - 1, y = (k / 2) * 2 - 1;
                    vertices.Add(center);
                    uv0.Add(new Vector2((k % 2), (k / 2)));
                    uv1.Add(new Vector4(x * size, y * size, seed, size));
                }
                triangles.AddRange(new[] { start, start + 2, start + 1, start + 1, start + 2, start + 3 });
                min = Vector3.Min(min, center - Vector3.one * size);
                max = Vector3.Max(max, center + Vector3.one * size);
            }
            var mesh = new Mesh();
            if (vertices.Count > 65000)
                mesh.indexFormat = UnityEngine.Rendering.IndexFormat.UInt32;
            mesh.SetVertices(vertices);
            mesh.SetUVs(0, uv0);
            mesh.SetUVs(1, uv1);
            mesh.SetTriangles(triangles, 0);
            mesh.bounds = new Bounds((min + max) / 2, max - min);
            return mesh;
        });

        // Merges many placed meshes into one. Optional palette cells collapse each part's UVs onto one color.
        internal struct Part
        {
            public Mesh Mesh;
            public Matrix4x4 Pose;
            public int Palette;
            public Vector4 Extra;

            public Part(Mesh mesh, Matrix4x4 pose, int palette = -1, Vector4 extra = default)
            {
                Mesh = mesh;
                Pose = pose;
                Palette = palette;
                Extra = extra;
            }
        }

        public static Mesh Combine(IList<Part> parts, string name = "Combinado")
        {
            var vertices = new List<Vector3>();
            var normals = new List<Vector3>();
            var tangents = new List<Vector4>();
            var uvs = new List<Vector2>();
            var extras = new List<Vector4>();
            var triangles = new List<int>();
            var cacheVertices = new List<Vector3>();
            var cacheNormals = new List<Vector3>();
            var cacheTangents = new List<Vector4>();
            var cacheUvs = new List<Vector2>();
            var cacheTriangles = new List<int>();
            foreach (Part part in parts)
            {
                Mesh mesh = part.Mesh;
                int start = vertices.Count;
                mesh.GetVertices(cacheVertices);
                mesh.GetNormals(cacheNormals);
                mesh.GetTangents(cacheTangents);
                mesh.GetUVs(0, cacheUvs);
                Matrix4x4 normalMatrix = part.Pose.inverse.transpose;
                bool mirrored = part.Pose.determinant < 0;
                for (int i = 0; i < cacheVertices.Count; i++)
                {
                    vertices.Add(part.Pose.MultiplyPoint3x4(cacheVertices[i]));
                    normals.Add(i < cacheNormals.Count ? normalMatrix.MultiplyVector(cacheNormals[i]).normalized : Vector3.up);
                    if (i < cacheTangents.Count)
                    {
                        Vector4 t = cacheTangents[i];
                        Vector3 d = part.Pose.MultiplyVector(new Vector3(t.x, t.y, t.z)).normalized;
                        tangents.Add(new Vector4(d.x, d.y, d.z, mirrored ? -t.w : t.w));
                    }
                    else
                        tangents.Add(new Vector4(1, 0, 0, 1));
                    uvs.Add(part.Palette >= 0 ? Surfaces.PaletteCell(part.Palette) : i < cacheUvs.Count ? cacheUvs[i] : Vector2.zero);
                    extras.Add(part.Extra);
                }
                mesh.GetTriangles(cacheTriangles, 0);
                for (int i = 0; i < cacheTriangles.Count; i += 3)
                {
                    if (mirrored)
                    {
                        triangles.Add(start + cacheTriangles[i]);
                        triangles.Add(start + cacheTriangles[i + 2]);
                        triangles.Add(start + cacheTriangles[i + 1]);
                    }
                    else
                    {
                        triangles.Add(start + cacheTriangles[i]);
                        triangles.Add(start + cacheTriangles[i + 1]);
                        triangles.Add(start + cacheTriangles[i + 2]);
                    }
                }
            }
            var result = new Mesh { name = name };
            if (vertices.Count > 65000)
                result.indexFormat = UnityEngine.Rendering.IndexFormat.UInt32;
            result.SetVertices(vertices);
            result.SetNormals(normals);
            result.SetTangents(tangents);
            result.SetUVs(0, uvs);
            result.SetUVs(1, extras);
            result.SetTriangles(triangles, 0);
            result.RecalculateBounds();
            return result;
        }
    }
}
