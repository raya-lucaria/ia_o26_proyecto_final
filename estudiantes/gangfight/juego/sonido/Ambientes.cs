namespace Sonido;

// What each stage sounds like when nobody is fighting: a bed that never repeats audibly and the things that live there.
// Every one is a seamless stereo loop: whatever rings past the end comes back at the beginning.
static class Ambientes
{
    private const double Length = 32;

    private sealed class Place
    {
        public readonly Wave Mix = new(Length, true);
        public readonly Rng R;
        private readonly Wave space;

        public Place(string stage)
        {
            R = Rng.Named("ambiente " + stage);
            space = Ecos.Of(stage);
        }

        // A continuous texture; `sample` gets a random source and the time, and is called once per ear.
        public void Bed(double gain, Func<Rng, Func<double, double>> sample)
        {
            int n = Mix.Length, blend = Dsp.N(2.5);
            var bed = new Wave(n, true);
            for (int side = 0; side < 2; side++)
            {
                Func<double, double> f = sample(new Rng(R.Int(1 << 30)));
                var c = new float[n + blend];
                for (int i = 0; i < c.Length; i++)
                    c[i] = (float)(f((double)i / Dsp.Rate) * gain);
                float[] to = side == 0 ? bed.L : bed.R;
                for (int i = 0; i < n; i++)
                {
                    double u = i < blend ? (double)i / blend : 1;
                    to[i] = (float)(c[i] * Math.Sqrt(u) + (i < blend ? c[n + i] * Math.Sqrt(1 - u) : 0));
                }
            }
            // Each ear also hears some of the other side.
            for (int i = 0; i < n; i++)
            {
                Mix.L[i] += bed.L[i] * .93f + bed.R[i] * .24f;
                Mix.R[i] += bed.R[i] * .93f + bed.L[i] * .24f;
            }
        }

        // Something that happens `distance` away: duller, and more of the place than of itself.
        public void Event(Wave sound, double at, double gain, double pan, double distance = .5)
        {
            Wave dry = sound.Copy().Filter(Biquad.Low(13000 * Math.Pow(.12, distance), .6));
            Lay(dry, at, gain * (1 - distance * .55), pan);
            if (distance > .05)
                Lay(dry.Through(space), at, gain * (.35 + distance) * 1.2, pan * .5);
        }

        private void Lay(Wave sound, double at, double gain, double pan)
        {
            int n = Mix.Length, start = Dsp.N(at) % n;
            double angle = (Math.Clamp(pan, -1, 1) + 1) * Math.PI / 4, left = Math.Cos(angle) * gain, right = Math.Sin(angle) * gain;
            if (sound.Stereo)
            {
                left *= 1.3;
                right *= 1.3;
            }
            for (int i = 0; i < sound.Length; i++)
            {
                int k = (start + i) % n;
                Mix.L[k] += (float)(sound.L[i] * left);
                Mix.R[k] += (float)((sound.R ?? sound.L)[i] * right);
            }
        }

        // Scatters a sound over the loop.
        public void Scatter(int count, double gain, double distance, Func<Rng, Wave> make, double width = .9)
        {
            for (int i = 0; i < count; i++)
                Event(make(R), (i + R.Unit() * .8) * Length / count, gain * R.Range(.6, 1), R.Signed() * width, distance * R.Range(.75, 1.2));
        }

        public Wave Finish(double lufs) => Mix.Filter(Biquad.High(70), Biquad.LowShelf(170, -4)).Gain(Dsp.Db(lufs - Master.Integrated(Mix))).Limit(-4);
    }

    // ---------- Air, water and fire ----------
    private static Func<Rng, Func<double, double>> Wind(double low, double high, double gusts, double whistle = 0)
    {
        return r =>
        {
            var pink = new Pink(r);
            Svf body = new(), tone = new();
            Drift slow = new(r, gusts), quick = new(r, gusts * 5), bend = new(r, .5);
            return _ =>
            {
                double g = .5 + .5 * slow.Next(), x = pink.Next();
                g = g * g * .8 + .3 + .1 * quick.Next();
                double hz = low * Math.Pow(high / low, g);
                body.Run(x, hz, .8);
                tone.Run(x, hz * 2.1 * (1 + .12 * bend.Next()), 14);
                return body.Low * g * 2 + tone.Band * whistle * g * g * 2.2;
            };
        };
    }

    // Small waves against wood or stone.
    private static Func<Rng, Func<double, double>> Lapping(double bright) => r =>
    {
        var f = new Svf();
        Drift a = new(r, .9), b = new(r, 2.3), c = new(r, 1.4);
        return _ =>
        {
            double g = Math.Max(0, a.Next() * .7 + b.Next() * .4);
            f.Run(r.Signed(), 420 * bright * (1 + .7 * c.Next() + g), 1.6);
            return f.Band * g * g * 1.3;
        };
    };

    private static Func<Rng, Func<double, double>> Rumble(double hz, double move) => r =>
    {
        Biquad a = Biquad.Low(hz), b = Biquad.Low(hz * 1.5), up = Biquad.Band(hz * 2.4, .8);
        Drift slow = new(r, move), quick = new(r, 7);
        return _ =>
        {
            double x = r.Signed(), y = b.Run(a.Run(x)) * 4.5 + up.Run(x) * 1.1;
            return y * (.6 + .35 * slow.Next() + .15 * quick.Next());
        };
    };

    private static Func<Rng, Func<double, double>> Crackle(double rate, double low, double high) => r =>
    {
        double env = 0, decay = .99;
        var band = Biquad.Band(1800, 1);
        Drift busy = new(r, .7);
        return _ =>
        {
            if (r.Unit() < rate * (.6 + .5 * busy.Next()) / Dsp.Rate)
            {
                env = Math.Pow(r.Unit(), 3);
                decay = Math.Exp(-1 / (r.Range(.0004, .004) * Dsp.Rate));
                band = Biquad.Band(low * Math.Pow(high / low, r.Unit()), r.Range(1, 4));
            }
            env *= decay;
            return band.Run(r.Signed() * env) * 3;
        };
    };

    private static Wave Drip(Rng r)
    {
        double hz = r.Range(700, 2300);
        var w = new Wave(.3);
        double phase = 0;
        for (int i = 0; i < w.Length; i++)
        {
            double t = (double)i / Dsp.Rate;
            phase += 2 * Math.PI * hz * (1 + .9 * Math.Min(1, t / .03)) / Dsp.Rate;
            w.L[i] = (float)(Math.Sin(phase) * Math.Exp(-t / .016) * Math.Min(1, t / .001));
        }
        return w.Add(Materials.Bubbles(r, .02, 2, 500, 1300), .03, .5);
    }

    // ---------- Animals ----------
    private static Wave Cricket(Rng r, double hz, int chirps)
    {
        double every = r.Range(.42, .85);
        var w = new Wave(chirps * every + .2);
        for (int c = 0; c < chirps; c++)
            for (int p = 0; p < 3; p++)
            {
                int start = Dsp.N(c * every + p * .021), n = Dsp.N(.015);
                for (int i = 0; i < n; i++)
                    w.L[start + i] = (float)(Math.Sin(2 * Math.PI * hz * i / Dsp.Rate) * Math.Sin(Math.PI * i / n) * (.6 + p * .2));
            }
        return w;
    }

    private static Func<Rng, Func<double, double>> Cicadas(double hz, double pulse) => r =>
    {
        Biquad a = Biquad.Band(hz * r.Near(1, .02), 9), b = Biquad.Band(hz * 1.19, 12);
        Drift swell = new(r, .16);
        double phase = 0;
        return _ =>
        {
            phase += pulse / Dsp.Rate;
            double x = r.Signed(), g = Math.Max(0, .45 + .6 * swell.Next());
            return (a.Run(x) + b.Run(x) * .6) * (.55 + .45 * Math.Sin(2 * Math.PI * phase)) * g * g * 2.4;
        };
    };

    private static Wave Frog(Rng r)
    {
        double length = r.Range(.16, .3), rate = r.Range(34, 58);
        var w = new Wave(length + .05);
        Biquad a = Biquad.Band(r.Range(480, 700), 5), b = Biquad.Band(r.Range(1150, 1600), 6);
        double phase = 0;
        for (int i = 0; i < w.Length; i++)
        {
            double u = (double)i / Dsp.N(length);
            phase += rate * (1 + .25 * u) / Dsp.Rate;
            bool hit = phase >= 1;
            if (hit)
                phase -= 1;
            double x = hit ? Math.Sin(Math.PI * Math.Min(1, u)) : 0;
            w.L[i] = (float)((a.Run(x) + b.Run(x) * .8) * 30);
        }
        return w.Normalize(-6);
    }

    // A short song of swept whistles.
    private static Wave Bird(Rng r, double hz, int notes, double length, double sweep, double gap)
    {
        var w = new Wave(notes * (length + gap) * 1.4 + .1);
        double at = 0;
        for (int k = 0; k < notes; k++)
        {
            double from = hz * r.Near(1, .12), to = from * Math.Pow(2, sweep * r.Range(-1, 1)), n = Dsp.N(length * r.Near(1, .3)), phase = 0, trill = r.Chance(.35) ? r.Range(45, 90) : 0;
            int start = Dsp.N(at);
            for (int i = 0; i < n && start + i < w.Length; i++)
            {
                double u = i / n;
                phase += 2 * Math.PI * (from + (to - from) * u) * (1 + (trill > 0 ? .08 * Math.Sin(2 * Math.PI * trill * i / Dsp.Rate) : 0)) / Dsp.Rate;
                w.L[start + i] += (float)(Math.Sin(phase) * Math.Pow(Math.Sin(Math.PI * u), .8) * .5);
            }
            at += length + gap * r.Range(.5, 1.5);
        }
        return w;
    }

    // The zanate of Mexican campuses: rusty hinges and then a whistle nobody asked for.
    private static Wave Grackle(Rng r)
    {
        var w = new Wave(1.5);
        Wave hinge = Materials.Creak(r, .22).Filter(Biquad.High(1400)).Normalize(-8);
        w.Add(hinge, 0, .8);
        double phase = 0, from = r.Range(1900, 2500), to = r.Range(4600, 5800);
        for (int i = 0; i < Dsp.N(.62); i++)
        {
            double u = (double)i / Dsp.N(.62);
            phase += 2 * Math.PI * (from + (to - from) * Math.Pow(u, 1.7)) / Dsp.Rate;
            w.L[Dsp.N(.3) + i] += (float)((Math.Sin(phase) + .25 * Math.Sin(2 * phase)) * Math.Sin(Math.PI * Math.Pow(u, .7)) * .4);
        }
        return w;
    }

    private static Wave Hawk(Rng r)
    {
        var w = new Wave(1.2);
        double phase = 0, top = r.Range(2700, 3100);
        var rasp = new Drift(r, 70);
        var breath = Biquad.Band(2600, 1.5);
        for (int i = 0; i < w.Length; i++)
        {
            double u = (double)i / w.Length;
            phase += 2 * Math.PI * (top * (1 - .34 * Math.Pow(u, .8)) * (1 + .02 * rasp.Next()) - 700 * Math.Exp(-u * 30)) / Dsp.Rate;
            w.L[i] = (float)((Math.Sin(phase) + .35 * Math.Sin(2 * phase) + .2 * Math.Sin(3 * phase) + breath.Run(r.Signed()) * .6) * Dsp.Smooth(u * 14) * Math.Pow(1 - u, .8) * .3);
        }
        return w;
    }

    private static Wave Owl(Rng r)
    {
        var w = new Wave(1.6);
        double hz = r.Range(330, 400);
        foreach (var (at, length) in new[] { (0.0, .16), (.34, .5), (1.0, .4) })
            for (int i = 0; i < Dsp.N(length); i++)
            {
                double u = (double)i / Dsp.N(length), t = (double)i / Dsp.Rate;
                w.L[Dsp.N(at) + i] += (float)((Math.Sin(2 * Math.PI * hz * t * (1 - .04 * u)) + .15 * Math.Sin(4 * Math.PI * hz * t)) * Math.Pow(Math.Sin(Math.PI * u), .7) * .5);
            }
        return w;
    }

    // Howler monkeys a valley away.
    private static Wave Howler(Rng r)
    {
        var w = new Wave(4.5);
        for (int k = 0; k < 4; k++)
            w.Add(new Voz { Pitch = r.Range(75, 100), Size = .78, Shout = .9, Rough = .5, Breath = .9, Jitter = .05, Vibrato = .03, Tilt = 1500 }
                .Say(r, $"o{r.Range(600, 900):F0} u{r.Range(700, 1300):F0} o400", new[] { .8, 1.3, 1.1, .7 }, new[] { .2, 1, .8, .1 }).Normalize(-6), k * r.Range(.5, .9), .6);
        return w;
    }

    private static Wave Dog(Rng r)
    {
        int barks = 2 + r.Int(3);
        var w = new Wave(barks * .42 + .3);
        double size = r.Range(.95, 1.3);
        for (int b = 0; b < barks; b++)
            w.Add(new Voz { Pitch = 260 * size, Size = size, Shout = 1, Rough = .45, Breath = .5, Tilt = 3000 }.Say(r, "g18 A60 u70", new[] { .9, 1.35, .8 }).Normalize(-6), b * r.Range(.33, .42));
        return w;
    }

    // ---------- People and their things ----------
    private static Wave Car(Rng r)
    {
        double length = r.Pick(.18, .3, .7), a = r.Range(370, 430);
        var w = new Wave(length + .1);
        for (int i = 0; i < w.Length; i++)
        {
            double t = (double)i / Dsp.Rate, env = Dsp.Smooth(t / .012) * Dsp.Smooth((length - t) / .03), x = 0;
            foreach (double f in new[] { a, a * 1.26 })
                for (int k = 1; k < 9; k++)
                    x += Math.Sin(2 * Math.PI * f * k * t) / k;
            w.L[i] = (float)(x * env * .16);
        }
        return w;
    }

    // The knife sharpener's pan flute, up and down.
    private static Wave Afilador(Rng r)
    {
        var w = new Wave(2.6);
        int[] scale = { 0, 2, 4, 5, 7, 9, 11, 12, 14, 16 };
        double at = 0;
        for (int i = 0; i < 20; i++)
        {
            int k = i < 10 ? i : 19 - i;
            double length = i == 9 ? .24 : .062;
            w.Add(Vientos.Flute(r, 81 + scale[k], length, .8), at, .8);
            at += length;
        }
        return w;
    }

    // The steam whistle of the sweet-potato cart: long, sad, and falling.
    private static Wave Camotero(Rng r)
    {
        const double length = 3.6;
        var w = new Wave(length + .1);
        double phase = 0;
        var steam = new Svf();
        var shake = new Drift(r, 18);
        for (int i = 0; i < Dsp.N(length); i++)
        {
            double t = (double)i / Dsp.Rate, u = t / length, hz = 2450 * Math.Pow(.42, Math.Pow(u, 1.5)) * (1 + .006 * shake.Next());
            phase += 2 * Math.PI * hz / Dsp.Rate;
            steam.Run(r.Signed(), hz * 1.5, 1.2);
            w.L[i] = (float)((Math.Sin(phase) + .4 * Math.Sin(2 * phase) + .2 * Math.Sin(3 * phase) + steam.Band * .5) * Dsp.Smooth(t / .12) * Math.Pow(1 - u, .6) * .3);
        }
        return w;
    }

    public static Wave Bell(Rng r, double hz, double length = 4)
    {
        var w = new Wave(length);
        Materials.Ring(w, 0, .0006, (hz * .5, length * .9, .5), (hz, length * .7, .8), (hz * 1.19, length * .55, .6), (hz * 1.5, length * .4, .45), (hz * 2, length * .45, .7),
            (hz * 2.51, length * .25, .35), (hz * 3.02, length * .2, .3), (hz * 4.1, length * .12, .22), (hz * 5.4, length * .07, .14));
        return w.Normalize(-6);
    }

    // A diesel horn somewhere along the canyon: the Chepe.
    private static Wave Train(Rng r)
    {
        var w = new Wave(5.4);
        foreach (var (at, length) in new[] { (0.0, 1.3), (1.6, 1.3), (3.2, .45), (3.9, 1.4) })
            for (int i = 0; i < Dsp.N(length + .1); i++)
            {
                double t = (double)i / Dsp.Rate, env = Dsp.Smooth(t / .09) * Dsp.Smooth((length - t) / .12), x = 0;
                foreach (double f in new[] { 311.0, 370, 415, 494 })
                    for (int k = 1; k < 10; k++)
                        x += Math.Sin(2 * Math.PI * f * k * t * (1 - .01 * Math.Exp(-t / .1)) + k) / Math.Pow(k, .8);
                w.L[Dsp.N(at) + i] += (float)(x * env * .06);
            }
        return w;
    }

    private static Wave Flap(Rng r)
    {
        var w = new Wave(.5);
        double at = 0;
        for (int i = 0; i < 4 + r.Int(4); i++, at += r.Range(.05, .09))
            w.Add(Golpes.Cloth(r, r.Range(.012, .025), .5), at, r.Range(.4, 1));
        return w;
    }

    private static Wave Call(Rng r, string words, double[] tune, double pitch, double size) =>
        new Voz { Pitch = pitch, Size = size, Shout = .9, Tilt = 3200, Vibrato = .02 }.Say(r, words, tune).Normalize(-6);

    public static Wave Of(string stage)
    {
        var p = new Place(stage);
        switch (stage)
        {
            case "coliseo":
                // Ventilation, the hum of the lamps and the vendors up in the stands.
                p.Bed(.5, Rumble(110, .2));
                p.Bed(.16, Wind(300, 700, .1));
                p.Event(Call(p.R, "s90 e90 r30 b40 e520 s90 a260", new[] { 1.1, 1.25, 1.5, 1.5, 1.2 }, 150, 1.03), 4, .16, -.7, .7);
                p.Event(Call(p.R, "t40 o420 r40 t40 a90 s120", new[] { 1.3, 1.55, 1.3, 1.1 }, 170, 1.05), 13.5, .15, .65, .75);
                p.Event(Call(p.R, "r40 e90 f60 r30 e360 s80 k40 o200 s90", new[] { 1.1, 1.2, 1.5, 1.35, 1.1 }, 140, 1), 23, .15, -.2, .8);
                p.Scatter(5, .12, .7, r => Materials.Prop(r, "silla", 0));
                return p.Finish(-33);
            case "azotea":
                p.Bed(.3, Rumble(190, .25));
                p.Bed(.26, Wind(380, 1300, .22));
                p.Scatter(7, .12, .75, Car);
                p.Scatter(3, .16, .7, Dog);
                p.Event(Afilador(p.R), 6.5, .2, -.75, .6);
                p.Event(Camotero(p.R), 19.5, .22, .8, .65);
                for (int i = 0; i < 3; i++)
                    p.Event(Bell(p.R, 392), 12 + i * 1.7, .13, .35, .85);
                p.Scatter(6, .14, .25, Flap);
                p.Scatter(3, .07, .3, r => Bird(r, 3900, 5, .05, .5, .07));
                return p.Finish(-30);
            case "trajineras":
                p.Bed(.5, Lapping(1));
                p.Bed(.2, Lapping(.5));
                p.Bed(.1, Wind(260, 600, .15));
                for (int i = 0; i < 7; i++)
                    p.Event(Cricket(p.R, p.R.Range(4100, 5300), 26 + p.R.Int(20)), p.R.Unit() * Length, .035, p.R.Signed(), p.R.Range(.1, .5));
                p.Scatter(16, .1, .45, Frog);
                p.Scatter(5, .16, .3, r => Materials.Creak(r, r.Range(.2, .45)).Normalize(-8));
                p.Scatter(6, .18, .35, r => Materials.Slosh(r, r.Range(.4, .8)));
                p.Event(Call(p.R, "e90 l55 o620 t45 e260", new[] { 1.0, 1.35, 1.38, 1.36, 1.12, 1 }, 165, 1.02), 15, .16, .7, .85);
                return p.Finish(-30);
            case "templo":
                p.Bed(.11, Cicadas(5200, 118));
                p.Bed(.07, Cicadas(7100, 92));
                p.Bed(.16, Wind(300, 900, .18));
                p.Bed(.5, Crackle(26, 500, 4200));
                p.Bed(.16, Rumble(190, 1.2));
                for (int i = 0; i < 5; i++)
                    p.Event(Cricket(p.R, p.R.Range(2500, 3600), 22), p.R.Unit() * Length, .04, p.R.Signed(), p.R.Range(.2, .5));
                p.Scatter(9, .08, .5, Frog);
                p.Event(Owl(p.R), 5, .14, -.8, .5);
                p.Event(Owl(p.R), 21.5, .12, .7, .6);
                p.Event(Howler(p.R), 11, .2, .6, .95);
                return p.Finish(-30);
            case "cenote":
                p.Bed(.14, Rumble(95, .15));
                p.Bed(.34, Lapping(1.1));
                p.Bed(.05, Wind(900, 2600, .12));
                p.Scatter(22, .13, .55, Drip);
                p.Scatter(9, .05, .75, r => Bird(r, 5200, 9, .035, .6, .02));
                p.Scatter(4, .16, .4, r => Materials.Slosh(r, r.Range(.4, .9)));
                return p.Finish(-31);
            case "volcan":
                p.Bed(1.0, Rumble(72, .4));
                p.Bed(.3, Wind(240, 800, .2));
                p.Bed(.7, Crackle(34, 260, 2600));
                p.Scatter(42, .34, .25, r => Materials.Bubbles(r, .02, 2, 70, 260).Saturate(1.6, .2));
                p.Scatter(7, .12, .4, r =>
                {
                    // Gas escaping.
                    var w = new Wave(1.4);
                    var f = new Svf();
                    for (int i = 0; i < w.Length; i++)
                    {
                        double u = (double)i / w.Length;
                        f.Run(r.Signed(), 1200 + 1900 * u, 1.1);
                        w.L[i] = (float)(f.Band * Math.Sin(Math.PI * Math.Pow(u, .6)) * .5);
                    }
                    return w;
                });
                // The wind rocks the bell in the tower.
                p.Event(Bell(p.R, 233, 6), 8, .13, .75, .5);
                p.Event(Bell(p.R, 233, 6), 24.3, .09, .75, .55);
                return p.Finish(-29);
            case "barranca":
                p.Bed(.6, Wind(220, 1100, .14, .3));
                p.Bed(.1, r => { var pink = new Pink(r); Biquad a = Biquad.Band(900, .5); return _ => a.Run(pink.Next()); });
                p.Event(Hawk(p.R), 4.5, .13, -.6, .6);
                p.Event(Hawk(p.R), 18, .11, .7, .75);
                p.Event(Train(p.R), 9.5, .15, .55, 1);
                p.Scatter(7, .15, .15, r => Materials.Creak(r, r.Range(.2, .5)).Normalize(-8));
                p.Scatter(3, .12, .6, r => Call(r, "k30 A140 A60", new[] { 1.2, 1.1, .8 }, 420, 1.5));
                return p.Finish(-30);
            case "itam":
                Wave talk = Publico.Murmur(p.R, Length, 16);
                p.Event(talk.Filter(Biquad.High(180)), 0, .12, 0, .3);
                p.Bed(.22, Rumble(170, .2));
                p.Bed(.1, Wind(400, 1200, .2));
                p.Scatter(11, .06, .3, r => Bird(r, 4600, 4 + r.Int(5), .045, .55, .06));
                p.Scatter(4, .13, .35, Grackle);
                p.Scatter(18, .07, .15, Drip);
                p.Scatter(4, .1, .3, Flap);
                return p.Finish(-31);
            default:
                // Above the clouds: thin wind, the big fan, and balloons breathing fire.
                p.Bed(.5, Wind(320, 1500, .16, .2));
                p.Bed(.06, r =>
                {
                    Biquad air = Biquad.Band(520, .7);
                    double phase = 0;
                    return _ =>
                    {
                        phase += 49.0 / Dsp.Rate;
                        double x = air.Run(r.Signed()) * 1.5;
                        for (int k = 2; k < 9; k++)
                            x += Math.Sin(2 * Math.PI * phase * k) / k;
                        return x;
                    };
                });
                p.Scatter(4, .22, .6, r =>
                {
                    var w = new Wave(r.Range(1, 1.8));
                    var f = new Svf();
                    var roar = new Drift(r, 45);
                    for (int i = 0; i < w.Length; i++)
                    {
                        double u = (double)i / w.Length;
                        f.Run(r.Signed(), 700, .7);
                        w.L[i] = (float)((f.Band + f.Low * .6) * Dsp.Smooth(u * 9) * Dsp.Smooth((1 - u) * 5) * (.75 + .25 * roar.Next()) * .6);
                    }
                    return w;
                });
                p.Scatter(3, .09, .7, Hawk);
                p.Scatter(4, .1, .3, r => Materials.Creak(r, r.Range(.2, .4)).Normalize(-8));
                return p.Finish(-32);
        }
    }
}
