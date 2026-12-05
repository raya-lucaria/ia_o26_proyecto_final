namespace Sonido;

// A formant synthesizer that speaks short Spanish-sounding exclamations: a glottal pulse train and breath through a
// moving vocal tract. The luchadores and every person in the crowd are made with it.
sealed class Voz
{
    // Voice pitch in Hz, and how small the throat is (1 is an adult man, 1.17 a woman, 1.5 a cartoon).
    public double Pitch = 150, Size = 1;
    public double Breath = .08, Rough = .0, Tilt = 2600, Open = .62, Vibrato = .02, VibratoHz = 5.6, Jitter = .012;
    // 0 is spoken, 1 is shouted: more high harmonics and a ringing 3 kHz.
    public double Shout = .4;

    private readonly struct Phone
    {
        public readonly double F1, F2, F3, Voice, Air, Hiss, HissLow, HissHigh;
        public Phone(double f1, double f2, double f3, double voice = 1, double air = 0, double hiss = 0, double hissLow = 2000, double hissHigh = 8000)
        {
            F1 = f1; F2 = f2; F3 = f3; Voice = voice; Air = air; Hiss = hiss; HissLow = hissLow; HissHigh = hissHigh;
        }
    }

    private static readonly Dictionary<char, Phone> Phones = new()
    {
        ['a'] = new(760, 1350, 2550), ['e'] = new(490, 1950, 2650), ['i'] = new(310, 2300, 3000), ['o'] = new(500, 950, 2500), ['u'] = new(340, 760, 2350),
        // A neutral grunt vowel.
        ['A'] = new(620, 1150, 2450),
        ['m'] = new(270, 1050, 2250, .42), ['n'] = new(280, 1550, 2550, .45), ['l'] = new(370, 1250, 2750, .62), ['r'] = new(430, 1450, 2200, .22),
        ['y'] = new(300, 2250, 2950, .7), ['w'] = new(330, 720, 2300, .7), ['b'] = new(250, 900, 2300, .16), ['d'] = new(260, 1650, 2600, .16), ['g'] = new(260, 1400, 2300, .16),
        // Breath and friction. H takes the shape of the vowel that follows it.
        ['h'] = new(0, 0, 0, 0, 1), ['j'] = new(0, 0, 0, 0, .8, .35, 1300, 3600), ['s'] = new(300, 1700, 2700, 0, 0, .75, 4600, 9500), ['f'] = new(320, 1100, 2300, 0, .1, .34, 1400, 8000),
        ['c'] = new(290, 2000, 2800, 0, 0, .7, 2500, 6500), ['p'] = new(330, 900, 2300, 0), ['t'] = new(330, 1700, 2600, 0), ['k'] = new(330, 1500, 2300, 0), ['_'] = new(0, 0, 0, 0)
    };

    private struct Formant
    {
        private double y1, y2;
        public double Run(double x, double hz, double width)
        {
            double r = Math.Exp(-Math.PI * width / Dsp.Rate), b = 2 * r * Math.Cos(2 * Math.PI * Math.Min(hz, 21000) / Dsp.Rate), c = -r * r;
            double y = (1 - b - c) * x + b * y1 + c * y2;
            y2 = y1;
            y1 = y;
            return y;
        }
    }

    // `words` lists sounds with their milliseconds, "o130 r24 a90 l55 e190". `tune` lists pitch factors over the whole
    // phrase, evenly spaced.
    public Wave Say(Rng r, string words, double[] tune, double[] loud = null)
    {
        var list = new List<(Phone phone, char name, double start, double length)>();
        double total = 0;
        foreach (string word in words.Split(' ', StringSplitOptions.RemoveEmptyEntries))
        {
            double ms = double.Parse(word.AsSpan(1)) / 1000 * r.Near(1, .05);
            list.Add((Phones[word[0]], word[0], total, ms));
            total += ms;
        }
        // Sounds without a shape of their own borrow the next one's (or the previous one's at the end).
        for (int i = list.Count - 1; i >= 0; i--)
            if (list[i].phone.F1 == 0)
            {
                Phone from = i + 1 < list.Count ? list[i + 1].phone : i > 0 ? list[i - 1].phone : Phones['A'], p = list[i].phone;
                list[i] = (new Phone(from.F1, from.F2, from.F3, p.Voice, p.Air, p.Hiss, p.HissLow, p.HissHigh), list[i].name, list[i].start, list[i].length);
            }
        var w = new Wave(total + .09);
        loud ??= new[] { 1.0, 1 };
        var f = new Formant[5];
        Biquad anti1 = AntiAlias(.54), anti2 = AntiAlias(1.31), hissHigh = Biquad.High(2000), hissLow = Biquad.Low(8000), breathTone = Biquad.High(350);
        var wobble = new Drift(r, 14);
        var slow = new Drift(r, 3.1);
        double tract1 = 0, tract2 = 0, tract3 = 0, voice = 0, air = 0, hiss = 0, phase = r.Unit(), shimmer = 1, cycle = 1, tilt = 0, hissBand = 0, vibe = r.Unit() * 6.28;
        bool rasp = false;
        double voiceRate = 1 - Math.Exp(-1 / (.007 * Dsp.Rate)), tractRate = 1 - Math.Exp(-1 / (.016 * Dsp.Rate)), hissRate = 1 - Math.Exp(-1 / (.004 * Dsp.Rate));
        int k = 0;
        for (int i = 0; i < w.Length; i++)
        {
            double t = (double)i / Dsp.Rate, u = Math.Min(1, t / total);
            while (k < list.Count - 1 && t >= list[k].start + list[k].length)
                k++;
            Phone p = t < total ? list[k].phone : new Phone(list[^1].phone.F1, list[^1].phone.F2, list[^1].phone.F3, 0);
            if (i == 0)
            {
                tract1 = p.F1;
                tract2 = p.F2;
                tract3 = p.F3;
            }
            tract1 += (p.F1 - tract1) * tractRate;
            tract2 += (p.F2 - tract2) * tractRate;
            tract3 += (p.F3 - tract3) * tractRate;
            voice += (p.Voice - voice) * voiceRate;
            air += (p.Air - air) * voiceRate;
            hiss += (p.Hiss - hiss) * hissRate;
            if (p.Hiss > 0 && hissBand != p.HissLow)
            {
                hissBand = p.HissLow;
                hissHigh = Biquad.High(p.HissLow * Math.Sqrt(Size));
                hissLow = Biquad.Low(p.HissHigh * Math.Sqrt(Size));
            }
            double vibrato = 1 + Vibrato * Math.Sin(vibe + 2 * Math.PI * VibratoHz * t) * Dsp.Smooth(t / .25);
            double hz = Pitch * Curve(tune, u) * vibrato * (1 + .012 * slow.Next()), power = Curve(loud, u);
            // Glottal flow derivative (KLGLOTT88), four times oversampled.
            double source = 0, opening = 0;
            for (int s = 0; s < 4; s++)
            {
                phase += hz / (Dsp.Rate * 4.0) * cycle;
                if (phase >= 1)
                {
                    phase -= 1;
                    cycle = 1 + r.Gauss() * Jitter;
                    // A rough voice skips beats.
                    rasp = !rasp;
                    shimmer = 1 + r.Gauss() * .04 - (rasp ? Rough * r.Range(.4, 1) : 0);
                }
                double o = Open - Shout * .12, x = phase / o;
                double flow = x < 1 ? x * (2 - 3 * x) * shimmer : 0;
                opening = x < 1 ? x * x * (1 - x) * 6.75 : 0;
                source = anti2.Run(anti1.Run(flow));
            }
            tilt += (source - tilt) * (1 - Math.Exp(-2 * Math.PI * (Tilt * (1 + Shout)) / Dsp.Rate));
            double noise = r.Signed(), breath = breathTone.Run(noise) * (air * .5 + voice * Breath * (.25 + opening));
            double excite = tilt * voice * 1.7 + breath;
            double shout = 1 + Shout * .05;
            double y = f[0].Run(excite, tract1 * Size * (1 + Shout * .07), 85 + air * 160);
            y = f[1].Run(y, tract2 * Size, 105 + air * 80);
            y = f[2].Run(y, tract3 * Size * shout, 150 - Shout * 30);
            y = f[3].Run(y, 3400 * Size, 230 - Shout * 70);
            y = f[4].Run(y, 4300 * Size, 290 - Shout * 60);
            y += hissLow.Run(hissHigh.Run(noise)) * hiss * .34;
            w.L[i] = (float)(y * power * (1 + .07 * wobble.Next()));
        }
        // Lips popping open after a closure.
        for (int i = 0; i + 1 < list.Count; i++)
            if ("ptk".Contains(list[i].name))
            {
                char c = list[i].name;
                Wave pop = Golpes.Crack(r, c == 'p' ? 300 : c == 'k' ? 900 : 2200, (c == 'p' ? 700 : c == 'k' ? 1700 : 4200) * Math.Sqrt(Size), .0035, 2, .004, .8);
                w.Add(pop, list[i].start + list[i].length - .002, .3);
            }
        return w.Filter(Biquad.High(90), Biquad.Peak(3000 * Size, 1, Shout * 4)).FadeOut(.03);
    }

    private static Biquad AntiAlias(double q)
    {
        double w = 2 * Math.PI * 17000 / (Dsp.Rate * 4), c = Math.Cos(w), a = Math.Sin(w) / (2 * q), a0 = 1 + a;
        return Biquad.Raw((1 - c) / 2 / a0, (1 - c) / a0, (1 - c) / 2 / a0, -2 * c / a0, (1 - a) / a0);
    }

    public static double Curve(double[] points, double u)
    {
        if (points.Length == 1)
            return points[0];
        double x = Math.Clamp(u, 0, 1) * (points.Length - 1);
        int i = Math.Min((int)x, points.Length - 2);
        return points[i] + (points[i + 1] - points[i]) * Dsp.Smooth(x - i);
    }
}
