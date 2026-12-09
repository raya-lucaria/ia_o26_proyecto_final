using System;
using System.Collections.Generic;
using GangFight;
using GangFight.Genetic;

internal static partial class GeneticTests
{
    private static void RunControllerTests()
    {
        ChaseApproachesAndKicks();
        EdgeGrabsWhenClose();
        EdgeReturnsToCenter();
        FlyingKickManeuver();
        CooldownBlocksRetrigger();
        KoAbortsManeuver();
        ResetClearsManeuver();
        ZeroDistanceIsFinite();
    }

    private static Perception Open(float toX, float toZ) => new Perception
    {
        HasTarget = true,
        ToRivalX = toX,
        ToRivalZ = toZ,
        RivalFromCenterX = toX,
        RivalFromCenterZ = toZ,
        HalfSize = 6,
        Grounded = true,
        CanJump = true,
        CanKick = true,
        CanHeadbutt = true,
        CanPunchLeft = true,
        CanPunchRight = true,
    };

    private static Genome FlyingKickGenome(int cooldown)
    {
        Genome genome = Genome.Seed(false);
        Maneuver m = genome.Maneuvers[3];
        m.Active = true;
        m.Priority = 1;
        m.DistMin = 1.5f;
        m.DistMax = 2.6f;
        m.Probability = 1;
        m.Cooldown = cooldown;
        m.Steps = new List<ManeuverStep>
        {
            new ManeuverStep { Dir = RelDir.Forward, Buttons = (int)FighterButtons.Jump, Duration = 1 },
            new ManeuverStep { Dir = RelDir.Forward, Buttons = 0, Duration = 2 },
            new ManeuverStep { Dir = RelDir.Forward, Buttons = (int)FighterButtons.Kick, Duration = 1 },
        };
        return genome;
    }

    // ControllerTests.ChaseApproachesAndKicks
    private static void ChaseApproachesAndKicks()
    {
        var controller = new GeneticController(Genome.Seed(false), 1);
        FighterCommand far = controller.Decide(Open(3, 0), 5);
        Check(far.X == 1 && far.Z == 0, "Chase approaches along +X");
        FighterCommand close = controller.Decide(Open(1, 0), 0);
        Check(close.Has(FighterButtons.Kick), "Chase kicks on beat 0 when close");
    }

    // ControllerTests.EdgeGrabsWhenClose
    private static void EdgeGrabsWhenClose()
    {
        var controller = new GeneticController(Genome.Seed(true), 1);
        FighterCommand command = controller.Decide(Open(1.2f, 0), 5);
        Check(command.Has(FighterButtons.LeftGrip) && command.Has(FighterButtons.RightGrip), "Edge grabs with both hands");
    }

    // ControllerTests.EdgeReturnsToCenter
    private static void EdgeReturnsToCenter()
    {
        var controller = new GeneticController(Genome.Seed(true), 1);
        Perception p = Open(-3, 0);
        p.SelfFromCenterX = p.HalfSize - .5f;
        p.ToRivalX = 3;
        FighterCommand command = controller.Decide(p, 5);
        Check(command.X == -1, "Edge returns toward the center near the border");
    }

    // ControllerTests.FlyingKickManeuver
    private static void FlyingKickManeuver()
    {
        var controller = new GeneticController(FlyingKickGenome(0), 1);
        Perception p = Open(0, 2);
        FighterButtons[] expected = { FighterButtons.Jump, 0, 0, FighterButtons.Kick };
        for (int i = 0; i < expected.Length; i++)
        {
            FighterCommand command = controller.Decide(p, 1 + i);
            Check(command.X == 0 && command.Z == 1 && command.Buttons == expected[i], $"Flying kick step {i}");
            if (i == 0)
                p.Grounded = false; // la maniobra sigue aunque el bot ya esté en el aire
        }
        Check(controller.ManeuverStarts[3] == 1, "One maneuver start counted");
    }

    // ControllerTests.CooldownBlocksRetrigger
    private static void CooldownBlocksRetrigger()
    {
        var controller = new GeneticController(FlyingKickGenome(10), 1);
        Perception p = Open(0, 2);
        for (int i = 0; i < 4; i++)
            controller.Decide(p, 1 + i);
        for (int i = 0; i < 10; i++)
        {
            controller.Decide(p, 5 + i);
            Check(controller.ActiveManeuver == -1, $"Cooldown decision {i}");
        }
        Check(controller.ManeuverStarts[3] == 1, "No retrigger during cooldown");
        controller.Decide(p, 15);
        Check(controller.ActiveManeuver == 3 && controller.ManeuverStarts[3] == 2, "Retriggers after cooldown");
    }

    // ControllerTests.KoAbortsManeuver
    private static void KoAbortsManeuver()
    {
        var controller = new GeneticController(FlyingKickGenome(0), 1);
        Perception p = Open(0, 2);
        controller.Decide(p, 1);
        Check(controller.ActiveManeuver == 3, "Maneuver running");
        p.SelfKo = true;
        FighterCommand command = controller.Decide(p, 2);
        Check(controller.ActiveManeuver == -1 && command.X == 0 && command.Z == 0 && command.Buttons == 0,
            "KO aborts the maneuver and idles");
    }

    // ControllerTests.ResetClearsManeuver
    private static void ResetClearsManeuver()
    {
        var controller = new GeneticController(FlyingKickGenome(0), 1);
        controller.Decide(Open(0, 2), 1);
        controller.Reset(2);
        Check(controller.ActiveManeuver == -1 && controller.ManeuverStarts[3] == 0, "Reset clears maneuver and counts");
    }

    // ControllerTests.ZeroDistanceIsFinite
    private static void ZeroDistanceIsFinite()
    {
        Genome genome = FlyingKickGenome(0);
        genome.Maneuvers[3].DistMin = 0;
        var controller = new GeneticController(genome, 1);
        for (int i = 0; i < 6; i++)
        {
            FighterCommand command = controller.Decide(Open(0, 0), i);
            Check(command.X is >= -1 and <= 1 && command.Z is >= -1 and <= 1, "Zero distance yields a valid command");
        }
        var edge = new GeneticController(Genome.Seed(true), 1);
        FighterCommand onTop = edge.Decide(Open(0, 0), 3);
        Check(onTop.X is >= -1 and <= 1, "Base behaviour at zero distance");
    }
}
