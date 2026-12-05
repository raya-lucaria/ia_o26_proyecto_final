using System;
using System.Collections.Generic;
using UnityEngine;

namespace GangFight
{
    // Rigid pieces for the dough fighters' outfits: hats turned on a lathe, leaves and petals, and the thin shells that hug
    // the head (eyes, masks and face paint), so they stay crisp from the high match camera and never float off the surface.
    // The body and its clothes are modeled in DoughBody and Outfits.
    internal static class FighterKit
    {
        // The visible head: a big round head, a little larger than the physical one (a sphere of radius .265 at the head
        // body's origin) and sitting right on the shoulders, with the arms tucked under its sides. In the head body's space.
        internal static readonly Vector3 HeadCenter = new(0, .056f, .01f);
        internal static readonly Vector3 HeadRadii = new(.305f, .32f, .3f);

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

        private static Mesh Build(List<Vector3> vertices, List<Vector3> normals, List<int> triangles, List<Vector2> uvs = null)
        {
            var mesh = new Mesh();
            mesh.SetVertices(vertices);
            if (normals != null)
                mesh.SetNormals(normals);
            if (uvs != null)
                mesh.SetUVs(0, uvs);
            mesh.SetTriangles(triangles, 0);
            if (normals == null)
                mesh.RecalculateNormals();
            mesh.RecalculateBounds();
            return mesh;
        }

        // A capsule along +Y from 0 to length whose radius goes from r0 at the bottom to r1 at the top.
        public static Mesh Limb(float r0, float r1, float length, int segments = 24)
        {
            var profile = new List<Vector2>();
            const int rings = 6;
            for (int i = 0; i <= rings; i++)
            {
                float a = -Mathf.PI / 2 + Mathf.PI / 2 * i / rings;
                profile.Add(new Vector2(Mathf.Sin(a) * r0, Mathf.Cos(a) * r0));
            }
            for (int i = 0; i <= rings; i++)
            {
                float a = Mathf.PI / 2 * i / rings;
                profile.Add(new Vector2(length + Mathf.Sin(a) * r1, Mathf.Cos(a) * r1));
            }
            return Revolve($"extremidad-{r0:F3}-{r1:F3}-{length:F3}", profile.ToArray(), segments);
        }

        // A spindle flattened front to back: leaves, petals and feathers.
        public static Mesh Leaf(float length, float width, float thickness)
        {
            var profile = MeshKit.SmoothProfile(new[]
            {
                new Vector2(0, 0), new Vector2(length * .12f, width * .32f), new Vector2(length * .4f, width * .5f),
                new Vector2(length * .75f, width * .36f), new Vector2(length, 0)
            }, 4);
            return MeshKit.Lathe($"hoja-{length:F3}-{width:F3}-{thickness:F3}", profile, 16, thickness / width);
        }

        // Surface of revolution of an outline of (height, radius) points around +Y. Normals come from the outline itself:
        // smooth where it turns gently and creased where it turns sharply, so brims and hems keep a crisp edge. from and
        // to limit it to a slice of the circle (degrees clockwise from the front seen from above), for aprons and collars.
        public static Mesh Revolve(string key, Vector2[] profile, int segments = 40, float depth = 1, float from = 0, float to = 360) =>
            Cached($"vuelta-{key}-{segments}-{depth:F2}-{from:F0}-{to:F0}", () =>
        {
            // One ring per outline point, two where the outline creases.
            var rings = new List<(Vector2 point, Vector2 normal, float v)>();
            float length = 0;
            for (int i = 1; i < profile.Length; i++)
                length += Vector2.Distance(profile[i], profile[i - 1]);
            float walked = 0;
            for (int i = 0; i < profile.Length; i++)
            {
                if (i > 0)
                    walked += Vector2.Distance(profile[i], profile[i - 1]);
                Vector2 before = i > 0 ? SideNormal(profile[i - 1], profile[i]) : Vector2.zero;
                Vector2 after = i < profile.Length - 1 ? SideNormal(profile[i], profile[i + 1]) : Vector2.zero;
                float v = length > 0 ? walked / length : 0;
                if (i == 0)
                    rings.Add((profile[i], after, v));
                else if (i == profile.Length - 1)
                    rings.Add((profile[i], before, v));
                else if (Vector2.Angle(before, after) > 50)
                {
                    rings.Add((profile[i], before, v));
                    rings.Add((profile[i], after, v));
                }
                else
                    rings.Add((profile[i], (before + after).normalized, v));
            }
            var vertices = new List<Vector3>();
            var normals = new List<Vector3>();
            var uvs = new List<Vector2>();
            var triangles = new List<int>();
            bool closed = Mathf.Approximately(to - from, 360);
            int columns = segments + 1;
            foreach (var (point, normal, v) in rings)
                for (int s = 0; s < columns; s++)
                {
                    float angle = Mathf.Lerp(from, to, (float)s / segments) * Mathf.Deg2Rad;
                    float sin = Mathf.Sin(angle), cos = Mathf.Cos(angle);
                    vertices.Add(new Vector3(sin * point.y, point.x, cos * point.y * depth));
                    normals.Add(new Vector3(sin * normal.y, normal.x, cos * normal.y / depth).normalized);
                    uvs.Add(new Vector2(closed ? (float)s / segments : s / (float)segments, v));
                }
            for (int r = 0; r < rings.Count - 1; r++)
            {
                // A creased point's two rings sit on top of each other: no band between them.
                if (rings[r].point == rings[r + 1].point)
                    continue;
                for (int s = 0; s < segments; s++)
                {
                    int a = r * columns + s, b = a + columns;
                    triangles.AddRange(new[] { a, a + 1, b, a + 1, b + 1, b });
                }
            }
            // A slice of a turn is open at both ends: close them with the outline itself.
            for (int end = 0; end < 2 && !closed; end++)
            {
                float angle = (end == 0 ? from : to) * Mathf.Deg2Rad;
                var out_ = new Vector3(Mathf.Sin(angle), 0, Mathf.Cos(angle) * depth);
                Vector3 side = new Vector3(Mathf.Cos(angle), 0, -Mathf.Sin(angle)) * (end == 0 ? -1 : 1);
                int first = vertices.Count;
                foreach (Vector2 point in profile)
                {
                    vertices.Add(out_ * point.y + Vector3.up * point.x);
                    normals.Add(side);
                    uvs.Add(Vector2.zero);
                }
                for (int i = 1; i < profile.Length - 1; i++)
                {
                    Vector3 facing = Vector3.Cross(vertices[first + i] - vertices[first], vertices[first + i + 1] - vertices[first]);
                    bool right = Vector3.Dot(facing, side) >= 0;
                    triangles.AddRange(right ? new[] { first, first + i, first + i + 1 } : new[] { first, first + i + 1, first + i });
                }
            }
            return Build(vertices, normals, triangles, uvs);
        });

        // The outward side of an outline segment in (height, radius): up along the outside when the outline climbs.
        private static Vector2 SideNormal(Vector2 a, Vector2 b)
        {
            Vector2 t = b - a;
            return new Vector2(-t.y, t.x).normalized;
        }

        // ---------- The head ----------

        // Point on the head egg at a compass angle around the head (0 = forward, positive to the fighter's right) and an
        // elevation, with its normal, lifted off the surface along the normal.
        public static Vector3 OnHead(float azimuth, float elevation, out Vector3 normal, float lift = 0)
        {
            float a = azimuth * Mathf.Deg2Rad, e = elevation * Mathf.Deg2Rad;
            var unit = new Vector3(Mathf.Sin(a) * Mathf.Cos(e), Mathf.Sin(e), Mathf.Cos(a) * Mathf.Cos(e));
            return OnHead(unit, out normal, lift);
        }

        private static Vector3 OnHead(Vector3 unit, out Vector3 normal, float lift)
        {
            normal = new Vector3(unit.x / HeadRadii.x, unit.y / HeadRadii.y, unit.z / HeadRadii.z).normalized;
            return HeadCenter + Vector3.Scale(unit, HeadRadii) + normal * lift;
        }

        // A thin shell lying on the head around (azimuth, elevation). shape is a signed distance in metres on the face
        // plane (x to the fighter's right, y up), negative inside; hole, when given, cuts a hole the same way. dome bulges
        // the middle (eyes). The outline is found by marching out from the center, so shapes must be star-shaped about it.
        public static Mesh Decal(string key, float azimuth, float elevation, Func<Vector2, float> shape, float lift, float dome = 0,
            Func<Vector2, float> hole = null, int segments = 36, int rings = 4) =>
            Cached($"calca-{key}-{azimuth:F1}-{elevation:F1}-{lift:F4}-{dome:F4}", () =>
        {
            var vertices = new List<Vector3>();
            var triangles = new List<int>();
            AddDecal(vertices, triangles, azimuth, elevation, shape, lift, dome, hole, segments, rings);
            return Build(vertices, null, triangles);
        });

        // Several shells in one mesh, each (azimuth, elevation, shape, hole).
        public static Mesh Decals(string key, float lift, float dome, params (float azimuth, float elevation, Func<Vector2, float> shape, Func<Vector2, float> hole)[] parts) =>
            Cached($"calcas-{key}-{lift:F4}-{dome:F4}", () =>
        {
            var vertices = new List<Vector3>();
            var triangles = new List<int>();
            foreach (var (azimuth, elevation, shape, hole) in parts)
                AddDecal(vertices, triangles, azimuth, elevation, shape, lift, dome, hole, 36, 4);
            return Build(vertices, null, triangles);
        });

        private static void AddDecal(List<Vector3> vertices, List<int> triangles, float azimuth, float elevation, Func<Vector2, float> shape,
            float lift, float dome, Func<Vector2, float> hole, int segments, int rings)
        {
            float a = azimuth * Mathf.Deg2Rad, e = elevation * Mathf.Deg2Rad;
            var center = new Vector3(Mathf.Sin(a) * Mathf.Cos(e), Mathf.Sin(e), Mathf.Cos(a) * Mathf.Cos(e));
            Vector3 east = Vector3.Cross(Vector3.up, center);
            east = east.sqrMagnitude < 1e-4f ? Vector3.right : east.normalized;
            Vector3 north = Vector3.Cross(center, east).normalized;
            // Metres on the face plane to radians on the unit head.
            float scale = 1 / ((HeadRadii.x + HeadRadii.z) * .5f);
            int start = vertices.Count;
            int columns = segments;
            var outer = new float[segments];
            var inner = new float[segments];
            for (int s = 0; s < segments; s++)
            {
                float angle = s * 2 * Mathf.PI / segments;
                var direction = new Vector2(Mathf.Cos(angle), Mathf.Sin(angle));
                outer[s] = March(shape, direction, false);
                inner[s] = hole != null ? Mathf.Min(outer[s] * .98f, March(hole, direction, true)) : 0;
            }
            for (int r = 0; r <= rings; r++)
            {
                float t = (float)r / rings;
                for (int s = 0; s < segments; s++)
                {
                    float angle = s * 2 * Mathf.PI / segments;
                    var direction = new Vector2(Mathf.Cos(angle), Mathf.Sin(angle));
                    float rho = Mathf.Lerp(inner[s], outer[s], t);
                    Vector2 p = direction * rho;
                    Vector3 unit = (center + (east * p.x + north * p.y) * scale).normalized;
                    float edge = outer[s] > 0 ? rho / outer[s] : 0;
                    float height = lift + dome * Mathf.Max(0, 1 - edge * edge);
                    vertices.Add(OnHead(unit, out _, height));
                }
            }
            // Without a hole the first ring sits on the center, so the rings cover the middle too. Seen from outside,
            // the angle grows clockwise, so these triangles face out.
            for (int r = 0; r < rings; r++)
                for (int s = 0; s < segments; s++)
                {
                    int s1 = (s + 1) % segments;
                    int i0 = start + r * columns + s, i1 = start + r * columns + s1;
                    int o0 = i0 + columns, o1 = i1 + columns;
                    triangles.AddRange(new[] { i0, o0, i1, i1, o0, o1 });
                }
        }

        // Distance from the center to where a shape's signed distance crosses zero along a direction. For a hole the
        // center is inside the hole too, so the same march finds the inner edge.
        private static float March(Func<Vector2, float> shape, Vector2 direction, bool hole)
        {
            float lo = 0, hi = .02f;
            while (shape(direction * hi) < 0 && hi < .6f)
            {
                lo = hi;
                hi *= 1.5f;
            }
            for (int i = 0; i < 24; i++)
            {
                float mid = (lo + hi) * .5f;
                if (shape(direction * mid) < 0)
                    lo = mid;
                else
                    hi = mid;
            }
            return (lo + hi) * .5f;
        }

        // ---------- 2D shapes for decals (signed distances, metres) ----------

        public static Func<Vector2, float> Ellipse(float width, float height, float angle = 0) => p =>
        {
            Vector2 q = Rotate(p, -angle);
            // Approximate distance: scaled circle, good enough near the edge.
            float k = new Vector2(q.x / width, q.y / height).magnitude;
            return (k - 1) * Mathf.Min(width, height);
        };

        // A rounded stroke centered on the origin, along x after turning by angle (degrees).
        public static Func<Vector2, float> Stroke(float halfLength, float radius, float angle = 0, Vector2 offset = default) => p =>
        {
            Vector2 q = Rotate(p - offset, -angle);
            q.x = Mathf.Max(0, Mathf.Abs(q.x) - halfLength);
            return q.magnitude - radius;
        };

        public static Func<Vector2, float> Star(float radius, float inner, int points = 5, float angle = 90) => p =>
            TextureKit.StarDistance(Rotate(p, -(angle - 90)), radius, inner, points);

        public static Func<Vector2, float> Union(params Func<Vector2, float>[] shapes) => p =>
        {
            float d = float.MaxValue;
            foreach (var shape in shapes)
                d = Mathf.Min(d, shape(p));
            return d;
        };

        private static Vector2 Rotate(Vector2 v, float degrees)
        {
            float r = degrees * Mathf.Deg2Rad, c = Mathf.Cos(r), s = Mathf.Sin(r);
            return new Vector2(v.x * c - v.y * s, v.x * s + v.y * c);
        }
    }
}
