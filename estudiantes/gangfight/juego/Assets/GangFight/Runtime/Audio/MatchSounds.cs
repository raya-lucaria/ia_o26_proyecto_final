using UnityEngine;

namespace GangFight
{
    // Follows the match and the menus on its own: countdown, bells, champions, music for each moment and the interface's
    // paper and ink. Works the same on the computer that hosts a network match and on the one that joins it.
    internal sealed class MatchSounds
    {
        private readonly MatchDirector director;
        private readonly SoundBank bank;
        private readonly Voices voices;
        private readonly ArenaSounds arena;
        private readonly Crowd crowd;
        private readonly Jukebox jukebox;
        private readonly int[] looks = { -1, -1, -1, -1 };
        private readonly float[] greetAt = new float[4];
        private bool clientMenu;
        private MatchDirector.Phase phase = (MatchDirector.Phase)(-1);
        private float timer, curtain;
        private int step, menuFrame = -1;
        private string lastMenu;

        public MatchSounds(MatchDirector director, SoundBank bank, Voices voices, ArenaSounds arena, Crowd crowd, Jukebox jukebox)
        {
            this.director = director;
            this.bank = bank;
            this.voices = voices;
            this.arena = arena;
            this.crowd = crowd;
            this.jukebox = jukebox;
        }

        private void Flat(AudioClip clip, float volume, float delay = 0, float pan = 0) => voices.Play(clip, Weight.Moment, volume, 1, pan, 0, false, delay);

        // A menu action, named after its sound. Opening a screen can confirm twice in the same frame.
        public void Menu(string name, float volume = .75f)
        {
            if (name == lastMenu && menuFrame == Time.frameCount)
                return;
            menuFrame = Time.frameCount;
            lastMenu = name;
            voices.Play(bank["menu/" + name].Next(), Weight.Moment, volume, Random.Range(.985f, 1.015f), 0, 0, false);
        }

        public void Tick()
        {
            MatchDirector.Phase now = director.State;
            if (now != phase)
            {
                Enter(now, phase);
                phase = now;
                timer = -1;
                step = -1;
            }
            float clock = director.Timer;
            if (now == MatchDirector.Phase.Countdown)
            {
                int beat = Mathf.FloorToInt(clock / .8f);
                if (beat != step && beat <= 2)
                    Flat(bank["aviso/cuenta"].Take(beat), .62f);
                step = beat;
            }
            else if (now == MatchDirector.Phase.Fight && timer is >= 0 and < MatchDirector.SuddenDeathAt && clock >= MatchDirector.SuddenDeathAt)
            {
                // The death whistle, and the music comes back faster.
                Flat(bank["aviso/subita"].Next(), .8f);
                crowd.React("uy", 1, .3f, true);
                crowd.Excite(1);
                jukebox.Play(director.StageId, 0, 1.06f);
            }
            timer = clock;
            Curtain();
            if (director.InMenu)
                Dressing();
            // A joining computer cannot pause: it has a small menu of its own, and only there has something to choose.
            if (director.Mirroring && director.ClientMenu != clientMenu)
                Menu(director.ClientMenu ? "pausa" : "sigue");
            clientMenu = director.ClientMenu;
            bool choosing = director.InMenu || (director.Mirroring ? clientMenu : director.Paused || now == MatchDirector.Phase.Results);
            // Moving around a menu ticks, unless the move already made a sound of its own.
            if (MenuInput.MovedAt == Time.frameCount && menuFrame != Time.frameCount && choosing)
                Menu("mover", 1);
        }

        private void Enter(MatchDirector.Phase now, MatchDirector.Phase before)
        {
            switch (now)
            {
                case MatchDirector.Phase.Countdown:
                    jukebox.FadeOut(.7f);
                    jukebox.Load(director.StageId);
                    break;
                case MatchDirector.Phase.Fight:
                    Flat(bank["aviso/pelea"].Next(), .8f);
                    crowd.React("porra", .7f, .1f, true);
                    jukebox.Play(director.StageId, Mathf.Max(0, director.MatchRound - 1));
                    break;
                case MatchDirector.Phase.RoundOver:
                    Flat(bank["aviso/fin"].Next(), .72f);
                    jukebox.FadeOut(1.6f);
                    crowd.Excite(1);
                    crowd.React("porra", 1, .3f, true);
                    if (director.RoundWinner >= 0)
                    {
                        Flat(bank["aviso/confeti"].Next(), .5f, .1f);
                        arena.Speak(director.RoundWinner, "gana", 1, .85f, .75f, 2, true);
                    }
                    break;
                case MatchDirector.Phase.Results:
                    jukebox.Play("victoria");
                    Flat(bank["aviso/confeti"].Next(), .5f);
                    crowd.React("ovacion", 1, .1f, true);
                    break;
                case MatchDirector.Phase.Title:
                    if (before is MatchDirector.Phase.Setup or MatchDirector.Phase.Controls or MatchDirector.Phase.Network)
                        Menu("regresar", .65f);
                    jukebox.Play("portada");
                    break;
                default:
                    jukebox.Play("portada");
                    break;
            }
        }

        // The curtain that hides stage changes: closing is a rush of paper, and so is opening.
        private void Curtain()
        {
            float fade = director.Fade;
            if (fade > .02f && curtain <= .02f && fade < .9f)
            {
                // Starting the fight gets the whole press; picking a stage already rustled.
                bool fight = director.StartingMatch, rustled = lastMenu == "escenario" && Time.frameCount - menuFrame < 30;
                if (fight || !rustled)
                    voices.Play(bank[fight ? "menu/listo" : "menu/cierra"].Next(), Weight.Moment, fight ? .8f : .5f, 1, 0, 0, false);
            }
            else if (fade < .98f && curtain >= .98f)
                voices.Play(bank["menu/abre"].Next(), Weight.Moment, .45f, 1, 0, 0, false);
            curtain = fade;
        }

        // A luchador says hello when somebody picks it: the one the choice rests on, not every one a held arrow runs past.
        private void Dressing()
        {
            for (int seat = 0; seat < looks.Length; seat++)
            {
                MatchDirector.Seat chosen = director.Seats[seat];
                int look = chosen.Kind == MatchDirector.SeatKind.Empty ? -1 : chosen.Look;
                if (look != looks[seat])
                    greetAt[seat] = look >= 0 && looks[seat] >= 0 && phase == MatchDirector.Phase.Setup ? Sfx.Now + .2f : 0;
                else if (greetAt[seat] > 0 && Sfx.Now >= greetAt[seat])
                {
                    greetAt[seat] = 0;
                    if (phase == MatchDirector.Phase.Setup)
                        Flat(bank[$"voz/{ArenaSounds.NameOf(look)}-hola"].Next(), .7f, 0, seat * .3f - .45f);
                }
                looks[seat] = look;
            }
        }
    }
}
