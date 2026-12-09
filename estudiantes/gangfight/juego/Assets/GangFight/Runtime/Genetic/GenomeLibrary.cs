using System;
using System.IO;
using UnityEngine;

namespace GangFight.Genetic
{
    /// <summary>Carga genomas por nombre: primero junto al ejecutable (Genomes/), después Resources/Genomes.</summary>
    public static class GenomeLibrary
    {
        public static string Folder => Path.GetFullPath(Path.Combine(Application.dataPath, "..", "Genomes"));

        public static bool Exists(string name) =>
            File.Exists(Path.Combine(Folder, name + ".json")) || Resources.Load<TextAsset>("Genomes/" + name) != null;

        public static Genome Load(string name)
        {
            string path = Path.Combine(Folder, name + ".json");
            if (File.Exists(path))
                return Genome.FromJson(File.ReadAllText(path), path);
            var asset = Resources.Load<TextAsset>("Genomes/" + name);
            if (asset)
                return Genome.FromJson(asset.text, $"Resources/Genomes/{name}");
            throw new InvalidOperationException($"Falta el genoma {name}: busqué {path} y Resources/Genomes/{name}.");
        }
    }
}
