using System.Collections.Generic;
using UnityEngine;

namespace GangFight
{
    // The hanging bridge (plank deck on steel, portal posts, suspension cables that hang from the posts and swing
    // with the deck), the lookouts' dry-stone parapets, Rarámuri baskets and blankets, signs and hawks.
    internal static partial class CanyonKit
    {
        // The portal beam is solid, so it sits above a rival carried overhead through the bridge mouth.
        public const float Span = 5.5f, Width = 2.2f, RailHeight = 1.05f, PostTop = 3f;

        // A weathered deck board: grain along u, darker worn long edges, end splits and two nails at each end.
        public static Surface Board(int seed) => Surfaces.Bake($"barranca-tabla-{seed}", 512, 2.3f, (float u, float v, ref Texel t) =>
        {
            float grain = Surfaces.Fbm(u, v, 2, 36, seed, 4);
            float rings = Mathf.Sin((grain * 11 + v * 3) * Mathf.PI) * .5f + .5f;
            float edge = Surfaces.Smooth(0, .14f, Mathf.Min(v, 1 - v));
            float weather = Surfaces.Smooth(.35f, .7f, Surfaces.Fbm(u, v, 4, 2, seed + 1, 4));
            float split = (1 - Surfaces.Smooth(.004f, .012f, Mathf.Abs(v - .45f - (Surfaces.Fbm(u, v, 6, 1, seed + 2, 2) - .5f) * .25f))) *
                Surfaces.Smooth(.7f, .95f, Mathf.Abs(u - .5f) * 2);
            Surfaces.Cells(u, v, 5, 1, seed + 3, out float kf, out _, out uint kid, out _);
            float knot = (kid & 3) == 0 ? 1 - Surfaces.Smooth(.04f, .14f, kf) : 0;
            float nu = Mathf.Min(Mathf.Abs(u - .035f), Mathf.Abs(u - .965f)) * 2.3f, nv = Mathf.Min(Mathf.Abs(v - .3f), Mathf.Abs(v - .7f)) * .21f;
            float nail = 1 - Surfaces.Smooth(.004f, .008f, Mathf.Sqrt(nu * nu + nv * nv));
            float rust = (1 - Surfaces.Smooth(.006f, .02f, Mathf.Sqrt(nu * nu + nv * nv))) * .6f;
            var brown = new Color(.46f, .33f, .22f);
            var silver = new Color(.6f, .57f, .52f);
            Color c = Color.Lerp(brown, silver, weather * .8f) * (.72f + rings * .32f) * (.68f + edge * .32f);
            c = Color.Lerp(c, c * .5f, knot * .8f + split);
            c = Color.Lerp(c, new Color(.36f, .2f, .1f), rust);
            c = Color.Lerp(c, new Color(.2f, .2f, .21f), nail);
            t.Color = c;
            t.Height = grain * .002f + rings * .0012f + edge * .002f - split * .003f - knot * .001f + nail * .0008f;
            t.Smoothness = .14f + rings * .08f + nail * .4f;
        }, tile: false);

        // ---------- Bridge ----------

        // The deck and everything that swings with it, under the bridge's visual transform.
        public static void BridgeDeck(Transform deck, Material[] boards, Material steel, Material dark)
        {
            var batch = new Decor.Batch();
            var random = new System.Random(2100);
            float R() => (float)random.NextDouble();
            const int planks = 46;
            float pitch = (Span * 2 + .2f) / planks;
            Mesh board = MeshKit.RoundedBox(new Vector3(Width + .06f, .05f, pitch - .028f), .012f, 2);
            for (int i = 0; i < planks; i++)
            {
                float x = -Span - .1f + (i + .5f) * pitch;
                Material material = boards[random.Next(boards.Length)];
                float shift = (R() - .5f) * .05f;
                batch.Add(board, material, new Vector3(x + (R() - .5f) * .012f, -.026f + (R() - .5f) * .006f, shift),
                    Quaternion.Euler((R() - .5f) * .8f, 90 + (R() - .5f) * 2.2f, (R() - .5f) * .6f), Vector3.one);
            }
            // Steel angles under the boards every metre, sticking out where the hangers clamp.
            Mesh beam = MeshKit.RoundedBox(new Vector3(.07f, .06f, Width + .34f), .008f, 1);
            for (int i = 0; i <= 11; i++)
            {
                float x = -Span + i * (Span * 2 / 11);
                batch.Add(beam, steel, new Vector3(x, -.085f, 0), Quaternion.identity, Vector3.one);
            }
            // Deck cables under the boards and the clamps on them.
            for (int z = -1; z <= 1; z += 2)
            {
                var path = MeshKit.Cable(new Vector3(-Span - .1f, -.13f, z * 1.02f), new Vector3(Span + .1f, -.13f, z * 1.02f), .02f, 22);
                batch.Add(MeshKit.Tube($"cable-cubierta{z}", path, .022f, 6), dark, Vector3.zero, Quaternion.identity, Vector3.one, false);
                batch.Add(MeshKit.RoundedBox(new Vector3(Span * 2 + .1f, .04f, .09f), .01f, 1), steel, new Vector3(0, -.03f, z * (Width / 2 + .02f)),
                    Quaternion.identity, Vector3.one);
            }
            batch.Build(deck, "Puente");
        }

        // Cables whose ends stay on the posts while their middle swings with the deck: the handrails (where the
        // colliders are), the main cables hanging from the post tops, the toe cables and the hangers.
        [DefaultExecutionOrder(15000)]
        internal sealed class Cables : MonoBehaviour
        {
            private struct Line
            {
                public Vector3[] Rest;      // world points at rest
                public Vector3[] OnDeck;    // the same points in deck space
                public float[] Follow;      // how much each point follows the deck
                public float Radius;
                public int Sides;
            }

            private readonly List<Line> lines = new();
            private Vector3[] scratch;
            private Transform deck;
            private Mesh mesh;
            private Vector3[] vertices, normals;

            public static Cables Create(Transform parent, Transform deck, Material material)
            {
                var host = new GameObject("Cables del puente");
                host.transform.SetParent(parent, false);
                var cables = host.AddComponent<Cables>();
                cables.deck = deck;
                cables.mesh = new Mesh { name = "Cables del puente" };
                cables.mesh.MarkDynamic();
                host.AddComponent<MeshFilter>().sharedMesh = cables.mesh;
                var renderer = host.AddComponent<MeshRenderer>();
                renderer.sharedMaterial = material;
                renderer.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.On;
                return cables;
            }

            // A cable between two points in the parent's space; `ends` is how far from each end it eases from the
            // posts to the deck (0 = attached to the deck all along).
            public static float Ease(float t, float ends) => ends <= 0 ? 1 : StrataKit.Smooth(0, ends, t) * StrataKit.Smooth(1, 1 - ends, t);

            public void Add(Vector3[] points, float radius, int sides, float ends)
            {
                var follow = new float[points.Length];
                for (int i = 0; i < points.Length; i++)
                    follow[i] = Ease((float)i / (points.Length - 1), ends);
                Add(points, radius, sides, follow);
            }

            public void Add(Vector3[] points, float radius, int sides, float[] follow)
            {
                var line = new Line { Rest = new Vector3[points.Length], OnDeck = new Vector3[points.Length], Follow = follow, Radius = radius, Sides = sides };
                for (int i = 0; i < points.Length; i++)
                {
                    line.Rest[i] = transform.parent.TransformPoint(points[i]);
                    line.OnDeck[i] = deck.InverseTransformPoint(line.Rest[i]);
                }
                lines.Add(line);
                scratch = new Vector3[Mathf.Max(scratch?.Length ?? 0, points.Length)];
            }

            public void Finish()
            {
                int count = 0, indices = 0;
                foreach (Line line in lines)
                {
                    count += line.Rest.Length * (line.Sides + 1);
                    indices += (line.Rest.Length - 1) * line.Sides * 6;
                }
                vertices = new Vector3[count];
                normals = new Vector3[count];
                var triangles = new int[indices];
                int v = 0, k = 0;
                foreach (Line line in lines)
                {
                    int ring = line.Sides + 1;
                    for (int i = 0; i < line.Rest.Length - 1; i++)
                        for (int s = 0; s < line.Sides; s++)
                        {
                            int a = v + i * ring + s, b = a + ring;
                            triangles[k++] = a;
                            triangles[k++] = a + 1;
                            triangles[k++] = b;
                            triangles[k++] = a + 1;
                            triangles[k++] = b + 1;
                            triangles[k++] = b;
                        }
                    v += line.Rest.Length * ring;
                }
                mesh.vertices = vertices;
                mesh.normals = normals;
                mesh.triangles = triangles;
                LateUpdate();
            }

            private void LateUpdate()
            {
                if (!deck || vertices == null)
                    return;
                int v = 0;
                Transform space = transform;
                foreach (Line line in lines)
                {
                    int n = line.Rest.Length;
                    Vector3[] points = scratch;
                    for (int i = 0; i < n; i++)
                        points[i] = space.InverseTransformPoint(Vector3.Lerp(line.Rest[i], deck.TransformPoint(line.OnDeck[i]), line.Follow[i]));
                    Vector3 normal = Vector3.up;
                    for (int i = 0; i < n; i++)
                    {
                        Vector3 along = (i < n - 1 ? points[i + 1] - points[i] : points[i] - points[i - 1]).normalized;
                        if (i == 0)
                            normal = Vector3.Cross(along, Mathf.Abs(along.y) < .9f ? Vector3.up : Vector3.right).normalized;
                        normal = Vector3.ProjectOnPlane(normal, along).normalized;
                        Vector3 binormal = Vector3.Cross(along, normal);
                        for (int s = 0; s <= line.Sides; s++)
                        {
                            float angle = (float)s / line.Sides * Mathf.PI * 2;
                            Vector3 around = normal * Mathf.Cos(angle) + binormal * Mathf.Sin(angle);
                            vertices[v] = points[i] + around * line.Radius;
                            normals[v] = around;
                            v++;
                        }
                    }
                }
                mesh.vertices = vertices;
                mesh.normals = normals;
                mesh.RecalculateBounds();
            }
        }

        // Posts, portal beams, anchors, and the cables. `stage` is static; `deck` follows the swinging body.
        public static void BridgeRig(Transform stage, Transform deck, Material post, Material steel, Material cable, Material concrete, Material[] sashes)
        {
            var batch = new Decor.Batch();
            Mesh postMesh = MeshKit.RoundedBox(new Vector3(PostTop + .1f, .24f, .24f), .02f, 2);
            Mesh band = MeshKit.RoundedBox(new Vector3(.06f, .27f, .27f), .01f, 1);
            for (int side = -1; side <= 1; side += 2)
            {
                float px = side * (Span + .3f);
                for (int z = -1; z <= 1; z += 2)
                {
                    var foot = new Vector3(px, 0, z * (Width / 2 + .15f));
                    batch.Add(postMesh, post, foot + Vector3.up * (PostTop + .1f) / 2 - Vector3.up * .05f, Quaternion.Euler(0, 0, 90), Vector3.one);
                    foreach (float h in new[] { .25f, 1.05f, 1.95f })
                        batch.Add(band, steel, foot + Vector3.up * h, Quaternion.Euler(0, 0, 90), Vector3.one);
                    batch.Add(MeshKit.RoundedBox(new Vector3(.32f, .05f, .32f), .01f, 1), steel, foot + Vector3.up * (PostTop + .08f), Quaternion.identity, Vector3.one);
                    // Backstay to an anchor block set flush into the walkable ledge behind the post (it has no
                    // collider), with the eye half sunk in its plate.
                    var anchor = new Vector3(side * (Span + 1.55f), 0, z * (Width / 2 + .45f));
                    batch.Add(MeshKit.RoundedBox(new Vector3(.5f, .26f, .42f), .05f, 2), concrete, anchor + Vector3.down * .11f, Quaternion.Euler(0, side * 8, 0), Vector3.one);
                    batch.Add(MeshKit.RoundedBox(new Vector3(.3f, .02f, .24f), .005f, 1), steel, anchor + Vector3.up * .03f, Quaternion.Euler(0, side * 8, 0), Vector3.one);
                    batch.Add(MeshKit.Torus(.06f, .014f, 12, 6), steel, anchor + Vector3.up * .04f, Quaternion.Euler(0, 0, 90), Vector3.one, false);
                    var stay = MeshKit.Cable(foot + Vector3.up * (PostTop - .05f), anchor + Vector3.up * .1f, .03f, 8);
                    batch.Add(MeshKit.Tube($"tirante-{side}{z}", stay, .02f, 6), cable, Vector3.zero, Quaternion.identity, Vector3.one);
                    // Deck cable anchors on the tower face under the boards.
                    batch.Add(MeshKit.RoundedBox(new Vector3(.04f, .26f, .2f), .01f, 1), steel, new Vector3(side * 5.55f, -.24f, z * 1.02f), Quaternion.identity, Vector3.one);
                }
                // Portal beam joining the two posts above head height, with a woven sash tied around it.
                batch.Add(MeshKit.RoundedBox(new Vector3(.2f, .2f, Width + .8f), .02f, 2), post, new Vector3(px, PostTop - .05f, 0), Quaternion.identity, Vector3.one);
                Material sash = sashes[side < 0 ? 0 : 1];
                batch.Add(MeshKit.RoundedBox(new Vector3(.23f, .24f, .5f), .03f, 2), sash, new Vector3(px, PostTop - .05f, side * .35f), Quaternion.identity, Vector3.one, false);
                for (int tail = -1; tail <= 1; tail += 2)
                    batch.Add(MeshKit.RoundedBox(new Vector3(.015f, .55f, .09f), .006f, 1), sash,
                        new Vector3(px + side * .1f, PostTop - .4f, side * .35f + tail * .07f), Quaternion.Euler(tail * 6, 0, side * 4), Vector3.one, false);
            }
            batch.Build(stage, "Postes del puente");

            Cables cables = Cables.Create(stage, deck, cable);
            for (int z = -1; z <= 1; z += 2)
            {
                float edge = z * Width / 2;
                Vector3 left = new(-(Span + .3f), PostTop - .05f, z * (Width / 2 + .15f)), right = new(Span + .3f, PostTop - .05f, z * (Width / 2 + .15f));
                // Main cable hanging from the post tops down to the handrail at mid-span.
                var main = new Vector3[33];
                for (int i = 0; i < main.Length; i++)
                {
                    float t = (float)i / (main.Length - 1);
                    Vector3 p = MeshKit.Sag(left, right, PostTop - .05f - RailHeight - .02f, t);
                    p.z = Mathf.Lerp(left.z, edge, Mathf.Sin(t * Mathf.PI));
                    main[i] = p;
                }
                cables.Add(main, .022f, 6, .22f);
                // The handrail rides with its collider (CanyonStage: a straight capsule on the deck out to x = ±Span),
                // so a hand on the rope is on the rope; only the stub from there to each post stays with the posts.
                var rail = new Vector3[29];
                var railFollow = new float[rail.Length];
                for (int i = 0; i < rail.Length; i++)
                {
                    bool atPost = i == 0 || i == rail.Length - 1;
                    float t = (i - 1f) / (rail.Length - 3);
                    rail[i] = atPost
                        ? new Vector3((i == 0 ? -1 : 1) * (Span + .3f), RailHeight, z * (Width / 2 + .15f))
                        : new Vector3(Mathf.Lerp(-Span, Span, t), RailHeight - .02f * Mathf.Sin(t * Mathf.PI), edge);
                    railFollow[i] = atPost ? 0 : 1;
                }
                cables.Add(rail, .019f, 6, railFollow);
                var toe = new Vector3[17];
                for (int i = 0; i < toe.Length; i++)
                {
                    float t = (float)i / (toe.Length - 1);
                    toe[i] = new Vector3(Mathf.Lerp(-Span - .3f, Span + .3f, t), .24f, edge);
                }
                cables.Add(toe, .012f, 5, .1f);
                // Hangers from the main cable to the beam ends, one per beam.
                for (int i = 1; i < 11; i++)
                {
                    float x = -Span + i * (Span * 2 / 11);
                    float t = (x + Span + .3f) / (2 * (Span + .3f));
                    Vector3 top = MeshKit.Sag(left, right, PostTop - .05f - RailHeight - .02f, t);
                    top.z = edge;
                    var bottom = new Vector3(x, -.06f, z * (Width / 2 + .13f));
                    var hanger = new[] { top, Vector3.Lerp(top, bottom, .5f), bottom };
                    float onCable = Cables.Ease(t, .22f);
                    cables.Add(hanger, .008f, 4, new[] { onCable, (onCable + 1) / 2, 1f });
                }
            }
            cables.Finish();
        }

        // ---------- Lookouts ----------

        // A dry-stone wall (pirca) filling a parapet collider: courses of flat stones, two across in places,
        // capstones on top and grass in the joints.
        public static void Pirca(Decor.Batch batch, FloraMaterials m, Vector3 from, Vector3 to, float height, float thickness, int seed)
        {
            var random = new System.Random(seed);
            float R() => (float)random.NextDouble();
            Vector3 along = (to - from).normalized;
            float length = Vector3.Distance(from, to);
            Vector3 across = Vector3.Cross(Vector3.up, along);
            Quaternion facing = Quaternion.LookRotation(along, Vector3.up);
            int courses = Mathf.RoundToInt(height / .25f);
            float course = height / courses;
            for (int c = 0; c < courses; c++)
            {
                bool cap = c == courses - 1;
                float y = from.y + course * (c + .5f);
                float x = -(R() * .25f);
                while (x < length)
                {
                    float l = cap ? .45f + R() * .4f : .32f + R() * .38f;
                    float mid = Mathf.Clamp(x + l / 2, l / 2 - .05f, length - l / 2 + .05f);
                    bool pair = !cap && R() < .55f;
                    for (int k = 0; k < (pair ? 2 : 1); k++)
                    {
                        float depth = pair ? thickness * .55f : thickness * 1.02f;
                        float offset = pair ? (k == 0 ? -1 : 1) * thickness * .24f : 0;
                        Vector3 p = from + along * mid + across * offset + Vector3.up * (y - from.y) + across * (R() - .5f) * .03f;
                        var scale = new Vector3(depth, course * (cap ? 1.05f : 1.25f), l * 1.08f);
                        batch.Add(MeshKit.Rock(2200 + random.Next(10), .32f, 1, .15f), m.Rock, p,
                            facing * Quaternion.Euler((R() - .5f) * 6, (R() - .5f) * 8, (R() - .5f) * 8), scale, true, -1,
                            new Vector4(.15f, cap ? -.5f : -.75f, (R() - .5f) * .25f, (R() - .5f) * 40));
                    }
                    if (!cap && R() < .1f)
                        Grass(batch, m, from + along * mid + across * (R() < .5f ? -1 : 1) * thickness * .5f + Vector3.up * (y - from.y),
                            .3f + R() * .2f, R() * 360, random.Next(3));
                    x += l + .02f;
                }
            }
            // Tufts and a small agave growing on the wall top.
            for (int i = 0; i < Mathf.CeilToInt(length / 2.2f); i++)
                Grass(batch, m, from + along * (R() * length) + Vector3.up * (height - .02f), .35f + R() * .25f, R() * 360, random.Next(3));
        }

        // The ground, walls and life on one lookout. `side` is -1 for the west tower, +1 for the east one.
        public static void Lookout(Decor.Batch batch, FloraMaterials m, int side)
        {
            var random = new System.Random(2300 + side);
            float R() => (float)random.NextDouble();
            float x0 = side * Span, x1 = side * 11.5f, back = side * 11.8f;
            Pirca(batch, m, new Vector3(back, -.1f, -4.1f), new Vector3(back, -.1f, 4.1f), 1.4f, .62f, 2400 + side);
            for (int z = -1; z <= 1; z += 2)
                Pirca(batch, m, new Vector3(x1, -.1f, z * 3.8f), new Vector3(x0 + side * .1f, -.1f, z * 3.8f), 1.3f, .6f, 2410 + side * 3 + z);
            // Flat stones set in the ground, grass along the foot of the walls and a few on the open ground.
            for (int i = 0; i < 9; i++)
            {
                float size = .3f + R() * .55f;
                var p = new Vector3(side * (6.4f + R() * 4.8f), -size * .18f, (R() - .5f) * 6.4f);
                batch.Add(MeshKit.Rock(2500 + i, .3f, 1, .75f), m.Rock, p, Quaternion.Euler(0, R() * 360, 0), new Vector3(size * 1.4f, size * .45f, size), true, -1,
                    new Vector4(.1f, -.4f, (R() - .5f) * .2f, (R() - .5f) * 20));
            }
            for (int i = 0; i < 26; i++)
            {
                bool wall = i < 18;
                Vector3 p;
                if (wall)
                {
                    float t = R();
                    p = i % 3 == 0 ? new Vector3(side * 11.35f, 0, Mathf.Lerp(-3.3f, 3.3f, t)) : new Vector3(side * Mathf.Lerp(6, 11.3f, t), 0, (i % 2 == 0 ? 1 : -1) * 3.35f);
                }
                else
                    p = new Vector3(side * (6.3f + R() * 4.8f), 0, (R() - .5f) * 6);
                Grass(batch, m, p, wall ? .45f + R() * .35f : .25f + R() * .2f, R() * 360, random.Next(3));
            }
            Agave(batch, m, new Vector3(side * 11.05f, -.05f, -3.05f * side), .42f, R() * 360, side + 1);
            Agave(batch, m, new Vector3(side * 6.25f, -.05f, 3.1f * side), .32f, R() * 360, side + 2);
        }

        // Rarámuri crafts left by the wall: woven palm baskets (guares) with lids and a folded blanket on the wall.
        public static void Crafts(Decor.Batch batch, Material weave, Material weaveDark, Material[] blankets)
        {
            Mesh basket = MeshKit.Lathe("guare", MeshKit.SmoothProfile(new[]
            {
                new Vector2(0, 0), new Vector2(.01f, .42f), new Vector2(.35f, .5f), new Vector2(.75f, .44f), new Vector2(.95f, .36f), new Vector2(1, .38f)
            }), 20);
            Mesh lid = MeshKit.Lathe("guare-tapa", new[] { new Vector2(0, .41f), new Vector2(.08f, .41f), new Vector2(.12f, .3f), new Vector2(.14f, 0) }, 20);
            Mesh band = MeshKit.Cylinder(20, false);
            (Vector3 at, float size)[] baskets = { (new Vector3(10.95f, 0, 2.95f), .42f), (new Vector3(10.45f, 0, 3.05f), .32f), (new Vector3(10.92f, .56f, 2.93f), .26f) };
            foreach (var (at, size) in baskets)
            {
                batch.Add(basket, weave, at, Quaternion.Euler(0, at.x * 70, 0), new Vector3(size, size * 1.2f, size));
                batch.Add(band, weaveDark, at + Vector3.up * size * .62f, Quaternion.identity, new Vector3(size * .97f, size * .14f, size * .97f), false);
                batch.Add(lid, weave, at + Vector3.up * size * 1.13f, Quaternion.identity, new Vector3(size * 1.02f, size, size * 1.02f));
            }
            // A blanket folded over the west wall, and another rolled on the east wall.
            batch.Add(MeshKit.RoundedBox(new Vector3(.7f, .05f, 1.1f), .02f, 2), blankets[0], new Vector3(-11.8f, 1.33f, -1.6f), Quaternion.Euler(0, 0, 2), Vector3.one, false);
            batch.Add(MeshKit.RoundedBox(new Vector3(.05f, .55f, 1.1f), .02f, 2), blankets[0], new Vector3(-11.46f, 1.08f, -1.6f), Quaternion.Euler(0, 0, -4), Vector3.one, false);
            batch.Add(MeshKit.Capsule(.12f, .7f, 14, 4), blankets[1], new Vector3(11.8f, 1.45f, -2.2f), Quaternion.Euler(90, 0, 0), Vector3.one, false);
        }

        // A carved wooden sign on two posts at the west lookout.
        public static void Sign(Decor.Batch batch, Material post, string text, Vector3 at, float width)
        {
            var sign = TextureKit.Sign(text, Visuals.Hex("4E3220"), Visuals.Hex("EAD7B0"), false, 10);
            Material board = Visuals.Textured(sign.albedo, Color.white, .25f);
            float height = width / sign.aspect;
            batch.Add(MeshKit.RoundedBox(new Vector3(width, height, .07f), .02f, 2), board, at, Quaternion.Euler(0, 180, 0), Vector3.one);
            batch.Add(MeshKit.RoundedBox(new Vector3(width + .16f, height + .16f, .05f), .02f, 2), post, at + new Vector3(0, 0, .03f), Quaternion.Euler(0, 180, 0), Vector3.one);
            for (int k = -1; k <= 1; k += 2)
                batch.Add(MeshKit.RoundedBox(new Vector3(at.y + height / 2 + .3f, .12f, .12f), .015f, 1), post,
                    new Vector3(at.x + k * (width / 2 - .05f), (at.y + height / 2 + .3f) / 2 - .1f, at.z + .09f), Quaternion.Euler(0, 0, 90), Vector3.one);
        }

        // A slatted wooden crate face: frame boards, three slats with dark gaps, nails and a faded stencil stripe.
        public static Surface Crate(int seed) => Surfaces.Bake($"barranca-caja-{seed}", 512, .72f, (float u, float v, ref Texel t) =>
        {
            const float frame = .13f, gap = .045f;
            float edge = Mathf.Min(Mathf.Min(u, 1 - u), Mathf.Min(v, 1 - v));
            bool onFrame = edge < frame;
            bool vertical = onFrame && Mathf.Min(u, 1 - u) < Mathf.Min(v, 1 - v);
            float across = vertical ? Mathf.Min(u, 1 - u) / frame : onFrame ? Mathf.Min(v, 1 - v) / frame : 0;
            float inner = (v - frame) / (1 - 2 * frame);
            float slot = inner * 3;
            float local = slot - Mathf.Floor(slot);
            float slatEdge = Mathf.Min(local, 1 - local);
            bool hole = !onFrame && slatEdge < gap * 3 / 2;
            float grain = vertical ? Surfaces.Fbm(u, v, 20, 2, seed, 4) : Surfaces.Fbm(u, v, 2, 20, seed + (int)slot, 4);
            float rings = Mathf.Sin((grain * 10 + (vertical ? u : v) * 6) * Mathf.PI) * .5f + .5f;
            float boardEdge = onFrame ? Surfaces.Smooth(0, .2f, Mathf.Min(across, 1 - across)) : Surfaces.Smooth(0, .12f, slatEdge - gap * 1.5f);
            float weather = Surfaces.Fbm(u, v, 5, seed + 9, 4);
            var wood = Color.Lerp(new Color(.52f, .38f, .24f), new Color(.62f, .58f, .5f), Surfaces.Smooth(.4f, .75f, weather) * .7f);
            Color c = wood * (.74f + rings * .3f) * (.7f + boardEdge * .3f);
            float stripe = !onFrame && Mathf.Abs(u - .5f) < .2f && Mathf.Floor(slot) == 1 ? Surfaces.Smooth(.45f, .6f, Surfaces.Fbm(u, v, 30, seed + 4, 2)) : 0;
            c = Color.Lerp(c, new Color(.55f, .2f, .14f), stripe * .55f);
            float nu = onFrame ? 1 : Mathf.Min(Mathf.Abs(u - frame * .5f), Mathf.Abs(u - 1 + frame * .5f));
            float nv = Mathf.Abs(local - .5f) / 3;
            float nail = onFrame ? 0 : 1 - Surfaces.Smooth(.008f, .014f, Mathf.Sqrt(nu * nu + nv * nv));
            c = Color.Lerp(c, new Color(.22f, .21f, .2f), nail);
            if (hole)
                c = new Color(.07f, .055f, .045f);
            t.Color = c;
            t.Height = hole ? -.01f : boardEdge * .004f + grain * .001f + (onFrame ? .006f : 0) + nail * .0005f;
            t.Smoothness = hole ? .05f : .14f + rings * .06f;
        }, tile: false);

        // The teleférico: a jig-back aerial tramway from a station on the west rim down across the canyon to a
        // station on a ledge of the east wall, with two red cabins that pass each other halfway.
        public static void Teleferico(Transform parent, Material concrete, Material steel)
        {
            var batch = new Decor.Batch();
            Material red = Visuals.Paint(Visuals.Hex("B8362A"), .5f), white = Visuals.Paint(Visuals.Hex("E6E1D8"), .45f);
            Material glass = Visuals.Paint(Visuals.Hex("26303A"), .9f), roof = Visuals.Paint(Visuals.Hex("7E3828"), .3f);
            Material rope = Visuals.Paint(Visuals.Hex("3A3C3E"), .5f, .7f);
            // Upper station: concrete hall with a glass band and an overhanging roof, set back from the rim.
            Vector3 upper = RimPoint(70, -1, 9);
            Vector3 lower;
            {
                float[] zs = Columns();
                int best = 0;
                for (int c = 0; c < zs.Length; c++)
                    if (Mathf.Abs(zs[c] - 250) < Mathf.Abs(zs[best] - 250))
                        best = c;
                Vector3[] column = wallPoints[1][best];
                int row = 0;
                for (int r = 0; r < column.Length; r++)
                    if (Mathf.Abs(column[r].y + 53) < Mathf.Abs(column[row].y + 53))
                        row = r;
                lower = column[row] + new Vector3(-3, 0, 0);
            }
            Vector3 heading = lower - upper;
            heading.y = 0;
            Quaternion face = Quaternion.LookRotation(heading.normalized, Vector3.up);
            void Station(Vector3 at, float width, float depth, float height)
            {
                batch.Add(MeshKit.RoundedBox(new Vector3(width, height + 2, depth), .1f, 2), concrete, at + Vector3.up * (height / 2 - 1), face, Vector3.one);
                batch.Add(MeshKit.RoundedBox(new Vector3(width + .1f, 1.1f, depth + .1f), .05f, 1), glass, at + Vector3.up * (height - 1.1f), face, Vector3.one);
                batch.Add(MeshKit.RoundedBox(new Vector3(width + 1.6f, .35f, depth + 2.4f), .08f, 1), roof, at + Vector3.up * (height + .1f), face, Vector3.one);
                batch.Add(MeshKit.Torus(1.6f, .14f, 28, 6), steel, at + Vector3.up * (height - .4f) + face * Vector3.forward * (depth / 2 + .8f), Quaternion.identity, Vector3.one);
            }
            Station(upper, 10, 8, 4.2f);
            Station(lower, 8, 6.5f, 3.6f);
            Vector3 right = face * Vector3.right;
            Vector3 start = upper + Vector3.up * 3.8f + face * Vector3.forward * 4.6f, end = lower + Vector3.up * 3.2f - face * Vector3.forward * 3.8f;
            float sag = Vector3.Distance(start, end) * .055f;
            var tracks = new List<(Vector3 a, Vector3 b)>();
            for (int k = -1; k <= 1; k += 2)
            {
                Vector3 a = start + right * k * 1.6f, b = end + right * k * 1.6f;
                tracks.Add((a, b));
                batch.Add(MeshKit.Tube($"teleferico-cable{k}", MeshKit.Cable(a, b, sag, 40), .045f, 5), rope, Vector3.zero, Quaternion.identity, Vector3.one, false);
            }
            batch.Build(parent, "Teleférico");
            // Two cabins, counterweighted: one rides down while the other rides up.
            var cabins = new List<(Transform cabin, int track)>();
            for (int k = 0; k < 2; k++)
            {
                var cabin = new GameObject("Cabina del teleférico").transform;
                cabin.SetParent(parent, false);
                Visuals.Mesh("Carro", MeshKit.RoundedBox(new Vector3(.5f, .35f, 1.6f), .06f, 1), cabin, Vector3.zero, Quaternion.identity, Vector3.one, steel, false);
                Visuals.Mesh("Brazo", MeshKit.Cylinder(6), cabin, Vector3.down * 1.2f, Quaternion.identity, new Vector3(.1f, 2.4f, .1f), steel, false);
                Visuals.Mesh("Cabina", MeshKit.RoundedBox(new Vector3(2.3f, 2.1f, 2.9f), .22f, 2), cabin, Vector3.down * 3.5f, Quaternion.identity, Vector3.one, red, false);
                Visuals.Mesh("Ventanas", MeshKit.RoundedBox(new Vector3(2.36f, .8f, 2.96f), .12f, 2), cabin, Vector3.down * 3.1f, Quaternion.identity, Vector3.one, glass, false);
                Visuals.Mesh("Techo", MeshKit.RoundedBox(new Vector3(2.4f, .25f, 3), .1f, 1), cabin, Vector3.down * 2.38f, Quaternion.identity, Vector3.one, white, false);
                cabins.Add((cabin, k));
            }
            StageMotion.On(parent).Add(time =>
            {
                // 30 s each way with a 12 s stop at each station.
                float cycle = Mathf.Repeat(time + 20, 84) / 84;
                float leg = cycle < .5f ? cycle * 2 : 2 - cycle * 2;
                float travel = Mathf.SmoothStep(0, 1, Mathf.Clamp01((leg * 42 - 6) / 30));
                foreach (var (cabin, track) in cabins)
                {
                    float s = track == 0 ? travel : 1 - travel;
                    var (a, b) = tracks[track];
                    Vector3 p = MeshKit.Sag(a, b, sag, s);
                    Vector3 ahead = MeshKit.Sag(a, b, sag, Mathf.Min(1, s + .01f)) - MeshKit.Sag(a, b, sag, Mathf.Max(0, s - .01f));
                    ahead.y = 0;
                    cabin.localPosition = p;
                    cabin.localRotation = Quaternion.LookRotation(ahead.sqrMagnitude > 1e-6f ? ahead.normalized : Vector3.forward) *
                        Quaternion.Euler(Mathf.Sin(time * .9f + track) * 1.2f, 0, Mathf.Sin(time * .7f + track * 2) * 1.5f);
                }
            });
        }

        // ---------- Life ----------

        // Red-tailed hawks soaring in wide circles below the rim, banking as they turn.
        public static void Hawks(Transform parent, int count)
        {
            Material plumage = Visuals.Paint(Visuals.Hex("4A3426"), .15f);
            Material tail = Visuals.Paint(Visuals.Hex("A8502A"), .15f);
            var wing = new StrataKit.Builder();
            // Broad wings with fingered tips, seen from above; the body runs along +z.
            Vector2[] outline =
            {
                new(0, .16f), new(.16f, .12f), new(.42f, .1f), new(.6f, .06f), new(.68f, .0f), new(.7f, -.05f), new(.62f, -.08f),
                new(.42f, -.1f), new(.18f, -.12f), new(0, -.1f)
            };
            for (int side = -1; side <= 1; side += 2)
            {
                int start = wing.Count;
                foreach (Vector2 o in outline)
                    wing.Add(new Vector3(side * o.x, Mathf.Abs(o.x) * .12f, o.y), default, default, Vector3.up);
                for (int i = 1; i < outline.Length - 1; i++)
                    if (side > 0)
                        wing.Triangle(start, start + i, start + i + 1);
                    else
                        wing.Triangle(start, start + i + 1, start + i);
                int back = wing.Count;
                foreach (Vector2 o in outline)
                    wing.Add(new Vector3(side * o.x, Mathf.Abs(o.x) * .12f - .01f, o.y), default, default, Vector3.down);
                for (int i = 1; i < outline.Length - 1; i++)
                    if (side > 0)
                        wing.Triangle(back, back + i + 1, back + i);
                    else
                        wing.Triangle(back, back + i, back + i + 1);
            }
            Mesh wings = wing.Build("gavilan-alas", false);
            Mesh body = MeshKit.Capsule(.06f, .3f, 8, 3);
            Mesh fan = MeshKit.Lathe("gavilan-cola", new[] { new Vector2(0, .015f), new Vector2(.2f, .06f), new Vector2(.22f, 0) }, 10, .25f);
            var random = new System.Random(2600);
            var birds = new List<(Transform bird, Vector3 center, float radius, float speed, float phase, float height)>();
            for (int i = 0; i < count; i++)
            {
                var bird = new GameObject("Gavilán colirrojo").transform;
                bird.SetParent(parent, false);
                bird.localScale = Vector3.one * 1.5f;
                Visuals.Mesh("Alas", wings, bird, Vector3.zero, Quaternion.identity, Vector3.one, plumage, false);
                Visuals.Mesh("Cuerpo", body, bird, new Vector3(0, .02f, .02f), Quaternion.Euler(90, 0, 0), Vector3.one, plumage, false);
                Visuals.Mesh("Cola", fan, bird, new Vector3(0, .01f, -.22f), Quaternion.Euler(-90, 0, 0), Vector3.one, tail, false);
                var center = new Vector3((float)random.NextDouble() * 30 - 15, -12 - (float)random.NextDouble() * 22, 18 + (float)random.NextDouble() * 50);
                birds.Add((bird, center, 9 + (float)random.NextDouble() * 10, .16f + (float)random.NextDouble() * .1f, (float)random.NextDouble() * 6.28f,
                    (float)random.NextDouble() * 6));
            }
            StageMotion.On(parent).Add(t =>
            {
                foreach (var (bird, center, radius, speed, phase, height) in birds)
                {
                    float a = t * speed + phase;
                    float wobble = Mathf.Sin(t * .23f + phase) * .25f;
                    var p = center + new Vector3(Mathf.Cos(a) * radius * (1 + wobble), height + Mathf.Sin(a * .5f + phase) * 2.5f, Mathf.Sin(a) * radius);
                    var heading = new Vector3(-Mathf.Sin(a), 0, Mathf.Cos(a));
                    bird.localPosition = p;
                    bird.localRotation = Quaternion.LookRotation(heading) * Quaternion.Euler(0, 0, 22 + Mathf.Sin(t * .9f + phase) * 6);
                }
            });
        }
    }
}
