namespace Sonido;

// The eight luchadores' little voices. Same order as the game's cast.
static class Luchadores
{
    public sealed record Actor(string Name, double Pitch, double Size, double Shout, double Rough, double Breath, double Vibrato, double VibratoHz,
        (string words, double[] tune) Hello, (string words, double[] tune) Win);

    public static readonly Actor[] Cast =
    {
        // Órale, órale.
        new("chile", 208, 1.24, .85, .14, .07, .015, 5.5, ("o120 r24 a90 l50 e190", new[] { 1, 1.3, 1.2, .9 }), ("o130 r24 a90 l50 e120 _40 o90 r24 a90 l50 e330", new[] { 1, 1.25, 1, 1.05, 1.5, 1.35, .95 })),
        // A sailor: ¡ea, ea!
        new("marea", 158, 1.1, .7, .2, .09, .015, 5, ("e110 a240", new[] { 1.0, 1.25, .9 }), ("e120 a180 _50 e110 a420", new[] { 1.0, 1.2, 1, 1.4, 1.3, .9 })),
        // The street vendor's cry: ¡elooote!
        new("elote", 236, 1.32, .75, .06, .08, .03, 6, ("e90 l55 o260 t45 e150", new[] { 1.0, 1.02, 1.35, 1.35, 1.0 }), ("e100 l55 o620 t45 e260", new[] { 1.0, 1.35, 1.38, 1.36, 1.12, 1 })),
        // A grandmother: ¡ay, mijo!
        new("jacaranda", 262, 1.26, .45, .1, .2, .065, 6.8, ("a140 i90 _30 m50 i90 j70 o190", new[] { 1.25, 1.35, 1.1, 1.05, .85 }), ("e90 s110 o150 _40 m50 i90 j70 o320", new[] { 1.1, 1.35, 1.2, 1.3, 1.1, .85 })),
        // A footballer, so: ¡gooool!
        new("nopal", 214, 1.18, .95, .12, .07, .02, 5.5, ("b40 a110 m60 o120 s120", new[] { 1, 1.25, 1.1 }), ("g40 o1150 l120", new[] { 1.1, 1.45, 1.5, 1.48, 1.35, 1.1 })),
        // A dancer: ¡olé!
        new("pitaya", 338, 1.45, .6, .0, .12, .03, 6.2, ("o100 l55 e230", new[] { 1, 1.1, 1.4, 1.2 }), ("o110 l55 e170 _50 o100 l55 e430", new[] { 1.0, 1.3, 1, 1.5, 1.45, 1.2 })),
        // A charro: ¡ajúa!
        new("obsidiana", 138, 1.02, .9, .16, .06, .02, 5.2, ("a90 j70 u110 a260", new[] { 1, 1, 1.35, 1.2 }), ("a110 j80 u220 a760", new[] { 1.1, 1.2, 2.0, 2.05, 1.7, 1.25 })),
        // The catrina laughs.
        new("cempasuchil", 292, 1.3, .5, .0, .34, .045, 4.6, ("u330 i180", new[] { .9, 1.25, 1.05 }), ("j60 a90 j60 a90 j60 a90 j60 a90 j60 a280", new[] { 1.4, 1.5, 1.35, 1.25, 1.15, .9 }))
    };

    private static Voz Mouth(Actor a, Rng r, double shout = 0) => new()
    {
        Pitch = r.Near(a.Pitch, .04), Size = r.Near(a.Size, .02), Shout = Math.Min(1.1, a.Shout + shout), Rough = a.Rough, Breath = a.Breath,
        Vibrato = a.Vibrato, VibratoHz = a.VibratoHz, Tilt = 3400
    };

    private static Wave Finish(Wave w, double lufs) =>
        w.Filter(Biquad.High(140), Biquad.Peak(1500, .8, 2), Biquad.HighShelf(5000, 4)).Normalize(-4).Compress(-18, 2.6, .004, .09).Saturate(1.5, .05).Level(lufs, -1.5).Trim(-50, .03);

    public static Wave Hurt(Actor a, Rng r, int variant)
    {
        var (words, tune) = variant switch
        {
            0 => ("u110", new[] { 1.45, .95 }),
            1 => ("a110 i110", new[] { 1.35, 1.6, 1.15 }),
            2 => ("A70 u130", new[] { 1.5, 1.2, .8 }),
            3 => ("a80 u170", new[] { 1.5, 1.55, 1 }),
            _ => ("u90 i130", new[] { 1.2, 1.7, 1.3 })
        };
        return Finish(Mouth(a, r, .15).Say(r, words, tune, new[] { 1, 1, .7 }), -15.5);
    }

    // Going down dizzy.
    public static Wave Down(Actor a, Rng r, int variant)
    {
        Voz mouth = Mouth(a, r, -.2);
        mouth.Vibrato = .09;
        mouth.VibratoHz = 5;
        return Finish(variant == 0
            ? mouth.Say(r, "a200 u360 A220", new[] { 1.5, 1.35, 1, .8, .55 }, new[] { 1, 1, .8, .55, .2 })
            : mouth.Say(r, "o170 i220 o240 m160", new[] { 1.1, 1.4, .95, .75, .5 }, new[] { 1, .9, .8, .5, .2 }), -16.5);
    }

    public static Wave Effort(Actor a, Rng r, int variant)
    {
        var (words, tune) = variant switch
        {
            0 => ("h30 u95 p30", new[] { 1.05, 1.4 }),
            1 => ("i70 a170", new[] { 1.5, 1.6, 1.15 }),
            _ => ("h30 e130", new[] { 1.25, 1.35, 1.1 })
        };
        return Finish(Mouth(a, r, .1).Say(r, words, tune), -17);
    }

    // Thrown out of the round: the cry drops as it gets further away.
    public static Wave Fall(Actor a, Rng r, int variant)
    {
        Voz mouth = Mouth(a, r, .3);
        mouth.Vibrato = .05;
        mouth.VibratoHz = 7.5;
        Wave w = variant == 0
            ? mouth.Say(r, "a1500", new[] { 1.7, 1.85, 1.7, 1.45, 1.2, .9 }, new[] { .8, 1, .9, .7, .45, .15 })
            : mouth.Say(r, "n90 o1250", new[] { 1.4, 1.75, 1.7, 1.45, 1.15, .85 }, new[] { .7, 1, .9, .7, .4, .12 });
        // Air takes the brightness away with distance.
        var far = new Svf();
        for (int i = 0; i < w.Length; i++)
        {
            far.Run(w.L[i], 9000 * Math.Pow(.16, (double)i / w.Length), .7);
            w.L[i] = (float)far.Low;
        }
        return Finish(w, -15);
    }

    public static Wave Hello(Actor a, Rng r) => Finish(Mouth(a, r).Say(r, a.Hello.words, a.Hello.tune), -15.5);
    public static Wave Win(Actor a, Rng r) => Finish(Mouth(a, r, .1).Say(r, a.Win.words, a.Win.tune), -14.5);
}
