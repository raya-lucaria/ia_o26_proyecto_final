using System;
using System.Collections.Generic;
using System.Linq;
using GangFight;
using GangFight.Genetic;
using Newtonsoft.Json.Linq;

internal static partial class GeneticTests
{
    private static void RunReportTests()
    {
        ReportShowsManeuverSuccessRate();
        EvaluationJsonKeepsEveryIndividual();
    }

    private static GenerationSummary SampleSummary(out Genome best)
    {
        best = FlyingKickGenome(0);
        int[] Used(int times) { var starts = new int[Genome.ManeuverSlots]; starts[3] = times; return starts; }
        var rounds = new[]
        {
            new RoundResult { Outcome = Outcome.Win, Seconds = 10, Hits = 4, AirHits = 2, Kicks = 2, ManeuverStarts = Used(3) },
            new RoundResult { Outcome = Outcome.Loss, Seconds = 12, Hits = 1, ManeuverStarts = Used(1) },
            new RoundResult { Outcome = Outcome.Win, Seconds = 9, Hits = 2, ManeuverStarts = Used(0) },
            new RoundResult { Outcome = Outcome.Timeout, Seconds = 30, ManeuverStarts = Used(0) },
        };
        return new GenerationSummary
        {
            Generation = 12,
            Phase = 2,
            Best = .8,
            BestIndex = 1,
            Fitness = new[] { .1, .8 },
            Descriptors = new[] { new float[Fitness.DescriptorLength], new float[Fitness.DescriptorLength] },
            Results = new[] { rounds, rounds },
            Opponents = new[] { "chase", "edge", "chase", "edge" },
            BestWinRate = new Dictionary<string, double> { ["chase"] = 1, ["edge"] = 0 },
        };
    }

    // Final review #5: el informe debe mostrar con qué frecuencia gana el bot en las rondas en que usa cada maniobra.
    private static void ReportShowsManeuverSuccessRate()
    {
        GenerationSummary summary = SampleSummary(out Genome best);
        string report = RunReport.BestReport(summary, best);
        Check(report.Contains("#3 ×4 en 2/4 rondas, gana 50 %"), "Maneuver uses, rounds and win rate when used:\n" + report);
        Check(report.Contains("aéreos: 2 (28.57 %)"), "Air-hit rate");
        Check(report.Contains("[adelante+Salto ×1]"), "Maneuver notation");
    }

    // Final review #5: el fitness y el comportamiento de cada individuo se guardan por generación.
    private static void EvaluationJsonKeepsEveryIndividual()
    {
        GenerationSummary summary = SampleSummary(out _);
        JObject json = JObject.Parse(RunReport.EvaluationJson(summary));
        Check((int)json["generation"] == 12 && (int)json["phase"] == 2, "Generation header");
        var individuals = (JArray)json["individuals"];
        Check(individuals.Count == 2 && (double)individuals[1]["fitness"] == .8, "Fitness per individual");
        Check(((JArray)individuals[0]["descriptor"]).Count == Fitness.DescriptorLength, "Descriptor per individual");
        var rounds = (JArray)individuals[1]["rounds"];
        Check(rounds.Count == 4 && (string)rounds[1]["opponent"] == "edge" && (string)rounds[1]["outcome"] == "Loss",
            "Per-round outcome and opponent");
        Check((int)rounds[0]["maneuver_starts"][3] == 3, "Per-round maneuver use");
    }
}
