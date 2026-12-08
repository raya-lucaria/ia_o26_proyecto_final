using System;

namespace GangFight
{
    internal sealed class DuelFallPenalty
    {
        internal const int WindowTicks = 200;
        internal const float Charge = -.25f;
        private int pressureTick = -1;
        private string pressure;

        internal readonly struct Verdict
        {
            internal readonly string Reason, Pressure;
            internal readonly int? Credit, Age;
            internal readonly float Hypothetical, Applied;

            internal Verdict(string reason, int? credit, string pressure, int? age, bool charge)
            {
                Reason = reason;
                Credit = credit;
                Pressure = pressure;
                Age = age;
                Hypothetical = reason == "eligible" ? Charge : 0;
                Applied = charge ? Hypothetical : 0;
            }

            internal string Fields =>
                $"\"fall_eligible\":{(Reason == "eligible" ? "true" : "false")}," +
                $"\"fall_reason\":\"{Reason}\",\"fall_credit\":{Credit?.ToString() ?? "null"}," +
                $"\"last_pressure\":\"{Pressure ?? "none"}\",\"pressure_age_ticks\":{Age?.ToString() ?? "null"}," +
                FormattableString.Invariant($"\"fall_charge_hypothetical\":{Hypothetical:R},\"fall_charge_applied\":{Applied:R}");
        }

        internal void Reset()
        {
            pressureTick = -1;
            pressure = null;
        }

        // All combat contacts use the tick at which the physics step will be resolved.
        internal void Record(int victim, int source, int resolvedTick, string kind)
        {
            if (victim != 0 || source is not (1 or -1))
                return;
            if (pressureTick == resolvedTick && pressure != "ambiguous_prop" && kind == "ambiguous_prop")
                return;
            pressureTick = resolvedTick;
            pressure = kind;
        }

        internal Verdict Classify(int tick, int fallen, int winner, bool timeout, int? credit,
            bool unconscious, bool held, bool charge)
        {
            int? age = pressureTick >= 0 ? tick - pressureTick : null;
            string reason = timeout ? "timeout" : fallen == 3 ? "double_fall" :
                fallen != 1 || winner != 1 ? "no_learner_loss" :
                credit == -2 ? "ambiguous_credit" : credit != -1 ? "rival_credit" :
                held ? "held" : unconscious ? "ko" :
                age is >= 0 and <= WindowTicks ? pressure == "ambiguous_prop" ? "ambiguous_pressure" : "pressure" :
                "eligible";
            return new Verdict(reason, credit, pressure, age, charge);
        }
    }
}
