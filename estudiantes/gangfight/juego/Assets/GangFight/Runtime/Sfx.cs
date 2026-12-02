using System;
using UnityEngine;

namespace GangFight
{
    // Every sound is synthesized at startup, so the project needs no audio assets.
    internal sealed class Sfx
    {
        private const int Rate = 44100;
        private readonly AudioSource[] voices = new AudioSource[12];
        private readonly AudioSource music, crowd, ambience;
        private readonly System.Collections.Generic.Dictionary<string, AudioClip> ambiences = new();
        private int next;
        private readonly System.Random random = new(3);
        public readonly AudioClip Punch, Kick, Whoosh, Jump, Land, Grab, Knockout, Splash, Fall, Cheer, Beep, Go, Bell, Click, Throw;
        // Volcano: the rumble before an eruption, burning rocks landing and a fighter falling into lava.
        public readonly AudioClip Quake, Boom, Sizzle;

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
            ambience = host.gameObject.AddComponent<AudioSource>();
            ambience.loop = true;
            ambience.volume = .22f;
            MusicOn = PlayerPrefs.GetInt("gangfight.musica", 1) == 1;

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
            Quake = Make("retumbo", 2.4f, t => (Lowpass(t * .06f) * .8f + Mathf.Sin(2 * Mathf.PI * 38 * t) * .3f + Lowpass(t * .3f) * .2f + Crackle(t) * .8f) *
                Mathf.Clamp01(t * 2.5f) * (t < .5f ? 1 : Decay(t - .5f, 1.4f)) * .75f);
            Boom = Make("impacto", .9f, t => Thump(t, 48, 5, .9f) + Lowpass(t * .4f) * Decay(t, 7) * .6f + Noise(t) * Decay(t, 40) * .3f);
            Sizzle = Make("lava", 1.4f, t => Thump(t, 110, 14, .5f) * .4f + (Noise(t) - Noise(t - 1f / Rate)) * .22f * Decay(t, 2.4f) * Mathf.Clamp01(t * 30) +
                Bubble(t) * Decay(t, 1.5f));
            music.clip = Music();
            crowd.clip = Make("publico", 4f, t => Lowpass(t * 1.3f) * (.75f + .25f * Mathf.Sin(2 * Mathf.PI * .5f * t)) * .4f *
                Mathf.Clamp01(Mathf.Min(t, 4 - t) * 3));
        }

        public void Play(AudioClip clip, float volume = 1, float pitch = 1, float variation = .08f)
        {
            if (clip == null)
                return;
            // Changing the pitch of a voice that is still playing bends that sound too (a bell or a cheer would warble
            // through a busy brawl), so take an idle voice and play one sound per voice.
            for (int i = 0; i < voices.Length; i++)
                if (!voices[(next + i) % voices.Length].isPlaying)
                {
                    next = (next + i) % voices.Length;
                    break;
                }
            AudioSource voice = voices[next];
            next = (next + 1) % voices.Length;
            voice.pitch = pitch * (1 + ((float)random.NextDouble() - .5f) * 2 * variation);
            voice.clip = clip;
            voice.volume = Mathf.Clamp01(volume);
            voice.Play();
        }

        public bool MusicOn { get; private set; }

        public void PlayMusic(bool on)
        {
            on &= MusicOn;
            if (on && !music.isPlaying)
                music.Play();
            else if (!on && music.isPlaying)
                music.Stop();
        }

        public void ToggleMusic()
        {
            MusicOn = !MusicOn;
            PlayerPrefs.SetInt("gangfight.musica", MusicOn ? 1 : 0);
            PlayerPrefs.Save();
            PlayMusic(MusicOn);
        }

        // A quiet looping bed of sound for each stage.
        public void Ambience(string stage)
        {
            if (!ambiences.TryGetValue(stage, out AudioClip clip))
                ambiences[stage] = clip = stage switch
                {
                    "azotea" => Loop("ciudad", 9, t => Lowpass(t * .18f) * .55f * (.8f + .2f * Mathf.Sin(2 * Mathf.PI * .13f * t)) +
                        Horn(t, 2.7f) + Horn(t - 5.9f, 3.4f) * .7f),
                    "trajineras" => Loop("canal", 8, t => Lowpass(t * .35f) * (.35f + .3f * Mathf.Pow(Mathf.Sin(Mathf.PI * t / 2), 2)) +
                        Chirp(t, 4600, 1.3f) + Chirp(t - .37f, 5200, 1.7f) * .8f),
                    "templo" => Loop("selva", 8, t => Lowpass(t * .25f) * .25f + Chirp(t, 3700, .9f) * .7f + Chirp(t - .2f, 6100, 2.3f) * .5f +
                        Croak(t, 1.6f) + Croak(t - .8f, 2.9f) * .7f),
                    "coliseo" => null,
                    // A cave: a soft hum, water dripping with a short echo and swallows far above.
                    "cenote" => Loop("cueva", 9, t => Lowpass(t * .08f) * .2f + Drip(t, 1.9f, 1500) + Drip(t - .7f, 3.1f, 2100) * .8f +
                        Drip(t - 2.2f, 4.3f, 1200) * .7f + Chirp(t - 1.1f, 7200, 4.5f) * .35f),
                    // Lava: a deep, uneven rumble with crackling rock.
                    "volcan" => Loop("lava", 8, t => Lowpass(t * .05f) * .55f * (.75f + .25f * Mathf.Sin(2 * Mathf.PI * .25f * t)) +
                        Lowpass(t * .6f) * .07f + Crackle(t) * .5f),
                    // Canyon wind that swells every few seconds and a hawk crying over the gorge.
                    "barranca" => Loop("cañon", 10, t => Lowpass(t * .45f) * (.38f + .42f * Mathf.Pow(Mathf.Max(0, Mathf.Sin(2 * Mathf.PI * .1f * t)), 2)) +
                        Cry(t - 3.2f, 10)),
                    // Plaza Roja after the rain: students chatting, sparrows in the ash trees and water dripping off the umbrellas.
                    "itam" => Loop("plaza", 9, t => Lowpass(t * .9f) * .3f * (.7f + .3f * Mathf.Sin(2 * Mathf.PI * .37f * t) * Mathf.Sin(2 * Mathf.PI * 1.3f * t)) +
                        Chirp(t, 5400, 1.1f) * .8f + Chirp(t - .23f, 6300, 1.9f) * .6f + Drip(t - .4f, 2.3f, 1700) * .6f + Drip(t - 1.3f, 3.7f, 2300) * .5f),
                    _ => Loop("viento", 8, t => Lowpass(t * .5f) * (.45f + .35f * Mathf.Sin(2 * Mathf.PI * .17f * t) * Mathf.Sin(2 * Mathf.PI * .06f * t)))
                };
            ambience.Stop();
            ambience.clip = clip;
            if (clip)
                ambience.Play();
        }

        private static float Horn(float t, float every)
        {
            float local = Mathf.Repeat(t, every);
            if (local > .32f)
                return 0;
            float envelope = Mathf.Clamp01(local * 40) * Mathf.Clamp01((.32f - local) * 25);
            return (Mathf.Sin(2 * Mathf.PI * 392 * t) + Mathf.Sin(2 * Mathf.PI * 466 * t)) * envelope * .045f;
        }

        private static float Chirp(float t, float pitch, float every)
        {
            float local = Mathf.Repeat(t, every);
            float burst = local < .18f ? Mathf.Sin(Mathf.PI * local / .18f) : 0;
            float pulses = Mathf.Clamp01(Mathf.Sin(2 * Mathf.PI * 38 * t) * 3);
            return Mathf.Sin(2 * Mathf.PI * pitch * t) * burst * pulses * .05f;
        }

        // A water drop: a quick rising plink and a fainter echo off the cave walls.
        private static float Drip(float t, float every, float pitch)
        {
            float local = Mathf.Repeat(t, every);
            if (local > .3f)
                return 0;
            float drop = Mathf.Sin(2 * Mathf.PI * Sweep(local, pitch, pitch * 1.8f, .05f)) * Decay(local, 45) * .1f;
            float echo = local > .11f ? Mathf.Sin(2 * Mathf.PI * Sweep(local - .11f, pitch, pitch * 1.8f, .05f)) * Decay(local - .11f, 40) * .035f : 0;
            return drop + echo;
        }

        // Sparse clicks, like rock splitting in the heat.
        private static float Crackle(float t)
        {
            float k = t * 70;
            int n = Mathf.FloorToInt(k);
            return Hash(n + 501) > .86f ? Noise(t) * Decay((k - n) / 70, 260) * .3f : 0;
        }

        // Bubbles popping on a molten surface.
        private static float Bubble(float t)
        {
            const float every = 1 / 24f;
            int n = Mathf.FloorToInt(t / every);
            float local = t - n * every;
            return Hash(n + 913) > .6f ? Mathf.Sin(2 * Mathf.PI * Sweep(local, 180, 420, every)) * Decay(local, 60) * .25f : 0;
        }

        // A hawk's cry: a falling whistle with a slight warble.
        private static float Cry(float t, float every)
        {
            float local = Mathf.Repeat(t, every);
            if (local > .9f)
                return 0;
            return Mathf.Sin(2 * Mathf.PI * Sweep(local, 2700, 1600, .9f)) * Mathf.Sin(Mathf.PI * local / .9f) * .045f *
                (1 + .3f * Mathf.Sin(2 * Mathf.PI * 22 * local));
        }

        private static float Croak(float t, float every)
        {
            float local = Mathf.Repeat(t, every);
            if (local > .22f)
                return 0;
            float envelope = Mathf.Sin(Mathf.PI * local / .22f);
            return Mathf.Sin(2 * Mathf.PI * (140 + 40 * Mathf.Sin(2 * Mathf.PI * 18 * t)) * t) * envelope * .09f;
        }

        // A clip whose end blends into its start so the loop has no seam.
        private static AudioClip Loop(string name, float seconds, Func<float, float> wave)
        {
            int count = Mathf.CeilToInt(seconds * Rate), blend = Rate / 2;
            var data = new float[count];
            for (int i = 0; i < count; i++)
            {
                float t = (float)i / Rate;
                float sample = wave(t);
                if (i < blend)
                {
                    float mix = (float)i / blend;
                    sample = Mathf.Lerp(wave(t + seconds), sample, mix);
                }
                data[i] = Mathf.Clamp(sample, -1, 1);
            }
            var clip = AudioClip.Create(name, count, 1, Rate, false);
            clip.SetData(data, 0);
            return clip;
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
