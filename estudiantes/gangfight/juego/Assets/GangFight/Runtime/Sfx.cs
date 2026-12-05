using System.Runtime.CompilerServices;
using UnityEngine;

namespace GangFight
{
    // The game's sound. Everything is baked by the synthesizer in /sonido; here it is placed across the screen, sent through
    // the echo of each stage and mixed so that hits come first: music, crowd and ambience step back when one lands.
    internal sealed class Sfx
    {
        private readonly MatchDirector director;
        private readonly Voices voices;
        private readonly Crowd crowd;
        private readonly ArenaSounds arenaSounds;
        private readonly Foley foley;
        private readonly Jukebox jukebox;
        private readonly Surroundings surroundings;
        private readonly MatchSounds match;
        private Arena arena;
        private float duck, duckTarget, duckUntil;

        public static Sfx Instance { get; private set; }

        // Real time for fades and ducking, untouched by pauses and slow motion. Trailer recordings draw faster or slower than
        // real time, so there it advances exactly one frame per frame.
        internal static float Delta => Time.captureFramerate > 0 ? 1f / Time.captureFramerate : Time.unscaledDeltaTime;
        internal static float Now { get; private set; }

        private sealed class Clock : MonoBehaviour
        {
            public Sfx Owner;
            private void FixedUpdate() => Owner.foley.Step(Time.fixedDeltaTime);
            private void LateUpdate() => Owner.Tick();
        }

        public Sfx(Transform parent)
        {
            Instance = this;
            Mix.Read(System.Environment.GetCommandLineArgs());
            director = parent.GetComponent<MatchDirector>();
            Transform host = new GameObject("Sonido").transform;
            host.SetParent(parent, false);
            var bank = new SoundBank();
            voices = new Voices(host);
            crowd = new Crowd(host, bank, voices);
            arenaSounds = new ArenaSounds(this, bank, voices, crowd);
            foley = new Foley(this, arenaSounds);
            jukebox = new Jukebox(host);
            surroundings = new Surroundings(host);
            match = new MatchSounds(director, bank, voices, arenaSounds, crowd, jukebox);
            host.gameObject.AddComponent<Clock>().Owner = this;
        }

        internal bool Fighting => director.State is MatchDirector.Phase.Fight or MatchDirector.Phase.RoundOver;
        // The brawl behind the menus stays in the background.
        internal float WorldVolume => director.InMenu ? .3f : 1;

        // Where something is across the screen, from -1 (left) to 1, without ever leaving one ear empty.
        internal float PanOf(Vector3 position)
        {
            Camera view = director.View;
            if (!view)
                return 0;
            Vector3 p = view.WorldToViewportPoint(position);
            return p.z <= 0 ? 0 : Mathf.Clamp((p.x - .5f) * 1.5f, -.72f, .72f);
        }

        // Music, crowd and ambience step back by `amount` (0 to 1) for a moment so a hit can be heard over them.
        internal void Duck(float amount, float seconds)
        {
            if (director.InMenu || amount < duckTarget && Now < duckUntil)
                return;
            duckTarget = amount;
            duckUntil = Now + seconds;
        }

        private void Tick()
        {
            Now += Delta;
            if (arena != director.Arena && director.Arena != null)
            {
                arena = director.Arena;
                arenaSounds.Connect(arena);
                foley.Connect(arena);
                surroundings.Enter(arena.Stage.Id);
                crowd.Enter(arena.Stage.Id);
            }
            match.Tick();
            float target = Now < duckUntil ? duckTarget : 0;
            duck = Mathf.MoveTowards(duck, target, Delta * (target > duck ? 16 : 2.4f));
            bool paused = director.Paused, slow = Time.timeScale is > .2f and < .7f;
            voices.Tick(Time.timeScale, paused);
            jukebox.Tick(1 - duck * Mix.Of("baja"), paused || slow, director.InMenu || director.State == MatchDirector.Phase.Results);
            surroundings.Tick(1 - duck * .6f, paused);
            crowd.Tick(director.InMenu ? .35f : 1 - duck * .6f, paused);
        }

        public bool MusicOn => jukebox.On;
        public void ToggleMusic() => jukebox.Toggle();

        // Trailer recordings can leave the music out, or keep only the music from its first bar.
        internal void Record(string music)
        {
            jukebox.Record(music == "off", music == "solo");
            if (music != "solo")
                return;
            foreach (AudioSource source in Object.FindObjectsByType<AudioSource>(FindObjectsSortMode.None))
                source.mute = source.transform.name != "Música";
        }

        // ---------- What the match director asks for ----------
        // It asks for the sounds the game used to have. Fights, countdowns and bells are followed directly (ArenaSounds and
        // MatchSounds), so only its menus are heard here, and which sound that is depends on what the player was doing.
        public readonly string Punch, Kick, Whoosh, Jump, Land, Grab, Knockout, Splash, Fall, Cheer, Beep, Go, Bell, Click, Throw, Quake, Boom, Sizzle;

        public void Play(string cue, float volume = 1, float pitch = 1, float variation = 0, [CallerMemberName] string action = null)
        {
            string name = action switch
            {
                "Confirm" => "elegir",
                "ChangeLook" => "luchador",
                "ChangeColor" => "color",
                "ChangeSkin" => "masa",
                "ChangeStage" => "escenario",
                "ChangeSeat" or "ChangeRounds" or "ToggleMusic" or "ToggleFullscreen" => "cambiar",
                "JoinPad" or "UpdatePads" => "unirse",
                "TogglePause" => director.Paused ? "pausa" : "sigue",
                "UpdateNetwork" => pitch > 1 ? "unirse" : "regresar",
                _ => null
            };
            if (name != null)
                match.Menu(name);
        }

        public void PlayMusic(bool on) { }
        public void Crowd(float volume) { }
        public void Ambience(string stage) { }
    }
}
