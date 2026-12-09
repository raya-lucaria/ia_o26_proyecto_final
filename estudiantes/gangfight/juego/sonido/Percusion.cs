namespace Sonido;

static class Percusion
{
    // ---------- Skins ----------
    // A membrane: pitch that settles, a few inharmonic modes and the slap of whatever struck it.
    private static Wave Skin(Rng r, double hz, double t60, double bend, double slapHz, double slap, double noise, double drive = 1.5)
    {
        var w = new Wave(Math.Min(2, t60 * 1.2) + .02);
        double[] ratio = { 1, 1.59, 2.14, 2.3, 2.65, 2.92 }, gain = { 1, .42, .26, .2, .14, .1 };
        var phase = new double[ratio.Length];
        var sat = new Saturator(drive, .1);
        Biquad band = Biquad.Band(slapHz, .8), wide = Biquad.High(slapHz * .5);
        for (int i = 0; i < w.Length; i++)
        {
            double t = (double)i / Dsp.Rate, sum = 0, b = 1 + bend * Math.Exp(-t / .016);
            for (int k = 0; k < ratio.Length; k++)
            {
                phase[k] += 2 * Math.PI * hz * ratio[k] * b / Dsp.Rate;
                sum += Math.Sin(phase[k]) * gain[k] * Math.Exp(-t / Dsp.Tau(t60 / Math.Pow(ratio[k], 1.3)));
            }
            double n = r.Signed();
            w.L[i] = (float)(sat.Run(sum * (1 - Math.Exp(-t / .0007)) * .8) + band.Run(n * Math.Exp(-t / .0035)) * slap + wide.Run(n) * noise * Math.Exp(-t / .018));
        }
        return w;
    }

    // The big banda drum, with its cymbal on top when `cymbal`.
    public static Wave Tambora(Rng r, double v = 1, bool cymbal = false)
    {
        Wave w = Skin(r, r.Near(64, .02), .42, .7, 1500, .7, .06, 2.2).Gain(v);
        if (cymbal)
            w.Add(Cymbal(r, .28, 5200), 0, .16 * v);
        return w;
    }
    public static Wave TamboraRim(Rng r, double v = 1) => new Wave(.1).Add(Clave(r, r.Near(1050, .04), .035), 0, .6 * v).Add(Golpes.Crack(r, 900, 2400, .0016, 2, .002), 0, .4 * v);

    public static Wave Snare(Rng r, double v = 1)
    {
        Wave w = Skin(r, r.Near(188, .03), .12, .45, 1900, .9, .0, 1.7).Gain(.75).Resize(Dsp.N(.28));
        Biquad high = Biquad.High(1500), peak = Biquad.Peak(5200, .8, 5), low = Biquad.Low(12500);
        for (int i = 0; i < w.Length; i++)
        {
            double t = (double)i / Dsp.Rate;
            w.L[i] += (float)(low.Run(peak.Run(high.Run(r.Signed()))) * (1 - Math.Exp(-t / .0008)) * (Math.Exp(-t / (.028 + .03 * v)) * .55));
        }
        return w.Gain(v);
    }
    public static Wave Brush(Rng r, double v = 1) => Snare(r, .4).Filter(Biquad.High(900)).Gain(v);

    public static Wave CongaOpen(Rng r, double hz, double v = 1) => Skin(r, r.Near(hz, .012), .34, .12, 1300, .35, .02, 1.3).Gain(v);
    public static Wave CongaSlap(Rng r, double hz, double v = 1) => Skin(r, r.Near(hz * 1.12, .02), .07, .3, 2100, 1.5, .05, 1.8).Gain(v * .9);
    public static Wave CongaMute(Rng r, double hz, double v = 1) => Skin(r, r.Near(hz * .96, .02), .06, .1, 700, .4, .01, 1.2).Gain(v * .8);
    public static Wave Bongo(Rng r, double hz, double v = 1) => Skin(r, r.Near(hz, .015), .12, .16, 2600, .5, .02, 1.3).Gain(v);
    public static Wave Timbal(Rng r, double hz, double v = 1) => Skin(r, r.Near(hz, .01), .3, .16, 3000, .7, .05, 1.6).Add(Clave(r, hz * 5.1, .05), 0, .1).Gain(v);
    // A log drum as tall as a person, covered with skin.
    public static Wave Huehuetl(Rng r, double v = 1, bool edge = false) =>
        (edge ? Skin(r, r.Near(168, .02), .16, .2, 1300, .8, .03, 1.6) : Skin(r, r.Near(74, .015), .7, .5, 700, .5, .03, 2.2)).Gain(v);
    // Two wooden tongues cut in a hollow log.
    public static Wave Teponaztli(Rng r, bool high, double v = 1)
    {
        double f = r.Near(high ? 311 : 247, .004);
        var w = new Wave(.5);
        Materials.Ring(w, 0, .0011, (f, .17, 1), (f * 2.76, .07, .45), (f * 5.1, .035, .25), (f * .5, .12, .25));
        return w.Add(Golpes.Crack(r, 500, 1200, .002, 1, .001), 0, .2).Gain(v);
    }

    // ---------- Wood, metal and seeds ----------
    public static Wave Clave(Rng r, double hz = 2450, double t60 = .07)
    {
        var w = new Wave(.16);
        Materials.Ring(w, 0, .0002, (r.Near(hz, .004), t60, 1), (hz * 2.6, t60 * .5, .3), (hz * 4.2, t60 * .3, .12));
        return w;
    }

    public static Wave Cowbell(Rng r, double v = 1, double tune = 1, bool muted = false)
    {
        var w = new Wave(.4);
        double t = muted ? .07 : .2;
        Materials.Ring(w, 0, .0003, (562 * tune, t, 1), (845 * tune, t * .9, .85), (1490 * tune, t * .6, .4), (2310 * tune, t * .45, .34), (3480 * tune, t * .3, .22), (5200 * tune, t * .2, .12));
        return w.Saturate(1.6).Add(Golpes.Crack(r, 2000, 4200, .0008, 1, .001), 0, .16).Gain(v * .6);
    }

    public static Wave Cymbal(Rng r, double length, double bright = 4200)
    {
        var w = new Wave(length * 3.2);
        double[] f = { 305, 412, 563, 741, 866, 1123 };
        var phase = f.Select(_ => r.Unit()).ToArray();
        Biquad high = Biquad.High(bright * .75), high2 = Biquad.High(bright * .55), top = Biquad.Low(15500);
        for (int i = 0; i < w.Length; i++)
        {
            double t = (double)i / Dsp.Rate, ring = 0;
            for (int k = 0; k < f.Length; k++)
            {
                phase[k] += f[k] * 4.17 * (1 + k * .13) / Dsp.Rate;
                phase[k] -= Math.Floor(phase[k]);
                ring += phase[k] < .5 ? 1 : -1;
            }
            double env = Math.Exp(-t / length) * .8 + Math.Exp(-t / (length * .13)) * .6;
            w.L[i] = (float)(top.Run(high2.Run(high.Run(ring * .1 + r.Signed() * .55))) * env);
        }
        return w;
    }
    public static Wave Hat(Rng r, double v = 1, bool open = false) => Cymbal(r, open ? .11 : .022, 7200).Gain(v * .6);

    // A scraped gourd: a comb of ticks whose speed follows the hand.
    public static Wave Guiro(Rng r, double length, double v = 1, bool up = false)
    {
        var w = new Wave(length + .03);
        double t = 0, body = r.Near(2350, .03);
        while (t < length)
        {
            double u = t / length, speed = (up ? 190 - 60 * u : 120 + 110 * u) * r.Near(1, .05);
            var tick = new Wave(.012);
            Materials.Ring(tick, 0, .00012, (r.Near(body, .06), .0075, 1), (r.Near(body * 1.83, .06), .005, .75), (r.Near(body * 3.1, .06), .0035, .5), (r.Near(body * .47, .05), .006, .3));
            w.Add(tick, t, (.5 + .5 * Math.Sin(Math.PI * Math.Min(1, u + .25))) * r.Range(.7, 1));
            t += 1 / speed;
        }
        return w.Filter(Biquad.High(900)).Gain(v * .55);
    }

    // Seeds hitting the inside of a shell.
    public static Wave Maraca(Rng r, double v = 1, double length = .035)
    {
        var w = new Wave(length * 4);
        Biquad band = Biquad.Band(5600, 1.1), high = Biquad.High(3000);
        for (int i = 0; i < w.Length; i++)
        {
            double t = (double)i / Dsp.Rate, env = Math.Pow(Math.Min(1, t / .006), 2) * Math.Exp(-t / length);
            w.L[i] = (float)(high.Run(band.Run(r.Chance(.35) ? r.Signed() * 1.6 : 0)) * env * 3);
        }
        return w.Gain(v);
    }

    // Seed-pod anklets on a dancer.
    public static Wave Ayoyotes(Rng r, double v = 1)
    {
        var w = new Wave(.2);
        for (int i = 0; i < 26; i++)
        {
            double f = r.Range(1500, 4200), at = Math.Abs(r.Gauss()) * .022;
            Materials.Ring(w, at, .00025, (f, .014, r.Range(.2, 1)), (f * 2.3, .008, .4));
        }
        return w.Gain(v * .3);
    }

    // Dancing shoes on a wooden platform.
    public static Wave Stomp(Rng r, double v = 1, bool heel = true)
    {
        var w = new Wave(.3);
        Materials.Ring(w, 0, heel ? .0012 : .0007, Materials.Plate(r, heel ? 118 : 240, 1500, 9, heel ? .12 : .06, .6, .35));
        w.Add(Golpes.Crack(r, 700, heel ? 1500 : 2600, .0022, 2, .003), 0, .5);
        return w.Gain(v * .8);
    }

    public static Wave Palm(Rng r, double v = 1)
    {
        var w = new Wave(.12);
        for (int i = 0; i < 4; i++)
            w.Add(Golpes.Crack(r, 600, r.Range(900, 1900), r.Range(.002, .004), 2, .003, 1), r.Range(0, .012), .5);
        return w.Gain(v);
    }

    // ---------- Electronic ----------
    public static Wave Kick(Rng r, double v = 1)
    {
        Wave w = Golpes.Pop(52, 3.4, .022, .11, 2.4, .1, .0008);
        return w.Add(Golpes.Crack(r, 1500, 3200, .0009, 1, .001), 0, .16).Gain(v);
    }

    // A bright metal bell at ringside. strikes: 1 starts a round, 3 end it.
    public static Wave RingBell(Rng r, int strikes)
    {
        var w = new Wave(strikes * .3 + 2.6);
        (double, double, double)[] partials =
        {
            (587, 2.6, .55), (588.6, 2.4, .5), (1178, 2.1, .7), (1181, 1.9, .55), (1693, 1.6, .75), (2264, 1.3, .6), (2271, 1.2, .5), (2985, .95, .5), (3790, .7, .42),
            (4710, .5, .34), (5830, .36, .26), (7150, .25, .2), (8900, .16, .14)
        };
        for (int s = 0; s < strikes; s++)
        {
            double at = s * .265 + r.Signed() * .006;
            Materials.Ring(w, at, .00022, partials.Select(p => (p.Item1, p.Item2, p.Item3 * r.Range(.75, 1.1))).ToArray());
            w.Add(Golpes.Crack(r, 2500, 5200, .0012, 2, .002), at, .7);
        }
        return w.Normalize(-3).Saturate(1.4, .05);
    }
}
