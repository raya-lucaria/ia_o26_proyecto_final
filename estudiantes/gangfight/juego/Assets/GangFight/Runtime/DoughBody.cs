using System;
using Unity.Burst;
using UnityEngine;

namespace GangFight
{
    internal enum Bone
    {
        Trunk, ShoulderL, ShoulderR, UpperL, UpperR, ForeL, ForeR, HandL, HandR, HipL, HipR, ThighL, ThighR, ShinL, ShinR, FootL, FootR,
        // Loose cloth: skirts sway with the legs without turning with them, and capes swing from the shoulders.
        SkirtL, SkirtR, Cape, Count
    }

    // The body all eight fighters share: one soft piece of dough from the neck to the feet, in standing space (soles near
    // y = 0, facing +Z) with the arms held out a little below the horizontal. Clothes are cut from the same shape, and
    // everything follows the same bones.
    [BurstCompile]
    internal static class DoughBody
    {
        private const float Droop = 25;
        public static readonly float ArmSegment = .279f;
        private static readonly float cos = Mathf.Cos(Droop * Mathf.Deg2Rad), sin = Mathf.Sin(Droop * Mathf.Deg2Rad);

        public static Vector3 Shoulder(float sign) => new(sign * .17f, 1.235f, 0);
        public static Vector3 ArmAxis(float sign) => new(sign * cos, -sin, 0);
        public static Vector3 Hip(float sign) => Fighter.HipPoint(sign);
        // The top of the heel, where the leg meets the foot.
        public static Vector3 Ankle(float sign)
        {
            Vector3 boot = Fighter.BootPoint(sign);
            return new Vector3(boot.x, boot.y - Fighter.BootHalfHeight + .15f, boot.z - .04f);
        }

        // The joints on the fighter's right (mirror x for the left).
        private struct Joints
        {
            public Vector3 Shoulder, Axis, Elbow, Wrist, Hip, Knee, Ankle;
        }

        private static readonly Joints joints = new()
        {
            Shoulder = Shoulder(1), Axis = ArmAxis(1), Elbow = Shoulder(1) + ArmAxis(1) * ArmSegment, Wrist = Shoulder(1) + ArmAxis(1) * (ArmSegment * 2),
            Hip = new Vector3(.145f, .66f, 0), Knee = (Hip(1) + Ankle(1)) / 2, Ankle = Ankle(1)
        };

        // ---------- Shape ----------

        // Dressing the eight fighters measures this shape millions of times, so Burst compiles the measurements.

        // The trunk alone: hips, belly, chest and the neck the head sits on.
        public static float Trunk(Vector3 p) => MeasureTrunk(p);
        // One arm with its mitten, on the fighter's right.
        public static float Arm(Vector3 p) => MeasureArm(joints, p);

        // The whole skin. Each limb melts into the trunk but not into the other ones, so the thighs stay apart.
        public static float Skin(Vector3 p) => MeasureSkin(joints, p);

        [BurstCompile]
        private static float MeasureTrunk(in Vector3 p)
        {
            float belly = Clay.Egg(p, new Vector3(0, .85f, .005f), new Vector3(.272f, .245f, .238f));
            float chest = Clay.Egg(p, new Vector3(0, 1.1f, -.004f), new Vector3(.208f, .245f, .186f));
            float hips = Clay.Egg(p, new Vector3(0, .71f, -.004f), new Vector3(.25f, .165f, .214f));
            float d = Clay.Min(Clay.Min(belly, chest, .1f), hips, .1f);
            return Clay.Min(d, Clay.Roll(p, new Vector3(0, 1.2f, 0), new Vector3(0, 1.33f, 0), .11f, .1f), .06f);
        }

        [BurstCompile]
        private static float MeasureArm(in Joints at, in Vector3 p)
        {
            float d = Clay.Min(Clay.Roll(p, at.Shoulder, at.Elbow, .098f, .087f), Clay.Roll(p, at.Elbow, at.Wrist, .087f, .078f), .02f);
            // The palm: a flat paddle along the arm, wide front to back, with a stubby thumb in front.
            Vector3 q = p - (at.Wrist + at.Axis * .078f);
            var palm = new Vector3(Vector3.Dot(q, at.Axis), q.y * at.Axis.x - q.x * at.Axis.y, q.z);
            d = Clay.Min(d, Clay.Egg(palm, new Vector3(0, 0, 0), new Vector3(.112f, .064f, .092f)), .05f);
            return Clay.Min(d, Clay.Roll(p, at.Wrist + at.Axis * .035f + new Vector3(0, 0, .055f), at.Wrist + at.Axis * .088f + new Vector3(0, 0, .115f), .038f, .034f), .035f);
        }

        // One leg with its foot, on the fighter's right.
        private static float Leg(in Joints at, in Vector3 p)
        {
            float d = Clay.Min(Clay.Roll(p, at.Hip, at.Knee, .142f, .118f), Clay.Roll(p, at.Knee, at.Ankle, .118f, .098f), .02f);
            float foot = Clay.Egg(p, new Vector3(at.Ankle.x, .088f, at.Ankle.z + .062f), new Vector3(.112f, .092f, .165f));
            // Soles are flat.
            return Clay.Max(Clay.Min(d, foot, .06f), .02f - p.y, .04f);
        }

        [BurstCompile]
        private static float MeasureSkin(in Joints at, in Vector3 point)
        {
            var p = new Vector3(Mathf.Abs(point.x), point.y, point.z);
            float trunk = MeasureTrunk(p);
            return Mathf.Min(Clay.Min(trunk, MeasureArm(at, p), .1f), Clay.Min(trunk, Leg(at, p), .07f));
        }

        // How far along an arm a point is, from the shoulder; far below zero for points that belong to the trunk.
        public static float AlongArm(Vector3 p)
        {
            p.x = Mathf.Abs(p.x);
            return Arm(p) < Trunk(p) ? Vector3.Dot(p - joints.Shoulder, joints.Axis) : -1;
        }

        public static float WristAt => ArmSegment * 2;

        // ---------- Places on the surface ----------

        // Where a ray from outside meets the body grown by `thickness`, with the surface's normal.
        public static Vector3 Touch(Vector3 from, Vector3 toward, float thickness, out Vector3 normal)
        {
            Vector3 p = from, step = toward.normalized;
            for (int i = 0; i < 60; i++)
            {
                float d = Skin(p) - thickness;
                if (d < .0004f)
                    break;
                p += step * d;
            }
            const float h = .004f;
            normal = new Vector3(Skin(p + new Vector3(h, 0, 0)) - Skin(p - new Vector3(h, 0, 0)), Skin(p + new Vector3(0, h, 0)) - Skin(p - new Vector3(0, h, 0)),
                Skin(p + new Vector3(0, 0, h)) - Skin(p - new Vector3(0, 0, h))).normalized;
            return p;
        }

        // A point on the trunk at a height and a compass angle (0 = front, positive to the fighter's right).
        public static Vector3 OnTrunk(float angle, float height, float thickness, out Vector3 normal)
        {
            var outward = new Vector3(Mathf.Sin(angle * Mathf.Deg2Rad), 0, Mathf.Cos(angle * Mathf.Deg2Rad));
            return Touch(new Vector3(0, height, 0) + outward * .6f, -outward, thickness, out normal);
        }

        // How far the trunk reaches from its axis at a height, toward a compass angle (the limbs do not count).
        public static float Girth(float angle, float height)
        {
            var outward = new Vector3(Mathf.Sin(angle * Mathf.Deg2Rad), 0, Mathf.Cos(angle * Mathf.Deg2Rad));
            float inside = 0, outside = .6f;
            for (int i = 0; i < 14; i++)
            {
                float middle = (inside + outside) / 2;
                if (Trunk(outward * middle + Vector3.up * height) < 0)
                    inside = middle;
                else
                    outside = middle;
            }
            return inside;
        }

        // ---------- Bones ----------

        // How far down the leg the skirt is pushed from, and where capes hang.
        public const float SkirtAt = .84f;
        public static readonly Vector3 CapePivot = new(0, 1.2f, -.17f);

        // Each bone's place in the standing pose: limbs run along their own +Y, with +Z to the front.
        public static Matrix4x4 Rest(Bone bone)
        {
            if (bone == Bone.Trunk)
                return Matrix4x4.identity;
            if (bone == Bone.Cape)
                return Matrix4x4.Translate(CapePivot);
            float sign = ((int)bone & 1) == 1 ? -1 : 1;
            Vector3 arm = ArmAxis(sign), leg = (Ankle(sign) - Hip(sign)).normalized;
            Quaternion armTurn = ArmTurn(sign), legTurn = LegTurn(sign);
            return bone switch
            {
                Bone.ShoulderL or Bone.ShoulderR or Bone.UpperL or Bone.UpperR => Matrix4x4.TRS(Shoulder(sign), armTurn, Vector3.one),
                Bone.ForeL or Bone.ForeR => Matrix4x4.TRS(Shoulder(sign) + arm * ArmSegment, armTurn, Vector3.one),
                Bone.HandL or Bone.HandR => Matrix4x4.TRS(Shoulder(sign) + arm * (ArmSegment * 2), armTurn, Vector3.one),
                Bone.HipL or Bone.HipR or Bone.ThighL or Bone.ThighR => Matrix4x4.TRS(Hip(sign), legTurn, Vector3.one),
                Bone.ShinL or Bone.ShinR => Matrix4x4.TRS((Hip(sign) + Ankle(sign)) / 2, legTurn, Vector3.one),
                Bone.SkirtL or Bone.SkirtR => Matrix4x4.Translate(Vector3.Lerp(Hip(sign), Ankle(sign), SkirtAt)),
                _ => Matrix4x4.TRS(Ankle(sign), Quaternion.identity, Vector3.one)
            };
        }

        public static Quaternion ArmTurn(float sign) => Quaternion.LookRotation(Vector3.forward, ArmAxis(sign));

        public static Quaternion LegTurn(float sign)
        {
            Vector3 along = (Ankle(sign) - Hip(sign)).normalized;
            return Quaternion.LookRotation(Vector3.ProjectOnPlane(Vector3.forward, along), along);
        }

        private static Matrix4x4[] bindPoses;
        public static Matrix4x4[] BindPoses
        {
            get
            {
                if (bindPoses != null)
                    return bindPoses;
                bindPoses = new Matrix4x4[(int)Bone.Count];
                for (int i = 0; i < bindPoses.Length; i++)
                    bindPoses[i] = Rest((Bone)i).inverse;
                return bindPoses;
            }
        }

        // How much each bone moves a point. Joints blend through a half-turned bone (shoulder, hip), so the dough bends in a
        // curve instead of folding.
        public static BoneWeight Weigh(Vector3 p)
        {
            Span<float> w = stackalloc float[(int)Bone.Count];
            int side = p.x < 0 ? 0 : 1;
            var mirrored = new Vector3(Mathf.Abs(p.x), p.y, p.z);
            float along = Vector3.Dot(mirrored - joints.Shoulder, joints.Axis);
            // Only what is nearer the arm than the trunk follows it, with a soft border at the armpit.
            float arm = Clay.Smooth(-.05f, .15f, along) * Clay.Smooth(-.055f, .04f, Trunk(mirrored) - Arm(mirrored));
            if (arm > 0)
            {
                w[(int)Bone.Trunk] = (1 - arm) * (1 - arm);
                w[(int)Bone.ShoulderL + side] = 2 * arm * (1 - arm);
                float chain = arm * arm, bend = Clay.Smooth(ArmSegment - .055f, ArmSegment + .055f, along);
                float hand = Clay.Smooth(ArmSegment * 2 - .02f, ArmSegment * 2 + .05f, along);
                w[(int)Bone.UpperL + side] = chain * (1 - bend);
                w[(int)Bone.ForeL + side] = chain * bend * (1 - hand);
                w[(int)Bone.HandL + side] = chain * bend * hand;
            }
            else
            {
                float leg = 1 - Clay.Smooth(.5f, .8f, p.y), right = Clay.Smooth(-.03f, .03f, p.x);
                w[(int)Bone.Trunk] = (1 - leg) * (1 - leg);
                float chain = leg * leg, bend = 1 - Clay.Smooth(joints.Knee.y - .055f, joints.Knee.y + .055f, p.y), foot = 1 - Clay.Smooth(.12f, .2f, p.y);
                for (int s = 0; s < 2; s++)
                {
                    float share = s == 1 ? right : 1 - right;
                    w[(int)Bone.HipL + s] = 2 * leg * (1 - leg) * share;
                    w[(int)Bone.ThighL + s] = chain * (1 - bend) * share;
                    w[(int)Bone.ShinL + s] = chain * bend * (1 - foot) * share;
                    w[(int)Bone.FootL + s] = chain * bend * foot * share;
                }
            }
            return Strongest(w);
        }

        // A skirt hangs from the trunk and the legs push its lower half, so it swings instead of letting them through.
        public static BoneWeight WeighSkirt(Vector3 p, float waist, float hem)
        {
            Span<float> w = stackalloc float[(int)Bone.Count];
            float down = Mathf.Clamp01((waist - .06f - p.y) / (waist - .06f - hem)), follow = .86f * Mathf.Pow(down, 1.3f), right = Clay.Smooth(-.26f, .26f, p.x);
            w[(int)Bone.Trunk] = 1 - follow;
            w[(int)Bone.SkirtL] = follow * (1 - right);
            w[(int)Bone.SkirtR] = follow * right;
            return Strongest(w);
        }

        // Capes hang from the shoulders.
        public static BoneWeight WeighCape(Vector3 p)
        {
            Span<float> w = stackalloc float[(int)Bone.Count];
            float loose = Clay.Smooth(CapePivot.y - .04f, CapePivot.y - .5f, p.y);
            w[(int)Bone.Trunk] = 1 - loose;
            w[(int)Bone.Cape] = loose;
            return Strongest(w);
        }

        // The four strongest bones, adding up to one.
        private static BoneWeight Strongest(Span<float> w)
        {
            Span<int> best = stackalloc int[4];
            Span<float> value = stackalloc float[4];
            float total = 0;
            for (int n = 0; n < 4; n++)
            {
                int top = 0;
                for (int i = 1; i < w.Length; i++)
                    if (w[i] > w[top])
                        top = i;
                best[n] = top;
                value[n] = w[top];
                total += w[top];
                w[top] = 0;
            }
            return new BoneWeight
            {
                boneIndex0 = best[0], weight0 = value[0] / total, boneIndex1 = best[1], weight1 = value[1] / total,
                boneIndex2 = best[2], weight2 = value[2] / total, boneIndex3 = best[3], weight3 = value[3] / total
            };
        }
    }
}
