namespace Sonido;

// Shared signal tools. Everything is deterministic: the same seed always bakes the same file.
static class Dsp
{
    public const int Rate = 48000;

    public static int N(double seconds) => (int)Math.Round(seconds * Rate);
    public static double Db(double db) => Math.Pow(10, db / 20);
    public static double ToDb(double gain) => 20 * Math.Log10(Math.Max(gain, 1e-9));
    public static double Hz(double midi) => 440 * Math.Pow(2, (midi - 69) / 12);
    public static double Semis(double n) => Math.Pow(2, n / 12);
    public static double Clamp01(double x) => Math.Clamp(x, 0, 1);
    public static double Lerp(double a, double b, double t) => a + (b - a) * t;
    public static double Smooth(double x)
    {
        x = Clamp01(x);
        return x * x * (3 - 2 * x);
    }
    // Decay constant of something that falls 60 dB in `seconds`.
    public static double Tau(double seconds) => seconds / 6.9078;
    public static double Decay(double t, double tau) => t < 0 ? 0 : Math.Exp(-t / tau);

    private const int SineSize = 1 << 14;
    private static readonly double[] Sine = Enumerable.Range(0, SineSize + 1).Select(i => Math.Sin(2 * Math.PI * i / SineSize)).ToArray();

    // Sine of a phase counted in whole turns, from a table: instruments add up dozens of harmonics per sample.
    public static double Turn(double turns)
    {
        double x = (turns - Math.Floor(turns)) * SineSize;
        int i = (int)x;
        return Sine[i] + (Sine[i + 1] - Sine[i]) * (x - i);
    }
}

sealed class Rng
{
    private ulong state;

    public Rng(int seed)
    {
        state = unchecked((ulong)(uint)seed * 0x9E3779B97F4A7C15UL + 0xD1B54A32D192ED03UL);
        for (int i = 0; i < 4; i++)
            Bits();
    }

    public static Rng Named(string name, int variant = 0)
    {
        uint hash = 2166136261;
        foreach (char c in name)
            hash = unchecked((hash ^ c) * 16777619);
        return new Rng(unchecked((int)hash + variant * 7919));
    }

    private ulong Bits()
    {
        unchecked
        {
            state += 0x9E3779B97F4A7C15UL;
            ulong z = state;
            z = (z ^ z >> 30) * 0xBF58476D1CE4E5B9UL;
            z = (z ^ z >> 27) * 0x94D049BB133111EBUL;
            return z ^ z >> 31;
        }
    }

    public double Unit() => (Bits() >> 11) * (1.0 / (1UL << 53));
    public double Signed() => Unit() * 2 - 1;
    public double Range(double a, double b) => a + (b - a) * Unit();
    public int Int(int below) => (int)(Unit() * below);
    public bool Chance(double p) => Unit() < p;
    // `value`, off by up to `spread` (a proportion).
    public double Near(double value, double spread) => value * (1 + Signed() * spread);
    public T Pick<T>(params T[] items) => items[Int(items.Length)];
    public double Gauss()
    {
        double u = Math.Max(Unit(), 1e-12), v = Unit();
        return Math.Sqrt(-2 * Math.Log(u)) * Math.Cos(2 * Math.PI * v);
    }
}

// Second-order filter (RBJ cookbook), transposed direct form II.
struct Biquad
{
    private double b0, b1, b2, a1, a2, z1, z2;

    public double Run(double x)
    {
        double y = b0 * x + z1;
        z1 = b1 * x - a1 * y + z2;
        z2 = b2 * x - a2 * y;
        return y;
    }

    private static Biquad Make(double b0, double b1, double b2, double a0, double a1, double a2) =>
        new() { b0 = b0 / a0, b1 = b1 / a0, b2 = b2 / a0, a1 = a1 / a0, a2 = a2 / a0 };

    private static (double cos, double alpha) Corner(double hz, double q)
    {
        double w = 2 * Math.PI * Math.Clamp(hz, 5, Dsp.Rate * .49) / Dsp.Rate;
        return (Math.Cos(w), Math.Sin(w) / (2 * q));
    }

    public static Biquad Low(double hz, double q = .7071)
    {
        var (c, a) = Corner(hz, q);
        return Make((1 - c) / 2, 1 - c, (1 - c) / 2, 1 + a, -2 * c, 1 - a);
    }

    public static Biquad High(double hz, double q = .7071)
    {
        var (c, a) = Corner(hz, q);
        return Make((1 + c) / 2, -(1 + c), (1 + c) / 2, 1 + a, -2 * c, 1 - a);
    }

    // Constant 0 dB at the peak.
    public static Biquad Band(double hz, double q)
    {
        var (c, a) = Corner(hz, q);
        return Make(a, 0, -a, 1 + a, -2 * c, 1 - a);
    }

    public static Biquad Peak(double hz, double q, double db)
    {
        var (c, a) = Corner(hz, q);
        double g = Math.Pow(10, db / 40);
        return Make(1 + a * g, -2 * c, 1 - a * g, 1 + a / g, -2 * c, 1 - a / g);
    }

    public static Biquad LowShelf(double hz, double db, double q = .7071)
    {
        var (c, a) = Corner(hz, q);
        double g = Math.Pow(10, db / 40), s = 2 * Math.Sqrt(g) * a;
        return Make(g * (g + 1 - (g - 1) * c + s), 2 * g * (g - 1 - (g + 1) * c), g * (g + 1 - (g - 1) * c - s),
            g + 1 + (g - 1) * c + s, -2 * (g - 1 + (g + 1) * c), g + 1 + (g - 1) * c - s);
    }

    public static Biquad HighShelf(double hz, double db, double q = .7071)
    {
        var (c, a) = Corner(hz, q);
        double g = Math.Pow(10, db / 40), s = 2 * Math.Sqrt(g) * a;
        return Make(g * (g + 1 + (g - 1) * c + s), -2 * g * (g - 1 + (g + 1) * c), g * (g + 1 + (g - 1) * c - s),
            g + 1 - (g - 1) * c + s, 2 * (g - 1 - (g + 1) * c), g + 1 - (g - 1) * c - s);
    }

    public static Biquad Raw(double b0, double b1, double b2, double a1, double a2) =>
        new() { b0 = b0, b1 = b1, b2 = b2, a1 = a1, a2 = a2 };
}

// State-variable filter (zero-delay feedback) whose corner can move every sample.
struct Svf
{
    private double ic1, ic2;
    public double Low, Band, High;

    public void Run(double x, double hz, double q)
    {
        double g = Math.Tan(Math.PI * Math.Clamp(hz, 8, Dsp.Rate * .45) / Dsp.Rate), k = 1 / q;
        double a1 = 1 / (1 + g * (g + k)), a2 = g * a1, a3 = g * a2;
        double v3 = x - ic2, v1 = a1 * ic1 + a2 * v3, v2 = ic2 + a2 * ic1 + a3 * v3;
        ic1 = 2 * v1 - ic1;
        ic2 = 2 * v2 - ic2;
        Low = v2;
        Band = v1 * k;
        High = x - k * v1 - v2;
    }
}

struct OnePole
{
    private double z;
    private readonly double a;
    public OnePole(double hz)
    {
        a = 1 - Math.Exp(-2 * Math.PI * hz / Dsp.Rate);
        z = 0;
    }
    public double Low(double x) => z += a * (x - z);
    public double High(double x) => x - Low(x);
}

// Smooth saturation with first-order antiderivative anti-aliasing, so drive adds harmonics and not whistles.
struct Saturator
{
    private double x1, f1;
    private readonly double drive, bias, scale, offset;

    public Saturator(double drive, double bias = 0)
    {
        this.drive = drive;
        this.bias = bias;
        offset = Math.Tanh(bias);
        scale = 1 / Math.Tanh(Math.Max(drive, .01));
        x1 = bias;
        f1 = LogCosh(bias);
    }

    private static double LogCosh(double x)
    {
        double a = Math.Abs(x);
        return a + Math.Log(1 + Math.Exp(-2 * a)) - .69314718055994531;
    }

    public double Run(double input)
    {
        double x = input * drive + bias, f = LogCosh(x), d = x - x1;
        double y = Math.Abs(d) < 1e-5 ? Math.Tanh((x + x1) * .5) : (f - f1) / d;
        x1 = x;
        f1 = f;
        return (y - offset) * scale;
    }
}

// Slow random movement between -1 and 1, for wind, breathing, flutter and human timing.
sealed class Drift
{
    private readonly Rng rng;
    private readonly double step;
    private double phase, a, b;

    public Drift(Rng rng, double hz)
    {
        this.rng = rng;
        step = hz / Dsp.Rate;
        a = rng.Signed();
        b = rng.Signed();
    }

    public double Next()
    {
        phase += step;
        if (phase >= 1)
        {
            phase -= 1;
            a = b;
            b = rng.Signed();
        }
        double f = phase * phase * (3 - 2 * phase);
        return a + (b - a) * f;
    }
}

sealed class Pink
{
    private readonly Rng rng;
    private double p0, p1, p2, p3, p4, p5, p6;
    public Pink(Rng rng) => this.rng = rng;

    // Paul Kellet's filter; about unit peak.
    public double Next()
    {
        double w = rng.Signed();
        p0 = .99886 * p0 + w * .0555179;
        p1 = .99332 * p1 + w * .0750759;
        p2 = .96900 * p2 + w * .1538520;
        p3 = .86650 * p3 + w * .3104856;
        p4 = .55000 * p4 + w * .5329522;
        p5 = -.7616 * p5 - w * .0168980;
        double y = p0 + p1 + p2 + p3 + p4 + p5 + p6 + w * .5362;
        p6 = w * .115926;
        return y * .16;
    }
}
