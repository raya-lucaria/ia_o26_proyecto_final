using System;
using System.Collections.Generic;
using System.Globalization;

namespace GangFight
{
    // How loud each family of sounds is. --gf-mix musica=.3,publico=.2 tries other levels without rebuilding.
    internal static class Mix
    {
        private static readonly Dictionary<string, float> levels = new()
        {
            ["golpes"] = .86f, ["cuerpo"] = .72f, ["voz"] = .74f, ["eco"] = .34f, ["sala"] = .3f,
            ["publico"] = .22f, ["reaccion"] = .22f, ["ambiente"] = .7f, ["musica"] = .3f, ["baja"] = .85f
        };

        public static float Of(string family) => levels[family];

        public static void Read(string[] args)
        {
            string text = RunOptions.Read(args, "--gf-mix");
            if (text == null)
                return;
            foreach (string pair in text.Split(','))
            {
                string[] parts = pair.Split('=');
                if (!levels.ContainsKey(parts[0]))
                    throw new ArgumentException($"--gf-mix no conoce «{parts[0]}». Opciones: {string.Join(", ", levels.Keys)}.");
                levels[parts[0]] = float.Parse(parts[1], CultureInfo.InvariantCulture);
            }
        }
    }
}
