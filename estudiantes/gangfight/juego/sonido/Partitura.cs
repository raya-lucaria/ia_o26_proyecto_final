namespace Sonido;

delegate Wave Instrument(Rng r, double midi, double length, double velocity);

static class Instruments
{
    // Plays each note from a few recorded takes instead of building it every time.
    public static Instrument Takes(this Instrument play, int takes = 3)
    {
        var memory = new System.Collections.Concurrent.ConcurrentDictionary<(int, int, int, int), Lazy<Wave>>();
        return (r, midi, length, velocity) =>
        {
            int take = r.Int(takes), m = (int)Math.Round(midi * 4), l = (int)Math.Round(length * 60), v = (int)Math.Round(velocity * 10);
            return memory.GetOrAdd((m, l, v, take), key => new Lazy<Wave>(() => play(new Rng(HashCode(key)), midi, length, velocity))).Value;
        };
    }

    private static int HashCode((int a, int b, int c, int d) k) => unchecked(((k.a * 31 + k.b) * 31 + k.c) * 31 + k.d * 7919);
}

// A written piece: notes go to buses, every bus is levelled by how loud it sounds, and the mix leaves room for the hits.
sealed class Partitura
{
    // The ring-out of the last bar. The game lays it over the start of the next pass, so loops have no seam.
    public const double Tail = 3;

    private sealed class Bus
    {
        public double Level, Pan, Room;
        public Func<Wave, Wave> Effects;
        public readonly List<(double beat, double gain, double pan, int seed, Func<Rng, Wave> make)> Notes = new();
    }

    public readonly double Beat, Beats;
    public double Loose = .005, Bar = 4;
    // The octave balance the mix is steered to (null keeps the instruments' own), how hard it is glued and driven.
    public double[] Octaves = Balance;
    public double Glue = 1.8, Drive = 1.15;
    // A hall of the piece's own instead of the shared one.
    public Wave Space;
    // Seconds at a beat, for pieces that breathe (rubato); null keeps a steady tempo.
    public Func<double, double> Clock;
    // A sustain pedal: beats a melody note written at `beat` and `length` beats long keeps sounding.
    public Func<double, double, double> Pedal;
    // Chords by beat, to warn about melody notes that grate against them.
    private readonly List<(double beat, string chord)> harmony = new();
    private readonly string name;
    private readonly Dictionary<string, Bus> buses = new();
    private readonly Rng rng;

    public Partitura(string name, double bpm, double beats)
    {
        this.name = name;
        Beat = 60 / bpm;
        Beats = beats;
        rng = Rng.Named(name);
    }

    // How long `beats` beats starting at `beat` last, in seconds.
    public double Seconds(double beat, double beats) => Clock != null ? Clock(beat + beats) - Clock(beat) : beats * Beat;

    // `level` is the bus loudness in LUFS; `room` how much of it goes to the hall.
    public void Add(string bus, double level, double pan = 0, double room = .15, Func<Wave, Wave> effects = null) =>
        buses[bus] = new Bus { Level = level, Pan = pan, Room = room, Effects = effects };

    // Writes down the harmony: chords separated by spaces, `each` beats long, and returns them with their places.
    public List<(double beat, string chord)> Chords(double from, double each, string chords)
    {
        var list = new List<(double, string)>();
        foreach (string chord in chords.Split(new[] { ' ', '|' }, StringSplitOptions.RemoveEmptyEntries))
        {
            list.Add((from, chord));
            harmony.Add((from, chord));
            from += each;
        }
        return list;
    }

    private void Check(string bus, double beat, double midi, double length)
    {
        if (length < .45 || harmony.Count == 0)
            return;
        string chord = harmony.Where(h => h.beat <= beat + 1e-6).OrderBy(h => h.beat).Select(h => h.chord).LastOrDefault();
        if (chord == null)
            return;
        var tones = Chord(chord, 48).Select(n => (int)n % 12).ToHashSet();
        int note = ((int)Math.Round(midi) % 12 + 12) % 12;
        bool fits = tones.Contains(note), rubs = tones.Contains((note + 1) % 12) || tones.Contains((note + 11) % 12);
        if (!fits && rubs && (beat % 1 < .01 || length > .9))
            Console.WriteLine($"  {name}: {bus} compás {Math.Floor(beat / 4) + 1:F0} tiempo {beat % 4 + 1:F2}: nota {note} contra {chord}");
    }

    public void Put(string bus, double beat, Func<Rng, Wave> make, double gain = 1, double pan = 0)
    {
        if (beat >= Beats - 1e-6)
            return;
        buses[bus].Notes.Add((beat, gain * rng.Range(.9, 1.05), pan, rng.Int(1 << 30), make));
    }

    // Steps of `grid` beats: x is a hit, o a soft one, X an accent; anything else is silence.
    public void Beatbox(string bus, double from, double to, string pattern, double grid, Func<Rng, double, Wave> hit, double gain = 1, double pan = 0)
    {
        pattern = pattern.Replace(" ", "").Replace("|", "");
        for (int i = 0; from + i * grid < to - 1e-6; i++)
        {
            char c = pattern[i % pattern.Length];
            double v = c switch { 'X' => 1, 'x' => .78, 'o' => .45, _ => 0 };
            if (v > 0)
                Put(bus, from + i * grid, r => hit(r, v), gain, pan);
        }
    }

    public static double Midi(string note)
    {
        int step = "c d ef g a b".IndexOf(note[0]), i = 1;
        if (note[1] == '#') { step++; i++; }
        else if (note[1] == 'b') { step--; i++; }
        return 12 * (int.Parse(note.AsSpan(i)) + 1) + step;
    }

    // "a4:.5 c5 e5:1 r:.5": notes with their beats (the last length carries on); ! accents, ~ ties short notes together.
    public double Melody(string bus, double beat, string notes, Instrument play, double gain = 1, double transpose = 0, double hold = .9, double pan = 0)
    {
        double length = 1, from = beat;
        foreach (string token in notes.Split(new[] { ' ', '|', '\n', '\r' }, StringSplitOptions.RemoveEmptyEntries))
        {
            string note = token;
            double velocity = .78;
            if (note.EndsWith('!')) { velocity = 1; note = note[..^1]; }
            else if (note.EndsWith('?')) { velocity = .55; note = note[..^1]; }
            int colon = note.IndexOf(':');
            if (colon > 0)
            {
                length = double.Parse(note.AsSpan(colon + 1));
                note = note[..colon];
            }
            if (note != "r")
                foreach (string one in note.Split('+'))
                {
                    double midi = Midi(one) + transpose, seconds = Pedal != null ? Seconds(beat, Pedal(beat, length)) : length * Beat * hold, v = velocity;
                    Check(bus, beat, midi, length);
                    Put(bus, beat, r => play(r, midi, seconds, v), gain, pan);
                }
            beat += length;
        }
        double bars = (beat - from) / Bar;
        if (Math.Abs(bars - Math.Round(bars)) > 1e-6 || Environment.GetEnvironmentVariable("COMPASES") != null)
            Console.WriteLine($"  {name}: {bus} desde {from} dura {beat - from} tiempos ({bars:F2} compases)");
        return beat;
    }

    public static double[] Chord(string name, double low)
    {
        int i = name.Length > 1 && name[1] is '#' or 'b' ? 2 : 1;
        double root = Midi(name[..i].ToLowerInvariant() + "0") % 12;
        int[] tones = name[i..] switch
        {
            "m" => new[] { 0, 3, 7 }, "7" => new[] { 0, 4, 7, 10 }, "m7" => new[] { 0, 3, 7, 10 }, "6" => new[] { 0, 4, 7, 9 }, "m6" => new[] { 0, 3, 7, 9 },
            "dim" => new[] { 0, 3, 6, 9 }, "9" => new[] { 0, 4, 10, 14 }, "maj7" => new[] { 0, 4, 7, 11 }, "5" => new[] { 0, 7 }, "sus" => new[] { 0, 5, 7 },
            "m9" => new[] { 0, 3, 7, 10, 14 }, _ => new[] { 0, 4, 7 }
        };
        // Every chord tone from `low` up, within an octave and a bit, so neighbouring chords share their notes.
        return Enumerable.Range((int)low, 16).Where(n => tones.Any(t => ((n - root - t) % 12 + 12) % 12 == 0)).Select(n => (double)n).ToArray();
    }

    public static double Root(string chord, double low)
    {
        int i = chord.Length > 1 && chord[1] is '#' or 'b' ? 2 : 1;
        double root = Midi(chord[..i].ToLowerInvariant() + "0") % 12;
        while (root < low)
            root += 12;
        return root;
    }

    // Octave balance of every piece, 63 Hz to 8 kHz: body where laptop speakers work, room at 2 to 4 kHz for the punches.
    private static readonly double[] Balance = { -5, -1, 0, 0, -1.5, -5, -9, -13.5 };

    // A warm hall, the same for every piece.
    private static readonly Lazy<Wave> Hall = new(() =>
    {
        Rng r = Rng.Named("sala");
        var w = new Wave(1.5, true);
        for (int side = 0; side < 2; side++)
        {
            float[] c = side == 0 ? w.L : w.R;
            var own = new Rng(r.Int(1 << 30));
            Biquad low = Biquad.Low(5200), high = Biquad.High(230), mid = Biquad.Low(2400);
            for (int i = Dsp.N(.016); i < c.Length; i++)
            {
                double t = (double)i / Dsp.Rate - .016, x = own.Gauss();
                c[i] = (float)(high.Run(low.Run(x) * Math.Exp(-t / .1) + mid.Run(x) * 1.2 * Math.Exp(-t / .19)) * .035 * Dsp.Smooth(t / .008));
            }
        }
        return w.FadeOut(.2);
    });

    public Wave Render(double lufs = -17)
    {
        double length = Clock != null ? Clock(Beats) : Beats * Beat, total = length + Tail;
        if (Environment.GetEnvironmentVariable("COMPASES") != null)
            return new Wave(.1, true);
        Wave mix = new(total, true), send = new(total, true);
        foreach (var (busName, bus) in buses)
        {
            if (bus.Notes.Count == 0)
                continue;
            var sounds = bus.Notes.AsParallel().AsOrdered().Select(n =>
            {
                var r = new Rng(n.seed);
                return (wave: n.make(r), at: Math.Max(0, (Clock != null ? Clock(n.beat) : n.beat * Beat) + r.Gauss() * Loose), n.gain, n.pan);
            }).ToList();
            var dry = new Wave(total, true);
            foreach (var (wave, at, gain, pan) in sounds)
                dry.Add(wave.Seconds + at > total ? wave.Copy().Resize(Math.Max(1, Dsp.N(total - at))).FadeOut(.05) : wave, at, gain, Math.Clamp(bus.Pan + pan, -1, 1));
            if (bus.Effects != null)
                dry = bus.Effects(dry);
            dry.Gain(Dsp.Db(bus.Level - Master.Integrated(dry)));
            mix.Add(dry.Copy().Resize(Math.Min(dry.Length, mix.Length)));
            if (bus.Room > 0)
                send.Add(dry.Resize(Math.Min(dry.Length, send.Length)), 0, bus.Room);
        }
        mix.Add(send.Through(Space ?? Hall.Value).Resize(mix.Length));
        mix.Resize(Dsp.N(total));
        // Glue, a notch where punches live, and a fade for the very end of the tail.
        mix.Filter(Biquad.High(38));
        if (Octaves != null)
            mix.Tone(Octaves, total, 6);
        mix.Normalize(-5).Compress(-16, Glue, .025, .16);
        if (Drive > 0)
            mix.Saturate(Drive);
        mix.Gain(Dsp.Db(lufs - Master.Integrated(mix))).Limit(-1.2, .002, .09).FadeOut(.9);
        return mix;
    }
}
