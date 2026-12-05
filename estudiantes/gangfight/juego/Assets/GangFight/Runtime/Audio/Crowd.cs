using UnityEngine;

namespace GangFight
{
    // The people watching: the Coliseo is packed, a few students and neighbours look on elsewhere, and nobody watches from
    // a volcano. They get louder as the fight heats up and react to what they see.
    internal sealed class Crowd
    {
        private readonly AudioSource calm, lively;
        private readonly SoundBank bank;
        private readonly Voices voices;
        private float size, heat, nextReaction;

        public Crowd(Transform parent, SoundBank bank, Voices voices)
        {
            this.bank = bank;
            this.voices = voices;
            var host = new GameObject("Público");
            host.transform.SetParent(parent, false);
            calm = Loop(host, bank["publico/calma"].Next());
            lively = Loop(host, bank["publico/animado"].Next());
        }

        private static AudioSource Loop(GameObject host, AudioClip clip)
        {
            AudioSource source = host.AddComponent<AudioSource>();
            source.playOnAwake = false;
            source.loop = true;
            source.clip = clip;
            source.bypassReverbZones = true;
            source.priority = 12;
            source.volume = 0;
            return source;
        }

        public void Enter(string stage)
        {
            size = stage switch { "coliseo" => 1, "itam" => .5f, "trajineras" => .36f, "azotea" => .26f, _ => 0 };
            heat = 0;
            bool packed = size >= 1;
            foreach (AudioSource source in new[] { calm, lively })
                if (packed && !source.isPlaying)
                    source.Play();
                else if (!packed)
                    source.Stop();
        }

        public void Excite(float amount) => heat = Mathf.Min(1, heat + amount);

        // `what`: oh (surprise), uy (that was close), porra (a cheer) or ovacion (a champion).
        public void React(string what, float volume = 1, float delay = 0, bool now = false)
        {
            if (size <= 0 || !now && Sfx.Now < nextReaction)
                return;
            nextReaction = Sfx.Now + 1.6f;
            if (size >= 1)
                voices.Play(bank["publico/" + what].Next(), Weight.Moment, volume * Mix.Of("reaccion"), Random.Range(.96f, 1.04f), Random.Range(-.15f, .15f), 0, false, delay);
            else if (what != "uy")
                voices.Play(bank["publico/pocos"].Next(), Weight.Voice, volume * size * Mix.Of("reaccion") * 1.6f, Random.Range(.95f, 1.05f), Random.Range(-.5f, .5f), .6f, false, delay + .12f);
        }

        public void Tick(float duck, bool paused)
        {
            if (size < 1)
                return;
            heat = Mathf.MoveTowards(heat, .12f, Time.deltaTime / 9);
            float level = Mix.Of("publico") * duck * (paused ? .35f : 1), blend = Mathf.SmoothStep(0, 1, heat);
            calm.volume = level * Mathf.Sqrt(1 - blend);
            lively.volume = level * Mathf.Sqrt(blend);
        }
    }
}
