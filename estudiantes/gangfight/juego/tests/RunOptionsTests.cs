using System;
using System.Linq;
using GangFight;

internal static partial class GeneticTests
{
    private static void RunOptionsTests()
    {
        var evolve = RunOptions.Parse(new[] { "--gf-mode", "evolve", "--gf-run-id", "x" }, false);
        Check(evolve.Evolve && !evolve.Learning && evolve.Arenas == 8 && evolve.Timeout == 30, "Evolve defaults");
        Check(evolve.Roles.SequenceEqual(new[] { "genetic", "chase" }), "Evolve roles");
        Check(evolve.SeedGenomes.Length == 0, "No seed genomes by default");
        Check(!evolve.CpuToss, "Evolve does not fuse the CPU toss unless asked");
        Check(RunOptions.Parse(new[] { "--gf-mode", "evolve", "--gf-run-id", "t", "--gf-cpu-toss" }, false).CpuToss,
            "--gf-cpu-toss fuses the hard CPU toss into the evolved genomes");
        var seeded = RunOptions.Parse(new[] { "--gf-mode", "evolve", "--gf-run-id", "s", "--gf-seed-genomes", "S41b,S44b" }, false);
        Check(seeded.SeedGenomes.SequenceEqual(new[] { "S41b", "S44b" }), "Seed genomes from the command line");
        Expect<ArgumentException>(() => RunOptions.Parse(
            new[] { "--gf-mode", "evaluate", "--gf-roles", "chase,edge", "--gf-events", "e.jsonl", "--gf-seed-genomes", "A" }, false),
            "Seed genomes only in evolve");
        RunOptions four = evolve.WithRoles(new[] { "genetic", "chase", "chase", "chase" });
        Check(four.Fighters == 4 && four.Roles.Length == 4 && four.Evolve && four.RunId == "x", "Arena options with 4 seats");
        Check(evolve.Fighters == 2 && evolve.Roles.Length == 2, "WithRoles leaves the original options intact");
        Check(evolve.RunId == "x" && evolve.ResultsDir == "results" && !evolve.Resume, "Evolve run folder");
        Check(evolve.Population == 32 && evolve.Generations == 400 && evolve.Rounds == 8 &&
              evolve.Phase1Max == 120 && evolve.Plateau == 25, "Evolve GA defaults");

        var tuned = RunOptions.Parse(new[]
        {
            "--gf-mode", "evolve", "--gf-run-id", "y", "--gf-population", "6", "--gf-rounds", "4",
            "--gf-generations", "3", "--gf-phase1", "2", "--gf-plateau", "5", "--gf-results", "out", "--gf-resume",
            "--gf-arenas", "4", "--gf-timeout", "20",
        }, false);
        Check(tuned.Population == 6 && tuned.Rounds == 4 && tuned.Generations == 3 && tuned.Phase1Max == 2 &&
              tuned.Plateau == 5 && tuned.ResultsDir == "out" && tuned.Resume && tuned.Arenas == 4 &&
              tuned.Timeout == 20, "Evolve overrides");

        Expect<ArgumentException>(() => RunOptions.Parse(new[] { "--gf-mode", "evolve" }, false), "Evolve requires a run id");
        Expect<ArgumentException>(() => RunOptions.Parse(
            new[] { "--gf-mode", "evolve", "--gf-run-id", "z", "--gf-population", "1" }, false), "Population needs two");

        var evaluate = RunOptions.Parse(new[]
            { "--gf-mode", "evaluate", "--gf-roles", "genetic:Champion,edge", "--gf-events", "e.jsonl" }, false);
        Check(evaluate.Roles[0] == "genetic:Champion" && !evaluate.Evolve, "Genetic role in evaluate");
        var play = RunOptions.Parse(new[] { "--gf-opponents", "genetic:Champion" }, true);
        Check(play.Roles[1] == "genetic:Champion", "Genetic opponent in play");
        var rivals = RunOptions.Parse(new[]
        {
            "--gf-mode", "evolve", "--gf-run-id", "r", "--gf-brawl",
            "--gf-rivals", "brawler:3,model:OZY_NN,genetic:Duelo,model5:NN_V5_10M",
        }, false);
        Check(rivals.Rivals.SequenceEqual(new[] { "brawler:3", "model:OZY_NN", "genetic:Duelo", "model5:NN_V5_10M" }) && rivals.Brawl,
            "Four chosen rivals with brawler physics");
        Check(evolve.Rivals.Length == 0, "No chosen rivals by default");
        Expect<ArgumentException>(() => RunOptions.Parse(
            new[] { "--gf-mode", "evolve", "--gf-run-id", "r", "--gf-rivals", "chase,edge" }, false), "Rivals come in fours");
        Expect<ArgumentException>(() => RunOptions.Parse(
            new[] { "--gf-mode", "evolve", "--gf-run-id", "r", "--gf-rivals", "minizero,chase,edge,random" }, false),
            "MiniZero only plays duels");
        Expect<ArgumentException>(() => RunOptions.Parse(
            new[] { "--gf-mode", "evolve", "--gf-run-id", "r", "--gf-rivals", "keyboard,chase,edge,random" }, false),
            "No keyboard rival");
        Expect<ArgumentException>(() => RunOptions.Parse(
            new[] { "--gf-mode", "evaluate", "--gf-roles", "chase,edge", "--gf-events", "e.jsonl", "--gf-rivals", "a,b,c,d" }, false),
            "Rivals only in evolve");
        Expect<ArgumentException>(() => RunOptions.Parse(
            new[] { "--gf-mode", "evaluate", "--gf-roles", "genetic,edge", "--gf-events", "e.jsonl" }, false),
            "Bare genetic role only inside evolve");
        Expect<ArgumentException>(() => RunOptions.Parse(
            new[] { "--gf-mode", "evaluate", "--gf-roles", "genetic:,edge", "--gf-events", "e.jsonl" }, false),
            "Genetic role needs a name");
    }

    private static void Expect<T>(Action action, string name) where T : Exception
    {
        try
        {
            action();
        }
        catch (T)
        {
            return;
        }
        throw new InvalidOperationException(name);
    }
}
