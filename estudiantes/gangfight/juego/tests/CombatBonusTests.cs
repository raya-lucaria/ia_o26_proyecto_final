using GangFight.Genetic;

internal static partial class GeneticTests
{
    // Agarrar y lanzar: bonos por lanzar rivales, noquear y combos de noqueo con eliminación.
    private static void RunCombatBonusTests()
    {
        TrackerCountsRivalThrowsAndKnockouts();
        KnockoutThenThrowOutIsTheBigCombo();
        KnockoutThenEjectionWithoutThrow();
        LateOrForeignEventsAreNotCombos();
        BonusesAreCappedBelowAWin();
        BeingKnockedOutCosts();
    }

    private static (CombatTracker tracker, RoundResult result) Tracker()
    {
        var result = new RoundResult();
        return (new CombatTracker(0, result), result);
    }

    private static void TrackerCountsRivalThrowsAndKnockouts()
    {
        var (t, r) = Tracker();
        t.Throw(0, 1, 10);
        t.Throw(0, -1, 20);   // un objeto no cuenta
        t.Throw(2, 1, 30);    // otro lanzador no cuenta
        t.Ko(1, 0, 40);
        t.Ko(1, 2, 50);       // noqueo ajeno no cuenta
        Check(r.RivalThrows == 1 && r.Knockouts == 1, "Only the bot's rival throws and knockouts count");
    }

    private static void KnockoutThenThrowOutIsTheBigCombo()
    {
        var (t, r) = Tracker();
        t.Ko(1, 0, 100);
        t.Throw(0, 1, 100 + 140);      // 2,8 s después del noqueo
        t.Eliminated(1, 0, 240 + 120); // sale 2,4 s después del lanzamiento
        Check(r.Ejections == 1 && r.KoThrowEjections == 1 && r.KoEjections == 0, "KO, throw within 3 s, out: big combo");
    }

    private static void KnockoutThenEjectionWithoutThrow()
    {
        var (t, r) = Tracker();
        t.Ko(2, 0, 0);
        t.Eliminated(2, 0, 195);       // 3,9 s después del noqueo, sin lanzarlo
        Check(r.Ejections == 1 && r.KoEjections == 1 && r.KoThrowEjections == 0, "KO then ejection within 4 s");
    }

    private static void LateOrForeignEventsAreNotCombos()
    {
        var (t, r) = Tracker();
        t.Ko(1, 0, 0);
        t.Eliminated(1, 0, 201);       // más de 4 s
        t.Ko(2, 0, 1000);
        t.Throw(0, 2, 1151);           // lanzado más de 3 s después del noqueo
        t.Eliminated(2, 0, 1160);      // sigue dentro de 4 s del noqueo: combo pequeño
        t.Ko(3, 0, 2000);
        t.Eliminated(3, 1, 2050);      // lo sacó otro
        Check(r.Ejections == 2 && r.KoThrowEjections == 0 && r.KoEjections == 1, "Late or foreign events are not combos");
    }

    private static void BonusesAreCappedBelowAWin()
    {
        var greedy = new RoundResult
        {
            Outcome = Outcome.Loss, Seconds = 30, Hits = 50, RivalThrows = 20, Knockouts = 20,
            KoEjections = 5, KoThrowEjections = 5, Ejections = 10,
        };
        double bonus = Fitness.Round(greedy, "chase", 30) - Fitness.Loss;
        Check(Near(bonus, .2 + .09 + .12 + .25), "Every bonus is capped");
        Check(bonus < .7, "All bonuses together stay well below a win");
        var combo = new RoundResult { Outcome = Outcome.Win, Seconds = 30, KoThrowEjections = 1, Knockouts = 1, RivalThrows = 1 };
        Check(Near(Fitness.Round(combo, "chase", 30), 1 + .2 + .04 + .03), "One KO-throw-out combo");
        var small = new RoundResult { Outcome = Outcome.Win, Seconds = 30, KoEjections = 1, Knockouts = 1 };
        Check(Near(Fitness.Round(small, "chase", 30), 1 + .1 + .04), "One KO-ejection combo");
    }

    private static void BeingKnockedOutCosts()
    {
        var (t, r) = Tracker();
        t.Ko(0, 1, 10);       // noquean al bot
        t.Ko(0, -1, 20);      // sin atacante también cuenta
        t.Ko(1, 2, 30);       // noqueo ajeno, no
        Check(r.KnockedOut == 2, "Knockouts suffered by the bot are counted");
        var once = new RoundResult { Outcome = Outcome.Win, Seconds = 30, KnockedOut = 1 };
        Check(Near(Fitness.Round(once, "chase", 30), 1 - .1), "Being knocked out once costs 0.1");
        var often = new RoundResult { Outcome = Outcome.Loss, Seconds = 30, KnockedOut = 9 };
        Check(Near(Fitness.Round(often, "chase", 30), -1 - .3), "The knockout penalty is capped at 0.3");
    }
}
