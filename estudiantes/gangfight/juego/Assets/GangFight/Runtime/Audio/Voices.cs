using UnityEngine;

namespace GangFight
{
    // What deserves to be heard when too much is happening at once.
    internal enum Weight { Detail, Motion, Voice, Hit, Moment }

    // A fixed set of voices. When they are all busy, the least important and most faded one makes room.
    internal sealed class Voices
    {
        private sealed class Voice
        {
            public AudioSource Source;
            public Weight Weight;
            public float Volume, Pitch, Until;
            // The sound of the world slows down with it; menus and bells do not.
            public bool World;
        }

        private readonly Voice[] voices = new Voice[22];
        private float slow = 1;
        private bool paused;

        public Voices(Transform parent)
        {
            var host = new GameObject("Voces");
            host.transform.SetParent(parent, false);
            for (int i = 0; i < voices.Length; i++)
            {
                AudioSource source = host.AddComponent<AudioSource>();
                source.playOnAwake = false;
                source.spatialBlend = 0;
                source.priority = 64;
                voices[i] = new Voice { Source = source };
            }
        }

        private static bool Busy(Voice voice) => voice.Source.isPlaying || Sfx.Now < voice.Until;

        public void Play(AudioClip clip, Weight weight, float volume, float pitch = 1, float pan = 0, float echo = 1, bool world = true, float delay = 0)
        {
            if (!clip || volume < .004f)
                return;
            Voice best = null;
            float worst = float.PositiveInfinity;
            foreach (Voice voice in voices)
            {
                if (!Busy(voice))
                {
                    best = voice;
                    worst = float.NegativeInfinity;
                    break;
                }
                // What is left to hear of it, and how much it matters.
                float left = voice.Source.clip ? 1 - Mathf.Clamp01(voice.Source.time / voice.Source.clip.length) : 1;
                float worth = (int)voice.Weight + left * voice.Volume;
                if (worth < worst)
                {
                    worst = worth;
                    best = voice;
                }
            }
            if ((int)weight + volume < worst)
                return;
            AudioSource source = best.Source;
            source.Stop();
            best.Weight = weight;
            best.Volume = volume;
            best.Pitch = pitch;
            best.World = world;
            best.Until = Sfx.Now + delay;
            source.clip = clip;
            source.volume = Mathf.Clamp01(volume);
            source.pitch = pitch * (world ? slow : 1);
            source.panStereo = pan;
            source.reverbZoneMix = echo;
            source.bypassReverbZones = echo <= 0;
            if (delay > 0)
                source.PlayDelayed(delay);
            else
                source.Play();
        }

        // Slow motion drags the pitch of everything in the world with it, and a pause holds its breath.
        public void Tick(float timeScale, bool pause, bool fighting)
        {
            if (pause != paused)
            {
                paused = pause;
                foreach (Voice voice in voices)
                    if (voice.World && pause)
                        voice.Source.Pause();
                    else if (voice.World && fighting)
                        voice.Source.UnPause();
                    else if (voice.World)
                        voice.Source.Stop();
            }
            float next = Mathf.MoveTowards(slow, timeScale is > .2f and < .7f ? .62f : 1, Sfx.Delta * 3.5f);
            if (next == slow)
                return;
            slow = next;
            foreach (Voice voice in voices)
                if (voice.World && voice.Source.isPlaying)
                    voice.Source.pitch = voice.Pitch * slow;
        }
    }
}
