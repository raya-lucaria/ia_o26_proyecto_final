namespace Sonido;

// One fight theme per stage, each in the music of its place.
static partial class Musica
{
    private static string Times(string text, int n) => string.Join(' ', Enumerable.Repeat(text, n));

    // A spring tank: every bounce is a chirp that smears a little more.
    private static readonly Lazy<Wave> Spring = new(() =>
    {
        var w = new Wave(1.6, true);
        for (int side = 0; side < 2; side++)
        {
            float[] c = side == 0 ? w.L : w.R;
            for (int bounce = 1; bounce <= 14; bounce++)
            {
                double start = bounce * (side == 0 ? .0331 : .0373), phase = 0, length = .012 + bounce * .006, gain = Math.Pow(.78, bounce) * (bounce % 2 == 0 ? -1 : 1);
                for (int i = 0; i < Dsp.N(length); i++)
                {
                    double u = (double)i / Dsp.N(length);
                    // Lows arrive first and the corner frequency last.
                    phase += 2 * Math.PI * (180 + 3400 * Math.Pow(u, 1.6)) / Dsp.Rate;
                    int k = Dsp.N(start) + i;
                    if (k < c.Length)
                        c[k] += (float)(Math.Sin(phase) * gain * Math.Pow(Math.Sin(Math.PI * Math.Min(1, u + .02)), .6) * .06);
                }
            }
        }
        return w;
    });

    private static Wave Twang(Wave w, double tremolo)
    {
        w = w.Normalize(-6).Saturate(2.6, .1).Filter(Biquad.High(130), Biquad.Peak(2600, .9, 3), Biquad.Low(6800)).Normalize(-6);
        int length = w.Length;
        Wave wet = w.Through(Spring.Value).Resize(length);
        w.Add(wet, 0, .9);
        return tremolo > 0 ? w.Shape(t => .74 + .26 * Math.Sin(2 * Math.PI * tremolo * t)) : w;
    }

    // ---------- Coliseo: surf rock for masked wrestlers ----------
    private static Wave Coliseo()
    {
        var s = new Partitura("coliseo", 158, 128) { Loose = .004 };
        s.Add("bateria", -21.5, 0, .1, w => w.Compress(-18, 3, .006, .1, 3));
        s.Add("platos", -30, .25, .08);
        s.Add("bajo", -22, 0, .03, w => w.Saturate(1.8, .1));
        s.Add("ritmo", -27, -.45, .05, w => Twang(w, 0));
        s.Add("guitarra", -20.5, .1, .05, w => Twang(w, 0));
        s.Add("trompetas", -22, -.12, .26);
        s.Add("organo", -30, .4, .12);
        s.Add("gritos", -27, 0, .5);

        var a = s.Chords(0, 8, "Em D C B7");
        var b = s.Chords(32, 8, "Am Em Am B7");
        var c = s.Chords(64, 8, "Em Em C B7");
        var d = s.Chords(96, 8, "Em D C B7");
        var all = a.Concat(b).Concat(c).Concat(d).ToList();
        // Surf beat: the snare doubles up on the third beat's way in.
        s.Beatbox("bateria", 0, 128, "X...x.x.", .5, (r, v) => Percusion.Kick(r, v * .9));
        s.Beatbox("bateria", 0, 128, "..X.oxX.", .5, (r, v) => Percusion.Snare(r, v * (v > .9 ? .95 : .6)));
        s.Beatbox("platos", 0, 128, "xoxo", .5, (r, v) => Percusion.Cymbal(r, .12, 6400).Gain(v * .5));
        foreach (double bar in new[] { 0.0, 32, 64, 96 })
            s.Put("platos", bar, r => Percusion.Cymbal(r, .8, 4600), 1.7);
        foreach (double fill in new[] { 30.0, 62, 94, 126 })
            for (int i = 0; i < 8; i++)
            {
                double hz = 260 - i * 18;
                s.Put("bateria", fill + i * .25, r => Percusion.Timbal(r, hz, .85), .9);
            }
        Bass(s, "bajo", all, 8, Enumerable.Range(0, 16).Select(i => (i * .5, new[] { 0, 0, 0, 2, 3, 3, 2, 1 }[i % 8], .46, i % 2 == 0 ? .95 : .72)).ToArray(), BassGuitar, 28);
        foreach (var (beat, chord) in all)
            for (int i = 0; i < 8; i++)
                s.Put("ritmo", beat + i + .5, r => Cuerdas.Strum(r, Cuerdas.Electric, Partitura.Chord(chord, 52).Take(4).ToArray(), s.Beat * .3, .75, true, .006), i % 2 == 0 ? .85 : 1);

        // Picked so fast that every note is a double.
        Instrument tremolo = new Instrument((r, m, l, v) =>
        {
            var w = new Wave(l + .2);
            double step = s.Beat / 4;
            for (double t = 0; t < l - .01; t += step)
                w.Add(Electric(r, m, step * 1.1, v * (t == 0 ? 1 : .82)), t);
            return w;
        });
        const string tune = @"e5:.5 e5 e5 f#5 g5 g5 f#5 e5 | b5:1.5! a5:.5 g5:1 f#5 | d5:.5 d5 d5 e5 f#5 f#5 e5 d5 | a5:1.5! g5:.5 f#5:1 d5
                              c5:.5 c5 c5 d5 e5 e5 d5 c5 | g5:1.5! f#5:.5 e5:1 c5 | b4:.5 b4 d#5 f#5 a5 a5 f#5 d#5 | b5:1! a5:.5 f#5 d#5:1 b4";
        s.Melody("guitarra", 0, tune, tremolo, hold: 1);
        s.Melody("guitarra", 96, tune, tremolo, hold: 1);
        // A low riff on the thick strings while the brass rests.
        s.Melody("guitarra", 64, @"e3:.5! e3 g3 e3 a3 e3 b3 a3 | g3 e3 d3 e3 g3:1 r | e3:.5! e3 g3 e3 a3 e3 b3 d4 | b3 a3 g3 a3 b3:1 r
                                 c3:.5! c3 e3 c3 g3 c3 a3 g3 | e3 g3 a3 b3 c4:1 r | b2:.5! b2 d#3 b2 f#3 b2 a3 f#3 | d#3 f#3 a3 b3 d#4:1! r", Electric, hold: .95);
        s.Melody("trompetas", 32, @"a4+c5:1.5! b4+d5:.5 c5+e5:1 a4+c5 | e5+a5:2 c5+e5:1 a4+c5 | b4+g5:1.5! a4+f#5:.5 g4+e5:1 b4+g5 | g4+e5:3 r:1
                                  a4+c5:1.5! b4+d5:.5 c5+e5:1 a4+c5 | e5+a5:2 c5+a5:1 e5+c6 | d#5+b5:1.5! d#5+a5:.5 b4+f#5:1 a4+d#5 | b4+f#5:1! d#5+a5:1! f#5+b5:2!", Trumpet, hold: .9);
        s.Melody("trompetas", 96, Times("r:3 e5+g5:.5! e5+g5!", 2) + " | " + Times("r:3 d5+f#5:.5! d5+f#5!", 2) + " | " + Times("r:3 c5+e5:.5! c5+e5!", 2) + " | r:3 b4+d#5:.5! b4+d#5! | b4+d#5:1! d#5+f#5! f#5+a5:2!", Trumpet, hold: .75);
        foreach (var (beat, chord) in b.Concat(d))
            foreach (double note in Partitura.Chord(chord, 64).Take(3))
                s.Put("organo", beat, r => Organ(r, note, s.Beat * 7.6, .7));
        // The stands join in.
        foreach (double beat in new[] { 63.0, 127 })
            s.Put("gritos", beat, r => Publico.Shout(r, 26, .4, "e", new[] { 1.1, 1.5, 1.2 }, new[] { .8, 1, .5 }, 1, .015));
        return s.Render();
    }

    // ---------- Azotea: a mambo from the Mexico City of the dance halls ----------
    private static Wave Azotea()
    {
        var s = new Partitura("azotea", 190, 128) { Loose = .004 };
        s.Add("congas", -24.5, -.3, .1);
        s.Add("timbales", -25.5, .28, .1);
        s.Add("campana", -28.5, .18, .08);
        s.Add("clave", -33, -.2, .14);
        s.Add("bajo", -21.5, 0, .03, w => w.Compress(-20, 3, .02, .1, 2));
        s.Add("montuno", -26, -.3, .12);
        s.Add("saxes", -22, .22, .16);
        s.Add("trompetas", -20.5, -.12, .24);
        s.Add("trombones", -24.5, .34, .18);
        s.Add("gritos", -22.5, 0, .25);

        var all = s.Chords(0, 4, Times("Dm Gm A7 Dm", 8));
        // Son clave, three then two.
        s.Beatbox("clave", 0, 128, "x..x..x...x.x...", .5, (r, v) => Percusion.Clave(r));
        s.Beatbox("campana", 32, 128, "X.xoxoxo", .5, (r, v) => Percusion.Cowbell(r, v, 1.05, v < .5));
        s.Beatbox("timbales", 0, 32, "x.xx.xx.xx.x.xx.", .5, (r, v) => Percusion.Clave(r, 1750, .03).Gain(v * .6));
        s.Beatbox("timbales", 0, 128, "....x.......x...", .5, (r, v) => Percusion.Timbal(r, 245, v));
        s.Beatbox("congas", 0, 128, "o.x.o.XX", .5, (r, v) => v > .9 ? Percusion.CongaOpen(r, 205, .9) : v > .5 ? Percusion.CongaSlap(r, 240, .9) : Percusion.CongaMute(r, 205, .7));
        s.Beatbox("congas", 0, 128, ".o...o..", .5, (r, v) => Percusion.CongaMute(r, 240, v));
        foreach (double fill in new[] { 30.0, 62, 94, 126 })
            for (int i = 0; i < 6; i++)
            {
                double hz = i < 3 ? 340 : 245, v = .6 + i * .07;
                s.Put("timbales", fill + i / 3.0, r => Percusion.Timbal(r, hz, v), 1.1);
            }
        // Anticipated bass: it never lands on one.
        for (int i = 0; i < all.Count; i++)
        {
            var (beat, chord) = all[i];
            string next = all[(i + 1) % all.Count].chord;
            double root = Partitura.Root(chord, 29), fifth = root + 7 > 43 ? root - 5 : root + 7, ahead = Partitura.Root(next, 29);
            s.Put("bajo", beat + 1.5, r => BassGuitar(r, fifth, s.Beat * 1.3, .85));
            s.Put("bajo", beat + 3, r => BassGuitar(r, ahead, s.Beat * 2.2, .95));
        }
        s.Put("bajo", 0, r => BassGuitar(r, Partitura.Root("Dm", 29), s.Beat * 1.3, 1));
        foreach (var (beat, chord) in all)
        {
            double[] n = Partitura.Chord(chord, 57);
            int[] steps = { 0, 2, 3, 2, 1, 3, 2, 3 };
            for (int i = 0; i < 8; i++)
            {
                if (i is 0 or 4 && beat % 8 > 3)
                    continue;
                double note = n[steps[i] % n.Length], v = i % 2 == 1 ? .85 : .65;
                s.Put("montuno", beat + i * .5, r => Requinto(r, note, s.Beat * .45, v));
                s.Put("montuno", beat + i * .5, r => Marimba(r, note + 12, 1, v * .7), .5);
            }
        }
        // Saxophones repeat a riff; trumpets climb over it.
        const string riff = @"d4+f4+a4:.5! r d4+f4+a4 f4+a4+d5:1 d4+f4+a4:.5 r:1 | g4+a#4+d5:.5! r g4+a#4+d5 a#4+d5+g5:1 g4+a#4+d5:.5 r:1
                              a4+c#5+e5:.5! r a4+c#5+e5 g4+c#5+e5:1 e4+g4+c#5:.5 r:1 | d4+f4+a4:.5! r d4+f4+a4! r:2.5";
        s.Melody("saxes", 0, Times(riff, 2), Sax, hold: .8);
        s.Melody("saxes", 64, Times(riff, 4), Sax, hold: .8);
        s.Melody("trompetas", 32, @"a5:1! a5:.5 a5 g5 f5 e5 d5 | a#5:1.5! a5:.5 g5:2 | c#6:1! a5:.5 g5 e5 g5 a5 c#6 | d6:2! r:2
                                  a5:1! a5:.5 a5 g5 f5 e5 d5 | a#5:1.5! d6:.5 a#5:2 | a5:.5! g5 e5 c#5 e5 g5 a5 c#6 | d6:1! a5:.5 f5 d5:1! r", Trumpet, hold: .85);
        s.Melody("trompetas", 96, Times("r:2 d5+a5:.5! f5+d6:1.5! | r:2 d5+a#5:.5! g5+d6:1.5! | r:2 c#5+a5:.5! e5+c#6:1.5! | d5+f5:.5! r d5+f5! r f5+d6:1! r", 2), Trumpet, hold: .8);
        s.Melody("saxes", 32, Times("d4+f4:3.5 r:.5 | d4+g4:3.5 r:.5 | c#4+e4:3.5 r:.5 | d4+f4:2 r:2", 2), Sax, .7, hold: .95);
        s.Melody("trombones", 64, Times("r:1 d3+a3:.5! r d3+a3! r:1.5 | r:1 d3+g3:.5! r d3+g3! r:1.5 | r:1 c#3+a3:.5! r c#3+a3! r:1.5 | d3+a3:.5! r d3+a3! r:2.5", 4), Trombone, hold: .85);
        // The bandleader grunts at the end of each part.
        foreach (double beat in new[] { 31.0, 63, 95, 127 })
            s.Put("gritos", beat, r => new Voz { Pitch = 150, Size = 1.04, Shout = .9, Rough = .25, Tilt = 3600 }.Say(r, "u150", new[] { 1.5, 1.7, 1.1 }).Normalize(-6));
        return s.Render();
    }

    // ---------- Trajineras: a son for mariachi, three against two ----------
    private static Wave Trajineras()
    {
        var s = new Partitura("trajineras", 204, 144) { Loose = .006, Bar = 3 };
        s.Add("guitarron", -21, 0, .06);
        s.Add("vihuela", -24.5, -.34, .08);
        s.Add("guitarra", -27, .36, .08);
        s.Add("violines", -21, -.18, .26);
        s.Add("trompetas", -20.5, .2, .28);
        s.Add("zapateado", -29, 0, .12);
        s.Add("gritos", -26, .1, .5);

        var all = s.Chords(0, 6, "G D7 D7 G C G | D7 G G D7 D7 G".Replace("|", "") + " C G D7 G C C | G G D7 D7 G G".Replace("|", ""));
        foreach (var (beat, chord) in all)
        {
            double root = Partitura.Root(chord, 38) > 45 ? Partitura.Root(chord, 38) - 12 : Partitura.Root(chord, 38), fifth = root + 7 > 45 ? root - 5 : root + 7;
            // One bar in three, one bar in two: the sway of a son. Plucked in octaves.
            foreach (var (at, note, length) in new[] { (0.0, root, .9), (1, fifth, .9), (2, root, .9), (3, root, 1.3), (4.5, fifth, 1.3) })
            {
                s.Put("guitarron", beat + at, r => Guitarron(r, note, length * s.Beat, .95));
                s.Put("guitarron", beat + at, r => Guitarron(r, note + 12, length * s.Beat * .8, .6), .5);
            }
            double[] notes = Partitura.Chord(chord, 59).Take(5).ToArray(), low = Partitura.Chord(chord, 47).Take(5).ToArray();
            foreach (var (at, down, v) in new[] { (0.0, true, .95), (1, false, .6), (1.5, true, .7), (2, false, .6), (3, true, .95), (3.5, false, .5), (4, true, .6), (4.5, true, .9), (5, false, .55), (5.5, true, .6) })
            {
                s.Put("vihuela", beat + at, r => Cuerdas.Strum(r, Cuerdas.Vihuela, notes, s.Beat * .42, v, down, .012, .02));
                if (at is 1 or 2 or 4 or 5)
                    s.Put("guitarra", beat + at, r => Cuerdas.Strum(r, Cuerdas.Guitar, low, s.Beat * .5, v, down, .014, .03));
            }
        }
        s.Beatbox("zapateado", 72, 144, "X.xx.xX..X..", .5, (r, v) => Percusion.Stomp(r, v, v > .9));
        // Violins in thirds.
        s.Melody("violines", 0, @"d5+b5:.5 c5+a5 b4+g5 d5+b5 c5+a5 b4+g5 | d5+b5:1 d5+b5 d5+b5 | c5+a5:.5 b4+g5 a4+f#5 c5+a5 b4+g5 a4+f#5 | c5+a5:1 c5+a5 a4+f#5
                                f#5+d6:.5 e5+c6 d5+b5 c5+a5 b4+g5 a4+f#5 | c5+a5:1 a4+f#5 c5+d5 | b4+g5:1.5 d5+b5 | b4+g5:2 r:1
                                e5+c6:.5 d5+b5 c5+a5 e5+c6 d5+b5 c5+a5 | g5+e6:1 e5+c6 c5+g5 | d5+b5:.5 c5+a5 b4+g5 d5+b5 c5+a5 b4+g5 | d5+b5:2 r:1", Violins, hold: .88);
        s.Melody("trompetas", 36, @"a4+f#5:.5! a4+f#5 c5+a5 c5+a5 d5+f#5 d5+f#5 | f#5+d6:1.5! d5+c6 | b4+g5:1! d5+b5 g5+d6 | g5+b5:2 r:1
                                  b4+g5:.5! b4+g5 d5+b5 d5+b5 g5+d6 g5+d6 | g5+d6:1.5! d5+b5 | c5+a5:.5! d5+b5 c5+a5 a4+f#5 c5+a5 d5+c6 | d5+c6:1.5 a4+f#5
                                  c5+a5:1! a4+f#5 c5+d5 | f#5+a5:1.5! f#5+c6 | b4+g5:1! b4+g5 b4+g5 | g5+b5:1! r:2", Trumpet, hold: .85);
        s.Melody("violines", 72, @"e5+c6:1.5 g5+e6 | e5+c6:2 c5+g5:1 | d5+b5:1.5 g5+d6 | d5+b5:2 b4+g5:1 | c5+a5:1.5 f#5+c6 | a4+f#5:2 c5+a5:1 | b4+g5:1.5 d5+b5 | b4+g5:2 r:1
                                 e5+c6:.5 e5+c6 g5+e6 g5+e6 e5+c6 c5+g5 | e5+c6:1.5 g5+e6 | e5+c6:.5 e5+c6 g5+e6 g5+e6 e5+c6 c5+g5 | e5+c6:2 r:1", Violins, hold: .95);
        s.Melody("trompetas", 108, @"g5+b5:.5! r d5+g5 r b4+d5 r | g5+b5:1.5! b5+d6 | g5+b5:.5! r d5+g5 r b4+d5 r | g5+b5:1.5! b5+d6
                                   a5+c6:.5! r f#5+a5 r d5+f#5 r | a5+c6:1.5! f#5+d6 | a5+c6:.5! b5+d6 a5+c6 f#5+a5 d5+f#5 c5+d5 | d5+f#5:1! f#5+a5 a5+c6
                                   g5+b5:1.5! g5+b5 | b5+d6:1.5! g5+b5 | g5+b5:1! g5+b5! g5+b5! | g5+b5:1! r:2", Trumpet, hold: .82);
        s.Melody("violines", 108, Times("b4+d5:.5 d5+g5 b4+d5 d5+g5 b4+d5 d5+g5", 4) + " | " + Times("c5+d5:.5 d5+f#5 c5+d5 d5+f#5 c5+d5 d5+f#5", 4) + " | " + Times("b4+d5:.5 d5+g5 b4+d5 d5+g5 b4+d5 d5+g5", 2) + " b4+g5:1! b4+g5! b4+g5! b4+g5! r:2", Violins, .8, hold: .85);
        // Somebody on the boat cannot hold it in.
        s.Put("gritos", 69, r => new Voz { Pitch = 205, Size = 1.05, Shout = 1, Vibrato = .03, Tilt = 3600 }
            .Say(r, "a260 i90 a240 i90 a230 i90 a620", new[] { 1.2, 1.9, 1.25, 1.95, 1.3, 2.05, 1.9, 1.4 }).Normalize(-6).Resize(Dsp.N(2.3)));
        return s.Render();
    }

    // ---------- Templo: drums, clay flutes and conch shells ----------
    private static Wave Templo()
    {
        var s = new Partitura("templo", 112, 96) { Loose = .007 };
        s.Add("huehuetl", -20, 0, .22, w => w.Compress(-18, 2.5, .01, .12, 2));
        s.Add("teponaztli", -23, .28, .2);
        s.Add("ayoyotes", -28, -.3, .14);
        s.Add("sonajas", -31, .4, .12);
        s.Add("flautas", -21.5, -.15, .42);
        s.Add("caracol", -24, 0, .6);
        s.Add("coro", -23.5, .05, .5);
        s.Add("tierra", -25, 0, .2);

        // Everything moves over one low note, in the five tones of the flutes.
        s.Chords(0, 96, "A5");
        s.Beatbox("huehuetl", 0, 96, "X..x..X.x.x.X...", .25, (r, v) => Percusion.Huehuetl(r, v, v < .9));
        s.Beatbox("huehuetl", 24, 96, "..o..o..o..o.oxx", .25, (r, v) => Percusion.Huehuetl(r, v, true), .8, .2);
        s.Beatbox("huehuetl", 48, 96, "X.......X.......", .25, (r, v) => Percusion.Tambora(r, v), .9);
        s.Beatbox("teponaztli", 0, 96, "x..x....x..x.x..", .25, (r, v) => Percusion.Teponaztli(r, true, v));
        s.Beatbox("teponaztli", 0, 96, "..x..x.x..x...xx", .25, (r, v) => Percusion.Teponaztli(r, false, v));
        s.Beatbox("ayoyotes", 0, 96, "X.o.x.o.", .25, (r, v) => Percusion.Ayoyotes(r, v));
        s.Beatbox("sonajas", 24, 96, "xoxo", .25, (r, v) => Percusion.Maraca(r, v));
        for (double beat = 0; beat < 96; beat += 24)
        {
            s.Put("caracol", beat, r => Vientos.Conch(r, Partitura.Midi("a3"), s.Beat * 5, 1), 1, -.3);
            s.Put("caracol", beat + 2, r => Vientos.Conch(r, Partitura.Midi("e4"), s.Beat * 4, .8), .7, .4);
        }
        for (double beat = 0; beat < 96; beat += 4)
            s.Put("tierra", beat, r => Vientos.Conch(r, Partitura.Midi("a1"), s.Beat * 3.4, .5));
        // A rising call and its answer, bent the way a clay flute bends.
        Instrument clay = new Instrument((r, m, l, v) => Vientos.Flute(r, m, l, v, l > .5 ? .8 : 0)).Takes(4);
        s.Melody("flautas", 8, "a5:.5 c6 d6:1 e6:1.5! d6:.5 | c6 d6 a5:2 r:1 | e5:.5 g5 a5:1 c6:1.5! a5:.5 | g5 a5 e5:2 r:1", clay, hold: .95);
        s.Melody("flautas", 32, "e6:.5! e6 d6 c6 d6:1 a5 | c6:.5! c6 a5 g5 a5:1 e5 | e6:.5! e6 d6 c6 d6:1 e6 | g6:1.5! e6:.5 d6 c6 a5:1", clay, hold: .95);
        s.Melody("flautas", 56, "a5:.25 c6 a5 c6 d6:1 e6:.5 d6 c6:1 | a5:.25 c6 a5 c6 d6:1 g6:.5 e6 d6:1 | e6:2! d6:1 c6 | a5:3 r:1", clay, hold: .95);
        s.Melody("flautas", 56, "e5:4 | d5 | a5:2 g5:1 e5 | e5:3 r:1", clay, .6, hold: .95, pan: .4);
        s.Melody("flautas", 80, "e6:.5! d6 e6 g6 e6 d6 c6 d6 | a5:.5 c6 d6 e6 d6 c6 a5:1 | e6:.5! d6 e6 g6 a6:1! g6:.5 e6 | d6:.5 e6 d6 c6 a5:2!", clay, hold: .95);
        // Men's voices, low and together.
        for (double beat = 28; beat < 96; beat += beat % 24 < 16 ? 4 : 12)
        {
            bool answer = beat % 8 > 3;
            s.Put("coro", beat, r =>
            {
                var w = new Wave(1.6, true);
                for (int p = 0; p < 9; p++)
                    w.Add(new Voz { Pitch = 110 * r.Near(1, .008), Size = r.Range(.93, 1.02), Shout = .55, Rough = .12, Vibrato = .008, Tilt = 3000 }
                        .Say(r, answer ? "e260 a420" : "e200 y60 a460", answer ? new[] { 1.335, 1.335, 1, 1 } : new[] { 1.0, 1, 1.335, 1.335 }).Normalize(-8), Math.Abs(r.Gauss()) * .018, .5, r.Signed() * .8);
                return w;
            });
        }
        return s.Render();
    }

    // ---------- Cenote: a marimba zapateado echoing on wet stone ----------
    private static Wave Cenote()
    {
        var s = new Partitura("cenote", 192, 144) { Loose = .005, Bar = 3 };
        s.Add("melodia", -19.5, .16, .32);
        s.Add("armonia", -24, -.32, .22);
        s.Add("bajo", -21.5, 0, .08);
        s.Add("tarola", -28, .22, .12);
        s.Add("agua", -24.5, -.15, .3);
        s.Add("flauta", -24.5, -.2, .4);

        var all = s.Chords(0, 6, "C G7 C G7 C C  F C G7 C F C  Am E7 Am E7 F G7  C G7 C F G7 C");
        foreach (var (beat, chord) in all)
        {
            double root = Partitura.Root(chord, 36), fifth = root + 7;
            foreach (var (at, note) in new[] { (0.0, root), (1.5, fifth), (3, root), (4, fifth), (5, root + (chord.EndsWith("m") ? 3 : 4)) })
                s.Put("bajo", beat + at, r => Guitarron(r, note, s.Beat * .95, .9));
            double[] n = Partitura.Chord(chord, 55);
            foreach (double at in new[] { .5, 1, 2, 2.5, 3.5, 4, 4.5, 5.5 })
                for (int k = 0; k < 2; k++)
                {
                    double note = n[k + (at % 1 > .1 ? 1 : 0)];
                    s.Put("armonia", beat + at, r => Marimba(r, note, 1, .62));
                }
        }
        s.Beatbox("tarola", 0, 144, "o.xo.x", .5, (r, v) => Percusion.Brush(r, v));
        // Drums made of water: cupped hands on the surface.
        s.Beatbox("agua", 0, 144, "X..x..X.x.x.", .5, (r, v) =>
        {
            Wave w = Golpes.Pop(v > .9 ? 105 : 165, -.25, .05, .07, 1.7);
            return w.Add(Materials.Bubbles(r, .03, 3, 300, 900), .02, .5).Add(Golpes.Crack(r, 700, 1700, .004, 3, .006), 0, .22).Gain(v);
        });
        // Two mallets per hand: the tune rolls in thirds.
        Instrument roll = new Instrument((r, m, l, v) =>
        {
            if (l < s.Beat * .75)
                return Marimba(r, m, 1, v);
            var w = new Wave(l + 1);
            for (double t = 0; t < l - .02; t += .062)
                w.Add(Marimba(r, m, 1, v * (t == 0 ? 1 : .6)), t);
            return w;
        });
        s.Melody("melodia", 0, @"e5+g5:.5! c5+e5 g5+c6 e5+g5 c5+e5 g5+c6 | e5+g5:1.5 c5+e5 | d5+f5:.5! b4+d5 g5+b5 d5+f5 b4+d5 g5+b5 | d5+f5:1.5 b4+d5
                               c5+e5:.5! e5+g5 g5+c6 c6+e6 g5+c6 e5+g5 | c5+e5:1.5 e5+g5 | d5+f5:.5! e5+g5 f5+a5 d5+f5 b4+d5 g4+b4 | b4+d5:1.5 d5+f5
                               e5+g5:.5! g5+c6 c6+e6 g5+c6 e5+g5 c5+e5 | g5+c6:1.5 e5+g5 | c5+e5:1! c5+e5 c5+e5 | c5+e5:1 r:2", roll, hold: .95);
        s.Melody("melodia", 36, @"a5+c6:.5! f5+a5 c5+f5 a5+c6 f5+a5 c5+f5 | a5+c6:1.5 f5+a5 | g5+c6:.5! e5+g5 c5+e5 g5+c6 e5+g5 c5+e5 | g5+c6:1.5 e5+g5
                                f5+b5:.5! d5+f5 b4+d5 f5+b5 d5+f5 b4+d5 | f5+a5:1.5 d5+f5 | e5+g5:1 c5+e5 e5+g5 | g5+c6:2 r:1
                                a5+c6:.5! c6+f6 a5+c6 f5+a5 a5+c6 c6+f6 | c6+f6:1.5 a5+c6 | g5+c6:.5! c6+e6 g5+c6 e5+g5 g5+c6 c6+e6 | c6+e6:1 r:2", roll, hold: .95);
        s.Melody("melodia", 72, @"c6+e6:1.5! a5+c6 | e5+a5:2 c5+e5:1 | b5+d6:1.5! g#5+b5 | e5+g#5:2 b4+e5:1 | c6+e6:1.5! a5+c6 | e5+a5:2 a5+c6:1 | b5+d6:.5! g#5+b5 e5+g#5 b5+d6 g#5+b5 e5+g#5 | b5+e6:2 r:1
                                a5+c6:.5! f5+a5 c5+f5 a5+c6 f5+a5 c5+f5 | a5+c6:1.5 c6+f6 | b5+d6:.5! g5+b5 f5+g5 b5+d6 g5+b5 f5+g5 | b5+f6:1 g5+d6 f5+b5", roll, hold: .95);
        s.Melody("melodia", 108, @"e5+g5:.5! c5+e5 g5+c6 e5+g5 c5+e5 g5+c6 | e5+g5:1.5 c5+e5 | d5+f5:.5! b4+d5 g5+b5 d5+f5 b4+d5 g5+b5 | d5+f5:1.5 b4+d5
                                 c5+e5:.5! e5+g5 g5+c6 c6+e6 g5+c6 e5+g5 | c6+e6:1.5 g5+c6 | a5+c6:.5! f5+a5 c5+f5 a5+c6 c6+f6 a5+c6 | f5+a5:1.5 a5+c6
                                 g5+b5:.5! b5+d6 g5+b5 f5+g5 d5+f5 b4+d5 | f5+g5:1 g5+b5 b5+d6 | g5+c6:1! g5+c6! g5+c6! | c6+e6:1! r:2", roll, hold: .95);
        s.Melody("flauta", 72, "e6:3 | c6 | d6 | b5 | e6 | c6 | d6:1.5 b5 | e6:3 | f6 | a5 | g6 | f6:1 d6 b5", Flute, hold: .95);
        return s.Render();
    }

    // ---------- Volcán: a brass band marching out of the ash ----------
    private static Wave Volcan()
    {
        var s = new Partitura("volcan", 152, 128) { Loose = .005 };
        s.Add("tambora", -19.5, 0, .1, w => w.Compress(-18, 3, .01, .1, 2));
        s.Add("tarola", -24, .18, .1);
        s.Add("tuba", -19.5, 0, .05);
        s.Add("charchetas", -26, -.4, .14);
        s.Add("trombones", -21.5, .3, .2);
        s.Add("clarinetes", -22, -.28, .22);
        s.Add("trompetas", -21, .12, .24);

        var a = s.Chords(0, 4, "Cm Cm G7 G7 G7 G7 Cm Cm");
        var b = s.Chords(32, 4, "Fm Fm Cm Cm G7 G7 Cm Cm");
        var c = s.Chords(64, 4, "Ab Ab Eb Eb G7 G7 Cm G7");
        var d = s.Chords(96, 4, "Cm Cm G7 G7 Fm Cm G7 Cm");
        var all = a.Concat(b).Concat(c).Concat(d).ToList();
        s.Beatbox("tambora", 0, 128, "X.x.X.xx", .5, (r, v) => Percusion.Tambora(r, v, v < .9));
        s.Beatbox("tarola", 0, 128, "o.x.o.xo", .5, (r, v) => Percusion.Snare(r, v * .8));
        s.Beatbox("tambora", 0, 128, ".o.o.o.o", .5, (r, v) => Percusion.TamboraRim(r, v), .7, .3);
        foreach (double fill in new[] { 30.0, 62, 94, 126 })
            for (int i = 0; i < 12; i++)
            {
                double v = .35 + i * .05;
                s.Put("tarola", fill + i / 6.0, r => Percusion.Snare(r, v), .9);
            }
        foreach (var (beat, chord) in all)
        {
            double root = Partitura.Root(chord, 31), fifth = root + 7 > 42 ? root - 5 : root + 7, third = root + (chord.EndsWith("m") ? 3 : 4);
            // The tuba never stands still.
            foreach (var (at, note, length, v) in new[] { (0.0, root, .8, 1.0), (1, fifth, .7, .85), (2, root, .8, .95), (2.5, third, .4, .75), (3, fifth, .45, .85), (3.5, root + 12 > 48 ? root : root + 12, .4, .75) })
                s.Put("tuba", beat + at, r => Tuba(r, note, length * s.Beat, v));
            foreach (double off in new[] { .5, 1.5, 2.5, 3.5 })
                foreach (double note in Partitura.Chord(chord, 60).Take(3))
                    s.Put("charchetas", beat + off, r => Trombone(r, note, s.Beat * .28, .75));
        }
        s.Melody("trompetas", 0, @"c5:.5! c5 d#5 d5 c5:1 g5 | g5:.5 f5 d#5 d5 c5:2 | b4:.5! b4 d5 c5 b4:1 g5 | g5:.5 f5 d5 f5 g5:2
                                 f5:.5! f5 g5 f5 d5:1 b4 | g5:.5 f5 d5 b4 g4:2 | c5:.5! d5 d#5 g5 c6:1 g5 | d#5:1 d5:.5 b4 c5:2", Trumpet, hold: .85);
        s.Melody("trompetas", 0, @"g4:.5! g4 c5 b4 g4:1 d#5 | d#5:.5 d5 c5 b4 g4:2 | g4:.5! g4 b4 a4 g4:1 d5 | d5:.5 d5 b4 d5 d5:2
                                 d5:.5! d5 d#5 d5 b4:1 g4 | d5:.5 d5 b4 g4 f4:2 | g4:.5! b4 c5 d#5 g5:1 d#5 | c5:1 b4:.5 g4 g4:2", Trumpet, .75, hold: .85, pan: .25);
        // Clarinets run and trill over everything.
        s.Melody("clarinetes", 32, @"c6:.25 g#5 f5 g#5 c6 g#5 f5 g#5 c6:.5! d#6 c6 g#5 | f6:1! d#6:.5 c6 g#5:1 f5 | g5:.25 d#5 c5 d#5 g5 d#5 c5 d#5 g5:.5! c6 g5 d#5 | d#6:1! d6:.5 c6 g5:2
                                   b5:.25 g5 f5 g5 b5 g5 f5 g5 b5:.5! d6 b5 g5 | f6:1! d#6:.5 d6 b5:1 g5 | c6:.25 d6 d#6 d6 c6 b5 c6 d6 d#6:.5! c6 g5 d#5 | c6:1! g5:.5 d#5 c5:1 r", Clarinet, hold: .9);
        s.Melody("trombones", 64, @"g#3+c4:1.5! g#3+c4:.5 d#4+g#4:2 | c4+d#4:1 g#3+c4:3 | g3+a#3:1.5! g3+a#3:.5 d#4+g4:2 | a#3+d#4:1 g3+a#3:3
                                  g3+b3:1.5! g3+b3:.5 d4+g4:2 | f4+b4:1 d4+g4:1 b3+f4:2 | c4+d#4:1! d#4+g4 g4+c5:2! | b3+d4:1! d4+f4 f4+b4 g4+d5!", Trombone, hold: .9);
        s.Melody("clarinetes", 64, Times("r:2 c6:.25 d#6 c6 g#5 d#5:1 | r:2 g#5:.25 c6 g#5 d#5 c5:1", 1) + " r:2 a#5:.25 d#6 a#5 g5 d#5:1 | r:2 g5:.25 a#5 g5 d#5 a#4:1 | r:2 b5:.25 d6 b5 g5 f5:1 | r:2 d6:.25 f6 d6 b5 g5:1 | r:4 | g5:.25 b5 d6 f6 g6:1! r:2", Clarinet, hold: .9);
        const string close = @"c5+g5:.5! c5+g5 d#5+c6 d5+b5 c5+g5:1 g5+d#6 | g5+d#6:.5! f5+d6 d#5+c6 d5+b5 c5+g5:2 | b4+g5:.5! b4+g5 d5+b5 c5+a5 b4+g5:1 g5+d6 | g5+d6:.5! f5+d6 d5+b5 f5+d6 g5+b5:2
                               g#5+c6:1! f5+g#5:.5 c5+f5 g#5+c6:1 f5+c6 | g5+c6:1! d#5+g5:.5 c5+d#5 g5+c6:1 d#5+g5 | f5+b5:.5! d5+g5 b4+f5 d5+g5 f5+b5 g5+d6 b5+f6:1! | c6+d#6:1! c5+g5:.5! c5+g5! c5+d#5:1! r";
        s.Melody("trompetas", 96, close, Trumpet, hold: .82);
        s.Melody("trombones", 96, Times("c4:.5! r g3 r c4 r d#4:1", 2) + " " + Times("b3:.5! r g3 r b3 r d4:1", 2) + " g#3:.5! r f3 r g#3 r c4:1 | c4:.5! r g3 r c4 r d#4:1 | b3:.5! r g3 r b3 r d4:1 | c4:1! g3:.5! g3! c4:1! r", Trombone, hold: .85);
        return s.Render();
    }

    // ---------- Barranca: a norteño polka with accordion and saxophone ----------
    private static Wave Barranca()
    {
        var s = new Partitura("barranca", 148, 128) { Loose = .005 };
        s.Add("bateria", -23.5, 0, .08);
        s.Add("redoba", -30, .35, .1);
        s.Add("bajo", -21.5, 0, .04);
        s.Add("bajosexto", -24, -.32, .08);
        s.Add("acordeon", -19.5, .14, .16);
        s.Add("sax", -22, -.16, .2);
        s.Add("gritos", -28, .2, .6);

        var a = s.Chords(0, 4, "D D A7 A7 A7 A7 D D");
        var b = s.Chords(32, 4, "D D7 G G A7 A7 D D");
        var c = s.Chords(64, 4, "Bm Bm F#7 F#7 G D A7 A7");
        var d = s.Chords(96, 4, "D D A7 A7 G D A7 D");
        var all = a.Concat(b).Concat(c).Concat(d).ToList();
        s.Beatbox("bateria", 0, 128, "X.X.", .5, (r, v) => Percusion.Kick(r, v * .75));
        s.Beatbox("bateria", 0, 128, ".x.x.x.X", .5, (r, v) => Percusion.Snare(r, v * .62));
        s.Beatbox("bateria", 0, 128, ".x", .5, (r, v) => Percusion.Hat(r, v * .4, true));
        s.Beatbox("redoba", 0, 128, "x.oxx.ox", .25, (r, v) => Percusion.Clave(r, v > .6 ? 1850 : 1420, .03).Gain(v));
        foreach (double fill in new[] { 31.0, 63, 95, 127 })
            for (int i = 0; i < 4; i++)
                s.Put("bateria", fill + i * .25, r => Percusion.Snare(r, .85), 1);
        foreach (var (beat, chord) in all)
        {
            double root = Partitura.Root(chord, 31), fifth = root + 7 > 42 ? root - 5 : root + 7, low = root + 12;
            double[] notes = Partitura.Chord(chord, 55).Take(4).ToArray();
            for (int i = 0; i < 4; i++)
            {
                double note = i % 2 == 0 ? root : fifth, mid = i % 2 == 0 ? low : fifth + 12;
                s.Put("bajo", beat + i, r => BassGuitar(r, note, s.Beat * .6, .95));
                // Twelve strings: the bass note on the beat, the chord right after it.
                s.Put("bajosexto", beat + i, r => Cuerdas.Pluck(r, Cuerdas.BajoSexto, mid, s.Beat * .45, .8), .7);
                s.Put("bajosexto", beat + i + .5, r => Cuerdas.Strum(r, Cuerdas.BajoSexto, notes, s.Beat * .22, .85, true, .005, .02));
            }
        }
        s.Melody("acordeon", 0, @"f#5:.5! f#5 f#5 g5 a5:1 f#5 | d5:.25 e5 f#5 g5 a5:.5 f#5 d5:1 r | g5:.5! g5 g5 a5 b5:1 g5 | e5:.25 f#5 g5 a5 g5:.5 e5 c#5:1 r
                                a5:.25! b5 a5 g5 e5:.5 c#5 a4:1 c#5 | e5:.25 g5 e5 g5 a5:.5 g5 e5:1 r | f#5:.25! g5 a5 b5 a5:.5 f#5 d5:1 f#5 | a5:.5! f#5 d5 f#5 d5:1 r", Accordion, hold: .86);
        s.Melody("acordeon", 32, @"a5+d6:.5! a5+d6 f#5+a5 d5+f#5 a5+d6:1 f#5+a5 | a5+c6:.5! a5+c6 f#5+a5 d5+f#5 c6+d6:1 r | b5+d6:.5! b5+d6 g5+b5 d5+g5 b5+d6:1 g5+b5 | g5+b5:.25 a5+c6 b5+d6 a5+c6 g5+b5:.5 d5+g5 b4+d5:1 r
                                 c#5+e5:.25! e5+g5 g5+a5 a5+c#6 g5+a5:.5 e5+g5 c#5+e5:1 e5+g5 | g5+c#6:.25! e5+a5 c#5+g5 e5+a5 g5+c#6:.5 a5+e6 g5+c#6:1 r | f#5+d6:.5! f#5+d6 d5+a5 a4+f#5 f#5+d6:1 d5+a5 | f#5+a5:.5! d5+f#5 a4+d5 d5+f#5 d5+f#5:1 r", Accordion, hold: .86);
        // The saxophone takes the sad part.
        s.Melody("sax", 64, @"b4:1.5! d5:.5 f#5:1 b5 | a5:.5 g5 f#5 e5 d5:1 b4 | a#4:1.5! c#5:.5 f#5:1 a#5 | a#5:.5 f#5 e5 c#5 f#5:2 | g5:1.5! b5:.5 d6:1 b5 | a5:1 f#5:.5 a5 d5:2 | e5:.5! g5 a5 c#6 e6:1 c#6 | a5:.5 g5 e5 g5 a5:2", Sax, hold: .92);
        s.Melody("acordeon", 64, Times("r:.5 d5+f#5 r b4+d5 r d5+f#5 r b4+d5", 2) + " " + Times("r:.5 c#5+f#5 r a#4+e5 r c#5+f#5 r a#4+e5", 2) + " r:.5 d5+g5 r b4+d5 r d5+g5 r b4+d5 | r d5+f#5 r a4+d5 r d5+f#5 r a4+d5 | " + Times("r:.5 c#5+e5 r a4+c#5 r c#5+g5 r a4+e5", 2), Accordion, .6, hold: .6);
        const string close = @"f#5:.5! f#5 f#5 g5 a5:1 f#5 | d5:.25 e5 f#5 g5 a5:.5 d6 a5:1 f#5 | g5:.5! g5 g5 a5 b5:1 g5 | e5:.25 f#5 g5 a5 c#6:.5 a5 g5:1 e5
                               b5:.25! c6 b5 a5 g5:.5 d5 b5:1 g5 | a5:.25! b5 a5 g5 f#5:.5 d5 a5:1 f#5 | e5:.25! g5 a5 c#6 e6:.5 c#6 a5 g5 e5 c#5 | d5:1! d5:.5! d5! d5:1! r";
        s.Melody("acordeon", 96, close, Accordion, hold: .86);
        s.Melody("sax", 96, @"d5:.5! d5 d5 e5 f#5:1 d5 | a4:.25 c#5 d5 e5 f#5:.5 a5 f#5:1 d5 | e5:.5! e5 e5 f#5 g5:1 e5 | c#5:.25 d5 e5 f#5 a5:.5 f#5 e5:1 c#5
                            g5:.25! a5 g5 f#5 d5:.5 b4 g5:1 d5 | f#5:.25! g5 f#5 e5 d5:.5 a4 f#5:1 d5 | c#5:.25! e5 g5 a5 c#6:.5 a5 g5 e5 c#5 a4 | a4:1! a4:.5! a4! f#4:1! r", Sax, hold: .86);
        s.Put("gritos", 62, r => new Voz { Pitch = 190, Size = 1.02, Shout = 1, Rough = .1, Tilt = 3600 }.Say(r, "a110 j80 u170 a520", new[] { 1.1, 1.2, 1.9, 2.0, 1.4 }).Normalize(-6));
        return s.Render();
    }

    // ---------- ITAM: a student ska band ----------
    private static Wave Itam()
    {
        var s = new Partitura("itam", 170, 128) { Loose = .005 };
        s.Add("bateria", -21.5, 0, .08, w => w.Compress(-18, 3, .006, .1, 2));
        s.Add("platos", -30, .24, .06);
        s.Add("bajo", -21, 0, .03);
        s.Add("guitarra", -23.5, -.36, .07);
        s.Add("organo", -26.5, .34, .1);
        s.Add("trompeta", -22, -.1, .2);
        s.Add("sax", -22.5, .14, .18);
        s.Add("trombon", -23.5, .02, .18);
        s.Add("gritos", -25, 0, .3);

        var a = s.Chords(0, 4, "G Em C D G Em C D");
        var b = s.Chords(32, 4, "C D G Em C D G G7");
        var c = s.Chords(64, 4, "Em Em Am Am C C D D");
        var d = s.Chords(96, 4, "G Em C D G Em C D");
        var all = a.Concat(b).Concat(c).Concat(d).ToList();
        s.Beatbox("bateria", 0, 128, "X...X.x.", .5, (r, v) => Percusion.Kick(r, v * .9));
        s.Beatbox("bateria", 0, 128, "..X...X.", .5, (r, v) => Percusion.Snare(r, v * .85));
        s.Beatbox("platos", 0, 128, "o.x.o.x.", .5, (r, v) => Percusion.Hat(r, v, v > .6));
        s.Beatbox("platos", 0, 128, ".x", .5, (r, v) => Percusion.Hat(r, v * .6));
        foreach (double bar in new[] { 0.0, 32, 64, 96 })
            s.Put("platos", bar, r => Percusion.Cymbal(r, .8, 4600), 1.6);
        foreach (double fill in new[] { 30.0, 62, 94, 126 })
            foreach (var (at, hz) in new[] { (0.0, 0.0), (.5, 0), (.75, 0), (1, 210), (1.25, 210), (1.5, 150), (1.75, 150) })
                s.Put("bateria", fill + at, r => hz == 0 ? Percusion.Snare(r, .9) : Percusion.Timbal(r, hz, 1), .9);
        // A walking bass.
        for (int i = 0; i < all.Count; i++)
        {
            var (beat, chord) = all[i];
            double root = Partitura.Root(chord, 31), next = Partitura.Root(all[(i + 1) % all.Count].chord, 31), third = root + (chord.EndsWith("m") ? 3 : 4);
            double[] walk = { root, third, root + 7, next > root + 7 ? next - 1 : next + 2 };
            for (int k = 0; k < 4; k++)
            {
                double note = walk[k];
                s.Put("bajo", beat + k, r => BassGuitar(r, note, s.Beat * .88, k == 0 ? 1 : .85));
            }
            double[] notes = Partitura.Chord(chord, 60).Take(4).ToArray();
            foreach (double off in new[] { .5, 1.5, 2.5, 3.5 })
            {
                s.Put("guitarra", beat + off, r => Cuerdas.Strum(r, Cuerdas.Electric, notes, s.Beat * .17, .9, false, .004, .012));
                foreach (double note in notes.Take(3))
                    s.Put("organo", beat + off, r => Organ(r, note, s.Beat * .2, .75));
            }
        }
        const string tune = @"r:.5 d5! g5 a5 b5:1 a5:.5 g5 | r g5 e5 g5 b5:1 g5 | r:.5 e5! g5 a5 c6:1 b5:.5 a5 | a5:1 f#5:.5 a5 d5:2
                              r:.5 d5! g5 a5 b5:1 d6:.5 b5 | r b5 g5 e5 b5:1 g5 | c6:.5! b5 a5 g5 e5:1 g5 | f#5:.5! a5 d6 a5 d6:2!";
        s.Melody("trompeta", 0, tune, Trumpet, hold: .85);
        s.Melody("sax", 0, tune, Sax, hold: .85, transpose: -12);
        s.Melody("trombon", 0, Times("r:3 g3:.5! b3! | r:3 b3:.5! g3! | r:3 c4:.5! e4! | r:3 d4:.5! f#4!", 2), Trombone, hold: .85);
        s.Melody("sax", 32, @"e5:1.5! g5:.5 c6:1 g5 | f#5:1.5! a5:.5 d6:1 a5 | g5:.5 b5 d6 b5 g5:1 d5 | e5:.5 g5 b5 g5 e5:2 | c5:.5! e5 g5 c6 b5 a5 g5 e5 | d5! f#5 a5 d6 c6 a5 f#5 d5 | g5:1! b5 d6 b5 | g5:1 f5:.5 d5 b4:1 r", Sax, hold: .88);
        s.Melody("trompeta", 32, "r:4 r:4 d5+g5:.5! r d5+g5! r:2.5 | r:4 r:4 r:4 d5+g5:.5! r d5+g5! r:1.5 d5+b5:1! | d5+f5:2! r:2", Trumpet, hold: .8);
        // The break: bass, drums and a trombone that thinks it is funny.
        s.Melody("trombon", 64, @"e4:1! b3:.5 e4 g4:1 e4 | r:.5 b3 d4 e4 b3:2 | a3:1! e4:.5 a4 c5:1 a4 | r:.5 e4 g4 a4 e4:2 | c4:.5! e4 g4 e4 c5:1 g4 | e4:.5! g4 c5 g4 e4:2 | d4:.5! f#4 a4 f#4 d5:1 a4 | f#4:.5! a4 d5 a4 d5:2!", Trombone, hold: .85);
        s.Melody("trompeta", 64, "r:4 r:2 e5+g5:.5! r e5+g5! r | r:4 r:2 e5+a5:.5! r e5+a5! r | r:4 r:2 e5+g5:.5! r e5+g5! r | r:4 f#5+a5:.5! r f#5+a5! r f#5+d6:2!", Trumpet, hold: .8);
        s.Melody("trompeta", 96, tune, Trumpet, hold: .85);
        s.Melody("sax", 96, @"r:.5 b4! d5 f#5 g5:1 f#5:.5 d5 | r e5 b4 e5 g5:1 e5 | r:.5 c5! e5 f#5 g5:1 g5:.5 e5 | f#5:1 d5:.5 f#5 a4:2
                            r:.5 b4! d5 f#5 g5:1 b5:.5 g5 | r g5 e5 b4 g5:1 e5 | g5:.5! g5 e5 e5 c5:1 e5 | d5:.5! f#5 a5 f#5 a5:2!", Sax, hold: .85);
        s.Melody("trombon", 96, Times("g3:.5! r b3 r d4 r g4:1 | e3:.5! r g3 r b3 r e4:1 | c4:.5! r e4 r g4 r e4:1 | d4:.5! r f#4 r a4 r d4:1", 2), Trombone, hold: .85);
        foreach (double beat in new[] { 31.0, 63.5, 127 })
            s.Put("gritos", beat, r => Publico.Shout(r, 12, .3, "e", new[] { 1.1, 1.4, 1.2 }, new[] { .9, 1, .4 }, .9, .012));
        return s.Render();
    }

    // ---------- Plataforma: drum machines, seeds and clay flutes above the clouds ----------
    private static Wave Plataforma()
    {
        var s = new Partitura("plataforma", 130, 128) { Loose = .002 };
        s.Add("bombo", -19.5, 0, .02);
        s.Add("toms", -22, .12, .1);
        s.Add("semillas", -29, -.35, .08);
        s.Add("palmas", -26, .08, .16);
        s.Add("bajo", -21.5, 0, .02, w => w.Saturate(1.6, .1));
        s.Add("marimba", -23, .3, .24, w => w.Add(w.Copy(), s.Beat * .75, .4));
        s.Add("flauta", -21.5, -.15, .36);
        s.Add("teclado", -22.5, .1, .2, w => w.Add(w.Copy(), s.Beat * .5, .25));

        var all = s.Chords(0, 8, Times("F#m E D C#7", 4));
        s.Beatbox("bombo", 0, 128, "X.", .5, (r, v) => Percusion.Kick(r, v));
        // Triplets against the straight beat: the gallop of the guaracha.
        s.Beatbox("toms", 0, 128, "X.xx.xX.xxx.", 1 / 3.0, (r, v) => Percusion.CongaOpen(r, v > .9 ? 150 : 235, v));
        s.Beatbox("toms", 16, 128, "..o..o..oo.o", 1 / 3.0, (r, v) => Percusion.Bongo(r, 380, v), .9, -.4);
        s.Beatbox("semillas", 0, 128, "xoo", 1 / 3.0, (r, v) => Percusion.Maraca(r, v));
        s.Beatbox("palmas", 0, 128, "..X...X.", .5, (r, v) => Percusion.Palm(r, v));
        Bass(s, "bajo", all, 8, new[] { (.5, 0, .4, .9), (1.5, 0, .4, .9), (2.5, 3, .4, .8), (3.5, 0, .4, .9), (4.5, 0, .4, .9), (5.5, 2, .4, .85), (6.5, 3, .4, .8), (7.5, 2, .4, .8) }, BassGuitar, 30);
        foreach (var (beat, chord) in all)
        {
            double[] n = Partitura.Chord(chord, 66);
            for (int i = 0; i < 24; i++)
            {
                if (i % 12 is 1 or 4 or 7 or 10)
                    continue;
                double note = n[new[] { 0, 1, 2, 3, 2, 1 }[i % 6] % n.Length], v = i % 3 == 0 ? .8 : .58;
                s.Put("marimba", beat + i / 3.0, r => Marimba(r, note, 1, v));
            }
        }
        s.Melody("flauta", 0, Times(@"f#5:1! a5:.5 b5 c#6:1.5 b5:.5 | a5:.5 f#5 a5 b5 f#5:2 | e5:1! g#5:.5 b5 b5:1.5 g#5:.5 | e5:.5 g#5 b5 g#5 e5:2 | d5:1! f#5:.5 a5 d6:1.5 a5:.5 | f#5:.5 a5 f#5 d5 a5:2 | c#5:1! f5:.5 g#5 b5:1.5 g#5:.5 | f5:.5 g#5 b5 c#6 g#5:2", 1), Flute, hold: .92);
        s.Melody("teclado", 32, @"c#6:.5! c#6 b5 a5 f#5:1 a5 | c#6:.5! b5 a5 b5 c#6:2 | b5:.5! b5 g#5 e5 b5:1 g#5 | b5:.5! c#6 b5 g#5 e5:2 | a5:.5! a5 f#5 d5 a5:1 d6 | d6:.5! c#6 a5 f#5 a5:2 | g#5:.5! g#5 b5 c#6 f6:1 c#6 | b5:.5! g#5 f5 g#5 c#5:2", Lead, hold: .9);
        s.Melody("flauta", 64, @"f#6:1! c#6:.5 a5 f#5:1 r | a5:.5 b5 a5 f#5:1 r:1.5 | e6:1! b5:.5 g#5 e5:1 r | g#5:.5 b5 g#5 e5:1 r:1.5 | d6:1! a5:.5 f#5 d5:1 r | f#5:.5 a5 f#5 d5:1 r:1.5 | c#6:1! g#5:.5 f5 c#5:1 r | f5:.5 g#5 b5 c#6:1! r:1.5", Flute, hold: .92);
        s.Melody("teclado", 96, @"f#5:.5! a5 c#6 f#6 e6:1 c#6 | a5:.5! c#6 a5 f#5 c#6:2 | e5:.5! g#5 b5 e6 d6:1 b5 | g#5:.5! b5 g#5 e5 b5:2 | d5:.5! f#5 a5 d6 c#6:1 a5 | f#5:.5! a5 f#5 d5 a5:2 | c#5:.5! f5 g#5 b5 c#6:1 g#5 | f5:.5! g#5 b5 c#6 f6:2!", Lead, hold: .9);
        s.Melody("flauta", 96, "c#6:4 | a5 | b5 | g#5 | a5 | f#5 | g#5 | f5:2 g#5", Flute, .6, hold: .95, pan: .4);
        return s.Render();
    }

    // ---------- Champion: a fanfare that turns into a waltz ----------
    private static Wave Victoria()
    {
        var s = new Partitura("victoria", 186, 96) { Loose = .006, Bar = 3 };
        s.Add("trompetas", -18.5, .08, .3);
        s.Add("violines", -21.5, -.2, .28);
        s.Add("guitarron", -21, 0, .06);
        s.Add("vihuela", -24.5, -.3, .1);
        s.Add("tarola", -24, .2, .14);
        s.Add("platillos", -29, 0, .2);
        s.Add("campanas", -28, .35, .4);

        var all = s.Chords(0, 3, "D D A7 D G D A7 D | D Bm G A7 D Bm A7 D | G G D D A7 A7 D D | G A7 D Bm G A7 D D");
        foreach (var (beat, chord) in all.Where(x => x.beat >= 24))
        {
            double root = Partitura.Root(chord, 33), fifth = root + 7 > 44 ? root - 5 : root + 7;
            bool odd = (int)(beat / 3) % 2 == 1;
            s.Put("guitarron", beat, r => Guitarron(r, odd ? fifth : root, s.Beat * 1.3, 1));
            s.Put("guitarron", beat, r => Guitarron(r, (odd ? fifth : root) + 12, s.Beat, .6), .5);
            double[] notes = Partitura.Chord(chord, 59).Take(5).ToArray();
            s.Put("vihuela", beat + 1, r => Cuerdas.Strum(r, Cuerdas.Vihuela, notes, s.Beat * .6, .8, true, .014));
            s.Put("vihuela", beat + 2, r => Cuerdas.Strum(r, Cuerdas.Vihuela, notes, s.Beat * .6, .7, false, .014));
            s.Put("tarola", beat + 1, r => Percusion.Brush(r, .8), .5);
            s.Put("tarola", beat + 2, r => Percusion.Brush(r, .7), .5);
        }
        s.Melody("trompetas", 0, @"f#4+a4:.5! a4+d5! d5+f#5:1! f#5+a5! | f#5+a5:.5! d5+f#5 f#5+a5 a5+d6 a5+d6:1! | e5+a5:.5! c#5+g5 e5+a5 g5+c#6 a5+e6:1! | a5+f#6:2! r:1
                                 g5+b5:.5! b5+d6 g5+b5 d5+g5 g5+b5:1! | f#5+a5:.5! a5+d6 f#5+a5 d5+f#5 f#5+a5:1! | e5+g5:.5! g5+a5 a5+c#6 c#6+e6 a5+c#6 g5+a5 | f#5+d6:1! f#5+d6! f#5+d6!", Trumpet, hold: .85);
        for (int i = 0; i < 48; i++)
        {
            double v = .3 + .5 * Math.Abs(Math.Sin(i * Math.PI / 12));
            if (i / 2.0 < 23)
                s.Put("tarola", i / 2.0, r => Percusion.Snare(r, v));
        }
        foreach (double beat in new[] { 0.0, 9, 21, 24, 48, 72 })
            s.Put("platillos", beat, r => Percusion.Cymbal(r, .9, 4300));
        s.Melody("violines", 24, @"f#5+a5:2 d5+f#5:1 | d5+f#5:2 b4+d5:1 | b4+d5:1 d5+g5 g5+b5 | g5+a5:2 e5+c#6:1 | f#5+d6:2 d5+a5:1 | d5+b5:2 b4+f#5:1 | c#5+e5:1 e5+g5 g5+a5 | f#5+a5:3
                                 g5+b5:2 b5+d6:1 | b5+d6:1 g5+b5 d5+g5 | f#5+a5:2 a5+d6:1 | a5+d6:1 f#5+a5 d5+f#5 | e5+g5:2 g5+a5:1 | a5+c#6:1 g5+a5 e5+g5 | f#5+a5:2 d5+f#5:1 | d5+f#5:3", Violins, hold: .95);
        s.Melody("trompetas", 72, @"d5+b5:1.5! d5+b5:.5 g5+d6:1 | e5+c#6:1.5! e5+c#6:.5 g5+e6:1 | a5+f#6:2! f#5+d6:1 | f#5+b5:2 d5+f#5:1 | d5+g5:1! g5+b5 b5+d6 | g5+c#6:1! a5+e6 e5+c#6 | f#5+d6:1! f#5+d6! f#5+d6! | f#5+d6:1! r:2", Trumpet, hold: .88);
        s.Melody("violines", 72, "b4+d5:3 | c#5+e5 | d5+f#5 | b4+d5 | b4+d5 | c#5+g5 | d5+f#5:1! d5+f#5! d5+f#5! | a4+d5:1! r:2", Violins, .8, hold: .95);
        foreach (var (beat, chord) in all.Where(x => x.beat >= 48))
        {
            double note = Partitura.Chord(chord, 78)[0];
            s.Put("campanas", beat, r => Marimba(r, note, 1, .8));
            s.Put("campanas", beat + 1.5, r => Marimba(r, note + 12, 1, .5));
        }
        return s.Render();
    }
}
