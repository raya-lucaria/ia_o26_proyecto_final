using System;
using System.Collections.Generic;
using System.IO;
using GangFight.Genetic;

internal static partial class GeneticTests
{
    private static void Check(bool condition, string name)
    {
        if (!condition) throw new InvalidOperationException(name);
    }

    public static void Run()
    {
        GenomeRoundTrip();
        GenomeRejectsWrongVersion();
        GenomeSeedsMatchTable();
        SeedsMatchArenaBot();
        RunControllerTests();
        RunOperatorTests();
        RunEvolutionTests();
        RunOptionsTests();
        RunFilesTests();
        RunReportTests();
        RunCombatBonusTests();
        RunCpuTossTests();
        BundledGenomesLoad();
        GeneticRoleIsAccepted();
        Console.WriteLine("GANGFIGHT_GENETIC_OK");
    }

    // Los genomas que se juegan en el menú (Resources/Genomes) deben cargar y validar.
    private static void BundledGenomesLoad()
    {
        string folder = Path.Combine(AppContext.BaseDirectory, "..", "..", "..", "..", "Assets", "GangFight", "Resources", "Genomes");
        string[] files = Directory.GetFiles(folder, "*.json");
        Check(files.Length >= 2, "Bundled genomes exist");
        foreach (string file in files)
        {
            Genome genome = Genome.FromJson(File.ReadAllText(file), Path.GetFileName(file));
            var controller = new GeneticController(genome, 7);
            for (int decision = 0; decision < 50; decision++)
                controller.Decide(Open(1.2f, .4f), decision);
        }
    }

    private static void GeneticRoleIsAccepted()
    {
        var play = GangFight.RunOptions.Parse(new[] { "--gf-opponents", "genetic:Duelo,genetic:Grupo,chase" }, true);
        Check(play.Roles[1] == "genetic:Duelo" && play.Roles[2] == "genetic:Grupo", "Genetic opponents in play");
        var duel = GangFight.RunOptions.Parse(new[] { "--gf-mode", "evaluate", "--gf-roles", "genetic:Duelo,edge", "--gf-events", "e.jsonl" }, false);
        Check(duel.Roles[0] == "genetic:Duelo", "Genetic role in evaluate");
        bool rejected = false;
        try { GangFight.RunOptions.Parse(new[] { "--gf-opponents", "genetic:" }, true); } catch (ArgumentException) { rejected = true; }
        Check(rejected, "Genetic role needs a genome name");
    }

    private static Genome WithThreeStepManeuver()
    {
        Genome genome = Genome.Seed(true);
        Maneuver maneuver = genome.Maneuvers[2];
        maneuver.Active = true;
        maneuver.Priority = .7f;
        maneuver.DistMin = 1.5f;
        maneuver.DistMax = 2.6f;
        maneuver.Airborne = Tri.No;
        maneuver.Probability = .4f;
        maneuver.Cooldown = 12;
        maneuver.Steps = new List<ManeuverStep>
        {
            new ManeuverStep { Dir = RelDir.Forward, Buttons = 1, Duration = 1 },
            new ManeuverStep { Dir = RelDir.Forward, Buttons = 0, Duration = 2 },
            new ManeuverStep { Dir = RelDir.ForwardLeft, Buttons = 32, Duration = 1 },
        };
        return genome;
    }

    // GenomeTests.RoundTrip
    private static void GenomeRoundTrip()
    {
        Genome original = WithThreeStepManeuver();
        Genome copy = Genome.FromJson(original.ToJson(), "roundtrip");
        Check(copy.Base.Length == original.Base.Length, "RoundTrip: base length");
        for (int i = 0; i < original.Base.Length; i++)
            Check(copy.Base[i] == original.Base[i], $"RoundTrip: base gene {i}");
        Check(copy.Maneuvers.Length == Genome.ManeuverSlots, "RoundTrip: slots");
        Maneuver a = original.Maneuvers[2], b = copy.Maneuvers[2];
        Check(b.Active && b.Priority == a.Priority && b.DistMin == a.DistMin && b.DistMax == a.DistMax &&
              b.Airborne == Tri.No && b.Probability == a.Probability && b.Cooldown == 12, "RoundTrip: maneuver fields");
        Check(b.Steps.Count == 3 && b.Steps[2].Dir == RelDir.ForwardLeft && b.Steps[2].Buttons == 32 &&
              b.Steps[1].Duration == 2, "RoundTrip: steps");
        Check(original.ToJson().Contains("\"dir\":\"Forward\""), "RoundTrip: enums as text in snake_case");
        Genome clone = original.Clone();
        clone.Maneuvers[2].Steps[0].Buttons = 63;
        clone.Base[0] = 99;
        Check(original.Maneuvers[2].Steps[0].Buttons == 1 && original.Base[0] != 99, "Clone is deep");
    }

    // GenomeTests.RejectsWrongVersion
    private static void GenomeRejectsWrongVersion()
    {
        string json = Genome.Seed(false).ToJson().Replace("\"version\":1", "\"version\":2");
        try
        {
            Genome.FromJson(json, "Campeon.json");
            throw new InvalidOperationException("RejectsWrongVersion: accepted");
        }
        catch (InvalidDataException error)
        {
            Check(error.Message.Contains("Campeon.json"), "RejectsWrongVersion: names the source");
        }
    }

    // Final review #3: Arena.Bot compara la distancia AL CUADRADO con 1.95, 1.65 y 1.1.
    private static void SeedsMatchArenaBot()
    {
        foreach (bool edge in new[] { false, true })
        {
            Genome seed = Genome.Seed(edge);
            Check(Math.Abs(seed.Get(GeneTable.GrabDistance) - Math.Sqrt(1.95)) < 1e-3, "Grab seed is sqrt(1.95)");
            Check(Math.Abs(seed.Get(GeneTable.AttackDistance) - Math.Sqrt(1.65)) < 1e-3, "Attack seed is sqrt(1.65)");
            Check(Math.Abs(seed.Get(GeneTable.HeadbuttDistance) - Math.Sqrt(1.1)) < 1e-3, "Headbutt seed is sqrt(1.1)");
        }
        foreach (int gene in new[] { GeneTable.GrabDistance, GeneTable.AttackDistance, GeneTable.HeadbuttDistance })
        {
            GeneSpec spec = GeneTable.Base[gene];
            Check(spec.Chase > spec.Min1 && spec.Chase < spec.Max1, $"Phase-1 range of {spec.Name} brackets the seed");
        }
    }

    // GenomeTests.SeedsMatchTable
    private static void GenomeSeedsMatchTable()
    {
        Check(Genome.Seed(false).Get(GeneTable.GrabChance) == 0, "Seed chase grab chance");
        Check(Genome.Seed(true).Get(GeneTable.GrabChance) == 1, "Seed edge grab chance");
        Check(GeneTable.Base.Length == 15, "Fifteen base genes");
        Check(Genome.Seed(true).Get(GeneTable.BeatPeriod) == 36, "Beat period seed");
        Genome edge = Genome.Seed(true);
        Check(edge.Maneuvers.Length == 8, "Eight maneuver slots");
        foreach (Maneuver maneuver in edge.Maneuvers)
            Check(!maneuver.Active && maneuver.Steps.Count >= 1, "Seed maneuvers inactive with a valid step");
    }
}
