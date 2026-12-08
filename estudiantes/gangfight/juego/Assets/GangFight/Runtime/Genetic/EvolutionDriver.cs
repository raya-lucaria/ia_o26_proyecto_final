using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using Newtonsoft.Json;
using UnityEngine;

namespace GangFight.Genetic
{
    /// <summary>Conduce EvolutionCore sobre las arenas del jugador y guarda cada generación en disco (pausable y reanudable).</summary>
    internal sealed class EvolutionDriver
    {
        private const string ConfigFile = "config.json", CsvFile = "generations.csv", PauseFile = "PAUSE";
        // Corte del mejor de la generación cada 25: al final se elige al campeón entre ellos con un torneo (antirruido).
        private const int SnapshotEvery = 25;
        private readonly Arena[] arenas;
        private readonly string[] layouts;
        private readonly RoundPlan?[] playing;
        private readonly EvolutionCore core;
        private readonly string folder;
        private float generationStart;

        /// <param name="layouts">Combinación de rivales fija de cada arena (Schedule.ArenaLayouts).</param>
        internal EvolutionDriver(RunOptions options, Arena[] arenas, string[] layouts)
        {
            this.arenas = arenas;
            this.layouts = layouts;
            playing = new RoundPlan?[arenas.Length];
            folder = Path.GetFullPath(Path.Combine(options.ResultsDir, options.RunId));
            var config = new EvolutionConfig
            {
                Population = options.Population,
                Rounds = options.Rounds,
                MaxGenerations = options.Generations,
                Phase1Max = options.Phase1Max,
                Plateau = options.Plateau,
                Seed = options.Seed,
                TimeLimit = options.Timeout,
                Rivals = options.Rivals.Length > 0 ? options.Rivals : null,
                SparseLast = options.SparseLast,
            };

            EvolutionState state;
            string configPath = Path.Combine(folder, ConfigFile);
            if (options.Resume)
            {
                if (!File.Exists(configPath))
                    throw new InvalidOperationException($"No hay corrida que retomar en {folder}.");
                CheckSameRun(configPath, config, options.Brawl);
                string latest = RunFiles.LatestState(folder);
                state = latest == null ? EvolutionState.Initial(config) : EvolutionState.FromJson(File.ReadAllText(latest));
                RunFiles.RewriteCsv(Path.Combine(folder, CsvFile), GenerationSummary.Header(config.Labels), state.Generation);
                Debug.Log($"GANGFIGHT_RESUMED {state.Generation} {folder}");
            }
            else
            {
                if (File.Exists(configPath))
                    throw new InvalidOperationException($"La corrida {options.RunId} ya existe en {folder}; usa --gf-resume para continuarla.");
                Directory.CreateDirectory(folder);
                File.WriteAllText(configPath, JsonConvert.SerializeObject(new
                {
                    run_id = options.RunId,
                    arenas = arenas.Length,
                    population = config.Population,
                    rounds = config.Rounds,
                    max_generations = config.MaxGenerations,
                    phase1_max = config.Phase1Max,
                    plateau = config.Plateau,
                    seed = config.Seed,
                    time_limit = config.TimeLimit,
                    fan = config.Fan,
                    niche_radius = config.NicheRadius,
                    genome_version = Genome.Version,
                    rules_version = EvolutionConfig.RulesVersion,
                    rivals = config.Rivals,
                    brawl = options.Brawl,
                    stage = options.Stage,
                    arena_layouts = layouts,
                    seed_genomes = options.SeedGenomes,
                    cpu_toss = options.CpuToss,
                    sparse_last = options.SparseLast,
                    arena_sizes = arenas.Select(a => a.Count).ToArray(),
                    started = DateTime.Now.ToString("s", CultureInfo.InvariantCulture),
                }, Formatting.Indented));
                Genome[] seeds = options.SeedGenomes.Select(GenomeLibrary.Load).ToArray();
                state = EvolutionState.Initial(config, seeds);
                // La marca viaja en cada genoma (se hereda al cruzar), así que al retomar no hace falta repetirla.
                if (options.CpuToss)
                    foreach (Genome genome in state.Population)
                        genome.CpuToss = true;
                RunFiles.WriteAtomic(StatePath(state.Generation), state.ToJson());
                File.WriteAllText(Path.Combine(folder, CsvFile), GenerationSummary.Header(config.Labels) + "\n");
            }
            core = new EvolutionCore(config, state);
            generationStart = Time.realtimeSinceStartup;
        }

        /// <summary>Se llama tras cada paso físico. Devuelve false cuando la corrida terminó o se pidió una pausa.</summary>
        internal bool Step()
        {
            if (core.Done)
                return false;
            for (int i = 0; i < arenas.Length; i++)
            {
                Arena arena = arenas[i];
                if (playing[i].HasValue)
                {
                    // Con 3 o 4 luchadores no hace falta esperar al resto: si el bot cayó, la ronda ya está perdida para él.
                    if (!arena.Finished && !arena.Get(0).Eliminated)
                        continue;
                    core.Report(playing[i].Value, ResultFrom(arena));
                    playing[i] = null;
                }
                if (core.TryNext(layouts[i], out RoundPlan plan))
                {
                    arena.SetGenome(0, core.State.Population[plan.Individual], Schedule.Hash(plan.Seed, plan.Individual));
                    arena.Reset(RoundSetup.From(plan));
                    playing[i] = plan;
                }
            }

            if (!core.GenerationComplete)
                return true;
            Genome[] evaluated = core.State.Population;
            GenerationSummary summary = core.FinishGeneration();
            Save(summary, evaluated);

            string pause = Path.Combine(folder, PauseFile);
            if (File.Exists(pause))
            {
                File.Delete(pause);
                Debug.Log($"GANGFIGHT_PAUSED {core.State.Generation}");
                return false;
            }
            return !core.Done;
        }

        private static RoundResult ResultFrom(Arena arena)
        {
            RoundResult result = arena.Stats(0);
            result.Outcome = !arena.Finished ? Outcome.Loss
                : arena.Interrupted ? Outcome.Timeout
                : arena.Winner == 0 ? Outcome.Win
                : arena.Winner > 0 ? Outcome.Loss
                : Outcome.Draw;
            result.Seconds = arena.RoundTicks * .02f;
            return result;
        }

        private void Save(GenerationSummary summary, Genome[] evaluated)
        {
            float now = Time.realtimeSinceStartup;
            double seconds = now - generationStart;
            generationStart = now;
            var artifacts = new List<(string path, string text)>
            {
                (Path.Combine(folder, $"eval_{summary.Generation.ToString("000", CultureInfo.InvariantCulture)}.json"),
                    RunReport.EvaluationJson(summary)),
                (Path.Combine(folder, "best_report.txt"), RunReport.BestReport(summary, evaluated[summary.BestIndex])),
            };
            if (core.State.Best != null)
                artifacts.Add((Path.Combine(folder, "best.json"), core.State.Best.ToJson()));
            // El corte es el mejor de esta generación (con su fitness de toda la vida), no el mejor histórico: ese
            // suele ser un afortunado de 16 rondas, como pasó en S46.
            string snapshot = RunFiles.SnapshotName(core.State.Generation, SnapshotEvery);
            if (snapshot != null)
                artifacts.Add((Path.Combine(folder, snapshot), evaluated[summary.BestIndex].ToJson()));
            // La fila y los artefactos van antes que el estado: un corte entre ambos solo repite la generación.
            RunFiles.SaveGeneration(Path.Combine(folder, CsvFile), summary.CsvRow(seconds), artifacts,
                StatePath(core.State.Generation), core.State.ToJson());
            Debug.Log(FormattableString.Invariant(
                $"GANGFIGHT_GENERATION {summary.Generation} phase={summary.Phase} best={summary.Best:0.###} mean={summary.Mean:0.###} seconds={seconds:0.#}"));
        }

        private string StatePath(int generation) =>
            Path.Combine(folder, $"gen_{generation.ToString("000", CultureInfo.InvariantCulture)}.json");

        private static void CheckSameRun(string configPath, EvolutionConfig config, bool brawl)
        {
            var saved = JsonConvert.DeserializeObject<Dictionary<string, object>>(File.ReadAllText(configPath));
            string savedRivals = saved.TryGetValue("rivals", out object r) && r != null ? string.Join(",", ((Newtonsoft.Json.Linq.JArray)r).Select(x => (string)x)) : "";
            if (savedRivals != string.Join(",", config.Rivals ?? Array.Empty<string>()))
                throw new InvalidOperationException($"La corrida guardada usa los rivales [{savedRivals}]; pasa los mismos con --gf-rivals.");
            bool savedBrawl = saved.TryGetValue("brawl", out object b) && Convert.ToBoolean(b, CultureInfo.InvariantCulture);
            if (savedBrawl != brawl)
                throw new InvalidOperationException($"La corrida guardada {(savedBrawl ? "usa" : "no usa")} --gf-brawl; retómala igual.");
            int Saved(string key) => Convert.ToInt32(saved[key], CultureInfo.InvariantCulture);
            int rules = saved.ContainsKey("rules_version") ? Saved("rules_version") : 1;
            if (rules != EvolutionConfig.RulesVersion)
                throw new InvalidOperationException(
                    $"La corrida guardada usa la versión {rules} del fitness y del calendario; este ejecutable usa la " +
                    $"{EvolutionConfig.RulesVersion}. Empieza una corrida nueva con otro --gf-run-id.");
            if (Saved("population") != config.Population || Saved("rounds") != config.Rounds || Saved("seed") != config.Seed)
                throw new InvalidOperationException(
                    $"La corrida guardada usa población {Saved("population")}, rondas {Saved("rounds")} y semilla {Saved("seed")}; " +
                    $"los argumentos piden {config.Population}, {config.Rounds} y {config.Seed}.");
        }
    }
}
