using System;
using System.Linq;
using GangFight.Genetic;

internal static partial class GeneticTests
{
    private static void RunEvolutionTests()
    {
        FitnessWeights();
        ScheduleCommonRandomNumbers();
        DeterministicResume();
        ResumeDiscardsPartialGeneration();
        PhaseSwitchOnPlateau();
        CsvRowMatchesHeader();
        FanYawFollowsSeed();
        MultiFighterRounds();
        ChosenRivalsCycle();
        ArenaLayoutsFollowSchedule();
        DispatchByLayout();
        SeededStart();
        EliteFitnessAveragesItsWholeLife();
    }

    // Antirruido: un élite pasa intacto y su fitness es el promedio de todas las rondas que ha jugado, así que la suerte
    // de una generación se diluye. Un genoma distinto, aunque sea por un gen, empieza sin historial.
    private static void EliteFitnessAveragesItsWholeLife()
    {
        var config = new EvolutionConfig { Population = 4, Rounds = 8, Seed = 3, Elite = 1 };
        var core = new EvolutionCore(config, EvolutionState.Initial(config, new[] { Genome.Seed(false) }));
        string lucky = core.State.Population[0].Fingerprint();
        while (core.TryNext(out RoundPlan plan))
            core.Report(plan, new RoundResult { Outcome = plan.Individual == 0 ? Outcome.Win : Outcome.Loss, Seconds = 30 });
        GenerationSummary first = core.FinishGeneration();
        Check(Near(first.Fitness[0], 1), "First generation: plain average of its own rounds");
        Check(core.State.Population[0].Fingerprint() == lucky, "The elite passes unchanged");

        EvolutionState saved = EvolutionState.FromJson(core.State.ToJson());
        core = new EvolutionCore(config, saved);
        while (core.TryNext(out RoundPlan plan))
            core.Report(plan, new RoundResult { Outcome = Outcome.Loss, Seconds = 30 });
        GenerationSummary second = core.FinishGeneration();
        Check(Near(second.Fitness[0], 0), "The elite's fitness averages 8 wins and 8 losses, also after resuming");
        Check(Enumerable.Range(1, 3).All(i => Near(second.Fitness[i], -1)), "Newcomers only count their own rounds");

        Genome tweaked = Genome.Seed(false);
        tweaked.Base[0] += .01f;
        Check(tweaked.Fingerprint() != Genome.Seed(false).Fingerprint(), "One different gene is another individual");
    }

    // Una corrida puede arrancar desde campeones anteriores: copias exactas más variantes mutadas, ya en fase 2.
    private static void SeededStart()
    {
        var config = new EvolutionConfig { Population = 8, Rounds = 8, Seed = 9 };
        Genome a = Genome.Seed(false), b = FlyingKickGenome(5);
        EvolutionState state = EvolutionState.Initial(config, new[] { a, b });
        Check(state.Phase == 2 && state.Generation == 0 && state.Population.Length == 8, "Seeded runs start in phase 2");
        Check(state.Population[0].ToJson() == a.ToJson() && state.Population[1].ToJson() == b.ToJson(),
            "Seeds are kept unchanged");
        Check(state.Population.Skip(2).All(g => g.ToJson() != a.ToJson() && g.ToJson() != b.ToJson()),
            "The rest are mutated variants");
        Check(state.Population.Skip(2).Count(g => g.Maneuvers[3].Active) >= 1, "Variants descend from both seeds");
        Check(EvolutionState.Initial(config, new[] { a, b }).ToJson() == state.ToJson(), "Seeded start is deterministic");
        Check(EvolutionState.Initial(config).Phase == 1, "Unseeded runs still start in phase 1");
        new EvolutionCore(config, state);
    }

    // Rondas de 3 y 4 luchadores: los rivales salen de la etiqueta y el asiento no se repite con el rival.
    private static void MultiFighterRounds()
    {
        RoundPlan[] plans = Schedule.ForGeneration(41, 0, 1, 16, 2, 6);
        Check(plans.Select(p => p.Fighters).SequenceEqual(new[] { 2, 2, 2, 2, 3, 2, 4, 2, 2, 2, 2, 2, 3, 2, 4, 2 }),
            "Fighters per round");
        RoundPlan four = plans.First(p => p.Fighters == 4);
        Check(four.Rivals.SequenceEqual(new[] { "chase", "edge", "random" }), "Rivals of a 4-fighter round");
        Check(RoundSetup.From(four).Rivals.SequenceEqual(four.Rivals), "Setup carries every rival");
        Check(plans.All(p => p.SeatOffset >= 0 && p.SeatOffset < p.Fighters), "Seat inside the arena");
        foreach (string opponent in plans.Select(p => p.Opponent).Distinct())
            Check(plans.Where(p => p.Opponent == opponent).Select(p => p.SeatOffset).Distinct().Count() > 1,
                "Each rival meets the bot from more than one seat: " + opponent);
        Check(plans.Count(p => p.Fan > 0 && p.Fighters > 2) > 0, "Some multi-fighter rounds use the fan");
    }

    private static readonly string[] Four = { "brawler:3", "model:OZY_NN", "genetic:Duelo", "model5:NN_V5_10M" };

    // S45: cuatro rivales elegidos, con duelos, rondas de 3 y rondas de 4.
    private static void ChosenRivalsCycle()
    {
        string[] cycle = Schedule.Cycle(Four);
        Check(cycle.SequenceEqual(new[]
        {
            "brawler:3", "model:OZY_NN", "genetic:Duelo", "model5:NN_V5_10M",
            "brawler:3+model:OZY_NN", "genetic:Duelo+model5:NN_V5_10M",
            "brawler:3+model:OZY_NN+genetic:Duelo", "model:OZY_NN+genetic:Duelo+model5:NN_V5_10M",
        }), "Cycle of four chosen rivals");
        Check(Schedule.Cycle(null) == Schedule.Opponents, "No rivals keeps the original cycle");
        // El último rival en pocas rondas (V5 es caro): solo en su duelo y en un grupo de 4, 4 de cada 16 rondas.
        string[] sparse = Schedule.Cycle(new[] { "b1", "b2", "b3", "v5" }, sparseLast: true);
        Check(sparse.SequenceEqual(new[] { "b1", "b2", "b3", "v5", "b1+b3", "b2+b3", "b1+b2+b3", "b2+b3+v5" }),
            "Sparse cycle keeps the last rival in two combinations");
        Check(Schedule.ForGeneration(45, 0, 1, 16, 2, 6, sparse).Select(p => p.Fighters)
            .SequenceEqual(new[] { 2, 2, 2, 2, 3, 3, 4, 4, 2, 2, 2, 2, 3, 3, 4, 4 }), "Sparse cycle keeps duels, trios and fours");
        Check(new EvolutionConfig { Rounds = 16, Rivals = new[] { "b1", "b2", "b3", "v5" }, SparseLast = true }.Cycle
            .SequenceEqual(sparse), "The config uses the sparse cycle");
        Check(GangFight.RunOptions.Parse(new[] { "--gf-mode", "evolve", "--gf-run-id", "x", "--gf-sparse-last" }, false).SparseLast,
            "--gf-sparse-last asks for the sparse cycle");
        Expect<ArgumentException>(() => Schedule.Cycle(new[] { "chase", "edge" }), "Exactly four rivals");
        RoundPlan[] plans = Schedule.ForGeneration(45, 0, 1, 16, 2, 6, cycle);
        Check(plans.Select(p => p.Fighters).SequenceEqual(new[] { 2, 2, 2, 2, 3, 3, 4, 4, 2, 2, 2, 2, 3, 3, 4, 4 }), "Fighters per round");
        Check(plans.All(p => p.SeatOffset >= 0 && p.SeatOffset < p.Fighters), "Seat inside the arena");
        Check(plans.Count(p => p.Fan > 0 && p.Fighters == 4) == 4, "Both 4-fighter rounds use the fan in phase 2");
    }

    // Cada arena sirve siempre la misma combinación de rivales: los modelos de red se cargan al crear la arena.
    private static void ArenaLayoutsFollowSchedule()
    {
        string[] cycle = Schedule.Cycle(Four);
        Check(Schedule.ArenaLayouts(8, 16, cycle).SequenceEqual(cycle), "8 arenas, one per combination");
        string[] twelve = Schedule.ArenaLayouts(12, 16, cycle);
        Check(twelve.Length == 12 && cycle.All(c => twelve.Contains(c)), "Every combination has an arena");
        Check(Schedule.ArenaLayouts(8, 4, Schedule.Opponents).SequenceEqual(new[] { "chase", "chase", "chase", "chase", "edge", "edge", "edge", "edge" }),
            "Only the combinations played get arenas");
        Expect<ArgumentException>(() => Schedule.ArenaLayouts(7, 16, cycle), "Too few arenas for eight combinations");
    }

    private static void DispatchByLayout()
    {
        var config = new EvolutionConfig { Population = 3, Rounds = 8, Seed = 5, Rivals = Four };
        var core = new EvolutionCore(config, EvolutionState.Initial(config));
        string four = "model:OZY_NN+genetic:Duelo+model5:NN_V5_10M";
        Check(core.TryNext(four, out RoundPlan plan) && plan.Opponent == four && plan.Fighters == 4, "An arena takes its own combination");
        int duels = 0;
        while (core.TryNext("brawler:3", out RoundPlan duel))
        {
            core.Report(duel, Synthetic(core.State.Population[duel.Individual], duel));
            duels++;
        }
        Check(duels == 3 && !core.GenerationComplete, "Each combination runs out on its own");
        core.Report(plan, Synthetic(core.State.Population[plan.Individual], plan));
        while (core.TryNext(out RoundPlan rest))
            core.Report(rest, Synthetic(core.State.Population[rest.Individual], rest));
        Check(core.GenerationComplete, "Every round is dispatched once");
        GenerationSummary summary = core.FinishGeneration();
        Check(summary.Labels.SequenceEqual(Schedule.Cycle(Four)), "One win column per combination");
        Check(summary.CsvRow(1).Split(',').Length == summary.CsvHeader.Split(',').Length, "Row matches the dynamic header");
        Check(summary.CsvHeader.StartsWith("generation,phase,best,mean,std,timeout_rate,diversity,seconds,win_brawler:3,"),
            "Header lists fixed columns, then each combination");
    }

    private static bool Near(double a, double b) => Math.Abs(a - b) < 1e-6;

    // FitnessTests.Weights
    private static void FitnessWeights()
    {
        var win = new RoundResult { Outcome = Outcome.Win, Seconds = 15, Hits = 20 };
        Check(Near(Fitness.Round(win, "chase", 30), 1 + .15 + .2), "Win with fast bonus and capped hits");
        var fall = new RoundResult { Outcome = Outcome.Loss, Seconds = 10, SelfEjection = true };
        Check(Near(Fitness.Round(fall, "edge", 30), -1.5), "Loss plus self ejection");
        var stall = new RoundResult { Outcome = Outcome.Timeout, Seconds = 30, Hits = 3 };
        Check(Near(Fitness.Round(stall, "chase", 30), -.3 + .06), "Timeout penalty");
        Check(Near(Fitness.Round(win, "passive", 30), 1 + .15), "Hits do not count against passive");
        var draw = new RoundResult { Outcome = Outcome.Draw, Seconds = 8 };
        Check(Near(Fitness.Round(draw, "edge", 30), 0), "Draw is zero");
        // Caer siempre penaliza; caer con rivales aún arriba penaliza mucho más.
        var bothFell = new RoundResult { Outcome = Outcome.Draw, Seconds = 8, Fell = true, RivalsStanding = 0 };
        Check(Near(Fitness.Round(bothFell, "edge", 30), Fitness.Fall), "Falling with nobody left still costs");
        var pushed = new RoundResult { Outcome = Outcome.Loss, Seconds = 8, Fell = true, RivalsStanding = 1 };
        Check(Near(Fitness.Round(pushed, "chase", 30), -1 + Fitness.Fall + Fitness.FallWithRivalsUp),
            "Falling while a rival stands costs much more");
        var crowd = new RoundResult { Outcome = Outcome.Loss, Seconds = 8, Fell = true, RivalsStanding = 3 };
        Check(Near(Fitness.Round(crowd, "chase", 30), Fitness.Round(pushed, "chase", 30)),
            "The rivals-up penalty applies once");
        Check(Fitness.FallWithRivalsUp <= 3 * Fitness.Fall && Fitness.Fall < 0, "Rivals-up penalty is much stronger");
        var offPassive = new RoundResult { Outcome = Outcome.Loss, Seconds = 8, Fell = true, RivalsStanding = 1 };
        Check(Near(Fitness.Round(offPassive, "passive", 30), -1 + Fitness.Fall + Fitness.FallWithRivalsUp),
            "Falling also costs against passive");
        float[] descriptor = Fitness.Descriptor(new[] { win, fall });
        Check(descriptor.Length == 16 && descriptor.All(v => v >= 0 && v <= 1), "Descriptor has 16 bounded values");
    }

    // ScheduleTests.CommonRandomNumbers
    private static void ScheduleCommonRandomNumbers()
    {
        RoundPlan[] one = Schedule.ForGeneration(41, 3, 5, 8, 1, 6);
        Check(one.Length == 40, "Population × rounds plans");
        for (int round = 0; round < 8; round++)
        {
            RoundPlan[] same = one.Where(p => p.RoundIndex == round).ToArray();
            Check(same.Length == 5 && same.Select(p => p.Individual).Distinct().Count() == 5, "Every individual plays each round");
            Check(same.All(p => p.Seed == same[0].Seed && p.Opponent == same[0].Opponent && p.SeatOffset == same[0].SeatOffset),
                "Common random numbers across individuals");
        }
        string[] opponents = one.Where(p => p.Individual == 0).Select(p => p.Opponent).ToArray();
        Check(opponents.Count(o => o == "chase") == 2 && opponents.Count(o => o == "edge") == 2 &&
              opponents.Count(o => o == "random") == 1 && opponents.Count(o => o == "passive") == 1 &&
              opponents.Count(o => o == "chase+edge") == 1 && opponents.Count(o => o == "chase+edge+random") == 1,
            "Opponent mix with one 3-fighter and one 4-fighter round");
        Check(one.All(p => p.Fan == 0), "No fan in phase 1");
        RoundPlan[] two = Schedule.ForGeneration(41, 3, 5, 8, 2, 6);
        Check(two.Count(p => p.Individual == 0 && p.Fan == 6) == 4, "Half the phase-2 rounds use the fan");
        Check(Schedule.ForGeneration(41, 4, 5, 8, 1, 6)[0].Seed != one[0].Seed, "Seeds change between generations");
        Check(Schedule.ForGeneration(41, 3, 5, 8, 1, 6)[7].Seed == one[7].Seed, "Schedule is deterministic");
    }

    // Final review #2: la orientación del ventilador sale de la ronda planificada, no del contador de la arena.
    private static void FanYawFollowsSeed()
    {
        RoundPlan[] plans = Schedule.ForGeneration(41, 7, 3, 8, 2, 6);
        foreach (RoundPlan plan in plans)
        {
            RoundSetup setup = RoundSetup.From(plan);
            Check(setup.FanYaw == RoundSetup.From(plans[plan.RoundIndex]).FanYaw, "Same fan yaw for every individual");
            Check(setup.FanYaw == 90 || setup.FanYaw == 180, "Fan yaw is one of the two arena layouts");
        }
        var yaws = Enumerable.Range(0, 64).Select(seed => new RoundSetup(seed, 0, 6, "chase").FanYaw).Distinct().ToArray();
        Check(yaws.Length == 2, "Both fan orientations occur across seeds");
    }

    private static EvolutionConfig SmallConfig() => new EvolutionConfig { Population = 6, Rounds = 4, Seed = 77 };

    private static RoundResult Synthetic(Genome genome, RoundPlan plan) => new RoundResult
    {
        Outcome = genome.Get(GeneTable.GrabDistance) > 1.9f ? Outcome.Win : Outcome.Loss,
        Seconds = 10 + plan.RoundIndex,
        Hits = (int)(genome.Get(GeneTable.AttackDistance) * 4),
        Kicks = plan.RoundIndex,
        ManeuverStarts = new int[Genome.ManeuverSlots],
    };

    private static void Play(EvolutionCore core, int generations)
    {
        for (int g = 0; g < generations; g++)
        {
            while (core.TryNext(out RoundPlan plan))
                core.Report(plan, Synthetic(core.State.Population[plan.Individual], plan));
            Check(core.GenerationComplete, "Generation complete after all reports");
            core.FinishGeneration();
        }
    }

    // EvolutionStateTests.DeterministicResume
    private static void DeterministicResume()
    {
        EvolutionConfig config = SmallConfig();
        var straight = new EvolutionCore(config, EvolutionState.Initial(config));
        Play(straight, 3);

        var first = new EvolutionCore(config, EvolutionState.Initial(config));
        Play(first, 2);
        string saved = first.State.ToJson();
        var resumed = new EvolutionCore(config, EvolutionState.FromJson(saved));
        Check(resumed.State.Generation == 2, "Resumed at generation 2");
        Play(resumed, 1);
        Check(resumed.State.ToJson() == straight.State.ToJson(), "Resume reproduces an uninterrupted run");
    }

    // EvolutionStateTests.ResumeDiscardsPartialGeneration
    private static void ResumeDiscardsPartialGeneration()
    {
        EvolutionConfig config = SmallConfig();
        string json = EvolutionState.Initial(config).ToJson();
        var core = new EvolutionCore(config, EvolutionState.FromJson(json));
        int total = config.Population * config.Rounds;
        for (int i = 0; i < total / 2; i++)
        {
            Check(core.TryNext(out RoundPlan plan), "Plan available");
            core.Report(plan, Synthetic(core.State.Population[plan.Individual], plan));
        }
        Check(!core.GenerationComplete, "Half a generation is not complete");
        var restarted = new EvolutionCore(config, EvolutionState.FromJson(json));
        int count = 0;
        while (restarted.TryNext(out _))
            count++;
        Check(count == total, "A restarted core asks for the whole generation again");
    }

    // EvolutionStateTests.PhaseSwitchOnPlateau
    private static void PhaseSwitchOnPlateau()
    {
        EvolutionConfig config = SmallConfig();
        config.Plateau = 2;
        var core = new EvolutionCore(config, EvolutionState.Initial(config));
        for (int g = 0; g < 3; g++)
        {
            while (core.TryNext(out RoundPlan plan))
                core.Report(plan, new RoundResult { Outcome = Outcome.Loss, Seconds = 5 });
            core.FinishGeneration();
        }
        Check(core.State.Phase == 2 && core.State.Stale == 0, "Plateau switches to phase 2");
        Check(core.State.Population.Length == config.Population, "Phase-2 population size");
        config.MaxGenerations = 3;
        Check(new EvolutionCore(config, core.State).Done, "Done at max generations");
    }

    private static void CsvRowMatchesHeader()
    {
        EvolutionConfig config = SmallConfig();
        var core = new EvolutionCore(config, EvolutionState.Initial(config));
        while (core.TryNext(out RoundPlan plan))
            core.Report(plan, Synthetic(core.State.Population[plan.Individual], plan));
        GenerationSummary summary = core.FinishGeneration();
        string row = summary.CsvRow(12.5);
        Check(row.Split(',').Length == summary.CsvHeader.Split(',').Length, "CSV row has every column");
        Check(row.StartsWith("0,1,") && !row.Contains(";"), "Generation and phase lead; invariant culture");
        Check(summary.BestWinRate.Keys.OrderBy(k => k).SequenceEqual(new[] { "chase", "edge" }),
            "Win rate per opponent");
    }
}
