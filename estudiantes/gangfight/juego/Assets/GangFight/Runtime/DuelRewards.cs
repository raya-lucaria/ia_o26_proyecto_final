using System;
using UnityEngine;

namespace GangFight
{
    internal sealed class DuelRewards
    {
        internal const int RoundTicks = 2250;
        internal const int WindowTicks = 100;
        private const int StableSupportTicks = 5;
        private readonly Arena arena;
        private readonly RunOptions options;
        private readonly Action<string> output;
        private readonly Pending[] pending = new Pending[2];
        private readonly float[] previousPotential = new float[2];
        private int nextId;

        internal struct Pending
        {
            public int Id, Tick, Thrower, SupportedTicks;
            public int? LastSupportTick;
            public bool WasKo;
        }

        internal DuelRewards(Arena arena, RunOptions options, Action<string> output)
        {
            this.arena = arena;
            this.options = options;
            this.output = output;
        }

        internal float TimeoutReward => options.DuelProfile == DuelRewardProfile.Control ? 0 : options.DuelTimeoutPenalty;

        internal void Reset()
        {
            Array.Clear(pending, 0, pending.Length);
            Array.Clear(previousPotential, 0, previousPotential.Length);
            nextId = 0;
        }

        internal void Throw(Fighter thrower, Fighter victim, Vector3 impulse)
        {
            Invalidate(victim.Slot, "replaced");
            var launch = new Pending
            {
                Id = ++nextId,
                Tick = arena.Tick,
                Thrower = thrower.Slot,
                WasKo = victim.KoTime > 0
            };
            pending[victim.Slot] = launch;
            Emit("fighter_throw", thrower.Slot, victim.Slot, FormattableString.Invariant(
                $"\"throw_id\":{launch.Id},\"was_ko\":{(launch.WasKo ? "true" : "false")},\"impulse_vector\":[{impulse.x:R},{impulse.y:R},{impulse.z:R}]"));
        }

        internal void Invalidate(int victim, string reason)
        {
            Pending launch = pending[victim];
            if (launch.Id == 0)
                return;
            Emit("fighter_throw_closed", launch.Thrower, victim, $"\"throw_id\":{launch.Id},\"reason\":\"{reason}\"");
            pending[victim] = default;
        }

        internal bool IsPending(int victim) => pending[victim].Id != 0;

        internal void Support(int victim, Collision collision)
        {
            ref Pending launch = ref pending[victim];
            int tick = arena.Tick;
            if (launch.Id == 0 || tick <= launch.Tick || launch.LastSupportTick == tick ||
                collision.collider.gameObject.layer != Arena.FloorLayer)
                return;
            Rigidbody surface = collision.rigidbody;
            MovingPlatform moving = surface ? surface.GetComponent<MovingPlatform>() : null;
            for (int i = 0; i < collision.contactCount; i++)
            {
                ContactPoint contact = collision.GetContact(i);
                if (contact.normal.y < .5f)
                    continue;
                Rigidbody body = contact.thisCollider.attachedRigidbody;
                Vector3 surfaceVelocity = moving ? moving.PointVelocity(contact.point) :
                    surface ? surface.GetPointVelocity(contact.point) : Vector3.zero;
                if (!body || (body.GetPointVelocity(contact.point) - surfaceVelocity).sqrMagnitude > .25f)
                    continue;
                launch.SupportedTicks = launch.LastSupportTick == tick - 1 ? launch.SupportedTicks + 1 : 1;
                launch.LastSupportTick = tick;
                if (launch.SupportedTicks >= StableSupportTicks)
                    Invalidate(victim, "stable_support");
                return;
            }
        }

        internal void Expire()
        {
            for (int victim = 0; victim < pending.Length; victim++)
                if (pending[victim].Id != 0 && arena.Tick - pending[victim].Tick > WindowTicks)
                    Invalidate(victim, "expired");
        }

        internal float Shape(int slot, bool terminal)
        {
            if (options.DuelProfile is not (DuelRewardProfile.Lanzamiento or DuelRewardProfile.Completa))
                return 0;
            Pending launch = pending[1 - slot];
            float next = terminal || launch.Id == 0 ? 0 : launch.WasKo ? options.KoPotential : options.ActivePotential;
            float reward = Difference(previousPotential[slot], next, options.DuelGamma);
            previousPotential[slot] = next;
            if (reward != 0)
                Emit("duel_potential", slot, 1 - slot, FormattableString.Invariant($"\"reward\":{reward:R}"));
            return reward;
        }

        internal static float Difference(float previous, float next, float gamma) => gamma * next - previous;

        internal float Convert(int winner, Fighter victim)
        {
            Pending launch = pending[victim.Slot];
            if (launch.Id == 0 || launch.Thrower != winner ||
                victim.EjectionCredit(arena.Tick, launch.Thrower, launch.Tick) != winner)
                return 0;
            float bonus = options.DuelProfile == DuelRewardProfile.Completa
                ? launch.WasKo ? options.KoConversion : options.ActiveConversion : 0;
            Emit("fighter_throw_conversion", winner, victim.Slot, FormattableString.Invariant(
                $"\"throw_id\":{launch.Id},\"was_ko\":{(launch.WasKo ? "true" : "false")},\"reward\":{bonus:R}"));
            Invalidate(victim.Slot, "conversion");
            return bonus;
        }

        internal void RecordAmbiguousImpact(int victim, Collision collision) =>
            Emit("ambiguous_fall_pressure", victim, -1, FormattableString.Invariant(
                $"\"impulse\":{collision.impulse.magnitude:R},\"relative_speed\":{collision.relativeVelocity.magnitude:R}"));

        internal void RoundProgress(int side, string rival, int decisions) =>
            Emit("duel_partial", -1, -1,
                $"\"map\":\"{options.Stage}\",\"rival\":\"{rival}\",\"side\":{side},\"decisions\":{decisions}");

        internal void RoundFinished(int winner, bool timeout, int fallen, int side, string rival, int decisions, DuelFallPenalty.Verdict? verdict = null)
        {
            float terminal = timeout ? TimeoutReward : winner == 0 ? 1 : winner == 1 ? -1 : 0;
            string fall = verdict.HasValue ? "," + verdict.Value.Fields : "";
            Emit("duel_round", winner, -1, FormattableString.Invariant(
                $"\"map\":\"{options.Stage}\",\"rival\":\"{rival}\",\"side\":{side},\"decisions\":{decisions},\"fallen\":{fallen},\"timeout\":{(timeout ? "true" : "false")},\"terminal_reward\":{terminal:R}{fall}"));
            CloseRound("round_end");
        }

        internal void CloseRound(string reason)
        {
            for (int victim = 0; victim < pending.Length; victim++)
                Invalidate(victim, reason);
        }

        private void Emit(string type, int slot, int other, string details)
        {
            output?.Invoke($"{{\"type\":\"{type}\",\"arena\":{arena.ArenaIndex},\"round\":{arena.Round}," +
                $"\"tick\":{arena.Tick},\"elapsed_ticks\":{arena.ElapsedTicks},\"slot\":{slot},\"other\":{other},{details}}}");
        }
    }
}
