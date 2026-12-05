namespace Sonido;

// Hits on dough-and-cloth luchadores. Each one is layered: the crack of the contact, the pop of the air trapped against
// soft dough, a thump with enough harmonics for laptop speakers, the dough's own vowel, and cloth.
static class Golpes
{
    // Skin, leather or cloth meeting something: several tiny contacts within a few milliseconds.
    public static Wave Crack(Rng r, double low, double peak, double decay, int contacts = 3, double spread = .006, double width = .6)
    {
        var w = new Wave(decay * 9 + spread + .012);
        var hits = new (double at, double gain)[contacts];
        hits[0] = (0, 1);
        for (int i = 1; i < contacts; i++)
            hits[i] = (r.Range(.0012, spread), r.Range(.35, .8));
        Biquad high = Biquad.High(low), band = Biquad.Band(peak, width), band2 = Biquad.Band(peak * r.Range(1.9, 2.4), width * 1.6);
        for (int i = 0; i < w.Length; i++)
        {
            double t = (double)i / Dsp.Rate, env = 0;
            foreach (var (at, gain) in hits)
                if (t >= at)
                    env += gain * (1 - Math.Exp(-(t - at) / .00009)) * (Math.Exp(-(t - at) / decay) + .18 * Math.Exp(-(t - at) / (decay * 3.2)));
            double x = r.Signed() * env;
            w.L[i] = (float)(high.Run(x) * .2 + band.Run(x) * 1.5 + band2.Run(x) * .45);
        }
        return w;
    }

    // A tone that drops as it dies: the air pop of a slap on dough when short and high, a thump when long and low.
    public static Wave Pop(double hz, double bend, double bendTime, double decay, double drive = 1.6, double bias = .15, double attack = .0005)
    {
        var w = new Wave(decay * 8 + .01);
        var sat = new Saturator(drive, bias);
        double phase = 0;
        for (int i = 0; i < w.Length; i++)
        {
            double t = (double)i / Dsp.Rate;
            phase += 2 * Math.PI * hz * (1 + bend * Math.Exp(-t / bendTime)) / Dsp.Rate;
            w.L[i] = (float)sat.Run(Math.Sin(phase) * (1 - Math.Exp(-t / attack)) * Math.Exp(-t / decay));
        }
        return w;
    }

    // A soft heavy body: many short, overdamped modes instead of one note, so it lands like weight and not like a drum machine.
    public static Wave Thud(Rng r, double low, double high, int modes, double decay, double drive = 1.7)
    {
        var w = new Wave(decay * 8 + .01);
        var sat = new Saturator(drive, .2);
        var hz = new double[modes];
        var tau = new double[modes];
        var gain = new double[modes];
        var phase = new double[modes];
        for (int k = 0; k < modes; k++)
        {
            hz[k] = low * Math.Pow(high / low, (k + r.Unit() * .9) / modes);
            tau[k] = decay * Math.Pow(low / hz[k], .55) * r.Range(.75, 1.25);
            gain[k] = Math.Pow(low / hz[k], .45) * r.Range(.6, 1) * 2 / modes;
            phase[k] = r.Range(-.5, .7);
        }
        for (int i = 0; i < w.Length; i++)
        {
            double t = (double)i / Dsp.Rate, sum = 0, bend = 1 + .55 * Math.Exp(-t / .011);
            for (int k = 0; k < modes; k++)
            {
                phase[k] += 2 * Math.PI * hz[k] * bend / Dsp.Rate;
                sum += Math.Sin(phase[k]) * gain[k] * Math.Exp(-t / tau[k]);
            }
            w.L[i] = (float)sat.Run(sum * 1.6 * (1 - Math.Exp(-t / .0006)));
        }
        return w;
    }

    // Flesh: a short band of noise in the middle of the spectrum, where small speakers are strong.
    public static Wave Meat(Rng r, double low, double high, double decay)
    {
        var w = new Wave(decay * 8 + .01);
        Biquad hp = Biquad.High(low), lp = Biquad.Low(high), body = Biquad.Peak(Math.Sqrt(low * high), .9, 6);
        var rough = new Drift(r, r.Range(150, 240));
        for (int i = 0; i < w.Length; i++)
        {
            double t = (double)i / Dsp.Rate;
            double env = (1 - Math.Exp(-t / .0005)) * (Math.Exp(-t / decay) + .12 * Math.Exp(-t / (decay * 2.6)));
            w.L[i] = (float)(body.Run(lp.Run(hp.Run(r.Signed()))) * env * (.75 + .35 * rough.Next()) * 1.5);
        }
        return w;
    }

    // What the dough says when it is squashed: a short burst through gliding vowel resonances.
    public static Wave Dough(Rng r, double open, double length, double glide = -.22)
    {
        var w = new Wave(length * 7 + .02);
        double[] f = { r.Near(430, .12) * open, r.Near(980, .12) * open, r.Near(1900, .15) * open };
        double[] g = { 1, .65, .32 };
        var filters = new Svf[3];
        for (int i = 0; i < w.Length; i++)
        {
            double t = (double)i / Dsp.Rate;
            double x = r.Signed() * Math.Exp(-t / (length * .55)) * (1 - Math.Exp(-t / .0004)), sum = 0;
            double bend = 1 + glide * (1 - Math.Exp(-t / (length * .8)));
            for (int k = 0; k < 3; k++)
            {
                filters[k].Run(x, f[k] * bend, 9 - k * 2);
                sum += filters[k].Band * g[k];
            }
            w.L[i] = (float)(sum * 1.6 * Math.Exp(-t / (length * 1.6)));
        }
        return w;
    }

    public static Wave Cloth(Rng r, double length, double bright = 1)
    {
        var w = new Wave(length * 5);
        Biquad high = Biquad.High(1900 * bright), low = Biquad.Low(8200 * bright), body = Biquad.Band(3100 * bright, .8);
        var flutter = new Drift(r, r.Range(55, 95));
        for (int i = 0; i < w.Length; i++)
        {
            double t = (double)i / Dsp.Rate;
            double env = (1 - Math.Exp(-t / .004)) * Math.Exp(-t / length) * (.55 + .45 * flutter.Next());
            double x = low.Run(high.Run(r.Signed()));
            w.L[i] = (float)((x * .5 + body.Run(x)) * env * 2);
        }
        return w;
    }

    // The dough letting go of the fist: a small rising smack.
    public static Wave Sticky(Rng r, double length = .03)
    {
        var w = new Wave(length * 2.2);
        double from = r.Range(520, 760), to = r.Range(1500, 2300);
        var f = new Svf();
        for (int i = 0; i < w.Length; i++)
        {
            double t = (double)i / Dsp.Rate, u = t / length;
            double env = u < 1 ? Math.Pow(u, 1.5) : Math.Exp(-(t - length) / .004);
            f.Run(r.Signed() * env, from * Math.Pow(to / from, Math.Min(1.15, u)), 5);
            w.L[i] = (float)(f.Band * 1.4);
        }
        return w;
    }

    // Dense little cracks, as if something inside gave way.
    public static Wave Crunch(Rng r, double length, int grains, double low = 900, double high = 3600)
    {
        var w = new Wave(length + .03);
        for (int g = 0; g < grains; g++)
        {
            double at = length * Math.Pow(r.Unit(), 1.7), decay = r.Range(.0007, .0028);
            var band = Biquad.Band(low * Math.Pow(high / low, r.Unit()), r.Range(1.2, 3));
            double gain = r.Range(.25, 1) * Math.Exp(-at / length * 1.4);
            int start = Dsp.N(at), n = Dsp.N(decay * 8 + .003);
            for (int i = 0; i < n && start + i < w.Length; i++)
                w.L[start + i] += (float)(band.Run(r.Signed() * Math.Exp(-(double)i / Dsp.Rate / decay)) * gain * 1.6);
        }
        return w;
    }

    // A push of air from a heavy blow.
    public static Wave Gust(Rng r, double hz, double length)
    {
        var w = new Wave(length * 6);
        Biquad low = Biquad.Low(hz, .9), low2 = Biquad.Low(hz * 1.6);
        for (int i = 0; i < w.Length; i++)
        {
            double t = (double)i / Dsp.Rate;
            w.L[i] = (float)(low2.Run(low.Run(r.Signed())) * (1 - Math.Exp(-t / .002)) * Math.Exp(-t / length) * 3.2);
        }
        return w;
    }

    // The room around a hit, cut short: it makes the blow bigger without washing over the next one.
    public static Wave Gate(Rng r, double length, double bright = 3800)
    {
        var w = new Wave(length + .03);
        var f = new Svf();
        Biquad high = Biquad.High(170), early = Biquad.Peak(420, .8, 4);
        for (int i = 0; i < w.Length; i++)
        {
            double t = (double)i / Dsp.Rate, u = t / length;
            f.Run(early.Run(high.Run(r.Gauss())), bright * Math.Pow(.28, Math.Min(1, u)), .7);
            w.L[i] = (float)(f.Low * Dsp.Smooth(t / .003) * Math.Exp(-t / (length * .62)) * Dsp.Smooth((length - t) / .022) * .4);
        }
        return w;
    }

    // The jelly wobble after a big hit.
    public static Wave Wobble(Rng r, double hz, double length)
    {
        var w = new Wave(length * 3.5);
        double phase = 0, rate = r.Range(10.5, 13.5), turn = r.Unit() * 6.28;
        var sat = new Saturator(2.2, .25);
        for (int i = 0; i < w.Length; i++)
        {
            double t = (double)i / Dsp.Rate, env = Math.Exp(-t / length) * (1 - Math.Exp(-t / .012));
            double swing = Math.Sin(2 * Math.PI * rate * t * (1 - .12 * t) + turn);
            phase += 2 * Math.PI * hz * (1 + .28 * swing * Math.Exp(-t / (length * 1.4))) / Dsp.Rate;
            w.L[i] = (float)(sat.Run(Math.Sin(phase) * env) * (.62 + .38 * swing));
        }
        return w;
    }

    // Octave balance, 63 Hz to 8 kHz: weight at 125 to 250, presence at 1 to 2 kHz, no hiss.
    private static readonly double[][] PunchTone = { new[] { -22.0, -6, -1, 0, -2, -3, -9, -16 }, new[] { -15.0, -1, 0, -2, -3, -4, -9.5, -17 }, new[] { -9.0, 0, 0, -2, -3, -4, -9, -16 } };
    private static readonly double[][] KickTone = { new[] { -16.0, -3, 0, -1, -4, -6, -12, -19 }, new[] { -9.0, 0, 0, -2, -4, -6, -11, -18 }, new[] { -5.0, 0, 0, -2, -4, -6, -11, -18 } };
    private static readonly double[][] HeadTone = { new[] { -24.0, -8, -4, 0, -1, -7, -13, -21 }, new[] { -18.0, -5, -2, 0, -1, -6, -12, -20 }, new[] { -11.0, -2, -1, 0, -1, -5, -11, -18 } };
    private static readonly double[] KnockoutTone = { -5, 0, 0, -1, -2, -3, -8, -15 };

    private static Wave Finish(Wave w, double[] tone, double lufs, double drive = 1.25, double ceiling = -.7) =>
        w.Filter(Biquad.High(58), Biquad.Low(13500)).Normalize(-2).Saturate(drive, .06).Tone(tone).Filter(Biquad.High(62, .9)).Level(lufs, ceiling, .2).Trim();

    // force 0: a tap; 1: a solid punch; 2: a haymaker.
    public static Wave Punch(Rng r, int force)
    {
        var w = new Wave(.1);
        double size = force switch { 0 => 1.3, 1 => 1, _ => .8 };
        w.Add(Crack(r, 700, r.Near(2150, .14) * (force == 2 ? .86 : 1), .0042 + force * .0016, 3 + force, .006 + force * .003), 0, .8 + force * .1);
        w.Add(Meat(r, 240 * size, 1500 * Math.Sqrt(size), .016 + force * .009), .0004, .68 + force * .1);
        w.Add(Pop(r.Near(340, .1) * size, r.Range(.9, 1.3), .008, .012 + force * .004, 1.7), 0, .42);
        w.Add(Dough(r, r.Near(1.06, .08) * Math.Sqrt(size), .013 + force * .004), .0006, .6);
        w.Add(Thud(r, 92 * size, 310 * size, 8, .026 + force * .015, 1.9 + force * .35), .0006, .74 + force * .18);
        w.Add(Gate(r, .07 + force * .034, 3400 + force * 500), .002, .46 + force * .13);
        w.Add(Cloth(r, .02 + force * .01), .004, .16 + force * .03);
        if (force >= 1)
            w.Add(Gust(r, 620, .022 + force * .01), .001, .2 + force * .08);
        if (force == 2)
            w.Add(Crunch(r, .045, 13), .0015, .4);
        if (r.Chance(.6))
            w.Add(Sticky(r, r.Range(.018, .028)), r.Range(.05, .075) + force * .02, .15);
        return Finish(w, PunchTone[force], force switch { 0 => -15, 1 => -11.5, _ => -8.8 }, 1.35 + force * .35);
    }

    // A boot: lower, wider and with leather.
    public static Wave Kick(Rng r, int force)
    {
        var w = new Wave(.1);
        double size = force switch { 0 => 1.18, 1 => 1, _ => .86 };
        w.Add(Crack(r, 420, r.Near(1350, .12) * size, .0052 + force * .0018, 4, .009, .7), 0, .88);
        w.Add(Meat(r, 190 * size, 980 * size, .022 + force * .013), .0004, .82);
        w.Add(Pop(r.Near(215, .08) * size, 1.15, .01, .016 + force * .005, 1.9), 0, .46);
        w.Add(Dough(r, r.Near(.82, .07) * size, .017 + force * .004), .0006, .5);
        w.Add(Thud(r, 78 * size, 270 * size, 9, .034 + force * .016, 2.1 + force * .35), .0006, .92 + force * .16);
        w.Add(Gate(r, .08 + force * .038, 3000 + force * 400), .002, .48 + force * .13);
        w.Add(Gust(r, 480, .032 + force * .012), .001, .32 + force * .08);
        w.Add(Cloth(r, .032, .85), .006, .16);
        if (force == 2)
            w.Add(Crunch(r, .055, 14, 600, 2600), .002, .42);
        return Finish(w, KickTone[force], force switch { 0 => -14.5, 1 => -11, _ => -8.5 }, 1.45 + force * .3);
    }

    // Head against dough: a hollow coconut knock on top of the hit.
    public static Wave Headbutt(Rng r, int force)
    {
        var w = new Wave(.1);
        double f = r.Near(640, .09) * (force == 2 ? .88 : 1.05);
        var shell = new Wave(.4);
        Materials.Ring(shell, 0, .0009, (f, .085, 1), (f * 1.63, .06, .62), (f * 2.31, .042, .4), (f * 3.9, .026, .24), (f * .52, .05, .4));
        w.Add(shell, 0, .95);
        w.Add(Crack(r, 800, r.Near(1800, .1), .0032, 2, .004), 0, .55);
        w.Add(Meat(r, 240, 1100, .018 + force * .01), .0004, .55);
        w.Add(Pop(r.Near(250, .07), .9, .01, .016, 1.7), 0, .36);
        w.Add(Thud(r, 88, 290, 8, .028 + force * .014, 2), .0006, .7 + force * .16);
        w.Add(Gate(r, .07 + force * .034, 3200), .002, .4 + force * .1);
        w.Add(Dough(r, .95, .012), .0006, .3);
        if (force == 2)
            w.Add(Crunch(r, .03, 8, 1200, 3800), .001, .28);
        return Finish(w, HeadTone[force], force switch { 0 => -15, 1 => -11.5, _ => -9 }, 1.35 + force * .25);
    }

    // The knockout: a huge crack, a short breath while the action freezes, and the boom when it lets go.
    public static Wave Knockout(Rng r)
    {
        var w = new Wave(.1);
        w.Add(Crack(r, 500, r.Near(1750, .08), .0075, 6, .012, .55), 0, 1);
        w.Add(Crack(r, 1600, 4200, .0035, 3, .006), 0, .38);
        w.Add(Meat(r, 200, 1400, .03), .0004, .9);
        w.Add(Pop(r.Near(205, .05), 1.4, .01, .024, 2.1), 0, .6);
        w.Add(Thud(r, 62, 260, 9, .042, 2.6), .0006, 1.05);
        w.Add(Dough(r, .78, .024, -.3), .0006, .5);
        w.Add(Crunch(r, .075, 22, 700, 3300), .002, .5);
        w.Add(Gust(r, 700, .045), .001, .4);
        w.Add(Gate(r, .12, 4600), .002, .8);
        double boom = r.Range(.126, .134);
        w.Add(Gate(r, .24, 2800), boom, .62);
        w.Add(Thud(r, 58, 240, 10, .085, 3), boom, .9);
        w.Add(Pop(r.Near(62, .04), 1.5, .035, .07, 3.2, .3, .003), boom, .5);
        w.Add(Meat(r, 110, 700, .06), boom, .55);
        w.Add(Gust(r, 420, .1), boom, .62);
        w.Add(Wobble(r, r.Near(168, .08), .13), boom + .05, .34);
        return w.Filter(Biquad.High(46), Biquad.Low(13500)).Normalize(-1.5).Saturate(1.9, .08).Tone(KnockoutTone, .13).Filter(Biquad.High(50, .9))
            .Level(-7.4, -.6, .3).Trim(-56, .06);
    }

    // ---------- Swings ----------
    // Cloth and air around a moving limb; `low` to `high` is how far the pitch of the air travels.
    public static Wave Swing(Rng r, double length, double low, double high, double flap)
    {
        var w = new Wave(length * 1.25);
        Svf a = new(), b = new();
        var flutter = new Drift(r, r.Range(26, 40));
        var rough = new Drift(r, 160);
        double top = r.Range(.52, .62);
        for (int i = 0; i < w.Length; i++)
        {
            double t = (double)i / Dsp.Rate, u = t / length;
            double bell = u < top ? Math.Pow(Math.Sin(Math.PI / 2 * u / top), 2.2) : Math.Pow(Math.Max(0, Math.Cos(Math.PI / 2 * Math.Min(1, (u - top) / (1.2 - top)))), 1.6);
            double hz = low * Math.Pow(high / low, bell), x = r.Signed() * bell;
            a.Run(x, hz, 1.5);
            b.Run(x, hz * 2.6, 2.2);
            double cloth = 1 - flap + flap * Math.Abs(flutter.Next()) * 2;
            w.L[i] = (float)((a.Band + b.Band * .3) * cloth * (1 + .25 * rough.Next()));
        }
        return w;
    }

    public static Wave PunchSwing(Rng r) =>
        Swing(r, r.Range(.12, .155), r.Near(420, .1), r.Near(1500, .14), .5).Filter(Biquad.High(240)).Level(-20, -3, .06).Trim(-60, .01);

    public static Wave KickSwing(Rng r)
    {
        Wave w = Swing(r, r.Range(.19, .235), r.Near(230, .1), r.Near(880, .12), .6);
        w.Add(Cloth(r, .03, .8), .09, .16);
        return w.Filter(Biquad.High(150)).Level(-18.5, -3, .06).Trim(-60, .01);
    }

    public static Wave HeadSwing(Rng r) =>
        Swing(r, r.Range(.2, .25), r.Near(180, .1), r.Near(620, .1), .35).Filter(Biquad.High(120)).Level(-20, -3, .06).Trim(-60, .01);

    // ---------- Grips ----------
    // A hand sinking into dough and cloth.
    public static Wave Grab(Rng r)
    {
        var w = new Wave(.05);
        w.Add(Crack(r, 500, r.Near(1500, .15), .0045, 3, .012), 0, .4);
        w.Add(Pop(r.Near(290, .12), -.28, .02, .022, 1.5), 0, .5);
        w.Add(Dough(r, r.Near(.9, .1), .02, .3), .002, .7);
        w.Add(Cloth(r, .03, .9), .003, .45);
        w.Add(Sticky(r, .035), r.Range(.028, .045), .16);
        return w.Filter(Biquad.High(90)).Level(-15.5, -3, .06).Trim();
    }

    public static Wave Release(Rng r)
    {
        var w = new Wave(.05);
        w.Add(Sticky(r, r.Range(.03, .045)), 0, .5);
        w.Add(Pop(r.Near(420, .12), -.35, .02, .012, 1.4), .036, .35);
        w.Add(Cloth(r, .022), .02, .35);
        return w.Filter(Biquad.High(140)).Level(-19, -4, .06).Trim();
    }

    // Heaving someone: a wide whoosh with cloth flapping behind it.
    public static Wave Throw(Rng r)
    {
        var w = new Wave(.1);
        w.Add(Swing(r, r.Range(.34, .42), r.Near(170, .08), r.Near(760, .1), .75), 0, 1);
        w.Add(Swing(r, r.Range(.22, .28), r.Near(500, .1), r.Near(1700, .1), .5), .06, .3);
        for (int i = 0; i < 3; i++)
            w.Add(Cloth(r, r.Range(.018, .03), .8), .1 + i * r.Range(.05, .07), .2);
        w.Add(Gust(r, 260, .06), .05, .18);
        return w.Filter(Biquad.High(80)).Level(-14, -2, .1).Trim();
    }
}
