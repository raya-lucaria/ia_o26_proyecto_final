namespace Sonido;

// Plucked strings: an extended Karplus-Strong string with pick position, dynamics, stiffness and a wooden body.
static class Cuerdas
{
    public sealed record String(double Bright, double T60, double Pick, double Attack, double Stiff, (double hz, double q, double db)[] Body, double Low, double High, double PickNoise = .05);

    private static readonly (double, double, double)[] GuitarBody = { (104, 4, 5), (198, 4, 4), (292, 3, 2), (410, 3, 2), (620, 2, 1.5), (1150, 1.2, -2), (2600, 1, 1.5) };
    private static readonly (double, double, double)[] SmallBody = { (185, 4, 3), (310, 4, 5), (470, 3, 4), (760, 2.5, 3), (1400, 1.2, 2), (2900, 1, 2.5) };
    private static readonly (double, double, double)[] BigBody = { (72, 3, 5), (118, 3, 5), (190, 3, 3), (270, 2.5, 2), (500, 1.5, -1), (1500, 1, -2) };
    private static readonly (double, double, double)[] HarpBody = { (150, 3, 3), (260, 3, 3), (440, 2.5, 2.5), (900, 1.5, 1), (2300, 1, 2) };
    private static readonly (double, double, double)[] Solid = { (900, .8, 1.5), (3200, 1.1, 4) };

    public static readonly String Guitar = new(5200, 3.2, .18, .0012, .00002, GuitarBody, 75, 11000);
    // Short, bright and dry: strummed five strings at a time.
    public static readonly String Vihuela = new(7200, 1.3, .12, .0008, .00001, SmallBody, 150, 12500, .08);
    public static readonly String Jarana = new(7800, 1.0, .1, .0007, .00001, SmallBody, 180, 13000, .1);
    // Plucked in octaves; the bass of a mariachi.
    public static readonly String Guitarron = new(1700, 1.5, .28, .0025, 0, BigBody, 35, 5200, .04);
    public static readonly String Harp = new(5600, 3.6, .33, .0014, .00001, HarpBody, 60, 12000, .02);
    public static readonly String Requinto = new(6400, 1.7, .08, .0006, .00001, SmallBody, 120, 12500, .12);
    // Twelve steel strings of northern Mexico.
    public static readonly String BajoSexto = new(8200, 3.0, .13, .0007, .00004, GuitarBody, 60, 13500, .08);
    public static readonly String Electric = new(7600, 4.2, .11, .0006, .00003, Solid, 70, 12000, .05);
    public static readonly String Bass = new(1500, 2.6, .22, .0018, .00002, new[] { (90.0, 1.2, 2.5), (700, 1, 1.5) }, 30, 4800, .05);

    // velocity 0 to 1; `hold` is when the string is damped.
    public static Wave Pluck(Rng r, String s, double midi, double hold, double velocity = .8, double damp = .05)
    {
        double hz = Dsp.Hz(midi), seconds = Math.Min(hold + damp * 4, s.T60 * 1.6);
        var w = new Wave(seconds + .01);
        double bright = s.Bright * (.45 + .75 * velocity) * Math.Pow(2, (midi - 60) / 48);
        // Losses per trip around the string: the loop filter darkens the tone, the gain sets how long it rings.
        double cut = Math.Min(19000, bright * 2.1), p = Math.Exp(-2 * Math.PI * cut / Dsp.Rate), period = Dsp.Rate / hz;
        double w0 = 2 * Math.PI * hz / Dsp.Rate, filterGain = (1 - p) / Math.Sqrt(1 - 2 * p * Math.Cos(w0) + p * p);
        double filterDelay = Math.Atan2(p * Math.Sin(w0), 1 - p * Math.Cos(w0)) / w0;
        double t60 = s.T60 * Math.Pow(2, (55 - midi) / 26);
        double loop = Math.Min(.99995, Math.Pow(10, -3 / (hz * t60)) / filterGain);
        double delay = period - filterDelay;
        int n = (int)(delay - .4);
        double frac = delay - n, ap = (1 - frac) / (1 + frac);
        var line = new double[n];
        // The pluck: noise softened by the finger or pick, with the notches of the plucking point.
        var pluck = new double[n];
        double soft = Math.Exp(-2 * Math.PI * bright / Dsp.Rate), z = 0;
        for (int i = 0; i < n; i++)
        {
            double u = (double)i / n;
            // Part triangle (the string pulled aside), part noise (the surface of the finger or pick).
            double shape = u < s.Pick ? u / s.Pick : (1 - u) / (1 - s.Pick);
            z += (1 - soft) * ((shape - .5) * .9 + r.Signed() * .55 - z);
            pluck[i] = z;
        }
        double mean = pluck.Average();
        int notch = Math.Max(1, (int)(n * s.Pick));
        for (int i = 0; i < n; i++)
            line[i] = (pluck[i] - mean) - .55 * (pluck[(i + n - notch) % n] - mean);
        double lp = 0, ax = 0, ay = 0, release = Math.Exp(-1 / (damp * Dsp.Rate));
        int k = 0, off = Dsp.N(hold);
        double gain = 1;
        for (int i = 0; i < w.Length; i++)
        {
            double x = line[k];
            lp = (1 - p) * x + p * lp;
            double y = ap * lp + ax - ap * ay;
            ax = lp;
            ay = y;
            line[k] = y * loop;
            k = k + 1 == n ? 0 : k + 1;
            if (i >= off)
                gain *= release;
            w.L[i] = (float)(x * gain);
        }
        // The click of the pick and the wood answering it.
        var click = Golpes.Crack(r, 900, 2600, .0012, 1, .001);
        w.Add(click.Gain(velocity), 0, s.PickNoise);
        foreach (var (f, q, db) in s.Body)
            w.Filter(Biquad.Peak(f, q, db));
        w.Filter(Biquad.High(s.Low), Biquad.Low(s.High));
        return w.FadeIn(.0004).FadeOut(.008).Gain(.5 * (.35 + .65 * velocity));
    }

    // A chord dragged across the strings; `down` starts from the lowest. Notes in MIDI, low to high.
    public static Wave Strum(Rng r, String s, double[] notes, double hold, double velocity, bool down = true, double spread = .011, double damp = .03)
    {
        var w = new Wave(hold + .3);
        for (int i = 0; i < notes.Length; i++)
        {
            int order = down ? i : notes.Length - 1 - i;
            double at = i * spread / Math.Max(1, notes.Length - 1) * notes.Length / 4 * r.Range(.85, 1.15);
            w.Add(Pluck(r, s, notes[order] + r.Signed() * .04, Math.Max(.02, hold - at), velocity * r.Range(.8, 1), damp), at, down ? 1 : .86 - i * .05);
        }
        return w;
    }

    // Damped strum: mostly percussion.
    public static Wave Chop(Rng r, String s, double[] notes, double velocity) => Strum(r, s, notes, .022, velocity, true, .006, .012);
}
