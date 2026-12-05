using System.Text;

namespace Sonido;

// A sound being built: one channel, or two when R is set.
sealed class Wave
{
    public float[] L, R;

    public Wave(double seconds, bool stereo = false) : this(Dsp.N(seconds), stereo) { }

    public Wave(int samples, bool stereo = false)
    {
        L = new float[Math.Max(1, samples)];
        if (stereo)
            R = new float[L.Length];
    }

    public int Length => L.Length;
    public double Seconds => (double)L.Length / Dsp.Rate;
    public bool Stereo => R != null;
    public IEnumerable<float[]> Channels => R == null ? new[] { L } : new[] { L, R };

    public Wave Copy()
    {
        var copy = new Wave(1, Stereo) { L = (float[])L.Clone() };
        if (Stereo)
            copy.R = (float[])R.Clone();
        return copy;
    }

    public Wave ToStereo()
    {
        R ??= (float[])L.Clone();
        return this;
    }

    public Wave Resize(int samples)
    {
        Array.Resize(ref L, samples);
        if (R != null)
            Array.Resize(ref R, samples);
        return this;
    }

    // Mixes another sound in; pan -1 is left, 1 is right (constant power).
    public Wave Add(Wave other, double at = 0, double gain = 1, double pan = 0)
    {
        int start = Dsp.N(at);
        if (start + other.Length > Length)
            Resize(start + other.Length);
        if (R == null)
        {
            if (other.R != null)
                throw new InvalidOperationException("Un sonido estéreo no cabe en uno mono.");
            for (int i = Math.Max(0, -start); i < other.Length; i++)
                L[start + i] += (float)(other.L[i] * gain);
            return this;
        }
        double angle = (Math.Clamp(pan, -1, 1) + 1) * Math.PI / 4;
        double left, right;
        if (other.R == null)
        {
            left = Math.Cos(angle) * gain;
            right = Math.Sin(angle) * gain;
        }
        else
        {
            // A stereo sound is balanced, not folded.
            left = Math.Min(1, Math.Cos(angle) * 1.41421356) * gain;
            right = Math.Min(1, Math.Sin(angle) * 1.41421356) * gain;
        }
        float[] source = other.R ?? other.L;
        for (int i = Math.Max(0, -start); i < other.Length; i++)
        {
            L[start + i] += (float)(other.L[i] * left);
            R[start + i] += (float)(source[i] * right);
        }
        return this;
    }

    public Wave Map(Func<double, double> f)
    {
        foreach (float[] c in Channels)
            for (int i = 0; i < c.Length; i++)
                c[i] = (float)f(c[i]);
        return this;
    }

    public Wave Gain(double gain) => Map(x => x * gain);

    public Wave Shape(Func<double, double> envelope)
    {
        foreach (float[] c in Channels)
            for (int i = 0; i < c.Length; i++)
                c[i] = (float)(c[i] * envelope((double)i / Dsp.Rate));
        return this;
    }

    public Wave Filter(params Biquad[] filters)
    {
        foreach (float[] c in Channels)
            foreach (Biquad start in filters)
            {
                Biquad f = start;
                for (int i = 0; i < c.Length; i++)
                    c[i] = (float)f.Run(c[i]);
            }
        return this;
    }

    public Wave Saturate(double drive, double bias = 0)
    {
        foreach (float[] c in Channels)
        {
            var s = new Saturator(drive, bias);
            for (int i = 0; i < c.Length; i++)
                c[i] = (float)s.Run(c[i]);
        }
        return this;
    }

    public Wave FadeIn(double seconds)
    {
        int n = Math.Min(Length, Dsp.N(seconds));
        foreach (float[] c in Channels)
            for (int i = 0; i < n; i++)
                c[i] *= (float)Dsp.Smooth((double)i / n);
        return this;
    }

    public Wave FadeOut(double seconds)
    {
        int n = Math.Min(Length, Dsp.N(seconds));
        foreach (float[] c in Channels)
            for (int i = 0; i < n; i++)
                c[c.Length - 1 - i] *= (float)Dsp.Smooth((double)i / n);
        return this;
    }

    public double Peak()
    {
        double peak = 0;
        foreach (float[] c in Channels)
            foreach (float v in c)
                peak = Math.Max(peak, Math.Abs(v));
        return peak;
    }

    public Wave Normalize(double db)
    {
        double peak = Peak();
        return peak > 1e-9 ? Gain(Dsp.Db(db) / peak) : this;
    }

    // Cuts the silent tail below `db` (relative to full scale) and fades what is left.
    public Wave Trim(double db = -66, double fade = .02)
    {
        double limit = Dsp.Db(db);
        int end = Length - 1;
        while (end > 0 && Channels.All(c => Math.Abs(c[end]) < limit))
            end--;
        return Resize(Math.Min(Length, end + Dsp.N(fade))).FadeOut(fade);
    }

    public void Save(string path, bool floating = false)
    {
        Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(path)));
        int channels = Stereo ? 2 : 1, bytes = floating ? 4 : 2;
        using var file = new BinaryWriter(new FileStream(path, FileMode.Create), Encoding.ASCII);
        int size = Length * channels * bytes;
        file.Write("RIFF".ToCharArray());
        file.Write(36 + size);
        file.Write("WAVEfmt ".ToCharArray());
        file.Write(16);
        file.Write((short)(floating ? 3 : 1));
        file.Write((short)channels);
        file.Write(Dsp.Rate);
        file.Write(Dsp.Rate * channels * bytes);
        file.Write((short)(channels * bytes));
        file.Write((short)(bytes * 8));
        file.Write("data".ToCharArray());
        file.Write(size);
        var dither = new Rng(1);
        for (int i = 0; i < Length; i++)
            for (int ch = 0; ch < channels; ch++)
            {
                float v = ch == 0 ? L[i] : R[i];
                if (floating)
                    file.Write(v);
                else
                    file.Write((short)Math.Clamp(Math.Round(v * 32766 + dither.Unit() - dither.Unit()), -32768, 32767));
            }
    }
}
