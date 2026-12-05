namespace Sonido;

// Menus, bells and warnings. The interface looks like a printed fight poster, so it sounds like a print shop: wooden type,
// paper, ink and a press.
static class Avisos
{
    private static Wave Type(Rng r, double hz)
    {
        var w = new Wave(.12);
        Materials.Ring(w, 0, .00035, (r.Near(hz, .02), .028, 1), (hz * 2.4, .015, .4), (hz * 3.9, .009, .22));
        return w.Add(Golpes.Crack(r, 1200, 3000, .0009, 1, .001), 0, .22);
    }

    // A sheet sliding or turning; `rise` above 1 opens, below 1 closes.
    private static Wave Paper(Rng r, double length, double hz, double rise, double crisp = .5)
    {
        var w = new Wave(length * 1.15);
        var f = new Svf();
        Drift flutter = new(r, 38), slow = new(r, 14);
        for (int i = 0; i < w.Length; i++)
        {
            double u = Math.Min(1, (double)i / Dsp.N(length));
            f.Run(r.Signed(), hz * Math.Pow(rise, u) * (1 + .15 * slow.Next()), 1.1);
            w.L[i] = (float)(f.Band * Math.Pow(Math.Sin(Math.PI * Math.Pow(u, .8)), 1.4) * (1 - crisp + crisp * Math.Abs(flutter.Next()) * 1.8));
        }
        return w.Add(Materials.Grit(r, length, (int)(length * 120), 2500, 8500), 0, .12);
    }

    // The press coming down on the sheet.
    private static Wave Stamp(Rng r, double weight)
    {
        var w = new Wave(.3);
        w.Add(Golpes.Thud(r, 92 / weight, 310, 7, .02 + .012 * weight, 1.8), 0, .8);
        w.Add(Type(r, 980), 0, .5).Add(Type(r, 1460), .006, .35);
        var iron = new Wave(.4);
        Materials.Ring(iron, 0, .0005, (430, .1, .6), (1130, .08, .5), (2040, .05, .4), (3300, .03, .25));
        return w.Add(iron, .004, .22 * weight).Add(Paper(r, .05, 3200, .7), .004, .35);
    }

    private static Wave Notes(Rng r, double gap, double velocity, params double[] midi)
    {
        var w = new Wave(gap * midi.Length + .7);
        for (int i = 0; i < midi.Length; i++)
            w.Add(Teclas.Marimba(r, midi[i], velocity, .35), i * gap, .7);
        return w;
    }

    private static Wave Soft(Wave w, double lufs) => w.Filter(Biquad.High(110)).Level(lufs, -3, .08).Trim(-58, .03);

    // ---------- Menus ----------
    public static Wave Move(Rng r, int i) => Soft(Type(r, 1500 + i * 70).Add(Paper(r, .03, 4200, .8), 0, .16), -27);
    public static Wave Choose(Rng r) => Soft(Stamp(r, 1).Add(Notes(r, .065, .75, 69, 76), .012, .6), -17);
    public static Wave Back(Rng r) => Soft(Paper(r, .13, 4600, .45).Gain(.8).Add(Notes(r, .065, .5, 76, 69), .02, .34).Add(Type(r, 1150), .1, .3), -21);
    public static Wave Change(Rng r, int i) => Soft(Paper(r, .06, 3000, 1.7).Add(Type(r, 1250 + i * 110), .045, .8), -21.5);
    public static Wave Fighter(Rng r) => Soft(Golpes.Cloth(r, .03).Gain(.5).Add(Golpes.Pop(r.Near(390, .08), -.45, .03, .022, 1.6), .035, .7).Add(Golpes.Dough(r, 1.1, .016, .3), .035, .5).Add(Type(r, 1300), .05, .25), -18.5);
    public static Wave Color(Rng r, int i)
    {
        // A fat brush full of ink.
        var w = new Wave(.1).Add(Golpes.Sticky(r, .045), 0, .5).Add(Golpes.Pop(r.Near(520, .06) * (1 + i * .12), .6, .02, .018, 1.5), .04, .7).Add(Materials.Bubbles(r, .05, 5, 800, 2400), .05, .5);
        return Soft(w.Add(Paper(r, .09, 2600, 1.3), .02, .3), -19);
    }
    public static Wave Dough(Rng r) => Soft(Golpes.Grab(r).Add(Golpes.Dough(r, .85, .03, .35), .07, .8).Add(Golpes.Pop(r.Near(300, .1), -.3, .03, .03, 1.5), .08, .6), -18.5);
    public static Wave Stage(Rng r) => Soft(Paper(r, .24, 1500, 2.3, .65).Add(Paper(r, .16, 3000, .6), .13, .6).Add(Stamp(r, 1.1), .25, .9), -17.5);
    public static Wave Join(Rng r) => Soft(Golpes.Pop(360, -.4, .03, .025, 1.6).Add(Type(r, 1500), 0, .4).Add(Notes(r, .07, .8, 69, 76, 81), .02, .6), -17);
    public static Wave Pause(Rng r) => Soft(Stamp(r, .9).Add(Notes(r, .09, .6, 76, 69, 64), .02, .45), -18.5);
    public static Wave Resume(Rng r) => Soft(Type(r, 1400).Add(Notes(r, .07, .65, 64, 69, 76), .01, .55), -18.5);
    public static Wave Ready(Rng r)
    {
        var w = new Wave(.1);
        w.Add(Stamp(r, 1.5), 0, 1.2);
        w.Add(Cuerdas.Strum(r, Cuerdas.Vihuela, new[] { 57.0, 64, 69, 73, 76 }, .7, 1, true, .03, .2), .03, .8);
        w.Add(Notes(r, .07, .9, 69, 73, 76, 81), .05, .5);
        return Soft(w, -15);
    }

    // The striped curtain: six strips of paper crossing the screen.
    public static Wave Curtain(Rng r, bool closes)
    {
        var w = new Wave(.5, true);
        for (int i = 0; i < 6; i++)
        {
            double pan = (closes ? -1 : 1) * (i / 2.5 - 1);
            w.Add(Paper(r, .15, r.Near(closes ? 1500 : 2300, .1), closes ? 1.9 : .55, .6), i * .028, .5, pan * .85);
        }
        if (closes)
            w.Add(Golpes.Thud(r, 90, 260, 6, .03, 1.5), .2, .35);
        return w.Filter(Biquad.High(140)).Level(-20, -3, .1).Trim(-58, .03);
    }

    // ---------- The fight ----------
    // Three beats before the bell: a drum, a snare and a wooden block that climbs.
    public static Wave Count(Rng r, int step)
    {
        var w = new Wave(.1, true);
        w.Add(Percusion.Tambora(r, .95), 0, .9);
        w.Add(Percusion.Snare(r, .8), 0, .42, .15);
        w.Add(Percusion.Clave(r, 880 * Dsp.Semis(step * 2), .1), 0, .62, -.1);
        if (step == 2)
            for (int i = 0; i < 6; i++)
                w.Add(Percusion.Snare(r, .25 + i * .07), .42 + i * .058, .5, .1);
        return w.Add(w.Copy().Through(Ecos.Of("itam")), 0, .5).Level(-12, -1.5).Trim(-52, .05);
    }

    public static Wave Fight(Rng r)
    {
        var w = new Wave(.1, true);
        w.Add(Percusion.RingBell(r, 1), 0, .8);
        w.Add(Percusion.Tambora(r, 1, true), 0, .9);
        w.Add(Percusion.Cymbal(r, .9, 4200), 0, .3, .1);
        w.Add(Golpes.Gust(r, 500, .09), 0, .4);
        return w.Level(-9, -1).Trim(-50, .4);
    }

    public static Wave End(Rng r)
    {
        Wave bell = Percusion.RingBell(r, 3).ToStereo();
        return bell.Add(bell.Copy().Through(Ecos.Of("itam")), 0, .4).Level(-11, -1.2).Trim(-50, .4);
    }

    // Sudden death: the Aztec death whistle, which screams like a person, over drums and a conch.
    public static Wave Sudden(Rng r)
    {
        var w = new Wave(3.2, true);
        for (int voice = 0; voice < 3; voice++)
        {
            var scream = new Wave(2.4);
            Svf a = new(), b = new(), c = new();
            Drift shake = new(r, 23), wander = new(r, 5), rough = new(r, 90);
            double phase = 0, hz = r.Range(760, 960), peak = r.Range(.2, .35);
            for (int i = 0; i < scream.Length; i++)
            {
                double u = (double)i / scream.Length, bend = 1 + .22 * Math.Sin(Math.PI * Math.Min(1, u / peak)) - .3 * u + .05 * wander.Next() + .02 * shake.Next();
                phase += hz * bend / Dsp.Rate;
                double saw = 2 * (phase - Math.Floor(phase)) - 1, x = r.Signed() * 1.2 + saw * .5;
                a.Run(x, hz * bend * 1.25, 5);
                b.Run(x, 2250 * bend, 6);
                c.Run(x, 3500 * bend, 5);
                scream.L[i] = (float)((a.Band + b.Band * 1.1 + c.Band * .6) * (.7 + .45 * rough.Next()) * Dsp.Smooth(u * 12) * Math.Pow(1 - u, .7));
            }
            w.Add(scream.Normalize(-6), voice * .09, .85, voice * .7 - .7);
        }
        w.Add(Vientos.Conch(r, 45, 1.8, 1).Normalize(-6), 0, .3);
        foreach (double at in new[] { 0.0, .5, .75, 1 })
            w.Add(Percusion.Huehuetl(r, 1), at, .45);
        return w.Add(w.Copy().Through(Ecos.Of("volcan")), 0, .5).Level(-12.5, -1.5).Trim(-52, .4);
    }

    public static Wave Confetti(Rng r)
    {
        var w = new Wave(1.5, true);
        w.Add(Golpes.Pop(240, 1.5, .01, .03, 2), 0, .8).Add(Golpes.Crack(r, 600, 1900, .004, 4, .008), 0, .8).Add(Golpes.Gust(r, 900, .05), 0, .5);
        for (int i = 0; i < 40; i++)
            w.Add(Golpes.Cloth(r, r.Range(.006, .014), 1.4), .04 + 1.2 * Math.Pow(r.Unit(), 1.4), .12 * r.Unit(), r.Signed());
        return w.Level(-16, -2).Trim(-54, .1);
    }

    // ---------- The volcano ----------
    public static Wave Quake(Rng r)
    {
        const double length = 2.9;
        var w = new Wave(length, true);
        for (int side = 0; side < 2; side++)
        {
            float[] c = side == 0 ? w.L : w.R;
            Biquad low = Biquad.Low(85), low2 = Biquad.Low(120), mid = Biquad.Band(210, .8), high = Biquad.Band(620, .9);
            Drift shake = new(r, 16), slow = new(r, 4);
            for (int i = 0; i < c.Length; i++)
            {
                double t = (double)i / Dsp.Rate, x = r.Signed(), env = Dsp.Smooth(t / .35) * Dsp.Smooth((length - t) / 1.7);
                // Enough of it sits at 200 to 600 Hz to shake a laptop too.
                c[i] = (float)((low2.Run(low.Run(x)) * 8 + mid.Run(x) * 1.7 + high.Run(x) * .5) * env * (.65 + .4 * shake.Next() + .2 * slow.Next()));
            }
        }
        for (int i = 0; i < 5; i++)
            w.Add(Materials.Grit(r, 2.2, 120, 500, 4200), .2, .4, i * .45 - .9);
        for (int i = 0; i < 4; i++)
            w.Add(Golpes.Crunch(r, .12, 22, 250, 1700), r.Range(.3, 1.9), .5, r.Signed() * .7);
        return w.Normalize(-2).Saturate(1.8, .1).Level(-11, -1.5, .4).Trim(-50, .4);
    }

    // A burning rock coming down: it takes about a second to arrive.
    public static Wave Incoming(Rng r)
    {
        const double length = 1.06;
        var w = new Wave(length + .05);
        Svf a = new(), b = new();
        Drift flame = new(r, 31);
        double phase = 0, top = r.Near(1250, .12);
        for (int i = 0; i < w.Length; i++)
        {
            double u = Math.Min(1, (double)i / Dsp.N(length)), hz = top * Math.Pow(.36, u), x = r.Signed(), env = Math.Pow(u, 1.7) * (u < 1 ? 1 : 0);
            phase += 2 * Math.PI * hz / Dsp.Rate;
            a.Run(x, hz * .9, 1.6);
            b.Run(x, 340, .8);
            w.L[i] = (float)((Math.Sin(phase) * .3 + a.Band * 1.2 + b.Band * 1.5 * (.6 + .5 * flame.Next())) * env);
        }
        return w.FadeOut(.02).Level(-17, -2).Trim(-60, .01);
    }

    public static Wave Impact(Rng r)
    {
        var w = new Wave(1.8, true);
        w.Add(Golpes.Crack(r, 350, 1200, .009, 6, .016, .55), 0, .9).Add(Golpes.Thud(r, 46, 230, 10, .09, 2.8), 0, 1.1).Add(Golpes.Gust(r, 520, .1), 0, .6);
        w.Add(Materials.Prop(r, "roca", 1), 0, .7);
        for (int i = 0; i < 5; i++)
            w.Add(Materials.Grit(r, 1.1, 70, 700, 5200), .03, .5, i * .45 - .9);
        for (int side = -1; side <= 1; side += 2)
            w.Add(Golpes.Cloth(r, .22, .9), .05, .22, side);
        return w.Add(w.Copy().Through(Ecos.Of("volcan")), 0, .45).Normalize(-1).Saturate(1.6).Level(-8.5, -1).Trim(-52, .2);
    }
}
