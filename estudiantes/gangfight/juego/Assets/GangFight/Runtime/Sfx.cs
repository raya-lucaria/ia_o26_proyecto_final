using System;
using UnityEngine;

namespace GangFight
{
    // Every sound is synthesized at startup, so the project needs no audio assets.
    internal sealed class Sfx
    {
        private const int Rate = 44100;
        private readonly AudioSource[] voices = new AudioSource[12];
        private readonly AudioSource music, crowd;
        private int next;
        private readonly System.Random random = new(3);
        public readonly AudioClip Punch, Kick, Whoosh, Jump, Land, Grab, Knockout, Splash, Fall, Cheer, Beep, Go, Bell, Click, Throw;

        public static Sfx Instance { get; private set; }

        public Sfx(Transform parent)
        {
            Instance = this;
            var host = new GameObject("Sonido").transform;
            host.SetParent(parent, false);
            for (int i = 0; i < voices.Length; i++)
            {
                voices[i] = host.gameObject.AddComponent<AudioSource>();
                voices[i].playOnAwake = false;
                voices[i].spatialBlend = 0;
            }
            music = host.gameObject.AddComponent<AudioSource>();
            music.loop = true;
            music.volume = .32f;
            crowd = host.gameObject.AddComponent<AudioSource>();
            crowd.loop = true;
            crowd.volume = 0;

            Punch = Make("golpe", .32f, t => Thump(t, 95, 16, .55f) + Noise(t) * Decay(t, 38) * .5f);
            Kick = Make("patada", .38f, t => Thump(t, 70, 11, .7f) + Noise(t) * Decay(t, 25) * .45f);
            Whoosh = Make("zumbido", .3f, t => Noise(t) * Mathf.Sin(Mathf.PI * t / .3f) * .32f);
            Jump = Make("salto", .28f, t => Mathf.Sin(2 * Mathf.PI * Sweep(t, 240, 620, .28f)) * Decay(t, 7) * .35f *
                (1 + .25f * Mathf.Sin(2 * Mathf.PI * 30 * t)));
            Land = Make("caida", .25f, t => Thump(t, 60, 18, .5f) + Noise(t) * Decay(t, 45) * .25f);
            Grab = Make("agarre", .12f, t => Mathf.Sin(2 * Mathf.PI * Sweep(t, 950, 420, .12f)) * Decay(t, 30) * .32f);
            Knockout = Make("ko", 1.1f, t =>
                (Mathf.Sin(2 * Mathf.PI * 220 * t) + .6f * Mathf.Sin(2 * Mathf.PI * 563 * t) + .35f * Mathf.Sin(2 * Mathf.PI * 1130 * t)) *
                Decay(t, 9) * .3f + (t > .15f ? Mathf.Sin(2 * Mathf.PI * Sweep(t - .15f, 1300, 260, .9f)) * .18f * Decay(t - .15f, 2.2f) : 0));
            Splash = Make("salpicadura", 1.2f, t => Lowpass(t) * Decay(t, 3.2f) * .55f +
                (Hash(Mathf.FloorToInt(t * 40)) > .82f ? Mathf.Sin(2 * Mathf.PI * (900 + Hash(Mathf.FloorToInt(t * 40) + 9) * 900) * t) *
                    Decay(Mathf.Repeat(t, .025f), 90) * .2f : 0));
            Fall = Make("silbido", 1.3f, t => Mathf.Sin(2 * Mathf.PI * Sweep(t, 1500, 240, 1.3f)) * .2f * Mathf.Min(1, t * 10) * Decay(t, 1.2f));
            Cheer = Make("porra", 2.6f, t => Lowpass(t * 1.7f) * (.6f + .4f * Mathf.Sin(2 * Mathf.PI * 3.1f * t) * Mathf.Sin(2 * Mathf.PI * 1.3f * t)) *
                Mathf.Sin(Mathf.PI * t / 2.6f) * .5f);
            Beep = Make("bip", .16f, t => Mathf.Sin(2 * Mathf.PI * 660 * t) * Decay(t, 14) * .35f);
            Go = Make("pelea", .7f, t => (Mathf.Sin(2 * Mathf.PI * 880 * t) + Mathf.Sin(2 * Mathf.PI * 1108 * t) + Mathf.Sin(2 * Mathf.PI * 1320 * t)) *
                Decay(t, 4) * .2f);
            Bell = Make("campana", 2.2f, t => (Mathf.Sin(2 * Mathf.PI * 523 * t) + .5f * Mathf.Sin(2 * Mathf.PI * 1316 * t) +
                .3f * Mathf.Sin(2 * Mathf.PI * 2093 * t)) * Decay(t, 1.8f) * .28f);
            Click = Make("clic", .05f, t => Mathf.Sin(2 * Mathf.PI * 1600 * t) * Decay(t, 80) * .3f);
            Throw = Make("lanzamiento", .45f, t => Noise(t) * Mathf.Sin(Mathf.PI * t / .45f) * .4f * (1 + Mathf.Sin(2 * Mathf.PI * 9 * t)) * .6f);
            music.clip = Music();
            crowd.clip = Make("publico", 4f, t => Lowpass(t * 1.3f) * (.75f + .25f * Mathf.Sin(2 * Mathf.PI * .5f * t)) * .4f *
                Mathf.Clamp01(Mathf.Min(t, 4 - t) * 3));
        }

        public void Play(AudioClip clip, float volume = 1, float pitch = 1, float variation = .08f)
        {
            if (clip == null)
                return;
            AudioSource voice = voices[next];
            next = (next + 1) % voices.Length;
            voice.pitch = pitch * (1 + ((float)random.NextDouble() - .5f) * 2 * variation);
            voice.PlayOneShot(clip, Mathf.Clamp01(volume));
        }

        public void PlayMusic(bool on)
        {
            if (on && !music.isPlaying)
                music.Play();
            else if (!on && music.isPlaying)
                music.Stop();
        }

        public void Crowd(float volume)
        {
            crowd.volume = volume;
            if (volume > 0 && !crowd.isPlaying)
                crowd.Play();
            else if (volume <= 0 && crowd.isPlaying)
                crowd.Stop();
        }

        // ---------- Synthesis ----------
        private static AudioClip Make(string name, float seconds, Func<float, float> wave)
        {
            int count = Mathf.CeilToInt(seconds * Rate);
            var data = new float[count];
            for (int i = 0; i < count; i++)
            {
                float t = (float)i / Rate;
                float fade = Mathf.Clamp01((seconds - t) * 60) * Mathf.Clamp01(t * 2000);
                data[i] = Mathf.Clamp(wave(t) * fade, -1, 1);
            }
            var clip = AudioClip.Create(name, count, 1, Rate, false);
            clip.SetData(data, 0);
            return clip;
        }

        private static float Decay(float t, float rate) => t < 0 ? 0 : Mathf.Exp(-t * rate);
        private static float Sweep(float t, float from, float to, float length)
        {
            // Phase of an exponential sweep, integrated so the pitch glides smoothly.
            float k = Mathf.Log(to / from) / length;
            return from * (Mathf.Exp(k * Mathf.Min(t, length)) - 1) / k + (t > length ? to * (t - length) : 0);
        }

        private static float Thump(float t, float frequency, float decay, float drop) =>
            Mathf.Sin(2 * Mathf.PI * Sweep(t, frequency * (1 + drop), frequency, .08f)) * Decay(t, decay) * .9f;

        private static float Hash(int n)
        {
            unchecked
            {
                uint h = (uint)n * 2654435761u;
                h ^= h >> 15;
                h *= 2246822519u;
                h ^= h >> 13;
                return (h & 0xFFFFFF) / (float)0xFFFFFF;
            }
        }

        private static float Noise(float t) => Hash(Mathf.FloorToInt(t * Rate)) * 2 - 1;

        // Cheap low-passed noise: interpolated random values at a lower rate.
        private static float Lowpass(float t)
        {
            float x = t * 2200;
            int i = Mathf.FloorToInt(x);
            float f = x - i;
            f = f * f * (3 - 2 * f);
            return Mathf.Lerp(Hash(i + 77), Hash(i + 78), f) * 2 - 1;
        }

        // A short cumbia-style loop: güiro scrapes, bass on the beat and a marimba line.
        private static AudioClip Music()
        {
            const float bpm = 104;
            float beat = 60 / bpm;
            int bars = 8;
            float seconds = bars * 4 * beat;
            int count = Mathf.CeilToInt(seconds * Rate);
            var data = new float[count];
            // A minor-ish party progression: Am, Dm, G, C, Am, Dm, E, Am.
            float[] roots = { 110, 146.83f, 98, 130.81f, 110, 146.83f, 82.41f, 110 };
            int[][] chords = { new[] { 0, 3, 7 }, new[] { 0, 3, 7 }, new[] { 0, 4, 7 }, new[] { 0, 4, 7 },
                new[] { 0, 3, 7 }, new[] { 0, 3, 7 }, new[] { 0, 4, 7 }, new[] { 0, 3, 7 } };
            int[] melody = { 0, 2, 1, 2, 0, 2, 1, 0 };
            for (int i = 0; i < count; i++)
            {
                float t = (float)i / Rate;
                int bar = Mathf.FloorToInt(t / (4 * beat)) % bars;
                float inBar = t - bar * 4 * beat;
                float inBeat = Mathf.Repeat(t, beat);
                float eighth = Mathf.Repeat(t, beat / 2);
                float sixteenth = Mathf.Repeat(t, beat / 4);
                float sample = 0;
                // Güiro: scraped noise on eighths, long-short pattern.
                int eighthIndex = Mathf.FloorToInt(t / (beat / 2));
                float scrape = eighthIndex % 2 == 0 ? Mathf.Clamp01(1 - eighth / (beat * .42f)) : Mathf.Clamp01(1 - eighth / (beat * .18f));
                sample += Noise(t) * scrape * (.5f + .5f * Mathf.Sin(2 * Mathf.PI * 70 * t)) * .07f;
                // Bass: root on beats 1 and 3, fifth on 2 and 4.
                int beatIndex = Mathf.FloorToInt(inBar / beat);
                float bassNote = roots[bar] * (beatIndex % 2 == 0 ? 1 : 1.4983f) * .5f;
                float bassEnvelope = Decay(inBeat, 5) * Mathf.Clamp01(inBeat * 300);
                sample += (Mathf.Sin(2 * Mathf.PI * bassNote * t) + .35f * Mathf.Sin(4 * Mathf.PI * bassNote * t)) * bassEnvelope * .22f;
                // Marimba: arpeggio on sixteenths with a soft attack and quick decay.
                int step = Mathf.FloorToInt(inBar / (beat / 4));
                if (step % 2 == 0 || step % 7 == 3)
                {
                    int[] chord = chords[bar];
                    int degree = chord[(melody[(step / 2) % melody.Length] + step / 4) % chord.Length];
                    float note = roots[bar] * 4 * Mathf.Pow(2, degree / 12f);
                    float env = Decay(sixteenth, 22) * Mathf.Clamp01(sixteenth * 900);
                    sample += (Mathf.Sin(2 * Mathf.PI * note * t) + .25f * Mathf.Sin(2 * Mathf.PI * note * 3.98f * t) * Decay(sixteenth, 60)) * env * .11f;
                }
                // Light shaker on the offbeat sixteenths.
                if (step % 2 == 1)
                    sample += Noise(t + 3) * Decay(sixteenth, 70) * .03f;
                data[i] = Mathf.Clamp(sample, -1, 1);
            }
            var clip = AudioClip.Create("música", count, 1, Rate, false);
            clip.SetData(data, 0);
            return clip;
        }
    }
}
