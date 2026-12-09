using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using Newtonsoft.Json;

namespace GangFight.Genetic
{
    /// <summary>Parámetros del AG (spec §5.6, §5.12). Único lugar de sus valores por defecto.</summary>
    public sealed class EvolutionConfig
    {
        public int Population = 32, Elite = 2, TournamentSize = 3, Rounds = 8;
        public int MaxGenerations = 400, Phase1Max = 120, Plateau = 25, Seed = 41;
        public float TimeLimit = 30, Fan = 6, NicheRadius = .25f;
        public const int PhaseTwoParents = 8;
        /// <summary>
        /// Versión de fitness y calendario. 1: s41 y s42. 2: caídas (s43). 3: rondas de 3 y 4 luchadores (s44).
        /// 4: juego con escenarios del equipo, arenas con rivales fijos y rivales elegidos (s45).
        /// 5: bonos por lanzar, noquear y combos (s46). 6: bonos bajos, castigo por ser noqueado y fitness de toda la
        /// vida para los élites (s47). 7: castigo doble por ser noqueado (s48).
        /// </summary>
        public const int RulesVersion = 7;
        /// <summary>Cuatro roles rivales elegidos (Schedule.Cycle); null usa el ciclo original de chase, edge, random y passive.</summary>
        public string[] Rivals;
        /// <summary>El último rival aparece en pocas rondas (Schedule.Cycle).</summary>
        public bool SparseLast;
        public string[] Cycle => Schedule.Cycle(Rivals, SparseLast);
        /// <summary>Combinaciones de rivales del calendario, en orden de aparición: una columna de victorias por cada una.</summary>
        public string[] Labels => Enumerable.Range(0, Rounds).Select(r => Cycle[r % Cycle.Length]).Distinct().ToArray();
    }

    /// <summary>Todo lo necesario para continuar una corrida al inicio de una generación.</summary>
    public sealed class EvolutionState
    {
        public const double NoBest = -1e9;
        public int Generation, Phase = 1, Stale;
        public double BestEver = NoBest;
        public Genome Best;
        public Genome[] Population;
        /// <summary>
        /// Rondas acumuladas de cada genoma vivo (por su huella): suma de fitness y número de rondas. Un élite pasa intacto
        /// y su fitness es el promedio de toda su vida, así la suerte de una generación se diluye (reglas v6).
        /// </summary>
        public Dictionary<string, double[]> History = new Dictionary<string, double[]>();

        public string ToJson() => JsonConvert.SerializeObject(this, Formatting.None, Genome.JsonSettings);

        public static EvolutionState FromJson(string json)
        {
            EvolutionState state = JsonConvert.DeserializeObject<EvolutionState>(json, Genome.JsonSettings);
            if (state?.Population == null || state.Population.Length == 0)
                throw new InvalidDataException("Estado de evolución sin población.");
            foreach (Genome genome in state.Population)
                Genome.Validate(genome, $"generación {state.Generation}");
            return state;
        }

        /// <summary>
        /// Población de la generación 0. Sin semillas, sale de chase/edge y maniobras al azar (fase 1). Con genomas
        /// semilla (campeones de corridas anteriores) se conservan intactos y el resto son variantes mutadas, ya en
        /// fase 2: la fase 1 recortaría sus genes a los rangos estrechos de chase/edge.
        /// </summary>
        public static EvolutionState Initial(EvolutionConfig config, Genome[] seeds = null)
        {
            var rng = new Random(Schedule.Hash(config.Seed, -1));
            if (seeds == null || seeds.Length == 0)
                return new EvolutionState { Population = GeneticOperators.InitialPopulation(config.Population, rng) };
            return new EvolutionState
            {
                Phase = 2,
                Population = GeneticOperators.PhaseTwoSeed(seeds, config.Population, rng),
            };
        }
    }

    public sealed class GenerationSummary
    {
        /// <summary>Encabezado del CSV: columnas fijas y una de victorias del mejor por cada combinación de rivales.</summary>
        public static string Header(IEnumerable<string> labels) =>
            "generation,phase,best,mean,std,timeout_rate,diversity,seconds" + string.Concat(labels.Select(l => ",win_" + l));
        public string CsvHeader => Header(Labels);
        public string[] Labels = Array.Empty<string>();
        public int Generation, Phase;
        public double Best, Mean, Std, Diversity, TimeoutRate;
        public int BestIndex;
        public Dictionary<string, double> BestWinRate = new Dictionary<string, double>();
        public double[] Fitness;
        public float[][] Descriptors;
        public RoundResult[][] Results;
        public string[] Opponents;

        public string CsvRow(double seconds)
        {
            string F(double value) => value.ToString("0.#####", CultureInfo.InvariantCulture);
            double Win(string opponent) => BestWinRate.TryGetValue(opponent, out double rate) ? rate : 0;
            return string.Join(",", new[]
            {
                Generation.ToString(CultureInfo.InvariantCulture), Phase.ToString(CultureInfo.InvariantCulture),
                F(Best), F(Mean), F(Std), F(TimeoutRate), F(Diversity), F(seconds),
            }.Concat(Labels.Select(label => F(Win(label)))));
        }
    }

    /// <summary>Bucle del AG sin Unity: reparte rondas, recibe resultados y produce la siguiente generación.</summary>
    public sealed class EvolutionCore
    {
        private readonly EvolutionConfig config;
        private RoundPlan[] plans;
        private RoundResult[][] results;
        private bool[] dispatched;
        private int reported;

        public EvolutionState State { get; }
        public bool GenerationComplete => reported == plans.Length;
        public bool Done => State.Generation >= config.MaxGenerations;

        public EvolutionCore(EvolutionConfig config, EvolutionState state)
        {
            this.config = config;
            State = state;
            if (state.Population.Length != config.Population)
                throw new InvalidDataException(
                    $"La población guardada tiene {state.Population.Length} individuos; la configuración pide {config.Population}.");
            Plan();
        }

        private void Plan()
        {
            plans = Schedule.ForGeneration(config.Seed, State.Generation, config.Population, config.Rounds, State.Phase,
                config.Fan, config.Cycle);
            results = Enumerable.Range(0, config.Population).Select(_ => new RoundResult[config.Rounds]).ToArray();
            dispatched = new bool[plans.Length];
            reported = 0;
        }

        /// <summary>Siguiente ronda sin repartir, contra cualquier combinación de rivales.</summary>
        public bool TryNext(out RoundPlan plan) => TryNext(null, out plan);

        /// <summary>Siguiente ronda sin repartir contra esa combinación de rivales (null = cualquiera).</summary>
        public bool TryNext(string opponent, out RoundPlan plan)
        {
            if (!Done)
                for (int i = 0; i < plans.Length; i++)
                    if (!dispatched[i] && (opponent == null || plans[i].Opponent == opponent))
                    {
                        dispatched[i] = true;
                        plan = plans[i];
                        return true;
                    }
            plan = default;
            return false;
        }

        public void Report(RoundPlan plan, RoundResult result)
        {
            if (results[plan.Individual][plan.RoundIndex] != null)
                throw new InvalidOperationException($"Ronda {plan.RoundIndex} del individuo {plan.Individual} ya reportada.");
            results[plan.Individual][plan.RoundIndex] = result;
            reported++;
        }

        public GenerationSummary FinishGeneration()
        {
            if (!GenerationComplete)
                throw new InvalidOperationException("La generación aún tiene rondas pendientes.");
            int size = config.Population;
            var fitness = new double[size];
            var descriptors = new float[size][];
            var lives = new Dictionary<string, double[]>();
            var keys = new string[size];
            for (int i = 0; i < size; i++)
            {
                double sum = Enumerable.Range(0, config.Rounds)
                    .Sum(r => Fitness.Round(results[i][r], plans[i * config.Rounds + r].Opponent, config.TimeLimit));
                keys[i] = State.Population[i].Fingerprint();
                if (!lives.TryGetValue(keys[i], out double[] life))
                {
                    life = State.History != null && State.History.TryGetValue(keys[i], out double[] past)
                        ? (double[])past.Clone() : new double[2];
                    lives[keys[i]] = life;
                }
                life[0] += sum;
                life[1] += config.Rounds;
                descriptors[i] = Fitness.Descriptor(results[i]);
            }
            for (int i = 0; i < size; i++)
                fitness[i] = lives[keys[i]][0] / lives[keys[i]][1];
            int bestIndex = Array.IndexOf(fitness, fitness.Max());
            GenerationSummary summary = Summarize(fitness, descriptors, bestIndex);

            if (fitness[bestIndex] > State.BestEver)
            {
                State.BestEver = fitness[bestIndex];
                State.Best = State.Population[bestIndex].Clone();
                State.Stale = 0;
            }
            else
                State.Stale++;

            var rng = new Random(Schedule.Hash(config.Seed, State.Generation));
            int[] ranking = Enumerable.Range(0, size).OrderByDescending(i => fitness[i]).ThenBy(i => i).ToArray();
            if (State.Phase == 1 && (State.Generation + 1 >= config.Phase1Max || State.Stale >= config.Plateau))
            {
                Genome[] parents = ranking.Take(EvolutionConfig.PhaseTwoParents).Select(i => State.Population[i]).ToArray();
                State.Population = GeneticOperators.PhaseTwoSeed(parents, size, rng);
                State.Phase = 2;
                State.Stale = 0;
            }
            else
                State.Population = Breed(fitness, descriptors, ranking, rng);

            // Solo se recuerda a los que siguen vivos (élites y copias exactas).
            State.History = State.Population.Select(g => g.Fingerprint()).Distinct()
                .Where(lives.ContainsKey).ToDictionary(key => key, key => lives[key]);
            State.Generation++;
            Plan();
            return summary;
        }

        private Genome[] Breed(double[] fitness, float[][] descriptors, int[] ranking, Random rng)
        {
            double[] shared = GeneticOperators.Share(fitness, descriptors, config.NicheRadius);
            var next = new Genome[config.Population];
            int elite = Math.Min(config.Elite, next.Length);
            for (int i = 0; i < elite; i++)
                next[i] = State.Population[ranking[i]].Clone();
            for (int i = elite; i < next.Length; i++)
            {
                Genome a = State.Population[GeneticOperators.Tournament(shared, config.TournamentSize, rng)];
                Genome b = State.Population[GeneticOperators.Tournament(shared, config.TournamentSize, rng)];
                Genome child = GeneticOperators.Crossover(a, b, State.Phase, rng);
                GeneticOperators.Mutate(child, State.Phase, rng);
                next[i] = child;
            }
            return next;
        }

        private GenerationSummary Summarize(double[] fitness, float[][] descriptors, int bestIndex)
        {
            double mean = fitness.Average();
            var summary = new GenerationSummary
            {
                Generation = State.Generation,
                Phase = State.Phase,
                Best = fitness[bestIndex],
                BestIndex = bestIndex,
                Mean = mean,
                Std = Math.Sqrt(fitness.Average(f => (f - mean) * (f - mean))),
                Fitness = fitness,
                Descriptors = descriptors,
                Results = results,
                Opponents = Enumerable.Range(0, config.Rounds).Select(r => plans[r].Opponent).ToArray(),
                TimeoutRate = results.SelectMany(r => r).Count(r => r.Outcome == Outcome.Timeout) / (double)plans.Length,
            };
            double pairs = 0, distance = 0;
            for (int i = 0; i < descriptors.Length; i++)
                for (int j = i + 1; j < descriptors.Length; j++)
                {
                    distance += GeneticOperators.Distance(descriptors[i], descriptors[j]);
                    pairs++;
                }
            summary.Diversity = pairs > 0 ? distance / pairs : 0;
            summary.Labels = config.Labels;
            foreach (string opponent in summary.Labels)
            {
                int[] rounds = Enumerable.Range(0, config.Rounds)
                    .Where(r => plans[bestIndex * config.Rounds + r].Opponent == opponent).ToArray();
                summary.BestWinRate[opponent] = rounds.Length == 0
                    ? 0
                    : rounds.Count(r => results[bestIndex][r].Outcome == Outcome.Win) / (double)rounds.Length;
            }
            return summary;
        }
    }
}
