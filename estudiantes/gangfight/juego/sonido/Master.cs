namespace Sonido;

// Loudness, limiting, compression and convolution.
static class Master
{
    // BS.1770 weighting: how loud something sounds, not how tall its waveform is.
    private static Biquad[] KWeight() => new[]
    {
        Biquad.Raw(1.53512485958697, -2.69169618940638, 1.19839281085285, -1.69065929318241, .73248077421585),
        Biquad.Raw(1, -2, 1, -1.99004745483398, .99007225036621)
    };

    // Loudest stretch of `window` seconds, in LUFS.
    public static double Loudest(Wave wave, double window = .1)
    {
        int n = Math.Max(1, Math.Min(wave.Length, Dsp.N(window)));
        var power = new double[wave.Length];
        foreach (float[] channel in wave.Channels)
        {
            Biquad[] k = KWeight();
            for (int i = 0; i < channel.Length; i++)
            {
                double v = k[1].Run(k[0].Run(channel[i]));
                power[i] += v * v;
            }
        }
        double sum = 0, best = 0;
        for (int i = 0; i < power.Length; i++)
        {
            sum += power[i];
            if (i >= n)
                sum -= power[i - n];
            best = Math.Max(best, sum);
        }
        // A mono sound plays on both speakers.
        return -.691 + 10 * Math.Log10(Math.Max(best / n * (wave.Stereo ? 1 : 2), 1e-12));
    }

    public static double Integrated(Wave wave)
    {
        int block = Dsp.N(.4), hop = Dsp.N(.1);
        var power = new double[wave.Length];
        foreach (float[] channel in wave.Channels)
        {
            Biquad[] k = KWeight();
            for (int i = 0; i < channel.Length; i++)
            {
                double v = k[1].Run(k[0].Run(channel[i]));
                power[i] += v * v * (wave.Stereo ? 1 : 2);
            }
        }
        var blocks = new List<double>();
        for (int s = 0; s + block <= wave.Length; s += hop)
        {
            double sum = 0;
            for (int i = s; i < s + block; i++)
                sum += power[i];
            blocks.Add(sum / block);
        }
        if (blocks.Count == 0)
            return Loudest(wave, wave.Seconds);
        double Level(double p) => -.691 + 10 * Math.Log10(Math.Max(p, 1e-12));
        var gated = blocks.Where(p => Level(p) > -70).ToList();
        if (gated.Count == 0)
            return -70;
        double relative = Level(gated.Average()) - 10;
        gated = gated.Where(p => Level(p) > relative).ToList();
        return gated.Count == 0 ? -70 : Level(gated.Average());
    }

    // Brings the loudest 100 ms to `lufs` and holds every peak under `ceiling` dBFS.
    public static Wave Level(this Wave wave, double lufs, double ceiling = -1, double window = .1)
    {
        for (int pass = 0; pass < 3; pass++)
        {
            wave.Gain(Dsp.Db(lufs - Loudest(wave, window)));
            wave.Limit(ceiling);
        }
        return wave;
    }

    // Look-ahead limiter: the gain is already down when the peak arrives.
    public static Wave Limit(this Wave wave, double ceiling = -1, double lookahead = .0015, double release = .06)
    {
        double top = Dsp.Db(ceiling);
        if (wave.Peak() <= top)
            return wave;
        int n = wave.Length, ahead = Math.Max(1, Dsp.N(lookahead));
        var need = new double[n];
        for (int i = 0; i < n; i++)
        {
            double peak = 0;
            foreach (float[] c in wave.Channels)
                peak = Math.Max(peak, Math.Abs(c[i]));
            need[i] = peak > top ? top / peak : 1;
        }
        // Lowest gain needed over the next `ahead` samples, then a slow release and a short smoothing window.
        var held = new double[n];
        var queue = new LinkedList<int>();
        for (int i = n - 1; i >= 0; i--)
        {
            while (queue.Count > 0 && need[queue.Last.Value] >= need[i])
                queue.RemoveLast();
            queue.AddLast(i);
            while (queue.First.Value > i + ahead)
                queue.RemoveFirst();
            held[i] = need[queue.First.Value];
        }
        double back = 1 - Math.Exp(-1 / (release * Dsp.Rate)), gain = 1;
        for (int i = 0; i < n; i++)
            held[i] = gain = held[i] < gain ? held[i] : gain + (held[i] - gain) * back;
        double sum = 0;
        for (int i = 0; i < n; i++)
        {
            sum += held[i];
            if (i >= ahead)
                sum -= held[i - ahead];
            double g = sum / Math.Min(i + 1, ahead);
            foreach (float[] c in wave.Channels)
                c[i] = (float)Math.Clamp(c[i] * g, -top, top);
        }
        return wave;
    }

    // Feed-forward compressor with a soft knee; both channels move together.
    public static Wave Compress(this Wave wave, double threshold, double ratio, double attack = .01, double release = .12, double makeup = 0, double knee = 6)
    {
        double up = 1 - Math.Exp(-1 / (attack * Dsp.Rate)), down = 1 - Math.Exp(-1 / (release * Dsp.Rate));
        double env = -90, gain = Dsp.Db(makeup);
        for (int i = 0; i < wave.Length; i++)
        {
            double peak = 0;
            foreach (float[] c in wave.Channels)
                peak = Math.Max(peak, Math.Abs(c[i]));
            double level = Dsp.ToDb(peak);
            env += (level - env) * (level > env ? up : down);
            double over = env - threshold;
            double cut = over <= -knee / 2 ? 0 : over >= knee / 2 ? over * (1 - 1 / ratio)
                : (over + knee / 2) * (over + knee / 2) / (2 * knee) * (1 - 1 / ratio);
            double g = Dsp.Db(-cut) * gain;
            foreach (float[] c in wave.Channels)
                c[i] = (float)(c[i] * g);
        }
        return wave;
    }

    // ---------- Tone ----------
    private static readonly double[] Octaves = { 63, 125, 250, 500, 1000, 2000, 4000, 8000 };

    // Energy per octave over the first `seconds`, in dB.
    public static double[] Bands(Wave wave, double seconds)
    {
        int total = Math.Min(wave.Length, Dsp.N(seconds)), n = 8192;
        while (n < total && n < 32768)
            n <<= 1;
        var energy = new double[Octaves.Length];
        var re = new double[n];
        var im = new double[n];
        // Long pieces are sampled every other window.
        for (int start = 0; start < total; start += n * 2)
        {
            Array.Clear(re);
            Array.Clear(im);
            for (int i = 0; i < n && start + i < total; i++)
                re[i] = wave.Stereo ? (wave.L[start + i] + wave.R[start + i]) * .5 : wave.L[start + i];
            if (total > n)
                for (int i = 0; i < n; i++)
                    re[i] *= .5 - .5 * Math.Cos(2 * Math.PI * i / n);
            Fft(re, im, false);
            for (int i = 1; i < n / 2; i++)
            {
                int band = (int)Math.Round(Math.Log2((double)i * Dsp.Rate / n / 63));
                if (band >= 0 && band < energy.Length)
                    energy[band] += re[i] * re[i] + im[i] * im[i];
            }
        }
        return energy.Select(e => 10 * Math.Log10(e + 1e-12)).ToArray();
    }

    // Broad corrections until the octaves balance like `target` (dB, from 63 Hz to 8 kHz), so every variant of a sound
    // keeps its own detail but the same weight and brightness.
    public static Wave Tone(this Wave wave, double[] target, double seconds = .15, double limit = 9)
    {
        var total = new double[Octaves.Length];
        for (int pass = 0; pass < 4; pass++)
        {
            double[] now = Bands(wave, seconds);
            double level = now.Zip(target, (a, b) => a - b).Skip(1).Take(6).Average();
            var filters = new List<Biquad>();
            for (int i = 0; i < Octaves.Length; i++)
            {
                double step = Math.Clamp(Math.Clamp((target[i] + level - now[i]) * .6 + total[i], -limit * 1.4, limit) - total[i], -8, 8);
                total[i] += step;
                filters.Add(i == Octaves.Length - 1 ? Biquad.HighShelf(6000, step) : i == 0 ? Biquad.LowShelf(80, step) : Biquad.Peak(Octaves[i], 1.1, step));
            }
            wave.Filter(filters.ToArray());
        }
        return wave;
    }

    // ---------- Convolution ----------
    private static readonly System.Collections.Concurrent.ConcurrentDictionary<int, (double[] cos, double[] sin)> Twiddles = new();

    private static void Fft(double[] re, double[] im, bool inverse)
    {
        int n = re.Length;
        for (int i = 1, j = 0; i < n; i++)
        {
            int bit = n >> 1;
            for (; (j & bit) != 0; bit >>= 1)
                j ^= bit;
            j ^= bit;
            if (i < j)
            {
                (re[i], re[j]) = (re[j], re[i]);
                (im[i], im[j]) = (im[j], im[i]);
            }
        }
        var (cos, sin) = Twiddles.GetOrAdd(n, size =>
        {
            var c = new double[size / 2];
            var d = new double[size / 2];
            for (int k = 0; k < size / 2; k++)
                (d[k], c[k]) = Math.SinCos(2 * Math.PI * k / size);
            return (c, d);
        });
        double sign = inverse ? -1 : 1;
        for (int len = 2; len <= n; len <<= 1)
        {
            int half = len / 2, step = n / len;
            for (int i = 0; i < n; i += len)
                for (int k = 0, t = 0; k < half; k++, t += step)
                {
                    int a = i + k, b = a + half;
                    double wc = cos[t], ws = sin[t] * sign, x = re[b] * wc + im[b] * ws, y = im[b] * wc - re[b] * ws;
                    re[b] = re[a] - x;
                    im[b] = im[a] - y;
                    re[a] += x;
                    im[a] += y;
                }
        }
        if (inverse)
            for (int i = 0; i < n; i++)
            {
                re[i] /= n;
                im[i] /= n;
            }
    }

    private static float[] Convolve(float[] a, float[] b)
    {
        // Blocks a few times as long as the response, added where they overlap.
        int n = 4096;
        while (n < b.Length * 4 && n < a.Length + b.Length)
            n <<= 1;
        int block = n - b.Length + 1;
        while (block < b.Length / 2)
        {
            n <<= 1;
            block = n - b.Length + 1;
        }
        double[] hr = new double[n], hi = new double[n], re = new double[n], im = new double[n];
        for (int i = 0; i < b.Length; i++)
            hr[i] = b[i];
        Fft(hr, hi, false);
        var result = new float[a.Length + b.Length - 1];
        for (int start = 0; start < a.Length; start += block * 2)
        {
            // Two blocks at once, one in each half of the complex signal.
            Array.Clear(re);
            Array.Clear(im);
            for (int i = 0; i < block && start + i < a.Length; i++)
                re[i] = a[start + i];
            for (int i = 0; i < block && start + block + i < a.Length; i++)
                im[i] = a[start + block + i];
            Fft(re, im, false);
            for (int i = 0; i < n; i++)
                (re[i], im[i]) = (re[i] * hr[i] - im[i] * hi[i], re[i] * hi[i] + im[i] * hr[i]);
            Fft(re, im, true);
            for (int i = 0; i < n; i++)
            {
                if (start + i < result.Length)
                    result[start + i] += (float)re[i];
                if (start + block + i < result.Length)
                    result[start + block + i] += (float)im[i];
            }
        }
        return result;
    }

    // The sound as heard through a place (or a box, or a horn): only the wet part.
    public static Wave Through(this Wave dry, Wave space)
    {
        bool stereo = dry.Stereo || space.Stereo;
        var wet = new Wave(1, stereo) { L = Convolve(dry.L, space.L) };
        if (stereo)
            wet.R = Convolve(dry.R ?? dry.L, space.R ?? space.L);
        return wet;
    }
}
