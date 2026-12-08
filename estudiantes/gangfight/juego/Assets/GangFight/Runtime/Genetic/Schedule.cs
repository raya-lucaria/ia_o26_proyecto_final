using System;
using System.Collections.Generic;
using System.Linq;

namespace GangFight.Genetic
{
    public readonly struct RoundPlan
    {
        public readonly int Individual, RoundIndex, Seed, SeatOffset;
        public readonly string Opponent;
        public readonly float Fan;

        /// <summary>Rivales de la ronda: la etiqueta une sus roles con '+' ("chase+edge" es una ronda de 3).</summary>
        public string[] Rivals => Schedule.RivalsOf(Opponent);
        public int Fighters => 1 + Rivals.Length;

        public RoundPlan(int individual, int roundIndex, string opponent, int seed, int seatOffset, float fan)
        {
            Individual = individual;
            RoundIndex = roundIndex;
            Opponent = opponent;
            Seed = seed;
            SeatOffset = seatOffset;
            Fan = fan;
        }
    }

    /// <summary>Condiciones explícitas de una ronda en una arena (semilla, asiento, ventilador y rival).</summary>
    public readonly struct RoundSetup
    {
        public readonly int Seed, SeatOffset;
        public readonly float Fan;
        public readonly string Opponent;

        public string[] Rivals => Schedule.RivalsOf(Opponent);

        public RoundSetup(int seed, int seatOffset, float fan, string opponent)
        {
            Seed = seed;
            SeatOffset = seatOffset;
            Fan = fan;
            Opponent = opponent;
        }

        /// <summary>Orientación del ventilador (grados): depende solo de la semilla de la ronda.</summary>
        public int FanYaw => (Schedule.Hash(Seed, 11) & 1) == 0 ? 90 : 180;

        /// <summary>Ronda par o impar que el escenario usa para orientar el ventilador (par = 90°, impar = 180°).</summary>
        public int FanYawRound => FanYaw == 90 ? 0 : 1;

        public static RoundSetup From(RoundPlan plan) => new RoundSetup(plan.Seed, plan.SeatOffset, plan.Fan, plan.Opponent);
    }

    /// <summary>Rondas de una generación con números aleatorios comunes: la ronda k es igual para todos.</summary>
    public static class Schedule
    {
        /// <summary>Ciclo de rivales. Incluye una ronda de 3 luchadores y otra de 4; en la fase 2 la de 4 lleva ventilador.</summary>
        public static readonly string[] Opponents =
            { "chase", "edge", "chase", "edge", "chase+edge", "random", "chase+edge+random", "passive" };

        public static string[] RivalsOf(string opponent) => opponent.Split('+');

        /// <summary>
        /// Ciclo de 8 rondas para una lista de rivales elegidos (por ejemplo, los 4 mejores modelos del equipo).
        /// Con 4 rivales A, B, C y D: cuatro duelos, dos rondas de 3 (A+B y C+D) y dos de 4 (A+B+C y B+C+D).
        /// En la fase 2 llevan ventilador los duelos contra C y D y las dos rondas de 4. Sin rivales, el ciclo original.
        /// </summary>
        /// <summary>
        /// Ciclo de 8 combinaciones: cada rival en duelo, dos parejas (3 luchadores) y dos tríos (4 luchadores). Con
        /// <paramref name="sparseLast"/>, el último rival (uno caro, como V5) solo aparece en su duelo y en un trío.
        /// </summary>
        public static string[] Cycle(string[] rivals, bool sparseLast = false)
        {
            if (rivals == null || rivals.Length == 0)
                return Opponents;
            if (rivals.Length != 4 || rivals.Any(r => string.IsNullOrWhiteSpace(r) || r.Contains('+')))
                throw new ArgumentException("El ciclo con rivales elegidos necesita exactamente 4 roles sin '+'.");
            string a = rivals[0], b = rivals[1], c = rivals[2], d = rivals[3];
            return sparseLast
                ? new[] { a, b, c, d, $"{a}+{c}", $"{b}+{c}", $"{a}+{b}+{c}", $"{b}+{c}+{d}" }
                : new[] { a, b, c, d, $"{a}+{b}", $"{c}+{d}", $"{a}+{b}+{c}", $"{b}+{c}+{d}" };
        }

        /// <summary>
        /// Rivales fijos de cada arena: una arena sirve siempre la misma combinación de rivales, porque los modelos
        /// de red solo se cargan al crear la arena. Reparte las arenas según cuántas rondas de cada combinación hay,
        /// con al menos una por combinación (resto mayor), en el orden del ciclo.
        /// </summary>
        public static string[] ArenaLayouts(int arenas, int rounds, string[] cycle)
        {
            var labels = new List<string>();
            var counts = new Dictionary<string, int>();
            for (int round = 0; round < rounds; round++)
            {
                string label = cycle[round % cycle.Length];
                if (!counts.ContainsKey(label))
                {
                    labels.Add(label);
                    counts[label] = 0;
                }
                counts[label]++;
            }
            if (arenas < labels.Count)
                throw new ArgumentException(
                    $"Hacen falta al menos {labels.Count} arenas, una por cada combinación de rivales; hay {arenas}.");
            var share = labels.ToDictionary(label => label, _ => 1);
            for (int left = arenas - labels.Count; left > 0; left--)
            {
                string label = labels.OrderByDescending(l => (double)counts[l] * arenas / rounds - share[l])
                    .ThenBy(labels.IndexOf).First();
                share[label]++;
            }
            return labels.SelectMany(label => Enumerable.Repeat(label, share[label])).ToArray();
        }

        public static RoundPlan[] ForGeneration(int runSeed, int generation, int population, int rounds, int phase, float fan,
            string[] cycle = null)
        {
            cycle ??= Opponents;
            var plans = new RoundPlan[population * rounds];
            for (int individual = 0, n = 0; individual < population; individual++)
                for (int round = 0; round < rounds; round++)
                {
                    string opponent = cycle[round % cycle.Length];
                    plans[n++] = new RoundPlan(individual, round, opponent,
                        Hash(runSeed, generation, round),
                        (round % 2 + round / cycle.Length) % (1 + RivalsOf(opponent).Length),
                        phase >= 2 && (round / 2) % 2 == 1 ? fan : 0);
                }
            return plans;
        }

        /// <summary>Mezclador determinista (splitmix64) para derivar semillas; no depende de string.GetHashCode.</summary>
        public static int Hash(params int[] values)
        {
            ulong state = 0x9E3779B97F4A7C15UL;
            foreach (int value in values)
            {
                state += (uint)value + 0x9E3779B97F4A7C15UL;
                ulong z = state;
                z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9UL;
                z = (z ^ (z >> 27)) * 0x94D049BB133111EBUL;
                state = z ^ (z >> 31);
            }
            return (int)(state & 0x7FFFFFFF);
        }
    }
}
