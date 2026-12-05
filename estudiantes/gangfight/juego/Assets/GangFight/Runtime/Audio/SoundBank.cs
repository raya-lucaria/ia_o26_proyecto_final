using System;
using System.Collections.Generic;
using UnityEngine;

namespace GangFight
{
    // A sound with several takes; the same one never plays twice in a row.
    internal sealed class Cue
    {
        private readonly AudioClip[] takes;
        private int last = -1;

        public Cue(AudioClip[] takes) => this.takes = takes;

        public AudioClip Next()
        {
            if (takes.Length < 2)
                return takes.Length == 0 ? null : takes[0];
            int pick = UnityEngine.Random.Range(0, last < 0 ? takes.Length : takes.Length - 1);
            if (last >= 0 && pick >= last)
                pick++;
            return takes[last = pick];
        }

        public AudioClip Take(int index) => takes.Length == 0 ? null : takes[Mathf.Clamp(index, 0, takes.Length - 1)];
    }

    // Every baked sound under Resources/Sonidos, by folder and name: "golpes/punio-medio" holds punio-medio-1, -2, -3...
    // The synthesizer in /sonido makes them. Music and ambience load on their own (Jukebox, Surroundings).
    internal sealed class SoundBank
    {
        private static readonly string[] Folders = { "golpes", "aire", "manos", "suelo", "cosas", "caida", "voz", "eco", "publico", "menu", "aviso", "volcan" };
        private readonly Dictionary<string, Cue> cues = new();
        private readonly Cue silence = new(Array.Empty<AudioClip>());

        public SoundBank()
        {
            foreach (string folder in Folders)
            {
                var takes = new SortedDictionary<string, List<AudioClip>>(StringComparer.Ordinal);
                AudioClip[] clips = Resources.LoadAll<AudioClip>("Sonidos/" + folder);
                Array.Sort(clips, (a, b) => string.CompareOrdinal(a.name, b.name));
                foreach (AudioClip clip in clips)
                {
                    string name = folder + "/" + clip.name.Substring(0, clip.name.LastIndexOf('-'));
                    if (!takes.TryGetValue(name, out List<AudioClip> list))
                        takes[name] = list = new List<AudioClip>();
                    list.Add(clip);
                }
                foreach (var (name, list) in takes)
                    cues[name] = new Cue(list.ToArray());
            }
        }

        public Cue this[string name] => cues.TryGetValue(name, out Cue cue) ? cue : silence;
    }
}
