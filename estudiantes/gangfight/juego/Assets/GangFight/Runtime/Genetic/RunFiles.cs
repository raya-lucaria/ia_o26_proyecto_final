using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Threading;

namespace GangFight.Genetic
{
    /// <summary>Archivos de una corrida: escrituras atómicas con reintentos y reanudación del CSV. Sin Unity.</summary>
    public static class RunFiles
    {
        public const int DefaultAttempts = 20, DefaultDelayMs = 500;

        /// <summary>
        /// Guarda una generación en un orden seguro para retomar: primero la fila del CSV y los artefactos,
        /// al final el estado. Si algo falla antes del estado, al retomar se repite esa generación y su fila se descarta.
        /// </summary>
        public static void SaveGeneration(string csvPath, string csvRow, IEnumerable<(string path, string text)> artifacts,
            string statePath, string stateJson, int attempts = DefaultAttempts, int delayMs = DefaultDelayMs)
        {
            Append(csvPath, csvRow + "\n", attempts, delayMs);
            foreach ((string path, string text) in artifacts)
                WriteAtomic(path, text, attempts, delayMs);
            WriteAtomic(statePath, stateJson, attempts, delayMs);
        }

        public static void Append(string path, string text, int attempts = DefaultAttempts, int delayMs = DefaultDelayMs) =>
            Retry(() => File.AppendAllText(path, text), attempts, delayMs);

        public static void WriteAtomic(string path, string text, int attempts = DefaultAttempts, int delayMs = DefaultDelayMs)
        {
            string temporary = path + ".tmp";
            Retry(() => File.WriteAllText(temporary, text), attempts, delayMs);
            Retry(() =>
            {
                if (File.Exists(path))
                    File.Replace(temporary, path, null);
                else
                    File.Move(temporary, path);
            }, attempts, delayMs);
        }

        /// <summary>Deja la cabecera y solo las filas completas de generaciones anteriores a <paramref name="generation"/>.</summary>
        public static void RewriteCsv(string path, string header, int generation)
        {
            int columns = header.Split(',').Length;
            var lines = new List<string> { header };
            if (File.Exists(path))
                lines.AddRange(File.ReadAllLines(path).Skip(1).Where(line =>
                {
                    string[] cells = line.Split(',');
                    return cells.Length == columns && cells.All(cell => cell.Length > 0) &&
                           int.TryParse(cells[0], NumberStyles.Integer, CultureInfo.InvariantCulture, out int g) &&
                           g < generation;
                }));
            WriteAtomic(path, string.Join("\n", lines) + "\n");
        }

        /// <summary>Nombre del corte del mejor tras <paramref name="completed"/> generaciones (best_g0100.json), o null si no toca.</summary>
        public static string SnapshotName(int completed, int every) =>
            every > 0 && completed > 0 && completed % every == 0
                ? $"best_g{completed.ToString("0000", CultureInfo.InvariantCulture)}.json"
                : null;

        /// <summary>Ruta del gen_###.json de número más alto, o null si no hay ninguno.</summary>
        public static string LatestState(string folder)
        {
            string best = null;
            int bestNumber = -1;
            foreach (string path in Directory.GetFiles(folder, "gen_*.json"))
            {
                string name = Path.GetFileName(path);
                if (!name.EndsWith(".json", StringComparison.Ordinal) ||
                    !int.TryParse(name.Substring(4, name.Length - 9), NumberStyles.Integer, CultureInfo.InvariantCulture, out int number))
                    continue;
                if (number > bestNumber)
                {
                    bestNumber = number;
                    best = path;
                }
            }
            return best;
        }

        private static void Retry(Action action, int attempts, int delayMs)
        {
            for (int attempt = 1; ; attempt++)
            {
                try
                {
                    action();
                    return;
                }
                catch (Exception error) when ((error is IOException || error is UnauthorizedAccessException) && attempt < attempts)
                {
                    Thread.Sleep(delayMs);
                }
            }
        }
    }
}
