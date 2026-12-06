namespace Sonido;

// A soft piano with felt between hammers and strings, for music that keeps people company without asking for attention.
// Every key strikes three strings tuned a hair apart: they beat slowly against each other, fall quickly at first and
// then linger. Stiff strings stretch their overtones sharp; the felt keeps the top of the sound soft.
static class Piano
{
    // `hold`: seconds until the damper falls back on the strings (key and pedal let go). The top strings have none.
    public static Wave Note(Rng r, double midi, double hold, double velocity = .5)
    {
        velocity = Math.Clamp(velocity, .05, 1);
        double f0 = Dsp.Hz(midi + Stretch(midi)), stiff = Stiffness(midi);
        // The slow second fall of the fundamental, seconds to -60 dB; the first fall is several times faster.
        double t60 = Math.Clamp(17 * Math.Pow(2, -(midi - 40) / 19), 1.8, 24), sigma = 6.9078 / t60;
        bool damped = midi < 89;
        double letGo = .06 + .1 * Dsp.Clamp01((62 - midi) / 30);
        double seconds = damped ? Math.Min(hold + letGo * 7, t60) : Math.Min(t60, hold + t60 * .5);
        var sum = new double[Dsp.N(seconds) + 1];

        double[] unison = { Dsp.Semis(r.Range(-1.1, -.25) / 100), Dsp.Semis(r.Range(.25, 1.1) / 100), Dsp.Semis(r.Range(-.2, .2) / 100) };
        // Where the hammer meets the string, as a share of its length: overtones with a node there stay quiet.
        double strike = r.Range(.112, .13);
        // Soft felt takes the top off; a harder blow lets more of it through.
        double felt = Math.Max(f0 * 1.5, (330 + 1750 * Math.Pow(velocity, 1.5)) * Math.Pow(f0 / 262, .35));
        for (int n = 1; n <= 64; n++)
        {
            double hz = n * f0 * Math.Sqrt(1 + stiff * n * n);
            if (hz > 9000)
                break;
            double amp = Math.Abs(Math.Sin(Math.PI * n * strike)) * Math.Pow(n, -.4) / Math.Sqrt(1 + Math.Pow(hz / felt, 4));
            if (amp < 3e-4)
                continue;
            double decay = sigma + 4e-7 * (hz * hz - f0 * f0);
            // Two strings give their energy away quickly; what the third keeps is the long, quiet tail.
            Ring(sum, hz * unison[0], amp * .36, decay * 2.6);
            Ring(sum, hz * unison[1], amp * .36, decay * 2.9);
            Ring(sum, hz * unison[2], amp * .28, decay * .85);
        }

        // The felt meeting the strings and the key landing on its bed: a soft knock under the tone.
        var noise = new Rng(r.Int(1 << 30));
        Biquad dark = Biquad.Low(1200), clean = Biquad.High(90);
        double board = 2 * Math.PI * r.Range(95, 125) / Dsp.Rate;
        for (int i = 0; i < Math.Min(sum.Length, Dsp.N(.12)); i++)
        {
            double t = (double)i / Dsp.Rate;
            sum[i] += (clean.Run(dark.Run(noise.Gauss())) * .05 * Math.Exp(-t / .01) + Math.Sin(board * i) * .06 * Math.Exp(-t / .035)) * velocity;
        }

        // Short treble strings carry less than long bass ones: voicing evens them out so a melody does not fade as it climbs.
        double attack = .0012 + .004 * (1 - velocity), level = .2 * Math.Pow(velocity, 1.3) * Dsp.Db(.2 * (midi - 60));
        var w = new Wave(sum.Length);
        for (int i = 0; i < sum.Length; i++)
        {
            double t = (double)i / Dsp.Rate, env = 1 - Math.Exp(-t / attack);
            if (damped && t > hold)
                env *= Math.Exp(-(t - hold) / letGo);
            w.L[i] = (float)(sum[i] * env * level);
        }
        // The case: warmth in the low mids, a softer presence and less air.
        return w.Filter(Biquad.High(32), Biquad.Peak(190, .8, 2), Biquad.Peak(2900, .9, -2.5), Biquad.HighShelf(6500, -2.5)).FadeOut(.02);
    }

    // Adds a sine that starts at zero and fades by `sigma` nepers a second, until it is out of hearing.
    private static void Ring(double[] into, double hz, double amp, double sigma)
    {
        double step = 2 * Math.PI * hz / Dsp.Rate, d = Math.Exp(-sigma / Dsp.Rate);
        int n = Math.Min(into.Length, (int)(Math.Log(amp * 1e5) / sigma * Dsp.Rate));
        double c = 2 * Math.Cos(step) * d, dd = -d * d, y1 = -amp * Math.Sin(step) / d, y2 = -amp * Math.Sin(2 * step) / (d * d);
        for (int i = 0; i < n; i++)
        {
            double y = c * y1 + dd * y2;
            y2 = y1;
            y1 = y;
            into[i] += y;
        }
    }

    // Railsback's curve, in semitones: tuners stretch octaves so they agree with the strings' sharp overtones.
    private static double Stretch(double midi) =>
        midi > 64 ? .000125 * (midi - 64) * (midi - 64) : midi < 57 ? -.00007 * (57 - midi) * (57 - midi) : 0;

    // Short treble strings are stiff; long wound bass strings much less so.
    private static double Stiffness(double midi) =>
        Math.Pow(10, -3.4 + .0217 * (midi - 60) + .012 * Math.Max(0, midi - 72) + .02 * Math.Max(0, 36 - midi));

    // A quiet room for the piano: it answers after a breath, and its long tail is darker than the notes.
    public static readonly Lazy<Wave> Hall = new(() =>
    {
        Rng r = Rng.Named("sala-piano");
        const double pre = .024;
        var w = new Wave(4.2, true);
        for (int side = 0; side < 2; side++)
        {
            float[] c = side == 0 ? w.L : w.R;
            var own = new Rng(r.Int(1 << 30));
            Biquad low = Biquad.Low(400), mid = Biquad.High(400), midTop = Biquad.Low(2600), high = Biquad.High(2600);
            // Each band from noise of its own: bands cut from the same noise would cancel where they meet.
            for (int i = Dsp.N(pre); i < c.Length; i++)
            {
                double t = (double)i / Dsp.Rate - pre;
                double y = low.Run(own.Gauss()) * Math.Exp(-t / Dsp.Tau(3.2)) + midTop.Run(mid.Run(own.Gauss())) * Math.Exp(-t / Dsp.Tau(2.7))
                    + high.Run(own.Gauss()) * Math.Exp(-t / Dsp.Tau(1.2));
                c[i] = (float)(y * Dsp.Smooth(t / .08) * .016);
            }
        }
        return w.Filter(Biquad.High(160), Biquad.Low(7000)).FadeOut(.4);
    });
}
