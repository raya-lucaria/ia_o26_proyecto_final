using System;
using System.Linq;
using GangFight.Genetic;

internal static partial class GeneticTests
{
    private static void RunOperatorTests()
    {
        FrozenAndRangesHold();
        PhaseTwoWidens();
        ShareRewardsRarity();
        TournamentPrefersBest();
        InitialPopulationMix();
    }

    // OperatorTests.FrozenAndRangesHold
    private static void FrozenAndRangesHold()
    {
        var rng = new Random(5);
        Genome[] population = GeneticOperators.InitialPopulation(32, rng);
        for (int iteration = 0; iteration < 2000; iteration++)
        {
            Genome a = population[rng.Next(population.Length)], b = population[rng.Next(population.Length)];
            Genome child = GeneticOperators.Crossover(a, b, 1, rng);
            GeneticOperators.Mutate(child, 1, rng);
            population[rng.Next(population.Length)] = child;
            for (int g = 0; g < GeneTable.Base.Length; g++)
            {
                GeneSpec spec = GeneTable.Base[g];
                float value = child.Base[g];
                Check(value >= spec.Min(1) && value <= spec.Max(1), $"Phase-1 range of {spec.Name}: {value}");
                if (spec.Frozen(1))
                    Check(value == spec.Chase || value == spec.Edge, $"Frozen {spec.Name} kept a seed value: {value}");
                if (spec.Integer)
                    Check(value == MathF.Round(value), $"Integer gene {spec.Name}");
            }
            foreach (Maneuver m in child.Maneuvers)
            {
                Check(m.Probability >= 0 && m.Probability <= .15f, "Phase-1 probability cap");
                Check(m.Steps.Count >= 1 && m.Steps.Count <= Genome.MaxSteps, "Step count");
                Check(m.DistMin <= m.DistMax && m.DistMin >= 0 && m.DistMax <= 4, "Distance window");
                Check(m.Cooldown >= 0 && m.Cooldown <= 75 && m.Priority >= 0 && m.Priority <= 1, "Cooldown and priority");
                Check(m.EdgeThreshold >= 0 && m.EdgeThreshold <= 2.5f, "Edge threshold");
                foreach (ManeuverStep s in m.Steps)
                    Check(s.Buttons >= 0 && s.Buttons <= 63 && s.Duration >= 1 && s.Duration <= 6, "Step fields");
            }
        }
    }

    // OperatorTests.PhaseTwoWidens
    private static void PhaseTwoWidens()
    {
        var rng = new Random(9);
        Genome genome = Genome.Seed(true);
        bool between = false;
        for (int i = 0; i < 200; i++)
        {
            GeneticOperators.Mutate(genome, 2, rng);
            float chance = genome.Get(GeneTable.GrabChance);
            Check(chance >= 0 && chance <= 1, "Phase-2 range");
            between |= chance > 0 && chance < 1;
        }
        Check(between, "Phase 2 moves a frozen-in-phase-1 gene");
    }

    // OperatorTests.ShareRewardsRarity
    private static void ShareRewardsRarity()
    {
        double[] fitness = { .5, .5, .5 };
        float[][] descriptors = { new[] { 0f, 0f }, new[] { 0f, 0f }, new[] { 1f, 1f } };
        double[] shared = GeneticOperators.Share(fitness, descriptors, .25f);
        Check(shared[2] > shared[0] && shared[0] == shared[1], "Rare behaviour gets the highest shared fitness");
    }

    // OperatorTests.TournamentPrefersBest
    private static void TournamentPrefersBest()
    {
        var rng = new Random(3);
        double[] fitness = Enumerable.Range(0, 32).Select(i => (double)((i * 7) % 32)).ToArray();
        int best = Array.IndexOf(fitness, fitness.Max());
        for (int i = 0; i < 50; i++)
            Check(GeneticOperators.Tournament(fitness, 32, rng) == best, "Full tournament picks the best");
    }

    private static void InitialPopulationMix()
    {
        Genome[] population = GeneticOperators.InitialPopulation(30, new Random(1));
        Check(population.Length == 30, "Population size");
        int chase = population.Count(g => g.Get(GeneTable.GrabChance) == 0 && g.Get(GeneTable.CenterReturn) == 0 &&
            g.Get(GeneTable.PunchEnabled) == 1 && g.Get(GeneTable.DragWeight) == 0);
        int edge = population.Count(g => g.Get(GeneTable.GrabChance) == 1 && g.Get(GeneTable.CenterReturn) == 1 &&
            g.Get(GeneTable.PunchEnabled) == 0 && g.Get(GeneTable.DragWeight) == 1);
        Check(chase >= 10 && edge >= 10, $"About a third of each seed: chase {chase}, edge {edge}");
        Check(population.All(g => g.Maneuvers.All(m => m.Probability <= .15f)), "Seeded maneuvers start unlikely");
        Check(population.Any(g => g.Maneuvers.Any(m => m.Active)), "Some maneuvers start active");
    }
}
