using System;
using System.Collections.Generic;
using System.Linq;

namespace GangFight.Genetic
{
    public enum Outcome { Win, Loss, Draw, Timeout }

    /// <summary>Resultado y contadores del asiento evolucionado en una ronda.</summary>
    public sealed class RoundResult
    {
        public Outcome Outcome;
        public float Seconds;
        public bool SelfEjection;
        /// <summary>Si cayó de la plataforma y cuántos rivales seguían arriba en ese momento.</summary>
        public bool Fell;
        public int RivalsStanding;
        public int Hits, AirHits, Grabs, Punches, Kicks, Headbutts, Throws, Jumps;
        /// <summary>Lanzamientos de rivales (no objetos), noqueos, eliminaciones acreditadas y combos (ver CombatTracker).</summary>
        public int RivalThrows, Knockouts, Ejections, KoEjections, KoThrowEjections;
        /// <summary>Veces que noquearon al bot en la ronda.</summary>
        public int KnockedOut;
        public int[] ManeuverStarts;
    }

    /// <summary>Pesos del fitness (spec §5.7). Único lugar para ajustarlos.</summary>
    public static class Fitness
    {
        public const double Win = 1, Loss = -1, Draw = 0, Timeout = -.3, FastWin = .3, SelfEjection = -.5;
        public const double PerHit = .02, MaxHitBonus = .2;
        /// <summary>Caer siempre cuesta; caer mientras algún rival sigue arriba cuesta además mucho más (una sola vez).</summary>
        public const double Fall = -.25, FallWithRivalsUp = -.75;
        /// <summary>
        /// Agarrar y lanzar: bono chico por lanzar a un rival, algo mayor por noquear, y algo más por rematar.
        /// Noquear y sacar al rival en 4 s da KoEjection; noquearlo, lanzarlo en 3 s y que ese lanzamiento lo saque da
        /// KoThrowEjection en su lugar. Todos los bonos juntos, golpes incluidos, suman 0,66: ganar pesa mucho más
        /// (reglas v6; en v5 eran .06/.18, .25, .5 y tope .5, y el bot se volvió codicioso).
        /// </summary>
        public const double PerRivalThrow = .03, MaxRivalThrowBonus = .09, PerKnockout = .04, MaxKnockoutBonus = .12;
        public const double KoEjection = .1, KoThrowEjection = .2, MaxComboBonus = .25;
        /// <summary>Cada noqueo recibido cuesta, para que no se exponga por buscar el combo (v7; en v6 era -.1 y tope -.3).</summary>
        public const double PerKnockedOut = -.2, MaxKnockedOutPenalty = -.6;
        public const int DescriptorLength = 8 + Genome.ManeuverSlots;

        public static double Round(RoundResult r, string opponent, float timeLimit)
        {
            double score = r.Outcome switch
            {
                Outcome.Win => Win + FastWin * Math.Max(0, 1 - r.Seconds / timeLimit),
                Outcome.Loss => Loss,
                Outcome.Timeout => Timeout,
                _ => Draw,
            };
            if (r.Fell)
                score += Fall + (r.RivalsStanding > 0 ? FallWithRivalsUp : 0);
            score += Math.Max(MaxKnockedOutPenalty, PerKnockedOut * r.KnockedOut);
            if (opponent == "passive")
                return r.Outcome == Outcome.Win ? score : Math.Min(score, 0);
            if (r.SelfEjection)
                score += SelfEjection;
            return score + Math.Min(MaxHitBonus, PerHit * r.Hits)
                + Math.Min(MaxRivalThrowBonus, PerRivalThrow * r.RivalThrows)
                + Math.Min(MaxKnockoutBonus, PerKnockout * r.Knockouts)
                + Math.Min(MaxComboBonus, KoEjection * r.KoEjections + KoThrowEjection * r.KoThrowEjections);
        }

        /// <summary>Tasas por ronda de 8 conductas, cada una como t/(1+t), más el uso relativo de cada maniobra.</summary>
        public static float[] Descriptor(IEnumerable<RoundResult> rounds)
        {
            RoundResult[] list = rounds.ToArray();
            var descriptor = new float[DescriptorLength];
            if (list.Length == 0)
                return descriptor;
            float[] totals =
            {
                list.Sum(r => r.Grabs), list.Sum(r => r.Punches), list.Sum(r => r.Kicks), list.Sum(r => r.Headbutts),
                list.Sum(r => r.AirHits), list.Sum(r => r.Throws), list.Sum(r => r.Jumps), list.Count(r => r.SelfEjection),
            };
            for (int i = 0; i < totals.Length; i++)
            {
                float rate = totals[i] / list.Length;
                descriptor[i] = rate / (1 + rate);
            }
            var starts = new float[Genome.ManeuverSlots];
            foreach (RoundResult r in list)
                if (r.ManeuverStarts != null)
                    for (int slot = 0; slot < starts.Length && slot < r.ManeuverStarts.Length; slot++)
                        starts[slot] += r.ManeuverStarts[slot];
            float sum = starts.Sum();
            for (int slot = 0; slot < starts.Length; slot++)
                descriptor[8 + slot] = sum > 0 ? starts[slot] / sum : 0;
            return descriptor;
        }
    }
}
