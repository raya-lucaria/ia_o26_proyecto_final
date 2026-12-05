using UnityEngine;

namespace GangFight
{
    // Turns what happens in the arena into sound: how hard a hit was, what it landed on and where it is on screen.
    // Presentation only: it listens to the arena's events and never touches the physics.
    internal sealed class ArenaSounds
    {
        // The luchadores' voices, in the order of Palette.All.
        private static readonly string[] Names = { "chile", "marea", "elote", "jacaranda", "nopal", "pitaya", "obsidiana", "cempasuchil" };

        private readonly Sfx sfx;
        private readonly Voices voices;
        private readonly SoundBank bank;
        private readonly Crowd crowd;
        private readonly float[] quietUntil = new float[4];
        private Arena arena;
        private float lastHit, lastSwing;

        public ArenaSounds(Sfx sfx, SoundBank bank, Voices voices, Crowd crowd)
        {
            this.sfx = sfx;
            this.bank = bank;
            this.voices = voices;
            this.crowd = crowd;
        }

        public void Connect(Arena next)
        {
            if (arena != null)
                arena.Happened -= OnEvent;
            arena = next;
            if (arena != null)
                arena.Happened += OnEvent;
        }

        internal void Play(string name, Weight weight, Vector3 at, float volume, float pitch = 1, float spread = .05f, float delay = 0) =>
            voices.Play(bank[name].Next(), weight, volume * Mix.Of(weight >= Weight.Hit ? "golpes" : "cuerpo") * sfx.WorldVolume * Random.Range(.92f, 1.04f), pitch * Random.Range(1 - spread, 1 + spread),
                sfx.PanOf(at), Mix.Of("sala"), true, delay);

        internal static string NameOf(int look) => Names[Mathf.Clamp(look, 0, Names.Length - 1)];

        // A fighter says something, but never talks over itself.
        internal void Speak(int slot, string what, float chance, float volume, float delay = 0, float quiet = 2.2f, bool always = false)
        {
            if (arena == null || slot < 0 || slot >= arena.Count || !sfx.Fighting && !always)
                return;
            if (!always && (Sfx.Now < quietUntil[slot] || Random.value > chance))
                return;
            quietUntil[slot] = Sfx.Now + quiet;
            voices.Play(bank[$"voz/{NameOf(arena.PaletteOf(slot))}-{what}"].Next(), Weight.Voice, volume * Mix.Of("voz"), Random.Range(.97f, 1.04f), sfx.PanOf(arena.Get(slot).Position), Mix.Of("sala") * 1.4f, true, delay);
        }

        private void OnEvent(ArenaEvent e)
        {
            switch (e.Type)
            {
                case "punch_left_hit":
                case "punch_right_hit":
                    Hit("golpes/punio", e);
                    break;
                case "kick_hit":
                    Hit("golpes/patada", e);
                    break;
                case "headbutt_hit":
                    Hit("golpes/cabezazo", e);
                    break;
                case "prop_hit":
                    Hit("golpes/punio", e);
                    Play($"cosas/{PropAt(e.Position)}-fuerte", Weight.Hit, e.Position, .55f + Mathf.Clamp01(e.Impulse / 14) * .35f);
                    break;
                case "punch_left":
                case "punch_right":
                    Swing("aire/punio", e, .34f);
                    break;
                case "kick":
                    Swing("aire/patada", e, .42f);
                    break;
                case "headbutt":
                    Swing("aire/cabezazo", e, .36f);
                    break;
                case "jump":
                    Play($"suelo/{FloorAt(e.Position)}-paso", Weight.Motion, e.Position, .7f, 1.12f);
                    Swing("aire/cabezazo", e, .26f, 1.25f);
                    Speak(e.Slot, "esfuerzo", .12f, .5f);
                    break;
                case "land":
                    Play($"suelo/{FloorAt(e.Position)}-salto", Weight.Motion, e.Position, .7f);
                    break;
                case "grab_left":
                case "grab_right":
                    Play("manos/agarre", e.Other >= 0 ? Weight.Motion : Weight.Detail, e.Position, e.Other >= 0 ? .52f : .32f, e.Other >= 0 ? 1 : 1.2f, .09f);
                    break;
                case "release_left":
                case "release_right":
                    if (e.Other >= 0)
                        Play("manos/suelta", Weight.Detail, e.Position, .28f, 1, .1f);
                    break;
                case "grip_lost":
                    Play("manos/suelta", Weight.Motion, e.Position, .8f, .85f);
                    Speak(e.Slot, "golpe", .8f, .7f);
                    crowd.React("uy", .8f);
                    break;
                case "throw":
                    Play("aire/lanzar", Weight.Motion, e.Position, e.Other >= 0 ? .75f : .55f, e.Other >= 0 ? 1 : 1.15f);
                    Speak(e.Slot, "esfuerzo", e.Other >= 0 ? .75f : .4f, .7f);
                    break;
                case "ko":
                    Speak(e.Slot, "ko", 1, .75f, .2f, 2.5f, sfx.Fighting);
                    crowd.Excite(.35f);
                    crowd.React("oh", 1, .12f, true);
                    break;
                case "fell":
                    Play(FallOf(arena.Stage.Id), Weight.Moment, e.Position, .8f, 1, .03f, arena.Stage.Id is "azotea" or "barranca" ? .12f : 0);
                    Speak(e.Slot, "caida", 1, .72f, 0, 2, sfx.Fighting);
                    sfx.Duck(.45f, .5f);
                    crowd.Excite(.5f);
                    crowd.React("porra", .85f, .25f, true);
                    break;
                case "prop_lost":
                    if (arena.Stage.HasWater)
                        Play("caida/agua", Weight.Motion, e.Position, .3f, 1.35f);
                    break;
                case "prop_knock":
                    Play($"cosas/{PropAt(e.Position)}-{(e.Impulse > 3.6f ? "fuerte" : "suave")}", Weight.Motion, e.Position, Mathf.Clamp(e.Impulse * .13f, .22f, .7f), 1, .07f);
                    break;
                // The volcano rumbles, throws its rocks, and they land.
                case "retumbo":
                    voices.Play(bank["volcan/retumbo"].Next(), Weight.Moment, .5f * sfx.WorldVolume);
                    sfx.Duck(.3f, 1.4f);
                    break;
                case "lanzamiento":
                    Play("volcan/viene", Weight.Motion, e.Position, .42f, 1, .08f);
                    break;
                case "impacto":
                    voices.Play(bank["volcan/impacto"].Next(), Weight.Moment, .58f * sfx.WorldVolume);
                    sfx.Duck(.5f, .4f);
                    break;
            }
        }

        private void Hit(string name, ArenaEvent e)
        {
            float gap = Sfx.Now - lastHit;
            lastHit = Sfx.Now;
            if (e.Knockout)
            {
                Play("golpes/ko", Weight.Moment, e.Position, .95f, 1, .03f);
                Echo(e.Position, .85f);
                sfx.Duck(.75f, .65f);
                return;
            }
            // Impulses run from .4 for a graze to 3 or more for a full swing.
            int force = e.Impulse < .85f ? 0 : e.Impulse < 2 ? 1 : 2;
            float volume = Mathf.Lerp(.62f, .95f, Mathf.InverseLerp(.4f, 3, e.Impulse));
            // In a flurry each hit gives way to the one before it: two on the same step would double the peak.
            if (gap < .2f)
                volume *= gap < .05f ? .6f : .82f;
            Play($"{name}-{(force == 0 ? "suave" : force == 1 ? "medio" : "fuerte")}", Weight.Hit, e.Position, volume, 1, .06f);
            if (force > 0 && gap > .12f)
                Echo(e.Position, force == 1 ? .4f : .7f);
            Speak(e.Other, "golpe", force == 0 ? .08f : force == 1 ? .24f : .5f, .55f + force * .08f, .03f);
            crowd.Excite(.02f + force * .035f);
            if (force == 2)
                crowd.React("oh", .5f, .1f);
            sfx.Duck(.22f + force * .16f, .15f + force * .07f);
        }

        // What comes back from the walls, the cave or the canyon.
        private void Echo(Vector3 at, float volume) =>
            voices.Play(bank["eco/" + arena.Stage.Id].Next(), Weight.Detail, volume * Mix.Of("eco") * sfx.WorldVolume, Random.Range(.95f, 1.05f), sfx.PanOf(at) * .4f, 0);

        // Air and cloth around a limb. Bots swing several times a second, so a busy brawl keeps only some of them.
        private void Swing(string name, ArenaEvent e, float volume, float pitch = 1)
        {
            float gap = Sfx.Now - lastSwing;
            if (gap < .03f)
                return;
            lastSwing = Sfx.Now;
            Play(name, Weight.Detail, e.Position, volume * Mathf.Lerp(.5f, 1, gap / .3f), pitch, .1f);
        }

        private static string FallOf(string stage) => stage switch
        {
            "trajineras" or "cenote" => "caida/agua",
            "volcan" => "caida/lava",
            "coliseo" => "caida/foso",
            "azotea" => "caida/callejon",
            "barranca" => "caida/barranca",
            "templo" => "caida/escalones",
            "itam" => "caida/adoquin",
            _ => "caida/nubes"
        };

        // What is underfoot, from the name of the stage's own collider.
        internal string FloorAt(Vector3 position)
        {
            if (Physics.Raycast(position + Vector3.up * .2f, Vector3.down, out RaycastHit hit, 2.4f, 1 << Arena.FloorLayer, QueryTriggerInteraction.Ignore))
                switch (hit.collider.name)
                {
                    case "Tablones" or "Tablón" or "Tablas" or "Cubierta" or "Borda" or "Mesa" or "Templete":
                        return "madera";
                    case "Lona":
                        return "lona";
                    case "Base de tinacos" or "Clima" or "Cilindro de gas":
                        return "metal";
                    case "Techo" or "Techo bajo" or "Pretil" or "Pretil bajo" or "Cubo de escalera":
                        return "concreto";
                    case "Risco" or "Repisa" or "Escalón" or "Cima" or "Atrio" or "Basalto":
                        return "piedra";
                }
            return arena.Stage.Id switch
            {
                "coliseo" => "lona",
                "azotea" => "concreto",
                "trajineras" or "cenote" or "itam" => "madera",
                "templo" or "volcan" or "barranca" => "piedra",
                _ => "hule"
            };
        }

        // The object nearest to a spot: events do not say which one was thrown.
        private string PropAt(Vector3 position)
        {
            Rigidbody nearest = null;
            float best = float.PositiveInfinity;
            for (int i = 0; i < arena.ObjectCount; i++)
            {
                Rigidbody body = arena.ObjectAt(i);
                if (!body || !body.gameObject.activeInHierarchy)
                    continue;
                float distance = (body.position - position).sqrMagnitude;
                if (distance < best)
                {
                    best = distance;
                    nearest = body;
                }
            }
            return nearest ? MaterialOf(nearest.name) : "caja";
        }

        private static string MaterialOf(string prop) => prop switch
        {
            "Caja" => "caja",
            "Cántaro" => "barro",
            "Silla" => "silla",
            "Podio" => "podio",
            "Monitor" => "bocina",
            "Hielera" => "hielera",
            "Tambo" => "tambo",
            "Piedra volcánica" => "roca",
            _ => "bloque"
        };
    }
}
