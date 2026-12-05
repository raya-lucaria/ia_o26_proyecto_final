namespace Sonido;

// Struck objects and floors: every material rings with its own set of partials.
static class Materials
{
    // Adds decaying partials struck by a contact of `contact` seconds: the longer it lasts, the duller it sounds.
    public static void Ring(Wave w, double at, double contact, params (double hz, double t60, double gain)[] partials)
    {
        int start = Dsp.N(at);
        foreach (var (hz, t60, gain) in partials)
        {
            if (hz > Dsp.Rate * .46)
                continue;
            double step = 2 * Math.PI * hz / Dsp.Rate, decay = Math.Exp(-1 / (Dsp.Tau(t60) * Dsp.Rate));
            // Spectrum of a half-sine push.
            double x = 2 * hz * contact, pulse = Math.Abs(x - 1) < 1e-3 ? Math.PI / 4 : Math.Abs(Math.Cos(Math.PI * x / 2) / (1 - x * x));
            double amp = gain * pulse, c = 2 * Math.Cos(step) * decay, d = -decay * decay;
            double y1 = -Math.Sin(step) / decay, y2 = -Math.Sin(2 * step) / (decay * decay), ramp = 1 / Math.Max(1.0, contact * .5 * Dsp.Rate);
            int n = Math.Min(w.Length - start, Dsp.N(t60 * 1.15));
            for (int i = 0; i < n; i++)
            {
                double y = c * y1 + d * y2;
                y2 = y1;
                y1 = y;
                w.L[start + i] += (float)(y * amp * Math.Min(1, i * ramp));
            }
        }
    }

    // A random set of partials between two frequencies; high ones are weaker and die sooner.
    public static (double, double, double)[] Plate(Rng r, double low, double high, int count, double t60, double damping, double tilt)
    {
        var result = new (double, double, double)[count];
        for (int k = 0; k < count; k++)
        {
            double hz = low * Math.Pow(high / low, (k + r.Unit() * .8) / count);
            result[k] = (hz, t60 * Math.Pow(low / hz, damping) * r.Range(.7, 1.2), Math.Pow(low / hz, tilt) * r.Range(.45, 1));
        }
        return result;
    }

    // Grit, gravel or splinters: many tiny grains that thin out.
    public static Wave Grit(Rng r, double length, int grains, double low, double high)
    {
        var w = new Wave(length + .02);
        for (int g = 0; g < grains; g++)
        {
            double at = length * Math.Pow(r.Unit(), 1.5), decay = r.Range(.0003, .0016), gain = Math.Pow(r.Unit(), 2) * Math.Exp(-at / length * 1.6);
            var band = Biquad.Band(low * Math.Pow(high / low, r.Unit()), r.Range(2, 5));
            int start = Dsp.N(at), n = Dsp.N(decay * 10 + .002);
            for (int i = 0; i < n && start + i < w.Length; i++)
                w.L[start + i] += (float)(band.Run(r.Signed() * Math.Exp(-(double)i / Dsp.Rate / decay)) * gain * 4);
        }
        return w;
    }

    public static readonly string[] Floors = { "lona", "madera", "piedra", "concreto", "hule", "metal" };

    // Something soft meeting a floor. weight 0: a boot step; 1: landing on both feet; 2: a whole body going down.
    public static Wave Floor(Rng r, string floor, int weight)
    {
        var w = new Wave(.12);
        double k = weight switch { 0 => .0026, 1 => .0034, _ => .0046 }, big = weight switch { 0 => 1.18, 1 => 1, _ => .86 };
        var ring = new Wave(1.1);
        // The boot or the body itself, the same on any floor.
        w.Add(Golpes.Crack(r, 260, r.Near(720, .15), .004 + weight * .002, 2 + weight, .012 + weight * .014, .7), 0, weight == 0 ? .34 : .5);
        w.Add(Golpes.Thud(r, 72 * big, 250 * big, 7, .014 + weight * .011, 1.6), 0, .4 + weight * .22);
        if (weight > 0)
            w.Add(Golpes.Cloth(r, .03 + weight * .012, .8), .004, .14);
        if (weight == 2)
        {
            w.Add(Golpes.Dough(r, .8, .03, -.28), .001, .4);
            // Arms and legs arrive a moment later.
            double late = r.Range(.045, .08);
            w.Add(Golpes.Thud(r, 95, 320, 6, .02, 1.5), late, .5);
            w.Add(Golpes.Crack(r, 300, r.Near(900, .2), .006, 3, .01), late, .34);
        }
        switch (floor)
        {
            case "lona":
                // A wrestling ring: canvas over planks on steel beams. It booms like a huge drum and its springs rattle.
                Ring(ring, 0, k, Plate(r, 54 * r.Near(1, .04), 330, 11, weight == 0 ? .22 : .42 + weight * .06, .5, .3));
                w.Add(ring, 0, weight == 0 ? .34 : .95);
                w.Add(Golpes.Crack(r, 500, r.Near(1300, .12), .009, 4, .012, .5), .0008, weight == 0 ? .2 : .55);
                if (weight > 0)
                {
                    var springs = new Wave(.5);
                    for (int i = 0; i < 5; i++)
                        Ring(springs, r.Range(.004, .09), .0004, Plate(r, 900, 3600, 5, .12, .4, .2));
                    w.Add(springs, .006, .05 + weight * .02);
                }
                break;
            case "madera":
                Ring(ring, 0, k * .7, Plate(r, 108 * r.Near(1, .06), 980, 12, .15 + weight * .04, .6, .42));
                w.Add(ring, 0, weight == 0 ? .6 : .85);
                // The plank knocking against its beam.
                var knock = new Wave(.2);
                Ring(knock, 0, .0011, Plate(r, 310, 1500, 6, .05, .5, .4));
                w.Add(knock, r.Range(.007, .016), .4);
                if (weight > 0 && r.Chance(.5))
                    w.Add(Creak(r, r.Range(.1, .18)), r.Range(.05, .1), .12);
                break;
            case "piedra":
                w.Add(Golpes.Crack(r, 600, r.Near(1700, .15), .0035, 3, .006, .8), 0, .5);
                Ring(ring, 0, .0007, Plate(r, 420, 2600, 7, .035, .3, .3));
                w.Add(ring, 0, .3);
                w.Add(Grit(r, .05 + weight * .05, 14 + weight * 16, 1400, 6500), .004, .16 + weight * .06);
                break;
            case "concreto":
                w.Add(Golpes.Crack(r, 420, r.Near(1150, .15), .005, 3, .008, .8), 0, .5);
                w.Add(Golpes.Meat(r, 170, 620, .016 + weight * .01), 0, .45);
                w.Add(Grit(r, .07 + weight * .05, 18 + weight * 18, 1800, 7500), .002, .16 + weight * .05);
                break;
            case "hule":
                w.Add(Golpes.Pop(r.Near(165, .08) * big, .5, .012, .03 + weight * .016, 1.7), 0, .5);
                w.Add(Golpes.Meat(r, 140, 520, .02 + weight * .01), 0, .4);
                if (weight > 0 || r.Chance(.4))
                    w.Add(Squeak(r, r.Range(.03, .06)), r.Range(.006, .03), .07);
                break;
            case "metal":
                Ring(ring, 0, k * .4, Plate(r, 150 * r.Near(1, .05), 4200, 16, .5 + weight * .12, .45, .35));
                w.Add(ring, 0, weight == 0 ? .4 : .6);
                w.Add(Golpes.Crack(r, 900, r.Near(2600, .1), .003, 2, .004), 0, .35);
                break;
        }
        double[] tone = floor switch
        {
            "lona" => new[] { -5.0, 0, -1, -4, -5, -8, -13, -20 },
            "madera" => new[] { -15.0, -4, 0, -1, -3, -8, -14, -21 },
            "piedra" => new[] { -15.0, -4, -1, -2, -1, -2, -7, -13 },
            "concreto" => new[] { -13.0, -2, 0, -2, -3, -5, -9, -15 },
            "hule" => new[] { -11.0, -1, 0, -3, -7, -10, -15, -22 },
            _ => new[] { -15.0, -5, -1, 0, -1, -3, -7, -14 }
        };
        return w.Filter(Biquad.High(54)).Normalize(-3).Saturate(1.2 + weight * .15, .05).Tone(tone, .18).Filter(Biquad.High(56, .9))
            .Level(weight switch { 0 => -22, 1 => -15, _ => -10 }, -1).Trim(-58, .03);
    }

    // Wood or rope under strain: a row of tiny slips that speeds up and dies.
    public static Wave Creak(Rng r, double length)
    {
        var w = new Wave(length + .05);
        double at = 0, rate = r.Range(70, 120);
        Biquad a = Biquad.Band(r.Near(520, .2), 6), b = Biquad.Band(r.Near(1280, .2), 7), c = Biquad.Band(r.Near(2300, .2), 6);
        var pulses = new double[w.Length];
        while (at < length)
        {
            pulses[Dsp.N(at)] = r.Range(.5, 1) * Math.Sin(Math.PI * at / length);
            at += 1 / (rate * (1 + .5 * Math.Sin(at / length * 3)) * r.Range(.9, 1.1));
        }
        for (int i = 0; i < w.Length; i++)
            w.L[i] = (float)((a.Run(pulses[i]) + b.Run(pulses[i]) * .8 + c.Run(pulses[i]) * .45) * 12);
        return w;
    }

    // Ring ropes stretching and snapping back, with their turnbuckles.
    public static Wave Ropes(Rng r)
    {
        var w = new Wave(.5);
        double phase = 0, hz = r.Near(118, .08);
        var sat = new Saturator(2.4, .25);
        for (int i = 0; i < w.Length; i++)
        {
            double t = (double)i / Dsp.Rate;
            phase += 2 * Math.PI * hz * (1 + .5 * Math.Exp(-t / .05) + .06 * Math.Sin(2 * Math.PI * 17 * t)) / Dsp.Rate;
            w.L[i] = (float)(sat.Run((Math.Sin(phase) + .5 * Math.Sin(2.01 * phase)) * Math.Exp(-t / .07) * Dsp.Smooth(t / .01)) * .6);
        }
        w.Add(Golpes.Cloth(r, .03, .8), 0, .4).Add(Creak(r, .16), .01, .3);
        var links = new Wave(.4);
        for (int i = 0; i < 5; i++)
            Ring(links, r.Range(.02, .16), .0003, Plate(r, 1300, 6000, 6, .1, .3, .2));
        return w.Add(links, 0, .14).Filter(Biquad.High(70)).Level(-15, -2).Trim(-56, .03);
    }

    // A rubber sole.
    public static Wave Squeak(Rng r, double length)
    {
        var w = new Wave(length + .01);
        double phase = 0, hz = r.Range(1500, 2300), slide = r.Range(-.25, .3);
        var wander = new Drift(r, 60);
        for (int i = 0; i < Dsp.N(length); i++)
        {
            double u = (double)i / Dsp.N(length);
            phase += 2 * Math.PI * hz * (1 + slide * u + .03 * wander.Next()) / Dsp.Rate;
            w.L[i] = (float)((Math.Sin(phase) + .4 * Math.Sin(2 * phase) + .25 * Math.Sin(3 * phase)) * Math.Pow(Math.Sin(Math.PI * u), .7) * .5);
        }
        return w;
    }

    public static readonly string[] Props = { "caja", "barro", "silla", "podio", "bocina", "hielera", "tambo", "roca", "bloque" };

    // An object knocking against something. force 0: a nudge; 1: a real crash.
    public static Wave Prop(Rng r, string prop, int force)
    {
        var w = new Wave(.1);
        var ring = new Wave(1.6);
        double hit = force == 0 ? 1 : .75;
        switch (prop)
        {
            case "caja":
                // A slatted crate: hollow box, loose boards and nails.
                Ring(ring, 0, .0016 * hit, Plate(r, 138 * r.Near(1, .05), 1500, 13, .17, .6, .4));
                for (int i = 0; i < 2 + force * 3; i++)
                    Ring(ring, r.Range(.006, .03 + force * .05), .0009, Plate(r, r.Range(330, 620), 2400, 5, .06, .5, .5));
                w.Add(ring, 0, .8);
                w.Add(Golpes.Crack(r, 700, r.Near(1700, .15), .003, 2 + force * 2, .008), 0, .4 + force * .25);
                if (force == 1)
                    w.Add(Golpes.Crunch(r, .06, 12, 900, 4200), .002, .4);
                break;
            case "barro":
                // A clay jug: ceramic ring over the air inside it.
                Ring(ring, 0, .0005, (r.Near(412, .05), .2, 1), (r.Near(1090, .05), .3, .9), (r.Near(1870, .05), .24, .7), (r.Near(2760, .05), .18, .5),
                    (r.Near(3990, .05), .12, .36), (r.Near(5300, .06), .08, .2), (r.Near(188, .05), .12, .9));
                w.Add(ring, 0, .7);
                w.Add(Golpes.Crack(r, 1500, r.Near(3300, .1), .0016, 2 + force, .003), 0, .4);
                break;
            case "silla":
                // A folding chair: thin steel tubes, a rattling seat.
                for (int i = 0; i < 2 + force * 3; i++)
                    Ring(ring, i == 0 ? 0 : r.Range(.012, .06 + force * .09), .0004, Plate(r, r.Range(380, 620), 5800, 11, i == 0 ? .5 : .22, .35, .25));
                w.Add(ring, 0, .62);
                w.Add(Golpes.Crack(r, 1300, 3000, .002, 3, .006), 0, .42);
                break;
            case "podio":
                Ring(ring, 0, .002 * hit, Plate(r, 92 * r.Near(1, .05), 900, 12, .2, .65, .4));
                w.Add(ring, 0, .9);
                w.Add(Golpes.Crack(r, 500, 1300, .004, 3, .008), 0, .45);
                break;
            case "bocina":
                // A stage monitor: a heavy cabinet with its speaker cone and grille.
                Ring(ring, 0, .0018 * hit, Plate(r, 84 * r.Near(1, .05), 620, 9, .16, .7, .3));
                var grille = new Wave(.4);
                for (int i = 0; i < 4; i++)
                    Ring(grille, r.Range(.002, .07), .0004, Plate(r, 1500, 5200, 6, .06, .3, .2));
                w.Add(ring, 0, .9).Add(grille, .001, .16);
                w.Add(Golpes.Crack(r, 500, 1500, .004, 2, .006), 0, .4);
                break;
            case "hielera":
                // A cooler full of ice and bottles.
                w.Add(Golpes.Meat(r, 210, 900, .016), 0, .6);
                Ring(ring, 0, .0016, Plate(r, 170, 800, 7, .08, .6, .4));
                w.Add(ring, 0, .5);
                var ice = new Wave(.6);
                for (int i = 0; i < 6 + force * 7; i++)
                    Ring(ice, r.Range(.003, .1 + force * .12), .00025, Plate(r, r.Range(1700, 3400), 8000, 4, .07, .3, .2));
                w.Add(ice, 0, .2);
                break;
            case "tambo":
                // A plastic drum, half full.
                Ring(ring, 0, .0022 * hit, (r.Near(96, .04), .3, 1), (r.Near(143, .04), .24, .7), (r.Near(214, .05), .16, .55), (r.Near(330, .05), .11, .4),
                    (r.Near(505, .05), .07, .3), (r.Near(760, .05), .05, .2));
                w.Add(ring, 0, .95);
                w.Add(Golpes.Crack(r, 400, 1100, .004, 2 + force, .007), 0, .42);
                if (force == 1)
                    w.Add(Slosh(r, .4), .03, .25);
                break;
            case "roca":
                w.Add(Golpes.Crack(r, 500, r.Near(1500, .1), .003, 4, .01, .8), 0, .6);
                Ring(ring, 0, .0006, Plate(r, 520, 3800, 9, .05, .3, .25));
                w.Add(ring, 0, .5);
                w.Add(Golpes.Thud(r, 70, 240, 7, .03, 1.8), 0, .5 + force * .3);
                w.Add(Grit(r, .16 + force * .12, 40 + force * 40, 900, 5200), .006, .26);
                break;
            default:
                // The practice block: dense foam.
                w.Add(Golpes.Pop(r.Near(150, .08), .5, .012, .03, 1.7), 0, .6);
                w.Add(Golpes.Meat(r, 150, 600, .02), 0, .5);
                break;
        }
        w.Add(Golpes.Thud(r, 80, 260, 6, .016 + force * .012, 1.6), 0, .2 + force * .25);
        return w.Filter(Biquad.High(45)).Normalize(-3).Saturate(1.2 + force * .25, .05).Level(force == 0 ? -17 : -10, -1).Trim(-58, .03);
    }

    // Water moving inside a container.
    public static Wave Slosh(Rng r, double length)
    {
        var w = new Wave(length);
        var f = new Svf();
        var move = new Drift(r, 9);
        for (int i = 0; i < w.Length; i++)
        {
            double u = (double)i / w.Length;
            f.Run(r.Signed(), 480 + 330 * move.Next(), 2.5);
            w.L[i] = (float)(f.Band * Math.Sin(Math.PI * u) * (1 - u) * 1.4);
        }
        return w.Add(Bubbles(r, length, 14, 420, 1500), 0, .6);
    }

    // Bubbles: each rises in pitch as it closes.
    public static Wave Bubbles(Rng r, double length, int count, double low, double high)
    {
        var w = new Wave(length + .08);
        for (int b = 0; b < count; b++)
        {
            double hz = low * Math.Pow(high / low, r.Unit()), decay = 5.5 / hz * r.Range(1, 2.6), rise = r.Range(.1, .7), phase = 0, gain = r.Range(.2, 1) * Math.Pow(low / hz, .4);
            int start = Dsp.N(length * r.Unit()), n = Dsp.N(decay * 7);
            for (int i = 0; i < n && start + i < w.Length; i++)
            {
                double t = (double)i / Dsp.Rate;
                phase += 2 * Math.PI * hz * (1 + rise * t / (decay * 4)) / Dsp.Rate;
                w.L[start + i] += (float)(Math.Sin(phase) * Math.Exp(-t / decay) * Math.Min(1, t / .0008) * gain * .5);
            }
        }
        return w;
    }
}
