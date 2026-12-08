namespace Sonido;

// Crowds made of people: every shout, whistle and pair of hands is synthesized on its own and placed in the stands.
static class Publico
{
    private static Voz Person(Rng r, double shout)
    {
        bool woman = r.Chance(.42), child = r.Chance(.1);
        return new Voz
        {
            Pitch = child ? r.Range(270, 360) : woman ? r.Range(190, 270) : r.Range(105, 175), Size = child ? r.Range(1.3, 1.45) : woman ? r.Range(1.12, 1.22) : r.Range(.94, 1.06),
            Shout = shout, Rough = r.Range(0, .3) * shout, Breath = r.Range(.06, .2), Vibrato = r.Range(.004, .03), VibratoHz = r.Range(4.5, 6.5), Tilt = 3200
        };
    }

    // Wraps around the end so loops have no seam.
    private static void Wrap(Wave into, Wave sound, double at, double gain, double pan)
    {
        int n = into.Length, start = (Dsp.N(at) % n + n) % n;
        double angle = (Math.Clamp(pan, -1, 1) + 1) * Math.PI / 4, left = Math.Cos(angle) * gain, right = Math.Sin(angle) * gain;
        for (int i = 0; i < sound.Length; i++)
        {
            int k = (start + i) % n;
            into.L[k] += (float)(sound.L[i] * left);
            into.R[k] += (float)(sound.L[i] * right);
        }
    }

    // Further away is quieter and duller, and arrives later.
    private static Wave Seat(Wave voice, double distance) => voice.Filter(Biquad.Low(9000 / (1 + distance * 1.6), .6));

    // Many throats, one vowel: "ooh", "eeeh". Each starts and lets go at its own moment.
    public static Wave Shout(Rng r, int people, double length, string vowels, double[] tune, double[] loud, double shout, double spread)
    {
        var w = new Wave(length + 1, true);
        for (int p = 0; p < people; p++)
        {
            Voz mouth = Person(r, Math.Clamp(shout + r.Signed() * .25, 0, 1.1));
            double mine = length * r.Range(.6, 1.05) * 1000, part = mine / vowels.Length, distance = r.Unit();
            string words = string.Join(' ', vowels.Select(v => v + part.ToString("F0")));
            double key = Math.Pow(1.19, r.Signed()) * r.Range(1.1, 1.45);
            Wave voice = Seat(mouth.Say(r, words, tune.Select(x => x * key).ToArray(), loud).Normalize(-6), distance);
            w.Add(voice, Math.Abs(r.Gauss()) * spread + distance * .05, r.Range(.4, 1) / (1 + distance * 1.5), r.Signed() * .95);
        }
        return w;
    }

    private static Wave Clap(Rng r)
    {
        var w = new Wave(.05);
        double hz = r.Range(750, 1900);
        w.Add(Golpes.Crack(r, 500, hz, r.Range(.0018, .004), 2, .003, 1.1), 0, 1);
        return w.Normalize(-6);
    }

    public static void Claps(Wave w, Rng r, int people, double from, double length, double gain, bool fade = true)
    {
        for (int p = 0; p < people; p++)
        {
            double rate = r.Range(3.2, 5.2), t = from + r.Unit() / rate, pan = r.Signed(), distance = r.Unit(), level = gain * r.Range(.4, 1) / (1 + distance * 1.5);
            Wave hands = Seat(Clap(r), distance);
            double stop = from + length * (fade ? r.Range(.45, 1) : 1);
            while (t < stop)
            {
                double u = (t - from) / length;
                w.Add(hands, t, level * r.Range(.7, 1) * (fade ? Math.Min(1, 2.2 * (1 - u)) * Dsp.Smooth(u * 8) : 1), pan);
                t += r.Near(1 / rate, .07);
            }
        }
    }

    // Two fingers in the mouth: a bright whistle that swoops.
    public static Wave Whistle(Rng r, double length)
    {
        var w = new Wave(length + .05);
        double a = r.Range(1500, 2200), b = a * r.Range(1.25, 1.7), phase = 0;
        bool twice = r.Chance(.5);
        var breath = Biquad.Band(2600, 2);
        var shake = new Drift(r, 30);
        for (int i = 0; i < w.Length; i++)
        {
            double u = (double)i / Dsp.N(length);
            double hz = twice ? (u < .45 ? a + (b - a) * Dsp.Smooth(u / .4) : b - (b - a * .9) * Dsp.Smooth((u - .5) / .45)) : a + (b - a) * Math.Sin(Math.PI * Math.Min(1, u));
            double env = Dsp.Smooth(u / .08) * Dsp.Smooth((1 - u) / .15) * (twice && u is > .43 and < .5 ? .15 : 1);
            phase += 2 * Math.PI * hz * (1 + .008 * shake.Next()) / Dsp.Rate;
            w.L[i] = (float)((Math.Sin(phase) + .12 * Math.Sin(2 * phase) + breath.Run(r.Signed()) * .25) * env * .5);
        }
        return w;
    }

    // A matraca: a wooden tongue snapping over a toothed wheel as someone swings it.
    public static Wave Matraca(Rng r, double length)
    {
        var w = new Wave(length + .1);
        double t = 0, body = r.Range(850, 1150), turn = r.Range(2.6, 3.6);
        while (t < length)
        {
            double speed = 46 + 22 * Math.Sin(2 * Math.PI * turn * t), u = t / length;
            var tooth = new Wave(.03);
            Materials.Ring(tooth, 0, .00025, (r.Near(body, .03), .014, 1), (r.Near(body * 2.15, .03), .01, .8), (r.Near(body * 3.7, .04), .008, .5));
            tooth.Add(Golpes.Crack(r, 1500, 3400, .0007, 1, .001), 0, .5);
            w.Add(tooth, t, (.65 + .35 * Math.Sin(2 * Math.PI * turn * t)) * Dsp.Smooth(u * 12) * Dsp.Smooth((1 - u) * 9) * r.Range(.8, 1));
            t += 1 / speed;
        }
        return w.Normalize(-6);
    }

    // A stadium horn: a plastic trumpet blown without mercy.
    public static Wave Horn(Rng r, double length)
    {
        var w = new Wave(length + .05);
        double hz = r.Range(225, 265), phase = 0;
        var growl = new Drift(r, 38);
        Biquad f1 = Biquad.Band(620, 1.4), f2 = Biquad.Band(1500, 2), f3 = Biquad.Band(2700, 2);
        for (int i = 0; i < w.Length; i++)
        {
            double t = (double)i / Dsp.Rate, u = t / length, env = Dsp.Smooth(t / .03) * Dsp.Smooth((1 - u) / .12);
            phase += hz * (1 + .012 * growl.Next() - .05 * Math.Exp(-t / .03)) / Dsp.Rate;
            double x = 0;
            for (int k = 1; k <= 22; k++)
                x += Math.Sin(2 * Math.PI * k * phase) / Math.Pow(k, .75);
            w.L[i] = (float)((f1.Run(x) + f2.Run(x) * .9 + f3.Run(x) * .6) * env * .3);
        }
        return w.Normalize(-6);
    }

    private static Wave Arena(Wave dry, double wet, double direct = .7) =>
        dry.Copy().Gain(direct).Add(dry.Through(Ecos.Of("coliseo")).Gain(1), 0, wet);

    // Conversation and restlessness that never repeats a word. A seamless loop.
    public static Wave Murmur(Rng r, double length, int people)
    {
        var w = new Wave(length, true);
        string vowels = "aeoaeoiu", consonants = "mnldrbsg";
        for (int p = 0; p < people; p++)
        {
            Voz mouth = Person(r, r.Range(.05, .3));
            double t = r.Unit() * length, pan = r.Signed(), distance = r.Unit(), end = t + length, level = r.Range(.3, 1) / (1 + distance * 1.5);
            while (t < end)
            {
                int syllables = 2 + r.Int(6);
                var words = new List<string>();
                for (int s = 0; s < syllables; s++)
                {
                    words.Add(consonants[r.Int(consonants.Length)] + r.Range(35, 60).ToString("F0"));
                    words.Add(vowels[r.Int(vowels.Length)] + r.Range(70, 130).ToString("F0"));
                }
                Wave phrase = Seat(mouth.Say(r, string.Join(' ', words), new[] { r.Range(1, 1.25), r.Range(1, 1.2), r.Range(.8, 1) }).Normalize(-8), distance);
                if (t + phrase.Seconds < end)
                    Wrap(w, phrase, t, level, pan);
                t += phrase.Seconds + r.Range(.2, 2.4);
            }
        }
        return w;
    }

    private static Wave Loop(Wave w, double lufs)
    {
        // Reverberation also wraps around.
        int n = w.Length;
        Wave wet = w.Through(Ecos.Of("coliseo"));
        for (int i = n; i < wet.Length; i++)
        {
            wet.L[i % n] += wet.L[i];
            wet.R[i % n] += wet.R[i];
        }
        wet.Resize(n);
        w.Gain(.45).Add(wet, 0, 1);
        return w.Filter(Biquad.Peak(350, .8, -3)).Gain(Dsp.Db(lufs - Master.Integrated(w))).Limit(-3);
    }

    public static Wave Calm(Rng r) => Loop(Murmur(r, 16, 90), -24);

    // The same stands on their feet: shouts, claps, whistles, matracas and a horn now and then.
    public static Wave Lively(Rng r)
    {
        const double length = 16;
        Wave w = Murmur(r, length, 46);
        for (int p = 0; p < 90; p++)
        {
            Voz mouth = Person(r, r.Range(.5, 1));
            string vowel = r.Pick("e", "a", "o", "e");
            double ms = r.Range(350, 1300), key = r.Range(1.2, 1.7);
            Wave yell = Seat(mouth.Say(r, $"{vowel}{ms:F0}", new[] { key, key * r.Range(1.05, 1.3), key * .85 }, new[] { .6, 1, .7 }).Normalize(-6), r.Unit());
            Wrap(w, yell, r.Unit() * length, r.Range(.3, .9), r.Signed());
        }
        for (int p = 0; p < 34; p++)
        {
            double rate = r.Range(3.4, 5), pan = r.Signed(), from = r.Unit() * length, span = r.Range(2, 5), distance = r.Unit();
            Wave hands = Seat(Clap(r), distance);
            for (double t = 0; t < span; t += r.Near(1 / rate, .07))
                Wrap(w, hands, from + t, .5 * Math.Sin(Math.PI * t / span) / (1 + distance), pan);
        }
        for (int i = 0; i < 6; i++)
            Wrap(w, Seat(Whistle(r, r.Range(.4, .8)), .5), r.Unit() * length, .22, r.Signed() * .8);
        for (int i = 0; i < 3; i++)
            Wrap(w, Seat(Matraca(r, r.Range(1, 1.8)), .5), i * length / 3 + r.Unit() * 3, .3, r.Signed() * .8);
        Wrap(w, Seat(Horn(r, .7), .7), 9.3, .2, -.6);
        Wrap(w, Seat(Horn(r, .9), .8), 10.2, .2, -.6);
        return Loop(w, -21);
    }

    // A sharp intake and "¡ooooh!".
    public static Wave Gasp(Rng r) =>
        Arena(Shout(r, 110, 1.5, "o", new[] { 1.0, 1.25, 1.05, .8 }, new[] { .4, 1, .8, .25 }, .55, .07), .9).Filter(Biquad.High(120)).Level(-13, -2, .4).Trim(-52, .2);

    // "¡Uuuuuy!": that was close.
    public static Wave Close(Rng r) =>
        Arena(Shout(r, 100, 1.5, "uui", new[] { .9, 1.35, 1.4, 1.0 }, new[] { .5, 1, .9, .3 }, .5, .09), .9).Filter(Biquad.High(120)).Level(-14.5, -2, .4).Trim(-52, .2);

    // "¡Eeeeh!" with hands and whistles.
    public static Wave Cheer(Rng r)
    {
        Wave w = Shout(r, 130, 2.1, r.Pick("e", "ea", "a"), new[] { 1.1, 1.5, 1.4, 1.05 }, new[] { .5, 1, .9, .3 }, .9, .13).Resize(Dsp.N(4.2));
        Claps(w, r, 46, .25, 3.6, .42);
        for (int i = 0; i < 4; i++)
            w.Add(Whistle(r, r.Range(.4, .8)), r.Range(.2, 1.8), .16, r.Signed() * .9);
        w.Add(Matraca(r, 1.5), r.Range(.3, .8), .2, r.Signed() * .7);
        return Arena(w, .8).Filter(Biquad.High(120)).Level(-12.5, -2, .4).Trim(-52, .3);
    }

    // The whole arena for a new champion.
    public static Wave Ovation(Rng r)
    {
        Wave w = Shout(r, 170, 2.8, "ea", new[] { 1.1, 1.55, 1.6, 1.4, 1.1 }, new[] { .4, 1, 1, .8, .3 }, 1, .22).Resize(Dsp.N(8.5));
        w.Add(Shout(r, 90, 2.6, "o", new[] { 1.0, 1.4, 1.4, 1 }, new[] { .4, 1, .8, .2 }, .9, .4), 2.4, .7);
        Claps(w, r, 90, .4, 7.6, .46);
        for (int i = 0; i < 9; i++)
            w.Add(Whistle(r, r.Range(.4, .9)), r.Range(.2, 5), .16, r.Signed() * .95);
        for (int i = 0; i < 4; i++)
            w.Add(Matraca(r, r.Range(1.4, 2.4)), .3 + i * 1.3, .2, r.Signed() * .9);
        w.Add(Horn(r, .8), 1.1, .16, -.7).Add(Horn(r, 1.1), 2.2, .16, -.7).Add(Horn(r, .9), 3.1, .14, .8);
        return Arena(w, .8).Filter(Biquad.High(120)).Level(-11.5, -2, .4).Trim(-54, .6);
    }

    // A few people nearby, outdoors: students, or boats moored alongside.
    public static Wave Few(Rng r, int people)
    {
        Wave w = Shout(r, people, 1.3, r.Pick("e", "o", "ea"), new[] { 1.1, 1.5, 1.3, 1 }, new[] { .6, 1, .7, .2 }, .8, .16).Resize(Dsp.N(2.8));
        Claps(w, r, people / 2 + 2, .3, 2.2, .5);
        w.Add(Whistle(r, .5), r.Range(.3, .9), .16, r.Signed());
        return w.Filter(Biquad.High(160)).Level(-15, -2, .4).Trim(-52, .2);
    }
}
