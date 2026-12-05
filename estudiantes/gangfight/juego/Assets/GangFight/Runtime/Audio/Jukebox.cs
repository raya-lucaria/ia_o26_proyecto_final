using System.Collections.Generic;
using UnityEngine;

namespace GangFight
{
    // Plays the music. Every piece rings out for three seconds after its last bar; two sources take turns so that
    // ring-out falls over the next pass and the loop has no seam.
    internal sealed class Jukebox
    {
        private const float Tail = 3;
        private readonly AudioSource[] decks = new AudioSource[2];
        private readonly AudioLowPassFilter muffle;
        private readonly Dictionary<string, AudioClip> pieces = new();
        private int deck;
        private double next;
        private float fade, fadeTarget, fadeRate = 1, pitch = 1, presence = 1;
        private string playing, queued;
        private int queuedPart;

        public bool On { get; private set; }

        public Jukebox(Transform parent)
        {
            var host = new GameObject("Música");
            host.transform.SetParent(parent, false);
            for (int i = 0; i < decks.Length; i++)
            {
                decks[i] = host.AddComponent<AudioSource>();
                decks[i].playOnAwake = false;
                decks[i].bypassReverbZones = true;
                decks[i].priority = 0;
                decks[i].volume = 0;
            }
            muffle = host.AddComponent<AudioLowPassFilter>();
            muffle.cutoffFrequency = 22000;
            On = PlayerPrefs.GetInt("gangfight.musica", 1) == 1;
        }

        public void Toggle()
        {
            On = !On;
            PlayerPrefs.SetInt("gangfight.musica", On ? 1 : 0);
            PlayerPrefs.Save();
        }

        // Has a piece ready before it is needed.
        public AudioClip Load(string name)
        {
            if (pieces.TryGetValue(name, out AudioClip clip))
                return clip;
            clip = Resources.Load<AudioClip>("Sonidos/musica/" + name);
            if (clip)
            {
                clip.LoadAudioData();
                // The trailer recorders find the music by this name. In the editor it would rename the asset itself.
                if (!Application.isEditor)
                    clip.name = "música";
            }
            return pieces[name] = clip;
        }

        // `part`: which of the piece's four equal parts to come in on, so each round starts somewhere else.
        public void Play(string name, int part = 0, float speed = 1)
        {
            if (playing == name && speed == pitch && fadeTarget > 0 && queued == null)
                return;
            pitch = speed;
            queued = name;
            queuedPart = part;
        }

        public void FadeOut(float seconds)
        {
            queued = null;
            fadeTarget = 0;
            fadeRate = 1 / Mathf.Max(.01f, seconds);
        }

        private void Start()
        {
            AudioClip clip = Load(queued);
            if (clip && clip.loadState == AudioDataLoadState.Loading)
                return;
            string name = queued;
            queued = null;
            playing = name;
            foreach (AudioSource source in decks)
            {
                source.Stop();
                source.clip = clip;
                source.pitch = pitch;
            }
            if (!clip)
                return;
            double now = AudioSettings.dspTime + .03, length = (clip.length - Tail) / pitch, from = length * (queuedPart % 4) / 4;
            deck = 0;
            decks[0].timeSamples = (int)(from * pitch * clip.frequency);
            decks[0].PlayScheduled(now);
            next = now + length - from;
            fade = fadeTarget = 1;
        }

        // `front`: nothing competes with the music, so it can step forward (menus and the champion screen).
        public void Tick(float duck, bool paused, bool front)
        {
            float dt = Sfx.Delta;
            presence = Mathf.MoveTowards(presence, front ? 1.55f : 1, dt * .8f);
            // Whatever was playing gets out of the way before the next piece comes in.
            if (queued != null && (playing == null || fade <= 0))
                Start();
            else
                fade = queued != null ? Mathf.MoveTowards(fade, 0, dt * 5) : Mathf.MoveTowards(fade, fadeTarget, dt * fadeRate);
            AudioClip clip = decks[0].clip;
            if (clip && fadeTarget > 0 && playing != null && AudioSettings.dspTime > next - 1)
            {
                deck = 1 - deck;
                decks[deck].Stop();
                decks[deck].timeSamples = 0;
                decks[deck].PlayScheduled(next);
                next += (clip.length - Tail) / pitch;
            }
            if (fade <= 0 && playing != null && queued == null)
            {
                playing = null;
                foreach (AudioSource source in decks)
                    source.Stop();
            }
            float volume = On ? Mix.Of("musica") * fade * duck * presence * (paused ? .55f : 1) : 0;
            foreach (AudioSource source in decks)
                source.volume = volume;
            float target = paused ? 900 : 22000;
            muffle.cutoffFrequency = Mathf.Lerp(muffle.cutoffFrequency, target, 1 - Mathf.Exp(-dt * 9));
        }

        // For recordings: "off" leaves the music out, "solo" starts it over on its own.
        public void Record(bool off, bool restart)
        {
            foreach (AudioSource source in decks)
                source.mute = off;
            if (!restart || playing == null)
                return;
            queued = playing;
            queuedPart = 0;
            Start();
        }
    }
}
