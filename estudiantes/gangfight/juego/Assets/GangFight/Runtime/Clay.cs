using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using UnityEngine;

namespace GangFight
{
    // Soft solids for the dough fighters. A shape is a signed distance in metres (negative inside); shapes melt into each
    // other with Min and cut each other with Max, and Carve turns the result into a smooth mesh. Everything here is plain
    // arithmetic, so it runs on worker threads.
    internal static class Clay
    {
        internal sealed class Solid
        {
            public Vector3[] Vertices, Normals;
            public int[] Triangles;
        }

        public static float Smooth(float from, float to, float x)
        {
            float t = Mathf.Clamp01((x - from) / (to - from));
            return t * t * (3 - 2 * t);
        }

        // ---------- Shapes ----------

        public static float Egg(Vector3 p, Vector3 center, Vector3 radii)
        {
            float x = (p.x - center.x) / radii.x, y = (p.y - center.y) / radii.y, z = (p.z - center.z) / radii.z;
            float k0 = Mathf.Sqrt(x * x + y * y + z * z);
            if (k0 < 1e-4f)
                return -Mathf.Min(radii.x, Mathf.Min(radii.y, radii.z));
            x /= radii.x;
            y /= radii.y;
            z /= radii.z;
            return k0 * (k0 - 1) / Mathf.Sqrt(x * x + y * y + z * z);
        }

        // A sausage whose radius goes from ra at a to rb at b.
        public static float Roll(Vector3 p, Vector3 a, Vector3 b, float ra, float rb)
        {
            Vector3 pa = p - a, ba = b - a;
            float h = Mathf.Clamp01(Vector3.Dot(pa, ba) / Vector3.Dot(ba, ba));
            return (pa - ba * h).magnitude - Mathf.Lerp(ra, rb, h);
        }

        // ---------- Joining and cutting ----------

        // Union that melts over a distance k.
        public static float Min(float a, float b, float k)
        {
            float h = Mathf.Max(k - Mathf.Abs(a - b), 0) / k;
            return Mathf.Min(a, b) - h * h * k * .25f;
        }

        // Intersection with a rounded edge of size k.
        public static float Max(float a, float b, float k) => -Min(-a, -b, k);

        // ---------- Meshing ----------

        // Surface nets: one vertex per cell the surface crosses, pulled onto the exact surface, with the shape's own normals.
        public static Solid Carve(Func<Vector3, float> shape, Vector3 min, Vector3 max, float cell)
        {
            int nx = Mathf.CeilToInt((max.x - min.x) / cell) + 1, ny = Mathf.CeilToInt((max.y - min.y) / cell) + 1,
                nz = Mathf.CeilToInt((max.z - min.z) / cell) + 1;
            var value = new float[nx * ny * nz];
            // Cubes of nodes split in halves only where the surface may pass; the rest take the distance at their middle.
            const int block = 4;
            void Fill(int i0, int j0, int k0, int size)
            {
                float middle = (size - 1) * .5f;
                float d = shape(new Vector3(min.x + (i0 + middle) * cell, min.y + (j0 + middle) * cell, min.z + (k0 + middle) * cell));
                if (size == 1 || Mathf.Abs(d) > size * cell * 1.35f)
                {
                    for (int k = k0; k < Mathf.Min(nz, k0 + size); k++)
                        for (int j = j0; j < Mathf.Min(ny, j0 + size); j++)
                            for (int i = i0; i < Mathf.Min(nx, i0 + size); i++)
                                value[(k * ny + j) * nx + i] = d;
                    return;
                }
                int half = size / 2;
                for (int c = 0; c < 8; c++)
                {
                    int i = i0 + (c & 1) * half, j = j0 + (c >> 1 & 1) * half, k = k0 + (c >> 2) * half;
                    if (i < nx && j < ny && k < nz)
                        Fill(i, j, k, half);
                }
            }
            Parallel.For(0, (nz + block - 1) / block, k =>
            {
                for (int j = 0; j < ny; j += block)
                    for (int i = 0; i < nx; i += block)
                        Fill(i, j, k * block, block);
            });

            var index = new int[value.Length];
            var points = new List<Vector3>();
            for (int k = 0; k < nz - 1; k++)
                for (int j = 0; j < ny - 1; j++)
                    for (int i = 0; i < nx - 1; i++)
                    {
                        int at = (k * ny + j) * nx + i;
                        index[at] = -1;
                        int inside = 0;
                        Vector3 sum = Vector3.zero;
                        int crossings = 0;
                        for (int c = 0; c < 8; c++)
                            if (value[at + (c & 1) + ((c >> 1) & 1) * nx + (c >> 2) * nx * ny] < 0)
                                inside++;
                        if (inside == 0 || inside == 8)
                            continue;
                        for (int c = 0; c < 8; c++)
                            for (int axis = 0; axis < 3; axis++)
                            {
                                if ((c >> axis & 1) != 0)
                                    continue;
                                int d = c | 1 << axis;
                                float a = value[at + (c & 1) + ((c >> 1) & 1) * nx + (c >> 2) * nx * ny];
                                float b = value[at + (d & 1) + ((d >> 1) & 1) * nx + (d >> 2) * nx * ny];
                                if (a < 0 == b < 0)
                                    continue;
                                float t = a / (a - b);
                                var from = new Vector3(c & 1, c >> 1 & 1, c >> 2);
                                var to = new Vector3(d & 1, d >> 1 & 1, d >> 2);
                                sum += Vector3.Lerp(from, to, t);
                                crossings++;
                            }
                        index[at] = points.Count;
                        points.Add(min + (new Vector3(i, j, k) + sum / crossings) * cell);
                    }

            var vertices = points.ToArray();
            var normals = new Vector3[vertices.Length];
            // Four probes around a point give both how far the surface is and which way it faces.
            float h = cell * .2f;
            Parallel.For(0, vertices.Length, v =>
            {
                Vector3 p = vertices[v], slope = default;
                for (int step = 0; step < 2; step++)
                {
                    float a = shape(new Vector3(p.x + h, p.y - h, p.z - h)), b = shape(new Vector3(p.x - h, p.y - h, p.z + h)),
                        c = shape(new Vector3(p.x - h, p.y + h, p.z - h)), d = shape(new Vector3(p.x + h, p.y + h, p.z + h));
                    slope = new Vector3(a - b - c + d, c + d - a - b, b + d - a - c) / (4 * h);
                    float steep = slope.sqrMagnitude;
                    if (steep > .01f)
                        p -= Vector3.ClampMagnitude(slope * ((a + b + c + d) * .25f / steep), cell * .5f);
                }
                vertices[v] = p;
                normals[v] = slope.normalized;
            });

            var triangles = new List<int>(vertices.Length * 6);
            void Triangle(int a, int b, int c)
            {
                Vector3 facing = Vector3.Cross(vertices[b] - vertices[a], vertices[c] - vertices[a]);
                if (Vector3.Dot(facing, normals[a] + normals[b] + normals[c]) >= 0)
                    triangles.AddRange(new[] { a, b, c });
                else
                    triangles.AddRange(new[] { a, c, b });
            }
            void Quad(int a, int b, int c, int d)
            {
                if (a < 0 || b < 0 || c < 0 || d < 0)
                    return;
                if ((vertices[a] - vertices[c]).sqrMagnitude < (vertices[b] - vertices[d]).sqrMagnitude)
                {
                    Triangle(a, b, c);
                    Triangle(a, c, d);
                }
                else
                {
                    Triangle(a, b, d);
                    Triangle(b, c, d);
                }
            }
            int sx = 1, sy = nx, sz = nx * ny;
            for (int k = 1; k < nz - 1; k++)
                for (int j = 1; j < ny - 1; j++)
                    for (int i = 1; i < nx - 1; i++)
                    {
                        int at = (k * ny + j) * nx + i;
                        bool here = value[at] < 0;
                        if (here != value[at + sx] < 0)
                            Quad(index[at], index[at - sy], index[at - sy - sz], index[at - sz]);
                        if (here != value[at + sy] < 0)
                            Quad(index[at], index[at - sx], index[at - sx - sz], index[at - sz]);
                        if (here != value[at + sz] < 0)
                            Quad(index[at], index[at - sx], index[at - sx - sy], index[at - sy]);
                    }
            return new Solid { Vertices = vertices, Normals = normals, Triangles = triangles.ToArray() };
        }

        // A sheet of cloth sewn along a surface: `at` gives its middle for every (across, down) from 0 to 1. A loop closes on
        // itself across, like a skirt.
        public static Solid Sheet(Func<float, float, Vector3> at, int across, int down, float thickness, bool loop)
        {
            int columns = loop ? across : across + 1, rows = down + 1;
            var vertices = new List<Vector3>();
            var normals = new List<Vector3>();
            var triangles = new List<int>();
            void Triangle(int a, int b, int c)
            {
                bool facing = Vector3.Dot(Vector3.Cross(vertices[b] - vertices[a], vertices[c] - vertices[a]), normals[a] + normals[b] + normals[c]) >= 0;
                triangles.AddRange(facing ? new[] { a, b, c } : new[] { a, c, b });
            }
            for (int face = 0; face < 2; face++)
                for (int j = 0; j < rows; j++)
                    for (int i = 0; i < columns; i++)
                    {
                        float u = (float)i / across, v = (float)j / down;
                        const float e = .0015f;
                        Vector3 normal = Vector3.Cross((at(u, v + e) - at(u, v - e)) / e, (at(u + e, v) - at(u - e, v)) / e).normalized * (face == 0 ? 1 : -1);
                        vertices.Add(at(u, v) + normal * thickness * .5f);
                        normals.Add(normal);
                    }
            int back = columns * rows;
            for (int face = 0; face < 2; face++)
                for (int j = 0; j < down; j++)
                    for (int i = 0; i < across; i++)
                    {
                        int a = face * back + j * columns + i, b = face * back + j * columns + (i + 1) % columns;
                        Triangle(a, b, b + columns);
                        Triangle(a, b + columns, a + columns);
                    }
            // Borders: the two faces joined by a strip that looks outward.
            void Border(int from, int step, int count, bool closed, Vector3 outward)
            {
                int first = vertices.Count;
                for (int n = 0; n < count; n++)
                {
                    int front = from + n * step;
                    Vector3 away = Vector3.ProjectOnPlane(outward == default ? vertices[front] - vertices[front + (from % columns == 0 ? 1 : -1)] : outward, normals[front]).normalized;
                    vertices.Add(vertices[front]);
                    vertices.Add(vertices[front + back]);
                    normals.Add((away + normals[front] * .5f).normalized);
                    normals.Add((away - normals[front] * .5f).normalized);
                }
                for (int n = 0; n < (closed ? count : count - 1); n++)
                {
                    int a = first + n * 2, b = first + (n + 1) % count * 2;
                    Triangle(a, b, b + 1);
                    Triangle(a, b + 1, a + 1);
                }
            }
            Border(0, 1, columns, loop, Vector3.up);
            Border(down * columns, 1, columns, loop, Vector3.down);
            if (!loop)
            {
                Border(0, columns, rows, false, default);
                Border(columns - 1, columns, rows, false, default);
            }
            return new Solid { Vertices = vertices.ToArray(), Normals = normals.ToArray(), Triangles = triangles.ToArray() };
        }

        // ---------- Background work ----------

        private static readonly Dictionary<string, Task> work = new();
        private static volatile bool closing;

        // Makes something on worker threads, once per key.
        public static Task<T> Start<T>(string key, Func<T> make)
        {
            lock (work)
            {
                if (!work.TryGetValue(key, out Task task))
                    work[key] = task = Task.Run(() => closing ? default : make());
                return (Task<T>)task;
            }
        }

        // The game can hang on exit while its worker threads are busy: drop what has not started and wait for the rest.
        public static void Close()
        {
            closing = true;
            Task[] unfinished;
            lock (work)
                unfinished = work.Values.Where(task => !task.IsCompleted).ToArray();
            Task.WaitAny(Task.WhenAll(unfinished), Task.Delay(5000));
        }
    }
}
