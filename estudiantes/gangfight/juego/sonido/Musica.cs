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
        ("requinto", new[] { 62 }, (r, m, l, v) => Cuerdas.Pluck(r, Cuerdas.Requinto, m, l, v)), ("bajo", new[] { 31, 40 }, (r, m, l, v) => Cuerdas.Pluck(r, Cuerdas.Bass, m, l, v))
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

    // ---------- Title and lobby: a cumbia from a street party ----------
    private static Wave Lobby()
    {
        var s = new Partitura("portada", 96, 96) { Swing = .04 };
        s.Add("bajo", -22.5, 0, .04, w => w.Compress(-20, 3, .02, .12, 3));
        s.Add("congas", -25, -.28, .12);
        s.Add("guiro", -30, .42, .08);
        s.Add("bateria", -25, 0, .07);
        s.Add("campana", -32, .3, .1);
        s.Add("organo", -27.5, -.36, .14);
        s.Add("marimba", -25.5, .34, .2);
        s.Add("acordeon", -22, -.1, .18);
        s.Add("trompetas", -23.5, .15, .28);
        s.Add("teclado", -23, .08, .24, w => w.Add(w.Copy(), s.Beat * .75, .28));

        // Six groups of four bars: tune, answer, tune with brass, break, keyboard, everyone.
        var a = s.Chords(0, 4, "Am Am Dm Am | Dm Am E7 Am");
        var b = s.Chords(32, 4, "Am G F E7 | Am G F E7");
        var c = s.Chords(64, 4, "Dm G C Am | Dm Am E7 Am");
        var all = a.Concat(b).Concat(c).ToList();

        Bass(s, "bajo", all, 4, new[] { (0.0, 0, 1.35, 1.0), (2.0, 2, .8, .85), (3.0, 3, .75, .8) }, BassGuitar, 33);
        s.Beatbox("guiro", 0, 96, "X.oo", .25, (r, v) => Percusion.Guiro(r, v > .9 ? .21 : .06, v));
        // Tumbao: muted on the beat, a slap, and two open notes that pull into the next bar.
        s.Beatbox("congas", 0, 96, "o.s.o.oo", .5, (r, v) => Percusion.CongaMute(r, 205, v));
        s.Beatbox("congas", 0, 96, "..x.....", .5, (r, v) => Percusion.CongaSlap(r, 250, v));
        s.Beatbox("congas", 0, 96, "......xX", .5, (r, v) => Percusion.CongaOpen(r, 208, v));
        s.Beatbox("congas", 0, 96, "...o....", .5, (r, v) => Percusion.CongaOpen(r, 258, v));
        s.Beatbox("bateria", 0, 64, "X...x...", .5, (r, v) => Percusion.Kick(r, v * .8));
        s.Beatbox("bateria", 64, 96, "X..xx...", .5, (r, v) => Percusion.Kick(r, v * .8));
        s.Beatbox("bateria", 0, 96, "..x...x.", .5, (r, v) => Percusion.Brush(r, v * .7));
        s.Beatbox("bateria", 0, 96, "oxox", .5, (r, v) => Percusion.Hat(r, v * .34));
        s.Beatbox("campana", 32, 96, "x.o.x.oo", .5, (r, v) => Percusion.Cowbell(r, v, 1, v < .5));
        foreach (double fill in new[] { 31.0, 63, 95 })
            for (int i = 0; i < 4; i++)
            {
                double drum = i < 2 ? 330 : 250;
                s.Put("bateria", fill + i * .25, r => Percusion.Timbal(r, drum, .8), .8, i * .15 - .2);
            }
        // Off-beat keyboard stabs.
        foreach (var (beat, chord) in all)
            foreach (double off in new[] { .5, 1.5, 2.5, 3.5 })
                foreach (double note in Partitura.Chord(chord, 60).Take(3))
                    s.Put("organo", beat + off, r => Organ(r, note, s.Beat * .24, off is .5 or 2.5 ? .8 : .62));

        const string tune = @"e5:.5 r a5 e5 r d5 e5 r | c5 r e5 c5 r b4 a4:1 | f5:.5 r a5 f5 r e5 d5 r | e5:1 r:.5 d5:.5 c5 b4 a4 r
                              f5:.5 r a5 f5 r e5 d5 r | e5 r a5 e5 r d5 c5 r | b4 r d5 b4 r g#4 b4 d5 | c5:1 a4:.5 r a4:1 r";
        s.Melody("acordeon", 0, tune, Accordion, hold: .82);
        s.Melody("acordeon", 64, @"f5:.5 r a5 f5 r e5 d5 r | g5 r b5 g5 r f5 d5 r | e5 r g5 e5 r d5 c5 r | e5:1 r:.5 d5:.5 c5 b4 a4 r
                              f5:.5 r a5 f5 r e5 d5 r | e5 r a5 e5 r d5 c5 r | b4 r d5 b4 r g#4 b4 d5 | c5:1 a4:.5 r a4:1 r", Accordion, hold: .82);
        // Two trumpets answer in thirds.
        s.Melody("trompetas", 16, "r:3 a4+d5:.5 c5+e5 | r:3 c5+e5:.5 b4+d5 | r:3 b4+d5:.5! b4+e5! | a4+c5:1! r:3", Trumpet, hold: .8);
        s.Melody("trompetas", 64, "d5+f5:.5! d5+f5 r:3 | d5+g5:.5! d5+g5 r:3 | c5+e5:.5! c5+e5 r:3 | c5+e5:1 r:3 | d5+f5:.5! d5+f5 r:3 | c5+e5:.5! c5+e5 r:3 | b4+d5:.5 b4+d5 r:1 b4+e5:1 d5+g#5:1! | c5+a5:1! r:3",
            Trumpet, hold: .8);
        // The sonidero takes over with the keyboard.
        s.Melody("teclado", 32, @"a5:.75 g5:.25 a5:.5 c6:1 a5:.5 g5 e5 | g5:.75 f5:.25 g5:.5 b5:1 g5:.5 d5 r | f5:.75 e5:.25 f5:.5 a5:1 f5:.5 c5 f5 | e5:1 g#5:.5 b5 d6:1 b5:.5 g#5
                                a5:.5 r a5 c6 r a5 e6:1 | d6:.5 r b5 g5 r b5 d6:1 | c6:.5 r a5 f5 r a5 c6:1 | b5:.5 c6 b5 g#5 e5:1 r",
            Lead, hold: .9);
        // Marimba arpeggios under everything but the keyboard solo.
        foreach (var (beat, chord) in a.Concat(c))
        {
            double[] notes = Partitura.Chord(chord, 64);
            int[] order = { 0, 2, 1, 3, 2, 1, 3, 2 };
            for (int i = 0; i < 8; i++)
                if (i != 0 && i != 5)
                {
                    double note = notes[order[i] % notes.Length], v = i % 2 == 0 ? .8 : .6;
                    s.Put("marimba", beat + i * .5, r => Marimba(r, note, 1, v));
                }
        }
        return s.Render();
    }
}
