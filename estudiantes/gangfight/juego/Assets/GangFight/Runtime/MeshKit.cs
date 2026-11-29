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
    }
}
