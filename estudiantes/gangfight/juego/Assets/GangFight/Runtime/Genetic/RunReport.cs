using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Text;
using Newtonsoft.Json;

namespace GangFight.Genetic
{
    /// <summary>Textos de una corrida: informe legible del mejor y evaluación completa de cada generación. Sin Unity.</summary>
    public static class RunReport
    {
        private static readonly string[] ButtonNames = { "Salto", "ManoIzq", "ManoDer", "Brazos", "Cabezazo", "Patada" };

        private static string F(double value) => value.ToString("0.##", CultureInfo.InvariantCulture);

        public static string BestReport(GenerationSummary summary, Genome genome)
        {
            RoundResult[] rounds = summary.Results[summary.BestIndex];
            var text = new StringBuilder();
            text.AppendLine($"Mejor de la generación {summary.Generation} (fase {summary.Phase}), fitness {F(summary.Best)}");
            text.AppendLine("Victorias: " + string.Join(", ", summary.BestWinRate.Select(pair => $"{pair.Key} {F(pair.Value * 100)} %")));
            int hits = rounds.Sum(r => r.Hits), air = rounds.Sum(r => r.AirHits);
            text.AppendLine($"Golpes conectados: {hits}, aéreos: {air} ({F(hits == 0 ? 0 : 100.0 * air / hits)} %)");
            text.AppendLine($"Rivales lanzados: {rounds.Sum(r => r.RivalThrows)}, noqueos: {rounds.Sum(r => r.Knockouts)}, " +
                            $"eliminaciones: {rounds.Sum(r => r.Ejections)}, noqueo y fuera: {rounds.Sum(r => r.KoEjections)}, " +
                            $"noqueo, lanzamiento y fuera: {rounds.Sum(r => r.KoThrowEjections)}, " +
                            $"lo noquearon: {rounds.Sum(r => r.KnockedOut)}");
            text.AppendLine();
            text.AppendLine("Genes base:");
            for (int g = 0; g < GeneTable.Base.Length; g++)
                text.AppendLine($"  {GeneTable.Base[g].Name} = {F(genome.Base[g])}");
            text.AppendLine();
            text.AppendLine("Maniobras activas (usos, rondas en que se usó y victorias en esas rondas):");
            for (int slot = 0; slot < genome.Maneuvers.Length; slot++)
            {
                Maneuver m = genome.Maneuvers[slot];
                if (!m.Active)
                    continue;
                int Starts(RoundResult r) => r.ManeuverStarts != null && slot < r.ManeuverStarts.Length ? r.ManeuverStarts[slot] : 0;
                RoundResult[] used = rounds.Where(r => Starts(r) > 0).ToArray();
                int uses = rounds.Sum(Starts);
                string wins = used.Length == 0 ? "—" : F(100.0 * used.Count(r => r.Outcome == Outcome.Win) / used.Length) + " %";
                text.AppendLine($"  #{slot} ×{uses} en {used.Length}/{rounds.Length} rondas, gana {wins}  {Describe(m)}");
            }
            return text.ToString();
        }

        /// <summary>Fitness, descriptor y resultado de cada ronda de cada individuo de la generación evaluada.</summary>
        public static string EvaluationJson(GenerationSummary summary) => JsonConvert.SerializeObject(new
        {
            generation = summary.Generation,
            phase = summary.Phase,
            best_index = summary.BestIndex,
            individuals = summary.Fitness.Select((fitness, i) => new
            {
                fitness,
                descriptor = summary.Descriptors[i],
                rounds = summary.Results[i].Select((r, round) => new
                {
                    opponent = summary.Opponents != null && round < summary.Opponents.Length ? summary.Opponents[round] : null,
                    outcome = r.Outcome.ToString(),
                    seconds = r.Seconds,
                    self_ejection = r.SelfEjection,
                    fell = r.Fell,
                    rivals_standing = r.RivalsStanding,
                    hits = r.Hits,
                    air_hits = r.AirHits,
                    grabs = r.Grabs,
                    punches = r.Punches,
                    kicks = r.Kicks,
                    headbutts = r.Headbutts,
                    throws = r.Throws,
                    jumps = r.Jumps,
                    rival_throws = r.RivalThrows,
                    knockouts = r.Knockouts,
                    ejections = r.Ejections,
                    ko_ejections = r.KoEjections,
                    ko_throw_ejections = r.KoThrowEjections,
                    knocked_out = r.KnockedOut,
                    maneuver_starts = r.ManeuverStarts,
                }),
            }),
        }, Formatting.None);

        public static string Describe(Maneuver m)
        {
            var conditions = new List<string> { $"dist {F(m.DistMin)}–{F(m.DistMax)}" };
            if (m.Airborne != Tri.Any) conditions.Add(m.Airborne == Tri.Yes ? "aire" : "suelo");
            if (m.RivalKo != Tri.Any) conditions.Add(m.RivalKo == Tri.Yes ? "rival KO" : "rival activo");
            if (m.NearEdge != Tri.Any) conditions.Add((m.NearEdge == Tri.Yes ? "borde <" : "borde >") + F(m.EdgeThreshold));
            if (m.Gripping != Tri.Any) conditions.Add(m.Gripping == Tri.Yes ? "agarrando" : "sin agarre");
            conditions.Add($"p {F(m.Probability)}");
            conditions.Add($"enfriamiento {m.Cooldown}");
            string steps = string.Join(" ", m.Steps.Select(step =>
            {
                var parts = new List<string> { DirectionName(step.Dir) };
                for (int b = 0; b < ButtonNames.Length; b++)
                    if ((step.Buttons & (1 << b)) != 0)
                        parts.Add(ButtonNames[b]);
                return $"[{string.Join("+", parts)} ×{step.Duration}]";
            }));
            return $"{string.Join(", ", conditions)} → {steps}";
        }

        private static string DirectionName(RelDir dir) => dir switch
        {
            RelDir.Forward => "adelante",
            RelDir.Back => "atrás",
            RelDir.Left => "izquierda",
            RelDir.Right => "derecha",
            RelDir.ForwardLeft => "adelante-izq",
            RelDir.ForwardRight => "adelante-der",
            _ => "quieto",
        };
    }
}
