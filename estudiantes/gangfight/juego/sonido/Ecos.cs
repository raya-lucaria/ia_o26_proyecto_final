namespace Sonido;

// Impulse responses: how each place answers a clap.
static class Ecos
{
    // Diffuse tail whose lows, mids and highs die at their own pace.
    private static Wave Tail(Rng r, double low, double mid, double high, double predelay, double spread = 1)
    {
        double longest = Math.Max(low, Math.Max(mid, high));
        var w = new Wave(predelay + longest * 1.05, true);
        int start = Dsp.N(predelay);
        Biquad ml = Biquad.High(80), mh = Biquad.Low(80);
        var common = new Rng(r.Int(1 << 30));
        for (int side = 0; side < 2; side++)
        {
            float[] c = side == 0 ? w.L : w.R;
            var own = new Rng(r.Int(1 << 30));
            var shared = new Rng(77);
            Biquad l1 = Biquad.Low(320), l2 = Biquad.Low(320), m1 = Biquad.High(320), m2 = Biquad.Low(3200), h1 = Biquad.High(3200), top = Biquad.Low(11000);
            for (int i = 0; start + i < c.Length; i++)
            {
                double t = (double)i / Dsp.Rate, x = own.Gauss() * spread + shared.Gauss() * (1 - spread);
                double y = l2.Run(l1.Run(x)) * 1.6 * Math.Exp(-t / Dsp.Tau(low)) + m2.Run(m1.Run(x)) * Math.Exp(-t / Dsp.Tau(mid)) +
                    top.Run(h1.Run(x)) * .8 * Math.Exp(-t / Dsp.Tau(high));
                // The field builds up over the first milliseconds.
                c[start + i] = (float)(y * Dsp.Smooth(t / .012) * .05);
            }
        }
        return w;
    }

    // One reflection off something `ms` away (there and back), darker the further it comes from.
    private static void Bounce(Wave w, Rng r, double ms, double gain, double pan, double dark, int grains = 8, double smear = 2.5)
    {
        for (int g = 0; g < grains; g++)
        {
            var tap = new Wave(.006);
            Biquad low = Biquad.Low(dark);
            for (int i = 0; i < tap.Length; i++)
                tap.L[i] = (float)low.Run(i == 0 ? 1 : 0);
            w.Add(tap, (ms + r.Signed() * smear) / 1000, gain * r.Range(.5, 1) * (r.Chance(.5) ? 1 : -1) * 1.7 / Math.Sqrt(grains), Math.Clamp(pan + r.Signed() * .25, -1, 1));
        }
    }

    public static Wave Of(string stage)
    {
        Rng r = Rng.Named("eco " + stage);
        Wave w;
        switch (stage)
        {
            case "coliseo":
                w = Tail(r, 2.1, 1.75, .85, .026).Gain(1.1);
                for (int i = 0; i < 10; i++)
                    Bounce(w, r, 14 + i * 7.5, .34 * Math.Pow(.86, i), r.Signed(), 5200);
                break;
            case "cenote":
                // Wet limestone all around: thick, dark and long.
                w = Tail(r, 2.6, 2.7, 1.25, .014).Gain(1.5);
                for (int i = 0; i < 14; i++)
                    Bounce(w, r, 9 + i * 8.5, .36 * Math.Pow(.89, i), r.Signed(), 4600);
                break;
            case "templo":
                w = Tail(r, .7, .75, .4, .03).Gain(.5);
                Bounce(w, r, 118, .3, -.6, 3200, 12, 5);
                // The staircase answers a clap with a falling chirp, like a quetzal: each step is a little further away.
                double at = .165, gap = 1.0 / 1650;
                for (int step = 0; step < 72; step++)
                {
                    var tap = new Wave(.002);
                    tap.L[0] = 1;
                    w.Add(tap, at, .075 * Math.Sin(Math.PI * (step + 4) / 80.0), .35);
                    at += gap;
                    gap *= 1.0105;
                }
                break;
            case "azotea":
                // Facades across the street.
                w = Tail(r, .55, .6, .35, .02).Gain(.42);
                Bounce(w, r, 64, .26, .7, 4200, 10, 4);
                Bounce(w, r, 148, .3, -.75, 3000, 12, 6);
                Bounce(w, r, 262, .17, .5, 2200, 12, 8);
                break;
            case "barranca":
                w = Tail(r, 1.9, 1.7, .5, .12).Gain(.36);
                foreach (var (ms, gain, pan) in new[] { (310.0, .4, -.8), (520.0, .3, .8), (810.0, .24, -.45), (1180.0, .16, .55), (1650.0, .09, -.2) })
                    Bounce(w, r, ms, gain, pan, 2600 - ms * .8, 18, 9 + ms * .012);
                break;
            case "trajineras":
                w = Tail(r, .5, .55, .3, .05).Gain(.3);
                Bounce(w, r, 92, .16, -.6, 2400, 14, 9);
                Bounce(w, r, 155, .12, .7, 1900, 14, 12);
                break;
            case "volcan":
                // The ruined facade and the bell tower.
                w = Tail(r, 1.5, 1.05, .45, .03).Gain(.55);
                Bounce(w, r, 52, .34, 0, 3600, 10, 4);
                Bounce(w, r, 88, .22, .7, 3000, 10, 5);
                break;
            case "itam":
                w = Tail(r, 1.05, 1.0, .55, .02).Gain(.5);
                Bounce(w, r, 78, .3, -.5, 4600, 8, 2.5);
                Bounce(w, r, 121, .26, .6, 4200, 8, 2.5);
                Bounce(w, r, 199, .15, -.4, 3600, 8, 3);
                break;
            default:
                // High in the open air: barely a breath from the floor.
                w = Tail(r, .35, .35, .25, .01).Gain(.22);
                break;
        }
        return w.Filter(Biquad.High(90)).Trim(-72, .05);
    }

    public static readonly string[] Stages = { "plataforma", "coliseo", "azotea", "trajineras", "templo", "cenote", "volcan", "barranca", "itam" };

    // What comes back from the place after a hard hit, without the hit itself.
    public static Wave Hit(string stage, int variant)
    {
        Rng r = Rng.Named("eco golpe " + stage, variant);
        Wave hit = Golpes.Punch(r, 2).Add(Golpes.Gust(r, 900, .04), 0, .4).Filter(Biquad.High(110));
        double level = stage switch { "cenote" => -19, "coliseo" => -20, "barranca" => -22, "templo" or "itam" or "volcan" => -23, "plataforma" => -32, _ => -25 };
        return hit.Through(Of(stage)).Level(level, -3, .2).Trim(-64, .1);
    }
}
