namespace Sonido;

// Blown and bowed instruments, built harmonic by harmonic so their tone opens and closes with the breath.
static class Vientos
{
    // One note. `color` gives the level of a harmonic in dB from its frequency and the breath (0 to 1).
    private static Wave Tone(Rng r, double midi, double length, double velocity, Func<int, double, double, double> color, double attack, double release,
        double scoop, double vibrato, double vibratoHz, double breathNoise, double breathHz, double fall = 0)
    {
        double hz = Dsp.Hz(midi);
        var w = new Wave(length + release * 5);
        int harmonics = Math.Min(40, (int)(13500 / hz));
        var phase = new double[harmonics];
        var drift = new Drift[harmonics];
        var level = new double[harmonics];
        var shake = new double[harmonics];
        for (int k = 0; k < harmonics; k++)
        {
            phase[k] = r.Unit() * .016;
            // Sampled every 16 samples, so it moves 16 times faster.
            drift[k] = new Drift(new Rng(r.Int(1 << 30)), r.Range(5, 11) * 16);
        }
        var lip = new Drift(r, 8);
        Biquad breath = Biquad.Band(breathHz, .8);
        double turn = r.Unit() * 6.28;
        for (int i = 0; i < w.Length; i++)
        {
            double t = (double)i / Dsp.Rate;
            double env = t < length ? (1 - Math.Exp(-t / attack)) * (1 + .16 * Math.Exp(-t / .06)) : (1 - Math.Exp(-length / attack)) * Math.Exp(-(t - length) / release);
            double air = env * velocity;
            double late = Dsp.Smooth((t - .16) / .3);
            double bend = Math.Pow(2, (-scoop * Math.Exp(-t / .028) + vibrato * late * Math.Sin(turn + 2 * Math.PI * vibratoHz * t) + .05 * lip.Next()
                - fall * Math.Max(0, t - length * .55) / Math.Max(.05, length * .45)) / 12);
            if ((i & 31) == 0)
                for (int k = 0; k < harmonics; k++)
                    level[k] = Dsp.Db(color(k + 1, hz * (k + 1), air));
            double sum = 0, step = hz * bend / Dsp.Rate;
            if ((i & 15) == 0)
                for (int k = 0; k < harmonics; k++)
                    shake[k] = 1 + .1 * drift[k].Next();
            for (int k = 0; k < harmonics; k++)
            {
                phase[k] += step * (k + 1);
                sum += Dsp.Turn(phase[k]) * level[k] * shake[k];
            }
            w.L[i] = (float)((sum * .24 + breath.Run(r.Signed()) * breathNoise * (.25 + Math.Exp(-t / .03))) * env * (.4 + .6 * velocity));
        }
        return w.FadeOut(.01);
    }

    // The bell of the horn passes a band around 1.2 kHz; the harder it is blown, the further up the harmonics reach.
    public static Wave Trumpet(Rng r, double midi, double length, double velocity = .8, double fall = 0) =>
        Tone(r, midi, length, velocity, (k, f, air) =>
        {
            double edge = 900 + 3400 * air * air, body = 7 * Math.Exp(-Math.Pow(Math.Log2(f / 1250), 2) / 1.2);
            return body - 10 * Math.Log2(1 + Math.Pow(f / edge, 2.6)) - 4.5;
        }, .016, .03, .35, .16, 5.6, .05, 1900, fall).Filter(Biquad.High(160));

    public static Wave Trombone(Rng r, double midi, double length, double velocity = .8, double fall = 0) =>
        Tone(r, midi, length, velocity, (k, f, air) =>
        {
            double edge = 500 + 2100 * air * air, body = 6 * Math.Exp(-Math.Pow(Math.Log2(f / 620), 2) / 1.4);
            return body - 10 * Math.Log2(1 + Math.Pow(f / edge, 2.5)) - 4;
        }, .026, .04, .4, .1, 5.2, .04, 900, fall).Filter(Biquad.High(60));

    // A sousaphone: round, with just enough growl to be heard on small speakers.
    public static Wave Tuba(Rng r, double midi, double length, double velocity = .85) =>
        Tone(r, midi, length, velocity, (k, f, air) =>
        {
            double edge = 260 + 900 * air * air, body = 5 * Math.Exp(-Math.Pow(Math.Log2(f / 240), 2) / 1.6);
            return body - 10 * Math.Log2(1 + Math.Pow(f / edge, 2.2)) - 2;
        }, .022, .05, .5, .03, 4.8, .06, 420).Saturate(1.5, .12).Filter(Biquad.High(34));

    public static Wave Clarinet(Rng r, double midi, double length, double velocity = .7) =>
        Tone(r, midi, length, velocity, (k, f, air) => (k % 2 == 0 ? -17 + 10 * Math.Min(1, f / 3500) : 0) - 8.5 * Math.Log2(1 + Math.Pow(f / (700 + 1900 * air), 1.8)) - 3,
            .02, .035, .12, .1, 5.3, .05, 2400).Filter(Biquad.High(130));

    public static Wave Sax(Rng r, double midi, double length, double velocity = .8, double fall = 0) =>
        Tone(r, midi, length, velocity, (k, f, air) =>
        {
            double body = 6 * Math.Exp(-Math.Pow(Math.Log2(f / 620), 2) / .8) + 4 * Math.Exp(-Math.Pow(Math.Log2(f / 1900), 2) / .5);
            return body - 8 * Math.Log2(1 + Math.Pow(f / (1000 + 2600 * air), 2)) - 5;
        }, .02, .04, .5, .2, 5.4, .1, 2100, fall).Saturate(1.6, .15).Filter(Biquad.High(110));

    // A bamboo or clay flute with plenty of air.
    public static Wave Flute(Rng r, double midi, double length, double velocity = .7, double fall = 0) =>
        Tone(r, midi, length, velocity, (k, f, air) => k switch { 1 => 2, 2 => -15 + 7 * air, 3 => -21 + 9 * air, 4 => -33, _ => -44 - k }, .035, .05, -.12, .22, 5.1, .3, Dsp.Hz(midi) * 1.02, fall)
            .Filter(Biquad.High(200));

    // Conch shell: a slow swell with a broken edge.
    public static Wave Conch(Rng r, double midi, double length, double velocity = .9) =>
        Tone(r, midi, length, velocity, (k, f, air) => -11 * Math.Log2(1 + Math.Pow(f / (380 + 900 * air * air), 1.9)) - 2, .16, .16, 1.6, .12, 4.2, .12, 800).Saturate(1.7, .2).Filter(Biquad.High(90));

    // Three players bowing together.
    public static Wave Violins(Rng r, double midi, double length, double velocity = .7, int players = 3)
    {
        var w = new Wave(length + .3);
        for (int p = 0; p < players; p++)
            w.Add(Tone(r, midi + r.Signed() * .07, length, velocity, (k, f, air) =>
                -6 * Math.Log2(k) * (1.12 - .25 * air) - 3 * Math.Log2(1 + Math.Pow(f / 5200, 2)) + 4 * Math.Exp(-Math.Pow(Math.Log2(f / 460), 2) / .25) + 5 * Math.Exp(-Math.Pow(Math.Log2(f / 2700), 2) / .6) - 4,
                .035 + r.Unit() * .02, .06, .18, .2, r.Range(5.4, 6.2), .07, 3400), r.Unit() * .012, 1.0 / players);
        return w.Filter(Biquad.High(190), Biquad.Peak(290, 3, 3));
    }

    // Two or three reeds a hair out of tune, pushed by the bellows.
    public static Wave Accordion(Rng r, double midi, double length, double velocity = .75, double wet = .11)
    {
        var w = new Wave(length + .1);
        double[] detune = { 0, wet, -wet * .9 };
        double hz = Dsp.Hz(midi), release = .018;
        int harmonics = Math.Min(44, (int)(14000 / hz));
        var bellows = new Drift(r, 4);
        for (int reed = 0; reed < 3; reed++)
        {
            double f = hz * Dsp.Semis(detune[reed]), phase = r.Unit();
            // A free reed chops the air into short pulses.
            double[] pulse = Enumerable.Range(1, harmonics).Select(k => Math.Sin(Math.PI * k * .23) / (k * .23 * Math.PI)).ToArray();
            for (int i = 0; i < w.Length; i++)
            {
                double t = (double)i / Dsp.Rate, env = t < length ? 1 - Math.Exp(-t / .011) : Math.Exp(-(t - length) / release);
                if (t > length && env < .0005)
                    break;
                phase += f * (1 - .006 * Math.Exp(-t / .02)) / Dsp.Rate;
                double sum = 0;
                for (int k = 1; k <= harmonics; k++)
                    sum += Dsp.Turn(k * phase + .25) * pulse[k - 1];
                w.L[i] += (float)(sum * env * velocity * .3 * (reed == 0 ? 1 : .8) * (1 + (reed == 0 ? .05 * bellows.Next() : 0)));
            }
        }
        return w.Filter(Biquad.High(170), Biquad.Peak(900, .8, 3), Biquad.Peak(2300, 1, 3), Biquad.Low(9500)).FadeOut(.01);
    }
}

// Struck bars, organs and synthesizers.
static class Teclas
{
    // The marimba of Chiapas: rosewood bars over resonators with a membrane that buzzes ("charleo").
    public static Wave Marimba(Rng r, double midi, double velocity = .8, double buzz = .5)
    {
        double hz = Dsp.Hz(midi), t60 = Math.Clamp(1.5 * Math.Pow(2, (52 - midi) / 13), .16, 2.2);
        var w = new Wave(Math.Min(1.6, t60 * 1.1));
        double mallet = .0011 - .0007 * velocity;
        Materials.Ring(w, 0, mallet, (hz, t60, 1), (hz * 3.95, t60 * .3, .34), (hz * 9.6, t60 * .11, .16), (hz * 1.004, t60 * .8, .12));
        w.Gain(velocity);
        if (buzz > 0)
        {
            // The membrane only rattles while the bar is loud.
            Wave rattle = w.Copy().Map(x => Math.Max(0, Math.Abs(x) - .12) * Math.Sign(x) * 2.2).Saturate(5, .5).Filter(Biquad.High(900), Biquad.Band(2300, .6));
            w.Add(rattle, 0, .2 * buzz);
        }
        return w.Add(Golpes.Crack(r, 700, 1900, .0014, 1, .001), 0, .09 * velocity).Gain(.75).FadeOut(.02);
    }

    // The cheap, beloved keyboard of a cumbia sonidera.
    public static Wave Organ(Rng r, double midi, double length, double velocity = .7)
    {
        double hz = Dsp.Hz(midi);
        var w = new Wave(length + .06);
        double[] bars = { .5, 1, 2, 3, 4, 6, 8 }, gain = { .5, 1, .75, .3, .5, .16, .22 };
        for (int i = 0; i < w.Length; i++)
        {
            double t = (double)i / Dsp.Rate, env = t < length ? 1 - Math.Exp(-t / .003) : Math.Exp(-(t - length) / .008);
            double vib = 1 + .006 * Math.Sin(2 * Math.PI * 6.4 * t) * Dsp.Smooth(t / .15), sum = 0;
            for (int k = 0; k < bars.Length; k++)
                sum += Dsp.Turn(hz * bars[k] * t) * gain[k] * vib;
            w.L[i] = (float)(sum * env * velocity * .24 * (1 + .12 * Math.Sin(2 * Math.PI * 6.4 * t)));
        }
        return w.Saturate(1.8, .1).Filter(Biquad.High(140), Biquad.Low(8500)).FadeOut(.005);
    }

    // A gliding lead for the sonidero's keyboard solos.
    public static Wave Lead(Rng r, double from, double midi, double length, double velocity = .7)
    {
        var w = new Wave(length + .12);
        double a = r.Unit(), b = r.Unit(), c = r.Unit();
        var f = new Svf();
        for (int i = 0; i < w.Length; i++)
        {
            double t = (double)i / Dsp.Rate, env = t < length ? 1 - Math.Exp(-t / .006) : Math.Exp(-(t - length) / .025);
            double note = midi + (from - midi) * Math.Exp(-t / .022) + .22 * Math.Sin(2 * Math.PI * 5.8 * t) * Dsp.Smooth((t - .12) / .2);
            double hz = Dsp.Hz(note), step = hz / Dsp.Rate;
            double Saw(ref double phase, double detune)
            {
                double s = step * detune;
                phase += s;
                phase -= Math.Floor(phase);
                double y = 2 * phase - 1;
                if (phase < s) { double x = phase / s; y -= x + x - x * x - 1; }
                else if (phase > 1 - s) { double x = (phase - 1) / s; y -= x * x + x + x + 1; }
                return y;
            }
            double sum = Saw(ref a, .9982) + Saw(ref b, 1.0022) * .8 + Saw(ref c, .5) * .5;
            f.Run(sum, 1200 + 3800 * Math.Exp(-t / .18) + hz * 1.5, 1.3);
            w.L[i] = (float)(f.Low * env * velocity * .28);
        }
        return w.Filter(Biquad.High(180)).FadeOut(.01);
    }
}
