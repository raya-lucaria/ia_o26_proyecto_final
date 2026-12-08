using UnityEngine;

namespace GangFight
{
    // Where the fight happens: the stage's ambience and how the place answers back.
    internal sealed class Surroundings
    {
        private readonly AudioSource[] beds = new AudioSource[2];
        private readonly AudioReverbZone room;
        private int current;
        private float fade = 1;
        private string stage;

        public Surroundings(Transform parent)
        {
            var host = new GameObject("Ambiente");
            host.transform.SetParent(parent, false);
            for (int i = 0; i < beds.Length; i++)
            {
                beds[i] = host.AddComponent<AudioSource>();
                beds[i].playOnAwake = false;
                beds[i].loop = true;
                beds[i].bypassReverbZones = true;
                beds[i].priority = 8;
                beds[i].volume = 0;
            }
            room = host.AddComponent<AudioReverbZone>();
            room.minDistance = 5000;
            room.maxDistance = 10000;
        }

        public void Enter(string id)
        {
            if (id == stage)
                return;
            stage = id;
            current = 1 - current;
            fade = 0;
            beds[current].clip = Resources.Load<AudioClip>("Sonidos/ambiente/" + id);
            if (beds[current].clip)
            {
                // Never from the same moment, so a rematch does not repeat the same bird.
                beds[current].timeSamples = Random.Range(0, beds[current].clip.samples);
                beds[current].Play();
            }
            room.reverbPreset = AudioReverbPreset.User;
            // Seconds of tail, how much of the highs it keeps, the first reflections, and how loud both are (millibels).
            var (decay, highs, early, earlyAt, late, lateAt) = id switch
            {
                "coliseo" => (1.9f, .55f, -700, .026f, -350, .034f),
                "cenote" => (2.9f, .6f, -500, .014f, 50, .022f),
                "templo" => (1.1f, .5f, -1500, .04f, -1100, .05f),
                "azotea" => (.9f, .6f, -1500, .062f, -1500, .08f),
                "barranca" => (2.2f, .35f, -1900, .12f, -1000, .1f),
                "trajineras" => (.8f, .45f, -2000, .08f, -1700, .08f),
                "volcan" => (1.4f, .45f, -1300, .05f, -1000, .05f),
                "itam" => (1.2f, .65f, -1200, .06f, -1000, .06f),
                _ => (.6f, .6f, -2400, .03f, -2200, .03f)
            };
            room.room = -1000;
            room.roomHF = -600;
            room.roomLF = -500;
            room.decayTime = decay;
            room.decayHFRatio = highs;
            room.reflections = early;
            room.reflectionsDelay = earlyAt;
            room.reverb = late;
            room.reverbDelay = Mathf.Min(.1f, lateAt);
            room.diffusion = 92;
            room.density = 96;
        }

        public void Tick(float duck, bool paused)
        {
            fade = Mathf.MoveTowards(fade, 1, Sfx.Delta / 1.2f);
            float level = Mix.Of("ambiente") * duck * (paused ? .4f : 1);
            beds[current].volume = Mathf.Sqrt(fade) * level;
            beds[1 - current].volume = Mathf.Sqrt(1 - fade) * level;
            if (fade >= 1 && beds[1 - current].isPlaying)
                beds[1 - current].Stop();
        }
    }
}
