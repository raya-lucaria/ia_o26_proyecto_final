using System.Diagnostics;

namespace Sonido;

// Bakes every sound of the game. Run from the repository root:
//   dotnet run -c Release --project sonido            everything
//   dotnet run -c Release --project sonido golpes     only the paths that contain "golpes"
//   ... --out FOLDER                                  somewhere else (the default is the game's Resources)
//   ... --wav --out FOLDER                            leaves WAV files, to look at them with ver.py and mide.py
//   ... instrumento --wav --out FOLDER                single notes of every instrument (never part of the game)
// With ffmpeg at hand, effects are stored as FLAC and music and ambience as OGG; without it everything stays in WAV.
static class Program
{
    private static readonly string Ffmpeg = new[] { "/opt/homebrew/bin/ffmpeg", "/usr/local/bin/ffmpeg", "/usr/bin/ffmpeg" }.FirstOrDefault(File.Exists);

    private static void Store(Wave wave, string path, bool wav)
    {
        wave.Save(path + ".wav");
        if (wav || Ffmpeg == null)
        {
            // The game loads every file it finds: an older compressed take must not stay beside this one.
            File.Delete(path + ".flac");
            File.Delete(path + ".ogg");
            return;
        }
        // Loops long enough to matter are compressed; Unity keeps the exact length of both formats.
        bool loop = path.Contains("/musica/") || path.Contains("/ambiente/");
        string target = path + (loop ? ".ogg" : ".flac");
        using Process encoder = Process.Start(Ffmpeg, new[] { "-hide_banner", "-loglevel", "error", "-y", "-i", path + ".wav" }
            .Concat(loop ? new[] { "-c:a", "vorbis", "-strict", "-2", "-q:a", "9" } : new[] { "-c:a", "flac", "-compression_level", "10" }).Append(target));
        encoder.WaitForExit();
        if (encoder.ExitCode == 0)
            File.Delete(path + ".wav");
    }

    private static readonly List<(string path, Func<Wave> make)> recipes = new();

    private static void Many(string path, int count, Func<Rng, int, Wave> make)
    {
        for (int i = 1; i <= count; i++)
        {
            int variant = i;
            recipes.Add(($"{path}-{i}", () => make(Rng.Named(path, variant), variant - 1)));
        }
    }

    private static void Main(string[] args)
    {
        Thread.CurrentThread.CurrentCulture = System.Globalization.CultureInfo.InvariantCulture;
        string folder = "Assets/GangFight/Resources/Sonidos", filter = null;
        bool wav = false;
        for (int i = 0; i < args.Length; i++)
            if (args[i] == "--out")
                folder = args[++i];
            else if (args[i] == "--wav")
                wav = true;
            else
                filter = args[i];
        if (wav && !args.Contains("--out"))
        {
            Console.WriteLine("--wav necesita --out CARPETA: en la carpeta del juego reemplazaría los sonidos comprimidos.");
            return;
        }

        string[] force = { "suave", "medio", "fuerte" };
        for (int f = 0; f < 3; f++)
        {
            int level = f;
            Many($"golpes/punio-{force[f]}", 6, (r, _) => Golpes.Punch(r, level));
            Many($"golpes/patada-{force[f]}", 5, (r, _) => Golpes.Kick(r, level));
            Many($"golpes/cabezazo-{force[f]}", 4, (r, _) => Golpes.Headbutt(r, level));
        }
        Many("golpes/ko", 4, (r, _) => Golpes.Knockout(r));
        Many("aire/punio", 6, (r, _) => Golpes.PunchSwing(r));
        Many("aire/patada", 5, (r, _) => Golpes.KickSwing(r));
        Many("aire/cabezazo", 4, (r, _) => Golpes.HeadSwing(r));
        Many("aire/lanzar", 4, (r, _) => Golpes.Throw(r));
        Many("manos/agarre", 5, (r, _) => Golpes.Grab(r));
        Many("manos/suelta", 4, (r, _) => Golpes.Release(r));

        foreach (string floor in Materials.Floors)
        {
            Many($"suelo/{floor}-paso", 5, (r, _) => Materials.Floor(r, floor, 0));
            Many($"suelo/{floor}-salto", 3, (r, _) => Materials.Floor(r, floor, 1));
            Many($"suelo/{floor}-cuerpo", 3, (r, _) => Materials.Floor(r, floor, 2));
        }
        Many("suelo/cuerdas", 3, (r, _) => Materials.Ropes(r));
        foreach (string prop in Materials.Props)
        {
            Many($"cosas/{prop}-suave", 3, (r, _) => Materials.Prop(r, prop, 0));
            Many($"cosas/{prop}-fuerte", 3, (r, _) => Materials.Prop(r, prop, 1));
        }
        Many("caida/agua", 3, (r, _) => Caidas.Water(r));
        Many("caida/lava", 2, (r, _) => Caidas.Lava(r));
        Many("caida/foso", 3, (r, _) => Caidas.Pit(r));
        Many("caida/callejon", 3, (r, _) => Caidas.Alley(r));
        Many("caida/barranca", 2, (r, _) => Caidas.Canyon(r));
        Many("caida/escalones", 2, (r, _) => Caidas.Steps(r));
        Many("caida/nubes", 2, (r, _) => Caidas.Clouds(r));
        Many("caida/adoquin", 2, (r, _) => Caidas.Cobbles(r));


        Many("menu/mover", 4, Avisos.Move);
        Many("menu/elegir", 2, (r, _) => Avisos.Choose(r));
        Many("menu/regresar", 2, (r, _) => Avisos.Back(r));
        Many("menu/cambiar", 4, Avisos.Change);
        Many("menu/luchador", 3, (r, _) => Avisos.Fighter(r));
        Many("menu/color", 3, Avisos.Color);
        Many("menu/masa", 3, (r, _) => Avisos.Dough(r));
        Many("menu/escenario", 3, (r, _) => Avisos.Stage(r));
        Many("menu/unirse", 1, (r, _) => Avisos.Join(r));
        Many("menu/listo", 1, (r, _) => Avisos.Ready(r));
        Many("menu/pausa", 1, (r, _) => Avisos.Pause(r));
        Many("menu/sigue", 1, (r, _) => Avisos.Resume(r));
        Many("menu/cierra", 2, (r, _) => Avisos.Curtain(r, true));
        Many("menu/abre", 2, (r, _) => Avisos.Curtain(r, false));
        Many("aviso/cuenta", 3, Avisos.Count);
        Many("aviso/pelea", 1, (r, _) => Avisos.Fight(r));
        Many("aviso/fin", 1, (r, _) => Avisos.End(r));
        Many("aviso/subita", 1, (r, _) => Avisos.Sudden(r));
        Many("aviso/confeti", 2, (r, _) => Avisos.Confetti(r));
        Many("volcan/retumbo", 2, (r, _) => Avisos.Quake(r));
        Many("volcan/viene", 3, (r, _) => Avisos.Incoming(r));
        Many("volcan/impacto", 3, (r, _) => Avisos.Impact(r));
        foreach (Luchadores.Actor actor in Luchadores.Cast)
        {
            Many($"voz/{actor.Name}-golpe", 5, (r, i) => Luchadores.Hurt(actor, r, i));
            Many($"voz/{actor.Name}-ko", 2, (r, i) => Luchadores.Down(actor, r, i));
            Many($"voz/{actor.Name}-esfuerzo", 3, (r, i) => Luchadores.Effort(actor, r, i));
            Many($"voz/{actor.Name}-caida", 2, (r, i) => Luchadores.Fall(actor, r, i));
            Many($"voz/{actor.Name}-hola", 1, (r, _) => Luchadores.Hello(actor, r));
            Many($"voz/{actor.Name}-gana", 1, (r, _) => Luchadores.Win(actor, r));
        }
        foreach (string stage in Ecos.Stages)
        {
            Many($"eco/{stage}", 2, (_, i) => Ecos.Hit(stage, i));
            recipes.Add(($"ambiente/{stage}", () => Ambientes.Of(stage)));
        }
        Many("publico/calma", 1, (r, _) => Publico.Calm(r));
        Many("publico/animado", 1, (r, _) => Publico.Lively(r));
        Many("publico/oh", 3, (r, _) => Publico.Gasp(r));
        Many("publico/uy", 2, (r, _) => Publico.Close(r));
        Many("publico/porra", 3, (r, _) => Publico.Cheer(r));
        Many("publico/ovacion", 1, (r, _) => Publico.Ovation(r));
        Many("publico/pocos", 3, (r, i) => Publico.Few(r, 7 + i * 4));

        // Loose notes of every instrument, only when asked for: afina.py checks their tuning.
        if (filter != null && filter.StartsWith("instrumento"))
            foreach (var (name, notes, play) in Musica.Orchestra)
                foreach (int note in notes)
                    Many($"instrumento/{note}-{name}", 1, (r, _) => play(r, note, .7, .85));
        foreach (var (name, make) in Musica.Pieces)
            recipes.Add(($"musica/{name}", make));

        var watch = Stopwatch.StartNew();
        var chosen = recipes.Where(r => filter == null || r.path.Contains(filter, StringComparison.OrdinalIgnoreCase)).ToList();
        long samples = 0;
        Parallel.ForEach(chosen, recipe =>
        {
            Wave wave = recipe.make();
            Store(wave, Path.Combine(folder, recipe.path), wav);
            Interlocked.Add(ref samples, wave.Length * (wave.Stereo ? 2 : 1));
        });
        Console.WriteLine($"{chosen.Count} sonidos, {samples * 2 / 1e6:F1} MB, {watch.Elapsed.TotalSeconds:F1} s");
    }
}
