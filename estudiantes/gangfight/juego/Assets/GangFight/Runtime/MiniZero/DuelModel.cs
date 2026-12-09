using System;

namespace GangFight.MiniZero
{
    // Deliberately approximate planar model, never a PhysX snapshot.
    public struct DuelUnit
    {
        public float X, Z, VX, VZ, Stagger, Ko, Air;
        public bool Grip;
    }

    public struct DuelState
    {
        public const int ActionCount = 16;
        public const int FeatureCount = 24;
        public const int MacroDecisions = 5; // 5 x .04 s = .20 s
        public const float Seconds = .20f;
        public DuelUnit A, B;
        public float HalfSize;
        public int Step, Limit;
        public bool Terminal;
        public float Result; // slot 0: +1 win, -1 loss, 0 draw/timeout
        public DuelUnit Unit(int slot) => slot == 0 ? A : B;

        public static DuelState Initial(int seed, int seat = 0)
        {
            var random = new Random(seed);
            double angle = random.NextDouble() * Math.PI * 2;
            float x = (float)Math.Cos(angle) * 1.85f, z = (float)Math.Sin(angle) * 1.85f;
            if (seat == 1) { x = -x; z = -z; }
            return new DuelState { A = new DuelUnit { X = x, Z = z },
                B = new DuelUnit { X = -x, Z = -z }, HalfSize = 5f * (float)Math.Sqrt(1.5), Limit = 150 };
        }

        public float[] Features(int slot)
        {
            DuelUnit own = Unit(slot), other = Unit(1 - slot);
            var f = new float[FeatureCount];
            WriteUnit(f, 0, own, HalfSize); WriteUnit(f, 8, other, HalfSize);
            f[16] = (other.X - own.X) / (2 * HalfSize);
            f[17] = (other.Z - own.Z) / (2 * HalfSize);
            f[18] = (HalfSize - Math.Abs(own.X)) / HalfSize;
            f[19] = (HalfSize - Math.Abs(own.Z)) / HalfSize;
            f[20] = (HalfSize - Math.Abs(other.X)) / HalfSize;
            f[21] = (HalfSize - Math.Abs(other.Z)) / HalfSize;
            f[22] = HalfSize / 8; f[23] = Math.Min(1f, (float)Step / Math.Max(1, Limit));
            for (int i = 0; i < f.Length; i++) f[i] = Math.Max(-1, Math.Min(1, f[i]));
            return f;
        }

        private static void WriteUnit(float[] f, int start, DuelUnit u, float size)
        {
            f[start] = u.X / size; f[start + 1] = u.Z / size;
            f[start + 2] = u.VX / 8; f[start + 3] = u.VZ / 8;
            f[start + 4] = u.Stagger; f[start + 5] = u.Ko / 2;
            f[start + 6] = u.Grip ? 1 : 0; f[start + 7] = u.Air;
        }

        // 0 idle, 1..8 compass, 9 jump, 10 punch, 11 kick, 12 grab,
        // 13 carry outwards, 14 retreat, 15 turn and release.
        public static FighterCommand Command(int action, DuelUnit own, DuelUnit other, int phase)
        {
            if (action < 0 || action >= ActionCount) throw new ArgumentOutOfRangeException(nameof(action));
            int x = Axis(other.X - own.X), z = Axis(other.Z - own.Z);
            FighterButtons buttons = 0;
            if (action == 0) x = z = 0;
            else if (action <= 8)
            {
                int[] xs = { 0, 0, 1, 1, 1, 0, -1, -1, -1 };
                int[] zs = { 0, 1, 1, 0, -1, -1, -1, 0, 1 };
                x = xs[action]; z = zs[action];
            }
            else if (action == 9) buttons = phase == 0 ? FighterButtons.Jump : 0;
            else if (action == 10) buttons = phase == 0 ? FighterButtons.LeftGrip : 0;
            else if (action == 11) buttons = phase == 0 ? FighterButtons.Kick : 0;
            else if (action == 12) buttons = FighterButtons.LeftGrip | FighterButtons.RightGrip;
            else if (action == 13)
            {
                x = Axis(own.X); z = Axis(own.Z);
                buttons = FighterButtons.LeftGrip | FighterButtons.RightGrip;
            }
            else if (action == 14) { x = -x; z = -z; }
            else if (action == 15)
            {
                int before = x; x = z; z = -before;
                buttons = phase < 2 ? FighterButtons.LeftGrip | FighterButtons.RightGrip : 0;
            }
            return new FighterCommand(x, z, buttons);
        }

        private static int Axis(float value) => Math.Abs(value) > .20f ? Math.Sign(value) : 0;

        public DuelState Next(int first, int second)
        {
            if (Terminal) return this;
            DuelState next = this;
            DuelUnit a = A, b = B;
            // Both actions are committed against the SAME pre-action state.
            Move(ref a, first, B); Move(ref b, second, A);
            float dx = b.X - a.X, dz = b.Z - a.Z;
            float distance = (float)Math.Sqrt(dx * dx + dz * dz);
            bool hitA = B.Ko <= 0 && IsAttack(second) && distance < 1.4f;
            bool hitB = A.Ko <= 0 && IsAttack(first) && distance < 1.4f;
            if (hitA) Hit(ref a, b, second);
            if (hitB) Hit(ref b, a, first);
            a.Grip = A.Ko <= 0 && (first == 12 || first == 13) && distance < 1.3f;
            b.Grip = B.Ko <= 0 && (second == 12 || second == 13) && distance < 1.3f;
            if (A.Grip && first == 13) { b.VX += a.VX * .35f; b.VZ += a.VZ * .35f; }
            if (B.Grip && second == 13) { a.VX += b.VX * .35f; a.VZ += b.VZ * .35f; }
            if (A.Grip && first == 15) Throw(ref b, a);
            if (B.Grip && second == 15) Throw(ref a, b);
            a.X += a.VX * Seconds; a.Z += a.VZ * Seconds;
            b.X += b.VX * Seconds; b.Z += b.VZ * Seconds;
            next.A = a; next.B = b; next.Step++;
            bool outA = Outside(a), outB = Outside(b);
            next.Terminal = outA || outB || next.Step >= Limit;
            next.Result = outA == outB ? 0 : outA ? -1 : 1;
            return next;
        }

        private bool Outside(DuelUnit u) => Math.Max(Math.Abs(u.X), Math.Abs(u.Z)) > HalfSize + .25f;
        private static bool IsAttack(int action) => action == 10 || action == 11;
        private static void Move(ref DuelUnit u, int action, DuelUnit target)
        {
            u.Ko = Math.Max(0, u.Ko - Seconds); u.Air = Math.Max(0, u.Air - Seconds);
            var c = Command(action, u, target, 0);
            float length = (float)Math.Sqrt(c.X * c.X + c.Z * c.Z);
            float speed = u.Grip ? 3.4f : 5.2f;
            if (u.Ko > 0) { u.VX *= .7f; u.VZ *= .7f; u.Grip = false; return; }
            float vx = length > 0 ? c.X / length * speed : 0;
            float vz = length > 0 ? c.Z / length * speed : 0;
            u.VX += (vx - u.VX) * .65f; u.VZ += (vz - u.VZ) * .65f;
            if (action == 9 && u.Air == 0) u.Air = .6f;
            u.Stagger = Math.Max(0, u.Stagger - .015f);
        }
        private static void Hit(ref DuelUnit target, DuelUnit source, int action)
        {
            float dx = target.X - source.X, dz = target.Z - source.Z;
            float length = Math.Max(.1f, (float)Math.Sqrt(dx * dx + dz * dz));
            float power = action == 11 ? 2.1f : 1.5f;
            target.VX += dx / length * power; target.VZ += dz / length * power;
            target.Stagger += action == 11 ? .45f : .30f;
            if (target.Stagger >= 1 && target.Ko <= 0) { target.Ko = 2; target.Stagger = 0; target.Grip = false; }
        }
        private static void Throw(ref DuelUnit target, DuelUnit source)
        {
            float dx = target.X - source.X, dz = target.Z - source.Z;
            target.VX += dz * 3; target.VZ -= dx * 3;
        }

        // Diagnostic collector only: allow knockdown recovery and return from edges.
        public static int RecoveryCollectionAction(DuelState state, int tick)
        {
            if(state.A.Ko>0)return 0;
            if(Math.Max(Math.Abs(state.A.X),Math.Abs(state.A.Z))>state.HalfSize-1.5f)
            {
                int x=-Axis(state.A.X),z=-Axis(state.A.Z);
                for(int a=1;a<=8;a++){var command=Command(a,state.A,state.B,0);if(command.X==x && command.Z==z)return a;}
            }
            int phase=tick/10%6;
            return phase<2?14:phase==2?9:phase==3?10:phase==4?12:15;
        }

        public static int Heuristic(DuelState state, int slot, bool edge)
        {
            DuelUnit own = state.Unit(slot), other = state.Unit(1 - slot);
            if (edge && Math.Max(Math.Abs(own.X), Math.Abs(own.Z)) > state.HalfSize - 1)
            {
                int x = -Math.Sign(own.X), z = -Math.Sign(own.Z);
                for (int a = 1; a <= 8; a++) { var c = Command(a, own, other, 0); if (c.X == x && c.Z == z) return a; }
            }
            if (edge && own.Grip) return 13;
            float distance = (float)Math.Sqrt((own.X - other.X) * (own.X - other.X) + (own.Z - other.Z) * (own.Z - other.Z));
            return edge && distance < 1.3f ? 12 : 11;
        }
    }
}
