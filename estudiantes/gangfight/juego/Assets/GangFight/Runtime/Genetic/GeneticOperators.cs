using System;
using System.Collections.Generic;
using System.Linq;

namespace GangFight.Genetic
{
    /// <summary>Inicialización, cruce, mutación, selección y compartición de fitness. Único lugar de sus constantes.</summary>
    public static class GeneticOperators
    {
        public const float MaxDistance = 4, MaxEdgeThreshold = 2.5f, Sigma = .10f;
        public const int MaxCooldown = 75, MaxDuration = 6;
        private const double CopyParentChance = .2, ManeuverOpChance = .1, ResetSlotChance = .02, ManeuverRealChance = .15;
        private static readonly int RelDirCount = Enum.GetValues(typeof(RelDir)).Length;

        public static float ProbabilityCap(int phase) => phase <= 1 ? .15f : 1f;

        public static Genome[] InitialPopulation(int size, Random rng)
        {
            var population = new Genome[size];
            for (int i = 0; i < size; i++)
            {
                Genome genome;
                switch (i % 3)
                {
                    case 0: genome = Genome.Seed(false); break;
                    case 1: genome = Genome.Seed(true); break;
                    default:
                        genome = Genome.Seed(false);
                        Genome edge = Genome.Seed(true);
                        for (int g = 0; g < genome.Base.Length; g++)
                            if (rng.NextDouble() < .5)
                                genome.Base[g] = edge.Base[g];
                        break;
                }
                population[i] = RandomManeuvers(genome, rng, ProbabilityCap(1));
            }
            return population;
        }

        public static Genome RandomManeuvers(Genome seed, Random rng, float maxProbability)
        {
            Genome genome = seed.Clone();
            for (int slot = 0; slot < genome.Maneuvers.Length; slot++)
            {
                Maneuver maneuver = RandomManeuver(rng, maxProbability);
                maneuver.Active = rng.NextDouble() < .5;
                genome.Maneuvers[slot] = maneuver;
            }
            return genome;
        }

        private static Maneuver RandomManeuver(Random rng, float maxProbability)
        {
            float min = Range(rng, 0, 3);
            var maneuver = new Maneuver
            {
                Priority = (float)rng.NextDouble(),
                DistMin = min,
                DistMax = Math.Min(MaxDistance, min + Range(rng, .3f, 2f)),
                EdgeThreshold = Range(rng, 0, MaxEdgeThreshold),
                Probability = Range(rng, 0, maxProbability),
                Airborne = (Tri)rng.Next(3),
                RivalKo = (Tri)rng.Next(3),
                NearEdge = (Tri)rng.Next(3),
                Gripping = (Tri)rng.Next(3),
                Cooldown = rng.Next(0, 41),
            };
            int steps = rng.Next(1, 5);
            for (int s = 0; s < steps; s++)
                maneuver.Steps.Add(RandomStep(rng));
            return maneuver;
        }

        private static ManeuverStep RandomStep(Random rng) => new ManeuverStep
        {
            Dir = (RelDir)rng.Next(RelDirCount),
            Buttons = rng.Next(64),
            Duration = rng.Next(1, 4),
        };

        public static Genome Crossover(Genome a, Genome b, int phase, Random rng)
        {
            Genome child = a.Clone();
            if (rng.NextDouble() >= CopyParentChance)
                for (int g = 0; g < child.Base.Length; g++)
                    if (!GeneTable.Base[g].Frozen(phase) && rng.NextDouble() < .5)
                        child.Base[g] = b.Base[g];
            for (int slot = 0; slot < child.Maneuvers.Length; slot++)
                if (rng.NextDouble() < .5)
                    child.Maneuvers[slot] = b.Maneuvers[slot].Clone();
            Clamp(child, phase);
            return child;
        }

        public static void Mutate(Genome genome, int phase, Random rng)
        {
            double geneChance = 2.0 / GeneTable.Base.Length;
            for (int g = 0; g < genome.Base.Length; g++)
            {
                GeneSpec spec = GeneTable.Base[g];
                if (spec.Frozen(phase) || rng.NextDouble() >= geneChance)
                    continue;
                genome.Base[g] += Gaussian(rng) * Sigma * (spec.Max(phase) - spec.Min(phase));
            }

            float cap = ProbabilityCap(phase);
            for (int slot = 0; slot < genome.Maneuvers.Length; slot++)
            {
                if (rng.NextDouble() < ResetSlotChance)
                {
                    genome.Maneuvers[slot] = RandomManeuver(rng, cap);
                    genome.Maneuvers[slot].Active = true;
                    continue;
                }
                MutateManeuver(genome.Maneuvers[slot], cap, rng);
            }
            Clamp(genome, phase);
        }

        private static void MutateManeuver(Maneuver m, float cap, Random rng)
        {
            List<ManeuverStep> steps = m.Steps;
            if (rng.NextDouble() < ManeuverOpChance)
                steps[rng.Next(steps.Count)].Dir = (RelDir)rng.Next(RelDirCount);
            if (rng.NextDouble() < ManeuverOpChance)
                steps[rng.Next(steps.Count)].Buttons ^= 1 << rng.Next(6);
            if (rng.NextDouble() < ManeuverOpChance)
                steps[rng.Next(steps.Count)].Duration += rng.Next(2) == 0 ? -1 : 1;
            if (rng.NextDouble() < ManeuverOpChance && steps.Count < Genome.MaxSteps)
                steps.Insert(rng.Next(steps.Count + 1), RandomStep(rng));
            if (rng.NextDouble() < ManeuverOpChance && steps.Count > 1)
                steps.RemoveAt(rng.Next(steps.Count));
            if (rng.NextDouble() < ManeuverOpChance)
                m.Active = !m.Active;

            m.DistMin = MutateReal(m.DistMin, 0, MaxDistance, rng);
            m.DistMax = MutateReal(m.DistMax, 0, MaxDistance, rng);
            m.EdgeThreshold = MutateReal(m.EdgeThreshold, 0, MaxEdgeThreshold, rng);
            m.Priority = MutateReal(m.Priority, 0, 1, rng);
            m.Probability = MutateReal(m.Probability, 0, cap, rng);
            if (rng.NextDouble() < ManeuverRealChance)
                m.Cooldown += (int)MathF.Round(Gaussian(rng) * Sigma * MaxCooldown);
            if (rng.NextDouble() < ManeuverRealChance)
                m.Airborne = (Tri)rng.Next(3);
            if (rng.NextDouble() < ManeuverRealChance)
                m.RivalKo = (Tri)rng.Next(3);
            if (rng.NextDouble() < ManeuverRealChance)
                m.NearEdge = (Tri)rng.Next(3);
            if (rng.NextDouble() < ManeuverRealChance)
                m.Gripping = (Tri)rng.Next(3);
        }

        private static float MutateReal(float value, float min, float max, Random rng) =>
            rng.NextDouble() < ManeuverRealChance ? value + Gaussian(rng) * Sigma * (max - min) : value;

        public static void Clamp(Genome genome, int phase)
        {
            for (int g = 0; g < genome.Base.Length; g++)
            {
                GeneSpec spec = GeneTable.Base[g];
                float value = Math.Clamp(genome.Base[g], spec.Min(phase), spec.Max(phase));
                genome.Base[g] = spec.Integer ? MathF.Round(value) : value;
            }

            float cap = ProbabilityCap(phase);
            foreach (Maneuver m in genome.Maneuvers)
            {
                m.DistMin = Math.Clamp(m.DistMin, 0, MaxDistance);
                m.DistMax = Math.Clamp(m.DistMax, 0, MaxDistance);
                if (m.DistMin > m.DistMax)
                    (m.DistMin, m.DistMax) = (m.DistMax, m.DistMin);
                m.EdgeThreshold = Math.Clamp(m.EdgeThreshold, 0, MaxEdgeThreshold);
                m.Priority = Math.Clamp(m.Priority, 0, 1);
                m.Probability = Math.Clamp(m.Probability, 0, cap);
                m.Cooldown = Math.Clamp(m.Cooldown, 0, MaxCooldown);
                if (m.Steps.Count == 0)
                    m.Steps.Add(new ManeuverStep());
                while (m.Steps.Count > Genome.MaxSteps)
                    m.Steps.RemoveAt(m.Steps.Count - 1);
                foreach (ManeuverStep step in m.Steps)
                {
                    step.Buttons &= 63;
                    step.Duration = Math.Clamp(step.Duration, 1, MaxDuration);
                    if ((int)step.Dir < 0 || (int)step.Dir >= RelDirCount)
                        step.Dir = RelDir.None;
                }
            }
        }

        /// <summary>Torneo sin reemplazo: k índices distintos, gana el de mayor fitness.</summary>
        public static int Tournament(double[] fitness, int k, Random rng)
        {
            k = Math.Clamp(k, 1, fitness.Length);
            int[] order = Enumerable.Range(0, fitness.Length).ToArray();
            int best = -1;
            for (int i = 0; i < k; i++)
            {
                int pick = rng.Next(i, order.Length);
                (order[i], order[pick]) = (order[pick], order[i]);
                if (best < 0 || fitness[order[i]] > fitness[best])
                    best = order[i];
            }
            return best;
        }

        /// <summary>Fitness sharing clásico (α = 1) sobre fitness desplazado a positivo (+2).</summary>
        public static double[] Share(double[] fitness, float[][] descriptors, float radius)
        {
            var shared = new double[fitness.Length];
            for (int i = 0; i < fitness.Length; i++)
            {
                double niche = 0;
                for (int j = 0; j < fitness.Length; j++)
                {
                    double distance = Distance(descriptors[i], descriptors[j]);
                    if (distance < radius)
                        niche += 1 - distance / radius;
                }
                shared[i] = (fitness[i] + 2) / Math.Max(1, niche);
            }
            return shared;
        }

        public static double Distance(float[] a, float[] b)
        {
            double sum = 0;
            for (int i = 0; i < a.Length; i++)
                sum += (a[i] - b[i]) * (a[i] - b[i]);
            return Math.Sqrt(sum);
        }

        /// <summary>Semilla de la fase 2: una copia exacta de cada mejor y el resto, copias con tres mutaciones.</summary>
        public static Genome[] PhaseTwoSeed(Genome[] best, int size, Random rng)
        {
            var population = new Genome[size];
            for (int i = 0; i < size; i++)
            {
                Genome genome = best[i % best.Length].Clone();
                if (i >= best.Length)
                    for (int pass = 0; pass < 3; pass++)
                        Mutate(genome, 2, rng);
                Clamp(genome, 2);
                population[i] = genome;
            }
            return population;
        }

        private static float Range(Random rng, float min, float max) => min + (float)rng.NextDouble() * (max - min);

        private static float Gaussian(Random rng)
        {
            double u1 = 1 - rng.NextDouble(), u2 = rng.NextDouble();
            return (float)(Math.Sqrt(-2 * Math.Log(u1)) * Math.Cos(2 * Math.PI * u2));
        }
    }
}
