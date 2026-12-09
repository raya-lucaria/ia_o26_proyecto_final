using System;
using System.Linq;

namespace GangFight.Genetic
{
    /// <summary>Convierte percepción + genoma en un comando por decisión: maniobras primero, después las reglas base.</summary>
    public sealed class GeneticController
    {
        private const float AxisThreshold = .38f, Diagonal = .70710678f;
        private const int NeverRelease = 60;
        private readonly Genome genome;
        private readonly int[] priorityOrder;
        private readonly int[] lastEnd = new int[Genome.ManeuverSlots];
        private Random rng;
        private int step, stepDecisions, gripStart = -1;

        public int[] ManeuverStarts { get; } = new int[Genome.ManeuverSlots];
        /// <summary>Si al cargar a un rival cede el control a la rutina de lanzar de la CPU difícil.</summary>
        public bool CpuToss => genome.CpuToss;
        public int ActiveManeuver { get; private set; } = -1;

        public GeneticController(Genome genome, int seed)
        {
            this.genome = genome;
            priorityOrder = Enumerable.Range(0, genome.Maneuvers.Length)
                .OrderByDescending(slot => genome.Maneuvers[slot].Priority).ThenBy(slot => slot).ToArray();
            Reset(seed);
        }

        public void Reset(int seed)
        {
            rng = new Random(seed);
            ActiveManeuver = -1;
            step = stepDecisions = 0;
            gripStart = -1;
            Array.Fill(lastEnd, int.MinValue / 2);
            Array.Clear(ManeuverStarts, 0, ManeuverStarts.Length);
        }

        public FighterCommand Decide(in Perception p, int decision)
        {
            if (p.SelfKo || !p.HasTarget)
            {
                Abort(decision);
                return default;
            }

            float distance = p.Distance;
            float fx = 0, fz = 1;
            if (distance > 1e-3f)
            {
                fx = p.ToRivalX / distance;
                fz = p.ToRivalZ / distance;
            }

            if (ActiveManeuver < 0)
                TryTrigger(p, distance, decision);
            if (ActiveManeuver >= 0)
                return RunManeuver(fx, fz, decision);
            return BaseBehaviour(p, distance, decision);
        }

        private void Abort(int decision)
        {
            if (ActiveManeuver >= 0)
                lastEnd[ActiveManeuver] = decision;
            ActiveManeuver = -1;
        }

        private void TryTrigger(in Perception p, float distance, int decision)
        {
            foreach (int slot in priorityOrder)
            {
                Maneuver m = genome.Maneuvers[slot];
                if (!m.Active || distance < m.DistMin || distance > m.DistMax)
                    continue;
                if (!Matches(m.Airborne, !p.Grounded) || !Matches(m.RivalKo, p.RivalKo) ||
                    !Matches(m.NearEdge, p.SelfEdgeDistance < m.EdgeThreshold) || !Matches(m.Gripping, p.Gripping))
                    continue;
                if (decision - lastEnd[slot] <= m.Cooldown || rng.NextDouble() >= m.Probability)
                    continue;
                ActiveManeuver = slot;
                step = stepDecisions = 0;
                ManeuverStarts[slot]++;
                return;
            }
        }

        private static bool Matches(Tri condition, bool value) =>
            condition == Tri.Any || (condition == Tri.Yes) == value;

        private FighterCommand RunManeuver(float fx, float fz, int decision)
        {
            Maneuver m = genome.Maneuvers[ActiveManeuver];
            ManeuverStep current = m.Steps[step];
            var command = Relative(current.Dir, fx, fz, (FighterButtons)current.Buttons);
            if (++stepDecisions >= current.Duration)
            {
                stepDecisions = 0;
                if (++step >= m.Steps.Count)
                {
                    lastEnd[ActiveManeuver] = decision;
                    ActiveManeuver = -1;
                }
            }
            return command;
        }

        private static FighterCommand Relative(RelDir dir, float fx, float fz, FighterButtons buttons)
        {
            float forward = 0, right = 0;
            switch (dir)
            {
                case RelDir.Forward: forward = 1; break;
                case RelDir.Back: forward = -1; break;
                case RelDir.Left: right = -1; break;
                case RelDir.Right: right = 1; break;
                case RelDir.ForwardLeft: forward = Diagonal; right = -Diagonal; break;
                case RelDir.ForwardRight: forward = Diagonal; right = Diagonal; break;
            }
            // right = (fz, −fx) en el plano horizontal.
            float x = forward * fx + right * fz;
            float z = forward * fz - right * fx;
            return new FighterCommand(Axis(x, AxisThreshold), Axis(z, AxisThreshold), buttons);
        }

        private static int Axis(float value, float deadZone) => MathF.Abs(value) > deadZone ? Math.Sign(value) : 0;

        private float Gene(int index) => genome.Base[index];

        private FighterCommand BaseBehaviour(in Perception p, float distance, int decision)
        {
            float moveX = p.ToRivalX, moveZ = p.ToRivalZ;
            FighterButtons buttons = 0;
            const FighterButtons bothHands = FighterButtons.LeftGrip | FighterButtons.RightGrip;

            if (p.Gripping)
            {
                if (gripStart < 0)
                    gripStart = decision;
                bool release = Gene(GeneTable.HoldTime) < NeverRelease && decision - gripStart >= Gene(GeneTable.HoldTime);
                float drag = Gene(GeneTable.DragWeight);
                bool rivalOut = p.RivalCenterDistance > Diagonal;
                float dragX = rivalOut ? p.RivalFromCenterX : p.SelfFromCenterX;
                float dragZ = rivalOut ? p.RivalFromCenterZ : p.SelfFromCenterZ;
                moveX = drag * dragX + (1 - drag) * p.ToRivalX;
                moveZ = drag * dragZ + (1 - drag) * p.ToRivalZ;
                if (p.SelfEdgeDistance > Gene(GeneTable.CarryEdgeMargin))
                {
                    if (!release)
                        buttons |= bothHands;
                }
                else
                {
                    moveX = -p.SelfFromCenterX;
                    moveZ = -p.SelfFromCenterZ;
                }
            }
            else
            {
                gripStart = -1;
                if (p.SelfEdgeDistance < Gene(GeneTable.EdgeMargin) && rng.NextDouble() < Gene(GeneTable.CenterReturn))
                {
                    moveX = -p.SelfFromCenterX;
                    moveZ = -p.SelfFromCenterZ;
                }
                else if (distance < Gene(GeneTable.GrabDistance) && rng.NextDouble() < Gene(GeneTable.GrabChance))
                    buttons |= bothHands;
            }

            int period = Math.Max(1, (int)Gene(GeneTable.BeatPeriod));
            int beat = decision % period;
            if (distance < Gene(GeneTable.AttackDistance))
            {
                if (beat == (int)Gene(GeneTable.KickPhase))
                    buttons |= FighterButtons.Kick;
                if (beat == (int)Gene(GeneTable.HeadbuttPhase) && distance < Gene(GeneTable.HeadbuttDistance))
                    buttons |= FighterButtons.Headbutt;
                if (beat == (int)Gene(GeneTable.PunchPhase) && Gene(GeneTable.PunchEnabled) >= .5f)
                    buttons |= FighterButtons.LeftGrip;
            }

            float deadZone = Gene(GeneTable.DeadZone);
            return new FighterCommand(Axis(moveX, deadZone), Axis(moveZ, deadZone), buttons);
        }
    }
}
