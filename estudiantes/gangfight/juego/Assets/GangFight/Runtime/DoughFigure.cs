using System;
using System.Collections.Generic;
using UnityEngine;

namespace GangFight
{
    // How a surface of the figure is lit: soft dough, matte cloth, polished leather, metal or a glossy eye.
    internal enum Finish { Skin, Cloth, Shiny, Metal, Eye }

    internal readonly struct Paint : IEquatable<Paint>
    {
        public readonly Color Color;
        public readonly Finish Finish;

        public Paint(Color color, Finish finish)
        {
            Color = color;
            Finish = finish;
        }

        public Paint(string hex, Finish finish = Finish.Cloth) : this(Visuals.Hex(hex), finish) { }

        public bool Equals(Paint other) => Color == other.Color && Finish == other.Finish;
        public override bool Equals(object obj) => obj is Paint other && Equals(other);
        public override int GetHashCode() => Color.GetHashCode() * 31 + (int)Finish;
        public override string ToString() => $"{ColorUtility.ToHtmlStringRGB(Color)}-{Finish}";
    }

    // The pieces of an outfit that ride on one part of the body, merged into one mesh per paint. The merged meshes are
    // cached per outfit, so rebuilding an arena only makes new renderers and materials.
    internal sealed class Kit
    {
        private static readonly Dictionary<string, Mesh> merged = new();
        private readonly Dictionary<Paint, List<MeshKit.Part>> parts = new();

        public void Add(Mesh mesh, Paint paint, Vector3 position, Quaternion rotation, Vector3 scale)
        {
            if (!parts.TryGetValue(paint, out List<MeshKit.Part> list))
                parts[paint] = list = new List<MeshKit.Part>();
            list.Add(new MeshKit.Part(mesh, Matrix4x4.TRS(position, rotation, scale)));
        }

        public void Add(Mesh mesh, Paint paint, Vector3 position, Vector3 scale) => Add(mesh, paint, position, Quaternion.identity, scale);
        public void Add(Mesh mesh, Paint paint) => Add(mesh, paint, Vector3.zero, Quaternion.identity, Vector3.one);

        public void Build(string key, Transform parent, Func<Paint, Material> material)
        {
            foreach (var pair in parts)
            {
                string id = $"{key}-{pair.Key}";
                if (!merged.TryGetValue(id, out Mesh mesh) || !mesh)
                    merged[id] = mesh = MeshKit.Combine(pair.Value, id);
                Visuals.Mesh(id, mesh, parent, Vector3.zero, Vector3.one, material(pair.Key));
            }
            parts.Clear();
        }
    }

    // A piece of clothing cut from the body's own shape, or a Sheet of cloth sewn around it (skirts, capes), in one paint.
    // It bends with the same bones.
    internal sealed class Garment
    {
        public string Name;
        public Paint Paint;
        public Func<Vector3, float> Shape;
        public Func<Clay.Solid> Sheet;
        public Vector3 Min, Max;
        public float Cell = .0135f;
        // How the bones move it; by default, like the body under it.
        public Func<Vector3, BoneWeight> Weights;
    }

    // Where an outfit hangs its rigid pieces. Head pieces are in the head body's space (see FighterKit.HeadCenter), hat
    // pieces around the hat pivot just above the brow line, body pieces in the fighter's standing space (they ride on the
    // trunk), and leg pieces along each bone: +Y from its upper joint, the outer side at local x = -sign.
    internal sealed class Dresser
    {
        public readonly Kit Head = new(), Hat = new(), Body = new();
        public readonly Kit[] Thigh = { new(), new() }, Shin = { new(), new() }, Foot = { new(), new() };
    }

    // Sewn meshes, shared by every figure in the same outfit. Shapes are carved on worker threads: Cut starts an outfit's
    // pieces early, and Mesh waits for one if it is not done yet.
    internal static class Wardrobe
    {
        private sealed class Cloth
        {
            public Clay.Solid Solid;
            public BoneWeight[] Weights;
        }

        private static readonly Dictionary<string, System.Threading.Tasks.Task<Cloth>> cutting = new();
        private static readonly Dictionary<string, Mesh> sewn = new();
        private static readonly Vector3 SkinMin = new(-.95f, -.01f, -.3f), SkinMax = new(.95f, 1.45f, .34f);

        // Joints blend several bones, and some quality levels would keep only the strongest one.
        static Wardrobe()
        {
            QualitySettings.skinWeights = SkinWeights.FourBones;
        }

        private static System.Threading.Tasks.Task<Cloth> Start(string key, Func<Cloth> cut)
        {
            lock (cutting)
            {
                if (!cutting.TryGetValue(key, out var task))
                    cutting[key] = task = System.Threading.Tasks.Task.Run(cut);
                return task;
            }
        }

        private static System.Threading.Tasks.Task<Cloth> Piece(Outfit outfit, Garment garment) => Start($"{outfit.Name}-{garment.Name}", () =>
        {
            Clay.Solid solid = garment.Sheet != null ? garment.Sheet() : Clay.Carve(garment.Shape, garment.Min, garment.Max, garment.Cell);
            return new Cloth { Solid = solid, Weights = Weigh(solid.Vertices, garment.Weights ?? DoughBody.Weigh) };
        });

        // The skin an outfit leaves showing: what lies well under the clothes is dropped, so it can never poke through them.
        private static System.Threading.Tasks.Task<Cloth> Skin(Outfit outfit) => Start($"{outfit.Name}-piel", () =>
        {
            Clay.Solid whole = Clay.Start("piel", DoughBody.Skin, SkinMin, SkinMax, .015f).Result;
            var hidden = new bool[whole.Vertices.Length];
            System.Threading.Tasks.Parallel.For(0, hidden.Length, i =>
            {
                foreach (Garment garment in outfit.Clothes)
                    if (garment.Shape != null && garment.Shape(whole.Vertices[i]) < -.004f)
                    {
                        hidden[i] = true;
                        break;
                    }
            });
            var triangles = new List<int>();
            for (int i = 0; i < whole.Triangles.Length; i += 3)
                if (!hidden[whole.Triangles[i]] || !hidden[whole.Triangles[i + 1]] || !hidden[whole.Triangles[i + 2]])
                    for (int c = 0; c < 3; c++)
                        triangles.Add(whole.Triangles[i + c]);
            return new Cloth
            {
                Solid = new Clay.Solid { Vertices = whole.Vertices, Normals = whole.Normals, Triangles = triangles.ToArray() },
                Weights = Weigh(whole.Vertices, DoughBody.Weigh)
            };
        });

        private static BoneWeight[] Weigh(Vector3[] vertices, Func<Vector3, BoneWeight> weigh)
        {
            var weights = new BoneWeight[vertices.Length];
            System.Threading.Tasks.Parallel.For(0, weights.Length, i => weights[i] = weigh(vertices[i]));
            return weights;
        }

        // Starts cutting everything an outfit needs.
        public static void Cut(Outfit outfit)
        {
            Skin(outfit);
            foreach (Garment garment in outfit.Clothes)
                Piece(outfit, garment);
            foreach (Garment garment in outfit.Crown)
                Clay.Start($"{outfit.Name}-{garment.Name}", garment.Shape, garment.Min, garment.Max, garment.Cell);
        }

        public static Mesh SkinMesh(Outfit outfit) => Sew($"{outfit.Name}-piel", () => Skin(outfit).Result);

        public static Mesh GarmentMesh(Outfit outfit, Garment garment) => Sew($"{outfit.Name}-{garment.Name}", () => Piece(outfit, garment).Result);

        // Hair and other shapes that ride rigidly on the head.
        public static Mesh HeadMesh(Outfit outfit, Garment garment) => Sew($"{outfit.Name}-{garment.Name}", () =>
            new Cloth { Solid = Clay.Start($"{outfit.Name}-{garment.Name}", garment.Shape, garment.Min, garment.Max, garment.Cell).Result });

        private static Mesh Sew(string key, Func<Cloth> cut)
        {
            if (sewn.TryGetValue(key, out Mesh mesh) && mesh)
                return mesh;
            Cloth cloth = cut();
            mesh = new Mesh { name = key };
            if (cloth.Solid.Vertices.Length > 65000)
                mesh.indexFormat = UnityEngine.Rendering.IndexFormat.UInt32;
            mesh.SetVertices(cloth.Solid.Vertices);
            mesh.SetNormals(cloth.Solid.Normals);
            mesh.SetTriangles(cloth.Solid.Triangles, 0);
            if (cloth.Weights != null)
            {
                mesh.boneWeights = cloth.Weights;
                mesh.bindposes = DoughBody.BindPoses;
            }
            mesh.RecalculateBounds();
            return sewn[key] = mesh;
        }
    }

    // The visible fighter: one soft body dressed in its outfit, bent by bones that follow the physical bodies. The trunk,
    // head, arms and legs follow the physics; elbows and knees are placed every frame between them, with a little lag so
    // the limbs feel like noodles. The same figure, posed still, makes the interface portraits.
    internal sealed class DoughFigure
    {
        // Fixed points of the rig, each in the space of the body that carries it. The wrist rides on the rigid physical arm,
        // and Axis runs down that arm from the shoulder joint toward the fist.
        internal sealed class Rig
        {
            public Vector3 TrunkRest;
            public readonly Vector3[] Wrist = new Vector3[2], Axis = new Vector3[2], Hip = new Vector3[2], Ankle = new Vector3[2];

            public static Rig For(bool brawl)
            {
                var rig = new Rig { TrunkRest = Fighter.TrunkRest };
                for (int side = 0; side < 2; side++)
                {
                    float sign = side == 0 ? -1 : 1;
                    Vector3 arm = Fighter.ArmRest(sign), leg = Fighter.LegRest(sign);
                    Vector3 fist = Fighter.FistPoint(sign, brawl);
                    Vector3 axis = (fist - Fighter.ShoulderPoint(sign, brawl)).normalized;
                    // The wrist sits a hand's length up the arm from the physical fist, so the mitten covers the fist.
                    rig.Wrist[side] = fist - axis * HandReach - arm;
                    rig.Axis[side] = axis;
                    rig.Hip[side] = DoughBody.Hip(sign) - leg;
                    rig.Ankle[side] = DoughBody.Ankle(sign) - leg;
                }
                return rig;
            }
        }

        // What the limbs are doing this frame.
        internal struct Stance
        {
            public bool Grounded, Limp;
            // Arms out to the physical fist: holding, reaching, punching or hanging.
            public bool ExtendLeft, ExtendRight, FistLeft, FistRight;
            // A new hit or a hard landing this frame squashes the dough.
            public float Squash;
        }

        private struct Flop
        {
            public Vector3 Offset, Speed, Last, LastVelocity;
            public bool Primed;
        }

        private const float HandReach = .085f;
        // At rest the hand hangs this far up the physical arm, at the hips, so the arms look shorter than their reach.
        // Holding, reaching, punching or hanging, it goes all the way to the physical fist: the arm stretches out.
        private const float Retract = .18f;
        private const float LegRestBend = 8;
        private readonly Rig rig;
        private readonly Transform trunk, head, limbs, body, standing, face, hat;
        private readonly Transform[] arms, legs;
        private readonly Transform[] bones = new Transform[(int)Bone.Count];
        private readonly float legHalf;
        private readonly float[] legBend = { LegRestBend, LegRestBend }, lastReach = new float[2], slack = { 1, 1 }, retract = { Retract, Retract };
        private readonly Flop[] elbows = new Flop[2], knees = new Flop[2], skirts = new Flop[2];
        private readonly Vector3[] shoves = new Vector3[2];
        private Vector3? lastNape;
        private Vector2 cape;
        private float flutter;
        private Flop headFlop;
        private Vector3 hatTilt, hatSpeed;
        private float squash, squashSpeed, breath;
        private readonly Renderer[] faces;
        private readonly Renderer glint;
        private Expression shown = (Expression)(-1);
        private readonly Dictionary<Paint, Material> materials = new();
        // The lobby's color and tone choices: paints swapped when their materials are made.
        private readonly Dictionary<Paint, Paint> recolor;
        private readonly List<Material> flashing = new();
        private readonly List<SkinnedMeshRenderer> skinned = new();
        private readonly List<Mesh> frozen = new();
        private float flashShown = -1;

        public Outfit Outfit { get; }

        public DoughFigure(Outfit outfit, Rig rig, Transform container, Transform trunk, Transform head, Transform[] arms, Transform[] legs,
            string label, Dictionary<Paint, Paint> recolor = null)
        {
            Outfit = outfit;
            this.recolor = recolor;
            this.rig = rig;
            this.trunk = trunk;
            this.head = head;
            this.arms = arms;
            this.legs = legs;
            breath = label.GetHashCode() % 7;
            legHalf = Vector3.Distance(DoughBody.Hip(1), DoughBody.Ankle(1)) / 2;
            Wardrobe.Cut(outfit);

            // The trunk's bone is the standing space itself, under a pivot that squashes it.
            body = new GameObject("Masa").transform;
            body.SetParent(trunk, false);
            standing = new GameObject("De pie").transform;
            standing.SetParent(body, false);
            standing.localPosition = -rig.TrunkRest;
            limbs = new GameObject($"Extremidades {label}").transform;
            limbs.SetParent(container, false);
            bones[(int)Bone.Trunk] = standing;
            for (int i = 1; i < bones.Length; i++)
            {
                bones[i] = new GameObject(((Bone)i).ToString()).transform;
                bones[i].SetParent(limbs, false);
            }
            Dress("Piel", Wardrobe.SkinMesh(outfit), outfit.Skin);
            foreach (Garment garment in outfit.Clothes)
                Dress(garment.Name, Wardrobe.GarmentMesh(outfit, garment), garment.Paint);

            // The head and its face. The hat rides on its own pivot so it can wobble.
            face = new GameObject("Cara").transform;
            face.SetParent(head, false);
            Add("Cabeza", MeshKit.Sphere(56, 36), face, outfit.Head, FighterKit.HeadCenter, FighterKit.HeadRadii * 2);
            foreach (Garment garment in outfit.Crown)
                Add(garment.Name, Wardrobe.HeadMesh(outfit, garment), face, garment.Paint);
            faces = new Renderer[Enum.GetValues(typeof(Expression)).Length];
            Material eyes = Material(outfit.Eyes);
            foreach (Expression expression in Enum.GetValues(typeof(Expression)))
            {
                Renderer renderer = Visuals.Mesh($"Gesto {expression}", Faces.Mesh(expression), face, Vector3.zero, Vector3.one, eyes, false);
                renderer.enabled = false;
                faces[(int)expression] = renderer;
            }
            // Painted light eyes (the calavera's) need no glint.
            if (outfit.Eyes.Color.grayscale < .5f)
                glint = Visuals.Mesh("Brillo", Faces.Shine, face, Vector3.zero, Vector3.one, Material(new Paint("FFFFFF", Finish.Eye)), false);
            hat = new GameObject("Sombrero").transform;
            hat.SetParent(face, false);
            hat.localPosition = Outfits.HatPivot;
            var brim = new GameObject("Ala").transform;
            brim.SetParent(hat, false);
            brim.localRotation = Quaternion.Euler(outfit.HatTilt);
            // Hats are drawn for a head .25 m wide at the brow.
            brim.localScale = Vector3.one * (FighterKit.HeadRadii.x / .25f);

            var dresser = new Dresser();
            outfit.Dress?.Invoke(dresser);
            Func<Paint, Material> paint = Material;
            dresser.Head.Build($"{outfit.Name}-cabeza", face, paint);
            dresser.Hat.Build($"{outfit.Name}-sombrero", brim, paint);
            dresser.Body.Build($"{outfit.Name}-cuerpo", standing, paint);
            for (int side = 0; side < 2; side++)
            {
                dresser.Thigh[side].Build($"{outfit.Name}-muslo{side}", bones[(int)Bone.ThighL + side], paint);
                dresser.Shin[side].Build($"{outfit.Name}-pierna{side}", bones[(int)Bone.ShinL + side], paint);
                dresser.Foot[side].Build($"{outfit.Name}-pie{side}", bones[(int)Bone.FootL + side], paint);
            }
            SetExpression(Expression.Normal);
            Animate(0, new Stance { Grounded = true });
        }

        private void Dress(string name, Mesh mesh, Paint paint)
        {
            var part = new GameObject(name);
            part.transform.SetParent(limbs, false);
            var renderer = part.AddComponent<SkinnedMeshRenderer>();
            renderer.sharedMesh = mesh;
            renderer.bones = bones;
            renderer.rootBone = standing;
            renderer.quality = SkinQuality.Bone4;
            renderer.localBounds = new Bounds(new Vector3(0, .9f, 0), new Vector3(3.4f, 3.4f, 3.4f));
            renderer.sharedMaterial = Material(paint);
            skinned.Add(renderer);
        }

        // Bakes the current pose into plain meshes, for photos taken before the bones have moved the skin on the GPU.
        public void Freeze()
        {
            foreach (SkinnedMeshRenderer renderer in skinned)
            {
                var baked = new Mesh();
                renderer.BakeMesh(baked, true);
                frozen.Add(baked);
                GameObject part = renderer.gameObject;
                Material material = renderer.sharedMaterial;
                UnityEngine.Object.DestroyImmediate(renderer);
                part.AddComponent<MeshFilter>().sharedMesh = baked;
                part.AddComponent<MeshRenderer>().sharedMaterial = material;
            }
            skinned.Clear();
        }

        private void Add(string name, Mesh mesh, Transform parent, Paint paint, Vector3? position = null, Vector3? scale = null) =>
            Visuals.Mesh(name, mesh, parent, position ?? Vector3.zero, scale ?? Vector3.one, Material(paint));

        // One material per paint and figure, so each fighter can flash on its own when hit.
        public Material Material(Paint paint)
        {
            if (recolor != null && recolor.TryGetValue(paint, out Paint swap))
                paint = swap;
            if (materials.TryGetValue(paint, out Material material))
                return material;
            Color c = paint.Color;
            switch (paint.Finish)
            {
                case Finish.Metal:
                    // Polished but not a mirror: it keeps its color in stages with nothing bright to reflect.
                    material = Visuals.Gummy(c, .74f, Color.Lerp(c, Color.white, .3f), .02f, .35f, .55f, .1f, sparkle: 1.4f);
                    break;
                case Finish.Eye:
                    material = Visuals.Paint(c, .9f, 0, true);
                    break;
                case Finish.Skin:
                    // Dough: a soft broad sheen and light that wraps a little past the shadow line in a warmer tone.
                    material = Visuals.Gummy(c, .34f, Color.Lerp(c, new Color(1, .45f, .32f), .4f), .1f, .42f, .16f, .03f, sparkle: 0);
                    break;
                case Finish.Shiny:
                    material = Visuals.Gummy(c, .62f, c, .04f, .4f, .22f, .02f, sparkle: .4f);
                    break;
                default:
                    // Cloth: matte, with a faint fuzz at the silhouette.
                    material = Visuals.Gummy(c, .18f, c * .9f, .03f, .42f, .26f, .02f, sparkle: 0);
                    break;
            }
            if (paint.Finish != Finish.Eye)
                flashing.Add(material);
            materials[paint] = material;
            return material;
        }

        public void SetExpression(Expression expression)
        {
            if (expression == shown)
                return;
            if ((int)shown >= 0)
                faces[(int)shown].enabled = false;
            faces[(int)expression].enabled = true;
            if (glint)
                glint.enabled = Faces.Open(expression);
            shown = expression;
        }

        // White flash over the dough and clothes when hit (0 to 1).
        public void SetFlash(float amount)
        {
            if (Mathf.Approximately(amount, flashShown))
                return;
            flashShown = amount;
            Color glow = new Color(1, .97f, .92f) * amount;
            foreach (Material material in flashing)
                material.SetColor("_EmissionColor", glow);
        }

        public void SetVisible(bool visible)
        {
            if (limbs.gameObject.activeSelf != visible)
                limbs.gameObject.SetActive(visible);
        }

        // Forget the springs after a teleport (round resets), so nothing wobbles across the arena.
        public void Settle()
        {
            for (int side = 0; side < 2; side++)
            {
                elbows[side] = default;
                knees[side] = default;
                skirts[side] = default;
            }
            lastNape = null;
            cape = default;
            headFlop = default;
            hatTilt = hatSpeed = Vector3.zero;
            squash = squashSpeed = 0;
        }

        public void Animate(float dt, Stance stance)
        {
            Quaternion torso = standing.rotation;
            Vector3 forward = torso * Vector3.forward;
            for (int side = 0; side < 2; side++)
            {
                float sign = side == 0 ? -1 : 1;
                // Arm: the root sits on the body and the wrist rides on the rigid physical arm. Two segments of fixed length
                // meet at an elbow that bends out and back as the hand comes closer, and straighten, stretching past their
                // length, as it goes away (a hand reaching out to the physical fist). Knocked out, the arms go a little slack.
                bool extend = side == 0 ? stance.ExtendLeft : stance.ExtendRight;
                retract[side] = Approach(retract[side], extend ? 0 : Retract, dt * 14);
                slack[side] = Approach(slack[side], stance.Limp ? 1.06f : 1, dt * 8);
                Vector3 shoulder = standing.TransformPoint(DoughBody.Shoulder(sign));
                Vector3 wrist = arms[side].TransformPoint(rig.Wrist[side] - rig.Axis[side] * retract[side]);
                float segment = DoughBody.ArmSegment * (dt > 0 ? slack[side] : 1);
                float bend = Mathf.Acos(Mathf.Clamp01(Vector3.Distance(shoulder, wrist) / (2 * segment))) * Mathf.Rad2Deg;
                Vector3 elbow = Bend(shoulder, wrist, bend, torso * new Vector3(sign * .5f, -.2f, -1));
                elbow += Wobble(ref elbows[side], elbow, dt, 150, 9, .065f, .55f);
                // Bones turn the shortest way from the resting arm, so the dough never twists.
                Vector3 upward = (elbow - shoulder).normalized, onward = (wrist - elbow).normalized;
                Quaternion resting = torso * DoughBody.ArmTurn(sign);
                Quaternion upperTurn = Quaternion.FromToRotation(torso * DoughBody.ArmAxis(sign), upward) * resting;
                Quaternion foreTurn = Quaternion.FromToRotation(upward, onward) * upperTurn;
                Set(Bone.ShoulderL + side, shoulder, Quaternion.Slerp(resting, upperTurn, .5f), 1);
                Set(Bone.UpperL + side, shoulder, upperTurn, Vector3.Distance(shoulder, elbow) / DoughBody.ArmSegment);
                Set(Bone.ForeL + side, elbow, foreTurn, Vector3.Distance(elbow, wrist) / DoughBody.ArmSegment);
                Transform hand = bones[(int)Bone.HandL + side];
                hand.SetPositionAndRotation(wrist, foreTurn);
                bool fist = side == 0 ? stance.FistLeft : stance.FistRight;
                Vector3 grip = fist ? new Vector3(1.12f, .86f, .92f) : Vector3.one;
                hand.localScale = dt > 0 ? Vector3.Lerp(hand.localScale, grip, 1 - Mathf.Exp(-dt * 18)) : grip;

                // Leg: the hip and ankle ride on the rigid physical leg; the knee bends forward, more while the foot swings
                // ahead (a step) or in the air (tucked).
                Transform leg = legs[side];
                Vector3 hip = leg.TransformPoint(rig.Hip[side]), ankle = leg.TransformPoint(rig.Ankle[side]);
                float reach = Vector3.Dot(ankle - hip, forward) / (legHalf * 2);
                float swing = dt > 0 ? (reach - lastReach[side]) / dt : 0;
                lastReach[side] = reach;
                float step = stance.Limp ? 16 : !stance.Grounded ? 28 : LegRestBend + Mathf.Clamp(swing * 16, 0, 24);
                legBend[side] = Approach(legBend[side], step, dt * 12);
                Vector3 knee = Bend(hip, ankle, legBend[side], leg.rotation * Vector3.forward);
                knee += Wobble(ref knees[side], knee, dt, 220, 12, .025f, .35f);
                Vector3 down = leg.rotation * (DoughBody.Ankle(sign) - DoughBody.Hip(sign)).normalized;
                Quaternion straight = leg.rotation * DoughBody.LegTurn(sign);
                Quaternion thighTurn = Quaternion.FromToRotation(down, knee - hip) * straight;
                Set(Bone.HipL + side, hip, Quaternion.Slerp(torso * DoughBody.LegTurn(sign), thighTurn, .5f), 1);
                Set(Bone.ThighL + side, hip, thighTurn, Vector3.Distance(hip, knee) / legHalf);
                Set(Bone.ShinL + side, knee, Quaternion.FromToRotation(down, ankle - knee) * straight, Vector3.Distance(knee, ankle) / legHalf);
                Set(Bone.FootL + side, ankle, leg.rotation, 1);
                shoves[side] = Vector3.Lerp(hip, ankle, DoughBody.SkirtAt);
            }
            Sway(dt, torso);
            Vector3 nape = standing.TransformPoint(DoughBody.CapePivot);
            Vector3 drag = dt > 0 && lastNape.HasValue ? Quaternion.Inverse(torso) * (nape - lastNape.Value) / dt : Vector3.zero;
            lastNape = nape;
            // Running lifts the cape behind, and falling throws it up.
            cape = dt > 0 ? Vector2.Lerp(cape, new Vector2(Mathf.Clamp(drag.z * 9 - drag.y * 5, -6, 70), Mathf.Clamp(-drag.x * 7, -30, 30)), 1 - Mathf.Exp(-dt * 6)) : Vector2.zero;
            flutter += dt * (3 + drag.magnitude * 1.6f);
            float wave = Mathf.Sin(flutter) * (1.2f + Mathf.Min(drag.magnitude, 8) * .7f);
            Set(Bone.Cape, nape, torso * Quaternion.Euler(Mathf.Max(0, cape.x + wave), 0, cape.y), 1);
            Jiggle(dt, stance);
        }

        // The legs push the skirt from inside. Each half answers to whichever leg is on its side right now, and only so far, so
        // the cloth never wraps around a leg when the body turns faster than the feet.
        private void Sway(float dt, Quaternion torso)
        {
            Quaternion inward = Quaternion.Inverse(torso);
            Vector3 origin = standing.position;
            Vector3 one = inward * (shoves[0] - origin), other = inward * (shoves[1] - origin);
            if (one.x > other.x)
                (one, other) = (other, one);
            for (int side = 0; side < 2; side++)
            {
                Vector3 rest = DoughBody.Rest(Bone.SkirtL + side).GetColumn(3), push = (side == 0 ? one : other) - rest;
                push = new Vector3(Mathf.Clamp(push.x, -.1f, .1f), Mathf.Clamp(push.y, -.04f, .2f), Mathf.Clamp(push.z, -.3f, .3f));
                Vector3 at = origin + torso * (rest + push);
                Set(Bone.SkirtL + side, at + Wobble(ref skirts[side], at, dt, 90, 7, .06f, .5f), torso, 1);
            }
        }

        private void Set(Bone bone, Vector3 position, Quaternion turn, float stretch)
        {
            Transform t = bones[(int)bone];
            t.SetPositionAndRotation(position, turn);
            t.localScale = new Vector3(1, stretch, 1);
        }

        // The dough squashes on hits and landings, breathes when idle, and the face and hat lag behind the head.
        private void Jiggle(float dt, Stance stance)
        {
            if (dt <= 0)
                return;
            squashSpeed -= stance.Squash;
            for (float left = dt; left > 0; left -= .01f)
            {
                float step = Mathf.Min(.01f, left);
                squashSpeed += (-210 * squash - 11 * squashSpeed) * step;
                squash += squashSpeed * step;
            }
            squash = Mathf.Clamp(squash, -.07f, .06f);
            breath += dt;
            float s = squash + (stance.Limp ? 0 : Mathf.Sin(breath * 2.4f) * .008f);
            body.localScale = new Vector3(1 - s * .5f, 1 + s, 1 - s * .5f);

            Vector3 lag = Wobble(ref headFlop, head.position, dt, 260, 10, .028f, .5f);
            face.localPosition = Quaternion.Inverse(head.rotation) * lag;
            // The hat answers to the same lag, more loosely: a softer spring chasing a bigger tilt.
            for (float left = dt; left > 0; left -= .01f)
            {
                float step = Mathf.Min(.01f, left);
                hatSpeed += ((-lag * 2.6f - hatTilt) * 150 - hatSpeed * 8) * step;
                hatTilt += hatSpeed * step;
            }
            hatTilt = Vector3.ClampMagnitude(hatTilt, .09f);
            Vector3 wobble = Quaternion.Inverse(face.rotation) * hatTilt;
            hat.localRotation = Quaternion.Euler(wobble.z * 120, 0, -wobble.x * 120);
        }

        private static float Approach(float value, float target, float rate) =>
            rate <= 0 ? value : Mathf.Lerp(value, target, 1 - Mathf.Exp(-rate));

        // The joint between two equal segments from a to c, bent by the given angle toward the hint.
        private static Vector3 Bend(Vector3 a, Vector3 c, float degrees, Vector3 hint)
        {
            Vector3 d = c - a;
            float length = d.magnitude;
            if (length < 1e-4f)
                return a;
            Vector3 along = d / length;
            Vector3 side = Vector3.ProjectOnPlane(hint, along);
            if (side.sqrMagnitude < 1e-6f)
                side = Vector3.ProjectOnPlane(Vector3.up, along);
            if (side.sqrMagnitude < 1e-6f)
                side = Vector3.ProjectOnPlane(Vector3.right, along);
            return a + d * .5f + side.normalized * (length * .5f * Mathf.Tan(degrees * Mathf.Deg2Rad));
        }

        // Lag of a point behind its own sudden changes of speed: a damped spring pushed the other way.
        private static Vector3 Wobble(ref Flop flop, Vector3 point, float dt, float stiffness, float damping, float limit, float gain)
        {
            if (dt <= 0)
                return flop.Offset;
            Vector3 velocity = flop.Primed ? (point - flop.Last) / dt : Vector3.zero;
            Vector3 kick = flop.Primed ? Vector3.ClampMagnitude(velocity - flop.LastVelocity, 5) : Vector3.zero;
            flop.Primed = true;
            flop.Last = point;
            flop.LastVelocity = velocity;
            Spring(ref flop.Offset, ref flop.Speed, -kick * gain, stiffness, damping, dt, limit);
            return flop.Offset;
        }

        // One damped spring step per axis, in small substeps so stiff springs stay stable.
        private static void Spring(ref Vector3 value, ref Vector3 speed, Vector3 push, float stiffness, float damping, float dt, float limit)
        {
            speed += push;
            for (float left = dt; left > 0; left -= .01f)
            {
                float step = Mathf.Min(.01f, left);
                speed += (-stiffness * value - damping * speed) * step;
                value += speed * step;
            }
            value = Vector3.ClampMagnitude(value, limit);
        }

        // Removes everything the figure made (the lobby's dressing room and the portrait studio build new ones).
        public void Destroy()
        {
            if (limbs)
                UnityEngine.Object.Destroy(limbs.gameObject);
            foreach (Material material in materials.Values)
                UnityEngine.Object.Destroy(material);
            foreach (Mesh mesh in frozen)
                UnityEngine.Object.Destroy(mesh);
            materials.Clear();
            flashing.Clear();
            frozen.Clear();
        }
    }

    // Faces: two button eyes that change shape with the fighter's mood, brows when angry and a small mouth now and then.
    // One mesh per expression in the head body's space, shared by every fighter.
    internal static class Faces
    {
        internal const float EyeAzimuth = 22, EyeElevation = -4;
        private const float Lift = .006f, Dome = .007f, Width = .047f, Height = .064f, Line = .013f;
        private static readonly Mesh[] meshes = new Mesh[Enum.GetValues(typeof(Expression)).Length];
        private static Mesh shine;

        // The eyes are open and round in these.
        public static bool Open(Expression expression) => expression is Expression.Normal or Expression.Angry or Expression.Scared;

        // A glint on each open eye.
        public static Mesh Shine => shine ? shine : shine = FighterKit.Decals("brillo", Lift + Dome + .0015f, .002f,
            (-EyeAzimuth + 3.2f, EyeElevation + 4.6f, FighterKit.Ellipse(.0125f, .016f), null), (EyeAzimuth + 3.2f, EyeElevation + 4.6f, FighterKit.Ellipse(.0125f, .016f), null));

        public static Mesh Mesh(Expression expression)
        {
            int index = (int)expression;
            if (meshes[index])
                return meshes[index];
            var parts = new List<(float, float, Func<Vector2, float>, Func<Vector2, float>)>();
            for (int side = -1; side <= 1; side += 2)
            {
                float azimuth = side * EyeAzimuth;
                switch (expression)
                {
                    case Expression.Normal:
                        parts.Add((azimuth, EyeElevation, FighterKit.Ellipse(Width, Height), null));
                        break;
                    case Expression.Blink:
                        parts.Add((azimuth, EyeElevation - 2.5f, FighterKit.Stroke(.04f, Line), null));
                        break;
                    case Expression.Angry:
                        parts.Add((azimuth, EyeElevation - 1.5f, FighterKit.Ellipse(Width, Height * .78f), null));
                        // Brows low at the nose.
                        parts.Add((azimuth - side * 1.5f, EyeElevation + 14, FighterKit.Stroke(.046f, Line, side * 22), null));
                        break;
                    case Expression.Hurt:
                    {
                        // Squeezed shut: chevrons pointing at the nose.
                        float away = side > 0 ? 0 : 180;
                        parts.Add((azimuth - side * 7, EyeElevation, FighterKit.Union(Arm(away + 32), Arm(away - 32)), null));
                        break;
                    }
                    case Expression.Knockout:
                        parts.Add((azimuth, EyeElevation, FighterKit.Union(FighterKit.Stroke(.046f, Line, 45), FighterKit.Stroke(.046f, Line, -45)), null));
                        break;
                    case Expression.Happy:
                        parts.Add((azimuth, EyeElevation + 3, FighterKit.Union(Arm(-150), Arm(-30)), null));
                        break;
                    case Expression.Scared:
                        parts.Add((azimuth, EyeElevation + 1, FighterKit.Ellipse(Width * 1.18f, Height * 1.12f), null));
                        break;
                }
            }
            switch (expression)
            {
                case Expression.Happy:
                {
                    // An open grin: the lower half of an ellipse whose middle sits just above the decal's center.
                    Func<Vector2, float> grin = FighterKit.Ellipse(.058f, .046f);
                    parts.Add((0, -29, p => Mathf.Max(grin(p - new Vector2(0, .016f)), p.y - .016f), null));
                    break;
                }
                case Expression.Scared:
                case Expression.Knockout:
                    parts.Add((0, -31, FighterKit.Ellipse(.023f, .03f), null));
                    break;
                case Expression.Hurt:
                case Expression.Angry:
                    parts.Add((0, -31, FighterKit.Stroke(.032f, Line * .9f), null));
                    break;
            }
            return meshes[index] = FighterKit.Decals($"gesto-{expression}", Lift, Dome, parts.ToArray());
        }

        // A stroke from the decal's center outward at an angle.
        private static Func<Vector2, float> Arm(float angle)
        {
            float r = angle * Mathf.Deg2Rad;
            return FighterKit.Stroke(.035f, Line, angle, new Vector2(Mathf.Cos(r), Mathf.Sin(r)) * .035f);
        }
    }
}
