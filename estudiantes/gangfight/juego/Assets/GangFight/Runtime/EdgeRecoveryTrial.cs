using System;
using UnityEngine;

namespace GangFight
{
    internal sealed class EdgeRecoveryTrial
    {
        internal const int LimitTicks = 250;
        private const int StableTicks = 25;
        private readonly Arena arena;
        private readonly RunOptions options;
        private readonly Action<string> output;
        private int side, contactTick = -1, supportTicks;
        private bool invalid;
        internal bool Finished { get; private set; }

        internal EdgeRecoveryTrial(Arena arena, RunOptions options, Action<string> output)
        {
            this.arena = arena;
            this.options = options;
            this.output = output;
        }

        internal void Reset(int seat)
        {
            side = seat == 0 ? 1 : -1;
            Finished = invalid = false;
            supportTicks = 0;
            contactTick = -1;
            var random = new System.Random(options.Seed);
            float depth = (float)random.NextDouble() * 2f - 1f;
            Fighter learner = arena.Get(0);
            learner.Reset(arena.Center + new Vector3(side * (arena.HalfSize - options.EdgeInset), 0, side * depth),
                Vector3.left * side);
            learner.ChangeVelocity(Vector3.right * (side * options.EdgeSpeed));
            arena.Get(1).Reset(arena.Center + Vector3.left * (side * 2.4f), Vector3.right * side);
        }

        internal void ApplyImpulse()
        {
            if (options.EdgeRecovery == "impulse" && arena.ElapsedTicks == options.EdgeImpulseTick)
                arena.Get(0).ChangeVelocity(Vector3.right * (side * options.EdgeImpulse));
        }

        internal FighterCommand Reference() => new FighterCommand(-side, 0,
            FighterButtons.RaiseArms | FighterButtons.LeftGrip | FighterButtons.RightGrip);

        internal void Contact(Collision collision)
        {
            if (collision.collider.gameObject.layer != Arena.FloorLayer)
                return;
            for (int i = 0; i < collision.contactCount; i++)
                if (collision.GetContact(i).normal.y >= .5f)
                {
                    contactTick = arena.Tick + 1;
                    return;
                }
        }

        internal void Resolve()
        {
            int ticks = arena.ElapsedTicks;
            Fighter learner = arena.Get(0);
            Vector3 p = learner.Position - arena.Center;
            bool inward = Mathf.Max(Mathf.Abs(p.x), Mathf.Abs(p.z)) <= arena.HalfSize - .75f;
            bool supported = contactTick == arena.Tick && learner.Grounded && Mathf.Abs(learner.Velocity.y) <= .5f;
            supportTicks = inward && supported ? supportTicks + 1 : 0;
            invalid |= !float.IsFinite(p.sqrMagnitude) || (arena.Finished && !learner.Eliminated);
            string result = invalid ? "invalid" : learner.Eliminated ? "fall" :
                supportTicks >= StableTicks ? "recovered" : ticks < LimitTicks ? null :
                learner.Hanging ? "hanging" : !learner.Grounded ? "airborne" : "not_recovered";
            if (result == null)
                return;
            Finished = true;
            output?.Invoke(FormattableString.Invariant(
                $@"{{""type"":""edge_recovery"",""seed"":{options.Seed},""side"":{options.SeatOffset},""condition"":""{options.EdgeRecovery}"",""ticks"":{ticks},""result"":""{result}"",""position"":[{p.x:R},{p.y:R},{p.z:R}]}}"));
        }
    }
}
