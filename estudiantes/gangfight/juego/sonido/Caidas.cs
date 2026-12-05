namespace Sonido;

// How each stage swallows a fighter. All stereo and between one and three seconds long.
static class Caidas
{
    // Spray thrown up by a splash: droplets falling back for a while, spread across the stereo field.
    private static Wave Spray(Rng r, double length, int drops, double bright)
    {
        var w = new Wave(length + .1, true);
        for (int side = 0; side < 2; side++)
        {
            float[] c = side == 0 ? w.L : w.R;
            Biquad high = Biquad.High(900 * bright), low = Biquad.Low(7800 * bright);
            var rough = new Drift(r, 42);
            for (int i = 0; i < c.Length; i++)
            {
                double t = (double)i / Dsp.Rate;
                c[i] += (float)(low.Run(high.Run(r.Signed())) * (1 - Math.Exp(-t / .006)) * Math.Exp(-t / (length * .22)) * (.6 + .4 * rough.Next()));
            }
        }
        for (int d = 0; d < drops; d++)
        {
            double at = .05 + (length - .05) * Math.Pow(r.Unit(), 1.5);
            w.Add(Materials.Bubbles(r, .004, 1, 900 * bright, 5200 * bright), at, r.Range(.1, .5) * Math.Exp(-at / length * 1.4), r.Signed() * .9);
        }
        return w;
    }

    public static Wave Water(Rng r)
    {
        var w = new Wave(1.9, true);
        // The slap of the body, the cavity closing behind it, the spray and the bubbles.
        w.Add(Golpes.Crack(r, 500, r.Near(1500, .12), .011, 6, .018, .5), 0, .85);
        w.Add(Golpes.Thud(r, 70, 260, 8, .035, 2), 0, .6);
        w.Add(Golpes.Gust(r, 1100, .05), .002, .55);
        double close = r.Range(.13, .19), phase = 0;
        var plunk = new Wave(.5);
        for (int i = 0; i < plunk.Length; i++)
        {
            double t = (double)i / Dsp.Rate, hz = 92 + 150 * Dsp.Smooth(t / .16);
            phase += 2 * Math.PI * hz / Dsp.Rate;
            plunk.L[i] = (float)(Math.Sin(phase) * Dsp.Smooth(t / .03) * Math.Exp(-t / .075));
        }
        w.Add(plunk.Saturate(1.8, .2), close, .72);
        w.Add(Spray(r, 1.3, 130, 1), .004, .5);
        w.Add(Spray(r, .9, 60, .8), close + .05, .34);
        for (int i = 0; i < 3; i++)
            w.Add(Materials.Bubbles(r, .8, 34, 190, 1100), .2 + i * .04, .26, i * .7 - .7);
        return w.Filter(Biquad.High(45)).Normalize(-2).Saturate(1.3).Level(-9.5, -1).Trim(-54, .2);
    }

    public static Wave Lava(Rng r)
    {
        var w = new Wave(2.4, true);
        w.Add(Golpes.Thud(r, 48, 190, 9, .07, 2.4), 0, .9);
        w.Add(Golpes.Crack(r, 260, 700, .014, 5, .03, .6), 0, .6);
        // Thick, slow glugs.
        for (int i = 0; i < 9; i++)
            w.Add(Materials.Bubbles(r, .02, 2, 70, 240), .08 + i * r.Range(.09, .16), .8 * Math.Exp(-i * .16), r.Signed() * .6);
        // Searing: hiss that spits.
        for (int side = 0; side < 2; side++)
        {
            float[] c = side == 0 ? w.L : w.R;
            Biquad high = Biquad.High(2400), low = Biquad.Low(9500), body = Biquad.Band(820, .7);
            var spit = new Drift(r, 24);
            var fire = new Drift(r, 11);
            for (int i = 0; i < c.Length; i++)
            {
                double t = (double)i / Dsp.Rate, x = r.Signed();
                double env = Dsp.Smooth(t / .05) * Math.Exp(-t / .62);
                c[i] += (float)(low.Run(high.Run(x)) * env * Math.Pow(Math.Abs(spit.Next()), 1.4) * .62 + body.Run(x) * env * (.5 + .5 * fire.Next()) * .9);
            }
        }
        for (int i = 0; i < 4; i++)
            w.Add(Materials.Grit(r, 1.4, 40, 900, 6000), .05, .34, i * .5 - .75);
        return w.Filter(Biquad.High(40)).Normalize(-2).Saturate(1.5).Level(-9.5, -1).Trim(-54, .25);
    }

    // Thrown out of the ring: the apron, the floor and whatever was in the way.
    public static Wave Pit(Rng r)
    {
        var w = new Wave(1.8, true);
        w.Add(Materials.Floor(r, "concreto", 2), .05, .95);
        w.Add(Materials.Prop(r, "silla", 1), r.Range(.07, .12), .55, r.Range(-.6, .6));
        w.Add(Materials.Prop(r, "silla", 0), r.Range(.2, .32), .4, r.Range(-.6, .6));
        w.Add(Materials.Prop(r, "caja", 1), .05, .4);
        // A crowd barrier scraping along the floor.
        var barrier = new Wave(.9);
        for (int i = 0; i < 12; i++)
            Materials.Ring(barrier, r.Range(.02, .5), .0003, Materials.Plate(r, r.Range(260, 480), 5200, 8, .3, .35, .25));
        w.Add(barrier.Gain(.2), .1, .5, r.Range(-.5, .5));
        return w.Level(-9.5, -1).Trim(-54, .1);
    }

    // Off the roof: a breath of air and then, down in the alley, bins and bottles.
    public static Wave Alley(Rng r)
    {
        var w = new Wave(2.3, true);
        w.Add(Golpes.Swing(r, .5, 260, 700, .8), 0, .5);
        double land = .58;
        var crash = new Wave(1.6, true);
        crash.Add(Golpes.Thud(r, 70, 260, 8, .05, 2), 0, .8);
        for (int i = 0; i < 4; i++)
        {
            var bin = new Wave(.9);
            Materials.Ring(bin, 0, .0007, Materials.Plate(r, r.Range(170, 260), 3600, 14, .55, .45, .3));
            crash.Add(bin.Gain(.5), i == 0 ? 0 : r.Range(.05, .5), i == 0 ? 1 : .55, r.Signed() * .6);
        }
        var glass = new Wave(.9);
        for (int i = 0; i < 16; i++)
            Materials.Ring(glass, r.Range(.02, .6), .00015, Materials.Plate(r, r.Range(2100, 3600), 11000, 4, .12, .25, .15));
        crash.Add(glass, 0, .16, r.Signed() * .4);
        // A lid that spins down on the pavement, faster and faster.
        double at = .5, gap = .11;
        for (int i = 0; i < 16 && at < 1.4; i++, at += gap, gap *= .87)
        {
            var lid = new Wave(.4);
            Materials.Ring(lid, 0, .0004, (640, .14, 1), (1130, .12, .7), (1790, .1, .5), (2870, .07, .3));
            crash.Add(lid, at, .1 * Math.Exp(-i * .1), .35);
        }
        // Heard from three floors up.
        w.Add(crash.Filter(Biquad.Low(4200, .6), Biquad.High(90)), land, .8);
        return w.Normalize(-3).Level(-12, -1).Trim(-54, .1);
    }

    // Over the edge of the canyon: wind, and a small distant thud that the walls repeat.
    public static Wave Canyon(Rng r)
    {
        var w = new Wave(3.4, true);
        w.Add(Golpes.Swing(r, .9, 200, 620, .7), 0, .45);
        Wave thud = Materials.Floor(r, "piedra", 2).Filter(Biquad.Low(900), Biquad.High(70));
        Wave rocks = Materials.Grit(r, .6, 60, 500, 2400);
        double[] echo = { 1.15, 1.62, 1.98, 2.5 };
        for (int i = 0; i < echo.Length; i++)
        {
            w.Add(thud, echo[i], .62 * Math.Pow(.55, i), i == 0 ? 0 : i % 2 == 0 ? .6 : -.6);
            w.Add(rocks, echo[i] + .04, .2 * Math.Pow(.5, i), i % 2 == 0 ? .3 : -.3);
        }
        return w.Normalize(-3).Level(-14, -1).Trim(-56, .3);
    }

    // Down the pyramid, step by step.
    public static Wave Steps(Rng r)
    {
        var w = new Wave(2.4, true);
        double at = .02, gap = .23;
        for (int i = 0; i < 8; i++)
        {
            w.Add(Materials.Floor(r, "piedra", i < 5 ? 2 : 1), at, Math.Pow(.8, i), r.Range(-.3, .3));
            at += gap * r.Range(.85, 1.15);
            gap *= .95;
        }
        w.Add(Materials.Grit(r, 1.6, 120, 900, 5200), .2, .22, .2);
        return w.Filter(Biquad.Low(7000)).Level(-12, -1).Trim(-54, .1);
    }

    // Into the clouds: the rush of air closes over the fall.
    public static Wave Clouds(Rng r)
    {
        var w = new Wave(1.8, true);
        for (int side = 0; side < 2; side++)
        {
            float[] c = side == 0 ? w.L : w.R;
            Svf a = new(), b = new();
            var move = new Drift(r, 7);
            for (int i = 0; i < c.Length; i++)
            {
                double t = (double)i / Dsp.Rate, env = Dsp.Smooth(t / .12) * Math.Exp(-t / .42), x = r.Signed();
                double hz = 1500 * Math.Exp(-t / .5) + 190;
                a.Run(x, hz * (1 + .2 * move.Next()), 1.6);
                b.Run(x, hz * 2.3, 1.2);
                c[i] = (float)((a.Band + b.Band * .25) * env);
            }
        }
        w.Add(Golpes.Gust(r, 300, .16), .1, .6);
        return w.Level(-13, -1).Trim(-54, .2);
    }

    // Off the stage and onto wet cobbles.
    public static Wave Cobbles(Rng r)
    {
        var w = new Wave(1.3, true);
        w.Add(Materials.Floor(r, "piedra", 2), .04, 1);
        w.Add(Spray(r, .5, 50, 1.2), .045, .3);
        w.Add(Materials.Floor(r, "piedra", 1), r.Range(.2, .28), .5, .2);
        return w.Level(-10.5, -1).Trim(-54, .1);
    }
}
