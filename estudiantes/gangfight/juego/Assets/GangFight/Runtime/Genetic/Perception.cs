using System;

namespace GangFight.Genetic
{
    /// <summary>Lo que ve el bot genético en una decisión. Metros y ejes X/Z del mundo, sin tipos de Unity.</summary>
    public struct Perception
    {
        public bool HasTarget;
        public float ToRivalX, ToRivalZ;
        public float SelfFromCenterX, SelfFromCenterZ, RivalFromCenterX, RivalFromCenterZ, HalfSize;
        public bool Grounded, SelfKo, LeftGrip, RightGrip, Lifting;
        public bool CanJump, CanKick, CanHeadbutt, CanPunchLeft, CanPunchRight;
        public bool RivalKo, RivalAirborne, RivalHoldsMe;

        public float Distance => MathF.Sqrt(ToRivalX * ToRivalX + ToRivalZ * ToRivalZ);
        public float SelfEdgeDistance => HalfSize - MathF.Max(MathF.Abs(SelfFromCenterX), MathF.Abs(SelfFromCenterZ));
        public float RivalCenterDistance =>
            MathF.Sqrt(RivalFromCenterX * RivalFromCenterX + RivalFromCenterZ * RivalFromCenterZ);
        public bool Gripping => LeftGrip || RightGrip;
    }
}
