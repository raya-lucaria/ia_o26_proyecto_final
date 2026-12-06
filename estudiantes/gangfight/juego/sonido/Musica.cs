namespace Sonido;

// The game's original music. Every piece has four equal parts and rings out for three seconds after the last bar.
static partial class Musica
{
    public static readonly (string name, Func<Wave> make)[] Pieces =
    {
        ("portada", Lobby), ("coliseo", Coliseo), ("azotea", Azotea), ("trajineras", Trajineras), ("templo", Templo), ("cenote", Cenote),
        ("volcan", Volcan), ("barranca", Barranca), ("itam", Itam), ("plataforma", Plataforma), ("victoria", Victoria)
    };

    public static readonly (string name, int[] notes, Instrument play)[] Orchestra =
    {
        ("trompeta", new[] { 64, 72, 79 }, (r, m, l, v) => Vientos.Trumpet(r, m, l, v)), ("trombon", new[] { 48, 57 }, (r, m, l, v) => Vientos.Trombone(r, m, l, v)),
        ("tuba", new[] { 33, 41 }, (r, m, l, v) => Vientos.Tuba(r, m, l, v)), ("sax", new[] { 62, 72 }, (r, m, l, v) => Vientos.Sax(r, m, l, v)),
        ("clarinete", new[] { 67, 76 }, (r, m, l, v) => Vientos.Clarinet(r, m, l, v)), ("flauta", new[] { 72, 81 }, (r, m, l, v) => Vientos.Flute(r, m, l, v)),
        ("violines", new[] { 69, 76 }, (r, m, l, v) => Vientos.Violins(r, m, l, v)), ("acordeon", new[] { 64, 74 }, (r, m, l, v) => Vientos.Accordion(r, m, l, v)),
        ("caracol", new[] { 57 }, (r, m, l, v) => Vientos.Conch(r, m, l, v)), ("marimba", new[] { 55, 67, 79 }, (r, m, l, v) => Teclas.Marimba(r, m, v)),
        ("organo", new[] { 64 }, Teclas.Organ), ("teclado", new[] { 76 }, (r, m, l, v) => Teclas.Lead(r, m, m, l, v)),
        ("guitarra", new[] { 52, 64 }, (r, m, l, v) => Cuerdas.Pluck(r, Cuerdas.Guitar, m, l, v)), ("vihuela", new[] { 64, 72 }, (r, m, l, v) => Cuerdas.Pluck(r, Cuerdas.Vihuela, m, l, v)),
        ("guitarron", new[] { 33, 43 }, (r, m, l, v) => Cuerdas.Pluck(r, Cuerdas.Guitarron, m, l, v)), ("electrica", new[] { 52, 64 }, (r, m, l, v) => Cuerdas.Pluck(r, Cuerdas.Electric, m, l, v)),
        ("requinto", new[] { 62 }, (r, m, l, v) => Cuerdas.Pluck(r, Cuerdas.Requinto, m, l, v)), ("bajo", new[] { 31, 40 }, (r, m, l, v) => Cuerdas.Pluck(r, Cuerdas.Bass, m, l, v)),
        ("piano", new[] { 41, 60, 77, 91 }, (r, m, l, v) => Piano.Note(r, m, l, v * .6))
    };

    private static readonly Instrument Trumpet = new Instrument((r, m, l, v) => Vientos.Trumpet(r, m, l, v)).Takes(4);
    private static readonly Instrument Trombone = new Instrument((r, m, l, v) => Vientos.Trombone(r, m, l, v)).Takes();
    private static readonly Instrument Tuba = new Instrument((r, m, l, v) => Vientos.Tuba(r, m, l, v)).Takes();
    private static readonly Instrument Clarinet = new Instrument((r, m, l, v) => Vientos.Clarinet(r, m, l, v)).Takes();
    private static readonly Instrument Sax = new Instrument((r, m, l, v) => Vientos.Sax(r, m, l, v)).Takes(4);
    private static readonly Instrument Flute = new Instrument((r, m, l, v) => Vientos.Flute(r, m, l, v)).Takes(4);
    private static readonly Instrument Violins = new Instrument((r, m, l, v) => Vientos.Violins(r, m, l, v)).Takes();
    private static readonly Instrument Accordion = new Instrument((r, m, l, v) => Vientos.Accordion(r, m, l, v)).Takes();
    private static readonly Instrument Organ = new Instrument(Teclas.Organ).Takes(2);
    private static readonly Instrument Lead = new Instrument((r, m, l, v) => Teclas.Lead(r, m - 2, m, l, v)).Takes(2);
    private static readonly Instrument Marimba = new Instrument((r, m, l, v) => Teclas.Marimba(r, m, v)).Takes(4);
    private static Instrument String(Cuerdas.String s, double damp = .05) => new Instrument((r, m, l, v) => Cuerdas.Pluck(r, s, m, l, v, damp)).Takes(5);
    private static readonly Instrument BassGuitar = String(Cuerdas.Bass), Guitarron = String(Cuerdas.Guitarron, .07), Electric = String(Cuerdas.Electric), Requinto = String(Cuerdas.Requinto);

    // A bass that follows the harmony: steps are scale tones of each chord (0 root, 1 third, 2 fifth, 3 octave).
    private static void Bass(Partitura s, string bus, List<(double beat, string chord)> chords, double each, (double at, int tone, double length, double v)[] pattern, Instrument play, double low)
    {
        foreach (var (beat, chord) in chords)
            foreach (var (at, tone, length, v) in pattern)
            {
                if (at >= each)
                    continue;
                double root = Partitura.Root(chord, low), third = chord.Contains("m") && !chord.Contains("maj") ? 3 : 4;
                double midi = root + tone switch { 0 => 0, 1 => third, 2 => 7, 3 => 12, -1 => -5, 4 => 9, _ => tone };
                s.Put(bus, beat + at, r => play(r, midi, length * s.Beat, v));
            }
    }

    // ---------- Title and lobby: a slow piano to wait with, not a show ----------
    // Every note is built on its own, without Takes: its velocities and pedal lengths never repeat exactly, and a shared
    // take would keep whichever nearby note reached it first, so the file would change from one bake to the next.
    private static readonly Instrument Keys = Piano.Note;
    // The notes of F major, so the left hand only adds ninths that belong to the key.
    private static readonly int[] Major = { 5, 7, 9, 10, 0, 2, 4 };

    // One voice of the left hand over a chord: 0 the root down low, 1 its fifth, 2 the third an octave up, 3 the seventh
    // (the octave when there is none), 4 the ninth (or the fifth up high when the ninth would leave the key).
    private static double Voice(string chord, int voice)
    {
        double root = Partitura.Root(chord, 36);
        bool minor = chord.Contains('m') && !chord.Contains("maj");
        double third = chord.Contains("sus") ? 5 : minor ? 3 : 4, seventh = chord.Contains("maj") ? 11 : chord.Contains('7') || chord.Contains('9') ? 10 : 12;
        double ninth = Major.Contains((int)(root + 14) % 12) ? 14 : 19;
        return root + voice switch { 0 => 0, 1 => 7, 2 => 12 + third, 3 => seventh, _ => ninth };
    }

    // Seconds at every beat when phrases slow into their last notes and take a breath before the next one begins.
    private static Func<double, double> Breathing(double beat, double beats, (double end, double depth)[] phrases)
    {
        const int steps = 32;
        var at = new double[(int)Math.Ceiling(beats * steps) + 2];
        for (int i = 1; i < at.Length; i++)
        {
            double b = (i - .5) / steps, slow = 0;
            foreach (var (end, depth) in phrases)
                slow = Math.Max(slow, depth * Dsp.Smooth(1 - Math.Abs(b - end + .5) / 2.5));
            at[i] = at[i - 1] + beat / steps * (1 + slow);
        }
        return b =>
        {
            double x = Math.Clamp(b * steps, 0, at.Length - 1.001);
            int i = (int)x;
            return at[i] + (at[i + 1] - at[i]) * (x - i);
        };
    }

    private static Wave Lobby()
    {
        var s = new Partitura("portada", 72, 192) { Loose = .008, Octaves = null, Glue = 1.25, Drive = 0, Space = Piano.Hall.Value };
        s.Add("melodia", -20, .15, .34);
        s.Add("acompana", -22.5, 0, .4);

        // One chord a bar, in seven parts: intro, A, A', B, a quiet C up high, A once more and a way back to the start.
        var chords = new List<(double beat, string chord)>();
        chords.AddRange(s.Chords(0, 4, "Fmaj7 Bbmaj7 Fmaj7 Csus"));
        chords.AddRange(s.Chords(16, 4, "Fmaj7 Am7 Bbmaj7 Fmaj7 Dm9 Am7 Gm9"));
        chords.AddRange(s.Chords(44, 2, "Csus C"));
        chords.AddRange(s.Chords(48, 4, "Fmaj7 Am7 Bbmaj7 Gm7 Dm7 Bbmaj7"));
        chords.AddRange(s.Chords(72, 2, "Gm7"));
        chords.AddRange(s.Chords(74, 1, "Csus C"));
        chords.AddRange(s.Chords(76, 4, "Fmaj7 Bbmaj7 C Am7 Dm7 Bbmaj7 C Dm7"));
        chords.AddRange(s.Chords(108, 2, "Csus C"));
        chords.AddRange(s.Chords(112, 4, "Dm7 Bbmaj7 Fmaj7 C Dm7 Bbmaj7 Gm9 Csus"));
        chords.AddRange(s.Chords(144, 4, "Fmaj7 Am7 Bbmaj7 Fmaj7 Dm9 Am7 Gm9"));
        chords.AddRange(s.Chords(172, 2, "Csus C"));
        chords.AddRange(s.Chords(176, 4, "Bbmaj7 Fmaj7 Gm9 Csus"));
        double Change(double beat) => chords.Select(c => c.beat).Where(b => b > beat + 1e-6).DefaultIfEmpty(s.Beats).Min();

        // Every part slows into its last bar; the middle of each part only a little.
        s.Clock = Breathing(s.Beat, s.Beats, new[] { (16.0, .2), (32, .08), (48, .18), (64, .08), (80, .2), (96, .08), (112, .2), (128, .08), (144, .2), (160, .08), (176, .18), (192, .22) });
        // The pedal: a key let go still sounds a little into the next notes, until the harmony moves on.
        s.Pedal = (beat, length) => Math.Max(length, Math.Min(Change(beat) - beat + .12, Math.Max(length * 1.6, length + .5)));

        Instrument At(double level) => (r, m, l, v) => Keys(r, m, l, v * level);
        const string theme = @"c5:1.5 f5:.5 e5:2 | r:1 c5:1 d5:1 e5:1 | d5:3 c5:1 | a4:2 r:2
                               c5:1.5 f5:.5 e5:2 | r:1 e5:1 d5:1 c5:1 | d5:2 bb4:1 a4:1 |";
        s.Melody("melodia", 16, theme + " g4:4", At(.54));
        s.Melody("melodia", 48, @"c5:1.5 f5:.5 e5:2 | r:1 c5:1 e5:1 g5:1 | f5:2 d5:1 c5:1 | d5:3 c5:1
                                  a4:1.5 d5:.5 c5:2 | r:1 d5:1 f5:1 a5:1 | g5:2 f5:1 e5:1 | f5:4", At(.54));
        s.Melody("melodia", 80, @"d5:2 f5:1 a5:1 | g5:3 e5:1 | e5:2 c5:1 e5:1 | d5:4
                                  d5:2 f5:1 a5:1 | g5:2 c6:2 | a5:2 f5:1 d5:1 | f5:2 e5:2", At(.52));
        // Up high and far apart, like something heard from another room.
        s.Melody("melodia", 112, "r:2 a5:2 | f5:1 r:1 d6:2 | c6:4 | r:2 g5:2 | f5:2 a5:2 | r:1 d6:3 | bb5:2 a5:2 | g5:4", At(.5));
        s.Melody("melodia", 144, theme + " g4:2 r:2", At(.52));
        s.Melody("melodia", 176, "r:2 d5:1 c5:1 | a4:4 | r:2 bb4:1 a4:1 | g4:4", At(.5));

        // The left hand: one shape per part, all of it under the pedal.
        (double at, int voice, double v)[] calm = { (0, 0, .9), (1, 1, .7), (2, 2, .76) },
            flow = { (0, 0, 1), (1, 1, .8), (2, 2, .88), (3, 3, .76) },
            stream = { (0, 0, 1), (1, 1, .8), (1.5, 4, .68), (2, 2, .86), (3, 3, .74) },
            hymn = { (0, 0, 1), (.04, 1, .72), (.08, 2, .74), (.12, 3, .66), (2, 1, .6), (2.04, 2, .62) },
            still = { (0, 0, .9), (.05, 1, .66), (2, 2, .6) };
        var parts = new (double from, double to, (double at, int voice, double v)[] shape, double level)[]
        {
            (0, 16, calm, .33), (16, 48, flow, .32), (48, 80, stream, .32), (80, 112, hymn, .32), (112, 144, still, .32), (144, 176, flow, .31), (176, 192, calm, .33)
        };
        foreach (var (from, to, shape, level) in parts)
            for (double bar = from; bar < to; bar += 4)
                foreach (var (at, voice, v) in shape)
                {
                    double beat = bar + at, note = Voice(chords.Last(c => c.beat <= beat + 1e-6).chord, voice);
                    double hold = s.Seconds(beat, Change(beat) - beat + .12);
                    // Each part swells a little toward its middle.
                    double velocity = v * level * (.92 + .12 * Math.Sin(Math.PI * (beat - from) / (to - from)));
                    s.Put("acompana", beat, r => Keys(r, note, hold, velocity), 1, Math.Clamp((note - 62) / 55, -.45, .45));
                }
        return s.Render(-22);
    }
}
